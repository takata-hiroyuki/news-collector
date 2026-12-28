import sqlite3

from news_collector.models import Item
from news_collector.storage import average_title_length, save_items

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


def test_average_title_length_empty_returns_zero(tmp_path):
    assert average_title_length(tmp_path / "news.db") == 0.0


def test_average_title_length(tmp_path):
    db = tmp_path / "news.db"
    save_items(db, [
        Item("zenn", "ab", "https://example.com/1", None),
        Item("zenn", "abcd", "https://example.com/2", None),
    ])
    assert average_title_length(db) == 3.0
