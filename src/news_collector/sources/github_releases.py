import os

import httpx

from news_collector.models import Item


def fetch(client: httpx.Client, settings: dict) -> list[Item]:
    token = os.environ.get("GITHUB_TOKEN")
    response = client.get(
        f"https://api.github.com/repos/{settings['repo']}/releases",
        params={"per_page": settings.get("limit", 50)},
        headers={"Authorization": f"Bearer {token}"} if token else {},
    )
    response.raise_for_status()
    return [
        Item("github_releases", r["name"] or r["tag_name"], r["html_url"], r.get("published_at"))
        for r in response.json()
        if not r["draft"]
    ]
