# news-collector 設計書

日付: 2026-12-29
状態: 承認済み（2026-12-29、config.toml と mock の指定を追加）

## 目的（なぜ作るか）

Claude Code 関連の話題を週に一度まとめて把握できるよう、3つの情報源から記事とリリース情報を集めて SQLite に保存する。

## ゴール

- 次の3つの情報源から新着を取得する
  - Zenn: タグ `claudecode`
  - Qiita: タグ `ClaudeCode`
  - GitHub Releases: `anthropics/claude-code`
- 取得した項目を SQLite に保存する。同じ URL は二重に保存しない。
- コマンド `news-collector` で実行する。
- 一つの情報源が失敗しても、残りの情報源は続けて処理する。
- すべての情報源が失敗した場合は終了コード 1 で終わる。一つでも成功すれば終了コード 0 で終わる。
- 失敗した情報源は標準エラー出力にエラーを表示する。
- pytest でテストする。テストはネットワークに接続しない。

## ノンゴール

- 記事の要約や翻訳はしない。
- 週報の配信（Slack、メール など）はしない。読み手と配信方法は後で決める。
- 定期実行（cron など）の設定は作らない。
- 既存の記事の更新や削除の追跡はしない。

## アンチゴール

- 一つの情報源の失敗で、全体が止まること。

## 制約

- Python 3.11 以上。
- テストは pytest。
- 収集元の API 応答の形式は、実装時に実物で確かめる。
- `.env` は読まない。GitHub のトークンは任意で、環境変数 `GITHUB_TOKEN` があれば使う。

## 方針の比較

1. **標準ライブラリだけで作る**（urllib、xml、sqlite3）
   - 依存がなくて軽い。HTTP まわりの書き方が冗長になる。
2. **httpx を使う**（HTTP）と標準ライブラリの sqlite3 を組み合わせる
   - 依存は1つだけ増える。HTTP の扱いがすっきりし、テストもモックしやすい。
3. **ORM（SQLAlchemy など）を使う**
   - 今回の規模には大きすぎる。

**採用: 2**。依存を1つに抑えつつ、テストしやすさを優先する。

## 構成

```
pyproject.toml                  # [project.scripts] news-collector = news_collector.cli:main
src/news_collector/
  cli.py                        # 引数の解釈、終了コードの決定
  runner.py                     # 情報源を順に実行し、失敗を集計する
  storage.py                    # SQLite の作成と保存（INSERT OR IGNORE）
  sources/
    base.py                     # 情報源の共通の型（名前と fetch 関数）
    zenn.py
    qiita.py
    github_releases.py
tests/
  test_runner.py
  test_storage.py
  test_sources.py               # HTTP はモックし、レスポンスの変換を確かめる
  test_cli.py
```

## データ

テーブル `items`:

| 列 | 内容 |
|---|---|
| id | 主キー |
| source | `zenn` / `qiita` / `github_releases` |
| title | タイトル |
| url | 一意制約（UNIQUE） |
| published_at | 公開日時（取れない場合は NULL） |
| fetched_at | 取得した日時 |

## 動作

1. CLI が引数を読む。既定の DB は `./data/news.db`。`--db` で変更できる。
2. 各情報源を順に実行する。
3. 取得に失敗した情報源はエラーを記録し、次へ進む。
4. 取得できた項目は `INSERT OR IGNORE` で保存する。
5. 集計して表示する（情報源ごとの件数、新規保存数、失敗）。
6. 終了コードを決める。
   - 情報源が一つも成功しなかった場合は 1。
   - 一つでも成功した場合は 0。
   - 成功した情報源が 0 件だった場合も「成功」と数える（エラーがないため）。

## 私の判断

- 読み手と配信方法は未定。今回は、ターミナルの表示と SQLite への保存までとする。
- 取得件数の上限は、情報源ごとに直近 50 件とする（API の既定の範囲に合わせる）。
- GitHub は `GITHUB_TOKEN` があれば使い、なければ認証なしで呼ぶ。
- DB の既定の場所は `./data/news.db`。

## 追加の指定（承認時）

- 取得対象は `config.toml` で設定する。情報源ごとに、対象（topic / tag / repo）、件数（limit）、有効・無効（enabled）を指定する。DB の場所も指定できる。
- `--config` で設定ファイルを指定する（既定は `./config.toml`）。`--db` は設定より優先する。
- 設定の誤り（ファイルがない、書式が不正、知らない情報源、有効な情報源がない）は、終了コード 2 で終わる。
- テストは mock（`unittest.mock`）を使う。
- 今回の範囲は、取得して SQLite に保存するところまで。
