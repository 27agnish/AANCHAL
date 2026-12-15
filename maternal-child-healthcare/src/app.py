"""FastAPI entrypoint mounting ONLY the isolated Auth and Smart Notifications modules."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from src.modules.auth import auth_router
from src.modules.notifications import notifications_router
from src.shared.config import get_settings
from src.shared.database import init_db
from src.shared.responses import register_exception_handlers, success_response

FEATURES_DIR = Path(__file__).resolve().parent / "features"


def create_app() -> FastAPI:
    settings = get_settings()
    init_db(settings.DATABASE_PATH)

    app = FastAPI(
        title=settings.APP_NAME,
        version="1.0.0",
        description="Isolated Auth & RBAC and Smart Notifications modules for Maternal & Child Healthcare",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(auth_router)
    app.include_router(notifications_router)

    @app.get("/api/health")
    def health() -> JSONResponse:
        return success_response({"status": "healthy", "modules": ["auth", "notifications"]})

    if FEATURES_DIR.exists():
        app.mount("/features", StaticFiles(directory=str(FEATURES_DIR)), name="features")

        @app.get("/")
        def serve_sandbox():
            sandbox_file = FEATURES_DIR / "sandbox.html"
            if sandbox_file.exists():
                return FileResponse(str(sandbox_file))
            return success_response({"message": "Auth & Notifications API running"})

    return app


app = create_app()
