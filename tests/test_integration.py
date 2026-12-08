"""端到端集成测试 — 全假依赖跑通整个日报流水线。"""
from gitscout.github.client import Repo
from gitscout.memory.store import Store
from gitscout.memory.profile import ProfileStore
from gitscout.report.pipeline import ReportDeps, run_daily_report


class _Client:
    async def search_recent_repos(self, kw, *, since_date, min_stars):
        return [
            Repo("acme/agent", "https://github.com/acme/agent", "agent", 1500, "Python"),
            Repo("foo/rag", "https://github.com/foo/rag", "rag", 800, "Python"),
        ]


class _Model:
    def invoke(self, m):
        from langchain_core.messages import AIMessage

        return AIMessage(
            content='[{"repo":"acme/agent","score":0.95,"reason":"贴合 agent"},'
            '{"repo":"foo/rag","score":0.7,"reason":"RAG"}]'
        )


class _Sender:
    def __init__(self):
        self.cards = []

    async def send_card(self, chat_id, card):
        self.cards.append((chat_id, card))


async def test_end_to_end(tmp_path):
    sender = _Sender()
    deps = ReportDeps(
        client=_Client(),
        model=_Model(),
        store=Store(tmp_path / "t.db"),
        profile=ProfileStore(tmp_path / "p.md", seed_keywords=["AI agent", "RAG"]),
        sender=sender,
        chat_id="oc",
        keywords=["AI agent", "RAG"],
        top_n=5,
        min_stars=50,
        window_days=14,
    )
    r = await run_daily_report(deps, today="2026-05-29")
    assert r.sent and r.count == 2
    blob = str(sender.cards[0][1])
    assert "acme/agent" in blob and "foo/rag" in blob and "贴合 agent" in blob
    # 幂等：同一天再跑不重发
    assert not (await run_daily_report(deps, today="2026-05-29")).sent
    # 第二天可以再发
    r2 = await run_daily_report(deps, today="2026-05-30")
    assert r2.sent


async def test_pipeline_with_preferences(tmp_path):
    """集成：偏好记忆 + 日报流水线。"""
    store = Store(tmp_path / "t.db")
    store.add_preference("偏好 Python 项目", kind="like")
    store.add_preference("不喜欢 Go", kind="dislike")

    sender = _Sender()
    deps = ReportDeps(
        client=_Client(),
        model=_Model(),
        store=store,
        profile=ProfileStore(tmp_path / "p.md", seed_keywords=["AI agent"]),
        sender=sender,
        chat_id="oc",
        keywords=["AI agent"],
        top_n=5,
        min_stars=50,
        window_days=14,
    )
    r = await run_daily_report(deps, today="2026-05-29")
    assert r.sent
    # 偏好仍然在 store 里
    prefs = store.search_preferences(query="Python")
    assert len(prefs) >= 1
