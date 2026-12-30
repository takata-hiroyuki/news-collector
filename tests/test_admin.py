import importlib
from unittest.mock import MagicMock, patch

import pytest

import admin
from news_collector.models import Item
from news_collector.storage import save_items


def _seed(db):
    save_items(db, [Item("zenn", f"zenn記事{i}", f"https://example.com/z{i}", f"2026-12-{i + 1:02d}") for i in range(12)])
    save_items(db, [Item("qiita", "qiita記事", "https://example.com/q", None)])


def test_source_counts_lists_every_site(tmp_path):
    db = tmp_path / "news.db"
    _seed(db)
    save_items(db, [Item("other", "別サイト", "https://example.com/o", None)])
    assert admin.source_counts(str(db)) == [("zenn", 12), ("qiita", 1), ("github_releases", 0), ("other", 1)]


def test_article_rows_columns_and_limit(tmp_path):
    db = tmp_path / "news.db"
    _seed(db)
    rows = admin.article_rows(str(db), None)
    assert len(rows) == 10
    assert all(url.startswith("https://example.com/") for _, _, _, url in rows)


def test_article_rows_filtered_by_source(tmp_path):
    db = tmp_path / "news.db"
    _seed(db)
    assert admin.article_rows(str(db), "qiita") == [("日付なし", "qiita記事", "qiita", "https://example.com/q")]
    assert admin.article_rows(str(db), "none") == []


@pytest.mark.parametrize(
    ("published_at", "expected"),
    [
        ("2026-12-29T23:00:00+09:00", "2026-12-29"),
        ("2026-12-29T15:00:00Z", "2026-12-30"),  # 日本時間に直す
        ("2026-12-29", "2026-12-29"),
        (None, "日付なし"),
        ("不明な形式", "不明な形式"),
    ],
)
def test_format_date(published_at, expected):
    assert admin.format_date(published_at) == expected


def test_admin_opens_window_with_source(tmp_path, capsys):
    db = tmp_path / "news.db"
    _seed(db)
    with patch("admin.show_window") as show:
        assert admin.main(["--db", str(db), "--source", "qiita"]) == 0
    show.assert_called_once_with("news-collector 管理画面", str(db), "qiita")
    assert capsys.readouterr().out == ""  # ログ（標準出力）には出さない


def _open_window(db, source=None):
    """偽の tkinter で show_window を呼び、部品の mock を返す。"""
    fake_tk = MagicMock()
    counts_tree, list_tree = MagicMock(), MagicMock()
    fake_tk.ttk.Treeview.side_effect = [counts_tree, list_tree]
    with patch.dict("sys.modules", {"tkinter": fake_tk}):
        admin.show_window("題名", str(db), source)
    return fake_tk, counts_tree, list_tree


def _inserted(tree):
    return [c.kwargs["values"] for c in tree.insert.call_args_list]


def test_show_window_has_two_boxes_and_tables(tmp_path):
    db = tmp_path / "news.db"
    _seed(db)
    fake_tk, counts_tree, list_tree = _open_window(db)
    assert [c.kwargs["text"] for c in fake_tk.ttk.LabelFrame.call_args_list] == [
        "サイトごとの件数（合計 13 件）",
        "記事一覧",
    ]
    assert fake_tk.ttk.Treeview.call_args_list[1].kwargs["columns"] == ("日付", "タイトル", "出どころ", "URL")
    assert _inserted(counts_tree) == [("zenn", 12), ("qiita", 1), ("github_releases", 0)]
    assert _inserted(list_tree) == admin.article_rows(str(db), None)
    combo = fake_tk.ttk.Combobox
    assert combo.call_args.kwargs["values"] == ["全て", "zenn", "qiita", "github_releases"]
    combo.return_value.set.assert_called_once_with("全て")
    fake_tk.Tk.return_value.mainloop.assert_called_once()


@pytest.mark.parametrize(("selected", "source"), [("qiita", "qiita"), ("全て", None)])
def test_show_window_pulldown_filters_list(tmp_path, selected, source):
    db = tmp_path / "news.db"
    _seed(db)
    fake_tk, _, list_tree = _open_window(db, "zenn")
    combo = fake_tk.ttk.Combobox.return_value
    combo.set.assert_called_once_with("zenn")
    assert _inserted(list_tree) == admin.article_rows(str(db), "zenn")

    event, on_select = combo.bind.call_args.args
    assert event == "<<ComboboxSelected>>"
    list_tree.reset_mock()
    list_tree.get_children.return_value = ("row1", "row2")
    combo.get.return_value = selected
    on_select(None)
    list_tree.delete.assert_called_once_with("row1", "row2")
    assert _inserted(list_tree) == admin.article_rows(str(db), source)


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
