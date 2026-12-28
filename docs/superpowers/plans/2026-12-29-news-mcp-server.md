# news 検索 MCP サーバー Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 貯めた記事を Claude Code から検索・参照できる stdio の MCP サーバーを作る。

**Architecture:** `mcp_server/server.py` の1ファイル。標準の `sqlite3` で `data/news.db` を読み取り専用で開き、`MCPServer` のツール2つを公開する。`news_collector` は import しない。

**Tech Stack:** Python 3.11+、`mcp[cli]` 2系、sqlite3、pytest（anyio プラグイン）

**Spec:** `docs/superpowers/specs/2026-12-29-news-mcp-design.md`

## Global Constraints

- 依存は `mcp[cli]>=2,<3`。import は `from mcp.server import MCPServer` と `from mcp.server.mcpserver.exceptions import ToolError`（`FastMCP` は v1 の名前なので使わない）。
- `src/news_collector/`、`config.toml`、`.mcp.json` は変えない。
- DB は読み取り専用で開く。作らない、書き換えない。
- DB の場所は `server.py` の位置を基準にした `data/news.db`。`config.toml` は読まない。
- 期間は `YYYY-MM-DD`、日本時間（UTC+9 固定）、両端の日を含む。
- `source` は `zenn` / `qiita` / `github_releases`。結果は最大50件。
- テストはネットワークに接続しない。`.env` は読まない。
- コミットメッセージは日本語で簡潔に書き、末尾に `Co-Authored-By: Claude Sonnet 5.6 <noreply@anthropic.com>` を付ける。

## Review Focus

1. パスに日本語・空白・`#`・`?` がある → 読み取り専用の URI でも開ける（このリポジトリのパスは日本語を含む）。Task 1 のテスト。
2. 期間の境界（日本時間の 0 時ちょうど前後、`Z` 表記） → 日本時間の日付どおりに入る・入らない。Task 1。
3. DB ファイルはあるが `items` テーブルがない（空ファイル） → 「先に `news-collector` を実行」と分かるエラー。Task 1。
4. `keyword=""` や空白だけ → 指定なしと同じ。Task 1。
5. `published_at` が NULL の項目 → 期間指定なしでは末尾に出て、指定ありでは出ない。Task 1。

---

### Task 1: 依存の追加と `search_news`

**Files:**
- Modify: `pyproject.toml`
- Create: `mcp_server/server.py`
- Test: `tests/test_mcp_server.py`

**Interfaces:**
- Produces:
  - `mcp = MCPServer("news")`、末尾に `if __name__ == "__main__": mcp.run()`
  - `DB_PATH: Path = Path(__file__).resolve().parent.parent / "data" / "news.db"`（呼び出しのたびに参照し、テストが差し替えられるようにする）
  - `Source = Literal["zenn", "qiita", "github_releases"]`
  - `@dataclass Article(id: int, source: str, title: str, url: str, published_at: str | None)`
  - `@dataclass StoredRange(oldest: str | None, newest: str | None)`
  - `@dataclass SearchResult(total: int, items: list[Article], stored_range: StoredRange | None)`
  - `_query(sql: str, params: list) -> list[sqlite3.Row]`（読み取り専用の接続。`DB_PATH` がない場合と `sqlite3.Error` は、`news-collector` の実行を案内する `ToolError` にする）
  - `search_news(keyword: str | None = None, since: str | None = None, until: str | None = None, source: Source | None = None) -> SearchResult`

- [ ] **Step 1: 依存と pytest の設定を足す**

`pyproject.toml`: `[project.optional-dependencies]` を `mcp = ["mcp[cli]>=2,<3"]`、`dev = ["pytest", "news-collector[mcp]"]` にする。`[tool.pytest.ini_options]` に `pythonpath = ["."]` を足す。

Run: `uv venv .venv && uv pip install --python .venv/bin/python -e '.[dev]' && .venv/bin/python -c "import mcp.server; print(mcp.server.MCPServer)"`
Expected: クラスが表示される

- [ ] **Step 2: 失敗するテストを書く**

```python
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
```

- [ ] **Step 3: 失敗を確認する**

Run: `.venv/bin/pytest tests/test_mcp_server.py -q`
Expected: `mcp_server` を import できず FAIL

- [ ] **Step 4: `mcp_server/server.py` を実装する**

Interfaces の型で実装する。判断が必要な点は次のとおり。

- 接続: `sqlite3.connect(f"{DB_PATH.as_uri()}?mode=ro", uri=True)`。使い終わったら閉じる。
- 期間: 日本時間の日付を UTC の `YYYY-MM-DD HH:MM:SS` に変え、`datetime(published_at) >= since の0時` と `datetime(published_at) < until の翌日の0時` で比べる。日付は `\d{4}-\d{2}-\d{2}` に一致し、かつ `date.fromisoformat` を通るものだけ受ける。
- キーワード: `title LIKE ? ESCAPE '\'`。`\`、`%`、`_` をエスケープする。前後の空白を除いて空なら条件にしない。
- 並び: `datetime(published_at) DESC, id DESC`。
- `stored_range`: `total == 0` のときだけ、`source` の条件だけで最古と最新の `published_at`（保存された文字列のまま）を返す。
- ツールの docstring と各引数の `Field(description=...)` は日本語で書く。期間は日本時間の日付で、両端を含むことを書く。

- [ ] **Step 5: テストが通ることを確認する**

Run: `.venv/bin/pytest -q`
Expected: 全件 PASS（既存のテストも含む）

- [ ] **Step 6: コミットする**

```bash
git add pyproject.toml mcp_server/server.py tests/test_mcp_server.py
git commit -m "news 検索 MCP サーバーに search_news を追加"
```

---

### Task 2: `get_article` と README

**Files:**
- Modify: `mcp_server/server.py`、`README.md`
- Test: `tests/test_mcp_server.py`

**Interfaces:**
- Consumes: Task 1 の `mcp`、`_query`、テストの `call` / `db`
- Produces: `@dataclass ArticleDetail(id: int, source: str, title: str, url: str, published_at: str | None, fetched_at: str)`、`get_article(id: int) -> ArticleDetail`

- [ ] **Step 1: 失敗するテストを足す**

```python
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
```

- [ ] **Step 2: 失敗を確認する**

Run: `.venv/bin/pytest tests/test_mcp_server.py -k get_article -q`
Expected: ツールがないため 2件 FAIL

- [ ] **Step 3: `get_article` を実装する**

存在しない id は、id を含む `ToolError` にする。docstring に、本文は保存していないことを書く。

- [ ] **Step 4: 全テストを確認する**

Run: `.venv/bin/pytest -q`
Expected: 全件 PASS

- [ ] **Step 5: README に使い方を足す**

「MCP サーバー」の節に次を書く。ツール2つの引数と、本文は返さないこと。先に `news-collector` を実行すること（直近50件ずつなので、期間で探すにはこまめに実行する）。インストールと登録のコマンド（パスは絶対パス）:

```bash
uv pip install --python .venv/bin/python -e '.[mcp]'
claude mcp add news -- /絶対パス/.venv/bin/python /絶対パス/mcp_server/server.py
```

接続は Claude Code の `/mcp` で確認する。

- [ ] **Step 6: 実データで stdio の起動を確かめる**

`.scratchpad/smoke.py` を作る。`mcp` の stdio クライアント（`StdioServerParameters` と `stdio_client` を `Client` に渡す）で `mcp_server/server.py` を起動し、`list_tools` と `search_news` を呼んで表示する。worktree には `data/news.db` がないので、元のチェックアウトの `data/news.db` を worktree の `data/` にコピーして使う（`data/` は git の対象外）。

Run: `.venv/bin/python .scratchpad/smoke.py`
Expected: ツールが `search_news` と `get_article`、`total` が 150

確認後、`.scratchpad/smoke.py` とコピーした `data/news.db` を消す（消す前に対象を伝える）。

- [ ] **Step 7: コミットする**

```bash
git add mcp_server/server.py tests/test_mcp_server.py README.md
git commit -m "MCP サーバーに get_article を追加し、README に使い方を記載"
```
