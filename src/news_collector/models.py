from dataclasses import dataclass


@dataclass(frozen=True)
class Item:
    source: str
    title: str
    url: str
    published_at: str | None


def average_title_length(items: list[Item]) -> float:
    """記事タイトルの平均文字数を返す。"""
    return sum(len(item.title) for item in items) / len(items)
