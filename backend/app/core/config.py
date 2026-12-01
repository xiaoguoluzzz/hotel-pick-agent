"""应用配置：全部从环境变量 / .env 读取，代码里不写死密钥。"""
import os
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.paths import user_data_dir


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "酒店优选智能体 · 后端"
    app_mode: str = "server"  # "server" | "desktop"
    daily_free_chat_limit: int = 5
    catalog_sync_base_url: str = "http://121.40.53.43"

    database_url: str = (
        "mysql+pymysql://hotelpick:hotelpick@127.0.0.1:3306/hotelpick?charset=utf8mb4"
    )

    # LLM：auto = 有 key 用大模型、无 key 走规则模拟；real / mock 为强制模式
    llm_mode: str = "auto"
    llm_api_key: str = ""
    llm_base_url: str = ""
    llm_model: str = ""
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-chat"
    agent_max_steps: int = 8  # 智能体工具循环最大步数（含自检后的修正轮）
    llm_timeout_seconds: float = 60.0
    llm_max_retries: int = 2  # 针对 429/5xx/网络超时的自动重试次数
    llm_retry_base_delay: float = 0.5  # 指数退避初始等待秒数
    sse_heartbeat_seconds: float = 15.0  # SSE 流式空闲心跳间隔秒数

    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    # 留言管理后台：单管理员口令 + 签名密钥（部署时务必在 .env 里改掉）
    admin_password: str = "admin123"
    admin_token_secret: str = "dev-secret-change-me"
    admin_token_ttl_hours: int = 12

    # 用户账号鉴权：未单独设置 USER_TOKEN_SECRET 时自动复用 admin_token_secret
    user_token_secret: str = ""
    user_token_ttl_days: int = 14

    @property
    def effective_user_token_secret(self) -> str:
        return self.user_token_secret or self.admin_token_secret

    @property
    def effective_database_url(self) -> str:
        if (
            self.app_mode == "desktop"
            and not (os.environ.get("DATABASE_URL") or "").strip()
            and self.database_url.startswith("mysql")
        ):
            db_posix = (user_data_dir() / "hotelpick.db").as_posix()
            return f"sqlite:///{db_posix}"
        return self.database_url


@lru_cache
def get_settings() -> Settings:
    return Settings()
