from __future__ import annotations
from langchain_openai import ChatOpenAI
from gitscout.config import Settings


def build_chat_model(settings: Settings, *, temperature: float = 0.3) -> ChatOpenAI:
    p = settings.current_provider()
    extra_body = None
    # deepseek-flash 默认会产出 reasoning_content（按 output token 计费）。
    # 这个项目不需要深度推理，关闭 thinking 可显著降低 tokens 和延迟。
    if p.name == "deepseek" and "flash" in p.model:
        extra_body = {"thinking": {"type": "disabled"}}
    kwargs = {"extra_body": extra_body} if extra_body else {}
    return ChatOpenAI(
        model=p.model,
        base_url=p.base_url,
        api_key=p.api_key,
        temperature=temperature,
        timeout=60,       # reasoning/flash 模型偶尔较慢
        max_retries=1,    # 最多重试 1 次
        max_tokens=4096,
        **kwargs,
    )
