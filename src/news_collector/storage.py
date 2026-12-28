import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from news_collector.models import Item

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY,
    source TEXT NOT NULL,
    title TEXT NOT NULL,
    url TEXT NOT NULL UNIQUE,
    published_at TEXT,
    fetched_at TEXT NOT NULL
)
"""


def save_items(db_path: str | Path, items: list[Item]) -> int:
    """items を保存し、新しく追加できた件数を返す。同じ URL は無視する。"""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    fetched_at = datetime.now(timezone.utc).isoformat()
    with closing(sqlite3.connect(db_path)) as conn, conn:
        conn.execute(SCHEMA)
        before = conn.total_changes
        conn.executemany(
            "INSERT OR IGNORE INTO items (source, title, url, published_at, fetched_at) "
            "VALUES (?, ?, ?, ?, ?)",
            [(i.source, i.title, i.url, i.published_at, fetched_at) for i in items],
        )
        return conn.total_changes - before
