"""酒店快照表：存预采集/示例的候选酒店（来源分级标注）。"""
from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class HotelSnapshot(Base):
    __tablename__ = "hotels"

    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    city: Mapped[str] = mapped_column(String(20), index=True)
    area: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(100))
    star: Mapped[int] = mapped_column(Integer)  # 0 = 类别未知
    price: Mapped[int] = mapped_column(Integer)  # 元/晚
    rating: Mapped[float] = mapped_column()
    review_count: Mapped[int] = mapped_column(Integer)
    dist_metro: Mapped[int] = mapped_column(Integer)  # 距地铁（米）
    facilities: Mapped[list] = mapped_column(JSON, default=list)
    facility_fit: Mapped[int] = mapped_column(Integer)  # 设施匹配分（0-100）
    sentiment: Mapped[int] = mapped_column(Integer)  # 点评情感分（0-100）
    pref_match: Mapped[int] = mapped_column(Integer)  # 偏好匹配分（0-100）
    source_level: Mapped[str] = mapped_column(String(8), default="L4")
    source_note: Mapped[str] = mapped_column(String(50), default="示例数据")
    source_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    collected_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    def to_dict(self) -> dict:
        """转成与前端 RecommendCard / 评分引擎一致的 camelCase 结构。"""
        return {
            "id": self.id,
            "city": self.city,
            "area": self.area,
            "name": self.name,
            "star": self.star,
            "price": self.price,
            "rating": self.rating,
            "reviewCount": self.review_count,
            "distMetro": self.dist_metro,
            "facilities": self.facilities or [],
            "facilityFit": self.facility_fit,
            "sentiment": self.sentiment,
            "prefMatch": self.pref_match,
            "sourceLevel": self.source_level,
            "sourceNote": self.source_note,
            "sourceUrl": self.source_url,
            "collectedAt": self.collected_at.strftime("%Y-%m-%d") if self.collected_at else None,
        }
