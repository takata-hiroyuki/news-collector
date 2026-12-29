import importlib
from unittest.mock import MagicMock, patch

import admin
from news_collector.models import Item
from news_collector.storage import save_items


def _seed(db):
    save_items(db, [Item("zenn", f"zenn記事{i}", f"https://example.com/z{i}", f"2026-12-{i + 1:02d}") for i in range(12)])
    save_items(db, [Item("qiita", "qiita記事", "https://example.com/q", None)])


def test_build_report_shows_count_and_ten_items(tmp_path):
    db = tmp_path / "news.db"
    _seed(db)
    out = admin.build_report(str(db), None)
    assert "13 件" in out
    assert out.count("https://example.com/") == 10


def test_build_report_source_switch(tmp_path):
    db = tmp_path / "news.db"
    _seed(db)
    out = admin.build_report(str(db), "qiita")
    assert "qiita: 1 件" in out
    assert "qiita記事" in out
    assert "日付なし" in out
    assert "zenn記事" not in out


def test_build_report_empty_source(tmp_path):
    db = tmp_path / "news.db"
    _seed(db)
    assert "0 件" in admin.build_report(str(db), "none")


def test_admin_shows_report_in_window(tmp_path, capsys):
    db = tmp_path / "news.db"
    _seed(db)
    with patch("admin.show_window") as show:
        assert admin.main(["--db", str(db), "--source", "qiita"]) == 0
    show.assert_called_once()
    title, text = show.call_args.args
    assert "qiita: 1 件" in text
    assert "qiita記事" in text
    assert capsys.readouterr().out == ""  # ログ（標準出力）には出さない


def test_admin_missing_db_exits_2(tmp_path, capsys):
    db = tmp_path / "typo" / "news.db"
    with patch("admin.show_window") as show:
        assert admin.main(["--db", str(db)]) == 2
    show.assert_not_called()
    assert "DB がありません" in capsys.readouterr().err
    assert not db.exists()


def test_admin_without_display_exits_2(tmp_path, capsys):
    db = tmp_path / "news.db"
    _seed(db)
    fake_tk = MagicMock()
    fake_tk.TclError = type("TclError", (Exception,), {})
    fake_tk.Tk.side_effect = fake_tk.TclError("no display name")
    with patch.dict("sys.modules", {"tkinter": fake_tk}):
        assert admin.main(["--db", str(db)]) == 2
    assert "ウィンドウを開けません: no display name" in capsys.readouterr().err


def test_admin_without_tkinter_exits_2(tmp_path, capsys):
    db = tmp_path / "news.db"
    _seed(db)
    # sys.modules に None を入れると import tkinter は ImportError になる
    with patch.dict("sys.modules", {"tkinter": None}):
        importlib.reload(admin)  # モジュールの読み込み自体は成功する
        assert admin.main(["--db", str(db)]) == 2
    assert "ウィンドウを開けません" in capsys.readouterr().err


def test_show_window_uses_tkinter():
    fake_tk = MagicMock()
    with patch.dict("sys.modules", {"tkinter": fake_tk}):
        admin.show_window("題名", "本文")
    root = fake_tk.Tk.return_value
    root.title.assert_called_once_with("題名")
    fake_tk.Text.return_value.insert.assert_called_once_with("1.0", "本文")
    root.mainloop.assert_called_once()
