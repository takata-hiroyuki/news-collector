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


def average_title_length(db_path: str | Path) -> float:
    """保存済み記事のタイトル平均文字数を SQL で集計して返す。0 件なら 0.0。"""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(db_path)) as conn, conn:
        conn.execute(SCHEMA)
        (avg,) = conn.execute("SELECT AVG(LENGTH(title)) FROM items").fetchone()
    return float(avg) if avg is not None else 0.0


def count_articles(db_path: str | Path, keyword: str) -> int:
    """タイトルに keyword を含む保存済み記事の件数を返す。

    大文字小文字を区別しないのは ASCII の英字（A-Z / a-z）だけ。
    全角英字やアクセント付き文字などは区別される（SQLite の LIKE の仕様）。
    """
    if not keyword:
        return 0
    escaped = keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(db_path)) as conn, conn:
        conn.execute(SCHEMA)
        (count,) = conn.execute(
            "SELECT COUNT(*) FROM items WHERE title LIKE ? ESCAPE '\\'",
            (f"%{escaped}%",),
        ).fetchone()
    return count


def count_items(db_path: str | Path, source: str | None = None) -> int:
    """保存済み記事の件数を返す。source を指定するとその出どころだけ数える。"""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(db_path)) as conn, conn:
        conn.execute(SCHEMA)
        if source is None:
            (count,) = conn.execute("SELECT COUNT(*) FROM items").fetchone()
        else:
            (count,) = conn.execute("SELECT COUNT(*) FROM items WHERE source = ?", (source,)).fetchone()
    return count


def count_by_source(db_path: str | Path) -> dict[str, int]:
    """出どころごとの保存件数を返す。記事のない出どころは含まない。"""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(db_path)) as conn, conn:
        conn.execute(SCHEMA)
        rows = conn.execute("SELECT source, COUNT(*) FROM items GROUP BY source ORDER BY source").fetchall()
    return dict(rows)


def list_items(db_path: str | Path, source: str | None = None, limit: int = 10) -> list[Item]:
    """保存済み記事を新しい順に最大 limit 件返す。source を指定するとその出どころだけ。"""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    where, params = ("WHERE source = ? ", (source,)) if source is not None else ("", ())
    with closing(sqlite3.connect(db_path)) as conn, conn:
        conn.execute(SCHEMA)
        rows = conn.execute(
            "SELECT source, title, url, published_at FROM items "
            f"{where}ORDER BY datetime(COALESCE(published_at, fetched_at)) DESC, id DESC LIMIT ?",
            (*params, limit),
        ).fetchall()
    return [Item(*row) for row in rows]
