"""飞书连通性测试 — 发送一条测试消息到目标聊天。

FeishuChannel.start_background() 内部自建线程+event loop，
不能从 asyncio.run() 中 await，所以这里用同步模式 + 自建 loop。
"""
import asyncio
import sys
import time
sys.path.insert(0, "src")

from gitscout.config import Settings


def main():
    s = Settings()
    print(f"飞书 APP_ID: {s.feishu_app_id[:20]}...")
    print(f"目标 chat_id: {s.feishu_target_chat_id}")
    print(f"白名单: {s.feishu_allowlist}")
    print(f"Provider: {s.default_provider}")

    from lark_oapi.channel import FeishuChannel

    ch = FeishuChannel(app_id=s.feishu_app_id, app_secret=s.feishu_app_secret)
    print("\n正在连接飞书...")

    # start_background() 是协程，内部自建线程 + event loop
    # 我们在独立的 event loop 里跑它
    loop = asyncio.new_event_loop()
    loop.run_until_complete(ch.start_background())

    # 等待 WS 完全建立
    timeout = 10
    deadline = time.time() + timeout
    while time.time() < deadline:
        if ch.is_ready:
            break
        time.sleep(0.5)
    else:
        print(f"❌ 飞书连接超时 ({timeout}s)")
        ch.stop_background()
        loop.close()
        return

    print("✅ 飞书长连接已建立")
    bot = ch.bot_identity
    if bot:
        print(f"   Bot 名称: {getattr(bot, 'name', '?')} (open_id={bot.open_id})")

    # 发送测试消息
    import datetime
    now = datetime.datetime.now().strftime("%H:%M:%S")
    text = f"✅ gitscout 连通性测试 — {now}"

    print(f"\n发送测试消息到 {s.feishu_target_chat_id}...")
    try:
        result = loop.run_until_complete(ch.send(s.feishu_target_chat_id, text))
        print(f"✅ 消息发送成功！请检查飞书是否收到：「{text}」")
    except Exception as e:
        print(f"❌ 发送失败: {e}")

    # 清理
    ch.stop_background()
    loop.close()
    print("\n测试完成")


if __name__ == "__main__":
    main()
