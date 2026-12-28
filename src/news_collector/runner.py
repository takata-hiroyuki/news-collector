from dataclasses import dataclass
from pathlib import Path

import httpx

from news_collector.sources import SOURCES
from news_collector.storage import save_items


@dataclass(frozen=True)
class SourceResult:
    name: str
    fetched: int
    saved: int
    error: str | None


def run(sources: dict[str, dict], db_path: str | Path, client: httpx.Client) -> list[SourceResult]:
    results = []
    for name, settings in sources.items():
        fetch, _ = SOURCES[name]
        try:
            items = fetch(client, settings)
            saved = save_items(db_path, items)
        except Exception as e:  # 一つの失敗で全体を止めない
            results.append(SourceResult(name, 0, 0, f"{type(e).__name__}: {e}"))
        else:
            results.append(SourceResult(name, len(items), saved, None))
    return results


def exit_code(results: list[SourceResult]) -> int:
    return 0 if any(r.error is None for r in results) else 1
