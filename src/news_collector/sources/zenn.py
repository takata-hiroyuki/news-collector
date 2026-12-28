import httpx

from news_collector.models import Item


def fetch(client: httpx.Client, settings: dict) -> list[Item]:
    response = client.get(
        "https://zenn.dev/api/articles",
        params={"topicname": settings["topic"], "order": "latest", "count": settings.get("limit", 50)},
    )
    response.raise_for_status()
    return [
        Item("zenn", a["title"], "https://zenn.dev" + a["path"], a.get("published_at"))
        for a in response.json()["articles"]
    ]
