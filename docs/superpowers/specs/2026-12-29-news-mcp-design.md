# news 検索 MCP サーバー 設計書

日付: 2026-12-29
状態: 承認済み（2026-12-29）

## 目的（なぜ作るか）

貯めた記事を Claude Code から探せるようにする。想定する場面は「先週の Zenn の記事から Claude Code の記事を探す」。

## ゴール

- `mcp_server/server.py` に、公式 SDK（`mcp[cli]` 2系、`MCPServer`）を使った stdio の MCP サーバーを作る。
- ツールは `search_news` と `get_article` の2つ。

## ノンゴール

- 収集側（`src/news_collector/`、`config.toml`）は変えない。
- 本文の取得・保存、要約はしない。
- 収集の定期実行は設定しない。

## アンチゴール

- MCP サーバーが DB を書き換える、または作ってしまうこと。
- データがないだけなのに「記事がない」と受け取られること。

## 制約と既知の限界

- 保存されているのは `id`、`source`、`title`、`url`、`published_at`、`fetched_at` だけ。
- 収集は情報源ごとに直近50件。2026-12-29 時点の Zenn は約17時間分で、先週（12/21〜12/27）の記事は0件。今後は `news-collector` を1日に何度か実行して貯める。それでも取りこぼしはあり得る。

## 方針の比較

1. **A: `server.py` で `sqlite3` を使い、読み取り専用で開く**。1ファイルで完結し、収集側に触れない。テーブル定義が変わると、ここも直す。
2. **B: 検索処理を `storage.py` に足して呼ぶ**。DB の処理がまとまるが、収集側に変更が入る。

**採用: A**（軽く進めるため）。

## ツール

### search_news(keyword?, since?, until?, source?)

- `keyword`: タイトルの部分一致。英字の大小は区別しない。`%` と `_` は普通の文字として扱う。
- `since` / `until`: `YYYY-MM-DD`。日本時間で、両端の日を含む。保存された日時は `+09:00` と `Z` が混在するので、そろえてから比べる。`published_at` が NULL の項目は、期間を指定したときは含めない。
- `source`: `zenn` / `qiita` / `github_releases`。
- 返すもの: 該当した総件数と、公開日時の新しい順に最大50件（各項目は id、source、title、url、published_at）。
- 0件のとき: 指定した `source`（省略時は全体）の、保存データの最古と最新の日時も返す。

### get_article(id)

- 1件の全列を返す。存在しない id はツールのエラーにする。

### エラー

- 日付の形式が誤り、`since` が `until` より後、知らない `source`、DB ファイルがない場合は、直し方が分かるメッセージ付きのツールのエラーにする。

## その他

- DB の場所: `server.py` の位置を基準にした `data/news.db`。起動したフォルダに左右されない。`config.toml` は読まない。
- 依存: `pyproject.toml` の任意の依存に `mcp = ["mcp[cli]>=2,<3"]` を足し、`dev` にも含める（CI がテストできるように）。
- テスト: `tests/test_mcp_server.py`。仮の DB を作り、ネットワークに接続しない。
- 登録: `claude mcp add` のコマンドを README に書く。`.mcp.json` は作らない。

## 実装者に任せること

関数の分け方、返り値の型の定義、エラーメッセージの文面。
