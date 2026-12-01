"""冒烟测试：用 SQLite 临时库 + mock 模式验证核心链路。

运行：pip install pytest && pytest -q
"""
import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test_smoke.db".replace("\\", "/")
os.environ["LLM_MODE"] = "mock"
os.environ["ADMIN_PASSWORD"] = "test-pass-123"
os.environ.setdefault("DAILY_FREE_CHAT_LIMIT", "0")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


def test_health():
    with TestClient(app) as client:
        resp = client.get("/api/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"


def test_chat_two_rounds():
    with TestClient(app) as client:
        first = client.post(
            "/api/chat",
            json={"message": "下周三去杭州，两个人，预算400以内，要近地铁"},
        )
        assert first.status_code == 200
        data = first.json()
        assert data["session_id"]
        assert data["slots"]["city"] == "杭州"
        assert data["slots"]["budget"] == 400
        assert data["slots"]["guests"] == 2
        assert data["intent"] == "new_query"

        # 条件足够时应返回真实的六维评分 Top3
        recs = data["recommendations"]
        assert recs is not None and len(recs) == 3
        for item in recs:
            assert item["city"] == "杭州"
            assert item["price"] <= 400
            assert item["score"] > 0
            assert item["reason"]
            assert item["dims"].keys() >= {"price", "rating", "location"}

        # 调整：便宜一点 → 预算压到 340，重新评分
        second = client.post(
            "/api/chat",
            json={"session_id": data["session_id"], "message": "便宜一点"},
        )
        assert second.status_code == 200
        second_data = second.json()
        assert second_data["intent"] == "adjust_query"
        assert second_data["slots"]["budget"] == 340
        assert second_data["recommendations"]

        # 换一批也不应报错，仍返回 3 条
        third = client.post(
            "/api/chat",
            json={"session_id": data["session_id"], "message": "换一批"},
        )
        assert third.status_code == 200
        assert len(third.json()["recommendations"]) == 3

        history = client.get(f"/api/sessions/{data['session_id']}/messages")
        assert history.status_code == 200
        assert len(history.json()) == 6  # 三轮 = 6 条消息


def test_contact_flow():
    with TestClient(app) as client:
        # 正常提交
        created = client.post(
            "/api/messages",
            json={"name": "测试同学", "email": "test@example.com", "content": "你好，想了解上线时间"},
        )
        assert created.status_code == 201

        # 蜜罐命中：静默丢弃，不入库
        honeypot = client.post(
            "/api/messages",
            json={"email": "bot@example.com", "content": "spam-message", "website": "http://spam"},
        )
        assert honeypot.status_code == 201

        # 邮箱不合法
        bad = client.post("/api/messages", json={"email": "not-an-email", "content": "hi"})
        assert bad.status_code == 422

        # 未登录不能看留言
        assert client.get("/api/admin/messages").status_code == 401
        # 口令错误
        assert client.post("/api/admin/login", json={"password": "wrong"}).status_code == 401

        # 登录拿 token
        login = client.post("/api/admin/login", json={"password": "test-pass-123"})
        assert login.status_code == 200
        token = login.json()["token"]
        headers = {"Authorization": f"Bearer {token}"}

        listing = client.get("/api/admin/messages", headers=headers)
        assert listing.status_code == 200
        items = listing.json()
        assert any(m["content"].startswith("你好，想了解上线时间") for m in items)
        assert not any("spam-message" in m["content"] for m in items)

        # 标记已读 → 删除
        target = next(m for m in items if m["content"].startswith("你好，想了解上线时间"))
        patched = client.patch(
            f"/api/admin/messages/{target['id']}", json={"is_read": True}, headers=headers
        )
        assert patched.status_code == 200
        assert patched.json()["is_read"] is True

        deleted = client.delete(f"/api/admin/messages/{target['id']}", headers=headers)
        assert deleted.status_code == 204


# ---------- 采集器 ----------

import json as _json  # noqa: E402


def _make_detail_html():
    """构造一个与真实页面同结构的最小详情页（数据块格式与携程一致）。"""
    blob = (
        '{"seoHeadData":{"seoTdk":{"links":[{"rel":"canonical",'
        '"href":"https://hotels.ctrip.com/hotels/888888.html"}]}},'
        '"hotelName":"测试西湖酒店",'
        '"cityName":"杭州市",'
        '"hotelComment":{"comment":{"totalComment":233,'
        '"totalCommentCountTitle":"显示所有233条点评","score":"4.6"}},'
        '"hotelPositionInfo":{"lng":"120.1","lat":"30.2","mapType":"bd",'
        '"address":"杭州西湖区曙光路1号"},'
        '"placeInfo":{"placeList":[{"type":"metro","desc":"距黄龙洞地铁站0.85公里"}]},'
        '"hotelShareFeatureUrl":"这家高档型酒店4.6分,超棒",'
        '"hotelFacilityBelt":{"facilityList":['
        '{"code":1,"facilityDesc":"无线WIFI免费"},'
        '{"code":2,"facilityDesc":"免费停车场"},'
        '{"code":3,"facilityDesc":"室内游泳池"},'
        '{"code":4,"facilityDesc":"健身室"}]}}'
    )
    push = _json.dumps([1, blob])
    return (
        "<html><head><title>测试西湖酒店预订价格【携程酒店】</title></head>"
        f"<body><script>self.__next_f.push({push})</script></body></html>"
    )


def test_collector_parse():
    from app.collector.ctrip import parse_hotel

    hotel = parse_hotel(
        _make_detail_html(),
        "https://hotels.ctrip.com/hotels/detail/?hotelId=888888",
        price=350,
    )
    assert hotel["id"] == "ct-888888"
    assert hotel["name"] == "测试西湖酒店"
    assert hotel["city"] == "杭州"  # 「市」后缀应被去掉，与示例数据城市名对齐
    assert hotel["area"] == "西湖区"
    assert hotel["star"] == 4  # 高档型 → 4
    assert hotel["rating"] == 4.6
    assert hotel["reviewCount"] == 233
    assert hotel["distMetro"] == 850  # 0.85 公里 → 米
    assert "WiFi" in hotel["facilities"]
    assert "免费停车" in hotel["facilities"]
    assert "泳池" in hotel["facilities"]
    assert hotel["price"] == 350
    assert hotel["sourceUrl"].endswith("888888.html")


def test_trip_price_parse():
    from app.collector.ctrip import parse_trip_price

    assert parse_trip_price('...,"priceRange":"From CNY 344",...') == (344, "CNY")
    assert parse_trip_price('"priceRange":"From US$52"') == (374, "USD估算")
    assert parse_trip_price("no price here") == (None, "")


# ---------- 智能体（工具与循环） ----------

def test_agent_tools():
    from app.db.session import SessionLocal
    from app.services.agent import tool_rank_hotels, tool_search_hotels

    with TestClient(app):
        pass  # 确保建表与种子数据

    with SessionLocal() as db:
        found = tool_search_hotels(db, {"city": "杭州市", "budget": 400})
        assert found["count"] >= 3
        ids = [h["id"] for h in found["hotels"]]
        assert ids

        # 预算过紧 → 不再自动放宽，而是把各种放宽方式的代价交给智能体判断
        tight = tool_search_hotels(db, {"city": "杭州", "budget": 100})
        assert tight["count"] < 3
        assert any(k.startswith("预算放宽") for k in tight["relax_options"])

        # 必选设施是真过滤：结果里每家都必须满足，且不满足的酒店已被过滤掉
        all_hz = tool_search_hotels(db, {"city": "杭州"})
        pool = tool_search_hotels(db, {"city": "杭州", "must_have": ["餐厅"]})
        assert 0 < len(pool["hotels"]) < len(all_hz["hotels"])
        assert all(
            any("餐厅" in f for f in h["facilities"]) for h in pool["hotels"]
        )
        assert "满足必选项" in pool["funnel"]

        ranked = tool_rank_hotels(db, {"hotel_ids": ids})
        assert len(ranked["top"]) == 3
        for item in ranked["top"]:
            assert item["score"] > 0
            assert item["dims"] and item["reason"]

        # 换一批：偏移 3 后第一名应变化（候选 >3 时）
        wide = tool_search_hotels(db, {"city": "杭州"})
        wide_ids = [h["id"] for h in wide["hotels"]]
        base = tool_rank_hotels(db, {"hotel_ids": wide_ids})
        rotated = tool_rank_hotels(db, {"hotel_ids": wide_ids, "offset": 3})
        assert rotated["top"][0]["id"] != base["top"][0]["id"]


def test_agent_loop_with_fake_llm(monkeypatch):
    """用假 LLM 模拟「调 search → 调 rank → 出结论」的工具循环。"""
    import json as jsonlib

    from app.db.session import SessionLocal
    from app.services import agent as agent_mod

    calls = {"n": 0}

    def fake_chat(messages):
        calls["n"] += 1
        if calls["n"] == 1:
            args = jsonlib.dumps({"city": "杭州", "budget": 500})
            return {
                "choices": [{"message": {"role": "assistant", "content": None, "tool_calls": [
                    {"id": "call_search", "type": "function",
                     "function": {"name": "search_hotels", "arguments": args}}]}}]
            }
        if calls["n"] == 2:
            tool_msg = next(m for m in reversed(messages) if m["role"] == "tool")
            data = jsonlib.loads(tool_msg["content"])
            ids = [h["id"] for h in data["hotels"]]
            args = jsonlib.dumps({"hotel_ids": ids})
            return {
                "choices": [{"message": {"role": "assistant", "content": None, "tool_calls": [
                    {"id": "call_rank", "type": "function",
                     "function": {"name": "rank_hotels", "arguments": args}}]}}]
            }
        return {"choices": [{"message": {"role": "assistant", "content": "给你推荐这三家，评分与理由都已核对。"}}]}

    monkeypatch.setattr(agent_mod, "_llm_chat", fake_chat)

    with TestClient(app):
        pass

    with SessionLocal() as db:
        outcome = agent_mod.run_agent(
            db,
            slots={"city": "杭州", "budget": 500},
            weights={},
            history=[],
            user_message="去杭州，预算500",
        )
    assert outcome["reply"].startswith("给你推荐")
    assert outcome["recommendations"] and len(outcome["recommendations"]) == 3
    tools = [t["tool"] for t in outcome["trace"] if t["type"] == "tool"]
    # 给出推荐前系统自动核对约束
    assert tools == ["search_hotels", "rank_hotels", "check_constraints"]
    assert all("checks" in h for h in outcome["recommendations"])
    assert outcome["relaxed"] is False


def _fake_llm(script):
    """按脚本依次返回：('tool', name, args) 或 ('text', content)。记录收到的 messages。"""
    import json as jsonlib

    seen = []

    def fake_chat(messages):
        seen.append(list(messages))
        kind, *rest = script[min(len(seen), len(script)) - 1]
        if kind == "tool":
            name, args = rest
            if callable(args):
                args = args(messages)
            return {"choices": [{"message": {"role": "assistant", "content": f"思路：{name}", "tool_calls": [
                {"id": f"call_{len(seen)}", "type": "function",
                 "function": {"name": name, "arguments": jsonlib.dumps(args, ensure_ascii=False)}}]}}]}
        return {"choices": [{"message": {"role": "assistant", "content": rest[0]}}]}

    return fake_chat, seen


def _all_hz_ids(messages):
    from app.db.session import SessionLocal
    from app.models.hotel import HotelSnapshot
    from sqlalchemy import select

    with SessionLocal() as db:
        return {"hotel_ids": list(db.scalars(select(HotelSnapshot.id).where(HotelSnapshot.city == "杭州")))}


def test_agent_self_check_triggers_reflection(monkeypatch):
    """模型无视必选项直接排序 → 系统自检发现不满足 → 把结果交回模型修正。"""
    from app.db.session import SessionLocal
    from app.services import agent as agent_mod

    fake, seen = _fake_llm([
        ("tool", "update_conditions", {"city": "杭州", "must_have": ["泳池"]}),
        ("tool", "rank_hotels", _all_hz_ids),
        ("text", "推荐这三家。"),
        ("text", "如实说明：杭州带泳池的候选不足，已标注缺项。"),
    ])
    monkeypatch.setattr(agent_mod, "_llm_chat", fake)
    with TestClient(app):
        pass
    with SessionLocal() as db:
        outcome = agent_mod.run_agent(db, slots={}, weights={}, history=[], user_message="杭州要泳池")
    assert any("【系统自检】" in (m.get("content") or "") for m in seen[-1])
    assert outcome["reply"].startswith("如实说明")
    assert outcome["slots"]["facilities"] == ["泳池"]
    assert outcome["relaxed"] is True  # 存在不满足项，必须如实标记
    assert any(e.get("text", "").startswith("思路") for e in outcome["trace"] if e["type"] == "thought")


def test_agent_ask_user_ends_turn(monkeypatch):
    from app.db.session import SessionLocal
    from app.services import agent as agent_mod

    fake, seen = _fake_llm([
        ("tool", "ask_user", {"question": "想去哪个城市？", "options": ["杭州", "上海"]}),
        ("text", "不应走到这里"),
    ])
    monkeypatch.setattr(agent_mod, "_llm_chat", fake)
    with TestClient(app):
        pass
    with SessionLocal() as db:
        outcome = agent_mod.run_agent(db, slots={}, weights={}, history=[], user_message="帮我订个酒店")
    assert len(seen) == 1
    assert outcome["reply"] == "想去哪个城市？"
    assert outcome["card"]["options"] == ["杭州", "上海"]
    assert outcome["recommendations"] is None


def test_agent_stream_and_memory(monkeypatch):
    """完整链路：SSE 推送每一步 → 智能体记住偏好 → 下一会话自动带上 → 可一键清除。"""
    import json as jsonlib
    from types import SimpleNamespace

    from app.api import routes_chat
    from app.services import agent as agent_mod

    monkeypatch.setattr(
        routes_chat, "get_settings", lambda: SimpleNamespace(llm_mode="real", deepseek_api_key="test")
    )
    monkeypatch.setattr(
        routes_chat,
        "get_active_llm_config",
        lambda: SimpleNamespace(
            provider="server",
            api_key="test",
            base_url="https://api.deepseek.com",
            model="deepseek-chat",
        ),
    )
    fake, seen = _fake_llm([
        ("tool", "remember_preference", {"likes_facilities": ["含早餐"], "prefer_near_metro": True}),
        ("tool", "update_conditions", {"city": "杭州", "budget": 500}),
        ("tool", "search_hotels", {}),
        ("tool", "rank_hotels", lambda msgs: {"hotel_ids": [
            h["id"] for h in jsonlib.loads(next(m for m in reversed(msgs) if m["role"] == "tool")["content"])["hotels"]
        ], "weights": {"location": 99}}),
        ("text", "已按你的习惯推荐。"),
    ])
    monkeypatch.setattr(agent_mod, "_llm_chat", fake)

    with TestClient(app) as client:
        resp = client.post("/api/chat/stream", json={"message": "我出差都住地铁边，要含早，杭州 500", "client_id": "test-client-1"})
        assert resp.status_code == 200
        events = [jsonlib.loads(line[6:]) for line in resp.text.splitlines() if line.startswith("data: ")]
        steps = [e["data"] for e in events if e["event"] == "step"]
        result = next(e["data"] for e in events if e["event"] == "result")
        assert [s["tool"] for s in steps if s["type"] == "tool"] == [
            "remember_preference", "update_conditions", "search_hotels", "rank_hotels", "check_constraints"
        ]
        assert result["mode"] == "agent"
        assert result["slots"] == {"city": "杭州", "budget": 500}
        assert result["memory"]["prefer_near_metro"] is True
        assert len(result["recommendations"]) == 3
        # 偏好维度按记忆真实计算；权重被限幅
        assert all(h.get("prefComputed") for h in result["recommendations"])

        # 新会话：记忆会出现在智能体上下文里
        seen.clear()
        client.post("/api/chat", json={"message": "再看看", "client_id": "test-client-1"})
        assert "含早餐" in seen[0][1]["content"]

        assert client.get("/api/profile/test-client-1").json()["prefs"]["likes_facilities"] == ["含早餐"]
        assert client.delete("/api/profile/test-client-1").status_code == 204
        assert client.get("/api/profile/test-client-1").json()["prefs"] == {}


def test_rules_pricier_not_cheaper():
    """规则模式回归：「贵一点也行」应放宽预算，不能被误判成压预算。"""
    with TestClient(app) as client:
        first = client.post("/api/chat", json={"message": "去杭州，预算400"}).json()
        second = client.post(
            "/api/chat", json={"session_id": first["session_id"], "message": "贵一点也行"}
        ).json()
        assert second["slots"]["budget"] == 480
        assert second["mode"] == "rules" and second["trace"]


def test_collector_import(tmp_path):
    from app.collector.ctrip import parse_hotel
    from app.collector.importer import import_snapshot

    hotel = parse_hotel(
        _make_detail_html(),
        "https://hotels.ctrip.com/hotels/detail/?hotelId=888888",
        price=350,
    )
    snapshot = {
        "city": "杭州",
        "source": "ctrip",
        "collected_at": "2026-11-24",
        "hotels": [hotel],
    }
    path = tmp_path / "snap.json"
    path.write_text(_json.dumps(snapshot, ensure_ascii=False), encoding="utf-8")

    with TestClient(app) as client:
        stats = import_snapshot(path)
        assert stats["imported"] == 1
        assert stats["updated"] == 0

        from app.db.session import SessionLocal
        from app.models.hotel import HotelSnapshot

        with SessionLocal() as db:
            row = db.get(HotelSnapshot, "ct-888888")
            assert row is not None
            assert row.city == "杭州"
            assert row.source_level == "L1"
            assert row.source_url and row.source_url.endswith("888888.html")
            assert row.collected_at is not None
            data = row.to_dict()
            assert data["sourceUrl"] and data["collectedAt"] == "2026-11-24"
            assert data["star"] == 4

        # 导入后该城市对话仍能正常出推荐（候选池多了一家真实数据）
        resp = client.post("/api/chat", json={"message": "去杭州，预算 400"})
        assert resp.status_code == 200
        assert resp.json()["recommendations"]

        # 再次导入同一快照 → 走更新分支
        stats_update = import_snapshot(path)
        assert stats_update["imported"] == 0 and stats_update["updated"] == 1

        # 缺价格的条目会被跳过并提示
        hotel["price"] = None
        path.write_text(
            _json.dumps({**snapshot, "hotels": [hotel]}, ensure_ascii=False),
            encoding="utf-8",
        )
        stats_skip = import_snapshot(path)
        assert stats_skip["imported"] == 0 and len(stats_skip["skipped"]) == 1


# ---------- 用户账号与会话归属 ----------

def test_user_account_full_lifecycle():
    """完整账号生命周期：注册/重复409/匿名偏好合并/登录/资料修改/会话归属与防越权/改密失效/注销级联清理。"""
    from app.db.session import SessionLocal
    from app.models.profile import ClientProfile

    with TestClient(app) as client:
        # 1) 预设匿名偏好，检验注册时自动并入账号
        with SessionLocal() as db:
            db.merge(
                ClientProfile(
                    client_id="anon-merge-1",
                    prefs={"likes_facilities": ["含早餐"], "prefer_near_metro": True},
                )
            )
            db.commit()

        # 邮箱不合法 & 密码过短
        assert client.post("/api/auth/register", json={"email": "bad", "password": "password123"}).status_code == 422
        assert client.post("/api/auth/register", json={"email": "u1@example.com", "password": "short"}).status_code == 422

        # 正常注册
        reg = client.post(
            "/api/auth/register",
            json={
                "email": "U1@Example.com",
                "password": "Password123",
                "nickname": "小陆",
                "client_id": "anon-merge-1",
            },
        )
        assert reg.status_code == 201
        reg_data = reg.json()
        token1 = reg_data["token"]
        assert reg_data["user"]["email"] == "u1@example.com"
        assert reg_data["user"]["nickname"] == "小陆"
        assert reg_data["user"]["prefs"]["likes_facilities"] == ["含早餐"]
        assert reg_data["user"]["prefs"]["prefer_near_metro"] is True

        # 重复邮箱（忽略大小写）→ 409
        dup = client.post(
            "/api/auth/register",
            json={"email": "u1@example.com", "password": "Password456"},
        )
        assert dup.status_code == 409

        # 登录错误密码 → 401
        bad_login = client.post(
            "/api/auth/login",
            json={"email": "u1@example.com", "password": "wrong-password"},
        )
        assert bad_login.status_code == 401

        # 正常登录
        login = client.post(
            "/api/auth/login",
            json={"email": "u1@example.com", "password": "Password123"},
        )
        assert login.status_code == 200
        h1 = {"Authorization": f"Bearer {login.json()['token']}"}

        # 用户 token 绝对不能访问管理后台
        assert client.get("/api/admin/messages", headers=h1).status_code == 401

        # 读取 & 修改个人资料与偏好
        me = client.get("/api/auth/me", headers=h1)
        assert me.status_code == 200
        assert me.json()["email"] == "u1@example.com"

        updated = client.patch(
            "/api/auth/me",
            headers=h1,
            json={
                "nickname": "陆同学",
                "prefs": {
                    "likes_facilities": ["含早餐", "健身房"],
                    "prefer_near_metro": True,
                    "typical_budget": 450,
                },
            },
        )
        assert updated.status_code == 200
        assert updated.json()["nickname"] == "陆同学"
        assert updated.json()["prefs"]["typical_budget"] == 450

        # 登录态发起对话 → 会话自动归属当前用户且恢复消息包含 recommendations
        chat_resp = client.post(
            "/api/chat",
            headers=h1,
            json={"message": "下周三去杭州西湖，两人，预算 400"},
        )
        assert chat_resp.status_code == 200
        sid = chat_resp.json()["session_id"]

        sessions = client.get("/api/sessions", headers=h1)
        assert sessions.status_code == 200
        s_list = sessions.json()
        assert len(s_list) == 1
        assert s_list[0]["id"] == sid
        assert "杭州" in s_list[0]["title"]
        assert s_list[0]["message_count"] == 2

        msgs = client.get(f"/api/sessions/{sid}/messages", headers=h1)
        assert msgs.status_code == 200
        assert msgs.json()[1]["parsed"]["recommendations"]

        # 第二个用户不能读取、续聊或删除第一个用户的会话（防越权 403）
        reg2 = client.post(
            "/api/auth/register",
            json={"email": "u2@example.com", "password": "Password123"},
        )
        assert reg2.status_code == 201
        h2 = {"Authorization": f"Bearer {reg2.json()['token']}"}
        assert client.get(f"/api/sessions/{sid}/messages", headers=h2).status_code == 403
        assert client.get(f"/api/sessions/{sid}/messages").status_code == 403
        assert client.post("/api/chat", headers=h2, json={"session_id": sid, "message": "便宜一点"}).status_code == 403
        assert client.delete(f"/api/sessions/{sid}", headers=h2).status_code == 403

        # 修改密码：旧 token 立刻失效（401），新 token 可用
        pwd_resp = client.post(
            "/api/auth/password",
            headers=h1,
            json={"old_password": "Password123", "new_password": "NewPassword789"},
        )
        assert pwd_resp.status_code == 200
        new_h1 = {"Authorization": f"Bearer {pwd_resp.json()['token']}"}
        assert client.get("/api/auth/me", headers=h1).status_code == 401
        assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token1}"}).status_code == 401
        assert client.get("/api/auth/me", headers=new_h1).status_code == 200

        # 注销账号：错误密码 400，正确密码 204 且级联清理会话
        assert client.request("DELETE", "/api/auth/account", headers=new_h1, json={"password": "wrong"}).status_code == 400
        assert client.request("DELETE", "/api/auth/account", headers=new_h1, json={"password": "NewPassword789"}).status_code == 204
        assert client.get("/api/auth/me", headers=new_h1).status_code == 401
        assert client.get(f"/api/sessions/{sid}/messages", headers=h2).status_code == 404


def test_ensure_schema_migrates_legacy_sessions_table():
    """验证 ensure_schema 能为旧库 sessions 表幂等补齐 user_id 与 title 列。"""
    from sqlalchemy import create_engine, inspect, text

    from app.db.migrate import ensure_schema

    legacy_db = os.path.join(_tmp, "legacy_sessions.db").replace("\\", "/")
    eng = create_engine(f"sqlite:///{legacy_db}")
    with eng.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE sessions ("
                "id VARCHAR(36) PRIMARY KEY, "
                "slots JSON, weights JSON, batch_offset INTEGER, status VARCHAR(16))"
            )
        )
    ensure_schema(eng)
    # 重复执行应保持幂等不报错
    ensure_schema(eng)
    cols = {c["name"] for c in inspect(eng).get_columns("sessions")}
    assert {"user_id", "title"}.issubset(cols)
    eng.dispose()
