"""Aanchal Backend FastAPI application factory."""

from __future__ import annotations

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers, success_response
from app.database.session import check_db_connectivity, check_schema_ready
from app.routers import (
    ai_router,
    auth_router,
    beds_router,
    bookings_router,
    care_router,
    checkups_router,
    facilities_router,
    mothers_router,
    newborns_router,
    notifications_router,
    referrals_router,
    sos_router,
    sync_router,
    vaccinations_router,
)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the Aanchal Backend FastAPI application."""
    cfg = settings or get_settings()

    app = FastAPI(
        title=cfg.app_name,
        version="1.0.0",
        description=(
            "Modular FastAPI + PostgreSQL backend for Aanchal maternal & child healthcare: "
            "clinical records, ANC checkups, AI risk & referral adapters, facilities/hospitals, "
            "hospital beds, bookings, SOS, notifications, and offline batch sync."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Requested-With", "X-Aanchal-Lang", "Accept-Language"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    register_exception_handlers(app)

    @app.get("/api/health", tags=["Health"])
    def health_check():
        db_ok = check_db_connectivity()
        schema_ok = check_schema_ready() if db_ok else False
        return success_response(
            {
                "status": "ok" if (db_ok and schema_ok) else "degraded",
                "service": cfg.app_name,
                "environment": cfg.environment,
                "database": "connected" if db_ok else "unreachable",
                "schemaReady": schema_ok,
            }
        )

    app.include_router(auth_router)
    app.include_router(ai_router)
    app.include_router(notifications_router)
    app.include_router(mothers_router)
    app.include_router(checkups_router)
    app.include_router(newborns_router)
    app.include_router(vaccinations_router)
    app.include_router(referrals_router)
    app.include_router(care_router)
    app.include_router(facilities_router)
    app.include_router(bookings_router)
    app.include_router(beds_router)
    app.include_router(sos_router)
    app.include_router(sync_router)

    return app


app = create_app()
