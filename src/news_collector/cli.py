import argparse
import sys

import httpx

from news_collector.config import ConfigError, load_config
from news_collector.runner import exit_code, run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="news-collector", description="Claude Code のニュースを SQLite に保存する")
    parser.add_argument("--config", default="config.toml", help="設定ファイル (既定: ./config.toml)")
    parser.add_argument("--db", help="SQLite ファイル (設定より優先)")
    args = parser.parse_args(argv)

    try:
        config = load_config(args.config)
    except ConfigError as e:
        print(f"設定エラー: {e}", file=sys.stderr)
        return 2

    with httpx.Client(timeout=30, headers={"User-Agent": "news-collector"}) as client:
        results = run(config.sources, args.db or config.db_path, client)

    for r in results:
        if r.error is None:
            print(f"{r.name}: 取得 {r.fetched} 件、新規 {r.saved} 件")
        else:
            print(f"{r.name}: 失敗 ({r.error})", file=sys.stderr)
    return exit_code(results)
