"""种子数据与幂等增量同步：导入预置酒店快照或云端扩充酒店列表。

启动时自动执行（表为空才导入），也可手动运行：python -m app.db.seed
"""
from datetime import datetime
import json
import logging
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.paths import bundle_dir
from app.db.session import SessionLocal
from app.models.hotel import HotelSnapshot

logger = logging.getLogger(__name__)

DATA_FILE = bundle_dir() / "app" / "data" / "hotels.json"


def _parse_collected_at(value: Any) -> Optional[datetime]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.replace(tzinfo=None) if value.tzinfo else value
    text = str(value).strip()
    if not text:
        return None
    for parser in (
        lambda s: datetime.strptime(s, "%Y-%m-%d"),
        lambda s: datetime.fromisoformat(s.replace("Z", "+00:00")),
    ):
        try:
            dt = parser(text)
            return dt.replace(tzinfo=None) if dt.tzinfo else dt
        except ValueError:
            continue
    return None


def _pick_int(item: dict, *keys: str, default: int) -> int:
    for key in keys:
        if item.get(key) is not None:
            return int(item[key])
    return default


def upsert_hotels(db: Session, items: list[dict]) -> tuple[int, int]:
    """按 HotelSnapshot.id 幂等写入或更新酒店快照，返回 (added, updated)。"""
    added = 0
    updated = 0
    for item in items:
        hid = str(item.get("id") or "").strip()
        if not hid or item.get("price") is None:
            continue
        values = {
            "city": str(item.get("city") or "").strip(),
            "area": str(item.get("area") or ""),
            "name": str(item.get("name") or ""),
            "star": _pick_int(item, "star", default=0),
            "price": int(item["price"]),
            "rating": float(item.get("rating") or 0),
            "review_count": _pick_int(item, "reviewCount", "review_count", default=0),
            "dist_metro": int(item.get("distMetro") or item.get("dist_metro") or 800),
            "facilities": list(item.get("facilities") or []),
            "facility_fit": _pick_int(item, "facilityFit", "facility_fit", default=75),
            "sentiment": _pick_int(item, "sentiment", default=80),
            "pref_match": _pick_int(item, "prefMatch", "pref_match", default=75),
            "source_level": str(item.get("sourceLevel") or item.get("source_level") or "L4"),
            "source_note": str(item.get("sourceNote") or item.get("source_note") or "示例数据"),
            "source_url": item.get("sourceUrl") or item.get("source_url") or None,
            "collected_at": _parse_collected_at(
                item.get("collectedAt")
                if item.get("collectedAt") is not None
                else item.get("collected_at")
            ),
        }
        existing = db.get(HotelSnapshot, hid)
        if existing is not None:
            for field, val in values.items():
                setattr(existing, field, val)
            updated += 1
        else:
            db.add(HotelSnapshot(id=hid, **values))
            added += 1
    db.commit()
    return added, updated


def seed_hotels() -> int:
    """表为空时导入预置酒店快照；返回本次导入条数（已有数据则返回 0）。"""
    with SessionLocal() as db:
        if db.scalar(select(HotelSnapshot.id).limit(1)) is not None:
            return 0
        data_file = bundle_dir() / "app" / "data" / "hotels.json"
        if not data_file.is_file():
            data_file = DATA_FILE
        hotels = json.loads(data_file.read_text(encoding="utf-8"))
        added, _ = upsert_hotels(db, hotels)
        logger.info("已导入 %d 家预置酒店", added)
        return added


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    count = seed_hotels()
    print(f"seeded {count} hotels")
