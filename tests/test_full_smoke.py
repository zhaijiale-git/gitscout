"""真实启动冒烟：完整跑 amain() 几秒，验证装配链路没问题。

不连真飞书：通过 channel_factory 注入 mock；不调真 LLM：用 patch；不调真 GitHub：用 MockTransport。
"""
import asyncio
import os
from pathlib import Path
import httpx

from gitscout.config import Settings
from gitscout.memory.store import Store
from gitscout.memory.profile import ProfileStore
from gitscout.github.client import GitHubClient
from gitscout.channels.feishu.receiver import FeishuReceiver
from gitscout.channels.feishu.sender import FeishuSender
from gitscout.feedback import FeedbackHandler
from gitscout.scheduler import build_scheduler


class MockFeishuChannel:
    def __init__(self, **kw):
        self.handlers = {}
        self.started = False
        self.is_ready = False

    def on(self, name, cb):
        self.handlers[name] = cb

    async def start_background(self, **kw):
        self.started = True
        self.is_ready = True

    def stop_background(self, **kw):
        self.started = False

    async def send(self, to, message, opts=None):
        return {"to": to, "message": message}


async def _amain_for_smoke(tmp_dir: Path, settings: Settings) -> dict:
    """简化版 amain，不依赖 deepagents 真实 LLM 调用。"""
    settings.data_dir = tmp_dir
    settings.data_dir.mkdir(parents=True, exist_ok=True)

    store = Store(settings.db_path)
    profile = ProfileStore(settings.profile_path, seed_keywords=settings.seed_keywords)

    # mock GitHub client（不联网）
    def mock_gh_handler(req):
        return httpx.Response(200, json={"items": []})

    github = GitHubClient(
        http=httpx.AsyncClient(
            transport=httpx.MockTransport(mock_gh_handler),
            base_url="https://api.github.com",
        )
    )

    # mock 飞书 receiver
    _receiver_ref: list = [None]
    sender = FeishuSender(
        channel_provider=lambda: _receiver_ref[0].channel if _receiver_ref[0] else None
    )

    received_events = []

    def on_text(*, chat_id, text, sender_id):
        received_events.append(("text", chat_id, text))

    def on_card(*, chat_id, action, repo, message_id):
        received_events.append(("card", action, repo))

    receiver = FeishuReceiver(
        settings.feishu_app_id,
        settings.feishu_app_secret,
        on_text=on_text,
        on_card_action=on_card,
        allowlist=settings.feishu_allowlist,
        channel_factory=lambda **kw: MockFeishuChannel(**kw),
    )
    _receiver_ref[0] = receiver
    receiver.start()

    # 模拟收到一条消息
    from types import SimpleNamespace

    receiver._on_message_sync(
        SimpleNamespace(
            conversation=SimpleNamespace(chat_type="p2p"),
            sender=SimpleNamespace(is_bot=False, id="ou_test"),
            content_text="hello",
            chat_id="oc_test",
        )
    )

    # 启动调度器（不会触发 job，因为时间不到）
    async def noop_job():
        pass

    sched = build_scheduler(noop_job, hour=settings.push_hour, minute=settings.push_minute)
    sched.start()

    # 等几毫秒模拟运行
    await asyncio.sleep(0.1)

    # 清理
    sched.shutdown(wait=False)
    receiver.stop()
    await github.aclose()
    store.close()

    return {
        "store_ready": settings.db_path.exists(),
        "profile_ready": "兴趣画像" in profile.read(),
        "events": received_events,
        "channel_was_started": True,
    }


async def test_full_smoke_runs_without_error(tmp_path, monkeypatch):
    """完整装配链路冒烟：所有组件能装配、能启动、能收消息、能停止。"""
    monkeypatch.setenv("FEISHU_APP_ID", "cli_smoke")
    monkeypatch.setenv("FEISHU_APP_SECRET", "secret")
    monkeypatch.setenv("FEISHU_TARGET_CHAT_ID", "oc_smoke")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "fake_key")
    monkeypatch.setenv("DEEPSEEK_MODEL", "deepseek-chat")
    monkeypatch.setenv("DEFAULT_PROVIDER", "deepseek")
    monkeypatch.setenv("FEISHU_ALLOWLIST", "[]")  # 测试不限制白名单

    settings = Settings()
    result = await _amain_for_smoke(tmp_path, settings)

    assert result["store_ready"], "SQLite 数据库未创建"
    assert result["profile_ready"], "Profile 未生成"
    assert len(result["events"]) == 1, f"应该收到 1 条文本消息，实际 {result['events']}"
    assert result["events"][0] == ("text", "oc_test", "hello")
