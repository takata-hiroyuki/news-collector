from dataclasses import dataclass


@dataclass(frozen=True)
class Item:
    source: str
    title: str
    url: str
    published_at: str | None
