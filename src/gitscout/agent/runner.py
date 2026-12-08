from __future__ import annotations
from typing import Any, Callable

_PREFIX = (
    "你是用户的 GitHub 雷达助手,也是能闲聊的伙伴。每天给用户推荐 GitHub 新项目,"
    "能就项目深入回答(可取 README、再搜)。说话简洁、用中文。\n\n"
    "## 记忆使用准则\n"
    "- 当用户表达偏好/喜好/讨厌/兴趣/事实时(例:'我喜欢 Rust'、'记住我用 macOS'),"
    "立即调用 `remember_preference` 工具记下来(分类: like/dislike/interest/fact)。\n"
    "- 回答用户问题前,如果可能涉及个性化,先调用 `recall_preferences` 查相关偏好。\n"
    "- 用户说'忘掉那条'/'删除偏好',先 recall 查 id 再 forget_preference。\n\n"
    "下面是用户兴趣画像(自动从反馈演化),回答要贴合它:\n\n"
)


class AgentRunner:
    def __init__(
        self,
        *,
        profile_provider: Callable[[], str],
        agent_builder: Callable[..., Any],
        skills_paths: list[str],
    ) -> None:
        self._profile = profile_provider
        self._builder = agent_builder
        self._skills = skills_paths
        self._agent: Any = None

    def _system_prompt(self) -> str:
        return _PREFIX + self._profile()

    def build(self) -> Any:
        self._agent = self._builder(
            system_prompt=self._system_prompt(), skills=self._skills or None
        )
        return self._agent

    def rebuild(self) -> Any:
        return self.build()

    @property
    def agent(self) -> Any:
        if self._agent is None:
            self.build()
        return self._agent

    @staticmethod
    def thread_config(chat_id: str) -> dict[str, Any]:
        return {"configurable": {"thread_id": chat_id}}
