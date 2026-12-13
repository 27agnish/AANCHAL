"""Pydantic v2 schemas for Authentication endpoints."""

from __future__ import annotations

import re
from pydantic import BaseModel, Field, field_validator

MOBILE_REGEX = re.compile(r"^[6-9]\d{9}$")
EMAIL_REGEX = re.compile(r"^[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+$")


def normalize_mobile(raw: str) -> str:
    cleaned = re.sub(r"[\s\-()]+", "", raw.strip())
    if cleaned.startswith("+91"):
        cleaned = cleaned[3:]
    elif cleaned.startswith("91") and len(cleaned) == 12:
        cleaned = cleaned[2:]
    elif cleaned.startswith("0") and len(cleaned) == 11:
        cleaned = cleaned[1:]
    if not MOBILE_REGEX.match(cleaned):
        raise ValueError("Enter a valid 10-digit Indian mobile number.")
    return cleaned


def normalize_email(raw: str | None) -> str | None:
    if raw is None:
        return None
    trimmed = raw.strip().lower()
    if not trimmed:
        return None
    if len(trimmed) > 254 or not EMAIL_REGEX.match(trimmed):
        raise ValueError("Enter a valid email address.")
    return trimmed


class RegisterRequest(BaseModel):
    fullName: str = Field(..., min_length=2, max_length=100)
    mobileNumber: str
    email: str | None = None
    password: str = Field(..., min_length=8, max_length=128)
    confirmPassword: str
    role: str = Field(default="MOTHER")
    villageOrLocation: str = Field(..., min_length=2, max_length=120)
    inviteCode: str | None = None

    @field_validator("mobileNumber")
    @classmethod
    def _v_mobile(cls, v: str) -> str:
        return normalize_mobile(v)

    @field_validator("email")
    @classmethod
    def _v_email(cls, v: str | None) -> str | None:
        return normalize_email(v)

    @field_validator("password")
    @classmethod
    def _v_pw(cls, v: str) -> str:
        if not (re.search(r"[A-Z]", v) and re.search(r"[a-z]", v) and re.search(r"\d", v)):
            raise ValueError("Password must include uppercase, lowercase, and a digit.")
        return v

    @field_validator("role")
    @classmethod
    def _v_role(cls, v: str) -> str:
        upper = v.strip().upper()
        if upper not in {"MOTHER", "ASHA", "DOCTOR", "ADMIN"}:
            raise ValueError("Role must be MOTHER, ASHA, DOCTOR, or ADMIN.")
        return upper


class LoginRequest(BaseModel):
    identifier: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=1, max_length=128)
    rememberMe: bool = False


class ForgotPasswordRequest(BaseModel):
    identifier: str = Field(..., min_length=3, max_length=254)


class ResetPasswordRequest(BaseModel):
    identifier: str = Field(..., min_length=3, max_length=254)
    otp: str = Field(..., min_length=4, max_length=12)
    newPassword: str = Field(..., min_length=8, max_length=128)
    confirmPassword: str

    @field_validator("newPassword")
    @classmethod
    def _v_new_pw(cls, v: str) -> str:
        if not (re.search(r"[A-Z]", v) and re.search(r"[a-z]", v) and re.search(r"\d", v)):
            raise ValueError("Password must include uppercase, lowercase, and a digit.")
        return v


class AdminUserUpdateRequest(BaseModel):
    isActive: bool | None = None
    role: str | None = None
    assignedAshaId: str | None = Field(default=None, max_length=36)

    @field_validator("role")
    @classmethod
    def _v_role(cls, v: str | None) -> str | None:
        if v is None:
            return None
        upper = v.strip().upper()
        if upper not in {"MOTHER", "ASHA", "DOCTOR", "ADMIN"}:
            raise ValueError("Role must be MOTHER, ASHA, DOCTOR, or ADMIN.")
        return upper


class UserOut(BaseModel):
    id: str
    fullName: str
    mobileNumber: str
    email: str | None = None
    role: str
    villageOrLocation: str
    assignedAshaId: str | None = None
    isActive: bool
    createdAt: str
    updatedAt: str
