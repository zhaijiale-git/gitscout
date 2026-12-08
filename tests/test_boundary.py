"""边界测试 — 空数据、异常输入、极端参数。"""
import pytest
from gitscout.github.client import Repo
from gitscout.report.collector import collect_candidates
from gitscout.report.dedup import filter_unseen
from gitscout.report.scorer import score_candidates
from gitscout.report.card import render_report_card
from gitscout.report.pipeline import ReportDeps, run_daily_report
from gitscout.memory.store import Store
from gitscout.memory.profile import ProfileStore, rewrite_profile
from gitscout.feedback import FeedbackHandler


# ---------- 采集边界 ----------

class _EmptyClient:
    async def search_recent_repos(self, kw, *, since_date, min_stars):
        return []


async def test_collect_empty_keywords():
    out = await collect_candidates(_EmptyClient(), [], since_date="2026-05-15", min_stars=50)
    assert out == []


async def test_collect_all_sources_fail():
    class _FailClient:
        async def search_recent_repos(self, kw, *, since_date, min_stars):
            raise RuntimeError("fail")

    # 全部源失败现在抛 RuntimeError 而不是静默返回空列表
    import pytest

    with pytest.raises(RuntimeError, match="全部 .* 个关键词采集都失败"):
        await collect_candidates(_FailClient(), ["a", "b"], since_date="2026-05-15", min_stars=50)


# ---------- 去重边界 ----------

def test_filter_unseen_empty_candidates():
    assert filter_unseen([], seen=set()) == []


def test_filter_unseen_all_seen():
    repos = [Repo("a/b", "u", "d", 1, "Py")]
    assert filter_unseen(repos, seen={"a/b"}) == []


# ---------- 打分边界 ----------

class _BadJsonModel:
    def invoke(self, m):
        from langchain_core.messages import AIMessage
        return AIMessage(content="this is not json")


def test_score_empty_candidates():
    assert score_candidates(_BadJsonModel(), profile_text="x", candidates=[], top_n=5) == []


class _HallucinationModel:
    """LLM 返回的 repo 名全部不在候选列表中。"""
    def invoke(self, m):
        from langchain_core.messages import AIMessage
        return AIMessage(content='[{"repo":"ghost/repo","score":0.99,"reason":"幻觉"},{"repo":"fake/bar","score":0.88,"reason":"也是幻觉"}]')


def test_score_all_hallucination_falls_back_to_stars():
    """LLM 全部幻觉 → 回退 star 排序。"""
    cands = [Repo("a/b", "u", "d", 100, "Py"), Repo("c/d", "u", "d", 200, "Go")]
    out = score_candidates(_HallucinationModel(), profile_text="x", candidates=cands, top_n=5)
    assert len(out) == 2
    assert not out[0].llm_available  # 走了 fallback
    assert out[0].repo == "c/d"  # star 更高的排前面


def test_score_llm_bad_json_fallback():
    cands = [Repo("a/b", "u", "d", 100, "Py"), Repo("c/d", "u", "d", 200, "Go")]
    out = score_candidates(_BadJsonModel(), profile_text="x", candidates=cands, top_n=5)
    assert len(out) == 2 and not out[0].llm_available


def test_score_top_n_zero():
    cands = [Repo("a/b", "u", "d", 100, "Py")]
    out = score_candidates(_BadJsonModel(), profile_text="x", candidates=cands, top_n=0)
    assert out == []


# ---------- 卡片边界 ----------

def test_card_empty_scored():
    card = render_report_card([], date_label="2026-05-29")
    assert "没有新发现" in str(card)


# ---------- Store 边界 ----------

def test_store_already_sent_twice(tmp_path):
    s = Store(tmp_path / "t.db")
    s.mark_sent("2026-05-29")
    s.mark_sent("2026-05-29")  # 重复不应报错
    assert s.already_sent("2026-05-29")


def test_store_consume_empty(tmp_path):
    s = Store(tmp_path / "t.db")
    s.consume_feedback([])  # 空 id 列表不应报错
    assert s.pending_feedback() == []


def test_store_seen_repos_empty(tmp_path):
    s = Store(tmp_path / "t.db")
    assert s.seen_repos() == set()


# ---------- Profile 边界 ----------

def test_profile_write_empty(tmp_path):
    ps = ProfileStore(tmp_path / "p.md", seed_keywords=["x"])
    ps.write("")
    assert ps.read() == ""


class _EmptyResponseModel:
    def invoke(self, m):
        from langchain_core.messages import AIMessage
        return AIMessage(content="")


def test_rewrite_empty_response(tmp_path):
    """LLM 返回空时，保护机制生效，保留原画像。"""
    original = "# 兴趣画像\n\n## 关注\n- AI agent\n- RAG\n"
    result = rewrite_profile(
        _EmptyResponseModel(),
        current_profile=original,
        feedback=[{"repo": "a/b", "value": "up"}],
    )
    assert result == original  # 保护机制：空响应不污染画像


# ---------- 反馈边界 ----------

def test_feedback_unknown_action(tmp_path):
    s = Store(tmp_path / "t.db")
    h = FeedbackHandler(
        store=s,
        profile=ProfileStore(tmp_path / "p.md", seed_keywords=["x"]),
        model=_EmptyResponseModel(),
        rewrite_threshold=5,
        on_profile_rewritten=lambda: None,
    )
    h.handle("unknown_action", "a/b")
    assert s.pending_feedback() == []  # 未知 action 不写入反馈


def test_feedback_threshold_one(tmp_path):
    """阈值为 1 时，第一条反馈就触发重写。"""
    s = Store(tmp_path / "t.db")
    rewritten = {"v": False}
    h = FeedbackHandler(
        store=s,
        profile=ProfileStore(tmp_path / "p.md", seed_keywords=["x"]),
        model=_EmptyResponseModel(),
        rewrite_threshold=1,
        on_profile_rewritten=lambda: rewritten.__setitem__("v", True),
    )
    h.handle("feedback_up", "a/b")
    assert rewritten["v"]


# ---------- Pipeline 边界 ----------

class _NoResultClient:
    async def search_recent_repos(self, kw, *, since_date, min_stars):
        return []


class _ModelAny:
    def invoke(self, m):
        from langchain_core.messages import AIMessage
        return AIMessage(content='[]')


class _SenderSpy:
    def __init__(self):
        self.cards = []
    async def send_card(self, chat_id, card):
        self.cards.append((chat_id, card))


async def test_pipeline_no_candidates(tmp_path):
    sender = _SenderSpy()
    deps = ReportDeps(
        client=_NoResultClient(),
        model=_ModelAny(),
        store=Store(tmp_path / "t.db"),
        profile=ProfileStore(tmp_path / "p.md", seed_keywords=["x"]),
        sender=sender,
        chat_id="oc",
        keywords=["x"],
        top_n=5,
        min_stars=50,
        window_days=14,
    )
    r = await run_daily_report(deps, today="2026-05-29")
    assert r.sent and r.count == 0
    assert "没有新发现" in str(sender.cards[0][1])
