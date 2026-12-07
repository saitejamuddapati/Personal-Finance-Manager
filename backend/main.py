"""
AI Personal Finance Manager - FastAPI Application Entry Point
"""

import os
import sys
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

load_dotenv(PROJECT_ROOT / ".env")

from config.config import get_config
from database.db_manager import get_db_manager
from backend.security import SecurityHeadersMiddleware, RateLimitMiddleware
from backend.routers import (
    auth,
    transactions,
    analytics,
    budgets,
    subscriptions,
    anomalies,
    goals,
    ai,
)
from backend.routers.accounts_webhooks import accounts_router, webhooks_router
from utils.logger import get_logger

logger = get_logger(__name__)


def create_app(rate_limit_enabled: Optional[bool] = None) -> FastAPI:
    cfg = get_config()
    cfg.ensure_directories()

    # Initialize database & run safe migrations on startup
    get_db_manager(cfg.get_database_path())

    app = FastAPI(
        title=cfg.app.name,
        version=cfg.app.version,
        description="Multi-tenant AI Personal Finance Manager API with Groq AI, ML Analytics, and Bank/UPI Webhook Security.",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
    )

    # Strict CORS allowlist (never '*' with credentials)
    cors_origins = list(cfg.api.cors_origins)
    for env_key, is_host in (("FRONTEND_ORIGIN", False), ("VERCEL_URL", True), ("VERCEL_PROJECT_PRODUCTION_URL", True)):
        val = os.environ.get(env_key)
        if val:
            origin = f"https://{val}" if is_host and not val.startswith("http") else val
            if origin not in cors_origins:
                cors_origins.append(origin)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Signature", "X-Timestamp"],
    )

    rl_on = cfg.security.rate_limit.get("enabled", True) if rate_limit_enabled is None else rate_limit_enabled
    app.add_middleware(RateLimitMiddleware, enabled=rl_on)
    app.add_middleware(SecurityHeadersMiddleware)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.error(f"Unhandled error on {request.method} {request.url.path}: {exc}")
        return JSONResponse(
            status_code=500,
            content={"detail": "An internal server error occurred. Please try again later."},
        )

    @app.get("/api/v1/health", tags=["System"])
    def health_check():
        return {
            "status": "ok",
            "service": cfg.app.name,
            "version": cfg.app.version,
            "groq_configured": bool(os.environ.get("GROQ_API_KEY")),
        }

    app.include_router(auth.router)
    app.include_router(transactions.router)
    app.include_router(analytics.router)
    app.include_router(budgets.router)
    app.include_router(subscriptions.router)
    app.include_router(anomalies.router)
    app.include_router(goals.router)
    app.include_router(accounts_router)
    app.include_router(webhooks_router)
    app.include_router(ai.router)

    dist_dir = PROJECT_ROOT / "frontend" / "dist"
    if dist_dir.exists():
        assets_dir = dist_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str):
            if full_path == "api" or full_path.startswith("api/"):
                return JSONResponse(status_code=404, content={"detail": "API endpoint not found"})
            candidate = (dist_dir / full_path).resolve()
            if full_path and candidate.is_file() and str(candidate).startswith(str(dist_dir.resolve())):
                return FileResponse(str(candidate))
            return FileResponse(str(dist_dir / "index.html"))

    return app


app = create_app()
