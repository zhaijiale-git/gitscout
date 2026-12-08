from __future__ import annotations
from typing import Any
from gitscout.report.scorer import ScoredRepo


def _block(s: ScoredRepo) -> dict[str, Any]:
    content = f"**[{s.repo}]({s.url})**\n⭐ {s.stars} · {s.language or '—'}\n\n{s.reason}"
    if not s.llm_available and s.description:
        # LLM 不可用时，至少把 GitHub 原始描述展示出来
        content += f"\n\n{s.description}"
    return {"tag": "div", "text": {"tag": "lark_md", "content": content}}


def _buttons(s: ScoredRepo) -> dict[str, Any]:
    def b(t, a, ty):
        return {
            "tag": "button",
            "text": {"tag": "plain_text", "content": t},
            "type": ty,
            "value": {"action": a, "repo": s.repo},
        }

    return {
        "tag": "action",
        "actions": [
            b("👍 有用", "feedback_up", "primary"),
            b("👎 不感兴趣", "feedback_down", "danger"),
            b("深入了解", "detail", "default"),
        ],
    }


def _bullets(items: list[str]) -> str:
    return "\n".join(f"- {item}" for item in items if item)


def render_detail_card(repo: str, url: str, detail: dict[str, Any]) -> dict[str, Any]:
    """渲染「深入了解」的结构化详情卡片。"""
    elements: list[dict[str, Any]] = [
        {"tag": "div", "text": {"tag": "lark_md", "content": f"**[{repo}]({url})**"}}
    ]

    def section(title: str, body: str) -> None:
        if body:
            elements.append(
                {"tag": "div", "text": {"tag": "lark_md", "content": f"**{title}**\n{body}"}}
            )

    section("它是什么", str(detail.get("what", "")).strip())
    section("核心能力", _bullets([str(x) for x in detail.get("capabilities", [])]))
    section("适合场景", _bullets([str(x) for x in detail.get("scenarios", [])]))
    section("注意点", _bullets([str(x) for x in detail.get("caveats", [])]))

    def button(
        text: str,
        *,
        action: str = "",
        question: str = "",
        link: str = "",
        type_: str = "default",
    ) -> dict[str, Any]:
        b: dict[str, Any] = {
            "tag": "button",
            "text": {"tag": "plain_text", "content": text},
            "type": type_,
        }
        if link:
            b["url"] = link
        else:
            value: dict[str, Any] = {"action": action, "repo": repo}
            if question:
                value["question"] = question
            b["value"] = value
        return b

    elements.append({"tag": "hr"})
    elements.append(
        {
            "tag": "action",
            "actions": [
                button("适合生产吗？", action="quick", question="它适合生产环境吗？", type_="primary"),
                button("找类似项目", action="quick", question="帮我找几个类似的项目"),
                button("打开 GitHub", link=url),
            ],
        }
    )
    return {
        "config": {"wide_screen_mode": True},
        "header": {
            "title": {"tag": "plain_text", "content": f"🔍 {repo} · 项目详情"},
            "template": "turquoise",
        },
        "elements": elements,
    }


def render_report_card(scored: list[ScoredRepo], *, date_label: str) -> dict[str, Any]:
    title = f"📡 GitHub 雷达日报 · {date_label}"
    sort_label = "按相关度排序"
    if scored and not scored[0].llm_available:
        title += "(LLM 不可用 · 按 star 排序)"
        sort_label = "按 star 排序"
    elements: list[dict[str, Any]] = []
    if scored:
        elements.append(
            {
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": f"今天筛出 **{len(scored)}** 个新项目，{sort_label}。点「深入了解」看项目详情。",
                },
            }
        )
    for s in scored:
        elements += [_block(s), _buttons(s), {"tag": "hr"}]
    return {
        "config": {"wide_screen_mode": True},
        "header": {"title": {"tag": "plain_text", "content": title}, "template": "blue"},
        "elements": elements
        or [{"tag": "div", "text": {"tag": "lark_md", "content": "今天没有新发现 🤷"}}],
    }
