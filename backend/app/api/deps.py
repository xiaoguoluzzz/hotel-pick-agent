"""FastAPI 用户鉴权依赖（支持强制登录与可选登录双模式）。"""
from typing import Optional

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.core.security import verify_user_token
from app.db.session import get_db
from app.models.user import User


def get_optional_user(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> Optional[User]:
    """解析可选 Bearer Token：未传返回 None（游客态）；传了但无效/过期返回 401。"""
    if not authorization:
        return None
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="登录凭证格式不正确")
    token = authorization.removeprefix("Bearer ").strip()
    payload = verify_user_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="登录已过期，请重新登录")
    user = db.get(User, payload["sub"])
    if user is None or user.token_version != payload["ver"]:
        raise HTTPException(status_code=401, detail="登录状态已失效，请重新登录")
    return user


def require_user(user: Optional[User] = Depends(get_optional_user)) -> User:
    """强制要求已登录用户。"""
    if user is None:
        raise HTTPException(status_code=401, detail="请先登录")
    return user
