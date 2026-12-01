"""联系我们：公开留言提交 + 管理后台（登录与留言管理）。

管理员鉴权：单口令登录换 HMAC 签名 token（scope=admin，与普通用户 token 严格隔离）。
"""
import re
import secrets

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import issue_admin_token, verify_admin_token
from app.db.session import get_db
from app.models.contact import ContactMessage
from app.schemas.contact import (
    AdminLogin,
    AdminLoginOut,
    ContactCreate,
    MessageItem,
    MessageUpdate,
)

router = APIRouter(prefix="/api", tags=["messages"])

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# ---------- 公开接口 ----------

@router.post("/messages", status_code=201)
def create_message(payload: ContactCreate, db: Session = Depends(get_db)):
    """访客提交留言。蜜罐字段被填写的请求直接静默丢弃（反机器人）。"""
    if payload.website.strip():
        return {"ok": True}  # 机器人：不提示、不入库
    if not EMAIL_RE.match(payload.email.strip()):
        raise HTTPException(status_code=422, detail="邮箱格式不正确")
    content = payload.content.strip()
    if not content:
        raise HTTPException(status_code=422, detail="留言内容不能为空")
    db.add(
        ContactMessage(
            name=payload.name.strip(),
            email=payload.email.strip(),
            content=content,
        )
    )
    db.commit()
    return {"ok": True}


# ---------- 管理员鉴权 ----------

def require_admin(authorization: str | None = Header(default=None)):
    """FastAPI 依赖：校验 Authorization: Bearer <admin_token>。"""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="未登录")
    if not verify_admin_token(authorization.removeprefix("Bearer ").strip()):
        raise HTTPException(status_code=401, detail="登录已过期，请重新登录")


# ---------- 管理接口 ----------

@router.post("/admin/login", response_model=AdminLoginOut)
def admin_login(payload: AdminLogin):
    settings = get_settings()
    if not secrets.compare_digest(payload.password, settings.admin_password):
        raise HTTPException(status_code=401, detail="口令不正确")
    return AdminLoginOut(token=issue_admin_token())


@router.get(
    "/admin/messages",
    response_model=list[MessageItem],
    dependencies=[Depends(require_admin)],
)
def admin_list_messages(
    unread_only: bool = False,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    query = select(ContactMessage).order_by(ContactMessage.id.desc()).limit(min(limit, 500))
    if unread_only:
        query = query.where(ContactMessage.is_read.is_(False))
    rows = db.scalars(query).all()
    return [
        MessageItem(
            id=m.id,
            name=m.name,
            email=m.email,
            content=m.content,
            is_read=bool(m.is_read),
            created_at=m.created_at.strftime("%Y-%m-%d %H:%M") if m.created_at else "",
        )
        for m in rows
    ]


@router.patch(
    "/admin/messages/{message_id}",
    response_model=MessageItem,
    dependencies=[Depends(require_admin)],
)
def admin_update_message(
    message_id: int, payload: MessageUpdate, db: Session = Depends(get_db)
):
    message = db.get(ContactMessage, message_id)
    if message is None:
        raise HTTPException(status_code=404, detail="留言不存在")
    message.is_read = payload.is_read
    db.commit()
    db.refresh(message)
    return MessageItem(
        id=message.id,
        name=message.name,
        email=message.email,
        content=message.content,
        is_read=bool(message.is_read),
        created_at=message.created_at.strftime("%Y-%m-%d %H:%M") if message.created_at else "",
    )


@router.delete(
    "/admin/messages/{message_id}",
    status_code=204,
    dependencies=[Depends(require_admin)],
)
def admin_delete_message(message_id: int, db: Session = Depends(get_db)):
    message = db.get(ContactMessage, message_id)
    if message is None:
        raise HTTPException(status_code=404, detail="留言不存在")
    db.delete(message)
    db.commit()
