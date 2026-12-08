"""观测性测试 — events 表、日志、Store 扩展方法。"""
from gitscout.memory.store import Store


def test_log_and_query_events(tmp_path):
    s = Store(tmp_path / "obs.db")
    try:
        s.log_event(level="INFO", category="tool", event="tool.search", message="搜索成功", ok=True)
        s.log_event(level="ERROR", category="tool", event="tool.search", message="搜索失败", ok=False)
        s.log_event(level="INFO", category="feishu", event="message.received", message="收到消息")

        # 全部
        assert len(s.query_events(limit=100)) == 3

        # 按级别筛选
        assert len(s.query_events(level="ERROR")) == 1
        assert len(s.query_events(level="INFO")) == 2

        # 按分类筛选
        assert len(s.query_events(category="tool")) == 2
        assert len(s.query_events(category="feishu")) == 1

        # 只看失败
        failed = s.query_events(only_failed=True)
        assert len(failed) == 1 and not failed[0]["ok"]
    finally:
        s.close()


def test_event_stats(tmp_path):
    s = Store(tmp_path / "obs2.db")
    try:
        s.log_event(level="INFO", category="tool", event="a", ok=True)
        s.log_event(level="INFO", category="tool", event="b", ok=False)
        s.log_event(level="ERROR", category="agent", event="c", ok=False)
        stats = s.event_stats(since_hours=1)
        assert stats["total_events"] == 3
        assert stats["total_failed"] == 2
        assert "tool" in stats["by_category"]
        assert stats["by_category"]["tool"]["failures"] == 1
    finally:
        s.close()


def test_prune_events(tmp_path):
    s = Store(tmp_path / "obs3.db")
    try:
        s.log_event(level="INFO", category="system", event="test", ok=True)
        # 验证 prune 不报错，返回数字
        deleted = s.prune_events(keep_days=30)
        assert deleted >= 0
        assert len(s.query_events(limit=10)) >= 1  # 保留期够长
    finally:
        s.close()


def test_update_preference(tmp_path):
    s = Store(tmp_path / "obs4.db")
    try:
        pid = s.add_preference("old content", kind="general")
        assert s.update_preference(pid, "new content")
        rows = s.list_preferences()
        assert rows[0]["content"] == "new content"
    finally:
        s.close()


def test_update_nonexistent_preference(tmp_path):
    s = Store(tmp_path / "obs5.db")
    try:
        assert not s.update_preference(99999, "x")
    finally:
        s.close()


def test_all_recommendations(tmp_path):
    s = Store(tmp_path / "obs6.db")
    try:
        for i in range(5):
            s.record_recommendation(f"org/repo{i}", push_date="2026-05-30", score=0.5, reason="r")
        rows = s.all_recommendations(limit=3)
        assert len(rows) == 3
        assert rows[0]["repo"] == "org/repo4"  # 最近优先
    finally:
        s.close()


def test_all_feedback(tmp_path):
    s = Store(tmp_path / "obs7.db")
    try:
        s.add_feedback("a/b", "up")
        s.add_feedback("c/d", "down")
        rows = s.all_feedback()
        assert len(rows) == 2
    finally:
        s.close()
