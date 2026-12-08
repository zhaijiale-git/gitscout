"""管理仪表板 FastAPI 应用。"""
from __future__ import annotations
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from gitscout.server.routes_api import router as api_router

_WEB_DIR = Path(__file__).parent.parent.parent.parent / "web"


def create_app(
    *,
    store: Any = None,
    settings: Any = None,
    rebuild_profile: Any = None,
) -> FastAPI:
    app = FastAPI(title="gitscout dashboard", version="0.1.0", docs_url=None, redoc_url=None)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 存到 app.state，路由通过 request.app.state 访问
    app.state.store = store
    app.state.settings = settings
    app.state.rebuild_profile = rebuild_profile
    app.state._scheduler = None  # 由 main.py 注入
    app.state._daily_fn = None
    app.state.feishu_connected = False
    app.state.started_at = datetime.now().isoformat()

    # API 路由
    app.include_router(api_router)

    # ----- 简单认证中间件 -----
    @app.middleware("http")
    async def simple_auth(request: Request, call_next):
        # API 路由可选鉴权：如果 .env 配了 DASHBOARD_PASSWORD
        if request.url.path.startswith("/api/") and not request.url.path.startswith("/api/health"):
            pwd = settings.dashboard_password if settings else ""
            if pwd:
                auth = request.headers.get("Authorization", "")
                if not auth or auth != f"Bearer {pwd}":
                    return JSONResponse({"error": "unauthorized"}, status_code=401)
        return await call_next(request)

    # ----- 静态文件（前端）-----
    js_dir = _WEB_DIR / "js"
    css_dir = _WEB_DIR / "css"
    if js_dir.exists():
        app.mount("/js", StaticFiles(directory=str(js_dir)), name="js")
    if css_dir.exists():
        app.mount("/css", StaticFiles(directory=str(css_dir)), name="css")

    @app.get("/", response_class=HTMLResponse)
    async def index() -> HTMLResponse:
        html_path = _WEB_DIR / "index.html"
        if html_path.exists():
            return HTMLResponse(html_path.read_text(encoding="utf-8"))
        return HTMLResponse("<h1>dashboard html not found</h1>")

    # 健康检查端点
    @app.get("/health")
    async def health_dash() -> dict[str, Any]:
        return {
            "status": "ok",
            "time": datetime.now().isoformat(),
            "feishu_connected": getattr(app.state, "feishu_connected", False),
        }

    return app
