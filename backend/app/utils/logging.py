"""PII-safe logging helpers (never log raw mobile numbers, emails, or tokens)."""

from __future__ import annotations

import logging


def get_logger(name: str = "aanchal") -> logging.Logger:
    return logging.getLogger(name)


def mask_phone(phone: str | None) -> str:
    if not phone:
        return "***"
    digits = "".join(ch for ch in phone if ch.isdigit())
    if len(digits) < 4:
        return "***"
    return f"******{digits[-4:]}"


def mask_identifier(value: str | None) -> str:
    if not value:
        return "***"
    if "@" in value:
        local, _, domain = value.partition("@")
        prefix = local[:2] if len(local) >= 2 else "*"
        return f"{prefix}***@{domain}"
    return mask_phone(value)
