"""采集器命令行入口。

用法：
    # 1) 采集（读取种子文件 → 输出快照 JSON）
    python -m app.collector.cli collect -i seeds.txt -o snapshots/hangzhou.json

    # 2) 导入数据库
    python -m app.collector.cli import snapshots/hangzhou.json
    python -m app.collector.cli import snapshots/hangzhou.json --replace-city
"""
import argparse
import logging

from app.collector.importer import import_snapshot
from app.collector.runner import load_seeds, run_collect


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="携程酒店快照采集器")
    sub = parser.add_subparsers(dest="command", required=True)

    collect = sub.add_parser("collect", help="抓取种子列表并生成快照 JSON")
    collect.add_argument("-i", "--input", required=True, help="种子文件（每行 url[,价格]）")
    collect.add_argument("-o", "--output", required=True, help="输出快照 JSON 路径")
    collect.add_argument("--city", help="强制指定城市名（默认取页面的城市）")
    collect.add_argument("--interval", type=float, default=4.0, help="两次请求的基础间隔秒数")
    collect.add_argument("--jitter", type=float, default=3.0, help="随机附加等待上限秒数")

    imp = sub.add_parser("import", help="把快照 JSON 导入 hotels 表")
    imp.add_argument("paths", nargs="+", help="快照 JSON 文件")
    imp.add_argument(
        "--replace-city",
        action="store_true",
        help="导入前删除该城市原有 L4 示例酒店",
    )

    args = parser.parse_args()

    if args.command == "collect":
        seeds = load_seeds(args.input)
        run_collect(
            seeds,
            args.output,
            city=args.city,
            interval=args.interval,
            jitter=args.jitter,
        )
    elif args.command == "import":
        for path in args.paths:
            stats = import_snapshot(path, replace_city_l4=args.replace_city)
            print(
                f"{path}: 新增 {stats['imported']}，更新 {stats['updated']}，"
                f"跳过 {len(stats['skipped'])}"
            )


if __name__ == "__main__":
    main()
