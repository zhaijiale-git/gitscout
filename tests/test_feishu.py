from types import SimpleNamespace
import pytest
from gitscout.channels.feishu.receiver import FeishuReceiver
from gitscout.channels.feishu.sender import FeishuSender


class _MockCh:
    def __init__(self, **kw):
        self.handlers, self.started = {}, False
        self.is_ready = False

    def on(self, n, cb):
        self.handlers[n] = cb

    async def start_background(self, **kw):
        self.started = True
        self.is_ready = True  # start() 循环等待这个变 True


def _recv(on_text=None, on_card=None):
    return FeishuReceiver(
        "cli",
        "s",
        on_text=on_text or (lambda **k: None),
        on_card_action=on_card or (lambda **k: None),
        allowlist=["ou_k"],
        channel_factory=lambda **kw: _MockCh(**kw),
    )


def test_text_dispatch():
    seen = {}

    r = _recv(
        on_text=lambda *, chat_id, text, sender_id: seen.update(
            c=chat_id, t=text, s=sender_id
        )
    )
    # lark_oapi 传递的是 InboundMessage 对象
    r._on_message_sync(
        SimpleNamespace(
            conversation=SimpleNamespace(chat_type="p2p"),
            sender=SimpleNamespace(is_bot=False, id="ou_k"),
            content_text="hi",
            chat_id="oc1",
        )
    )
    assert seen == {"c": "oc1", "t": "hi", "s": "ou_k"}


def test_skip_non_p2p_and_bot():
    seen = []

    r = _recv(on_text=lambda **k: seen.append(k))
    # 群聊：conversation.chat_type = "group"
    r._on_message_sync(
        SimpleNamespace(
            conversation=SimpleNamespace(chat_type="group"),
            sender=SimpleNamespace(is_bot=False, id="x"),
            content_text="hi",
            chat_id="o",
        )
    )
    # 机器人消息
    r._on_message_sync(
        SimpleNamespace(
            conversation=SimpleNamespace(chat_type="p2p"),
            sender=SimpleNamespace(is_bot=True, id="x"),
            content_text="hi",
            chat_id="o",
        )
    )
    assert seen == []


def test_card_action_dispatch():
    seen = {}

    r = _recv(
        on_card=lambda *, chat_id, action, repo, message_id: seen.update(
            c=chat_id, a=action, r=repo, m=message_id
        )
    )
    # lark_oapi 传递的是 P2CardActionTrigger 对象
    r._on_card_action_sync(
        SimpleNamespace(
            event=SimpleNamespace(
                context=SimpleNamespace(open_message_id="omc", open_chat_id="oc1"),
                action=SimpleNamespace(value={"action": "feedback_up", "repo": "a/b"}),
            )
        )
    )
    assert seen == {"c": "oc1", "a": "feedback_up", "r": "a/b", "m": "omc"}


def test_start_registers():
    r = _recv()
    r.start()
    assert r.channel.started and "message" in r.channel.handlers and "cardAction" in r.channel.handlers


class _ASpy:
    def __init__(self):
        self.sent = []

    async def send(self, to, message, opts=None):
        self.sent.append((to, message))


async def test_sender():
    ch = _ASpy()
    s = FeishuSender(channel_provider=lambda: ch)
    await s.send_card("oc", {"h": 1})
    await s.send_text("oc", "hi")
    assert ch.sent == [("oc", {"card": {"h": 1}}), ("oc", "hi")]


async def test_sender_no_channel():
    with pytest.raises(RuntimeError):
        await FeishuSender(channel_provider=lambda: None).send_text("o", "x")
