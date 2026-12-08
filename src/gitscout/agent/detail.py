from __future__ import annotations

import json
import logging
import re
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage

logger = logging.getLogger(__name__)

_SYS = (
    "你是 GitHub 项目分析助手。基于给定的仓库信息和 README，输出 JSON，不要输出任何其他文字。\n\n"
    "字段：\n"
    "- what: 1~2 句话，说明项目是什么、解决什么问题\n"
    "- capabilities: 数组，最多 3 条，每条一句话，说明核心能力/技术亮点\n"
    "- scenarios: 数组，2~3 条，说明典型应用场景\n"
    "- caveats: 数组，最多 2 条，说明限制/注意点；不确定就写“README 未说明”\n\n"
    "要求：\n"
    "1. 总字数 250~400 字，信息密度高。\n"
    "2. 不要粘贴 README 原文，不要表格/代码块。\n"
    "3. 不要写与用户兴趣的匹配判断，不要出现“契合/符合/命中/适合你/关联”等词。\n"
    "4. 只基于仓库名称、描述和 README 做合理推断；不确定的不要编造。\n\n"
    '只输出 JSON：{"what":"...","capabilities":["..."],"scenarios":["..."],"caveats":["..."]}'
)


def _parse_json(text: str) -> dict[str, Any]:
    text = (text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        text = text[start:end + 1]
    obj = json.loads(text)
    if not isinstance(obj, dict):
        raise ValueError("detail response is not a JSON object")
    return obj


def _as_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


def _normalize(data: dict[str, Any]) -> dict[str, Any]:
    return {
        "what": str(data.get("what", "")).strip(),
        "capabilities": _as_list(data.get("capabilities")),
        "scenarios": _as_list(data.get("scenarios")),
        "caveats": _as_list(data.get("caveats")),
    }


def generate_detail(
    model: BaseChatModel,
    *,
    repo: str,
    description: str = "",
    readme: str = "",
) -> dict[str, Any]:
    """生成结构化项目详情。失败时返回可渲染的兜底内容。"""
    human = (
        f"仓库：{repo}\n"
        f"描述：{description or '（无）'}\n\n"
        f"README（最多 8000 字）：\n{(readme or '')[:8000]}"
    )
    for attempt in range(2):
        try:
            resp = model.invoke([SystemMessage(content=_SYS), HumanMessage(content=human)])
            raw = resp.content if isinstance(resp.content, str) else str(resp.content)
            return _normalize(_parse_json(raw))
        except Exception:  # noqa: BLE001
            if attempt == 0:
                logger.warning("详情生成失败,重试一次", exc_info=True)
                continue
            logger.warning("详情生成失败,使用兜底内容", exc_info=True)

    return {
        "what": description.strip() or "README 未提供足够信息。",
        "capabilities": [],
        "scenarios": [],
        "caveats": ["详情生成失败，请直接查看 GitHub README。"],
    }


def summarize_detail(detail: dict[str, Any]) -> str:
    """把详情压成给多轮对话用的短上下文。"""
    parts = [str(detail.get("what", "")).strip()]
    parts.extend(str(x).strip() for x in detail.get("capabilities", [])[:3])
    return "；".join(p for p in parts if p)[:800]
