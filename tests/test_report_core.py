from gitscout.github.client import Repo
from gitscout.report.collector import collect_candidates
from gitscout.report.dedup import filter_unseen
from gitscout.report.scorer import score_candidates


class _Client:
    def __init__(self, m, fail=()):
        self.m, self.fail = m, set(fail)

    async def search_recent_repos(self, kw, *, since_date, min_stars):
        if kw in self.fail:
            raise RuntimeError("down")
        return self.m.get(kw, [])


R1, R2 = Repo("a/b", "u", "d", 100, "Py"), Repo("c/d", "u", "d", 900, "Go")


async def test_collect_merges_dedups_and_isolates_failure():
    c = _Client({"AI agent": [R1, R2], "RAG": [R2]}, fail=["broken"])
    out = await collect_candidates(c, ["AI agent", "RAG", "broken"], since_date="2026-05-15", min_stars=50)
    assert sorted(r.full_name for r in out) == ["a/b", "c/d"]


def test_filter_unseen():
    assert [r.full_name for r in filter_unseen([R1, R2], seen={"a/b"})] == ["c/d"]


class _Model:
    def __init__(self, content, boom=False):
        self.content, self.boom = content, boom

    def invoke(self, messages):
        if self.boom:
            raise RuntimeError("llm down")
        from langchain_core.messages import AIMessage

        return AIMessage(content=self.content)


def test_score_topn_from_model():
    m = _Model(
        '[{"repo":"c/d","score":0.95,"reason":"相关"},{"repo":"a/b","score":0.4,"reason":"一般"}]'
    )
    out = score_candidates(m, profile_text="Go", candidates=[R1, R2], top_n=1)
    assert out[0].repo == "c/d" and out[0].llm_available


def test_score_fallback_stars():
    out = score_candidates(_Model("", boom=True), profile_text="x", candidates=[R1, R2], top_n=2)
    assert [s.repo for s in out] == ["c/d", "a/b"] and not out[0].llm_available
