from __future__ import annotations

import asyncio
import logging
from typing import Any, Callable

logger = logging.getLogger(__name__)


class FeishuSender:
    def __init__(
        self,
        channel_provider: Callable[[], Any],
        *,
        app_id: str = "",
        app_secret: str = "",
    ) -> None:
        self._provider = channel_provider
        self._client: Any = None
        if app_id and app_secret:
            import lark_oapi as lark

            self._client = (
                lark.Client.builder().app_id(app_id).app_secret(app_secret).build()
            )

    def _ch(self) -> Any:
        ch = self._provider()
        if ch is None:
            raise RuntimeError("channel 未就绪(receiver 未 start?)")
        return ch

    async def send_card(self, chat_id: str, card: dict[str, Any]) -> Any:
        # lark_oapi._coerce 要求 dict 有 "card" key 才会识别为交互卡片
        return await self._ch().send(chat_id, {"card": card})

    async def send_text(self, chat_id: str, text: str) -> Any:
        return await self._ch().send(chat_id, text)

    async def update_card(self, message_id: str, card: dict[str, Any]) -> Any:
        return await self._ch().update_card(message_id, {"card": card})

    async def delete_message(self, message_id: str) -> None:
        """删除机器人自己发的消息（用于清理「正在回复…」占位）。"""
        if not self._client or not message_id:
            return
        from lark_oapi.api.im.v1 import DeleteMessageRequest

        request = DeleteMessageRequest.builder().message_id(message_id).build()
        try:
            resp = await asyncio.get_running_loop().run_in_executor(
                None, self._client.im.v1.message.delete, request
            )
            if not getattr(resp, "success", lambda: False)():
                logger.warning(
                    "删除占位消息失败: code=%s msg=%s",
                    getattr(resp, "code", None),
                    getattr(resp, "msg", None),
                )
        except Exception:  # noqa: BLE001
            logger.warning("删除占位消息异常", exc_info=True)
