"""用户账号接口：注册、登录、查看/修改资料与偏好、改密、注销。"""
import re
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import require_user
from app.core.security import hash_password, issue_user_token, verify_password
from app.db.session import get_db
from app.models.chat import ChatSession
from app.models.profile import ClientProfile
from app.models.user import User
from app.schemas.auth import (
    AccountDeleteRequest,
    AuthResponse,
    LoginRequest,
    PasswordChangeRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    UserOut,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _normalize_email(raw: str) -> str:
    email = raw.strip().lower()
    if not EMAIL_RE.match(email):
        raise HTTPException(status_code=422, detail="邮箱格式不正确")
    return email


def _sanitize_prefs(raw: dict[str, Any]) -> dict[str, Any]:
    """仅保留约定的偏好字段并清洗类型、控制字符与尖括号；传空 dict 表示清空。"""
    from app.services.agent import sanitize_memory_prefs

    return sanitize_memory_prefs(raw)


def _merge_anon_prefs(db: Session, user: User, client_id: Optional[str]) -> None:
    """将浏览器匿名偏好温和并入账号（账号已有项优先，不覆盖已有设置）。"""
    if not client_id:
        return
    anon = db.get(ClientProfile, client_id)
    if not anon or not anon.prefs:
        return
    current = dict(user.prefs or {})
    merged = dict(current)
    anon_fac = anon.prefs.get("likes_facilities")
    if isinstance(anon_fac, list) and anon_fac:
        cur_fac = merged.get("likes_facilities") if isinstance(merged.get("likes_facilities"), list) else []
        merged["likes_facilities"] = list(dict.fromkeys(list(cur_fac) + list(anon_fac)))[:12]
    if "prefer_near_metro" not in merged and anon.prefs.get("prefer_near_metro"):
        merged["prefer_near_metro"] = True
    if "typical_budget" not in merged and anon.prefs.get("typical_budget"):
        merged["typical_budget"] = anon.prefs["typical_budget"]
    if "note" not in merged and anon.prefs.get("note"):
        merged["note"] = anon.prefs["note"]
    user.prefs = _sanitize_prefs(merged)


def _to_user_out(db: Session, user: User) -> UserOut:
    count = (
        db.scalar(
            select(func.count()).select_from(ChatSession).where(ChatSession.user_id == user.id)
        )
        or 0
    )
    return UserOut(
        id=user.id,
        email=user.email,
        nickname=user.nickname or user.email.split("@")[0][:24],
        prefs=dict(user.prefs or {}),
        session_count=int(count),
        created_at=user.created_at.strftime("%Y-%m-%d %H:%M") if user.created_at else "",
    )


@router.post("/register", response_model=AuthResponse, status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = _normalize_email(payload.email)
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise HTTPException(status_code=409, detail="该邮箱已注册，请直接登录")

    nickname = (payload.nickname or "").strip()[:40] or email.split("@")[0][:24]
    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        nickname=nickname,
        prefs={},
        token_version=1,
    )
    _merge_anon_prefs(db, user, payload.client_id)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="该邮箱已注册，请直接登录") from None
    db.refresh(user)
    token = issue_user_token(user.id, user.token_version)
    return AuthResponse(token=token, user=_to_user_out(db, user))


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = _normalize_email(payload.email)
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="邮箱或密码错误")

    if not user.prefs and payload.client_id:
        _merge_anon_prefs(db, user, payload.client_id)
        db.commit()
        db.refresh(user)

    token = issue_user_token(user.id, user.token_version)
    return AuthResponse(token=token, user=_to_user_out(db, user))


@router.get("/me", response_model=UserOut)
def get_me(user: User = Depends(require_user), db: Session = Depends(get_db)):
    return _to_user_out(db, user)


@router.patch("/me", response_model=UserOut)
def update_me(
    payload: ProfileUpdateRequest,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    if payload.nickname is not None:
        cleaned = payload.nickname.strip()[:40]
        if not cleaned:
            raise HTTPException(status_code=422, detail="昵称不能为空")
        user.nickname = cleaned
    if payload.prefs is not None:
        user.prefs = _sanitize_prefs(payload.prefs)
    db.commit()
    db.refresh(user)
    return _to_user_out(db, user)


@router.post("/password", response_model=AuthResponse)
def change_password(
    payload: PasswordChangeRequest,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.old_password, user.password_hash):
        raise HTTPException(status_code=400, detail="当前密码不正确")
    if payload.old_password == payload.new_password:
        raise HTTPException(status_code=400, detail="新密码不能与当前密码相同")
    user.password_hash = hash_password(payload.new_password)
    user.token_version = (user.token_version or 1) + 1
    db.commit()
    db.refresh(user)
    token = issue_user_token(user.id, user.token_version)
    return AuthResponse(token=token, user=_to_user_out(db, user))


@router.delete("/account", status_code=204)
def delete_account(
    payload: AccountDeleteRequest,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=400, detail="密码不正确，无法注销账号")
    db.delete(user)
    db.commit()
