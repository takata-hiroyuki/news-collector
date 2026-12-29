"""保存済み記事の件数と一覧（10 件）を表示する管理用スクリプト。

使い方:
    python admin.py                  # すべての出どころ
    python admin.py --source zenn    # 出どころを切り替える
"""
import argparse
import sys
from pathlib import Path

from news_collector.config import ConfigError, load_config
from news_collector.storage import count_items, list_items

LIMIT = 10


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="admin", description="保存済み記事の件数と一覧を表示する")
    parser.add_argument("--config", default="config.toml", help="設定ファイル (既定: ./config.toml)")
    parser.add_argument("--db", help="SQLite ファイル (設定より優先)")
    parser.add_argument("--source", help="出どころ（例: zenn / qiita）。省略すると全件")
    args = parser.parse_args(argv)

    db_path = args.db
    if db_path is None:
        try:
            db_path = load_config(args.config).db_path
        except ConfigError as e:
            print(f"設定エラー: {e}", file=sys.stderr)
            return 2

    if not Path(db_path).is_file():
        print(f"DB がありません: {db_path}", file=sys.stderr)
        return 2

    print(f"{args.source or '全て'}: {count_items(db_path, args.source)} 件")
    for item in list_items(db_path, args.source, LIMIT):
        print(f"- [{item.source}] {item.title} ({item.published_at or '日付なし'})\n  {item.url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
