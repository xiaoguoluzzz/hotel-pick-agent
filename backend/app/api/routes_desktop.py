"""桌面独立版专属本地管理接口（仅在 APP_MODE=desktop 下挂载，绝不在云端暴露）。"""
import time
from typing import Any, Optional
from urllib.parse import urlparse
import webbrowser

from fastapi import APIRouter, Body, Depends, HTTPException
import httpx
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.routes_auth import _sanitize_prefs
from app.api.routes_chat import _summary
from app.core.config import get_settings
from app.db.seed import upsert_hotels
from app.db.session import get_db
from app.models.chat import ChatMessage, ChatSession
from app.models.hotel import HotelSnapshot
from app.models.profile import ClientProfile
from app.schemas.auth import SessionSummaryOut
from app.services.llm_config import (
    DEFAULT_MODEL,
    DEFAULT_PROVIDER,
    PRESET_PROVIDERS,
    get_active_llm_config,
    load_desktop_llm_file,
    mask_api_key,
    normalize_base_url,
    save_desktop_llm_config,
)

router = APIRouter(prefix="/api/desktop", tags=["desktop"])

DESKTOP_CLIENT_ID = "desktop-local"


class DesktopLLMConfigRequest(BaseModel):
    provider: str = "deepseek"
    api_key: Optional[str] = None
    base_url: str = ""
    model: str = ""


class SyncHotelsRequest(BaseModel):
    base_url: Optional[str] = None


class DesktopPrefsRequest(BaseModel):
    prefs: dict[str, Any] = Field(default_factory=dict)


class OpenExternalRequest(BaseModel):
    url: str


def _hotel_stats(db: Session) -> tuple[int, list[str]]:
    total = int(db.scalar(select(func.count()).select_from(HotelSnapshot)) or 0)
    cities = sorted(c for c in db.scalars(select(HotelSnapshot.city).distinct()).all() if c)
    return total, cities


@router.get("/status")
def desktop_status(db: Session = Depends(get_db)):
    """返回桌面端运行态：API 配置（密钥脱敏）、本地酒店规模与本机长期偏好。"""
    file_data = load_desktop_llm_file()
    active_cfg = get_active_llm_config(mode_override="desktop")

    provider = (
        active_cfg.provider
        if active_cfg
        else (str(file_data.get("provider") or "").strip() or DEFAULT_PROVIDER)
    )
    base_url = (
        active_cfg.base_url
        if active_cfg
        else normalize_base_url(str(file_data.get("base_url") or ""))
    )
    model = (
        active_cfg.model
        if active_cfg
        else (str(file_data.get("model") or "").strip() or DEFAULT_MODEL)
    )
    api_key_masked = mask_api_key(active_cfg.api_key) if active_cfg else ""

    total, cities = _hotel_stats(db)
    profile_row = db.get(ClientProfile, DESKTOP_CLIENT_ID)
    prefs = dict(profile_row.prefs or {}) if profile_row else {}

    return {
        "app_mode": "desktop",
        "has_api_key": bool(active_cfg and active_cfg.api_key),
        "provider": provider,
        "base_url": base_url,
        "model": model,
        "api_key_masked": api_key_masked,
        "presets": PRESET_PROVIDERS,
        "hotel_count": total,
        "cities": cities,
        "sync_base_url": get_settings().catalog_sync_base_url,
        "prefs": prefs,
    }


@router.put("/llm-config")
def update_desktop_llm_config(req: DesktopLLMConfigRequest):
    """保存桌面端大模型配置到本机用户数据目录。"""
    incoming_key = (req.api_key or "").strip()
    existing_key = str(load_desktop_llm_file().get("api_key") or "").strip()
    if not incoming_key and not existing_key:
        raise HTTPException(status_code=400, detail="请填写有效的 API Key")

    cfg = save_desktop_llm_config(
        provider=req.provider,
        api_key=req.api_key,
        base_url=req.base_url,
        model=req.model,
    )
    if not cfg.api_key:
        raise HTTPException(status_code=400, detail="请填写有效的 API Key")

    return {
        "has_api_key": True,
        "provider": cfg.provider,
        "base_url": cfg.base_url,
        "model": cfg.model,
        "api_key_masked": mask_api_key(cfg.api_key),
    }


@router.post("/test-llm")
def test_desktop_llm(req: DesktopLLMConfigRequest):
    """发送极简探测请求测试用户的 API Key、Base URL 与 Model 连通性。"""
    key = (req.api_key or "").strip() or str(load_desktop_llm_file().get("api_key") or "").strip()
    if not key:
        raise HTTPException(status_code=400, detail="请先输入 API Key")

    base_url = normalize_base_url(req.base_url)
    model = (req.model or "").strip() or "deepseek-chat"

    t0 = time.perf_counter()
    try:
        resp = httpx.post(
            f"{base_url}/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": model,
                "messages": [{"role": "user", "content": "ping"}],
                "max_tokens": 5,
            },
            timeout=20.0,
        )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=400,
            detail="连接模型服务失败或超时，请检查网络与接口地址",
        ) from exc

    elapsed_ms = max(1, int(round((time.perf_counter() - t0) * 1000)))
    if resp.status_code == 200:
        return {"ok": True, "latency_ms": elapsed_ms, "model": model}

    if resp.status_code == 401:
        msg = "API Key 无效或已过期，请核对密钥"
    elif resp.status_code == 402:
        msg = "该 API 账户余额不足"
    elif resp.status_code == 404:
        msg = "接口地址或模型名称不存在，请核对 Base URL 与 Model"
    else:
        msg = f"模型接口返回错误（HTTP {resp.status_code}）"
    raise HTTPException(status_code=400, detail=msg)


@router.post("/sync-hotels")
def sync_desktop_hotels(
    req: Optional[SyncHotelsRequest] = Body(default=None),
    db: Session = Depends(get_db),
):
    """从云端公开酒店目录拉取最新快照并幂等同步至本机 SQLite。"""
    sync_base = (
        req.base_url if req and req.base_url else get_settings().catalog_sync_base_url
    ).strip().rstrip("/")
    try:
        resp = httpx.get(f"{sync_base}/api/hotels/catalog", timeout=30.0)
        if resp.status_code != 200:
            raise HTTPException(
                status_code=502,
                detail=f"同步云端酒店库失败：云端返回 HTTP {resp.status_code}",
            )
        payload = resp.json()
        hotels = payload.get("hotels") if isinstance(payload, dict) else None
        if not isinstance(hotels, list):
            raise ValueError("返回数据缺少 hotels 列表")
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"同步云端酒店库失败：{exc}") from exc

    added, updated = upsert_hotels(db, hotels)
    total, cities = _hotel_stats(db)
    return {
        "ok": True,
        "added": added,
        "updated": updated,
        "total": total,
        "cities": cities,
    }


@router.put("/prefs")
def update_desktop_prefs(
    req: DesktopPrefsRequest,
    db: Session = Depends(get_db),
):
    """更新或清空桌面本机长期偏好（绑定固定 client_id=desktop-local）。"""
    clean_prefs = _sanitize_prefs(req.prefs)
    row = db.get(ClientProfile, DESKTOP_CLIENT_ID)
    if row is None:
        row = ClientProfile(client_id=DESKTOP_CLIENT_ID, prefs=clean_prefs)
        db.add(row)
    else:
        row.prefs = clean_prefs
    db.commit()
    db.refresh(row)
    return {"prefs": dict(row.prefs or {})}


@router.get("/sessions", response_model=list[SessionSummaryOut])
def list_desktop_sessions(db: Session = Depends(get_db)):
    """获取本机全部历史会话列表（按更新时间倒序，最多 100 条）。"""
    rows = db.scalars(
        select(ChatSession)
        .order_by(ChatSession.updated_at.desc(), ChatSession.created_at.desc())
        .limit(100)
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


@router.delete("/sessions/{session_id}", status_code=204)
def delete_desktop_session(session_id: str, db: Session = Depends(get_db)):
    """删除本机指定历史会话。"""
    session = db.get(ChatSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    db.delete(session)
    db.commit()


@router.post("/open-external")
def open_external_url(req: OpenExternalRequest):
    """在系统默认浏览器打开外部 http/https 链接（如酒店详情来源页），保持独立桌面窗口不被顶替。"""
    raw = (req.url or "").strip()
    parsed = urlparse(raw)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        raise HTTPException(status_code=400, detail="仅允许打开有效的 http/https 外部链接")
    webbrowser.open(raw)
    return {"ok": True}
