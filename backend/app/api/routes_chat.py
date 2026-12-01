"""对话接口：健康检查、发消息（智能体 / 规则降级双模式）、流式推送（含心跳、断连中止与增量输出）、账号历史会话、偏好记忆。"""
import asyncio
import json
import logging
import threading
from typing import Callable, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.api.deps import get_optional_user, require_user
from app.core.config import get_settings
from app.db import session as db_session
from app.db.session import get_db
from app.models.chat import ChatMessage, ChatSession
from app.models.hotel import HotelSnapshot
from app.models.profile import ClientProfile
from app.models.user import User
from app.schemas.auth import SessionSummaryOut
from app.schemas.chat import ChatRequest, ChatResponse, MessageOut
from app.services import agent, llm
from app.services.llm_config import get_active_llm_config
from app.services.quota import (
    check_quota_or_raise,
    consume_quota,
    extract_client_ip,
    get_quota_status,
)
from app.services.recommend import LOCATION_WEIGHT_CAP, adjust_kind, build_recommendations
from app.services.scoring import DEFAULT_WEIGHTS

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["chat"])

Emit = Optional[Callable[[dict], None]]


def _make_title(text_msg: str) -> str:
    clean = " ".join((text_msg or "").split())
    return clean[:32] + ("…" if len(clean) > 32 else "")


def _recent_history(
    db: Session, session_id: str, before_id: int, limit: int = 8
) -> list[tuple[str, str]]:
    """取当前消息之前的最近几条对话，作为智能体的上下文。"""
    rows = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id, ChatMessage.id < before_id)
        .order_by(ChatMessage.id.desc())
        .limit(limit)
    ).all()
    return [(m.role, m.content) for m in reversed(rows)]


def _last_turn_context(db: Session, session_id: str, before_id: int) -> tuple[list[str], list[dict]]:
    """读取上一轮助手消息中的推荐 id 与推荐精简详情，供多轮对比/追问与「换一批」使用。"""
    row = db.scalars(
        select(ChatMessage)
        .where(
            ChatMessage.session_id == session_id,
            ChatMessage.role == "assistant",
            ChatMessage.id < before_id,
        )
        .order_by(ChatMessage.id.desc())
        .limit(1)
    ).first()
    if not row or not isinstance(row.parsed, dict):
        return [], []
    shown_ids = list(row.parsed.get("recommendation_ids") or [])
    last_recs = [h for h in (row.parsed.get("recommendations") or []) if isinstance(h, dict)]
    return shown_ids, last_recs


def _last_shown_ids(db: Session, session_id: str, before_id: int) -> list[str]:
    """上一轮推荐过的酒店 id（「换一批」时由智能体自行排除）。"""
    shown_ids, _ = _last_turn_context(db, session_id, before_id)
    return shown_ids


def merge_slots(current: dict, delta: dict) -> dict:
    """把本条消息解析出的槽位合并进会话的完整槽位（设施取并集）。"""
    merged = {**current}
    for key, value in delta.items():
        if key == "facilities" and isinstance(value, list):
            merged["facilities"] = list(
                dict.fromkeys((merged.get("facilities") or []) + value)
            )
        elif value not in (None, ""):
            merged[key] = value
    return merged


def _summary(slots: dict) -> str:
    """把槽位拼成一句中文摘要，用于结果回复。"""
    parts = [slots.get("city") or ""]
    if slots.get("area"):
        parts.append(slots["area"])
    if slots.get("guests"):
        parts.append(f"{slots['guests']} 人")
    if slots.get("budget"):
        parts.append(f"预算 ≤ ¥{slots['budget']}/晚")
    if slots.get("facilities"):
        parts.append("要求：" + "、".join(slots["facilities"]))
    return "，".join(p for p in parts if p)


def _results_reply(slots: dict, kind: str | None, pool_size: int, relaxed: bool) -> str:
    if kind == "cheap":
        base = f"好，预算上限压到 ¥{slots.get('budget')}/晚，已重新评分。"
    elif kind == "pricier":
        base = f"好，预算放宽到 ¥{slots.get('budget')}/晚，已重新评分。"
    elif kind == "metro":
        base = "位置权重上调、价格权重相应下调，已重新评分。"
    elif kind == "batch":
        base = "换一批：取次优备选，已轮换清单。"
    else:
        base = f"条件齐了：{_summary(slots)}。{pool_size} 家候选进入六维评分，给你 Top 3，每家都有得分明细和推荐理由。"
    if relaxed:
        base += " 满足预算的候选不足 3 家，已按次优备选补齐。"
    return base


def _load_profile(db: Session, client_id: Optional[str]) -> Optional[ClientProfile]:
    return db.get(ClientProfile, client_id) if client_id else None


def _run_rules(db: Session, session: ChatSession, message: str, emit: Emit) -> dict:
    """规则降级模式：固定管线（解析 → 调整 → 过滤 → 评分）。步骤同样推送给前端，如实标注为规则模式。"""
    trace: list[dict] = []

    def step(tool: str, label: str, summary: str) -> None:
        event = {"type": "tool", "step": len(trace), "tool": tool, "label": label, "summary": summary, "mode": "rules"}
        trace.append(event)
        if emit:
            emit(event)

    db_cities = [c for c in db.scalars(select(HotelSnapshot.city).distinct()).all() if c]
    result = llm.parse(message, session.slots or {}, extra_cities=db_cities)
    merged = merge_slots(session.slots or {}, result.get("slots") or {})
    weights = dict(session.weights or DEFAULT_WEIGHTS)
    step("parse", "规则解析", "识别条件：" + (_summary(merged) or "暂未识别到城市"))

    kind = adjust_kind(message) if result["intent"] == "adjust_query" else None
    if kind == "cheap":
        base = merged.get("budget") or 380
        merged["budget"] = max(120, round(base * 0.85 / 10) * 10)
        session.batch_offset = 0
    elif kind == "pricier":
        base = merged.get("budget") or 380
        merged["budget"] = round(base * 1.2 / 10) * 10
        session.batch_offset = 0
    elif kind == "metro":
        weights["location"] = min(LOCATION_WEIGHT_CAP, weights.get("location", 0) + 15)
        weights["price"] = max(5, weights.get("price", 0) - 5)
    elif kind == "batch":
        session.batch_offset = (session.batch_offset or 0) + 3
    if kind:
        step("adjust", "调整", {"cheap": "下调预算", "pricier": "放宽预算", "metro": "提高位置权重", "batch": "轮换下一批"}[kind])

    session.slots = merged
    session.weights = weights

    recommendations = None
    relaxed = False
    reply = result["reply"]
    if merged.get("city"):
        hotels = [
            h.to_dict()
            for h in db.scalars(select(HotelSnapshot).where(HotelSnapshot.city == merged["city"])).all()
        ]
        if hotels:
            recommendations, relaxed = build_recommendations(
                hotels, weights, merged, offset=session.batch_offset or 0
            )
            step("rank_hotels", "六维评分", f"{len(hotels)} 家参与评分，取前三")
            reply = _results_reply(merged, kind, len(hotels), relaxed)
    return {
        "intent": result["intent"],
        "reply": reply,
        "recommendations": recommendations,
        "relaxed": relaxed,
        "trace": trace,
        "card": None,
        "parsed": result,
    }


def _effective_mode(request: Optional[Request] = None) -> str:
    if request is not None:
        state_mode = getattr(request.app.state, "app_mode", None)
        if state_mode:
            return str(state_mode)
    return getattr(get_settings(), "app_mode", "server")


def _resolve_active_llm_cfg(mode: str):
    if mode == "desktop":
        try:
            return get_active_llm_config(mode_override="desktop")
        except TypeError:
            return get_active_llm_config()
    return get_active_llm_config()


def _prepare_desktop_and_quota(
    db: Session,
    req: ChatRequest,
    request: Request,
    user_id: Optional[int],
) -> tuple[str, str]:
    mode = _effective_mode(request)
    client_ip = extract_client_ip(request)
    if mode == "desktop":
        req.client_id = req.client_id or "desktop-local"
        if get_settings().llm_mode != "mock" and _resolve_active_llm_cfg(mode) is None:
            raise HTTPException(
                status_code=400,
                detail={
                    "message": "请先点击右上角「API 设置」填写你的大模型 API Key。",
                    "code": "API_KEY_REQUIRED",
                },
            )
    check_quota_or_raise(db, client_ip, user_id, mode_override=mode)
    return mode, client_ip


def handle_chat(
    db: Session,
    req: ChatRequest,
    emit: Emit = None,
    user_id: Optional[int] = None,
    mode_override: Optional[str] = None,
    emit_delta: Emit = None,
    cancel_event: Optional[threading.Event] = None,
) -> ChatResponse:
    """核心对话逻辑：智能体优先，首轮故障自动降级为规则管线；支持取消中止；全程落库。"""
    if req.session_id:
        session = db.get(ChatSession, req.session_id)
        if session is None:
            raise HTTPException(status_code=404, detail="会话不存在")
        if session.user_id is not None and session.user_id != user_id:
            raise HTTPException(status_code=403, detail="无权访问该会话")
        if not session.title:
            session.title = _make_title(req.message)
    else:
        session = ChatSession(user_id=user_id, title=_make_title(req.message))
        db.add(session)
        db.flush()

    user_msg = ChatMessage(session_id=session.id, role="user", content=req.message)
    db.add(user_msg)
    db.flush()

    user_row = db.get(User, user_id) if user_id is not None else None
    profile_row = None if user_row is not None else _load_profile(db, req.client_id)
    active_prefs = (user_row.prefs if user_row is not None else (profile_row.prefs if profile_row else None))

    settings = get_settings()
    effective_mode = mode_override or getattr(settings, "app_mode", "server")
    use_agent = settings.llm_mode != "mock" and _resolve_active_llm_cfg(effective_mode) is not None

    outcome = None
    mode = "rules"
    if use_agent:
        shown_ids, last_recs = _last_turn_context(db, session.id, before_id=user_msg.id)
        try:
            raw = agent.run_agent(
                db,
                slots=session.slots or {},
                weights=session.weights or DEFAULT_WEIGHTS,
                history=_recent_history(db, session.id, before_id=user_msg.id),
                user_message=req.message,
                profile=active_prefs,
                shown_ids=shown_ids,
                last_recommendations=last_recs,
                on_event=emit,
                on_delta=emit_delta,
                cancel_event=cancel_event,
                mode_override=effective_mode,
            )
            session.slots = raw["slots"]
            session.weights = raw["weights"]
            if raw["profile_dirty"]:
                if user_row is not None:
                    user_row.prefs = dict(raw["profile"] or {})
                    active_prefs = user_row.prefs
                elif req.client_id:
                    if profile_row is None:
                        profile_row = ClientProfile(client_id=req.client_id, prefs={})
                        db.add(profile_row)
                    profile_row.prefs = dict(raw["profile"] or {})
                    active_prefs = profile_row.prefs
            outcome = {**raw, "intent": "agent", "parsed": None}
            mode = "agent"
        except agent.AgentCancelledError:
            db.rollback()
            raise
        except Exception as exc:  # noqa: BLE001 —— 首轮异常回退规则管线
            logger.warning("Agent 执行失败，回退规则管线：%s", exc)
            if emit:
                emit({"type": "notice", "text": "智能体暂时不可用，已切换到规则模式"})

    if cancel_event is not None and cancel_event.is_set():
        db.rollback()
        raise agent.AgentCancelledError("客户端已断开，放弃落库")

    if outcome is None:
        outcome = _run_rules(db, session, req.message, emit)
        if emit_delta and outcome.get("reply"):
            agent._emit_progressive_deltas(outcome["reply"], emit_delta)

    if cancel_event is not None and cancel_event.is_set():
        db.rollback()
        raise agent.AgentCancelledError("客户端已断开，放弃落库")

    recommendations = outcome["recommendations"]
    db.add(
        ChatMessage(
            session_id=session.id,
            role="assistant",
            content=outcome["reply"],
            parsed={
                **(outcome.get("parsed") or {}),
                "mode": mode,
                "recommendation_ids": [h["id"] for h in recommendations or []],
                "recommendations": recommendations,
                "relaxed": bool(outcome["relaxed"]),
                "card": outcome.get("card"),
                "agent_trace": outcome["trace"],
                "agent_usage": outcome.get("usage"),
            },
        )
    )
    db.commit()

    return ChatResponse(
        session_id=session.id,
        mode=mode,
        intent=outcome["intent"],
        slots=session.slots or {},
        reply=outcome["reply"],
        recommendations=recommendations,
        relaxed=outcome["relaxed"],
        card=outcome.get("card"),
        trace=outcome["trace"],
        memory=active_prefs or None,
        usage=outcome.get("usage"),
    )


@router.get("/health")
def health(db: Session = Depends(get_db)):
    """健康检查：确认服务活着、数据库连得上。"""
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


@router.get("/quota")
def quota_info(
    request: Request,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """查询当前客户端与（可选）登录用户的今日在线免费对话额度。"""
    mode = _effective_mode(request)
    client_ip = extract_client_ip(request)
    return get_quota_status(db, client_ip, user.id if user else None, mode_override=mode)


@router.post("/chat", response_model=ChatResponse)
def chat(
    req: ChatRequest,
    request: Request,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """一次性返回完整结果（含 trace）。"""
    user_id = user.id if user else None
    mode, client_ip = _prepare_desktop_and_quota(db, req, request, user_id)
    resp = handle_chat(db, req, user_id=user_id, mode_override=mode)
    consume_quota(db, client_ip, user_id, mode_override=mode)
    return resp


@router.post("/chat/stream")
def chat_stream(
    req: ChatRequest,
    request: Request,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """SSE 流式接口：实时推送 step（思路/工具/自检）、delta（回复文本增量）、`: ping` 心跳与最终 result。

    客户端中途断开连接时自动置位 cancel_event 中止后台智能体循环，且不扣减当日额度。
    事件格式：`data: {"event": "step" | "delta" | "result" | "error", "data": {...}}`
    """
    user_id = user.id if user else None
    mode, client_ip = _prepare_desktop_and_quota(db, req, request, user_id)
    heartbeat_sec = max(0.05, float(getattr(get_settings(), "sse_heartbeat_seconds", 15.0)))
    # 立即释放请求级读事务，避免 SQLite 下阻塞后台线程写事务
    db.close()

    async def stream():
        loop = asyncio.get_running_loop()
        async_q: "asyncio.Queue[Optional[dict]]" = asyncio.Queue()
        cancel_event = threading.Event()

        def push(item: Optional[dict]) -> None:
            if cancel_event.is_set() and item is not None:
                return
            try:
                loop.call_soon_threadsafe(async_q.put_nowait, item)
            except RuntimeError:
                cancel_event.set()

        def worker() -> None:
            worker_db = db_session.SessionLocal()
            try:
                resp = handle_chat(
                    worker_db,
                    req,
                    emit=lambda e: push({"event": "step", "data": e}),
                    emit_delta=lambda d: push({"event": "delta", "data": d}),
                    user_id=user_id,
                    mode_override=mode,
                    cancel_event=cancel_event,
                )
                if cancel_event.is_set():
                    worker_db.rollback()
                    return
                consume_quota(worker_db, client_ip, user_id, mode_override=mode)
                push({"event": "result", "data": resp.model_dump()})
            except agent.AgentCancelledError:
                worker_db.rollback()
                logger.debug("流式连接已断开，已中止智能体执行并跳过配额扣减")
            except HTTPException as exc:
                push({"event": "error", "data": {"status": exc.status_code, "detail": exc.detail}})
            except Exception as exc:  # noqa: BLE001
                logger.exception("流式对话失败")
                push({"event": "error", "data": {"status": 500, "detail": str(exc)}})
            finally:
                worker_db.close()
                try:
                    loop.call_soon_threadsafe(async_q.put_nowait, None)
                except RuntimeError:
                    pass

        threading.Thread(target=worker, daemon=True).start()
        poll_slice = min(0.25, heartbeat_sec)
        idle_elapsed = 0.0

        try:
            while True:
                try:
                    item = await asyncio.wait_for(async_q.get(), timeout=poll_slice)
                    idle_elapsed = 0.0
                    if item is None:
                        break
                    yield f"data: {json.dumps(item, ensure_ascii=False, default=str)}\n\n"
                except asyncio.TimeoutError:
                    if await request.is_disconnected():
                        cancel_event.set()
                        break
                    idle_elapsed += poll_slice
                    if idle_elapsed + 1e-9 >= heartbeat_sec:
                        idle_elapsed = 0.0
                        yield ": ping\n\n"
        finally:
            cancel_event.set()

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/sessions", response_model=list[SessionSummaryOut])
def list_sessions(
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    """获取当前登录用户的历史会话列表（按更新时间倒序，最多 50 条）。"""
    rows = db.scalars(
        select(ChatSession)
        .where(ChatSession.user_id == user.id)
        .order_by(ChatSession.updated_at.desc(), ChatSession.created_at.desc())
        .limit(50)
    ).all()
    if not rows:
        return []
    session_ids = [s.id for s in rows]
    counts = dict(
        db.execute(
            select(ChatMessage.session_id, func.count(ChatMessage.id))
            .where(ChatMessage.session_id.in_(session_ids))
            .group_by(ChatMessage.session_id)
        ).all()
    )
    return [
        SessionSummaryOut(
            id=s.id,
            title=s.title or _summary(s.slots or {}) or "新的选店对话",
            slots=s.slots or {},
            message_count=int(counts.get(s.id, 0)),
            updated_at=s.updated_at.strftime("%Y-%m-%d %H:%M") if s.updated_at else "",
        )
        for s in rows
    ]


@router.get("/sessions/{session_id}/messages", response_model=list[MessageOut])
def list_messages(
    session_id: str,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """查一次会话的全部历史消息（顺序返回）。"""
    session = db.get(ChatSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    if session.user_id is not None and (user is None or session.user_id != user.id):
        raise HTTPException(status_code=403, detail="无权查看该会话")
    rows = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.id)
    ).all()
    return [MessageOut(role=m.role, content=m.content, parsed=m.parsed) for m in rows]


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(
    session_id: str,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    """删除本人的一条历史会话。"""
    session = db.get(ChatSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    if session.user_id != user.id:
        raise HTTPException(status_code=403, detail="无权删除该会话")
    db.delete(session)
    db.commit()


@router.get("/profile/{client_id}")
def get_profile(client_id: str, db: Session = Depends(get_db)):
    """查看匿名访客的长期偏好。"""
    row = db.get(ClientProfile, client_id)
    return {"client_id": client_id, "prefs": row.prefs if row else {}}


@router.delete("/profile/{client_id}", status_code=204)
def delete_profile(client_id: str, db: Session = Depends(get_db)):
    """一键清除匿名访客的长期偏好。"""
    row = db.get(ClientProfile, client_id)
    if row:
        db.delete(row)
        db.commit()
