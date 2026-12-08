import pytest
from gitscout.config import Settings, ProviderChoice


def _env(mp):
    # 强制不走真实 .env 文件（生产 .env 有真凭据，会干扰测试断言）
    mp.setenv("FEISHU_APP_ID", "x")
    mp.setenv("FEISHU_APP_SECRET", "x")
    mp.setenv("FEISHU_TARGET_CHAT_ID", "oc")
    mp.setenv("DEEPSEEK_API_KEY", "dskey")
    mp.setenv("DEEPSEEK_MODEL", "deepseek-chat")
    mp.setenv("VOLCENGINE_API_KEY", "vckey")
    mp.setenv("VOLCENGINE_MODEL", "doubao-seed-2.0-code")
    mp.setenv("DEFAULT_PROVIDER", "deepseek")  # 覆盖真实 .env 中的值


def test_defaults(monkeypatch):
    _env(monkeypatch)
    s = Settings()
    assert (s.push_hour, s.top_n, s.default_provider) == (9, 5, "deepseek")
    assert s.seed_keywords


def test_volcengine_provider(monkeypatch):
    _env(monkeypatch)
    p = Settings(default_provider="volcengine").current_provider()
    assert p.base_url == "https://ark.cn-beijing.volces.com/api/coding/v3"
    assert p.api_key == "vckey"


def test_deepseek_provider(monkeypatch):
    _env(monkeypatch)
    p = Settings(default_provider="deepseek").current_provider()
    assert (p.base_url, p.api_key, p.model) == ("https://api.deepseek.com", "dskey", "deepseek-chat")


def test_unknown_provider_raises(monkeypatch):
    _env(monkeypatch)
    with pytest.raises(ValueError):
        Settings(default_provider="nope").current_provider()
