"""接口的请求 / 返回结构（Pydantic 自动校验）。"""
from typing import Any, Optional

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    session_id: Optional[str] = Field(default=None, description="会话 ID，首次对话留空")
    message: str = Field(min_length=1, max_length=2000, description="用户这句话")
    client_id: Optional[str] = Field(
        default=None,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
        description="浏览器本地生成的匿名标识，用于跨会话记住偏好；不传则不记忆",
    )


class ChatResponse(BaseModel):
    session_id: str
    mode: str = Field(default="rules", description="agent=智能体自主决策；rules=规则降级模式")
    intent: str = Field(description="agent / new_query / adjust_query / ask_help / chitchat")
    slots: dict[str, Any] = Field(description="合并后的完整槽位（条件）")
    reply: str = Field(description="给用户看的回复或澄清追问")
    recommendations: Optional[list[dict[str, Any]]] = Field(
        default=None, description="Top3 推荐（含六维得分、推荐理由与约束核对结果），条件不足时为空"
    )
    relaxed: bool = Field(default=False, description="推荐中是否存在不满足原始条件的酒店")
    card: Optional[dict[str, Any]] = Field(
        default=None, description="智能体向用户提问 / 确认卡：{kind, question, options, conditions}"
    )
    trace: list[dict[str, Any]] = Field(default_factory=list, description="智能体每一步的思路与工具调用")
    memory: Optional[dict[str, Any]] = Field(default=None, description="当前记住的长期偏好")
    usage: Optional[dict[str, Any]] = Field(default=None, description="本轮大模型调用统计（次数、Token、耗时）")


class MessageOut(BaseModel):
    role: str
    content: str
    parsed: Optional[dict[str, Any]] = None
