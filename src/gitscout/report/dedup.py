from __future__ import annotations
from gitscout.github.client import Repo


def filter_unseen(candidates: list[Repo], *, seen: set[str]) -> list[Repo]:
    """对历史已推荐去重。"""
    return [r for r in candidates if r.full_name not in seen]
