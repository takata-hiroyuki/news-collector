# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## コマンド

```bash
uv venv .venv && uv pip install --python .venv/bin/python -e '.[dev]'   # 初回セットアップ
.venv/bin/pytest                                        # 全テスト
.venv/bin/pytest tests/test_cli.py::test_config_error_exits_2   # 1件だけ
.venv/bin/news-collector                                # ./config.toml を読んで収集（--config / --db で変更）
```

lint は設定していません。 `main` 向けの PR では、GitHub Actions（`.github/workflows/test.yml`）が Python 3.11 と 3.12 で pytest を実行します。

## アーキテクチャ

Claude Code のニュースを集めて SQLite に保存する CLI（週報の生成・配信は未実装）。`cli.py` → `config.py` → `runner.py` → `sources/*` → `storage.py` の順に流れます。

- 情報源を増やすときは、`sources/` に `fetch(client, settings) -> list[Item]` を書き、`sources/__init__.py` の `SOURCES` に必須キーとともに登録し、`config.toml` に節を足します。
- `fetch` は失敗を例外のまま投げます。受け止めるのは `runner.py` だけです。
- 終了コード: 0 = 1つ以上成功、1 = 全情報源が失敗、2 = 設定エラー。
- テストは `unittest.mock` を使い、ネットワークに接続しません。
- 仕様は `docs/2026-12-29-news-collector-design.md`（設計書）にあります。
- `.env` は読まない・表示しない。

## フォルダ構成

```
.
├── .github/workflows/   # PR で pytest を実行
├── config.toml          # 取得対象・件数・有効/無効・DB の場所
├── pyproject.toml       # 依存と news-collector コマンドの定義
├── src/news_collector/  # 本体
│   └── sources/         # 情報源ごとの取得処理（zenn / qiita / github_releases）
├── tests/               # pytest（通信は mock）
├── docs/                # 設計書
│   └── superpowers/plans/  # 実装計画
└── data/                # news.db の保存先（実行時に作られる）
```

## Superpowers の利用

- このプロジェクトでは、superpowers プラグインのスキルを使ってください。
- 作業を始める前に、該当するスキルがないか確認し、あれば必ず呼び出してください（例: 新機能の設計には `superpowers:brainstorming`、バグ調査には `superpowers:systematic-debugging`、完了を宣言する前には `superpowers:verification-before-completion`）。
