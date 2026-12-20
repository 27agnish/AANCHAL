"""Standardized API responses and safe exception handlers."""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError, SQLAlchemyError

from app.core.i18n import resolve_request_lang, translate

logger = logging.getLogger("aanchal.api")
_CREDENTIAL_URI_RE = re.compile(r"://([^:/@\s]+):([^@/\s]+)@")


def _sanitize_exception_text(exc: BaseException) -> str:
    return _CREDENTIAL_URI_RE.sub(r"://\1:***@", str(exc))


class ApiError(Exception):
    """Domain error mapped to standardized error JSON envelope."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}


def utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def success_response(
    data: Any = None,
    *,
    status_code: int = 200,
    extra_meta: dict[str, Any] | None = None,
) -> JSONResponse:
    meta: dict[str, Any] = {"timestamp": utc_iso()}
    if extra_meta:
        meta.update(extra_meta)
    return JSONResponse(
        status_code=status_code,
        content={
            "success": True,
            "data": data if data is not None else {},
            "meta": meta,
        },
    )


def error_response(
    status_code: int,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
    *,
    lang: str = "en",
) -> JSONResponse:
    localized = translate(code, lang) if code in {"UNAUTHENTICATED", "INVALID_SESSION", "VALIDATION_ERROR", "DATABASE_UNAVAILABLE"} else message
    return JSONResponse(
        status_code=status_code,
        content={
            "success": False,
            "error": {
                "code": code,
                "message": message,
                "localizedMessage": localized,
                "languageCode": lang,
                "details": details or {},
            },
        },
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach safe exception handlers that never leak raw DB or stack details."""

    @app.exception_handler(ApiError)
    async def handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
        lang = resolve_request_lang(request)
        return error_response(exc.status_code, exc.code, exc.message, exc.details, lang=lang)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        lang = resolve_request_lang(request)
        details: dict[str, str] = {}
        for err in exc.errors():
            loc = [str(p) for p in err.get("loc", []) if p not in ("body", "query", "path")]
            key = ".".join(loc) if loc else "request"
            msg = err.get("msg", "Invalid input")
            if msg.startswith("Value error, "):
                msg = msg[len("Value error, ") :]
            details[key] = msg
        first = next(iter(details.values()), "Validation failed.")
        return error_response(422, "VALIDATION_ERROR", first, details, lang=lang)

    @app.exception_handler(HTTPException)
    async def handle_http_exception(request: Request, exc: HTTPException) -> JSONResponse:
        lang = resolve_request_lang(request)
        return error_response(exc.status_code, "HTTP_ERROR", str(exc.detail), lang=lang)

    @app.exception_handler(SQLAlchemyError)
    async def handle_db_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        lang = resolve_request_lang(request)
        logger.error("Database error encountered (%s): %s", type(exc).__name__, _sanitize_exception_text(exc))
        if isinstance(exc, (OperationalError, InterfaceError)):
            return error_response(
                503,
                "DATABASE_UNAVAILABLE",
                "Database service is currently unavailable. Verify database connectivity and schema setup.",
                lang=lang,
            )
        return error_response(
            500,
            "DATABASE_ERROR",
            "A database error occurred while processing your request.",
            lang=lang,
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        lang = resolve_request_lang(request)
        logger.exception("Unhandled server error (%s): %s", type(exc).__name__, _sanitize_exception_text(exc))
        return error_response(
            500,
            "INTERNAL_SERVER_ERROR",
            "An unexpected error occurred. Please try again later.",
            lang=lang,
        )
