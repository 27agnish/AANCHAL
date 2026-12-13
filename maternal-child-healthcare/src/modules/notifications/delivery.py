"""Pluggable multi-channel delivery engine with honest MockChannelProvider fallback."""

from __future__ import annotations

import logging
import smtplib
from dataclasses import dataclass, field
from email.message import EmailMessage
from typing import Any, Protocol

import httpx

from src.shared.config import get_settings

from .models import DeliveryChannel, DeliveryStatus

logger = logging.getLogger("mch.notifications.delivery")


@dataclass(frozen=True)
class DeliveryPayload:
    notification_id: str
    recipient_id: str
    recipient_name: str
    recipient_mobile: str
    recipient_email: str | None
    title: str
    message: str
    category: str
    channel: DeliveryChannel
    simulate_failure: bool = False


@dataclass(frozen=True)
class DeliveryResult:
    channel: DeliveryChannel
    status: DeliveryStatus
    provider: str
    detail: str
    metadata: dict[str, Any] = field(default_factory=dict)


class NotificationChannelProvider(Protocol):
    channel: DeliveryChannel

    def send(self, payload: DeliveryPayload) -> DeliveryResult:
        ...


class InAppChannelProvider:
    channel = DeliveryChannel.IN_APP

    def send(self, payload: DeliveryPayload) -> DeliveryResult:
        return DeliveryResult(
            channel=DeliveryChannel.IN_APP,
            status=DeliveryStatus.DELIVERED,
            provider="InAppStore",
            detail="Persisted to user notification inbox",
            metadata={"inAppDelivered": True},
        )


class MockChannelProvider:
    """Honest fallback when SMS/EMAIL/PUSH external credentials are unconfigured."""

    def __init__(self, channel: DeliveryChannel) -> None:
        self.channel = channel

    def send(self, payload: DeliveryPayload) -> DeliveryResult:
        if payload.simulate_failure:
            logger.warning(
                "[MOCK_DELIVERY_FAILED] channel=%s recipient=%s notification=%s",
                self.channel.value,
                payload.recipient_id,
                payload.notification_id,
            )
            return DeliveryResult(
                channel=self.channel,
                status=DeliveryStatus.FAILED,
                provider=f"Mock{self.channel.value.title()}Provider",
                detail=f"Simulated {self.channel.value} delivery failure",
                metadata={"mocked": True, "simulatedFailure": True},
            )

        target = (
            payload.recipient_email
            if self.channel == DeliveryChannel.EMAIL
            else payload.recipient_mobile
        )
        print(
            f"[MOCK_DELIVERY] channel={self.channel.value} to={target or payload.recipient_id} "
            f"title={payload.title!r}"
        )
        logger.info(
            "[MOCK_DELIVERY] channel=%s recipient=%s notification=%s",
            self.channel.value,
            payload.recipient_id,
            payload.notification_id,
        )
        return DeliveryResult(
            channel=self.channel,
            status=DeliveryStatus.MOCK_DELIVERED,
            provider=f"Mock{self.channel.value.title()}Provider",
            detail=f"{self.channel.value} credentials not configured; logged mock delivery",
            metadata={"mocked": True, "target": target},
        )


class TwilioSmsProvider:
    channel = DeliveryChannel.SMS

    def send(self, payload: DeliveryPayload) -> DeliveryResult:
        settings = get_settings()
        to_number = (
            payload.recipient_mobile
            if payload.recipient_mobile.startswith("+")
            else f"+91{payload.recipient_mobile}"
        )
        url = (
            f"https://api.twilio.com/2010-04-01/Accounts/"
            f"{settings.TWILIO_ACCOUNT_SID}/Messages.json"
        )
        try:
            resp = httpx.post(
                url,
                data={
                    "To": to_number,
                    "From": settings.TWILIO_FROM_NUMBER,
                    "Body": f"[{payload.category}] {payload.title}: {payload.message}",
                },
                auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN),
                timeout=8.0,
            )
            if 200 <= resp.status_code < 300:
                return DeliveryResult(
                    channel=DeliveryChannel.SMS,
                    status=DeliveryStatus.DELIVERED,
                    provider="TwilioSMS",
                    detail="SMS dispatched via Twilio",
                    metadata={"httpStatus": resp.status_code},
                )
            return DeliveryResult(
                channel=DeliveryChannel.SMS,
                status=DeliveryStatus.FAILED,
                provider="TwilioSMS",
                detail=f"Twilio returned HTTP {resp.status_code}",
                metadata={"httpStatus": resp.status_code},
            )
        except Exception as exc:
            return DeliveryResult(
                channel=DeliveryChannel.SMS,
                status=DeliveryStatus.FAILED,
                provider="TwilioSMS",
                detail=str(exc),
                metadata={"error": str(exc)},
            )


class SmtpEmailProvider:
    channel = DeliveryChannel.EMAIL

    def send(self, payload: DeliveryPayload) -> DeliveryResult:
        if not payload.recipient_email:
            return DeliveryResult(
                channel=DeliveryChannel.EMAIL,
                status=DeliveryStatus.FAILED,
                provider="SmtpEmail",
                detail="Recipient does not have an email address on file",
                metadata={"missingEmail": True},
            )
        settings = get_settings()
        msg = EmailMessage()
        msg["Subject"] = f"[Maternal & Child Care] {payload.title}"
        msg["From"] = settings.SMTP_FROM_EMAIL or settings.SMTP_USER
        msg["To"] = payload.recipient_email
        msg.set_content(payload.message)
        try:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=8) as smtp:
                smtp.starttls()
                if settings.SMTP_USER and settings.SMTP_PASSWORD:
                    smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                smtp.send_message(msg)
            return DeliveryResult(
                channel=DeliveryChannel.EMAIL,
                status=DeliveryStatus.DELIVERED,
                provider="SmtpEmail",
                detail="Email dispatched via SMTP",
                metadata={"to": payload.recipient_email},
            )
        except Exception as exc:
            return DeliveryResult(
                channel=DeliveryChannel.EMAIL,
                status=DeliveryStatus.FAILED,
                provider="SmtpEmail",
                detail=str(exc),
                metadata={"error": str(exc)},
            )


class FcmPushProvider:
    channel = DeliveryChannel.PUSH

    def send(self, payload: DeliveryPayload) -> DeliveryResult:
        settings = get_settings()
        if not settings.FCM_SERVER_KEY:
            return MockChannelProvider(DeliveryChannel.PUSH).send(payload)
        try:
            resp = httpx.post(
                "https://fcm.googleapis.com/fcm/send",
                headers={
                    "Authorization": f"key={settings.FCM_SERVER_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "to": f"/topics/user_{payload.recipient_id}",
                    "notification": {"title": payload.title, "body": payload.message},
                    "data": {
                        "notificationId": payload.notification_id,
                        "category": payload.category,
                    },
                },
                timeout=8.0,
            )
            if 200 <= resp.status_code < 300:
                return DeliveryResult(
                    channel=DeliveryChannel.PUSH,
                    status=DeliveryStatus.DELIVERED,
                    provider="FCM",
                    detail="Push notification dispatched via FCM",
                    metadata={"httpStatus": resp.status_code},
                )
            return DeliveryResult(
                channel=DeliveryChannel.PUSH,
                status=DeliveryStatus.FAILED,
                provider="FCM",
                detail=f"FCM returned HTTP {resp.status_code}",
                metadata={"httpStatus": resp.status_code},
            )
        except Exception as exc:
            return DeliveryResult(
                channel=DeliveryChannel.PUSH,
                status=DeliveryStatus.FAILED,
                provider="FCM",
                detail=str(exc),
                metadata={"error": str(exc)},
            )


class DeliveryDispatcher:
    """Resolves the configured NotificationChannelProvider and executes delivery."""

    @staticmethod
    def resolve_provider(channel: DeliveryChannel) -> NotificationChannelProvider:
        settings = get_settings()
        if channel == DeliveryChannel.IN_APP:
            return InAppChannelProvider()
        if channel == DeliveryChannel.SMS:
            if settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN and settings.TWILIO_FROM_NUMBER:
                return TwilioSmsProvider()
            return MockChannelProvider(DeliveryChannel.SMS)
        if channel == DeliveryChannel.EMAIL:
            if settings.SMTP_HOST and (settings.SMTP_FROM_EMAIL or settings.SMTP_USER):
                return SmtpEmailProvider()
            return MockChannelProvider(DeliveryChannel.EMAIL)
        if channel == DeliveryChannel.PUSH:
            if settings.FCM_SERVER_KEY:
                return FcmPushProvider()
            return MockChannelProvider(DeliveryChannel.PUSH)
        return MockChannelProvider(channel)

    @classmethod
    def dispatch(cls, payload: DeliveryPayload) -> DeliveryResult:
        if payload.simulate_failure and payload.channel != DeliveryChannel.IN_APP:
            return MockChannelProvider(payload.channel).send(payload)
        provider = cls.resolve_provider(payload.channel)
        return provider.send(payload)
