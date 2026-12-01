"""匿名用户长期偏好（智能体的跨会话记忆）。

client_id 由浏览器本地随机生成，不关联任何身份信息；用户可随时一键清除。
"""
from datetime import datetime

from sqlalchemy import JSON, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ClientProfile(Base):
    __tablename__ = "client_profiles"

    client_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    prefs: Mapped[dict] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
