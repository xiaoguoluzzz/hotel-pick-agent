"""联系我们：留言提交（公开）与管理员接口的请求 / 返回结构。"""
from typing import Optional

from pydantic import BaseModel, Field


class ContactCreate(BaseModel):
    name: str = Field(default="", max_length=30, description="称呼（可留空）")
    email: str = Field(min_length=3, max_length=120, description="回信邮箱")
    content: str = Field(min_length=1, max_length=2000, description="留言内容")
    website: str = Field(default="", description="蜜罐字段：真人不会填，机器人填了直接丢弃")


class AdminLogin(BaseModel):
    password: str = Field(min_length=1, max_length=200)


class AdminLoginOut(BaseModel):
    token: str


class MessageItem(BaseModel):
    id: int
    name: str
    email: str
    content: str
    is_read: bool
    created_at: str


class MessageUpdate(BaseModel):
    is_read: bool
