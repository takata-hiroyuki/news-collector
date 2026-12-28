import tomllib
from dataclasses import dataclass
from pathlib import Path

from news_collector.sources import SOURCES


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    db_path: str
    sources: dict[str, dict]


def load_config(path: str | Path) -> Config:
    try:
        with open(path, "rb") as f:
            data = tomllib.load(f)
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        raise ConfigError(f"{path} を読めません: {e}") from e

    database = data.get("database", {})
    sources = data.get("sources", {})
    if not isinstance(database, dict) or not isinstance(sources, dict):
        raise ConfigError("[database] と [sources.*] はテーブルで指定してください")

    enabled = {}
    for name, settings in sources.items():
        if name not in SOURCES:
            raise ConfigError(f"知らない情報源です: {name}")
        if not isinstance(settings, dict):
            raise ConfigError(f"[sources.{name}] はテーブルで指定してください")
        settings = dict(settings)
        if not settings.pop("enabled", True):
            continue
        key = SOURCES[name][1]
        if not settings.get(key):
            raise ConfigError(f"[sources.{name}] に {key} がありません")
        enabled[name] = settings
    if not enabled:
        raise ConfigError("有効な情報源がありません")
    return Config(database.get("path", "data/news.db"), enabled)
