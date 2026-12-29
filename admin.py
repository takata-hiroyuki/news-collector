"""保存済み記事の件数と一覧（10 件）を Tkinter のウィンドウに表示する管理用スクリプト。

使い方:
    python admin.py                  # すべての出どころ
    python admin.py --source zenn    # 出どころを切り替える
"""
import argparse
import sys
import tkinter as tk
from pathlib import Path

from news_collector.config import ConfigError, load_config
from news_collector.storage import count_items, list_items

LIMIT = 10


def build_report(db_path: str, source: str | None) -> str:
    lines = [f"{source or '全て'}: {count_items(db_path, source)} 件"]
    for item in list_items(db_path, source, LIMIT):
        lines.append(f"- [{item.source}] {item.title} ({item.published_at or '日付なし'})\n  {item.url}")
    return "\n".join(lines)


def show_window(title: str, text: str) -> None:
    root = tk.Tk()
    root.title(title)
    root.geometry("800x500")
    scrollbar = tk.Scrollbar(root)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    box = tk.Text(root, wrap=tk.WORD, yscrollcommand=scrollbar.set)
    box.insert("1.0", text)
    box.config(state=tk.DISABLED)
    box.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    scrollbar.config(command=box.yview)
    root.mainloop()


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

    show_window("news-collector 管理画面", build_report(db_path, args.source))
    return 0


if __name__ == "__main__":
    sys.exit(main())
