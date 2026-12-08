"""GitHub MCP 客户端。

架构：MCP 优先 → REST API 兜底。

用法：
    tools = await load_github_tools(mcp_url=..., mcp_token=..., rest_client=github)
    # 如果 MCP URL 有配且连接成功 → 返回 MCP 工具
    # 如果 MCP URL 为空或连接失败 → 返回 REST API 工具
"""

from __future__ import annotations
import logging
from typing import Any

from langchain_core.tools import BaseTool

logger = logging.getLogger(__name__)


async def load_github_tools(
    *,
    mcp_url: str = "",
    mcp_token: str = "",
    rest_client: Any = None,
) -> list[BaseTool]:
    """加载 GitHub 工具：MCP 优先，REST 兜底。

    Args:
        mcp_url: GitHub MCP Server URL（如 https://mcp.github.com/sse）。
                 留空则跳过 MCP，直接用 REST。
        mcp_token: MCP 鉴权 Token。
        rest_client: GitHubClient 实例（REST 兜底用）。

    Returns:
        LangChain BaseTool 列表，可直接传给 create_deep_agent(tools=...)。
    """
    if mcp_url:
        mcp_tools = await _try_load_mcp_tools(mcp_url, mcp_token)
        if mcp_tools:
            logger.info("MCP 工具已加载: %d 个 (%s)", len(mcp_tools), mcp_url)
            return mcp_tools
        logger.warning("MCP 连接失败，回退到 REST API")

    # REST API 兜底
    if rest_client is not None:
        from gitscout.agent.tools import build_github_tools

        rest_tools = build_github_tools(rest_client)
        logger.info("REST API 工具已加载: %d 个", len(rest_tools))
        return rest_tools

    logger.error("没有可用的 GitHub 数据源（MCP URL 为空且无 REST client）")
    return []


async def _try_load_mcp_tools(url: str, token: str) -> list[BaseTool]:
    """尝试连接 MCP server 并加载工具。失败返回空列表。"""
    try:
        from langchain_mcp_adapters.sessions import SSEConnection
        from langchain_mcp_adapters.tools import load_mcp_tools

        headers: dict[str, Any] | None = None
        if token:
            headers = {"Authorization": f"Bearer {token}"}

        # 如果 URL 以 http:// 或 https:// 开头，用 SSE 传输
        conn: SSEConnection = {
            "transport": "sse",
            "url": url,
            "timeout": 15.0,  # 连接超时
            "sse_read_timeout": 300.0,
        }
        if headers:
            conn["headers"] = headers

        tools = await load_mcp_tools(connection=conn)
        return tools
    except Exception:
        logger.warning("MCP 加载失败: %s", url, exc_info=True)
        return []


async def load_all_mcp_tools(
    urls: dict[str, str] | None = None,
    *,
    default_token: str = "",
) -> list[BaseTool]:
    """批量加载多个 MCP server 的工具。

    Args:
        urls: {name: url} 映射，如 {"github": "https://...", "other": "https://..."}
        default_token: 默认 Token。

    Returns:
        所有 MCP server 的工具合集。
    """
    if not urls:
        return []

    all_tools: list[BaseTool] = []
    for name, url in urls.items():
        tools = await _try_load_mcp_tools(url, default_token)
        if tools:
            logger.info("MCP[%s] 加载成功: %d 个工具", name, len(tools))
            all_tools.extend(tools)
        else:
            logger.warning("MCP[%s] 加载失败，跳过", name)
    return all_tools
