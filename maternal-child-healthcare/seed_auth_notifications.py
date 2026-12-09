"""Idempotent seed script for Auth & Smart Notifications demo data (Patia, Bhubaneswar)."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from src.modules.auth.models import UserRole
from src.modules.auth.security import hash_password
from src.modules.notifications.models import (
    CreateNotificationInput,
    DeliveryChannel,
    NotificationCategory,
    NotificationSource,
)
from src.modules.notifications.service import NotificationService
from src.shared.database import get_db, init_db, utc_now_iso

DEMO_VILLAGE = "Patia, Bhubaneswar"

DEMO_USERS = [
    {
        "fullName": "Sunita Devi",
        "mobileNumber": "9876543210",
        "email": "sunita.mother@mch.local",
        "password": "Mother@123",
        "role": UserRole.MOTHER.value,
        "villageOrLocation": DEMO_VILLAGE,
    },
    {
        "fullName": "Mamata Mohanty",
        "mobileNumber": "9876543211",
        "email": "mamata.asha@mch.local",
        "password": "Asha@1234",
        "role": UserRole.ASHA.value,
        "villageOrLocation": DEMO_VILLAGE,
    },
    {
        "fullName": "Dr. Subhashree Nayak",
        "mobileNumber": "9876543212",
        "email": "dr.nayak@mch.local",
        "password": "Doctor@123",
        "role": UserRole.DOCTOR.value,
        "villageOrLocation": DEMO_VILLAGE,
    },
    {
        "fullName": "Ramesh Panda",
        "mobileNumber": "9876543213",
        "email": "admin.patia@mch.local",
        "password": "Admin@1234",
        "role": UserRole.ADMIN.value,
        "villageOrLocation": DEMO_VILLAGE,
    },
]


def _iso_offset(*, days: int = 0, hours: int = 0) -> str:
    dt = datetime.now(timezone.utc) + timedelta(days=days, hours=hours)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def seed_auth_notifications(db_path: str | None = None) -> dict[str, int]:
    """Populate 4 demo users and 12 realistic notifications idempotently."""
    init_db(db_path)
    user_ids: dict[str, str] = {}
    users_created = 0

    with get_db(db_path) as conn:
        for spec in DEMO_USERS:
            existing = conn.execute(
                "SELECT id FROM users WHERE mobile_number = ?",
                (spec["mobileNumber"],),
            ).fetchone()
            if existing:
                user_ids[spec["role"]] = existing["id"]
                continue

            uid = str(uuid.uuid4())
            now = utc_now_iso()
            conn.execute(
                """
                INSERT INTO users (
                    id, full_name, mobile_number, email, password_hash,
                    role, village_or_location, assigned_asha_id,
                    is_active, token_version, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, NULL, 1, 1, ?, ?)
                """,
                (
                    uid,
                    spec["fullName"],
                    spec["mobileNumber"],
                    spec["email"],
                    hash_password(spec["password"]),
                    spec["role"],
                    spec["villageOrLocation"],
                    now,
                    now,
                ),
            )
            user_ids[spec["role"]] = uid
            users_created += 1

        # Link MOTHER -> ASHA worker cleanly
        conn.execute(
            "UPDATE users SET assigned_asha_id = ? WHERE id = ? AND assigned_asha_id IS NULL",
            (user_ids["ASHA"], user_ids["MOTHER"]),
        )

    mother_id = user_ids["MOTHER"]
    asha_id = user_ids["ASHA"]
    doctor_id = user_ids["DOCTOR"]
    admin_id = user_ids["ADMIN"]

    sample_notifications = [
        # 1. PREGNANCY_CHECKUP (Upcoming)
        CreateNotificationInput(
            recipientId=mother_id,
            senderId=asha_id,
            title="3rd Trimester ANC Checkup Reminder",
            message="Please visit Patia Anganwadi Center for blood pressure, hemoglobin, and weight check.",
            category=NotificationCategory.PREGNANCY_CHECKUP,
            source=NotificationSource.ASHA,
            scheduledFor=_iso_offset(days=2),
            channel=DeliveryChannel.IN_APP,
            dedupeKey="seed-anc-visit-3-mother",
        ),
        # 2. CHILD_VACCINATION (Upcoming)
        CreateNotificationInput(
            recipientId=mother_id,
            senderId=asha_id,
            title="Pentavalent-2 & OPV-2 Vaccination Due",
            message="Bring your baby's MCP card to Patia PHC between 9:30 AM and 1:00 PM.",
            category=NotificationCategory.CHILD_VACCINATION,
            source=NotificationSource.ASHA,
            scheduledFor=_iso_offset(days=4),
            channel=DeliveryChannel.SMS,
            dedupeKey="seed-vax-penta2-mother",
        ),
        # 3. MATERNAL_CHECKUP (AI_ENGINE History Unread)
        CreateNotificationInput(
            recipientId=mother_id,
            senderId=None,
            title="High Blood Pressure Follow-up Recommended",
            message="Recent screening indicates elevated BP (142/92). Schedule a maternal checkup within 24 hours.",
            category=NotificationCategory.MATERNAL_CHECKUP,
            source=NotificationSource.AI_ENGINE,
            scheduledFor=_iso_offset(hours=-3),
            channel=DeliveryChannel.IN_APP,
            dedupeKey="seed-ai-high-bp-mother",
        ),
        # 4. MEDICINE_REMINDER (Upcoming)
        CreateNotificationInput(
            recipientId=mother_id,
            senderId=doctor_id,
            title="Evening Iron & Folic Acid (IFA) Tablet",
            message="Take 1 IFA tablet after dinner with lemon water or vitamin C food for better absorption.",
            category=NotificationCategory.MEDICINE_REMINDER,
            source=NotificationSource.DOCTOR,
            scheduledFor=_iso_offset(hours=6),
            channel=DeliveryChannel.IN_APP,
            dedupeKey="seed-ifa-tablet-mother",
        ),
        # 5. DOCTOR_APPOINTMENT (Upcoming)
        CreateNotificationInput(
            recipientId=mother_id,
            senderId=doctor_id,
            title="Doctor Consultation — Dr. Subhashree Nayak",
            message="Confirmed outpatient slot at Capital Hospital Outreach Clinic, Patia (Room 4).",
            category=NotificationCategory.DOCTOR_APPOINTMENT,
            source=NotificationSource.DOCTOR,
            scheduledFor=_iso_offset(days=5),
            channel=DeliveryChannel.EMAIL,
            dedupeKey="seed-doc-appt-mother",
        ),
        # 6. CHILD_GROWTH (History - will mark read)
        CreateNotificationInput(
            recipientId=mother_id,
            senderId=asha_id,
            title="Monthly Child Weight & MUAC Recorded",
            message="Child weight is 6.8 kg (healthy green growth curve). Keep continuing exclusive breastfeeding.",
            category=NotificationCategory.CHILD_GROWTH,
            source=NotificationSource.ASHA,
            scheduledFor=_iso_offset(days=-5),
            channel=DeliveryChannel.IN_APP,
            dedupeKey="seed-growth-month4-mother",
        ),
        # 7. HEALTH_ANNOUNCEMENT (History)
        CreateNotificationInput(
            recipientId=mother_id,
            senderId=admin_id,
            title="Village Health & Nutrition Day (VHND) Camp",
            message="Free maternal hemoglobin testing and nutrition counseling this Friday at Patia Community Hall.",
            category=NotificationCategory.HEALTH_ANNOUNCEMENT,
            source=NotificationSource.ADMIN,
            scheduledFor=_iso_offset(days=-1),
            channel=DeliveryChannel.IN_APP,
            dedupeKey="seed-vhnd-announcement-mother",
        ),
        # 8. HEALTH_ANNOUNCEMENT for ASHA
        CreateNotificationInput(
            recipientId=asha_id,
            senderId=admin_id,
            title="Updated MCP Card Reporting Format",
            message="Please submit weekly ANC & immunization tallies to the Patia Block Health Office by Saturday 4 PM.",
            category=NotificationCategory.HEALTH_ANNOUNCEMENT,
            source=NotificationSource.ADMIN,
            scheduledFor=_iso_offset(days=1),
            channel=DeliveryChannel.IN_APP,
            dedupeKey="seed-vhnd-announcement-asha",
        ),
        # 9. ASHA_TASK (ROUTING Upcoming for ASHA)
        CreateNotificationInput(
            recipientId=asha_id,
            senderId=None,
            title="Home Visit Route Assigned: Ward 3 (4 Mothers)",
            message="Priority visit route generated for high-risk ANC follow-ups in Patia Ward 3.",
            category=NotificationCategory.ASHA_TASK,
            source=NotificationSource.ROUTING,
            scheduledFor=_iso_offset(hours=12),
            channel=DeliveryChannel.PUSH,
            dedupeKey="seed-asha-route-ward3",
        ),
        # 10. ASHA_TASK (History Read for ASHA)
        CreateNotificationInput(
            recipientId=asha_id,
            senderId=admin_id,
            title="ORS & Zinc Kit Stock Replenished",
            message="Collect 30 pediatric ORS packets from Patia Sub-Center cold chain point.",
            category=NotificationCategory.ASHA_TASK,
            source=NotificationSource.ADMIN,
            scheduledFor=_iso_offset(days=-3),
            channel=DeliveryChannel.IN_APP,
            dedupeKey="seed-asha-ors-stock",
        ),
        # 11. DOCTOR_APPOINTMENT for Doctor
        CreateNotificationInput(
            recipientId=doctor_id,
            senderId=None,
            title="High-Risk Referral Review: Sunita Devi",
            message="AI risk flag raised for elevated BP in Patia Ward 3. Review ANC chart before tomorrow's clinic.",
            category=NotificationCategory.DOCTOR_APPOINTMENT,
            source=NotificationSource.AI_ENGINE,
            scheduledFor=_iso_offset(days=1),
            channel=DeliveryChannel.IN_APP,
            dedupeKey="seed-doc-referral-sunita",
        ),
        # 12. HEALTH_ANNOUNCEMENT for Admin
        CreateNotificationInput(
            recipientId=admin_id,
            senderId=None,
            title="Monthly Patia Block Immunization Audit Ready",
            message="94% Pentavalent coverage achieved across Patia clusters. 2 overdue follow-ups assigned to ASHA.",
            category=NotificationCategory.HEALTH_ANNOUNCEMENT,
            source=NotificationSource.SYSTEM,
            scheduledFor=_iso_offset(days=-2),
            channel=DeliveryChannel.IN_APP,
            dedupeKey="seed-admin-audit-summary",
        ),
    ]

    bulk = NotificationService.create_bulk_notifications(sample_notifications)

    # Mark two historical seed records as read for realistic read/unread mix
    for key, uid in [
        ("seed-growth-month4-mother", mother_id),
        ("seed-asha-ors-stock", asha_id),
    ]:
        with get_db(db_path) as conn:
            row = conn.execute(
                "SELECT id, is_read FROM notifications WHERE recipient_id = ? AND dedupe_key = ?",
                (uid, key),
            ).fetchone()
            if row and not bool(row["is_read"]):
                NotificationService.mark_as_read(row["id"], uid)

    return {
        "usersCreated": users_created,
        "notificationsCreated": bulk["createdCount"],
        "notificationsDeduplicated": bulk["deduplicatedCount"],
    }


if __name__ == "__main__":
    summary = seed_auth_notifications()
    print(f"Seed complete: {summary}")
