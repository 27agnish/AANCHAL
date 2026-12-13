"""Comprehensive verification tests for Smart Notifications module and seed script."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from seed_auth_notifications import seed_auth_notifications
from src.modules.notifications.models import (
    CreateNotificationInput,
    DeliveryChannel,
    NotificationCategory,
    NotificationSource,
)
from src.modules.notifications.service import NotificationService


def _iso_delta(*, days: int = 0, hours: int = 0) -> str:
    return (
        (datetime.now(timezone.utc) + timedelta(days=days, hours=hours))
        .strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3]
        + "Z"
    )


def _create_user(client: TestClient, *, name: str, mobile: str, role: str, village: str = "Patia, Bhubaneswar", invite: str | None = None):
    res = client.post(
        "/api/auth/register",
        json={
            "fullName": name,
            "mobileNumber": mobile,
            "email": f"{mobile}@mch.local",
            "password": "StrongPass1",
            "confirmPassword": "StrongPass1",
            "role": role,
            "villageOrLocation": village,
            "inviteCode": invite,
        },
    )
    assert res.status_code == 201
    data = res.json()["data"]
    return data["user"], data["accessToken"]


def test_notification_rbac_creation_dedupe_filtering_read_delete(client: TestClient):
    mother, mother_token = _create_user(client, name="Sunita Mother", mobile="9876543210", role="MOTHER")
    other_mother, other_token = _create_user(
        client, name="Rani Mother", mobile="9876543219", role="MOTHER", village="Cuttack"
    )
    asha, asha_token = _create_user(client, name="Mamata ASHA", mobile="9876543211", role="ASHA")
    doctor, doctor_token = _create_user(client, name="Dr. Nayak", mobile="9876543212", role="DOCTOR")
    admin, admin_token = _create_user(
        client,
        name="Ramesh Admin",
        mobile="9876543213",
        role="ADMIN",
        invite="KIIT-MCH-ADMIN-2027",
    )

    # MOTHER denied creating notifications -> 403
    denied_mother = client.post(
        "/api/notifications",
        json={
            "recipientId": mother["id"],
            "title": "Self Reminder",
            "message": "Not allowed via staff create endpoint",
            "category": "MEDICINE_REMINDER",
        },
        headers={"Authorization": f"Bearer {mother_token}"},
    )
    assert denied_mother.status_code == 403

    # ASHA denied sending outside assigned village/caseload -> 403
    outside_caseload = client.post(
        "/api/notifications",
        json={
            "recipientId": other_mother["id"],
            "title": "ANC Reminder",
            "message": "Visit center tomorrow",
            "category": "PREGNANCY_CHECKUP",
        },
        headers={"Authorization": f"Bearer {asha_token}"},
    )
    assert outside_caseload.status_code == 403
    assert outside_caseload.json()["error"]["code"] == "OUTSIDE_ASHA_CASELOAD"

    # ASHA denied sending HEALTH_ANNOUNCEMENT -> 403
    asha_bcast = client.post(
        "/api/notifications",
        json={
            "recipientId": mother["id"],
            "title": "Public Announcement",
            "message": "Not allowed for ASHA",
            "category": "HEALTH_ANNOUNCEMENT",
        },
        headers={"Authorization": f"Bearer {asha_token}"},
    )
    assert asha_bcast.status_code == 403

    # ASHA creates upcoming SMS reminder with dedupeKey -> 201 + honest MOCK_DELIVERED
    create_1 = client.post(
        "/api/notifications",
        json={
            "recipientId": mother["id"],
            "title": "ANC Visit 2 Tomorrow",
            "message": "Please come at 10 AM to Patia Anganwadi.",
            "category": "PREGNANCY_CHECKUP",
            "scheduledFor": _iso_delta(days=2),
            "channel": "SMS",
            "dedupeKey": "anc-visit-2-sunita",
        },
        headers={"Authorization": f"Bearer {asha_token}"},
    )
    assert create_1.status_code == 201
    n1 = create_1.json()["data"]["notification"]
    assert create_1.json()["data"]["deduplicated"] is False
    assert n1["deliveryStatus"] == "MOCK_DELIVERED"

    # Re-sending same dedupeKey returns 200 with deduplicated=True and same notification ID
    create_dup = client.post(
        "/api/notifications",
        json={
            "recipientId": mother["id"],
            "title": "ANC Visit 2 Tomorrow",
            "message": "Please come at 10 AM to Patia Anganwadi.",
            "category": "PREGNANCY_CHECKUP",
            "scheduledFor": _iso_delta(days=2),
            "channel": "SMS",
            "dedupeKey": "anc-visit-2-sunita",
        },
        headers={"Authorization": f"Bearer {asha_token}"},
    )
    assert create_dup.status_code == 200
    assert create_dup.json()["data"]["deduplicated"] is True
    assert create_dup.json()["data"]["notification"]["id"] == n1["id"]

    # Doctor creates historical appointment notification with simulated failure
    create_doc = client.post(
        "/api/notifications",
        json={
            "recipientId": mother["id"],
            "title": "Previous Clinic Summary",
            "message": "Take iron tablet daily.",
            "category": "DOCTOR_APPOINTMENT",
            "scheduledFor": _iso_delta(days=-1),
            "channel": "EMAIL",
            "simulateFailure": True,
        },
        headers={"Authorization": f"Bearer {doctor_token}"},
    )
    assert create_doc.status_code == 201
    n2 = create_doc.json()["data"]["notification"]
    assert n2["deliveryStatus"] == "FAILED"

    # Admin broadcasts HEALTH_ANNOUNCEMENT to Patia mothers only
    bcast = client.post(
        "/api/notifications",
        json={
            "title": "Village Health Day",
            "message": "Free hemoglobin camp on Friday.",
            "category": "HEALTH_ANNOUNCEMENT",
            "broadcastTarget": {"role": "MOTHER", "villageOrLocation": "Patia"},
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert bcast.status_code == 201
    assert bcast.json()["data"]["createdCount"] == 1

    # Mother lists all -> 3 unread
    list_all = client.get("/api/notifications", headers={"Authorization": f"Bearer {mother_token}"})
    assert list_all.status_code == 200
    assert list_all.json()["data"]["unreadCount"] == 3
    assert len(list_all.json()["data"]["notifications"]) == 3

    # Filter timeline=upcoming -> 1 item (ANC Visit 2)
    upcoming = client.get(
        "/api/notifications?timeline=upcoming",
        headers={"Authorization": f"Bearer {mother_token}"},
    )
    assert len(upcoming.json()["data"]["notifications"]) == 1
    assert upcoming.json()["data"]["notifications"][0]["id"] == n1["id"]

    # Filter timeline=history -> 2 items
    history = client.get(
        "/api/notifications?timeline=history",
        headers={"Authorization": f"Bearer {mother_token}"},
    )
    assert len(history.json()["data"]["notifications"]) == 2

    # Cross-user mark read / delete denied -> 403
    assert (
        client.patch(
            f"/api/notifications/{n1['id']}/read",
            headers={"Authorization": f"Bearer {other_token}"},
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"/api/notifications/{n1['id']}",
            headers={"Authorization": f"Bearer {other_token}"},
        ).status_code
        == 403
    )

    # Single mark as read -> unreadCount drops to 2
    read_one = client.patch(
        f"/api/notifications/{n1['id']}/read",
        headers={"Authorization": f"Bearer {mother_token}"},
    )
    assert read_one.status_code == 200
    assert read_one.json()["data"]["notification"]["isRead"] is True

    # Filter status=unread -> 2 items
    unread_res = client.get(
        "/api/notifications?status=unread",
        headers={"Authorization": f"Bearer {mother_token}"},
    )
    assert len(unread_res.json()["data"]["notifications"]) == 2

    # Mark all as read -> updatedCount=2
    read_all = client.patch(
        "/api/notifications/read-all",
        headers={"Authorization": f"Bearer {mother_token}"},
    )
    assert read_all.status_code == 200
    assert read_all.json()["data"]["updatedCount"] == 2

    # Delete own notification
    del_res = client.delete(
        f"/api/notifications/{n2['id']}",
        headers={"Authorization": f"Bearer {mother_token}"},
    )
    assert del_res.status_code == 200
    assert del_res.json()["data"]["deleted"] is True

    # Admin delivery logs endpoint
    logs = client.get(
        "/api/notifications/admin/delivery-logs",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert logs.status_code == 200
    assert logs.json()["data"]["total"] >= 2


def test_cross_module_service_contract_and_idempotent_seed(client: TestClient):
    # First seed run creates 4 users and 12 notifications across all 8 categories
    res1 = seed_auth_notifications()
    assert res1["usersCreated"] == 4
    assert res1["notificationsCreated"] == 12
    assert res1["notificationsDeduplicated"] == 0

    # Second seed run is completely idempotent
    res2 = seed_auth_notifications()
    assert res2["usersCreated"] == 0
    assert res2["notificationsCreated"] == 0
    assert res2["notificationsDeduplicated"] == 12

    # Login as seeded MOTHER and verify NotificationService AI_ENGINE integration
    login = client.post(
        "/api/auth/login",
        json={"identifier": "9876543210", "password": "Mother@123"},
    )
    assert login.status_code == 200
    mother_id = login.json()["data"]["user"]["id"]

    ai_alert = NotificationService.create_notification(
        CreateNotificationInput(
            recipientId=mother_id,
            title="AI Screening: Anemia Risk Detected",
            message="Hemoglobin trend dropped below 9.5 g/dL. Book follow-up test.",
            category=NotificationCategory.MATERNAL_CHECKUP,
            source=NotificationSource.AI_ENGINE,
            channel=DeliveryChannel.IN_APP,
            dedupeKey="ai-anemia-alert-1",
        )
    )
    assert ai_alert["deduplicated"] is False
    assert ai_alert["notification"]["deliveryStatus"] == "DELIVERED"
    assert NotificationService.get_unread_count(mother_id) >= 7
