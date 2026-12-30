"""サイトごとの保存件数と記事一覧（新しい順に 10 件）を Tkinter のウィンドウに表示する管理用スクリプト。

使い方:
    python admin.py                  # すべての出どころ
    python admin.py --source zenn    # 出どころを選んだ状態で開く（ウィンドウのプルダウンでも切り替えられる）

ウィンドウの表示には、tkinter が使える Python と画面（ディスプレイ）が必要。
どちらかがない場合は、標準エラーにメッセージを出して終了コード 2 で終了する。
"""
import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from news_collector.config import ConfigError, load_config
from news_collector.sources import SOURCES
from news_collector.storage import count_by_source, list_items

LIMIT = 10
ALL = "全て"
JST = timezone(timedelta(hours=9))
# (カラム名, 幅, ウィンドウを広げたときに伸ばすか)
COLUMNS = (("日付", 100, False), ("タイトル", 480, True), ("出どころ", 130, False), ("URL", 470, True))


def format_date(published_at: str | None) -> str:
    """公開日時を日本時間の YYYY-MM-DD にする。読めない値はそのまま返す。"""
    if published_at is None:
        return "日付なし"
    try:
        published = datetime.fromisoformat(published_at)
    except ValueError:
        return published_at
    if published.tzinfo is not None:
        published = published.astimezone(JST)
    return published.strftime("%Y-%m-%d")


def source_counts(db_path: str) -> list[tuple[str, int]]:
    """(出どころ, 件数) の一覧。対応している情報源は 0 件でも含める。"""
    counts = count_by_source(db_path)
    return [(name, counts.get(name, 0)) for name in {**dict.fromkeys(SOURCES), **counts}]


def article_rows(db_path: str, source: str | None) -> list[tuple[str, str, str, str]]:
    """記事一覧の行 (日付, タイトル, 出どころ, URL) を新しい順に返す。"""
    return [
        (format_date(item.published_at), item.title, item.source, item.url)
        for item in list_items(db_path, source, LIMIT)
    ]


class WindowError(Exception):
    """ウィンドウを開けない（tkinter がない、画面がないなど）。"""


def show_window(title: str, db_path: str, source: str | None) -> None:
    # tkinter のない Python でも import admin できるように、ここで読み込む
    try:
        import tkinter as tk
        from tkinter import ttk
    except ImportError as e:
        raise WindowError(e) from e
    try:
        root = tk.Tk()
    except tk.TclError as e:
        raise WindowError(e) from e
    root.title(title)
    root.geometry("1200x500")

    # 上の枠: サイトごとの件数
    counts = source_counts(db_path)
    total = sum(count for _, count in counts)
    counts_box = ttk.LabelFrame(root, text=f"サイトごとの件数（合計 {total} 件）", padding=8)
    counts_box.pack(fill=tk.X, padx=8, pady=(8, 4))
    counts_table = ttk.Treeview(counts_box, columns=("サイト", "件数"), show="headings", height=len(counts))
    for column, anchor in (("サイト", tk.W), ("件数", tk.E)):
        counts_table.heading(column, text=column)
        counts_table.column(column, width=160, anchor=anchor, stretch=False)
    for row in counts:
        counts_table.insert("", tk.END, values=row)
    counts_table.pack(side=tk.LEFT)

    # 下の枠: 出どころのプルダウンと記事一覧
    list_box = ttk.LabelFrame(root, text="記事一覧", padding=8)
    list_box.pack(fill=tk.BOTH, expand=True, padx=8, pady=(4, 8))
    filter_row = ttk.Frame(list_box)
    filter_row.pack(fill=tk.X, pady=(0, 4))
    ttk.Label(filter_row, text="出どころ").pack(side=tk.LEFT, padx=(0, 4))
    combo = ttk.Combobox(filter_row, values=[ALL, *(name for name, _ in counts)], state="readonly")
    combo.set(source or ALL)
    combo.pack(side=tk.LEFT)

    columns = tuple(name for name, _, _ in COLUMNS)
    table = ttk.Treeview(list_box, columns=columns, show="headings")
    for name, width, stretch in COLUMNS:
        table.heading(name, text=name)
        table.column(name, width=width, stretch=stretch)
    scrollbar = ttk.Scrollbar(list_box, orient=tk.VERTICAL, command=table.yview)
    table.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    table.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    def refresh(selected: str) -> None:
        table.delete(*table.get_children())
        for row in article_rows(db_path, None if selected == ALL else selected):
            table.insert("", tk.END, values=row)

    combo.bind("<<ComboboxSelected>>", lambda _event: refresh(combo.get()))
    refresh(source or ALL)
    root.mainloop()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="admin", description="サイトごとの件数と記事一覧を表示する")
    parser.add_argument("--config", default="config.toml", help="設定ファイル (既定: ./config.toml)")
    parser.add_argument("--db", help="SQLite ファイル (設定より優先)")
    parser.add_argument("--source", help="最初に選ぶ出どころ（例: zenn / qiita）。省略すると全て")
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

    try:
        show_window("news-collector 管理画面", db_path, args.source)
    except WindowError as e:
        print(f"ウィンドウを開けません: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
