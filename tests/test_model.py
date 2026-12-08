from gitscout.config import Settings
from gitscout.agent.model import build_chat_model


def _s(mp, prov):
    mp.setenv("FEISHU_APP_ID", "x")
    mp.setenv("FEISHU_APP_SECRET", "x")
    mp.setenv("FEISHU_TARGET_CHAT_ID", "oc")
    mp.setenv("DEEPSEEK_API_KEY", "dskey")
    mp.setenv("DEEPSEEK_MODEL", "deepseek-chat")
    mp.setenv("VOLCENGINE_API_KEY", "vckey")
    mp.setenv("VOLCENGINE_MODEL", "doubao-seed-2.0-code")
    return Settings(default_provider=prov)


def test_deepseek_model(monkeypatch):
    m = build_chat_model(_s(monkeypatch, "deepseek"))
    assert m.model_name == "deepseek-chat"
    assert str(m.openai_api_base) == "https://api.deepseek.com"


def test_volcengine_model(monkeypatch):
    m = build_chat_model(_s(monkeypatch, "volcengine"))
    assert "doubao" in m.model_name
    assert "api/coding/v3" in str(m.openai_api_base)
