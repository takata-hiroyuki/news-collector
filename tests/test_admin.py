import admin
from news_collector.models import Item
from news_collector.storage import save_items


def _seed(db):
    save_items(db, [Item("zenn", f"zenn記事{i}", f"https://example.com/z{i}", f"2026-12-{i + 1:02d}") for i in range(12)])
    save_items(db, [Item("qiita", "qiita記事", "https://example.com/q", None)])


def test_admin_shows_count_and_ten_items(tmp_path, capsys):
    db = tmp_path / "news.db"
    _seed(db)
    assert admin.main(["--db", str(db)]) == 0
    out = capsys.readouterr().out
    assert "13 件" in out
    assert out.count("https://example.com/") == 10


def test_admin_source_switch(tmp_path, capsys):
    db = tmp_path / "news.db"
    _seed(db)
    assert admin.main(["--db", str(db), "--source", "qiita"]) == 0
    out = capsys.readouterr().out
    assert "qiita: 1 件" in out
    assert "qiita記事" in out
    assert "zenn記事" not in out


def test_admin_missing_db_exits_2(tmp_path, capsys):
    db = tmp_path / "typo" / "news.db"
    assert admin.main(["--db", str(db)]) == 2
    assert "DB がありません" in capsys.readouterr().err
    assert not db.exists()


def test_admin_empty_source(tmp_path, capsys):
    db = tmp_path / "news.db"
    _seed(db)
    assert admin.main(["--db", str(db), "--source", "none"]) == 0
    assert "0 件" in capsys.readouterr().out
