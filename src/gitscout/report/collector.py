from __future__ import annotations
import logging
from gitscout.github.client import GitHubClient, Repo

logger = logging.getLogger(__name__)


async def collect_candidates(
    client: GitHubClient, keywords: list[str], *, since_date: str, min_stars: int
) -> list[Repo]:
    """多源采集，单源失败隔离不影响其他源。全部源失败时抛异常。"""
    seen: dict[str, Repo] = {}
    failures = 0
    total = len(keywords)
    for kw in keywords:
        try:
            repos = await client.search_recent_repos(kw, since_date=since_date, min_stars=min_stars)
        except Exception:  # noqa: BLE001 — 单源失败隔离
            failures += 1
            logger.warning("采集源失败,跳过 %r (%d/%d)", kw, failures, total, exc_info=True)
            continue
        for r in repos:
            seen.setdefault(r.full_name, r)
    if total > 0 and failures == total:
        raise RuntimeError(f"全部 {total} 个关键词采集都失败（GitHub API 不可用？）")
    return list(seen.values())
