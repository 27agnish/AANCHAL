"""Pluggable OTP delivery adapter for mobile SMS and email password resets."""

from __future__ import annotations

import logging
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Protocol

import httpx

from src.shared.config import get_settings

logger = logging.getLogger("mch.auth.otp")


@dataclass(frozen=True)
class OtpDeliveryResult:
    channel: str
    status: str  # "DELIVERED" | "MOCK_DELIVERED" | "FAILED"
    detail: str


class OtpDeliveryProvider(Protocol):
    def send_otp(self, *, recipient: str, otp: str, full_name: str) -> OtpDeliveryResult:
        ...


class MockOtpProvider:
    """Safe hackathon fallback that logs [MOCK_OTP] to the server console."""

    def send_otp(self, *, recipient: str, otp: str, full_name: str) -> OtpDeliveryResult:
        print(f"[MOCK_OTP] To={recipient} ({full_name}) | OTP={otp} | Valid=10m")
        logger.info("[MOCK_OTP] Generated password reset OTP for recipient=%s", recipient)
        return OtpDeliveryResult(
            channel="MOCK_SMS",
            status="MOCK_DELIVERED",
            detail="OTP logged to server console (external SMS gateway not configured)",
        )


class TwilioOtpProvider:
    """Twilio REST SMS adapter when TWILIO_* environment variables are configured."""

    def send_otp(self, *, recipient: str, otp: str, full_name: str) -> OtpDeliveryResult:
        settings = get_settings()
        to_number = recipient if recipient.startswith("+") else f"+91{recipient}"
        url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.TWILIO_ACCOUNT_SID}/Messages.json"
        body = (
            f"Namaste {full_name}, your Maternal & Child Healthcare password reset OTP is "
            f"{otp}. Valid for {settings.OTP_EXPIRY_MINUTES} minutes. Do not share this code."
        )
        try:
            resp = httpx.post(
                url,
                data={"To": to_number, "From": settings.TWILIO_FROM_NUMBER, "Body": body},
                auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN),
                timeout=8.0,
            )
            if 200 <= resp.status_code < 300:
                return OtpDeliveryResult(channel="SMS", status="DELIVERED", detail="Sent via Twilio SMS")
            return OtpDeliveryResult(
                channel="SMS",
                status="FAILED",
                detail=f"Twilio returned HTTP {resp.status_code}",
            )
        except Exception as exc:
            return OtpDeliveryResult(channel="SMS", status="FAILED", detail=str(exc))


class SmtpOtpProvider:
    """SMTP email OTP adapter when SMTP_* environment variables are configured."""

    def send_otp(self, *, recipient: str, otp: str, full_name: str) -> OtpDeliveryResult:
        settings = get_settings()
        msg = EmailMessage()
        msg["Subject"] = "Password Reset OTP — Maternal & Child Healthcare"
        msg["From"] = settings.SMTP_FROM_EMAIL or settings.SMTP_USER
        msg["To"] = recipient
        msg.set_content(
            f"Hello {full_name},\n\n"
            f"Your 6-digit OTP to reset your password is: {otp}\n"
            f"It expires in {settings.OTP_EXPIRY_MINUTES} minutes.\n"
        )
        try:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=8) as smtp:
                smtp.starttls()
                if settings.SMTP_USER and settings.SMTP_PASSWORD:
                    smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                smtp.send_message(msg)
            return OtpDeliveryResult(channel="EMAIL", status="DELIVERED", detail="Sent via SMTP")
        except Exception as exc:
            return OtpDeliveryResult(channel="EMAIL", status="FAILED", detail=str(exc))


def dispatch_reset_otp(*, mobile_number: str, email: str | None, otp: str, full_name: str, prefer_email: bool) -> OtpDeliveryResult:
    """Route OTP to configured external provider or fall back honestly to MockOtpProvider."""
    settings = get_settings()
    if prefer_email and email and settings.SMTP_HOST and (settings.SMTP_FROM_EMAIL or settings.SMTP_USER):
        return SmtpOtpProvider().send_otp(recipient=email, otp=otp, full_name=full_name)
    if settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN and settings.TWILIO_FROM_NUMBER:
        return TwilioOtpProvider().send_otp(recipient=mobile_number, otp=otp, full_name=full_name)
    if email and settings.SMTP_HOST and (settings.SMTP_FROM_EMAIL or settings.SMTP_USER):
        return SmtpOtpProvider().send_otp(recipient=email, otp=otp, full_name=full_name)
    target = email if (prefer_email and email) else mobile_number
    return MockOtpProvider().send_otp(recipient=target, otp=otp, full_name=full_name)
