"""官网在线版每日免费对话额度统计与防绕过校验服务。"""
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.quota import DailyQuota

DOWNLOAD_URL = "/downloads/HotelPick-Desktop-Win64.zip"
_TRUSTED_PROXY_HOSTS = ("127.0.0.1", "::1", "localhost")


def beijing_today_str() -> str:
    """返回北京时间（UTC+8）当日日期字符串 YYYY-MM-DD。"""
    return (datetime.now(timezone.utc) + timedelta(hours=8)).strftime("%Y-%m-%d")


def extract_client_ip(request: Request) -> str:
    """提取真实客户端 IP：仅信任本机回环（本地 Nginx 反代）转发的 X-Real-IP / X-Forwarded-For。"""
    direct = ((request.client.host if request.client else "") or "unknown").strip() or "unknown"
    if direct in _TRUSTED_PROXY_HOSTS:
        real_ip = (request.headers.get("x-real-ip") or "").strip()
        if real_ip:
            return real_ip[:64]
        xff = (request.headers.get("x-forwarded-for") or "").strip()
        if xff:
            first = xff.split(",")[0].strip()
            if first:
                return first[:64]
    return direct[:64]


def get_quota_status(
    db: Session,
    client_ip: str,
    user_id: Optional[int],
    mode_override: Optional[str] = None,
) -> dict:
    """查询当前客户端 IP 与（可选）登录用户的今日配额状态。"""
    settings = get_settings()
    mode = mode_override or getattr(settings, "app_mode", "server")
    limit = int(getattr(settings, "daily_free_chat_limit", 5))
    if mode == "desktop" or limit <= 0:
        return {
            "enabled": False,
            "limit": None,
            "used": 0,
            "remaining": None,
            "download_url": DOWNLOAD_URL,
        }

    keys = [f"ip:{client_ip}"] + ([f"user:{user_id}"] if user_id is not None else [])
    rows = db.scalars(
        select(DailyQuota).where(
            DailyQuota.quota_date == beijing_today_str(),
            DailyQuota.scope_key.in_(keys),
        )
    ).all()
    used = max([r.used_count for r in rows], default=0)
    return {
        "enabled": True,
        "limit": limit,
        "used": used,
        "remaining": max(0, limit - used),
        "download_url": DOWNLOAD_URL,
    }


def check_quota_or_raise(
    db: Session,
    client_ip: str,
    user_id: Optional[int],
    mode_override: Optional[str] = None,
) -> None:
    """执行对话前校验今日配额；超额时立即抛出 HTTP 429 并附桌面版下载引导。"""
    st = get_quota_status(db, client_ip, user_id, mode_override=mode_override)
    if st["enabled"] and st["used"] >= st["limit"]:
        raise HTTPException(
            status_code=429,
            detail={
                "message": (
                    f"今日在线免费体验额度（{st['limit']} 次/天）已用完。"
                    "欢迎免费下载 Windows 桌面独立版，填入自己的大模型 API Key 即可不限次数使用。"
                ),
                "code": "QUOTA_EXCEEDED",
                "limit": st["limit"],
                "used": st["used"],
                "download_url": DOWNLOAD_URL,
            },
        )


def consume_quota(
    db: Session,
    client_ip: str,
    user_id: Optional[int],
    mode_override: Optional[str] = None,
) -> None:
    """对话执行成功后，对 IP 与（若已登录）账号双维度累计 +1。"""
    settings = get_settings()
    mode = mode_override or getattr(settings, "app_mode", "server")
    limit = int(getattr(settings, "daily_free_chat_limit", 5))
    if mode == "desktop" or limit <= 0:
        return

    today = beijing_today_str()
    keys = list(
        dict.fromkeys(
            [f"ip:{client_ip}"] + ([f"user:{user_id}"] if user_id is not None else [])
        )
    )
    for key in keys:
        row = db.get(DailyQuota, (today, key))
        if row is None:
            db.add(DailyQuota(quota_date=today, scope_key=key, used_count=1))
        else:
            row.used_count = (row.used_count or 0) + 1
    db.commit()
