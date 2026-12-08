from __future__ import annotations
import logging
import time
from typing import Any, Callable
from gitscout.memory.profile import ProfileStore, rewrite_profile
from gitscout.memory.store import Store

logger = logging.getLogger(__name__)
_MAP = {"feedback_up": "up", "feedback_down": "down"}
_FAILURE_BACKOFF_SECONDS = 300  # 5 分钟冷却


class FeedbackHandler:
    def __init__(
        self,
        *,
        store: Store,
        profile: ProfileStore,
        model: Any,
        rewrite_threshold: int = 5,
        on_profile_rewritten: Callable[[], None],
    ) -> None:
        self.store = store
        self.profile = profile
        self.model = model
        self.rewrite_threshold = rewrite_threshold
        self.on_profile_rewritten = on_profile_rewritten
        self._last_failure_at: float | None = None

    def handle(self, action: str, repo: str) -> None:
        value = _MAP.get(action, action)
        if value not in ("up", "down"):
            return  # detail 等交给 agent
        self.store.add_feedback(repo, value)
        pending = self.store.pending_feedback()
        if len(pending) >= self.rewrite_threshold:
            # 退避：上次失败 5 分钟内不重试
            if self._last_failure_at and time.time() - self._last_failure_at < _FAILURE_BACKOFF_SECONDS:
                remaining = int(_FAILURE_BACKOFF_SECONDS - (time.time() - self._last_failure_at))
                logger.info("画像重写在冷却期，%ds 后重试", remaining)
                return
            self._rewrite(pending)

    def _rewrite(self, pending: list[dict]) -> None:
        try:
            self.profile.write(
                rewrite_profile(
                    self.model, current_profile=self.profile.read(), feedback=pending
                )
            )
            self.store.consume_feedback([p["id"] for p in pending])
            self.on_profile_rewritten()
            self._last_failure_at = None
            logger.info("画像已据 %d 条反馈重写", len(pending))
        except Exception:  # noqa: BLE001 — 失败保留反馈下次再试
            self._last_failure_at = time.time()
            logger.warning("画像重写失败，冷却 %ds", _FAILURE_BACKOFF_SECONDS, exc_info=True)
