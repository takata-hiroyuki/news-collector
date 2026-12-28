# news-collector

Claude Code 関連のニュースを集めて SQLite に保存する CLI。

## MCP サーバー

保存した記事を Claude Code から検索できます（`mcp_server/server.py`、stdio）。DB は読み取り専用で開き、場所はリポジトリの `data/news.db` に固定です（`config.toml` は読みません）。

| ツール | 引数 | 返すもの |
|---|---|---|
| `search_news` | `keyword`（タイトルの部分一致）、`since` / `until`（`YYYY-MM-DD`、日本時間、両端を含む）、`source`（`zenn` / `qiita` / `github_releases`）。すべて省略可 | 該当件数と、新しい順に最大50件 |
| `get_article` | `id` | 記事1件の情報 |

本文は保存していないので返しません。

先に `news-collector` を実行してください。収集は情報源ごとに直近50件なので、期間を指定して探すにはこまめに実行します。

インストールと Claude Code への登録（パスは絶対パスにします）:

```bash
uv pip install --python .venv/bin/python -e '.[mcp]'
claude mcp add news -- /絶対パス/.venv/bin/python /絶対パス/mcp_server/server.py
```

接続は Claude Code の `/mcp` で確認します。
