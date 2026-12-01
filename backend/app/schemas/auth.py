"""用户账号与历史会话的请求 / 响应结构。"""
from typing import Any, Optional

from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    nickname: Optional[str] = Field(default=None, max_length=40)
    client_id: Optional[str] = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=120)
    password: str = Field(min_length=1, max_length=128)
    client_id: Optional[str] = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


class UserOut(BaseModel):
    id: int
    email: str
    nickname: str
    prefs: dict[str, Any] = Field(default_factory=dict)
    session_count: int = 0
    created_at: str = ""


class AuthResponse(BaseModel):
    token: str
    user: UserOut


class ProfileUpdateRequest(BaseModel):
    nickname: Optional[str] = Field(default=None, max_length=40)
    prefs: Optional[dict[str, Any]] = None


class PasswordChangeRequest(BaseModel):
    old_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class AccountDeleteRequest(BaseModel):
    password: str = Field(min_length=1, max_length=128)


class SessionSummaryOut(BaseModel):
    id: str
    title: str
    slots: dict[str, Any] = Field(default_factory=dict)
    message_count: int = 0
    updated_at: str = ""
