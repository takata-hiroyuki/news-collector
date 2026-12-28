import pytest

from news_collector.config import Config, ConfigError, load_config


def write(tmp_path, text):
    path = tmp_path / "config.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_loads_enabled_sources_and_db_path(tmp_path):
    path = write(tmp_path, '[database]\npath = "x.db"\n[sources.zenn]\ntopic = "t"\n[sources.qiita]\ntag = "T"\nenabled = false\n')
    assert load_config(path) == Config("x.db", {"zenn": {"topic": "t"}})


def test_default_db_path(tmp_path):
    assert load_config(write(tmp_path, '[sources.zenn]\ntopic = "t"\n')).db_path == "data/news.db"


@pytest.mark.parametrize(
    "text",
    [
        "[sources",                                  # 書式が不正
        "",                                          # 情報源がない
        '[sources.zenn]\ntopic = "t"\nenabled = false\n',  # 全部無効
        '[sources.zen]\ntopic = "t"\n',              # 知らない情報源
        "[sources.zenn]\n",                          # 必須キーがない
        'sources = "zenn"\n',                        # 型が違う
        'database = "x.db"\n[sources.zenn]\ntopic = "t"\n',  # 型が違う
    ],
)
def test_invalid_config_raises(tmp_path, text):
    with pytest.raises(ConfigError):
        load_config(write(tmp_path, text))


def test_missing_file_raises(tmp_path):
    with pytest.raises(ConfigError):
        load_config(tmp_path / "none.toml")
