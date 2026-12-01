"""采集执行器：读种子列表 → 逐个抓取解析 → 输出快照 JSON。"""
import json
import logging
import random
import time
from datetime import date
from pathlib import Path

from app.collector import ctrip

logger = logging.getLogger(__name__)


def load_seeds(path: str | Path) -> list[tuple[str, int | None]]:
    """读取种子文件。格式：每行 `url[,价格]`，# 开头为注释。

    价格（元/晚）建议人工在携程 App/网页里查看「起价」后填写；
    采集脚本不自动抓价格（价格接口需要登录态，且避免频繁请求）。
    """
    seeds: list[tuple[str, int | None]] = []
    for lineno, raw in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.replace("，", ",").split(",")]
        url = parts[0]
        if "hotels.ctrip.com" not in url:
            logger.warning("第 %d 行不是携程酒店链接，跳过：%s", lineno, line)
            continue
        price = None
        if len(parts) >= 2 and parts[1]:
            try:
                price = int(float(parts[1]))
            except ValueError:
                logger.warning("第 %d 行价格无法解析：%s", lineno, parts[1])
        seeds.append((url, price))
    return seeds


def run_collect(
    seeds: list[tuple[str, int | None]],
    out_path: str | Path,
    city: str | None = None,
    interval: float = 4.0,
    jitter: float = 3.0,
) -> dict:
    """顺序采集，低频礼貌访问；任何异常页面立即停止后续抓取。"""
    if not seeds:
        raise SystemExit("种子列表为空")

    results: list[dict] = []
    for index, (url, price) in enumerate(seeds, 1):
        if not ctrip.robots_allows(url):
            logger.warning("robots.txt 不允许抓取，跳过：%s", url)
            continue
        try:
            html, final_url = ctrip.fetch_html(url)
            hotel = ctrip.parse_hotel(html, final_url, price=price)
        except ctrip.BlockedError as exc:
            # 风控/登录页：按约定立即停止，避免反复触碰
            raise SystemExit(f"采集中止：{exc}") from exc
        except (RuntimeError, ValueError) as exc:
            logger.warning("第 %d 家抓取/解析失败（%s）：%s", index, exc, url)
            continue

        # 价格：种子里没填就尝试从 Trip.com 友好链接抓起价快照（robots 允许路径）
        price_source = "人工填写" if price else ""
        if not hotel.get("price"):
            time.sleep(1.5 + random.uniform(0, 1.5))
            trip_price, currency = ctrip.fetch_trip_price(hotel["ctripId"])
            if trip_price:
                hotel["price"] = trip_price
                price_source = f"Trip.com 快照（{currency}）"
                hotel["priceNote"] = price_source

        results.append(hotel)
        price_note = f"¥{hotel['price']}（{price_source}）" if hotel.get("price") else "价格未获取"
        print(f"[{index}/{len(seeds)}] {hotel['name']}（{hotel['city']}·{hotel['area']}）{price_note}")

        if index < len(seeds):
            delay = interval + random.uniform(0, jitter)
            time.sleep(delay)

    if not results:
        raise SystemExit("本次没有采集到有效数据（检查种子链接与网络）")

    final_city = city or max(
        {h["city"] for h in results}, key=lambda c: sum(1 for h in results if h["city"] == c)
    )
    payload = {
        "city": final_city,
        "source": "ctrip",
        "collected_at": date.today().isoformat(),
        "hotels": results,
    }
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n已写入 {out}（{len(results)} 家）")
    return payload
