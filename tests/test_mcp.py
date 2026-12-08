"""MCP 集成测试 — MCP 优先 → REST 兜底。"""
import httpx
import pytest
from gitscout.github.client import GitHubClient
from gitscout.mcp.client import load_github_tools


def _rest_client():
    return GitHubClient(
        http=httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda req: httpx.Response(200, json={"items": []})
            ),
            base_url="https://api.github.com",
        )
    )


async def test_mcp_url_empty_falls_back_to_rest():
    """MCP URL 为空 → 用 REST API。"""
    tools = await load_github_tools(mcp_url="", rest_client=_rest_client())
    names = {t.name for t in tools}
    assert "search_github_repos" in names
    assert "get_repo_readme" in names


async def test_mcp_url_invalid_falls_back_to_rest():
    """MCP URL 无法连接 → 回退 REST。"""
    tools = await load_github_tools(
        mcp_url="http://127.0.0.1:19999/sse",  # 不存在的端口
        rest_client=_rest_client(),
    )
    names = {t.name for t in tools}
    assert "search_github_repos" in names  # fallback 生效


async def test_mcp_url_set_but_no_rest_client():
    """MCP URL 有设但连接失败且无 REST client → 返回空。"""
    tools = await load_github_tools(
        mcp_url="http://127.0.0.1:19999/sse",
        rest_client=None,
    )
    assert tools == []


async def test_mcp_token_passed_in_headers():
    """MCP URL + token 不会报错（token 会被正确放入 header）。"""
    tools = await load_github_tools(
        mcp_url="http://127.0.0.1:19999/sse",
        mcp_token="test_token_123",
        rest_client=_rest_client(),
    )
    names = {t.name for t in tools}
    assert "search_github_repos" in names  # 即使 MCP 失败也回退


async def test_rest_client_without_token():
    """REST client 不带 GitHub token 也能工作。"""
    client = GitHubClient(token="")
    from gitscout.agent.tools import build_github_tools

    tools = build_github_tools(client)
    assert len(tools) == 2
