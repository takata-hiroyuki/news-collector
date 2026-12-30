import sqlite3

from news_collector.models import Item
from news_collector.storage import (
    average_title_length,
    count_articles,
    count_by_source,
    count_items,
    list_items,
    save_items,
)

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


def _seed(db):
    save_items(db, [
        Item("zenn", "Claude Code 入門", "https://example.com/1", None),
        Item("qiita", "claude code の hooks", "https://example.com/2", None),
        Item("zenn", "Python 100%活用_術", "https://example.com/3", None),
    ])


def test_count_articles_matches_keyword_case_insensitive(tmp_path):
    db = tmp_path / "news.db"
    _seed(db)
    assert count_articles(db, "Claude Code") == 2
    assert count_articles(db, "入門") == 1


def test_count_articles_non_ascii_case_is_sensitive(tmp_path):
    db = tmp_path / "news.db"
    save_items(db, [
        Item("zenn", "Ｃｌａｕｄｅ Code", "https://example.com/1", None),
        Item("zenn", "Éclair", "https://example.com/2", None),
    ])
    assert count_articles(db, "ｃｌａｕｄｅ") == 0
    assert count_articles(db, "Ｃｌａｕｄｅ") == 1
    assert count_articles(db, "éclair") == 0
    assert count_articles(db, "Éclair") == 1
    assert count_articles(db, "code") == 1


def test_count_articles_no_match_or_empty_db(tmp_path):
    db = tmp_path / "news.db"
    assert count_articles(db, "x") == 0
    _seed(db)
    assert count_articles(db, "存在しない") == 0


def test_count_articles_empty_keyword_returns_zero(tmp_path):
    db = tmp_path / "news.db"
    _seed(db)
    assert count_articles(db, "") == 0


def test_count_articles_wildcards_are_literal(tmp_path):
    db = tmp_path / "news.db"
    _seed(db)
    assert count_articles(db, "%") == 1
    assert count_articles(db, "_") == 1


def test_count_items_all_and_by_source(tmp_path):
    db = tmp_path / "news.db"
    _seed(db)
    assert count_items(db) == 3
    assert count_items(db, "zenn") == 2
    assert count_items(db, "qiita") == 1
    assert count_items(db, "nothing") == 0


def test_list_items_limit_and_filter(tmp_path):
    db = tmp_path / "news.db"
    save_items(db, [Item("zenn", f"t{i}", f"https://example.com/{i}", f"2026-12-{i + 1:02d}") for i in range(15)])
    save_items(db, [Item("qiita", "q", "https://example.com/q", None)])
    items = list_items(db)
    assert len(items) == 10
    assert [i.title for i in list_items(db, "qiita")] == ["q"]
    assert len(list_items(db, "zenn", limit=3)) == 3
    assert list_items(db, "zenn")[0].title == "t14"  # 新しい順


def test_list_items_mixed_timezones_sorted_by_actual_time(tmp_path):
    db = tmp_path / "news.db"
    save_items(db, [
        Item("zenn", "old", "https://example.com/old", "2026-12-29T08:00:00+09:00"),  # UTC 12-28 23:00
        Item("qiita", "new", "https://example.com/new", "2026-12-29T00:00:00Z"),
    ])
    assert [i.title for i in list_items(db)] == ["new", "old"]


def test_list_items_empty_db(tmp_path):
    assert list_items(tmp_path / "news.db") == []


def test_count_by_source_returns_counts_per_source(tmp_path):
    db = tmp_path / "news.db"
    _seed(db)
    assert count_by_source(db) == {"qiita": 1, "zenn": 2}


def test_count_by_source_empty_db(tmp_path):
    assert count_by_source(tmp_path / "news.db") == {}
