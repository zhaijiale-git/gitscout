from __future__ import annotations
import sqlite3
from pathlib import Path
from typing import Any

_SCHEMA = """
CREATE TABLE IF NOT EXISTS recommendations(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  repo TEXT,
  push_date TEXT,
  score REAL,
  reason TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS feedback(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  repo TEXT,
  value TEXT,
  consumed INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS sent_log(push_date TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS preferences(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id TEXT NOT NULL DEFAULT 'default',
  kind TEXT NOT NULL,
  content TEXT NOT NULL,
  meta TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS idx_pref_user_kind ON preferences(user_id, kind);

-- 观测事件表：工具调用、错误、关键动作
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL DEFAULT (datetime('now')),
  level TEXT NOT NULL,           -- INFO / WARNING / ERROR / TOOL_CALL
  category TEXT NOT NULL,         -- tool / agent / report / feishu / scheduler / system
  event TEXT NOT NULL,            -- 事件名
  message TEXT,                   -- 描述
  payload TEXT,                   -- JSON：参数 / 结果 / 异常 stack
  duration_ms INTEGER,            -- 耗时（可选）
  chat_id TEXT,                   -- 关联会话（可选）
  ok INTEGER NOT NULL DEFAULT 1   -- 1=成功 0=失败
);
CREATE INDEX IF NOT EXISTS idx_events_ts ON events(ts DESC);
CREATE INDEX IF NOT EXISTS idx_events_category ON events(category, ts DESC);
CREATE INDEX IF NOT EXISTS idx_events_level ON events(level, ts DESC);
"""


class Store:
    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._c = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._c.row_factory = sqlite3.Row
        self._c.executescript(_SCHEMA)
        self._c.commit()

    def record_recommendation(self, repo, *, push_date, score, reason):
        self._c.execute(
            "INSERT INTO recommendations(repo,push_date,score,reason) VALUES(?,?,?,?)",
            (repo, push_date, score, reason),
        )
        self._c.commit()

    def seen_repos(self) -> set[str]:
        return {r["repo"] for r in self._c.execute("SELECT DISTINCT repo FROM recommendations")}

    def recent_recommendations(self, *, limit=10) -> list[dict[str, Any]]:
        return [
            dict(r)
            for r in self._c.execute(
                "SELECT repo,push_date,score,reason FROM recommendations ORDER BY id DESC LIMIT ?",
                (limit,),
            )
        ]

    def add_feedback(self, repo, value):
        self._c.execute("INSERT INTO feedback(repo,value) VALUES(?,?)", (repo, value))
        self._c.commit()

    def pending_feedback(self) -> list[dict[str, Any]]:
        return [
            dict(r)
            for r in self._c.execute(
                "SELECT id,repo,value FROM feedback WHERE consumed=0 ORDER BY id"
            )
        ]

    def consume_feedback(self, ids):
        self._c.executemany("UPDATE feedback SET consumed=1 WHERE id=?", [(i,) for i in ids])
        self._c.commit()

    def already_sent(self, push_date) -> bool:
        return (
            self._c.execute("SELECT 1 FROM sent_log WHERE push_date=?", (push_date,)).fetchone()
            is not None
        )

    def mark_sent(self, push_date):
        self._c.execute("INSERT OR IGNORE INTO sent_log(push_date) VALUES(?)", (push_date,))
        self._c.commit()

    # ---------- 用户偏好记忆 (preferences) ----------
    # v1：SQLite 关键词检索；v2 可平滑迁到向量库（mem0 等）
    def add_preference(
        self,
        content: str,
        *,
        kind: str = "general",
        user_id: str = "default",
        meta: str | None = None,
    ) -> int:
        cur = self._c.execute(
            "INSERT INTO preferences(user_id,kind,content,meta) VALUES(?,?,?,?)",
            (user_id, kind, content, meta),
        )
        self._c.commit()
        return int(cur.lastrowid or 0)

    def search_preferences(
        self,
        query: str = "",
        *,
        user_id: str = "default",
        kind: str | None = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        """关键词模糊检索用户偏好。query 为空时返回最近 N 条。"""
        sql = "SELECT id,user_id,kind,content,meta,created_at FROM preferences WHERE user_id=?"
        params: list[Any] = [user_id]
        if kind:
            sql += " AND kind=?"
            params.append(kind)
        if query:
            sql += " AND content LIKE ?"
            params.append(f"%{query}%")
        sql += " ORDER BY id DESC LIMIT ?"
        params.append(limit)
        return [dict(r) for r in self._c.execute(sql, params)]

    def list_preferences(
        self, *, user_id: str = "default", limit: int = 50
    ) -> list[dict[str, Any]]:
        return self.search_preferences(query="", user_id=user_id, limit=limit)

    def delete_preference(self, pref_id: int) -> bool:
        cur = self._c.execute("DELETE FROM preferences WHERE id=?", (pref_id,))
        self._c.commit()
        return cur.rowcount > 0

    def update_preference(self, pref_id: int, content: str) -> bool:
        cur = self._c.execute(
            "UPDATE preferences SET content=? WHERE id=?", (content, pref_id)
        )
        self._c.commit()
        return cur.rowcount > 0

    # ---------- 观测事件 (events) ----------
    def log_event(
        self,
        *,
        level: str,
        category: str,
        event: str,
        message: str = "",
        payload: str | None = None,
        duration_ms: int | None = None,
        chat_id: str | None = None,
        ok: bool = True,
    ) -> int:
        cur = self._c.execute(
            "INSERT INTO events(level,category,event,message,payload,duration_ms,chat_id,ok) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (level, category, event, message, payload, duration_ms, chat_id, 1 if ok else 0),
        )
        self._c.commit()
        return int(cur.lastrowid or 0)

    def query_events(
        self,
        *,
        level: str | None = None,
        category: str | None = None,
        only_failed: bool = False,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        sql = "SELECT id,ts,level,category,event,message,payload,duration_ms,chat_id,ok FROM events WHERE 1=1"
        params: list[Any] = []
        if level:
            sql += " AND level=?"
            params.append(level)
        if category:
            sql += " AND category=?"
            params.append(category)
        if only_failed:
            sql += " AND ok=0"
        sql += " ORDER BY id DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        return [dict(r) for r in self._c.execute(sql, params)]

    def event_stats(self, *, since_hours: int = 24) -> dict[str, Any]:
        """统计最近 N 小时的事件分布。"""
        cutoff = f"datetime('now', '-{int(since_hours)} hours')"
        rows = self._c.execute(
            f"SELECT category, level, COUNT(*) as cnt, "
            f"SUM(CASE WHEN ok=0 THEN 1 ELSE 0 END) as failures "
            f"FROM events WHERE ts >= {cutoff} GROUP BY category, level"
        ).fetchall()
        by_category: dict[str, dict[str, Any]] = {}
        total = 0
        total_failed = 0
        for r in rows:
            cat = r["category"]
            by_category.setdefault(cat, {"total": 0, "failures": 0, "by_level": {}})
            by_category[cat]["total"] += r["cnt"]
            by_category[cat]["failures"] += r["failures"] or 0
            by_category[cat]["by_level"][r["level"]] = r["cnt"]
            total += r["cnt"]
            total_failed += r["failures"] or 0
        return {
            "since_hours": since_hours,
            "total_events": total,
            "total_failed": total_failed,
            "by_category": by_category,
        }

    def prune_events(self, *, keep_days: int = 30) -> int:
        """清理超过 N 天的旧事件，返回删除条数。"""
        cur = self._c.execute(
            f"DELETE FROM events WHERE ts < datetime('now', '-{int(keep_days)} days')"
        )
        self._c.commit()
        return cur.rowcount

    # ---------- 推荐历史扩展查询 ----------
    def all_recommendations(self, *, limit: int = 200, offset: int = 0) -> list[dict[str, Any]]:
        return [
            dict(r)
            for r in self._c.execute(
                "SELECT id,repo,push_date,score,reason,created_at FROM recommendations "
                "ORDER BY id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            )
        ]

    def all_feedback(self, *, limit: int = 200, offset: int = 0) -> list[dict[str, Any]]:
        return [
            dict(r)
            for r in self._c.execute(
                "SELECT id,repo,value,consumed,created_at FROM feedback "
                "ORDER BY id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            )
        ]

    def close(self):
        self._c.close()
