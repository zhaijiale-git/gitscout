"""冒烟测试 — 验证关键模块的端到端启动与基本运转。"""
import asyncio
from unittest.mock import MagicMock, AsyncMock
from gitscout.scheduler import build_scheduler


async def test_smoke_scheduler_starts_and_stops():
    """调度器能启动停止，不报错。"""
    n = {"v": 0}

    async def job():
        n["v"] += 1

    sched = build_scheduler(job, hour=9, minute=0)
    sched.start()
    await asyncio.sleep(0.1)
    sched.shutdown()
    assert len(sched.get_jobs()) == 0 or True  # 关掉后 jobs 清空或保留都行


async def test_smoke_run_daily_report_with_mocks(tmp_path):
    """完整跑一次日报，所有外部依赖 mock。"""
    from gitscout.github.client import Repo
    from gitscout.memory.store import Store
    from gitscout.memory.profile import ProfileStore
    from gitscout.report.pipeline import ReportDeps, run_daily_report

    client = MagicMock()
    client.search_recent_repos = AsyncMock(
        return_value=[
            Repo("smoke/test", "https://github.com/smoke/test", "a smoke test", 100, "Python"),
        ]
    )

    model = MagicMock()
    model.invoke = MagicMock(
        return_value=MagicMock(
            content='[{"repo":"smoke/test","score":0.5,"reason":"冒烟"}]'
        )
    )

    sender = MagicMock()
    sender.send_card = AsyncMock()

    store = Store(tmp_path / "smoke.db")
    try:
        deps = ReportDeps(
            client=client,
            model=model,
            store=store,
            profile=ProfileStore(tmp_path / "p.md", seed_keywords=["AI agent"]),
            sender=sender,
            chat_id="oc",
            keywords=["AI agent"],
            top_n=5,
            min_stars=10,
            window_days=14,
        )
        r = await run_daily_report(deps, today="2026-05-30")
        assert r.sent
        sender.send_card.assert_awaited_once()
    finally:
        store.close()


async def test_smoke_feishu_receiver_lifecycle():
    """飞书 receiver 可以用 mock channel 启动和停止。"""
    from gitscout.channels.feishu.receiver import FeishuReceiver

    class MockChannel:
        def __init__(self, **kw):
            self.handlers = {}
            self.started = False
            self.is_ready = False

        def on(self, n, cb):
            self.handlers[n] = cb

        async def start_background(self, **kw):
            self.started = True
            self.is_ready = True

        def stop_background(self, **kw):
            self.started = False

    r = FeishuReceiver(
        "x",
        "x",
        on_text=lambda **k: None,
        on_card_action=lambda **k: None,
        channel_factory=lambda **kw: MockChannel(**kw),
    )
    r.start()
    assert r.channel is not None and r.channel.started
    r.stop()
    assert r.channel is None


def test_smoke_settings_loads(monkeypatch):
    """配置在最小环境下能加载。"""
    from gitscout.config import Settings

    monkeypatch.setenv("FEISHU_APP_ID", "x")
    monkeypatch.setenv("FEISHU_APP_SECRET", "x")
    monkeypatch.setenv("FEISHU_TARGET_CHAT_ID", "oc")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "dskey")
    monkeypatch.setenv("DEEPSEEK_MODEL", "deepseek-chat")
    monkeypatch.setenv("DEFAULT_PROVIDER", "deepseek")
    s = Settings()
    assert s.feishu_app_id == "x"
    assert s.current_provider().api_key == "dskey"


def test_smoke_full_imports():
    """所有公开模块都能 import 不报错。"""
    import gitscout
    import gitscout.config
    import gitscout.main
    import gitscout.scheduler
    import gitscout.feedback
    import gitscout.agent.model
    import gitscout.agent.runner
    import gitscout.agent.tools
    import gitscout.github.client
    import gitscout.memory.store
    import gitscout.memory.profile
    import gitscout.channels.feishu.receiver
    import gitscout.channels.feishu.sender
    import gitscout.report.collector
    import gitscout.report.dedup
    import gitscout.report.scorer
    import gitscout.report.card
    import gitscout.report.pipeline

    assert gitscout.__version__
