from unittest.mock import MagicMock, patch

import httpx

from news_collector.models import Item
from news_collector.runner import SourceResult, exit_code, run


def ok(url):
    return MagicMock(return_value=[Item("s", "t", url, None)])


def boom():
    return MagicMock(side_effect=httpx.ConnectError("down"))


def test_one_failure_does_not_stop_others(tmp_path):
    fake = {"a": (boom(), "k"), "b": (ok("https://b"), "k")}
    with patch.dict("news_collector.runner.SOURCES", fake):
        results = run({"a": {}, "b": {}}, tmp_path / "n.db", MagicMock())
    assert results == [SourceResult("a", 0, 0, "ConnectError: down"), SourceResult("b", 1, 1, None)]
    assert exit_code(results) == 0


def test_all_failures_give_exit_code_1(tmp_path):
    with patch.dict("news_collector.runner.SOURCES", {"a": (boom(), "k"), "b": (boom(), "k")}):
        results = run({"a": {}, "b": {}}, tmp_path / "n.db", MagicMock())
    assert exit_code(results) == 1


def test_zero_items_counts_as_success(tmp_path):
    with patch.dict("news_collector.runner.SOURCES", {"a": (MagicMock(return_value=[]), "k")}):
        results = run({"a": {}}, tmp_path / "n.db", MagicMock())
    assert exit_code(results) == 0
