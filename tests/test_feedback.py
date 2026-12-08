from gitscout.memory.store import Store
from gitscout.memory.profile import ProfileStore
from gitscout.feedback import FeedbackHandler


class _Model:
    def __init__(self):
        self.calls = 0

    def invoke(self, m):
        from langchain_core.messages import AIMessage

        self.calls += 1
        # 返回一个合法的增量更新（长度不能比原画像缩水太多）
        return AIMessage(
            content=(
                "# 兴趣画像\n\n## 关注\n- AI agent\n- 多模态\n\n"
                "## 喜欢的特征\n- Rust 后端\n- 已更新此特征\n\n"
                "## 不感兴趣\n- PHP\n"
            )
        )


def _h(tmp_path, model, threshold=2, rebuilt=None):
    return FeedbackHandler(
        store=Store(tmp_path / "t.db"),
        profile=ProfileStore(tmp_path / "p.md", seed_keywords=["AI agent"]),
        model=model,
        rewrite_threshold=threshold,
        on_profile_rewritten=rebuilt or (lambda: None),
    )


def test_threshold_triggers_rewrite_and_consumes(tmp_path):
    m = _Model()
    n = {"v": 0}
    h = _h(tmp_path, m, 2, lambda: n.__setitem__("v", 1))
    h.handle("feedback_up", "a/b")
    assert m.calls == 0
    h.handle("feedback_down", "c/d")
    assert m.calls == 1
    assert "已更新此特征" in h.profile.read()
    assert h.store.pending_feedback() == []
    assert n["v"] == 1


def test_detail_not_feedback(tmp_path):
    h = _h(tmp_path, _Model())
    h.handle("detail", "a/b")
    assert h.store.pending_feedback() == []
