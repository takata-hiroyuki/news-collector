# news-collector Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Steps use checkbox syntax.

**Goal:** `news-collector` が config.toml の対象から新着を取得し、SQLite に保存する。
**Architecture:** 情報源ごとの fetch 関数 → runner が失敗を集計 → storage が保存。CLI が設定と終了コードを扱う。
**Tech Stack:** Python >=3.11、httpx、sqlite3、tomllib、argparse、pytest、unittest.mock
**Spec:** docs/2026-12-29-news-collector-design.md

## Global Constraints
- 依存は httpx のみ（開発用に pytest）。テストはネットワークに接続しない。`.env` は読まない。
- git リポジトリではないため、コミットのステップはない。

## Review Focus
- 再実行で同じ URL が来る → 増えない（Task 1）
- API が想定外の形（エラーの dict など）→ その情報源だけ失敗（Task 2, 3）
- 403/429 などの HTTP エラー → その情報源だけ失敗（Task 2, 3）
- config がない・壊れている・知らない情報源・全部無効 → 終了コード 2（Task 4）
- GITHUB_TOKEN が GitHub 以外に送られない（Task 2）

## Task 1: storage
Files: pyproject.toml, src/news_collector/{__init__,models,storage}.py, tests/test_storage.py
Produces: `Item(source: str, title: str, url: str, published_at: str | None)`（frozen dataclass）; `save_items(db_path: str | Path, items: list[Item]) -> int`（新規件数。テーブルと親ディレクトリは必要なら作る。fetched_at は UTC の ISO 8601）
- [ ] テスト: `test_save_inserts_items`、`test_duplicate_url_is_ignored`（2回目は 0）
- [ ] 失敗を確認 → 実装 → 成功を確認

## Task 2: sources
Files: src/news_collector/sources/{__init__,zenn,qiita,github_releases}.py, tests/test_sources.py
Produces: 各モジュールの `fetch(client: httpx.Client, settings: dict) -> list[Item]`; `sources.SOURCES: dict[str, tuple[fetch, str]]`（名前 → (関数, 必須キー `topic`/`tag`/`repo`)）
- Zenn: GET https://zenn.dev/api/articles params topicname, order=latest, count。url = https://zenn.dev + path
- Qiita: GET https://qiita.com/api/v2/tags/{tag}/items params per_page, page=1。published_at = created_at
- GitHub: GET https://api.github.com/repos/{repo}/releases params per_page。title = name or tag_name、url = html_url、draft は除外。GITHUB_TOKEN があれば Authorization ヘッダ
- 全て `raise_for_status()`。limit の既定は 50
- [ ] テスト: 各情報源の変換と呼び出し引数、HTTPStatusError の伝播、dict が返る場合に例外、トークンの有無
- [ ] 失敗を確認 → 実装 → 成功を確認

## Task 3: runner
Files: src/news_collector/runner.py, tests/test_runner.py
Consumes: SOURCES, save_items
Produces: `SourceResult(name: str, fetched: int, saved: int, error: str | None)`; `run(sources: dict[str, dict], db_path, client) -> list[SourceResult]`; `exit_code(results) -> int`（成功が一つもなければ 1、他は 0）
- 取得の例外は結果に記録して次へ。
- [ ] テスト: 1つ失敗しても他が保存される、全部失敗で 1、0件は成功
- [ ] 失敗を確認 → 実装 → 成功を確認

## Task 4: config と CLI
Files: src/news_collector/{config,cli}.py, config.toml, tests/{test_config,test_cli}.py, CLAUDE.md
Produces: `ConfigError`; `load_config(path) -> Config(db_path: str, sources: dict[str, dict])`（enabled=false は除く）; `cli.main(argv: list[str] | None = None) -> int`
- [ ] テスト: 読み込み、各設定エラー、--db の優先、終了コード 0/1/2、失敗は stderr
- [ ] 失敗を確認 → 実装 → 成功を確認
- [ ] `news-collector` を実際に実行して DB を確認、CLAUDE.md にコマンドを追記
