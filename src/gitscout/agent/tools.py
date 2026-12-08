from __future__ import annotations
import json
from typing import TYPE_CHECKING
from langchain_core.tools import BaseTool, tool
from gitscout.github.client import GitHubClient

if TYPE_CHECKING:
    from gitscout.memory.store import Store


def build_github_tools(client: GitHubClient) -> list[BaseTool]:
    @tool
    async def search_github_repos(keyword: str, since_date: str, min_stars: int) -> str:
        """搜 GitHub 近期高星仓库。

        Args:
            keyword: 英文关键词（中文效果差，请译为英文），如 "LLM agent" "rust async"。
            since_date: 起始日期 YYYY-MM-DD，建议不超过 30 天前。
            min_stars: 最低 star 数，建议 50~500，过低返回噪声。

        Returns: JSON 列表，每项含 full_name/url/description/stars/language，最多 20 条。
        """
        repos = await client.search_recent_repos(keyword, since_date=since_date, min_stars=min_stars)
        return json.dumps([r.__dict__ for r in repos], ensure_ascii=False)

    @tool
    async def get_repo_readme(owner: str, repo: str) -> str:
        """取某 GitHub 仓库 README 原文。"""
        return await client.get_readme(owner, repo)

    return [search_github_repos, get_repo_readme]


def build_history_tools(store: "Store") -> list[BaseTool]:
    @tool
    def get_recent_recommendations(limit: int = 10) -> str:
        """查最近推荐过的仓库(日期/分数)。返回 JSON。"""
        return json.dumps(store.recent_recommendations(limit=limit), ensure_ascii=False)

    return [get_recent_recommendations]


def build_memory_tools(store: "Store") -> list[BaseTool]:
    """用户偏好记忆工具。用户说"我喜欢/不喜欢/记住 X"时调用。"""

    @tool
    def remember_preference(content: str, kind: str = "general") -> str:
        """记住用户的一条偏好/事实/兴趣。
        content: 自然语言描述，例如"喜欢 Rust 后端项目"。
        kind: 分类，可选 like/dislike/interest/fact/general。
        返回偏好 ID。
        """
        pid = store.add_preference(content, kind=kind)
        return json.dumps({"ok": True, "id": pid, "content": content, "kind": kind}, ensure_ascii=False)

    @tool
    def recall_preferences(query: str = "", limit: int = 10) -> str:
        """检索用户已记住的偏好。query 为空返回最近 N 条；否则做关键词模糊匹配。
        返回 JSON 列表，每项含 id/kind/content/created_at。
        """
        rows = store.search_preferences(query=query, limit=limit)
        return json.dumps(rows, ensure_ascii=False)

    @tool
    def forget_preference(pref_id: int) -> str:
        """忘掉某条偏好（按 id）。"""
        ok = store.delete_preference(pref_id)
        return json.dumps({"ok": ok, "id": pref_id}, ensure_ascii=False)

    return [remember_preference, recall_preferences, forget_preference]
