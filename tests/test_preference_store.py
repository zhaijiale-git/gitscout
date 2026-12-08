"""记忆偏好 Store 测试。"""
from gitscout.memory.store import Store


def test_add_and_search_preference(tmp_path):
    s = Store(tmp_path / "t.db")
    pid = s.add_preference("喜欢 Rust 后端", kind="like")
    assert pid > 0
    rows = s.search_preferences(query="Rust")
    assert len(rows) == 1 and rows[0]["content"] == "喜欢 Rust 后端"


def test_list_preferences(tmp_path):
    s = Store(tmp_path / "t.db")
    s.add_preference("a", kind="like")
    s.add_preference("b", kind="dislike")
    rows = s.list_preferences()
    assert len(rows) == 2


def test_search_by_kind(tmp_path):
    s = Store(tmp_path / "t.db")
    s.add_preference("x", kind="like")
    s.add_preference("y", kind="fact")
    rows = s.search_preferences(query="", kind="fact")
    assert len(rows) == 1 and rows[0]["content"] == "y"


def test_delete_preference(tmp_path):
    s = Store(tmp_path / "t.db")
    pid = s.add_preference("del me", kind="general")
    assert s.delete_preference(pid)
    assert s.list_preferences() == []


def test_delete_nonexistent(tmp_path):
    s = Store(tmp_path / "t.db")
    assert not s.delete_preference(99999)


def test_search_empty_returns_recent(tmp_path):
    s = Store(tmp_path / "t.db")
    s.add_preference("first")
    s.add_preference("second")
    rows = s.search_preferences(query="")
    assert rows[0]["content"] == "second"  # 最近优先


def test_search_no_match(tmp_path):
    s = Store(tmp_path / "t.db")
    s.add_preference("hello world")
    rows = s.search_preferences(query="zzz")
    assert rows == []
