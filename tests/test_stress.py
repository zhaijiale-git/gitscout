"""压力测试 — 大量数据下的性能与正确性。"""
import time
from gitscout.github.client import Repo
from gitscout.memory.store import Store
from gitscout.report.dedup import filter_unseen
from gitscout.report.scorer import score_candidates, ScoredRepo
from gitscout.report.collector import collect_candidates


class _BigClient:
    """返回大量仓库。"""

    def __init__(self, count=200):
        self.repos = [
            Repo(f"org/repo{i}", f"https://github.com/org/repo{i}", f"desc {i}", i * 10, "Python")
            for i in range(count)
        ]

    async def search_recent_repos(self, kw, *, since_date, min_stars):
        return self.repos


class _SlowModel:
    """模拟 LLM 延迟但正常返回。"""

    def invoke(self, m):
        from langchain_core.messages import AIMessage

        # 返回 top 5
        scored = [
            {"repo": f"org/repo{i}", "score": 1.0 - i * 0.01, "reason": f"理由{i}"}
            for i in range(5)
        ]
        return AIMessage(content=str(scored).replace("'", '"'))


async def test_collect_large_dataset():
    """200 个仓库采集不报错。"""
    c = _BigClient(200)
    out = await collect_candidates(c, ["kw1", "kw2"], since_date="2026-05-15", min_stars=50)
    assert len(out) == 200  # 两个关键词但同一批，dedup 后还是 200


def test_dedup_large_seen_set():
    """seen set 含 1000 项时去重正确。"""
    repos = [Repo(f"x/{i}", "u", "d", i, "Py") for i in range(500)]
    seen = {f"x/{i}" for i in range(0, 500, 2)}  # 偶数在 seen 中
    fresh = filter_unseen(repos, seen=seen)
    assert len(fresh) == 250
    assert all(r.full_name not in seen for r in fresh)


def test_score_with_many_candidates():
    """200 候选打分 top 5，LLM 返回只部分匹配时不会崩。"""
    cands = [Repo(f"org/repo{i}", "u", "d", i, "Py") for i in range(200)]
    result = score_candidates(_SlowModel(), profile_text="x", candidates=cands, top_n=5)
    assert len(result) <= 5


def test_store_bulk_insert(tmp_path):
    """批量插入 1000 条推荐 + 查询。"""
    s = Store(tmp_path / "bulk.db")
    try:
        start = time.perf_counter()
        for i in range(1000):
            s.record_recommendation(f"org/repo{i}", push_date="2026-05-29", score=0.5, reason="r")
        elapsed = time.perf_counter() - start
        assert len(s.seen_repos()) == 1000
        assert elapsed < 15.0, f"1000 条插入耗时 {elapsed:.2f}s，超过 15s 阈值"
    finally:
        s.close()


def test_preferences_bulk(tmp_path):
    """批量偏好插入 + 搜索。"""
    s = Store(tmp_path / "pref.db")
    try:
        for i in range(200):
            s.add_preference(f"偏好 {i}", kind="like" if i % 2 == 0 else "dislike")
        likes = s.search_preferences(query="", kind="like", limit=200)
        dislikes = s.search_preferences(query="", kind="dislike", limit=200)
        assert len(likes) == 100 and len(dislikes) == 100
        # 模糊搜索
        found = s.search_preferences(query="偏好 1")
        assert len(found) > 0
    finally:
        s.close()
