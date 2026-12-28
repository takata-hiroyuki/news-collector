import sqlite3

import pytest
from mcp import Client

from mcp_server import server

ROWS = [  # id, source, title, url, published_at
    (1, "zenn", "Claude Code の hooks 入門", "https://example.com/1", "2026-12-21T00:00:00.000+09:00"),
    (2, "zenn", "先々週の記事", "https://example.com/2", "2026-12-20T23:59:59+09:00"),
    (3, "github_releases", "v2.1.0", "https://example.com/3", "2026-12-27T14:59:59Z"),  # JST 27日 23:59
    (4, "github_releases", "v2.2.0", "https://example.com/4", "2026-12-27T15:00:00Z"),  # JST 28日 00:00
    (5, "qiita", "100%_自動化", "https://example.com/5", "2026-12-25T12:00:00+09:00"),
    (6, "qiita", "日付なし", "https://example.com/6", None),
]


def make_db(path, rows=ROWS):
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    with conn:
        conn.execute(
            "CREATE TABLE items (id INTEGER PRIMARY KEY, source TEXT NOT NULL, title TEXT NOT NULL,"
            " url TEXT NOT NULL UNIQUE, published_at TEXT, fetched_at TEXT NOT NULL)"
        )
        conn.executemany("INSERT INTO items VALUES (?, ?, ?, ?, ?, '2026-12-28T00:00:00+00:00')", rows)
    conn.close()


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "日本語 #?" / "news.db"
    make_db(path)
    monkeypatch.setattr(server, "DB_PATH", path)
    return path


async def call(name, args):
    async with Client(server.mcp, raise_exceptions=True) as client:
        return await client.call_tool(name, args)


async def search(**args):
    result = await call("search_news", args)
    assert not result.is_error, result.content[0].text
    return result.structured_content


def ids(found):
    return [a["id"] for a in found["items"]]


@pytest.mark.anyio
async def test_no_args_returns_all_newest_first(db):
    found = await search()
    assert found["total"] == 6
    assert ids(found) == [4, 3, 5, 1, 2, 6]
    assert found["stored_range"] is None


@pytest.mark.anyio
async def test_period_uses_jst_dates_inclusive(db):
    assert ids(await search(since="2026-12-21", until="2026-12-27")) == [3, 5, 1]
    assert ids(await search(since="2026-12-28")) == [4]
    assert ids(await search(until="2026-12-20")) == [2]


@pytest.mark.anyio
async def test_source_and_keyword(db):
    assert ids(await search(source="zenn", since="2026-12-21")) == [1]
    assert ids(await search(keyword="claude code")) == [1]
    assert ids(await search(keyword="%_")) == [5]
    assert (await search(keyword="  "))["total"] == 6


@pytest.mark.anyio
async def test_zero_hits_reports_stored_range(db):
    found = await search(source="zenn", since="2027-01-01")
    assert found["total"] == 0
    assert found["stored_range"] == {
        "oldest": "2026-12-20T23:59:59+09:00",
        "newest": "2026-12-21T00:00:00.000+09:00",
    }


@pytest.mark.anyio
async def test_caps_at_50(tmp_path, monkeypatch):
    path = tmp_path / "news.db"
    make_db(path, [(i, "zenn", "t", f"https://example.com/{i}", "2026-12-25T00:00:00Z") for i in range(1, 61)])
    monkeypatch.setattr(server, "DB_PATH", path)
    found = await search()
    assert (found["total"], len(found["items"])) == (60, 50)


@pytest.mark.anyio
@pytest.mark.parametrize(
    "args, message",
    [
        ({"since": "2026/12/21"}, "YYYY-MM-DD"),
        ({"until": "2026-02-30"}, "YYYY-MM-DD"),
        ({"since": "2026-12-28", "until": "2026-12-21"}, "since"),
        ({"since": "2026/12/21", "until": "2026-12-27"}, "YYYY-MM-DD"),
        ({"source": "note"}, "zenn"),
    ],
)
async def test_bad_arguments_are_tool_errors(db, args, message):
    result = await call("search_news", args)
    assert result.is_error
    assert message in result.content[0].text


@pytest.mark.anyio
@pytest.mark.parametrize("empty_file", [False, True])
async def test_unusable_db_is_tool_error_and_left_alone(tmp_path, monkeypatch, empty_file):
    path = tmp_path / "news.db"
    if empty_file:
        path.touch()
    monkeypatch.setattr(server, "DB_PATH", path)
    result = await call("search_news", {})
    assert result.is_error
    assert "news-collector" in result.content[0].text
    assert path.exists() == empty_file
    assert not empty_file or path.stat().st_size == 0


@pytest.mark.anyio
async def test_get_article(db):
    result = await call("get_article", {"id": 5})
    assert result.structured_content == {
        "id": 5,
        "source": "qiita",
        "title": "100%_自動化",
        "url": "https://example.com/5",
        "published_at": "2026-12-25T12:00:00+09:00",
        "fetched_at": "2026-12-28T00:00:00+00:00",
    }


@pytest.mark.anyio
async def test_get_article_unknown_id(db):
    result = await call("get_article", {"id": 999})
    assert result.is_error
    assert "999" in result.content[0].text
