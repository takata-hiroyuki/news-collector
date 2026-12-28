"""貯めた記事を Claude Code から検索する MCP サーバー (stdio)。DB は読み取り専用で開く。"""

import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "news.db"
JST = timezone(timedelta(hours=9))
LIMIT = 50

Source = Literal["zenn", "qiita", "github_releases"]

mcp = MCPServer("news")


@dataclass
class Article:
    id: int
    source: str
    title: str
    url: str
    published_at: str | None


@dataclass
class ArticleDetail(Article):
    fetched_at: str


@dataclass
class StoredRange:
    oldest: str | None
    newest: str | None


@dataclass
class SearchResult:
    total: int
    items: list[Article]
    stored_range: StoredRange | None


def _query(sql: str, params: list) -> list[sqlite3.Row]:
    hint = "先に news-collector を実行して記事を保存してください"
    if not DB_PATH.is_file():
        raise ToolError(f"DB がありません: {DB_PATH}。{hint}")
    try:
        with closing(sqlite3.connect(f"{DB_PATH.as_uri()}?mode=ro", uri=True)) as conn:
            conn.row_factory = sqlite3.Row
            return conn.execute(sql, params).fetchall()
    except sqlite3.Error as e:
        raise ToolError(f"DB を読めません ({e}): {DB_PATH}。{hint}") from e


def _jst_midnight(name: str, value: str, days: int = 0) -> str:
    """日本時間の日付 (+days) の 0 時を、SQLite の datetime() と比べられる UTC 表記にする。"""
    try:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ValueError
        day = date.fromisoformat(value) + timedelta(days=days)
        start = datetime(day.year, day.month, day.day, tzinfo=JST).astimezone(timezone.utc)
    except (ValueError, OverflowError):
        raise ToolError(f"{name} は実在する日付を YYYY-MM-DD で指定してください: {value!r}") from None
    return start.strftime("%Y-%m-%d %H:%M:%S")


@mcp.tool()
def search_news(
    keyword: Annotated[str | None, Field(description="タイトルに含まれる語。英字の大小は区別しない")] = None,
    since: Annotated[str | None, Field(description="この日以降に公開 (YYYY-MM-DD、日本時間、当日を含む)")] = None,
    until: Annotated[str | None, Field(description="この日以前に公開 (YYYY-MM-DD、日本時間、当日を含む)")] = None,
    source: Annotated[Source | None, Field(description="出どころ")] = None,
) -> SearchResult:
    """保存した Claude Code のニュースを検索する。引数はすべて省略できる。

    該当件数 total と、公開日時の新しい順に最大50件を返す。
    0件のときは stored_range に保存データの期間を返すので、記事がないのか未収集なのかを確かめる。
    """
    source_where, source_params = ([], [])
    if source:
        source_where, source_params = ["source = ?"], [source]
    where, params = list(source_where), list(source_params)
    if keyword and keyword.strip():
        escaped = keyword.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        where.append("title LIKE ? ESCAPE '\\'")
        params.append(f"%{escaped}%")
    if since:
        where.append("datetime(published_at) >= ?")
        params.append(_jst_midnight("since", since))
    if until:
        where.append("datetime(published_at) < ?")
        params.append(_jst_midnight("until", until, days=1))

    # 形式の確認を済ませてから前後関係を比べる
    if since and until and since > until:
        raise ToolError(f"since ({since}) は until ({until}) 以前の日付にしてください")

    clause = f" WHERE {' AND '.join(where)}" if where else ""
    total = _query(f"SELECT COUNT(*) FROM items{clause}", params)[0][0]
    rows = _query(
        f"SELECT id, source, title, url, published_at FROM items{clause} "
        "ORDER BY datetime(published_at) DESC, id DESC LIMIT ?",
        [*params, LIMIT],
    )

    stored_range = None
    if total == 0:
        dated = " AND ".join([*source_where, "published_at IS NOT NULL"])
        ends = [
            _query(
                f"SELECT published_at FROM items WHERE {dated} ORDER BY datetime(published_at) {order} LIMIT 1",
                source_params,
            )
            for order in ("ASC", "DESC")
        ]
        stored_range = StoredRange(*(r[0][0] if r else None for r in ends))
    return SearchResult(total, [Article(**row) for row in rows], stored_range)


@mcp.tool()
def get_article(id: Annotated[int, Field(description="search_news が返した記事の id")]) -> ArticleDetail:
    """記事1件の情報を返す。本文は保存していないので、内容は url の先にある。"""
    # SQLite の整数に収まらない id は、存在しない id として扱う
    rows = (
        _query("SELECT id, source, title, url, published_at, fetched_at FROM items WHERE id = ?", [id])
        if -(2**63) <= id < 2**63
        else []
    )
    if not rows:
        raise ToolError(f"id {id} の記事はありません。search_news で id を確かめてください")
    return ArticleDetail(**rows[0])


if __name__ == "__main__":
    mcp.run()
