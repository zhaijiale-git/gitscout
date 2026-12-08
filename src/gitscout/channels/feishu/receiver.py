from __future__ import annotations
import asyncio
import json
import logging
import threading
import time
from typing import Any, Callable

logger = logging.getLogger(__name__)


class FeishuReceiver:
    def __init__(
        self,
        app_id: str,
        app_secret: str,
        *,
        on_text: Callable[..., Any],
        on_card_action: Callable[..., Any],
        allowlist: list[str] | None = None,
        channel_factory: Callable[..., Any] | None = None,
    ) -> None:
        self.app_id, self.app_secret = app_id, app_secret
        self.on_text, self.on_card_action = on_text, on_card_action
        self.allowlist = list(allowlist or [])
        if not self.allowlist:
            logger.warning("白名单为空,所有飞书用户都可触发交互（设定 FEISHU_ALLOWLIST 可限制）")
        self._factory = channel_factory
        self.channel: Any = None
        self._started = False

    def _on_message_sync(self, msg: Any) -> None:
        """处理来自 lark_oapi 的 InboundMessage。

        InboundMessage 结构见 lark_oapi.channel.types.InboundMessage：
        - msg.content_text: str — 文本内容
        - msg.conversation.chat_type: str — "p2p" / "group"
        - msg.sender: Identity — 发送者
        - msg.chat_id: str
        """
        try:
            # 只处理私聊（p2p），群聊跳过
            conv = getattr(msg, "conversation", None)
            if conv is None or getattr(conv, "chat_type", "") != "p2p":
                return
            sender = getattr(msg, "sender", None)
            if sender is None:
                return
            # 机器人自己发的消息跳过
            if getattr(sender, "is_bot", False) or getattr(sender, "identity_type", "") == "bot":
                return
            text = (getattr(msg, "content_text", "") or "")[:4000]
            if not text.strip():
                return
            sender_id = getattr(sender, "id", "") or getattr(sender, "open_id", "")
            if self.allowlist and sender_id not in self.allowlist:
                logger.info("非白名单用户 %s, 忽略", sender_id)
                return
            self.on_text(
                chat_id=getattr(msg, "chat_id", ""),
                text=text,
                sender_id=sender_id,
            )
        except Exception:  # noqa: BLE001
            logger.warning("on_message 失败", exc_info=True)

    def _emit_card_action(
        self, *, chat_id: str, action: str, repo: str, message_id: str, value: Any
    ) -> None:
        kwargs: dict[str, Any] = {
            "chat_id": chat_id,
            "action": action,
            "repo": repo,
            "message_id": message_id,
        }
        question = value.get("question") if isinstance(value, dict) else None
        if question:
            kwargs["question"] = str(question)
        self.on_card_action(**kwargs)

    def _on_card_action_sync(self, raw: Any) -> None:
        """处理飞书卡片按钮回调。

        兼容两种结构：
        1. lark_oapi 1.9+ 的 FeishuChannel 会归一化成 CardActionEvent：
           raw.chat_id / raw.message_id / raw.action.value
        2. 旧版直接传 P2CardActionTrigger：
           raw.event.context.open_chat_id / raw.event.action.value
        """
        try:
            # 新版归一化结构
            if not hasattr(raw, "event") and hasattr(raw, "action"):
                act = getattr(raw, "action", None)
                val = getattr(act, "value", None) or {}
                if isinstance(val, str):
                    try:
                        val = json.loads(val)
                    except Exception:  # noqa: BLE001
                        val = {}
                if isinstance(val, dict):
                    self._emit_card_action(
                        chat_id=getattr(raw, "chat_id", ""),
                        action=val.get("action", ""),
                        repo=val.get("repo", ""),
                        message_id=getattr(raw, "message_id", ""),
                        value=val,
                    )
                return

            # 旧版原始结构
            ev = getattr(raw, "event", None)
            if ev is None:
                return
            ctx = getattr(ev, "context", None)
            act = getattr(ev, "action", None)
            if ctx is None or act is None:
                return
            val = getattr(act, "value", None) or {}
            if isinstance(val, str):
                try:
                    val = json.loads(val)
                except Exception:  # noqa: BLE001
                    val = {}
            if not isinstance(val, dict):
                val = {}
            self._emit_card_action(
                chat_id=getattr(ctx, "open_chat_id", ""),
                action=val.get("action", ""),
                repo=val.get("repo", ""),
                message_id=getattr(ctx, "open_message_id", ""),
                value=val,
            )
        except Exception:  # noqa: BLE001
            logger.warning("on_card_action 失败", exc_info=True)

    def start(self) -> None:
        if self._started:
            return
        if self._factory is not None:
            ch = self._factory(app_id=self.app_id, app_secret=self.app_secret)
        else:
            from lark_oapi.channel import FeishuChannel

            ch = FeishuChannel(app_id=self.app_id, app_secret=self.app_secret)
        ch.on("message", self._on_message_sync)
        ch.on("cardAction", self._on_card_action_sync)

        # lark_oapi 1.9+ 的 FeishuChannel 自己管理 WS 事件循环。
        # 关键点：ws.Client.start() 会在内部对模块级 loop 调 run_until_complete；
        # 如果它等于主线程里正在运行的 asyncio loop，就会报
        # "This event loop is already running"。所以给 WS 客户端单独一个 loop，
        # 事件分发仍由 FeishuChannel 自己的 _bg_loop 处理。
        import threading

        import lark_oapi.ws.client as _ws_client

        self._saved_ws_loop = _ws_client.loop
        self._ws_loop = asyncio.new_event_loop()
        _ws_client.loop = self._ws_loop

        self._loop = asyncio.new_event_loop()
        self._ready = threading.Event()
        self._start_error: list[Exception] = []

        def _run() -> None:
            asyncio.set_event_loop(self._loop)
            try:
                self._loop.run_until_complete(ch.start_background())
            except Exception as e:  # noqa: BLE001
                self._start_error.append(e)
                self._ready.set()
                return
            self._ready.set()
            self._loop.run_forever()

        self._thread = threading.Thread(target=_run, daemon=True)
        self._thread.start()

        if not self._ready.wait(timeout=30):
            raise RuntimeError("飞书 channel 连接超时 (30s)")
        if self._start_error:
            raise self._start_error[0]
        if not getattr(ch, "is_ready", False):
            raise RuntimeError("飞书 channel 未就绪")

        self.channel = ch
        self._started = True

    def stop(self) -> None:
        if not self._started:
            return
        try:
            if self.channel is not None and hasattr(self.channel, "stop_background"):
                fut = asyncio.run_coroutine_threadsafe(
                    self.channel.stop_background(), self._loop
                )
                try:
                    fut.result(timeout=5)
                except Exception:  # noqa: BLE001
                    logger.warning("stop_background 失败", exc_info=True)
        except Exception:  # noqa: BLE001
            logger.warning("stop 失败", exc_info=True)
        finally:
            try:
                self._loop.call_soon_threadsafe(self._loop.stop)
            except Exception:  # noqa: BLE001
                pass
            try:
                import lark_oapi.ws.client as _ws_client

                saved = getattr(self, "_saved_ws_loop", None)
                if saved is not None:
                    _ws_client.loop = saved
            except Exception:  # noqa: BLE001
                pass
            self.channel = None
            self._started = False
            self._loop = None
            self._thread = None
