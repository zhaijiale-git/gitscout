"""仪表板 REST API。所有接口返回 JSON。"""
from __future__ import annotations
import asyncio
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request

router = APIRouter(prefix="/api")


def _store(request: Request) -> Any:
    """从 app.state 取 Store 实例。"""
    return request.app.state.store


def _settings(request: Request) -> Any:
    return request.app.state.settings


def _scheduler(request: Request) -> Any:
    return request.app.state._scheduler


# ---------- 总览 ----------

@router.get("/overview")
async def overview(request: Request) -> dict[str, Any]:
    s = _settings(request)
    store = _store(request)
    stats = store.event_stats(since_hours=24)
    return {
        "feishu": {
            "app_id": s.feishu_app_id[:20] + "..." if len(s.feishu_app_id) > 20 else s.feishu_app_id,
            "connected": getattr(request.app.state, "feishu_connected", False),
        },
        "provider": s.default_provider,
        "push_time": f"{s.push_hour:02d}:{s.push_minute:02d} {s.push_timezone}",
        "top_n": s.top_n,
        "stats_24h": stats,
        "server_uptime": getattr(request.app.state, "started_at", "unknown"),
        "server_time": datetime.now().isoformat(),
    }


@router.get("/system")
async def system_info() -> dict[str, Any]:
    try:
        import psutil

        mem = psutil.virtual_memory()
        disk = psutil.disk_usage("/" if psutil.WINDOWS else "/")
        return {
            "cpu_percent": psutil.cpu_percent(interval=0.1),
            "memory_used_mb": round(mem.used / 1024 / 1024, 1),
            "memory_total_mb": round(mem.total / 1024 / 1024, 1),
            "memory_percent": mem.percent,
            "disk_used_gb": round(disk.used / 1024 / 1024 / 1024, 1),
            "disk_total_gb": round(disk.total / 1024 / 1024 / 1024, 1),
            "disk_percent": disk.percent,
        }
    except ImportError:
        return {"error": "psutil 未安装"}


# ---------- 事件（工具调用 / 错误）----------

@router.get("/events")
async def list_events(
    request: Request,
    level: str | None = Query(None),
    category: str | None = Query(None),
    only_failed: bool = Query(False),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
) -> list[dict[str, Any]]:
    return _store(request).query_events(
        level=level, category=category, only_failed=only_failed, limit=limit, offset=offset,
    )


@router.get("/events/stats")
async def event_stats(request: Request, hours: int = Query(24, ge=1, le=720)) -> dict[str, Any]:
    return _store(request).event_stats(since_hours=hours)


# ---------- 推荐历史 ----------

@router.get("/recommendations")
async def list_recommendations(
    request: Request,
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
) -> list[dict[str, Any]]:
    return _store(request).all_recommendations(limit=limit, offset=offset)


# ---------- 反馈 ----------

@router.get("/feedback")
async def list_feedback(
    request: Request,
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
) -> list[dict[str, Any]]:
    return _store(request).all_feedback(limit=limit, offset=offset)


# ---------- 偏好 CRUD ----------

@router.get("/preferences")
async def list_preferences(
    request: Request,
    limit: int = Query(100, ge=1, le=500),
) -> list[dict[str, Any]]:
    return _store(request).list_preferences(limit=limit)


@router.post("/preferences")
async def create_preference(request: Request) -> dict[str, Any]:
    """创建偏好。body: {content, kind, user_id?}"""
    from fastapi import Request as FRequest

    body = await request.json()
    pid = _store(request).add_preference(
        content=body["content"],
        kind=body.get("kind", "general"),
        user_id=body.get("user_id", "default"),
    )
    return {"ok": True, "id": pid}


@router.put("/preferences/{pref_id}")
async def update_preference(pref_id: int, request: Request) -> dict[str, Any]:
    body = await request.json()
    ok = _store(request).update_preference(pref_id, content=body["content"])
    if not ok:
        raise HTTPException(status_code=404, detail="偏好不存在")
    return {"ok": True}


@router.delete("/preferences/{pref_id}")
async def delete_preference(pref_id: int, request: Request) -> dict[str, Any]:
    ok = _store(request).delete_preference(pref_id)
    if not ok:
        raise HTTPException(status_code=404, detail="偏好不存在")
    return {"ok": True}


# ---------- 画像 ----------

from gitscout.memory.profile import ProfileStore


@router.get("/profile")
async def get_profile(request: Request) -> dict[str, str]:
    store = _store(request)
    s = _settings(request)
    ps = ProfileStore(s.profile_path, seed_keywords=s.seed_keywords)
    return {"content": ps.read()}


@router.put("/profile")
async def update_profile(request: Request) -> dict[str, Any]:
    body = await request.json()
    s = _settings(request)
    ps = ProfileStore(s.profile_path, seed_keywords=s.seed_keywords)
    ps.write(body["content"])
    # 通知 runner 重建（如果注入了）
    rebuild = getattr(request.app.state, "rebuild_profile", None)
    if rebuild:
        rebuild()
    return {"ok": True}


# ---------- 调度器控制 ----------

@router.get("/scheduler")
async def scheduler_status(request: Request) -> dict[str, Any]:
    sched = _scheduler(request)
    jobs = []
    for job in sched.get_jobs():
        jobs.append({
            "id": job.id,
            "next_run": job.next_run_time.isoformat() if job.next_run_time else None,
            "trigger": str(job.trigger),
        })
    return {"jobs": jobs, "running": sched.running}


@router.post("/scheduler/trigger")
async def trigger_report(request: Request) -> dict[str, Any]:
    """手动触发日报（异步执行，不等待结果）。"""
    daily_fn = request.app.state._daily_fn
    if not daily_fn:
        raise HTTPException(status_code=400, detail="日报函数未注册")
    asyncio.create_task(daily_fn())
    return {"ok": True, "message": "日报已触发，请查看日志"}


# ---------- 健康检查 ----------

@router.get("/health")
async def health(request: Request) -> dict[str, Any]:
    return {
        "status": "ok",
        "time": datetime.now().isoformat(),
        "feishu_connected": getattr(request.app.state, "feishu_connected", False),
    }
