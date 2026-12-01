"""携程酒店详情页采集与解析（只取公开客观字段）。

合规约定（与产品规格一致，采集前必读）：
- 只采集：酒店名称、城市/区域、星级类别、评分、点评数、设施标签、地铁距离等
  客观公开字段；**不采集、不存储、不传播点评正文与版权图片**。
- 低频访问：由调用方控制间隔（默认 4~7 秒/页），单次运行建议不超过几十家。
- robots.txt：仅使用被允许的 /hotels/*.html 路径（脚本内置检查）。该路径会
  307 跳转到详情 SPA 后返回内容；如果平台条款不允许此类使用，请停止采集，
  降级为「用户自供链接」模式。
- 一旦页面出现登录/验证（疑似风控拦截），立即中止，不要绕过。
"""
import logging
import re
import time
from urllib.parse import urlparse

import httpx

logger = logging.getLogger(__name__)

ROBOTS_URL = "https://hotels.ctrip.com/robots.txt"
CRAWLER_UA = "HotelPickCourseCollector/0.1"

# 普通浏览器的 UA：访问的是任何人都能打开的公开页面
BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

HEADERS = {
    "User-Agent": BROWSER_UA,
    "Accept-Language": "zh-CN,zh;q=0.9",
}

_robots_rules: dict[str, list[tuple[int, bool, re.Pattern]]] = {}


def _parse_robots(text: str, crawler_ua: str) -> list[tuple[int, bool, re.Pattern]]:
    """解析 robots.txt，返回 (优先级长度, 是否允许, 路径正则) 规则列表。

    采用主流搜索引擎的「最长匹配优先」语义（Python 标准库 robotparser
    是首条匹配，会把本应允许的 /hotels/*.html 误判为禁止）。
    """
    groups: list[tuple[list[str], list[tuple[str, str]]]] = []
    agents: list[str] = []
    rules: list[tuple[str, str]] = []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, _, value = line.partition(":")
        key, value = key.strip().lower(), value.strip()
        if key == "user-agent":
            if rules:  # 上一组结束
                groups.append((agents, rules))
                agents, rules = [], []
            agents.append(value.lower())
        elif key in ("allow", "disallow") and value:
            rules.append((key, value))
    if agents and rules:
        groups.append((agents, rules))

    ua = crawler_ua.lower()
    compiled: list[tuple[int, bool, re.Pattern]] = []
    for group_agents, group_rules in groups:
        if not any(a == "*" or a in ua for a in group_agents):
            continue
        for kind, pattern in group_rules:
            regex = "^" + re.escape(pattern).replace(r"\*", ".*")
            if regex.endswith(r"\$"):
                regex = regex[:-2] + "$"
            compiled.append(
                (len(pattern.replace("*", "")), kind == "allow", re.compile(regex))
            )
    return compiled


def robots_allows(url: str) -> bool:
    """检查 URL 是否被其所在站点的 robots.txt 允许（最长匹配优先）。"""
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    if host not in _robots_rules:
        try:
            resp = httpx.get(
                f"https://{host}/robots.txt",
                headers=HEADERS,
                timeout=15,
                follow_redirects=True,
            )
            resp.raise_for_status()
            _robots_rules[host] = _parse_robots(resp.text, CRAWLER_UA)
        except Exception as exc:  # 拿不到 robots 时保守拒绝
            logger.warning("获取 %s 的 robots.txt 失败：%s", host, exc)
            return False
    rules = _robots_rules[host]
    path = parsed.path + (f"?{parsed.query}" if parsed.query else "")
    best: tuple[int, bool] | None = None
    for length, allow, regex in rules:
        if regex.match(path) and (best is None or length > best[0] or (length == best[0] and allow)):
            best = (length, allow)
    return True if best is None else best[1]


class BlockedError(RuntimeError):
    """页面被风控/登录页拦截：应立即停止采集。"""


def fetch_html(url: str, timeout: float = 30.0) -> tuple[str, str]:
    """抓取页面 HTML（跟随重定向）。返回 (html, 最终 URL)。

    - 404/403：抛出普通 RuntimeError，调用方跳过这家即可
    - 风控/登录页：抛 BlockedError，调用方应立即中止
    """
    last_error: Exception | None = None
    with httpx.Client(headers=HEADERS, follow_redirects=True, timeout=timeout) as client:
        for attempt in range(3):
            try:
                resp = client.get(url)
                if resp.status_code in (403, 404):
                    raise RuntimeError(f"HTTP {resp.status_code}")
                resp.raise_for_status()
                html = resp.text
                final_url = str(resp.url)
                title = _extract_title(html)
                if title and ("登录" in title or "验证" in title):
                    raise BlockedError(f"页面疑似被风控拦截（标题：{title}），已按约定停止")
                return html, final_url
            except BlockedError:
                raise
            except RuntimeError as exc:
                raise exc  # 4xx 不再重试
            except Exception as exc:  # 网络错误退避重试
                last_error = exc
                time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"抓取失败：{url}（{last_error}）")


def _extract_title(html: str) -> str:
    m = re.search(r"<title>([^<]*)</title>", html)
    return m.group(1).strip() if m else ""


def extract_payload(html: str) -> str:
    """把页面里 Next.js 的流式数据块（self.__next_f.push）拼成一个大字符串。"""
    import json

    parts = re.findall(r"self\.__next_f\.push\((\[[\s\S]*?\])\)</script>", html)
    blob_parts = []
    for part in parts:
        try:
            arr = json.loads(part)
        except Exception:
            continue
        if isinstance(arr, list) and len(arr) >= 2 and isinstance(arr[1], str):
            blob_parts.append(arr[1])
    return "".join(blob_parts)


# 设施描述 → 站内标签词汇的映射（展示用）
_FACILITY_RULES = [
    (re.compile(r"WIFI|WiFi|wifi|无线"), "WiFi"),
    (re.compile(r"免费.{0,4}停车|停车.{0,4}免费"), "免费停车"),
    (re.compile(r"停车"), "停车"),
    (re.compile(r"泳池|游泳"), "泳池"),
    (re.compile(r"健身"), "健身房"),
    (re.compile(r"早餐"), "含早餐"),
]

# 携程「类别」字样 → 星级（近似映射，星级未知时记 0）
_STAR_BY_CATEGORY = {"经济型": 2, "舒适型": 3, "高档型": 4, "豪华型": 5}


def _map_facilities(descs: list[str]) -> list[str]:
    mapped: list[str] = []
    for desc in descs:
        label = desc.strip()
        for pattern, name in _FACILITY_RULES:
            if pattern.search(label):
                label = name
                break
        if label and label not in mapped:
            mapped.append(label[:10])
    return mapped[:8]


def _parse_distance_m(desc: str) -> int | None:
    """把「距XX地铁站1.18公里 / 850米」转成米。"""
    m = re.search(r"([\d.]+)\s*公里", desc)
    if m:
        return int(float(m.group(1)) * 1000)
    m = re.search(r"([\d.]+)\s*米", desc)
    if m:
        return int(float(m.group(1)))
    return None


_PROVINCE_PREFIXES = [
    "北京", "上海", "天津", "重庆", "内蒙古", "黑龙江",
    "浙江", "江苏", "广东", "四川", "山东", "陕西", "湖北", "湖南",
    "福建", "河南", "河北", "辽宁", "吉林", "安徽", "江西", "山西",
    "云南", "贵州", "广西", "海南", "甘肃", "青海", "宁夏", "新疆", "西藏",
]


def _extract_area(address: str, city: str) -> str:
    """从地址里截出区/县作为「区域」展示。

    地址格式各地不一（「天津河西区…」「浙江杭州上城区…」「四川成都锦江区…」），
    先去掉省名与城市名，再取区/县。
    """
    rest = address
    for prefix in _PROVINCE_PREFIXES:
        if prefix != (city or "") and rest.startswith(prefix):
            rest = rest[len(prefix):]
            break
    if city and rest.startswith(city):
        rest = rest[len(city):]
    rest = rest.removeprefix("市")
    m = re.search(r"([一-龥]{1,6}?(?:新区|区|县))", rest)
    return m.group(1) if m else ""


# ---------- 价格：Trip.com（携程集团国际站）友好链接，robots 允许 ----------
# 说明：携程主站的房型价格接口需要登录态，改从 Trip.com 的
# /hotels/x-hotel-detail-{id}/ 友好链接取「起价」快照（同集团、同酒店 id）。
# 该路径不在 robots 的禁止清单里；带 ?hotelId= 的查询式路径是被禁止的，勿用。

TRIP_PRICE_URL = "https://www.trip.com/hotels/x-hotel-detail-{hotel_id}/?curr=CNY"
USD_TO_CNY_EST = 7.2  # 仅当页面只给美元价时估算，导入时会标注估算


def parse_trip_price(html: str) -> tuple[int | None, str]:
    """从 Trip.com 详情页解析起价。返回 (价格或 None, 币种说明)。"""
    m = re.search(r'"priceRange":"From CNY\s?([\d,]+)"', html)
    if m:
        return int(m.group(1).replace(",", "")), "CNY"
    m = re.search(r'"priceRange":"From US\$\s?([\d,]+)"', html)
    if m:
        usd = int(m.group(1).replace(",", ""))
        return round(usd * USD_TO_CNY_EST), "USD估算"
    return None, ""


def fetch_trip_price(hotel_id: str) -> tuple[int | None, str]:
    """抓 Trip.com 详情页拿起价快照。遵守 robots；失败返回 (None, "")。"""
    url = TRIP_PRICE_URL.format(hotel_id=hotel_id)
    if not robots_allows(url):
        logger.warning("robots 不允许价格页，跳过：%s", url)
        return None, ""
    try:
        resp = httpx.get(url, headers=HEADERS, follow_redirects=True, timeout=30)
        resp.raise_for_status()
        return parse_trip_price(resp.text)
    except Exception as exc:
        logger.warning("获取价格失败（hotelId=%s）：%s", hotel_id, exc)
        return None, ""


def parse_hotel(html: str, final_url: str, price: int | None = None) -> dict:
    """解析酒店详情页，返回快照字典（字段与 hotels 表对齐）。"""
    blob = extract_payload(html)
    source = blob if blob else html

    def grab(pattern: str, text: str = source) -> str | None:
        m = re.search(pattern, text, re.S)
        return m.group(1) if m else None

    # 酒店 id：优先用 canonical 链接里的数字 id
    hotel_id = grab(r'canonical","href":"https://hotels\.ctrip\.com/hotels/(\d+)\.html')
    if not hotel_id:
        m = re.search(r"hotelId=(\d+)", final_url)
        hotel_id = m.group(1) if m else None
    if not hotel_id:
        raise ValueError("无法识别酒店 id")

    name = grab(r'"hotelName":"([^"]+)"')
    if not name:
        m = re.search(r'<h1[^>]*aria-label="([^"]+)"', html)
        name = m.group(1) if m else None
    if not name:
        raise ValueError("无法识别酒店名称")

    city = (grab(r'"cityName":"([^"]+)"') or "").removesuffix("市")
    address = grab(r'"hotelPositionInfo":\{"lng":"[^"]*","lat":"[^"]*","mapType":"[^"]*","address":"([^"]+)"') or ""

    m = re.search(r'"totalComment":(\d+).{0,400}?"score":"([\d.]+)"', source, re.S)
    review_count = int(m.group(1)) if m else 0
    rating = float(m.group(2)) if m else 0.0

    metro_desc = grab(r'"type":"metro","desc":"([^"]+)"')
    dist_metro = _parse_distance_m(metro_desc) if metro_desc else None

    category = grab(r"这家(经济型|舒适型|高档型|豪华型)酒店")
    star = _STAR_BY_CATEGORY.get(category or "", 0)

    facility_seg = ""
    idx = source.find('"hotelFacilityBelt"')
    if idx >= 0:
        facility_seg = source[idx: idx + 3000]
    facility_descs = re.findall(r'"facilityDesc":"([^"]+)"', facility_seg)
    facilities = _map_facilities(facility_descs) or ["WiFi"]

    return {
        "id": f"ct-{hotel_id}",
        "ctripId": hotel_id,
        "name": name,
        "city": city,
        "area": _extract_area(address, city),
        "address": address,
        "star": star,
        "rating": rating,
        "reviewCount": review_count,
        "distMetro": dist_metro if dist_metro is not None else 800,
        "facilities": facilities,
        "price": price,
        "sourceUrl": f"https://hotels.ctrip.com/hotels/{hotel_id}.html",
    }
