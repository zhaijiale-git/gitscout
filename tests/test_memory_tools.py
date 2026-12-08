"""记忆工具 (LangChain tools) 测试。"""
import json
from gitscout.memory.store import Store
from gitscout.agent.tools import build_memory_tools


def _tools(tmp_path):
    store = Store(tmp_path / "t.db")
    return {t.name: t for t in build_memory_tools(store)}, store


def test_remember_and_recall(tmp_path):
    tools, store = _tools(tmp_path)
    result = tools["remember_preference"].invoke({"content": "喜欢 Rust", "kind": "like"})
    assert json.loads(result)["ok"]
    recalled = json.loads(tools["recall_preferences"].invoke({"query": "Rust"}))
    assert len(recalled) == 1 and recalled[0]["content"] == "喜欢 Rust"


def test_forget(tmp_path):
    tools, store = _tools(tmp_path)
    result = json.loads(tools["remember_preference"].invoke({"content": "临时", "kind": "general"}))
    pid = result["id"]
    forget_result = json.loads(tools["forget_preference"].invoke({"pref_id": pid}))
    assert forget_result["ok"]
    recalled = json.loads(tools["recall_preferences"].invoke({"query": ""}))
    assert len(recalled) == 0
