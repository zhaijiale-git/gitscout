"""日志 + 事件记录系统。

三层输出：
1. stdout — structlog JSON 格式（Docker 友好）
2. data/logs/gitscout.log — 文件轮转（10MB × 5）
3. SQLite events 表 — 仪表板查询
"""

from __future__ import annotations
import logging
import logging.handlers
import time
from pathlib import Path
from typing import Any

import structlog

_log_initialized = False
_event_store: Any = None  # 类型是 Store，但避免循环 import


def init_logging(*, log_dir: str = "data/logs", level: str = "INFO") -> None:
    """初始化结构化日志 + 文件轮转。全局只调一次。"""
    global _log_initialized

    if _log_initialized:
        return

    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)

    # 文件轮转 handler
    rotator = logging.handlers.RotatingFileHandler(
        log_path / "gitscout.log",
        maxBytes=10 * 1024 * 1024,  # 10 MB
        backupCount=5,
        encoding="utf-8",
    )
    rotator.setLevel(getattr(logging, level.upper(), logging.INFO))

    # structlog 配置
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.dev.ConsoleRenderer() if level.upper() == "DEBUG" else structlog.processors.JSONRenderer(),
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    # stdout handler
    console = logging.StreamHandler()
    console.setLevel(getattr(logging, level.upper(), logging.INFO))
    console.setFormatter(logging.Formatter("%(message)s"))

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(rotator)
    root.addHandler(console)
    root.setLevel(getattr(logging, level.upper(), logging.INFO))

    _log_initialized = True


def set_event_store(store: Any) -> None:
    """注入 Store 实例，用于写入 events 表。"""
    global _event_store
    _event_store = store


def log_event(
    *,
    level: str = "INFO",
    category: str,
    event: str,
    message: str = "",
    payload: dict[str, Any] | None = None,
    duration_ms: int | None = None,
    chat_id: str | None = None,
    ok: bool = True,
) -> None:
    """同时写 structlog + Store events 表。"""
    import json

    logger = structlog.get_logger()
    log_fn = getattr(logger, level.lower(), logger.info)
    log_fn(event, category=category, message=message, ok=ok, **({"duration_ms": duration_ms} if duration_ms is not None else {}))

    if _event_store is not None:
        try:
            _event_store.log_event(
                level=level,
                category=category,
                event=event,
                message=message,
                payload=json.dumps(payload, ensure_ascii=False) if payload else None,
                duration_ms=duration_ms,
                chat_id=chat_id,
                ok=ok,
            )
        except Exception:
            logger.warning("写 events 表失败", exc_info=True)


class ToolCallTracker:
    """工具调用追踪器 — 上下文管理器，记录开始/结束/耗时。"""

    def __init__(self, tool_name: str, args: dict[str, Any] | None = None, chat_id: str | None = None):
        self.tool_name = tool_name
        self.args = args or {}
        self.chat_id = chat_id
        self._start: float = 0.0

    def __enter__(self):
        self._start = time.perf_counter()
        log_event(
            level="INFO",
            category="tool",
            event=f"tool.{self.tool_name}.start",
            message=f"工具调用开始: {self.tool_name}",
            payload=self.args,
            chat_id=self.chat_id,
        )
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        ms = int((time.perf_counter() - self._start) * 1000)
        ok = exc_type is None
        log_event(
            level="ERROR" if not ok else "INFO",
            category="tool",
            event=f"tool.{self.tool_name}.end",
            message=f"工具调用{'成功' if ok else '失败'}: {self.tool_name}",
            payload={"args": self.args, "duration_ms": ms, "error": str(exc_val) if not ok else None},
            duration_ms=ms,
            chat_id=self.chat_id,
            ok=ok,
        )
        return False  # 不吞异常


def log_tool_call(tool_name: str, *, args: dict[str, Any] | None = None, result: Any = None, duration_ms: int = 0, ok: bool = True, chat_id: str | None = None) -> None:
    """记录一次工具调用（不需要上下文管理器时使用）。"""
    log_event(
        level="ERROR" if not ok else "INFO",
        category="tool",
        event=f"tool.{tool_name}",
        message=f"工具: {tool_name}",
        payload={"args": args, "result": str(result)[:500] if result else None, "duration_ms": duration_ms},
        duration_ms=duration_ms,
        chat_id=chat_id,
        ok=ok,
    )


def log_error(category: str, error: str, *, exc_info: bool = False, **kwargs: Any) -> None:
    """记录错误。"""
    logger = structlog.get_logger()
    if exc_info:
        logger.error(error, category=category, **kwargs)
    else:
        logger.error(error, category=category, **kwargs)
    if _event_store is not None:
        try:
            _event_store.log_event(
                level="ERROR",
                category=category,
                event=error[:100],
                message=error,
                payload=None,
                ok=False,
            )
        except Exception:
            pass
