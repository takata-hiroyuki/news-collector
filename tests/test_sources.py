from unittest.mock import MagicMock

import httpx
import pytest

from news_collector.models import Item
from news_collector.sources import SOURCES, github_releases, qiita, zenn


def client_returning(data, status=200):
    client = MagicMock(spec=httpx.Client)
    client.get.return_value = httpx.Response(status, json=data, request=httpx.Request("GET", "https://example.test"))
    return client


def test_zenn_converts_articles():
    client = client_returning({"articles": [{"title": "Z", "path": "/u/articles/x", "published_at": "2026-12-29T00:00:00+09:00"}]})
    items = zenn.fetch(client, {"topic": "claudecode", "limit": 5})
    assert items == [Item("zenn", "Z", "https://zenn.dev/u/articles/x", "2026-12-29T00:00:00+09:00")]
    client.get.assert_called_once_with(
        "https://zenn.dev/api/articles", params={"topicname": "claudecode", "order": "latest", "count": 5}
    )


def test_qiita_converts_items():
    client = client_returning([{"title": "Q", "url": "https://qiita.com/u/items/1", "created_at": "2026-12-28T00:00:00+09:00"}])
    items = qiita.fetch(client, {"tag": "ClaudeCode"})
    assert items == [Item("qiita", "Q", "https://qiita.com/u/items/1", "2026-12-28T00:00:00+09:00")]
    client.get.assert_called_once_with(
        "https://qiita.com/api/v2/tags/ClaudeCode/items", params={"per_page": 50, "page": 1}
    )


def release(name, draft=False):
    return {"name": name, "tag_name": "v1.0.0", "html_url": f"https://github.com/o/r/releases/{name or 'x'}", "published_at": "2026-12-24T00:00:00Z", "draft": draft}


def test_github_converts_releases_skipping_drafts_and_falling_back_to_tag(monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    client = client_returning([release(""), release("d", draft=True)])
    items = github_releases.fetch(client, {"repo": "o/r", "limit": 10})
    assert [(i.source, i.title) for i in items] == [("github_releases", "v1.0.0")]
    client.get.assert_called_once_with(
        "https://api.github.com/repos/o/r/releases", params={"per_page": 10}, headers={}
    )


def test_github_sends_token_when_set(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "dummy")
    client = client_returning([])
    github_releases.fetch(client, {"repo": "o/r"})
    assert client.get.call_args.kwargs["headers"] == {"Authorization": "Bearer dummy"}


@pytest.mark.parametrize("name", ["zenn", "qiita"])
def test_token_is_not_sent_to_other_hosts(monkeypatch, name):
    monkeypatch.setenv("GITHUB_TOKEN", "dummy")
    client = client_returning({"articles": []} if name == "zenn" else [])
    fetch, key = SOURCES[name]
    fetch(client, {key: "t"})
    assert "headers" not in client.get.call_args.kwargs


@pytest.mark.parametrize("name", SOURCES)
def test_http_error_is_raised(name):
    fetch, key = SOURCES[name]
    with pytest.raises(httpx.HTTPStatusError):
        fetch(client_returning({"message": "rate limit"}, status=403), {key: "a/b"})


@pytest.mark.parametrize("name", SOURCES)
def test_unexpected_shape_is_raised(name):
    fetch, key = SOURCES[name]
    with pytest.raises((KeyError, TypeError)):
        fetch(client_returning({"message": "oops"}), {key: "a/b"})
