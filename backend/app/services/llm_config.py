"""多厂商大模型（OpenAI 兼容接口）配置解析与桌面本地持久化。"""
from dataclasses import dataclass
import json
import logging
from typing import Optional

from app.core.config import get_settings
from app.core.paths import user_data_dir

logger = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-chat"
DEFAULT_PROVIDER = "deepseek"

PRESET_PROVIDERS: dict[str, dict[str, str]] = {
    "deepseek": {
        "label": "DeepSeek（推荐）",
        "base_url": "https://api.deepseek.com",
        "model": "deepseek-chat",
    },
    "qwen": {
        "label": "通义千问",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-plus",
    },
    "kimi": {
        "label": "Kimi",
        "base_url": "https://api.moonshot.cn/v1",
        "model": "moonshot-v1-8k",
    },
    "glm": {
        "label": "智谱 GLM",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "model": "glm-4-flash",
    },
    "custom": {
        "label": "OpenAI / 自定义",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
    },
}


@dataclass
class LLMConfig:
    provider: str
    api_key: str
    base_url: str
    model: str


def normalize_base_url(url: str) -> str:
    """去除首尾空白、多余斜杠及末尾误粘贴的 /chat/completions 后缀；为空时回退默认地址。"""
    cleaned = (url or "").strip().rstrip("/")
    suffix = "/chat/completions"
    if cleaned.lower().endswith(suffix):
        cleaned = cleaned[: -len(suffix)].rstrip("/")
    return cleaned or DEFAULT_BASE_URL


def mask_api_key(key: str) -> str:
    """脱敏回显密钥：空串返回空，长度 <= 8 返回 ****，否则保留前 4 后 4。"""
    cleaned = (key or "").strip()
    if not cleaned:
        return ""
    if len(cleaned) <= 8:
        return "****"
    return f"{cleaned[:4]}****{cleaned[-4:]}"


def _config_file_path():
    return user_data_dir() / "llm_config.json"


def load_desktop_llm_file() -> dict:
    """读取本机用户数据目录下的 llm_config.json；不存在或损坏时返回空字典。"""
    path = _config_file_path()
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("读取本地 llm_config.json 失败：%s", exc)
        return {}


def save_desktop_llm_config(
    provider: str,
    api_key: Optional[str],
    base_url: str,
    model: str,
) -> LLMConfig:
    """保存桌面端大模型配置到本机 llm_config.json；api_key 为空时保留本地已有密钥。"""
    existing = load_desktop_llm_file()
    cleaned_key = (api_key or "").strip()
    if not cleaned_key:
        cleaned_key = str(existing.get("api_key") or "").strip()

    norm_provider = (provider or "").strip() or DEFAULT_PROVIDER
    norm_base_url = normalize_base_url(base_url)
    norm_model = (model or "").strip() or DEFAULT_MODEL

    cfg = LLMConfig(
        provider=norm_provider,
        api_key=cleaned_key,
        base_url=norm_base_url,
        model=norm_model,
    )
    payload = {
        "provider": cfg.provider,
        "api_key": cfg.api_key,
        "base_url": cfg.base_url,
        "model": cfg.model,
    }
    _config_file_path().write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return cfg


def get_active_llm_config(mode_override: Optional[str] = None) -> Optional[LLMConfig]:
    """按运行模式解析当前生效的大模型配置（无可用密钥时返回 None）。"""
    settings = get_settings()
    mode = mode_override or getattr(settings, "app_mode", "server")
    if mode == "desktop":
        data = load_desktop_llm_file()
        file_key = str(data.get("api_key") or "").strip()
        if file_key:
            return LLMConfig(
                provider=str(data.get("provider") or "").strip() or DEFAULT_PROVIDER,
                api_key=file_key,
                base_url=normalize_base_url(str(data.get("base_url") or "")),
                model=str(data.get("model") or "").strip() or DEFAULT_MODEL,
            )
        env_key = (settings.llm_api_key or settings.deepseek_api_key or "").strip()
        if env_key:
            return LLMConfig(
                provider=DEFAULT_PROVIDER,
                api_key=env_key,
                base_url=normalize_base_url(settings.llm_base_url or settings.deepseek_base_url),
                model=(settings.llm_model or settings.deepseek_model or DEFAULT_MODEL).strip(),
            )
        return None

    key = (settings.llm_api_key or settings.deepseek_api_key or "").strip()
    if not key:
        return None
    base_url = normalize_base_url(settings.llm_base_url or settings.deepseek_base_url)
    model = (settings.llm_model or settings.deepseek_model or DEFAULT_MODEL).strip()
    return LLMConfig(provider="server", api_key=key, base_url=base_url, model=model)
