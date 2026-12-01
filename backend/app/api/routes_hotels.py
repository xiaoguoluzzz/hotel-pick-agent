"""公开只读酒店库元数据与全量目录接口（供桌面端轻量探测与一键热同步）。"""
from datetime import datetime
import threading
import time
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.models.hotel import HotelSnapshot
from app.services.quota import extract_client_ip

router = APIRouter(prefix="/api/hotels", tags=["hotels"])

_CATALOG_WINDOW_SECONDS = 60.0
_CATALOG_MAX_REQUESTS = 10
_catalog_hits: dict[str, list[float]] = {}
_catalog_lock = threading.Lock()


def reset_catalog_rate_limit() -> None:
    """清空内存限流计数（供单元测试重置状态）。"""
    with _catalog_lock:
        _catalog_hits.clear()


def _enforce_catalog_rate_limit(request: Request) -> None:
    mode = getattr(request.app.state, "app_mode", None) or getattr(
        get_settings(), "app_mode", "server"
    )
    if mode == "desktop":
        return
    ip = extract_client_ip(request)
    now = time.monotonic()
    with _catalog_lock:
        cutoff = now - _CATALOG_WINDOW_SECONDS
        bucket = [ts for ts in _catalog_hits.get(ip, []) if ts > cutoff]
        if len(bucket) >= _CATALOG_MAX_REQUESTS:
            _catalog_hits[ip] = bucket
            raise HTTPException(status_code=429, detail="请求过于频繁，请稍后再试")
        bucket.append(now)
        _catalog_hits[ip] = bucket


def _format_collected_date(raw: object) -> Optional[str]:
    if isinstance(raw, datetime):
        return raw.strftime("%Y-%m-%d")
    if isinstance(raw, str) and raw.strip():
        return raw.strip()[:10]
    return None


@router.get("/meta")
def hotels_meta(response: Response, db: Session = Depends(get_db)):
    """返回当前酒店库规模、覆盖城市列表及最新采集日期。"""
    response.headers["Access-Control-Allow-Origin"] = "*"
    total = int(db.scalar(select(func.count()).select_from(HotelSnapshot)) or 0)
    cities = sorted(c for c in db.scalars(select(HotelSnapshot.city).distinct()).all() if c)
    latest_raw = db.scalar(select(func.max(HotelSnapshot.collected_at)))
    return {
        "total": total,
        "cities": cities,
        "latest_collected_at": _format_collected_date(latest_raw),
    }


@router.get("/catalog")
def hotels_catalog(request: Request, db: Session = Depends(get_db)):
    """返回全部候选酒店公开客观快照（server 模式下单 IP 限流）。"""
    _enforce_catalog_rate_limit(request)
    rows = db.scalars(
        select(HotelSnapshot).order_by(HotelSnapshot.city, HotelSnapshot.id)
    ).all()
    sorted_cities = sorted({h.city for h in rows if h.city})
    collected_dates = [h.collected_at for h in rows if h.collected_at is not None]
    latest_str = max(collected_dates).strftime("%Y-%m-%d") if collected_dates else None
    return {
        "total": len(rows),
        "cities": sorted_cities,
        "latest_collected_at": latest_str,
        "hotels": [h.to_dict() for h in rows],
    }
