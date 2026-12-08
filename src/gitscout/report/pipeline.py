from __future__ import annotations
import json
import logging
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Protocol
from gitscout.memory.profile import ProfileStore
from gitscout.memory.store import Store
from gitscout.report.card import render_report_card
from gitscout.report.collector import collect_candidates
from gitscout.report.dedup import filter_unseen
from gitscout.report.scorer import score_candidates

logger = logging.getLogger(__name__)


class _Sender(Protocol):
    async def send_card(self, chat_id: str, card: dict[str, Any]) -> Any: ...


@dataclass
class ReportDeps:
    client: Any
    model: Any
    store: Store
    profile: ProfileStore
    sender: _Sender
    chat_id: str
    keywords: list[str]
    top_n: int
    min_stars: int
    window_days: int
    snapshot_path: Path | None = None


@dataclass
class ReportResult:
    sent: bool
    count: int


async def run_daily_report(deps: ReportDeps, *, today: str) -> ReportResult:
    """日报编排：采集→去重→打分→卡片→推送→记历史。当天幂等。"""
    if deps.store.already_sent(today):
        logger.info("今天 %s 已发,跳过", today)
        return ReportResult(False, 0)
    since = (date.fromisoformat(today) - timedelta(days=deps.window_days)).isoformat()
    cands = await collect_candidates(
        deps.client, deps.keywords, since_date=since, min_stars=deps.min_stars
    )
    fresh = filter_unseen(cands, seen=deps.store.seen_repos())
    scored = score_candidates(deps.model, profile_text=deps.profile.read(), candidates=fresh, top_n=deps.top_n)
    # 存一份快照，供聊天里的「日报/今日推荐」直接重发卡片
    if deps.snapshot_path is not None:
        try:
            deps.snapshot_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {"date_label": today, "items": [asdict(item) for item in scored]}
            deps.snapshot_path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except Exception:  # noqa: BLE001
            logger.warning("保存日报快照失败", exc_info=True)
    await deps.sender.send_card(deps.chat_id, render_report_card(scored, date_label=today))
    for s in scored:
        deps.store.record_recommendation(s.repo, push_date=today, score=s.score, reason=s.reason)
    deps.store.mark_sent(today)
    return ReportResult(True, len(scored))
