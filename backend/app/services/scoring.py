"""六维评分引擎：从官网 src/lib/score.js 移植（数据为示例）。

维度：价格竞争力 / 综合评分 / 位置便利 / 设施匹配 / 点评情感 / 偏好匹配。
价格与位置距离用 min-max 反向归一化，其余直接取 0-100 分，再按权重加权求和。
"""
from typing import Optional

DIMENSIONS = [
    {"key": "price", "name": "价格竞争力", "short": "价格"},
    {"key": "rating", "name": "综合评分", "short": "评分"},
    {"key": "location", "name": "位置便利", "short": "位置"},
    {"key": "facility", "name": "设施匹配", "short": "设施"},
    {"key": "sentiment", "name": "点评情感", "short": "情感"},
    {"key": "pref", "name": "偏好匹配", "short": "偏好"},
]

DEFAULT_WEIGHTS = {
    "price": 25,
    "rating": 20,
    "location": 20,
    "facility": 10,
    "sentiment": 15,
    "pref": 10,
}

WEIGHT_PRESETS = {
    "default": dict(DEFAULT_WEIGHTS),
    "save": {"price": 45, "rating": 12, "location": 13, "facility": 8, "sentiment": 12, "pref": 10},
    "quality": {"price": 10, "rating": 28, "location": 18, "facility": 12, "sentiment": 20, "pref": 12},
    "commute": {"price": 15, "rating": 18, "location": 38, "facility": 8, "sentiment": 11, "pref": 10},
}


def _mm_norm(values: list[float], lower_is_better: bool = False) -> list[int]:
    """min-max 归一化到 0-100；所有值相同时全部记 100。"""
    lo, hi = min(values), max(values)
    if hi == lo:
        return [100] * len(values)
    out = []
    for value in values:
        ratio = (value - lo) / (hi - lo)
        out.append(round((1 - ratio if lower_is_better else ratio) * 100))
    return out


def normalize_hotels(hotels: list[dict]) -> list[dict]:
    """给每家酒店补上六维得分 dims（0-100）。"""
    price = _mm_norm([h["price"] for h in hotels], lower_is_better=True)
    rating = _mm_norm([h["rating"] for h in hotels])
    location = _mm_norm([h["distMetro"] for h in hotels], lower_is_better=True)
    result = []
    for i, hotel in enumerate(hotels):
        item = dict(hotel)
        item["dims"] = {
            "price": price[i],
            "rating": rating[i],
            "location": location[i],
            "facility": hotel["facilityFit"],
            "sentiment": hotel["sentiment"],
            "pref": hotel["prefMatch"],
        }
        result.append(item)
    return result


def score_hotels(hotels: list[dict], weights: dict) -> list[dict]:
    """加权求和并降序排序；权重全为 0 时按等权处理。"""
    dims_list = normalize_hotels(hotels)
    effective = weights
    weight_sum = sum(weights.get(d["key"], 0) for d in DIMENSIONS)
    if weight_sum <= 0:
        effective = {d["key"]: 1 for d in DIMENSIONS}
        weight_sum = len(DIMENSIONS)
    scored = []
    for hotel in dims_list:
        total = sum(hotel["dims"][d["key"]] * effective.get(d["key"], 0) for d in DIMENSIONS)
        hotel["score"] = round(total / weight_sum, 1)
        scored.append(hotel)
    scored.sort(key=lambda h: h["score"], reverse=True)
    return scored


# 推荐理由：引用得分最高的两个维度
_REASON_BY_DIM = {
    "price": lambda h, ctx: f"价格竞争力突出，比同批候选均价低约 {ctx['price_gap']}%",
    "rating": lambda h, ctx: f"平台评分 {h['rating']:.1f}，累计点评 {h['reviewCount']} 条",
    "location": lambda h, ctx: f"距地铁约 {h['distMetro']} 米，位置便利",
    "facility": lambda h, ctx: (
        f"你要求的设施覆盖 {h['facilityFit']}%"
        if h.get("facilityComputed")
        else f"设施标签较齐全（设施分 {h['facilityFit']}，估算）"
    ),
    "sentiment": lambda h, ctx: f"点评情感 {h['sentiment']} 分，口碑整体正面",
    "pref": lambda h, ctx: (
        f"与你记住的长期偏好匹配 {h['prefMatch']}%"
        if h.get("prefComputed")
        else f"偏好匹配 {h['prefMatch']} 分（估算）"
    ),
}


def build_reason(ranked: list[dict], hotel: dict) -> str:
    avg = sum(h["price"] for h in ranked) / len(ranked)
    ctx = {"price_gap": max(0, round((1 - hotel["price"] / avg) * 100))}
    top = sorted(
        ({"key": d["key"], "v": hotel["dims"][d["key"]]} for d in DIMENSIONS),
        key=lambda item: item["v"],
        reverse=True,
    )[:2]
    return "；".join(_REASON_BY_DIM[t["key"]](hotel, ctx) for t in top) + "。"
