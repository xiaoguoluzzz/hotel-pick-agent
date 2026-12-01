"""快照导入：把采集生成的 JSON 写入 hotels 表（按 id 幂等 upsert）。"""
import json
import logging
from datetime import datetime
from pathlib import Path

from sqlalchemy import delete

from app.db.session import SessionLocal
from app.models.hotel import HotelSnapshot

logger = logging.getLogger(__name__)


def import_snapshot(path: str | Path, replace_city_l4: bool = False) -> dict:
    """导入一个快照文件。返回 {imported, updated, skipped} 统计。

    - 缺价格的酒店跳过（评分需要价格，先记下、补价后再导）
    - replace_city_l4=True 时，先删除该城市全部 L4 示例酒店，让真实数据接管
    """
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    city = data.get("city") or ""
    collected = data.get("collected_at") or ""
    hotels = data.get("hotels") or []

    imported = updated = 0
    skipped: list[tuple[str, str]] = []

    with SessionLocal() as db:
        if replace_city_l4 and city:
            db.execute(
                delete(HotelSnapshot).where(
                    HotelSnapshot.city == city,
                    HotelSnapshot.source_level == "L4",
                )
            )
        for hotel in hotels:
            price = hotel.get("price")
            if not price:
                skipped.append((hotel.get("name") or hotel.get("id") or "?", "缺价格"))
                continue
            price_part = hotel.get("priceNote") or "价格人工核对"
            values = {
                "city": hotel.get("city") or city,
                "area": hotel.get("area") or "",
                "name": hotel["name"],
                "star": int(hotel.get("star") or 0),
                "price": int(price),
                "rating": float(hotel.get("rating") or 0),
                "review_count": int(hotel.get("reviewCount") or 0),
                "dist_metro": int(hotel.get("distMetro") or 800),
                "facilities": hotel.get("facilities") or [],
                # 设施/情感/偏好三项为规则估算（无点评文本），界面按来源标注
                "facility_fit": int(hotel.get("facilityFit") or 70),
                "sentiment": int(hotel.get("sentiment") or 60),
                "pref_match": int(hotel.get("prefMatch") or 60),
                "source_level": "L1",
                "source_note": f"携程公开页实采于 {collected} · {price_part}",
                "source_url": hotel.get("sourceUrl"),
                "collected_at": _parse_date(collected),
            }
            existing = db.get(HotelSnapshot, hotel["id"])
            if existing:
                for key, value in values.items():
                    setattr(existing, key, value)
                updated += 1
            else:
                db.add(HotelSnapshot(id=hotel["id"], **values))
                imported += 1
        db.commit()

    for name, reason in skipped:
        logger.warning("跳过 %s：%s", name, reason)
    return {"imported": imported, "updated": updated, "skipped": skipped}


def _parse_date(value: str) -> datetime | None:
    try:
        return datetime.strptime(value, "%Y-%m-%d")
    except (TypeError, ValueError):
        return None
