"""gitscout 主入口 — asyncio 单进程：飞书 WS + 调度器 + Agent + 管理仪表板。

Agent 框架：deepagents (LangGraph)
- MemoryMiddleware   → 加载 data/memory/AGENTS.md 持久记忆
- SkillsMiddleware   → 加载 skills/ 目录下 SKILL.md
- SubAgentMiddleware  → 子 agent 任务分发
- Summarization       → 长对话自动摘要
- FilesystemMiddleware → ls/read/write/glob/grep/execute 内置工具集
"""
from __future__ import annotations
import os
import sys
from pathlib import Path

# Windows 下强制 UTF-8，避免 GBK 编码问题（中文日志、飞书消息）
if sys.platform == "win32":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    os.environ.setdefault("PYTHONUTF8", "1")

import asyncio
import json
import logging
from datetime import datetime
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from deepagents import create_deep_agent, SubAgent
from deepagents.backends import FilesystemBackend
from gitscout.agent.detail import generate_detail, summarize_detail
from gitscout.agent.model import build_chat_model
from gitscout.agent.runner import AgentRunner
from gitscout.agent.tools import build_history_tools, build_memory_tools
from gitscout.mcp.client import load_github_tools
from gitscout.channels.feishu.receiver import FeishuReceiver
from gitscout.channels.feishu.sender import FeishuSender
from gitscout.config import Settings
from gitscout.feedback import FeedbackHandler
from gitscout.github.client import GitHubClient
from gitscout.lock import acquire_instance_lock
from gitscout.memory.profile import ProfileStore
from gitscout.memory.store import Store
from gitscout.report.card import render_detail_card, render_report_card
from gitscout.observability.logger import (
    init_logging,
    set_event_store,
    log_event,
    log_error,
    log_tool_call,
)
from gitscout.report.pipeline import ReportDeps, run_daily_report
from gitscout.report.scorer import ScoredRepo
from gitscout.scheduler import build_scheduler

logger = logging.getLogger("gitscout")


async def amain() -> None:
    s = Settings()

    # ---------- 1. 日志初始化 ----------
    init_logging(log_dir=str(s.data_dir / "logs"), level=s.log_level)
    s.data_dir.mkdir(parents=True, exist_ok=True)
    # 单实例锁：飞书长连接是集群推送，多进程会互相抢事件
    instance_lock = acquire_instance_lock(s.data_dir)  # noqa: F841 保持引用，进程退出时释放

    # ---------- 2. 核心依赖 ----------
    store = Store(s.db_path)
    set_event_store(store)  # 注入事件存储

    profile = ProfileStore(s.profile_path, seed_keywords=s.seed_keywords)
    model = build_chat_model(s)
    github = GitHubClient(
        token=s.github_token,
        base_url=s.github_api_base_url,
        timeout=s.github_http_timeout,
        search_per_page=s.github_search_per_page,
    )

    log_event(category="system", event="startup", message="gitscout 启动中")

    async with AsyncSqliteSaver.from_conn_string(str(s.checkpoint_path)) as cp:
        # ---- deepagents 后端 ----
        project_root = Path(__file__).parent.parent.parent  # D:/xiangmu/cat
        backend = FilesystemBackend(root_dir=str(project_root), virtual_mode=True)

        # ---- 工具集 ----
        # GitHub 工具：MCP 优先 → REST API 兜底
        github_tools = await load_github_tools(
            mcp_url=s.github_mcp_url,
            mcp_token=s.github_mcp_token,
            rest_client=github,
        )
        # 自定义工具 + deepagents 内置工具（ls/read/write/glob/grep/execute/task）自动合并
        custom_tools = github_tools + build_history_tools(store) + build_memory_tools(store)

        # ---- 子 Agent 定义 ----
        subagents: list[SubAgent] = [
            SubAgent(
                name="github-researcher",
                description="深度研究 GitHub 仓库：取 README、搜同类项目、对比分析。当用户要求深入了解某仓库时使用。",
                system_prompt="你是 GitHub 仓库研究员。用中文回复，重点关注项目解决的问题、技术亮点、适合场景。",
                tools=github_tools,  # 只给 GitHub 工具
            ),
            SubAgent(
                name="preference-keeper",
                description="管理用户偏好记忆。当用户说喜欢/不喜欢/记住/忘了什么时使用。",
                system_prompt="你是用户偏好管家。调用 remember/recall/forget_preference 工具管理用户偏好。用中文回复。",
                tools=build_memory_tools(store),
            ),
        ]

        # ---- Agent 装配（deepagents 全能力）----
        runner = AgentRunner(
            profile_provider=profile.read,
            agent_builder=lambda *, system_prompt, skills: create_deep_agent(
                model=model,
                tools=custom_tools,
                system_prompt=system_prompt,
                skills=skills,                          # SkillsMiddleware
                memory=["/data/memory/AGENTS.md"],       # MemoryMiddleware
                subagents=subagents,                     # SubAgentMiddleware
                checkpointer=cp,
                backend=backend,                         # 文件操作 + 记忆后端
            ),
            skills_paths=["/skills/"],  # SkillsMiddleware 从 skills/ 加载 SKILL.md
        )
        runner.build()

        # ---------- 3. 飞书接收器 + 发送器 ----------
        _receiver_ref: list[FeishuReceiver | None] = [None]
        sender = FeishuSender(
            channel_provider=lambda: _receiver_ref[0].channel if _receiver_ref[0] else None,
            app_id=s.feishu_app_id,
            app_secret=s.feishu_app_secret,
        )

        loop = asyncio.get_running_loop()

        async def chat(chat_id: str, text: str) -> None:
            t0 = datetime.now()
            ok = True
            placeholder_id = None
            try:
                # 先给即时反馈，答案到了再删掉占位，避免"以为没反应"
                try:
                    placeholder = await sender.send_text(chat_id, "正在回复…")
                    placeholder_id = getattr(placeholder, "message_id", None)
                except Exception:  # noqa: BLE001
                    logger.warning("占位消息发送失败", exc_info=True)
                res = await runner.agent.ainvoke(
                    {"messages": [HumanMessage(content=text)]},
                    config=runner.thread_config(chat_id),
                )
                reply = res["messages"][-1].content
                await sender.send_text(chat_id, reply if isinstance(reply, str) else str(reply))
            except Exception:
                ok = False
                logger.warning("对话失败", exc_info=True)
                try:
                    await sender.send_text(chat_id, "抱歉,出错了,稍后再试。")
                except Exception:
                    pass
            finally:
                if placeholder_id:
                    await sender.delete_message(placeholder_id)
                dt = (datetime.now() - t0).total_seconds() * 1000
                log_event(
                    level="ERROR" if not ok else "INFO",
                    category="agent",
                    event="chat.complete",
                    message=f"对话{'成功' if ok else '失败'}",
                    payload={"text": text[:200], "chat_id": chat_id},
                    duration_ms=int(dt),
                    chat_id=chat_id,
                    ok=ok,
                )

        feedback = FeedbackHandler(
            store=store,
            profile=profile,
            model=model,
            rewrite_threshold=s.feedback_rewrite_threshold,
            on_profile_rewritten=runner.rebuild,
        )

        detail_context: dict[str, str] = {}

        def _is_daily_request(text: str) -> bool:
            return any(k in text for k in ("日报", "今日推荐", "今天推荐", "新的日报"))

        async def send_latest_daily(chat_id: str) -> None:
            """聊天里说「日报/今日推荐」时，直接重发最新日报卡片，而不是走 Agent 长回答。"""
            path = s.data_dir / "last_report.json"
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                items = [ScoredRepo(**item) for item in data["items"]]
                await sender.send_card(
                    chat_id,
                    render_report_card(items, date_label=data["date_label"]),
                )
            except Exception:  # noqa: BLE001
                logger.warning("读取最新日报快照失败,回退 Agent", exc_info=True)
                await chat(chat_id, "发一下新的日报")

        def on_text(*, chat_id: str, text: str, sender_id: str) -> None:
            log_event(category="feishu", event="message.received", message=f"收到消息: {text[:50]}", payload={"chat_id": chat_id, "sender_id": sender_id})
            if _is_daily_request(text):
                asyncio.run_coroutine_threadsafe(send_latest_daily(chat_id), loop)
            else:
                asyncio.run_coroutine_threadsafe(chat(chat_id, text), loop)

        async def handle_card_action(
            chat_id: str, action: str, repo: str, question: str = ""
        ) -> None:
            """卡片按钮在主 asyncio 线程处理，避免 SQLite 跨线程。"""
            if action == "detail":
                placeholder_id = None
                try:
                    placeholder = await sender.send_text(
                        chat_id, f"正在读取 {repo} 的 README…"
                    )
                    placeholder_id = getattr(placeholder, "message_id", None)
                except Exception:  # noqa: BLE001
                    logger.warning("详情占位消息发送失败", exc_info=True)

                try:
                    owner, _, name = repo.partition("/")
                    readme = ""
                    if owner and name:
                        try:
                            readme = await github.get_readme(owner, name)
                        except Exception:  # noqa: BLE001
                            logger.warning("README 获取失败: %s", repo, exc_info=True)
                    # model.invoke 是同步 HTTP，放到 executor 里避免阻塞事件循环
                    detail = await asyncio.get_running_loop().run_in_executor(
                        None, lambda: generate_detail(model, repo=repo, readme=readme)
                    )
                    detail_context[repo] = summarize_detail(detail)
                    card = render_detail_card(
                        repo, f"https://github.com/{repo}", detail
                    )
                    await sender.send_card(chat_id, card)
                except Exception:  # noqa: BLE001
                    logger.warning("详情生成失败: %s", repo, exc_info=True)
                    try:
                        await sender.send_text(
                            chat_id, "抱歉，详情生成失败，可以直接查看 GitHub README。"
                        )
                    except Exception:  # noqa: BLE001
                        pass
                finally:
                    if placeholder_id:
                        await sender.delete_message(placeholder_id)

            elif action == "quick":
                question = question.strip() or f"详细介绍一下 {repo}"
                ctx = detail_context.get(repo, "")
                prompt = f"关于 {repo} 的问题：{question}"
                if ctx:
                    prompt = f"关于 {repo}，刚才的项目摘要：{ctx}\n\n用户问：{question}"
                await chat(chat_id, prompt)

            else:
                feedback.handle(action, repo)
                label = "👍 已记录" if action == "feedback_up" else "👎 已记录"
                try:
                    await sender.send_text(chat_id, f"{label}：{repo}")
                except Exception:  # noqa: BLE001
                    logger.warning("反馈确认发送失败", exc_info=True)

        def on_card(
            *, chat_id: str, action: str, repo: str, message_id: str, question: str = ""
        ) -> None:
            log_event(
                category="feishu",
                event="card.action",
                message=f"卡片按钮: {action} on {repo}",
                payload={
                    "action": action,
                    "repo": repo,
                    "chat_id": chat_id,
                    "question": question,
                },
            )
            asyncio.run_coroutine_threadsafe(
                handle_card_action(chat_id, action, repo, question), loop
            )

        receiver = FeishuReceiver(
            s.feishu_app_id,
            s.feishu_app_secret,
            on_text=on_text,
            on_card_action=on_card,
            allowlist=s.feishu_allowlist,
        )
        _receiver_ref[0] = receiver
        receiver.start()
        log_event(category="system", event="feishu.started", message="飞书长连接已启动")
        logger.info("飞书长连接已启动")

        # ---------- 4. 日报 job ----------
        async def daily() -> None:
            t0 = datetime.now()
            ok = True
            try:
                deps = ReportDeps(
                    client=github, model=model, store=store, profile=profile,
                    sender=sender, chat_id=s.feishu_target_chat_id,
                    keywords=s.seed_keywords, top_n=s.top_n,
                    min_stars=s.candidate_min_stars, window_days=s.candidate_window_days,
                    snapshot_path=s.data_dir / "last_report.json",
                )
                r = await run_daily_report(deps, today=datetime.now().strftime("%Y-%m-%d"))
                log_event(category="report", event="daily.sent", message=f"日报 sent={r.sent} count={r.count}")
                logger.info("日报 sent=%s count=%s", r.sent, r.count)
            except Exception:
                ok = False
                log_error(category="report", error="日报执行失败", exc_info=True)
                logger.exception("日报执行失败")
            finally:
                dt = (datetime.now() - t0).total_seconds() * 1000
                log_event(
                    level="ERROR" if not ok else "INFO",
                    category="report",
                    event="daily.complete",
                    message=f"日报{'成功' if ok else '失败'}",
                    duration_ms=int(dt),
                    ok=ok,
                )

        scheduler = build_scheduler(daily, hour=s.push_hour, minute=s.push_minute, timezone=s.push_timezone)
        scheduler.start()
        log_event(category="system", event="scheduler.started", message=f"调度器已启动 {s.push_hour:02d}:{s.push_minute:02d}")
        logger.info("调度器已启动 %02d:%02d (tz=%s)", s.push_hour, s.push_minute, s.push_timezone)

        # ---------- 5. 管理仪表板 (FastAPI + uvicorn，同事件循环) ----------
        import uvicorn
        from gitscout.server.app import create_app

        app = create_app(store=store, settings=s, rebuild_profile=runner.rebuild)
        app.state._scheduler = scheduler
        app.state._daily_fn = daily
        app.state.feishu_connected = True

        uvicorn_config = uvicorn.Config(
            app, host="0.0.0.0", port=s.dashboard_port, log_level="info",
        )
        uvicorn_server = uvicorn.Server(uvicorn_config)

        # 为 uvicorn 创建独立 task
        uvicorn_task = asyncio.create_task(uvicorn_server.serve())
        log_event(category="system", event="dashboard.started", message=f"仪表板已启动 http://0.0.0.0:{s.dashboard_port}")

        # ---------- 6. 等待关闭 ----------
        try:
            await asyncio.Event().wait()
        finally:
            log_event(category="system", event="shutdown", message="gitscout 关闭中")
            try:
                uvicorn_server.should_exit = True
                uvicorn_task.cancel()
                try:
                    await uvicorn_task
                except (asyncio.CancelledError, Exception):
                    pass
            except Exception:
                pass
            try:
                scheduler.shutdown(wait=False)
            except Exception:
                logger.warning("scheduler 关闭异常", exc_info=True)
            receiver.stop()
            await github.aclose()
            store.close()
            log_event(category="system", event="shutdown.complete", message="gitscout 已关闭")


def main() -> None:
    asyncio.run(amain())


if __name__ == "__main__":
    main()
