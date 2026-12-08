import httpx
import pytest
from gitscout.github.client import GitHubClient, Repo
from gitscout.agent.tools import build_github_tools


def _client(handler):
    return GitHubClient(
        http=httpx.AsyncClient(
            transport=httpx.MockTransport(handler), base_url="https://api.github.com"
        )
    )


async def test_search_parses():
    def h(req):
        assert req.url.path == "/search/repositories"
        return httpx.Response(
            200,
            json={
                "items": [
                    {
                        "full_name": "a/b",
                        "html_url": "u",
                        "description": "d",
                        "stargazers_count": 1200,
                        "language": "Python",
                    }
                ]
            },
        )

    repos = await _client(h).search_recent_repos("AI agent", since_date="2026-05-15", min_stars=50)
    assert repos == [Repo("a/b", "u", "d", 1200, "Python")]


async def test_search_error_raises():
    def h(req):
        return httpx.Response(503, json={})

    with pytest.raises(httpx.HTTPStatusError):
        await _client(h).search_recent_repos("x", since_date="2026-05-15", min_stars=1)


async def test_tools_invoke():
    def h(req):
        if req.url.path.endswith("/readme"):
            return httpx.Response(200, text="readme body")
        return httpx.Response(
            200,
            json={
                "items": [
                    {
                        "full_name": "a/b",
                        "html_url": "u",
                        "description": "d",
                        "stargazers_count": 9,
                        "language": "Go",
                    }
                ]
            },
        )

    tools = {t.name: t for t in build_github_tools(_client(h))}
    assert "readme body" in await tools["get_repo_readme"].ainvoke({"owner": "a", "repo": "b"})
    result = await tools["search_github_repos"].ainvoke(
        {"keyword": "rust", "since_date": "2026-05-01", "min_stars": 10}
    )
    assert "a/b" in result
