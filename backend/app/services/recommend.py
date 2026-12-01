"""规则降级模式的推荐编排：候选池过滤 + 六维评分 + Top3 + 调整动作。

仅在没有 DeepSeek Key / 智能体异常时使用；智能体模式下这些决策由模型自己做。
"""
import re

from app.services.scoring import build_reason, score_hotels

# 顺序有意义：「贵一点也行」必须先于「便宜」判断，否则会被误判成压预算
ADJUST_RULES = [
    ("pricier", re.compile(r"贵一点|贵点|贵些|提高预算|加预算|预算.{0,4}(放宽|提高|加)")),
    ("cheap", re.compile(r"便宜|低价|省钱|省点|实惠")),
    ("metro", re.compile(r"地铁|位置|近一点|近的|交通")),
    ("batch", re.compile(r"换一批|换换|其他|别的|再来")),
]

LOCATION_WEIGHT_CAP = 50


def adjust_kind(message: str) -> str | None:
    """从用户消息里识别调整类型；识别不出返回 None。"""
    for kind, pattern in ADJUST_RULES:
        if pattern.search(message):
            return kind
    return None


def build_recommendations(
    hotels: list[dict],
    weights: dict,
    slots: dict,
    offset: int = 0,
) -> tuple[list[dict], bool]:
    """对某城市的候选酒店做预算过滤 + 评分排序，返回 (Top3 列表, 是否放宽了预算)。"""
    pool = [h for h in hotels if h["city"] == slots.get("city")]
    relaxed = False
    budget = slots.get("budget")
    if budget:
        strict = [h for h in pool if h["price"] <= budget]
        if len(strict) >= 3:
            pool = strict
        elif pool:
            relaxed = True
            pool = sorted(pool, key=lambda h: h["price"])[:3]

    ranked = score_hotels(pool, weights)
    if offset and len(ranked) > 3:
        index = offset % len(ranked)
        ranked = ranked[index:] + ranked[:index]
    top = ranked[:3]
    return [dict(h, reason=build_reason(ranked, h)) for h in top], relaxed
