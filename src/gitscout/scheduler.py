from __future__ import annotations
from typing import Awaitable, Callable
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger


def build_scheduler(
    job: Callable[[], Awaitable[None]],
    *,
    hour: int,
    minute: int,
    timezone: str = "Asia/Shanghai",
) -> AsyncIOScheduler:
    s = AsyncIOScheduler(timezone=timezone)
    s.add_job(
        job,
        CronTrigger(hour=hour, minute=minute),
        id="daily_report",
        misfire_grace_time=3600,  # 1 小时内错过仍补发，超过跳过
        coalesce=True,             # 堆积多次只跑一次
    )
    return s
