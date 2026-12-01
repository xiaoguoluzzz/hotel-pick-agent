"""意图与条件解析服务。

两种模式（由 LLM_MODE 控制）：
- real：调用 DeepSeek（OpenAI 兼容接口），输出严格 JSON
- mock：本地规则解析（从官网 DemoChat 的正则思路移植），
        用于没配 API Key 的演示，也是 LLM 不可用时的降级方案
"""
import json
import logging
import re
from typing import Optional

from app.core.config import get_settings
from app.services.llm_client import default_llm_client
from app.services.llm_config import LLMConfig, get_active_llm_config

logger = logging.getLogger(__name__)

ALLOWED_INTENTS = {"new_query", "adjust_query", "ask_help", "chitchat"}
ALLOWED_SLOT_KEYS = {"city", "area", "dates", "guests", "budget", "facilities"}

SYSTEM_PROMPT = """你是「酒店优选智能体」的意图与条件解析器。用户用中文描述住酒店的需求，
你的任务是把这句话解析成结构化 JSON。

只输出一个 JSON 对象，不要输出任何其他文字。结构：
{
  "intent": "new_query | adjust_query | ask_help | chitchat",
  "slots": {
    "city": "城市名",
    "area": "商圈或地标",
    "dates": "入住日期原话，如 下周三到周五",
    "guests": 2,
    "budget": 400,
    "facilities": ["含早餐", "近地铁"]
  },
  "reply": "给用户看的一句中文回复：复述已记录的条件，或追问还缺的关键条件"
}

规则：
1. intent：首次描述需求=new_query；在已有条件上调整（更便宜/近地铁/换一批等）=adjust_query；
   问怎么用=ask_help；打招呼闲聊=chitchat。
2. slots 只输出本条消息里出现或改变的槽位，没有提到的不输出。
3. budget 是每晚预算，单位元，整数；guests 是人数，整数。
4. 关键条件是 city 和 budget；缺 city 时在 reply 里追问城市。
5. reply 不编造酒店信息，不承诺预订。"""

# 与官网 DemoChat 保持一致的简易城市别名表（演示用）
CITY_ALIASES = {
    "杭州": ["杭州", "西湖", "龙井", "西溪", "钱江新城"],
    "上海": ["上海", "外滩", "静安", "陆家嘴", "苏河湾"],
    "北京": ["北京", "三里屯", "中关村", "胡同"],
    "成都": ["成都", "宽窄巷子", "锦里", "春熙路", "浣花溪"],
    "广州": ["广州", "珠江新城", "荔湾", "白云山"],
}

NUM_CN = {
    "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5,
    "六": 6, "七": 7, "八": 8, "九": 9, "十": 10,
}

ADJUST_RE = re.compile(r"换一批|换换|便宜|贵一点|近一点|调整")

FACILITY_RULES = [
    (re.compile(r"含早|早餐"), "含早餐"),
    (re.compile(r"泳池|游泳"), "泳池"),
    (re.compile(r"健身"), "健身房"),
    (re.compile(r"停车"), "免费停车"),
    (re.compile(r"地铁"), "近地铁"),
]


def parse(
    message: str,
    current_slots: dict,
    extra_cities: Optional[list[str]] = None,
) -> dict:
    """解析一条用户消息，返回 {intent, slots, reply}。"""
    settings = get_settings()
    cfg = get_active_llm_config()
    use_real = settings.llm_mode == "real" or (
        settings.llm_mode == "auto" and cfg is not None
    )
    if use_real:
        try:
            if cfg is None:
                raise RuntimeError("未配置大模型 API Key")
            return _call_deepseek(message, current_slots, cfg)
        except Exception as exc:  # 任何失败都降级，保证接口可用
            logger.warning("LLM 调用失败，降级为规则解析：%s", exc)
    return _mock_parse(message, extra_cities=extra_cities)


def _call_deepseek(message: str, current_slots: dict, cfg: LLMConfig) -> dict:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": json.dumps(
                {"current_slots": current_slots, "message": message},
                ensure_ascii=False,
            ),
        },
    ]
    data = default_llm_client.chat_completion(
        messages,
        cfg=cfg,
        allow_tools=False,
        temperature=0.2,
        response_format={"type": "json_object"},
        timeout=30.0,
    )

    content = data["choices"][0]["message"]["content"].strip()
    if content.startswith("```"):  # 防御性处理：去掉可能的代码围栏
        content = re.sub(r"^```(?:json)?|```$", "", content, flags=re.MULTILINE).strip()
    return _sanitize(json.loads(content))


def _sanitize(result: dict) -> dict:
    """白名单校验：只保留约定的字段，防止模型输出越界内容。"""
    intent = result.get("intent")
    if intent not in ALLOWED_INTENTS:
        intent = "chitchat"
    raw_slots = result.get("slots") or {}
    slots = {
        key: value
        for key, value in raw_slots.items()
        if key in ALLOWED_SLOT_KEYS and value not in (None, "", [])
    }
    reply = str(result.get("reply") or "").strip() or "收到，请再补充一下城市和预算。"
    return {"intent": intent, "slots": slots, "reply": reply}


def _mock_parse(message: str, extra_cities: Optional[list[str]] = None) -> dict:
    """规则解析：能识别城市/人数/预算/设施和调整类说法，识别不了的交给澄清话术。"""
    text = message.strip()
    slots: dict = {}

    for city, aliases in CITY_ALIASES.items():
        if any(alias in text for alias in aliases):
            slots["city"] = city
            break

    if not slots.get("city") and extra_cities:
        for city in sorted(
            {str(c).strip() for c in extra_cities if str(c or "").strip()},
            key=len,
            reverse=True,
        ):
            if city in text:
                slots["city"] = city
                break

    guest_match = re.search(r"([0-9一二两三四五六七八九十])\s*(?:个)?人", text)
    if guest_match:
        raw = guest_match.group(1)
        slots["guests"] = NUM_CN.get(raw) or int(raw)
    elif re.search(r"独自|一个人", text):
        slots["guests"] = 1
    elif re.search(r"情侣|俩", text):
        slots["guests"] = 2

    for number in re.findall(r"\d{2,5}", text):
        value = int(number)
        if 100 <= value <= 20000:
            slots["budget"] = value
            break

    facilities = [name for pattern, name in FACILITY_RULES if pattern.search(text)]
    if facilities:
        slots["facilities"] = facilities

    if ADJUST_RE.search(text):
        intent = "adjust_query"
    elif slots:
        intent = "new_query"
    else:
        intent = "chitchat"

    if intent == "adjust_query":
        reply = f"好的，已记录「{text[:20]}」这个调整，重新为你计算推荐。"
    elif slots.get("city"):
        parts = [slots["city"]]
        if slots.get("guests"):
            parts.append(f"{slots['guests']} 人")
        if slots.get("budget"):
            parts.append(f"预算 ≤ ¥{slots['budget']}/晚")
        if slots.get("facilities"):
            parts.append("要求：" + "、".join(slots["facilities"]))
        reply = "收到：" + "，".join(parts) + "。条件已记录，补全后即可开始查询酒店。"
        if not slots.get("budget"):
            reply += "再告诉我每晚预算范围，我好帮你缩小范围。"
    elif intent == "chitchat":
        reply = "你好，我是酒店优选助手。告诉我你想去哪、几个人、预算大概多少，我来帮你选酒店。"
    else:
        reply = "还差目的地：你想去哪个城市？"

    return _sanitize({"intent": intent, "slots": slots, "reply": reply})
