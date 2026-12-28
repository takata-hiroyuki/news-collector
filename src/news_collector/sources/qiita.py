import httpx

from news_collector.models import Item


def fetch(client: httpx.Client, settings: dict) -> list[Item]:
    response = client.get(
        f"https://qiita.com/api/v2/tags/{settings['tag']}/items",
        params={"per_page": settings.get("limit", 50), "page": 1},
    )
    response.raise_for_status()
    return [Item("qiita", a["title"], a["url"], a.get("created_at")) for a in response.json()]
