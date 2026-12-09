"""Pydantic schemas, enums, and strict rural-friendly validators for Auth & RBAC."""

from __future__ import annotations

import re
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator

MOBILE_REGEX = re.compile(r"^[6-9]\d{9}$")
FULL_NAME_REGEX = re.compile(r"^[A-Za-z.\s]{2,100}$")
EMAIL_REGEX = re.compile(r"^[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+$")
OTP_REGEX = re.compile(r"^\d{6}$")


class UserRole(str, Enum):
    MOTHER = "MOTHER"
    ASHA = "ASHA"
    DOCTOR = "DOCTOR"
    ADMIN = "ADMIN"


def normalize_indian_mobile(raw: str) -> str:
    """Normalize +91/spaces/dashes and validate 10-digit Indian mobile format."""
    if not isinstance(raw, str):
        raise ValueError("Enter a valid 10-digit Indian mobile number")
    cleaned = re.sub(r"[\s\-()]+", "", raw.strip())
    if cleaned.startswith("+91"):
        cleaned = cleaned[3:]
    elif cleaned.startswith("91") and len(cleaned) == 12:
        cleaned = cleaned[2:]
    elif cleaned.startswith("0") and len(cleaned) == 11:
        cleaned = cleaned[1:]
    if not MOBILE_REGEX.match(cleaned):
        raise ValueError("Enter a valid 10-digit Indian mobile number")
    return cleaned


def validate_full_name(raw: str) -> str:
    """Validate trimmed full name (2-100 chars, letters/spaces/dots only)."""
    if not isinstance(raw, str):
        raise ValueError("Full name must be 2 to 100 characters using letters, spaces, or dots")
    trimmed = re.sub(r"\s+", " ", raw.strip())
    if not (2 <= len(trimmed) <= 100) or not FULL_NAME_REGEX.match(trimmed) or not re.search(r"[A-Za-z]", trimmed):
        raise ValueError("Full name must be 2 to 100 characters using letters, spaces, or dots")
    return trimmed


def normalize_email(raw: str | None) -> str | None:
    """Normalize optional email to lowercase or None if blank."""
    if raw is None:
        return None
    trimmed = raw.strip().lower()
    if not trimmed:
        return None
    if len(trimmed) > 254 or not EMAIL_REGEX.match(trimmed):
        raise ValueError("Enter a valid email address (for example: name@example.com)")
    return trimmed


def validate_password_strength(raw: str) -> str:
    """Enforce >=8 chars with at least 1 uppercase, 1 lowercase, and 1 digit."""
    if not isinstance(raw, str) or len(raw) < 8:
        raise ValueError("Password must be at least 8 characters long")
    if not re.search(r"[A-Z]", raw):
        raise ValueError("Password must include at least 1 uppercase letter")
    if not re.search(r"[a-z]", raw):
        raise ValueError("Password must include at least 1 lowercase letter")
    if not re.search(r"\d", raw):
        raise ValueError("Password must include at least 1 number")
    return raw


def validate_village(raw: str) -> str:
    trimmed = re.sub(r"\s+", " ", raw.strip()) if isinstance(raw, str) else ""
    if not (2 <= len(trimmed) <= 120):
        raise ValueError("Village or location must be between 2 and 120 characters")
    return trimmed


class RegisterRequest(BaseModel):
    fullName: str
    mobileNumber: str
    email: str | None = None
    password: str
    confirmPassword: str
    role: UserRole
    villageOrLocation: str
    inviteCode: str | None = None

    @field_validator("fullName")
    @classmethod
    def _check_full_name(cls, v: str) -> str:
        return validate_full_name(v)

    @field_validator("mobileNumber")
    @classmethod
    def _check_mobile(cls, v: str) -> str:
        return normalize_indian_mobile(v)

    @field_validator("email")
    @classmethod
    def _check_email(cls, v: str | None) -> str | None:
        return normalize_email(v)

    @field_validator("password")
    @classmethod
    def _check_password(cls, v: str) -> str:
        return validate_password_strength(v)

    @field_validator("villageOrLocation")
    @classmethod
    def _check_village(cls, v: str) -> str:
        return validate_village(v)

    @field_validator("inviteCode")
    @classmethod
    def _clean_invite(cls, v: str | None) -> str | None:
        if v is None:
            return None
        stripped = v.strip()
        return stripped or None

    @model_validator(mode="after")
    def _check_confirm_password(self) -> "RegisterRequest":
        if self.password != self.confirmPassword:
            raise ValueError("Passwords do not match. Please enter the same password twice.")
        return self


class LoginRequest(BaseModel):
    identifier: str = Field(..., min_length=3)
    password: str = Field(..., min_length=1)
    rememberMe: bool = False

    @field_validator("identifier")
    @classmethod
    def _clean_identifier(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("Enter your registered mobile number or email")
        return trimmed


class ForgotPasswordRequest(BaseModel):
    mobileNumber: str | None = None
    email: str | None = None
    identifier: str | None = None

    @model_validator(mode="after")
    def _resolve_target(self) -> "ForgotPasswordRequest":
        raw = self.identifier or self.mobileNumber or self.email
        if not raw or not raw.strip():
            raise ValueError("Enter your registered mobile number or email address")
        self.identifier = raw.strip()
        return self


class ResetPasswordRequest(BaseModel):
    mobileNumber: str | None = None
    email: str | None = None
    identifier: str | None = None
    otp: str
    newPassword: str
    confirmPassword: str

    @field_validator("otp")
    @classmethod
    def _check_otp(cls, v: str) -> str:
        cleaned = v.strip()
        if not OTP_REGEX.match(cleaned):
            raise ValueError("Enter the 6-digit OTP code")
        return cleaned

    @field_validator("newPassword")
    @classmethod
    def _check_new_password(cls, v: str) -> str:
        return validate_password_strength(v)

    @model_validator(mode="after")
    def _validate_all(self) -> "ResetPasswordRequest":
        raw = self.identifier or self.mobileNumber or self.email
        if not raw or not raw.strip():
            raise ValueError("Enter your registered mobile number or email address")
        self.identifier = raw.strip()
        if self.newPassword != self.confirmPassword:
            raise ValueError("Passwords do not match. Please enter the same password twice.")
        return self


class UpdateProfileRequest(BaseModel):
    fullName: str | None = None
    email: str | None = None
    villageOrLocation: str | None = None

    @field_validator("fullName")
    @classmethod
    def _check_full_name(cls, v: str | None) -> str | None:
        return None if v is None else validate_full_name(v)

    @field_validator("email")
    @classmethod
    def _check_email(cls, v: str | None) -> str | None:
        return normalize_email(v)

    @field_validator("villageOrLocation")
    @classmethod
    def _check_village(cls, v: str | None) -> str | None:
        return None if v is None else validate_village(v)


class AdminUpdateUserRequest(BaseModel):
    role: UserRole | None = None
    isActive: bool | None = None
    villageOrLocation: str | None = None
    assignedAshaId: str | None = None

    @field_validator("villageOrLocation")
    @classmethod
    def _check_village(cls, v: str | None) -> str | None:
        return None if v is None else validate_village(v)

    @field_validator("assignedAshaId")
    @classmethod
    def _clean_asha_id(cls, v: str | None) -> str | None:
        if v is None:
            return None
        stripped = v.strip()
        return stripped or None


class UserDTO(BaseModel):
    id: str
    fullName: str
    mobileNumber: str
    email: str | None = None
    role: UserRole
    villageOrLocation: str
    assignedAshaId: str | None = None
    isActive: bool
    createdAt: str
    updatedAt: str


def user_row_to_dto(row: Any) -> dict[str, Any]:
    """Convert a SQLite user row to a strictly sanitized UserDTO dict."""
    return {
        "id": row["id"],
        "fullName": row["full_name"],
        "mobileNumber": row["mobile_number"],
        "email": row["email"],
        "role": row["role"],
        "villageOrLocation": row["village_or_location"],
        "assignedAshaId": row["assigned_asha_id"],
        "isActive": bool(row["is_active"]),
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }
