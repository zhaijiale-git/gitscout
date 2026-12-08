from gitscout.github.client import Repo
from gitscout.report.scorer import ScoredRepo
from gitscout.report.card import render_report_card
from gitscout.report.pipeline import ReportDeps, run_daily_report
from gitscout.memory.store import Store
from gitscout.memory.profile import ProfileStore


def test_card_fields_and_buttons():
    s = [ScoredRepo("acme/agent", "https://github.com/acme/agent", "d", 1200, "Python", 0.95, "很相关", True)]
    blob = str(render_report_card(s, date_label="2026-05-29"))
    for tok in [
        "2026-05-29",
        "acme/agent",
        "1200",
        "Python",
        "很相关",
        "feedback_up",
        "feedback_down",
        "detail",
    ]:
        assert tok in blob


def test_card_marks_llm_down():
    s = [ScoredRepo("a/b", "u", "d", 9, "Go", 0.0, "(LLM 不可用)", False)]
    assert "LLM" in str(render_report_card(s, date_label="2026-05-29"))


class _Client:
    async def search_recent_repos(self, kw, *, since_date, min_stars):
        return [Repo("acme/agent", "u", "an agent", 1200, "Python")]


class _Model:
    def invoke(self, m):
        from langchain_core.messages import AIMessage

        return AIMessage(content='[{"repo":"acme/agent","score":0.9,"reason":"相关"}]')


class _Sender:
    def __init__(self):
        self.cards = []

    async def send_card(self, chat_id, card):
        self.cards.append((chat_id, card))


def _deps(tmp_path, sender):
    return ReportDeps(
        client=_Client(),
        model=_Model(),
        store=Store(tmp_path / "t.db"),
        profile=ProfileStore(tmp_path / "p.md", seed_keywords=["AI agent"]),
        sender=sender,
        chat_id="oc",
        keywords=["AI agent"],
        top_n=5,
        min_stars=50,
        window_days=14,
    )


async def test_pipeline_sends_records_and_is_idempotent(tmp_path):
    sender = _Sender()
    deps = _deps(tmp_path, sender)
    r1 = await run_daily_report(deps, today="2026-05-29")
    assert r1.sent and len(sender.cards) == 1 and "acme/agent" in deps.store.seen_repos()
    r2 = await run_daily_report(deps, today="2026-05-29")
    assert not r2.sent and len(sender.cards) == 1
