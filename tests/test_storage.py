import sqlite3

from news_collector.models import Item
from news_collector.storage import save_items

ITEM = Item("zenn", "タイトル", "https://zenn.dev/a/articles/1", "2026-12-29T00:00:00+09:00")


def rows(db):
    with sqlite3.connect(db) as conn:
        return conn.execute("SELECT source, title, url, published_at, fetched_at FROM items").fetchall()


def test_save_inserts_items(tmp_path):
    db = tmp_path / "data" / "news.db"
    assert save_items(db, [ITEM]) == 1
    [row] = rows(db)
    assert row[:4] == ("zenn", "タイトル", ITEM.url, ITEM.published_at)
    assert row[4]


def test_duplicate_url_is_ignored(tmp_path):
    db = tmp_path / "news.db"
    save_items(db, [ITEM])
    assert save_items(db, [ITEM]) == 0
    assert len(rows(db)) == 1
