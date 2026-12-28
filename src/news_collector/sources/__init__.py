from news_collector.sources import github_releases, qiita, zenn

# 情報源の名前 -> (取得関数, config.toml の必須キー)
SOURCES = {
    "zenn": (zenn.fetch, "topic"),
    "qiita": (qiita.fetch, "tag"),
    "github_releases": (github_releases.fetch, "repo"),
}
