"""桌面独立版（BYOK + 本地路径 + 动态酒店库同步）与在线配额核心单元测试。"""
import os
import sys
import tempfile
from pathlib import Path

_tmp = tempfile.mkdtemp()
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_tmp}/test_smoke.db".replace("\\", "/"))
os.environ.setdefault("LLM_MODE", "mock")
os.environ.setdefault("ADMIN_PASSWORD", "test-pass-123")
os.environ.setdefault("DAILY_FREE_CHAT_LIMIT", "0")

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.core import paths  # noqa: E402
from app.core.config import Settings, get_settings  # noqa: E402
from app.db.seed import upsert_hotels  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models.hotel import HotelSnapshot  # noqa: E402
from app.services.llm_config import (  # noqa: E402
    PRESET_PROVIDERS,
    get_active_llm_config,
    load_desktop_llm_file,
    mask_api_key,
    normalize_base_url,
    save_desktop_llm_config,
)


def test_paths_respect_env_override(tmp_path, monkeypatch):
    # 默认源码态：is_frozen 为 False，bundle_dir 指向 backend/
    assert paths.is_frozen() is False
    expected_backend = Path(__file__).resolve().parents[1]
    assert paths.bundle_dir() == expected_backend
    assert (paths.bundle_dir() / "app" / "data" / "hotels.json").is_file()

    # HOTELPICK_DATA_DIR 覆盖优先且自动创建目录
    custom_data = tmp_path / "custom_user_data"
    monkeypatch.setenv("HOTELPICK_DATA_DIR", str(custom_data))
    resolved = paths.user_data_dir()
    assert resolved == custom_data.resolve()
    assert resolved.is_dir()

    # 模拟 PyInstaller 打包态（无环境变量覆盖时走 <exe_dir>/data 与 _MEIPASS）
    monkeypatch.delenv("HOTELPICK_DATA_DIR", raising=False)
    fake_meipass = tmp_path / "_internal"
    fake_exe_dir = tmp_path / "dist_app"
    fake_meipass.mkdir(parents=True, exist_ok=True)
    fake_exe_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(fake_meipass), raising=False)
    monkeypatch.setattr(sys, "executable", str(fake_exe_dir / "酒店优选智能体.exe"))

    assert paths.is_frozen() is True
    assert paths.bundle_dir() == fake_meipass
    assert paths.user_data_dir() == (fake_exe_dir / "data").resolve()
    assert (fake_exe_dir / "data").is_dir()

    # 验证 desktop 模式下未显式设置 DATABASE_URL 时自动回落到本地 SQLite
    monkeypatch.setenv("HOTELPICK_DATA_DIR", str(custom_data))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    desktop_settings = Settings(_env_file=None, app_mode="desktop")
    assert desktop_settings.effective_database_url == f"sqlite:///{(custom_data.resolve() / 'hotelpick.db').as_posix()}"


def test_llm_config_normalize_save_mask_and_active_resolution(tmp_path, monkeypatch):
    try:
        monkeypatch.setenv("HOTELPICK_DATA_DIR", str(tmp_path))

        # URL 归一化与预设厂商字典
        assert {"deepseek", "qwen", "kimi", "glm", "custom"}.issubset(PRESET_PROVIDERS.keys())
        assert normalize_base_url("") == "https://api.deepseek.com"
        assert normalize_base_url("  https://api.deepseek.com/chat/completions/  ") == "https://api.deepseek.com"
        assert normalize_base_url("https://dashscope.aliyuncs.com/compatible-mode/v1/") == (
            "https://dashscope.aliyuncs.com/compatible-mode/v1"
        )

        # 密钥脱敏规则
        assert mask_api_key("") == ""
        assert mask_api_key("short123") == "****"
        assert mask_api_key("sk-test-1234567890") == "sk-t****7890"

        # server 模式：从环境变量读取（LLM_* 优先，兼容 DEEPSEEK_*）
        monkeypatch.setattr(
            "app.services.llm_config.get_settings",
            lambda: Settings(
                _env_file=None,
                app_mode="server",
                llm_api_key="",
                deepseek_api_key="",
            ),
        )
        assert get_active_llm_config() is None

        monkeypatch.setattr(
            "app.services.llm_config.get_settings",
            lambda: Settings(
                _env_file=None,
                app_mode="server",
                llm_api_key="sk-server-abcdef123456",
                llm_base_url="https://api.moonshot.cn/v1/chat/completions",
                llm_model="moonshot-v1-8k",
                deepseek_api_key="sk-fallback-ignored",
            ),
        )
        srv_cfg = get_active_llm_config()
        assert srv_cfg is not None
        assert srv_cfg.provider == "server"
        assert srv_cfg.api_key == "sk-server-abcdef123456"
        assert srv_cfg.base_url == "https://api.moonshot.cn/v1"
        assert srv_cfg.model == "moonshot-v1-8k"

        # desktop 模式：未保存本地文件且无 env key 时返回 None；有 env key 时回退读取
        monkeypatch.setattr(
            "app.services.llm_config.get_settings",
            lambda: Settings(
                _env_file=None,
                app_mode="desktop",
                llm_api_key="",
                deepseek_api_key="",
            ),
        )
        assert load_desktop_llm_file() == {}
        assert get_active_llm_config() is None

        import pytest
        from app.services import agent as agent_mod

        with pytest.raises(RuntimeError, match="未配置大模型 API Key"):
            agent_mod._llm_chat([{"role": "user", "content": "hi"}])

        monkeypatch.setattr(
            "app.services.llm_config.get_settings",
            lambda: Settings(
                _env_file=None,
                app_mode="desktop",
                deepseek_api_key="sk-env-fallback-9999",
            ),
        )
        fallback_cfg = get_active_llm_config()
        assert fallback_cfg is not None
        assert fallback_cfg.api_key == "sk-env-fallback-9999"

        # desktop 模式：保存配置后优先读取 llm_config.json，且空 api_key 更新时保留原密钥
        saved = save_desktop_llm_config(
            provider="qwen",
            api_key="sk-test-1234567890",
            base_url="https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
            model="qwen-plus",
        )
        assert saved.provider == "qwen"
        assert saved.base_url == "https://dashscope.aliyuncs.com/compatible-mode/v1"
        assert saved.model == "qwen-plus"

        updated = save_desktop_llm_config(
            provider="qwen",
            api_key="",
            base_url="https://dashscope.aliyuncs.com/compatible-mode/v1/",
            model="qwen-max",
        )
        assert updated.api_key == "sk-test-1234567890"
        assert updated.model == "qwen-max"

        desk_cfg = get_active_llm_config()
        assert desk_cfg is not None
        assert desk_cfg.provider == "qwen"
        assert desk_cfg.api_key == "sk-test-1234567890"
        assert desk_cfg.base_url == "https://dashscope.aliyuncs.com/compatible-mode/v1"
        assert desk_cfg.model == "qwen-max"
    finally:
        get_settings.cache_clear()


def test_upsert_hotels_preserves_metadata_and_enables_new_city_chat():
    sz_hotels = [
        {
            "id": "sz-test-1",
            "city": "深圳",
            "area": "南山区·深圳湾",
            "name": "深圳湾海景测试酒店",
            "star": 4,
            "price": 460,
            "rating": 4.8,
            "reviewCount": 1680,
            "distMetro": 240,
            "facilities": ["WiFi", "含早餐", "健身房"],
            "facilityFit": 88,
            "sentiment": 90,
            "prefMatch": 85,
            "sourceLevel": "L1",
            "sourceNote": "携程公开页实采",
            "sourceUrl": "https://hotels.ctrip.com/hotels/900001.html",
            "collectedAt": "2026-11-29",
        },
        {
            "id": "sz-test-2",
            "city": "深圳",
            "area": "南山区·科技园",
            "name": "科技园轻居测试酒店",
            "star": 4,
            "price": 390,
            "rating": 4.7,
            "reviewCount": 950,
            "distMetro": 310,
            "facilities": ["WiFi", "含早餐", "免费停车"],
            "sourceLevel": "L1",
            "sourceNote": "携程公开页实采",
            "sourceUrl": "https://hotels.ctrip.com/hotels/900002.html",
            "collectedAt": "2026-11-29T10:30:00",
        },
        {
            "id": "sz-test-3",
            "city": "深圳",
            "area": "南山区·后海",
            "name": "后海悦享测试酒店",
            "star": 3,
            "price": 330,
            "rating": 4.6,
            "review_count": 620,
            "dist_metro": 420,
            "facilities": ["WiFi", "近地铁"],
        },
    ]

    with TestClient(app) as client:
        with SessionLocal() as db:
            # 清理可能残留的测试 id，保证可重复运行
            for item in sz_hotels:
                existing = db.get(HotelSnapshot, item["id"])
                if existing:
                    db.delete(existing)
            db.commit()

            added, updated = upsert_hotels(db, sz_hotels)
            assert added == 3 and updated == 0

            row1 = db.get(HotelSnapshot, "sz-test-1")
            assert row1 is not None
            d1 = row1.to_dict()
            assert d1["sourceLevel"] == "L1"
            assert d1["sourceNote"] == "携程公开页实采"
            assert d1["sourceUrl"] == "https://hotels.ctrip.com/hotels/900001.html"
            assert d1["collectedAt"] == "2026-11-29"

            row3 = db.get(HotelSnapshot, "sz-test-3")
            assert row3 is not None
            assert row3.facility_fit == 75
            assert row3.sentiment == 80
            assert row3.pref_match == 75
            assert row3.source_level == "L4"

            # 再次 upsert 同一批但修改价格，应走更新而非重复新增
            sz_hotels[0]["price"] = 440
            added2, updated2 = upsert_hotels(db, [sz_hotels[0]])
            assert added2 == 0 and updated2 == 1
            db.expire_all()
            assert db.scalar(select(HotelSnapshot.price).where(HotelSnapshot.id == "sz-test-1")) == 440

        # 对话接口（含规则降级模式）应自动识别新同步的城市「深圳」并返回推荐
        resp = client.post(
            "/api/chat",
            json={"message": "去深圳南山区住两晚，预算500"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["slots"]["city"] == "深圳"
        assert body["slots"]["budget"] == 500
        recs = body["recommendations"]
        assert recs is not None and len(recs) == 3
        assert all(r["city"] == "深圳" and r["price"] <= 500 for r in recs)


def test_daily_quota_5_turns_and_ip_user_antibypass(monkeypatch):
    from sqlalchemy import delete

    from app.models.quota import DailyQuota
    from app.models.user import User

    quota_settings = Settings(
        _env_file=None,
        app_mode="server",
        llm_mode="mock",
        daily_free_chat_limit=5,
        admin_password="test-pass-123",
    )
    monkeypatch.setattr("app.services.quota.get_settings", lambda: quota_settings)
    monkeypatch.setattr("app.api.routes_chat.get_settings", lambda: quota_settings)

    ip1_headers = {"X-Real-IP": "203.0.113.10"}

    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        with SessionLocal() as db:
            db.execute(delete(DailyQuota))
            existing_u = db.scalar(select(User).where(User.email == "quota-user@example.com"))
            if existing_u:
                db.delete(existing_u)
            db.commit()

        try:
            # 初始配额应为 5/5
            q0 = client.get("/api/quota", headers=ip1_headers)
            assert q0.status_code == 200
            assert q0.json() == {
                "enabled": True,
                "limit": 5,
                "used": 0,
                "remaining": 5,
                "download_url": "/downloads/HotelPick-Desktop-Win64.zip",
            }

            # 1~3 次：游客态从同一 IP 发起 3 轮对话
            for i in range(3):
                r = client.post(
                    "/api/chat",
                    headers=ip1_headers,
                    json={"message": f"去杭州住一晚，预算400（第{i + 1}次）"},
                )
                assert r.status_code == 200

            q3 = client.get("/api/quota", headers=ip1_headers).json()
            assert q3["used"] == 3 and q3["remaining"] == 2

            # 非回环直连伪造 X-Real-IP 不得被信任（应按真实直连 IP 计费，而非读取 203.0.113.10）
            with TestClient(app, client=("198.51.100.88", 50000)) as external_client:
                ext_q = external_client.get("/api/quota", headers=ip1_headers).json()
                assert ext_q["used"] == 0 and ext_q["remaining"] == 5

            # 同 IP 注册账号后继续发起 2 轮登录态对话（覆盖普通接口与 SSE 流式接口）
            reg = client.post(
                "/api/auth/register",
                headers=ip1_headers,
                json={
                    "email": "quota-user@example.com",
                    "password": "Password123",
                    "nickname": "限流测试",
                },
            )
            assert reg.status_code == 201
            token = reg.json()["token"]
            auth_ip1_headers = {**ip1_headers, "Authorization": f"Bearer {token}"}

            r4 = client.post(
                "/api/chat",
                headers=auth_ip1_headers,
                json={"message": "去杭州，预算420"},
            )
            assert r4.status_code == 200

            r5 = client.post(
                "/api/chat/stream",
                headers=auth_ip1_headers,
                json={"message": "去杭州，预算450"},
            )
            assert r5.status_code == 200
            assert '"event": "result"' in r5.text

            # 此时该 IP 已累计 5 次（账号本身累计 2 次），剩余额度应为 0
            q5 = client.get("/api/quota", headers=auth_ip1_headers).json()
            assert q5["used"] == 5 and q5["remaining"] == 0

            # 第 6 次：同 IP 登录态被拦截 429 QUOTA_EXCEEDED（含 /api/chat 与 /api/chat/stream）
            r6 = client.post(
                "/api/chat",
                headers=auth_ip1_headers,
                json={"message": "再来一次"},
            )
            assert r6.status_code == 429
            detail6 = r6.json()["detail"]
            assert detail6["code"] == "QUOTA_EXCEEDED"
            assert detail6["limit"] == 5
            assert detail6["used"] == 5
            assert detail6["download_url"] == "/downloads/HotelPick-Desktop-Win64.zip"

            r6_stream = client.post(
                "/api/chat/stream",
                headers=auth_ip1_headers,
                json={"message": "流式再来一次"},
            )
            assert r6_stream.status_code == 429
            assert r6_stream.json()["detail"]["code"] == "QUOTA_EXCEEDED"

            # 防绕过 1：退出登录回到游客态，同 IP 依然 429
            r6_guest = client.post(
                "/api/chat",
                headers=ip1_headers,
                json={"message": "退出登录再试一次"},
            )
            assert r6_guest.status_code == 429
            assert r6_guest.json()["detail"]["code"] == "QUOTA_EXCEEDED"

            # 防绕过 2：该账号切换到新 IP 用满账号自身 5 次后，再换第 3 个新 IP 依然按账号拦截 429
            auth_ip2_headers = {"X-Real-IP": "203.0.113.11", "Authorization": f"Bearer {token}"}
            for i in range(3):  # 账号此前已用 2 次，再发 3 次达到账号维度 5 次
                resp_ok = client.post(
                    "/api/chat",
                    headers=auth_ip2_headers,
                    json={"message": f"换网络继续查杭州预算400（补足账号第{i + 3}次）"},
                )
                assert resp_ok.status_code == 200

            auth_ip3_headers = {"X-Real-IP": "203.0.113.12", "Authorization": f"Bearer {token}"}
            q_ip3 = client.get("/api/quota", headers=auth_ip3_headers).json()
            assert q_ip3["used"] == 5 and q_ip3["remaining"] == 0

            r_user_blocked = client.post(
                "/api/chat",
                headers=auth_ip3_headers,
                json={"message": "再换第三个 IP 试图绕过"},
            )
            assert r_user_blocked.status_code == 429
            assert r_user_blocked.json()["detail"]["code"] == "QUOTA_EXCEEDED"
        finally:
            with SessionLocal() as db:
                db.execute(delete(DailyQuota))
                existing_u = db.scalar(select(User).where(User.email == "quota-user@example.com"))
                if existing_u:
                    db.delete(existing_u)
                db.commit()


def test_hotels_meta_and_catalog_endpoints():
    from app.api.routes_hotels import reset_catalog_rate_limit

    reset_catalog_rate_limit()
    try:
        with TestClient(app, client=("127.0.0.1", 50000)) as client:
            with SessionLocal() as db:
                expected_rows = db.scalars(
                    select(HotelSnapshot).order_by(HotelSnapshot.city, HotelSnapshot.id)
                ).all()
                expected_total = len(expected_rows)
                expected_cities = sorted({h.city for h in expected_rows if h.city})

            meta_resp = client.get("/api/hotels/meta")
            assert meta_resp.status_code == 200
            meta = meta_resp.json()
            assert meta["total"] == expected_total
            assert meta["cities"] == expected_cities
            assert meta["latest_collected_at"] is None or len(meta["latest_collected_at"]) == 10

            headers = {"X-Real-IP": "198.51.100.55"}
            cat_resp = client.get("/api/hotels/catalog", headers=headers)
            assert cat_resp.status_code == 200
            cat = cat_resp.json()
            assert cat["total"] == expected_total
            assert cat["cities"] == expected_cities
            assert len(cat["hotels"]) == expected_total
            assert {"id", "city", "name", "price", "rating", "facilities"}.issubset(
                cat["hotels"][0].keys()
            )

            # server 模式下单 IP 每 60 秒最多 10 次 catalog 请求（前面已请求 1 次，再请求 9 次成功，第 11 次 429）
            for _ in range(9):
                assert client.get("/api/hotels/catalog", headers=headers).status_code == 200
            blocked = client.get("/api/hotels/catalog", headers=headers)
            assert blocked.status_code == 429
    finally:
        reset_catalog_rate_limit()


def test_server_app_does_not_expose_desktop_routes():
    from app.main import create_app

    server_app = create_app("server")
    with TestClient(server_app) as client:
        assert client.get("/api/desktop/status").status_code == 404
        assert client.put("/api/desktop/llm-config", json={"api_key": "sk-123"}).status_code == 404
        assert client.post("/api/desktop/sync-hotels").status_code == 404


def test_desktop_mode_full_lifecycle(tmp_path, monkeypatch):
    import httpx

    from app.main import create_app

    monkeypatch.setenv("HOTELPICK_DATA_DIR", str(tmp_path))

    # 阶段 1：llm_mode="auto" 且无任何预置 API Key 时，必须提示 API_KEY_REQUIRED (HTTP 400)
    auto_settings = Settings(
        _env_file=None,
        app_mode="desktop",
        llm_mode="auto",
        llm_api_key="",
        deepseek_api_key="",
        daily_free_chat_limit=5,
        catalog_sync_base_url="http://121.40.53.43",
    )
    monkeypatch.setattr("app.services.llm_config.get_settings", lambda: auto_settings)
    monkeypatch.setattr("app.api.routes_desktop.get_settings", lambda: auto_settings)
    monkeypatch.setattr("app.api.routes_chat.get_settings", lambda: auto_settings)
    monkeypatch.setattr("app.services.quota.get_settings", lambda: auto_settings)

    desktop_app = create_app("desktop")
    with TestClient(desktop_app) as client:
        st0 = client.get("/api/desktop/status")
        assert st0.status_code == 200
        st0_data = st0.json()
        assert st0_data["app_mode"] == "desktop"
        assert st0_data["has_api_key"] is False
        assert st0_data["api_key_masked"] == ""

        no_key_chat = client.post("/api/chat", json={"message": "去杭州住一晚"})
        assert no_key_chat.status_code == 400
        assert no_key_chat.json()["detail"]["code"] == "API_KEY_REQUIRED"

        no_key_stream = client.post("/api/chat/stream", json={"message": "去杭州住一晚"})
        assert no_key_stream.status_code == 400
        assert no_key_stream.json()["detail"]["code"] == "API_KEY_REQUIRED"

        # 空 API Key 保存应报错 400
        bad_save = client.put(
            "/api/desktop/llm-config",
            json={"provider": "deepseek", "api_key": "   ", "base_url": "", "model": ""},
        )
        assert bad_save.status_code == 400

        # 保存有效 LLM 配置并验证脱敏回显
        save_resp = client.put(
            "/api/desktop/llm-config",
            json={
                "provider": "deepseek",
                "api_key": "sk-desktop-1234567890",
                "base_url": "https://api.deepseek.com/chat/completions/",
                "model": "deepseek-chat",
            },
        )
        assert save_resp.status_code == 200
        saved_body = save_resp.json()
        assert saved_body == {
            "has_api_key": True,
            "provider": "deepseek",
            "base_url": "https://api.deepseek.com",
            "model": "deepseek-chat",
            "api_key_masked": "sk-d****7890",
        }

        st1 = client.get("/api/desktop/status").json()
        assert st1["has_api_key"] is True
        assert st1["api_key_masked"] == "sk-d****7890"
        assert st1["base_url"] == "https://api.deepseek.com"

        # 测试连通性探测：200 成功 + 401 无效密钥处理
        def fake_post_ok(url, **kwargs):
            assert url == "https://api.deepseek.com/chat/completions"
            assert kwargs["headers"]["Authorization"] == "Bearer sk-desktop-1234567890"
            return httpx.Response(200, json={"choices": [{"message": {"content": "pong"}}]})

        monkeypatch.setattr("app.api.routes_desktop.httpx.post", fake_post_ok)
        probe_ok = client.post(
            "/api/desktop/test-llm",
            json={"provider": "deepseek", "api_key": "", "base_url": "", "model": "deepseek-chat"},
        )
        assert probe_ok.status_code == 200
        assert probe_ok.json()["ok"] is True
        assert isinstance(probe_ok.json()["latency_ms"], int)
        assert probe_ok.json()["model"] == "deepseek-chat"

        def fake_post_401(url, **kwargs):
            return httpx.Response(401, json={"error": {"message": "invalid api key"}})

        monkeypatch.setattr("app.api.routes_desktop.httpx.post", fake_post_401)
        probe_401 = client.post(
            "/api/desktop/test-llm",
            json={"provider": "deepseek", "api_key": "sk-bad-key-0000", "base_url": "", "model": ""},
        )
        assert probe_401.status_code == 400
        assert "API Key 无效或已过期" in probe_401.json()["detail"]

        # 保存桌面本机长期偏好
        prefs_resp = client.put(
            "/api/desktop/prefs",
            json={
                "prefs": {
                    "likes_facilities": ["含早餐", "近地铁"],
                    "prefer_near_metro": True,
                    "typical_budget": 420,
                    "note": "安静高楼层",
                }
            },
        )
        assert prefs_resp.status_code == 200
        assert prefs_resp.json()["prefs"]["typical_budget"] == 420
        assert client.get("/api/desktop/status").json()["prefs"]["note"] == "安静高楼层"

        # 测试从云端热同步新城市「西安」（3 家酒店）
        xian_hotels = [
            {
                "id": "xa-test-1",
                "city": "西安",
                "area": "雁塔区·大雁塔",
                "name": "西安大雁塔文化测试酒店",
                "star": 4,
                "price": 380,
                "rating": 4.8,
                "reviewCount": 1320,
                "distMetro": 220,
                "facilities": ["WiFi", "含早餐", "近地铁"],
                "facilityFit": 86,
                "sentiment": 89,
                "prefMatch": 84,
                "sourceLevel": "L1",
                "sourceNote": "携程公开页实采",
                "sourceUrl": "https://hotels.ctrip.com/hotels/910001.html",
                "collectedAt": "2026-11-29",
            },
            {
                "id": "xa-test-2",
                "city": "西安",
                "area": "碑林区·钟楼",
                "name": "西安钟楼古韵测试酒店",
                "star": 4,
                "price": 350,
                "rating": 4.7,
                "reviewCount": 980,
                "distMetro": 180,
                "facilities": ["WiFi", "含早餐"],
                "facilityFit": 82,
                "sentiment": 86,
                "prefMatch": 80,
                "sourceLevel": "L1",
                "sourceNote": "携程公开页实采",
                "sourceUrl": "https://hotels.ctrip.com/hotels/910002.html",
                "collectedAt": "2026-11-29",
            },
            {
                "id": "xa-test-3",
                "city": "西安",
                "area": "曲江新区",
                "name": "西安曲江轻居测试酒店",
                "star": 3,
                "price": 290,
                "rating": 4.6,
                "reviewCount": 640,
                "distMetro": 340,
                "facilities": ["WiFi", "免费停车"],
                "facilityFit": 78,
                "sentiment": 84,
                "prefMatch": 78,
                "sourceLevel": "L1",
                "sourceNote": "携程公开页实采",
                "sourceUrl": "https://hotels.ctrip.com/hotels/910003.html",
                "collectedAt": "2026-11-29",
            },
        ]
        with SessionLocal() as db:
            for item in xian_hotels:
                old = db.get(HotelSnapshot, item["id"])
                if old:
                    db.delete(old)
            db.commit()

        def fake_get_catalog(url, **kwargs):
            assert url == "http://121.40.53.43/api/hotels/catalog"
            return httpx.Response(200, json={"total": 3, "cities": ["西安"], "hotels": xian_hotels})

        monkeypatch.setattr("app.api.routes_desktop.httpx.get", fake_get_catalog)
        sync_resp = client.post("/api/desktop/sync-hotels")
        assert sync_resp.status_code == 200
        sync_data = sync_resp.json()
        assert sync_data["ok"] is True
        assert sync_data["added"] == 3
        assert "西安" in sync_data["cities"]
        assert "西安" in client.get("/api/desktop/status").json()["cities"]

        # 阶段 2：切到 llm_mode="mock" 且保留 daily_free_chat_limit=5，验证桌面端不限次数（连续 6 次全部成功）
        mock_desktop_settings = Settings(
            _env_file=None,
            app_mode="desktop",
            llm_mode="mock",
            daily_free_chat_limit=5,
            catalog_sync_base_url="http://121.40.53.43",
        )
        monkeypatch.setattr("app.services.llm_config.get_settings", lambda: mock_desktop_settings)
        monkeypatch.setattr("app.api.routes_desktop.get_settings", lambda: mock_desktop_settings)
        monkeypatch.setattr("app.api.routes_chat.get_settings", lambda: mock_desktop_settings)
        monkeypatch.setattr("app.services.quota.get_settings", lambda: mock_desktop_settings)

        q_desk = client.get("/api/quota").json()
        assert q_desk["enabled"] is False
        assert q_desk["limit"] is None

        created_session_ids: list[str] = []
        prompts = [
            "去西安住两晚，预算400",
            "去杭州住一晚，预算400",
            "去上海住一晚，预算500",
            "去北京住一晚，预算500",
            "去成都住一晚，预算400",
            "去广州住一晚，预算450",
        ]
        for idx, msg in enumerate(prompts):
            c_resp = client.post("/api/chat", json={"message": msg})
            assert c_resp.status_code == 200, f"desktop turn {idx + 1} failed: {c_resp.text}"
            c_body = c_resp.json()
            created_session_ids.append(c_body["session_id"])
            if idx == 0:
                assert c_body["slots"]["city"] == "西安"
                assert c_body["recommendations"] and len(c_body["recommendations"]) == 3
                assert all(h["city"] == "西安" and h["price"] <= 400 for h in c_body["recommendations"])

        # 验证本地会话列表查询与单条删除
        sess_resp = client.get("/api/desktop/sessions")
        assert sess_resp.status_code == 200
        sess_ids = {s["id"] for s in sess_resp.json()}
        assert set(created_session_ids).issubset(sess_ids)

        for sid in created_session_ids:
            del_resp = client.delete(f"/api/desktop/sessions/{sid}")
            assert del_resp.status_code == 204
        assert client.delete(f"/api/desktop/sessions/{created_session_ids[0]}").status_code == 404

        # 验证外部链接安全打开（仅允许 http/https，拒绝本地路径或伪协议）
        opened_urls: list[str] = []
        monkeypatch.setattr("app.api.routes_desktop.webbrowser.open", lambda u: opened_urls.append(u) or True)
        ok_ext = client.post("/api/desktop/open-external", json={"url": "https://hotels.ctrip.com/hotels/910001.html"})
        assert ok_ext.status_code == 200 and opened_urls == ["https://hotels.ctrip.com/hotels/910001.html"]
        bad_ext = client.post("/api/desktop/open-external", json={"url": "file:///C:/Windows/System32/calc.exe"})
        assert bad_ext.status_code == 400

    # 阶段 3：验证 desktop_static 存在时自动挂载 GET / 与静态资源且不遮挡 /api/*
    fake_bundle = tmp_path / "bundle_root"
    static_dir = fake_bundle / "app" / "desktop_static"
    assets_dir = static_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    (static_dir / "desktop.html").write_text("<!doctype html><title>DesktopWorkbench</title>", encoding="utf-8")
    (assets_dir / "app.js").write_text("console.log('desktop');", encoding="utf-8")

    monkeypatch.setattr("app.main.bundle_dir", lambda: fake_bundle)
    bundled_desktop_app = create_app("desktop")
    with TestClient(bundled_desktop_app) as static_client:
        root_html = static_client.get("/")
        assert root_html.status_code == 200
        assert "DesktopWorkbench" in root_html.text
        asset_js = static_client.get("/assets/app.js")
        assert asset_js.status_code == 200
        assert "console.log('desktop')" in asset_js.text
        assert static_client.get("/api/desktop/status").status_code == 200
        assert static_client.get("/api/hotels/meta").status_code == 200


