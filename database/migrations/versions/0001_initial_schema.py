"""Initial Aanchal PostgreSQL schema (all 14 core entities + sync log).

Revision ID: 0001_initial_schema
Revises: None
Create Date: 2026-12-13
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("full_name", sa.String(length=100), nullable=False),
        sa.Column("mobile_number", sa.String(length=15), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("village_or_location", sa.String(length=120), nullable=False),
        sa.Column("assigned_asha_id", sa.String(length=36), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("token_version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["assigned_asha_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("mobile_number"),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_users_mobile_number", "users", ["mobile_number"])
    op.create_index("ix_users_email", "users", ["email"])
    op.create_index("ix_users_role", "users", ["role"])
    op.create_index("ix_users_village_or_location", "users", ["village_or_location"])
    op.create_index("idx_users_role_village", "users", ["role", "village_or_location"])

    op.create_table(
        "healthcare_facilities",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("facility_type", sa.String(length=32), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("village_or_city", sa.String(length=120), nullable=False),
        sa.Column("district", sa.String(length=120), nullable=False),
        sa.Column("state", sa.String(length=80), nullable=False),
        sa.Column("pincode", sa.String(length=12), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("contact_phone", sa.String(length=24), nullable=False),
        sa.Column("emergency_phone", sa.String(length=24), nullable=True),
        sa.Column("services", sa.JSON(), nullable=False),
        sa.Column("doctors_available_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("is_24x7", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_emergency_capable", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("latitude >= -90 AND latitude <= 90", name="ck_facility_lat"),
        sa.CheckConstraint("longitude >= -180 AND longitude <= 180", name="ck_facility_lng"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_healthcare_facilities_name", "healthcare_facilities", ["name"])
    op.create_index("ix_healthcare_facilities_facility_type", "healthcare_facilities", ["facility_type"])
    op.create_index("ix_healthcare_facilities_village_or_city", "healthcare_facilities", ["village_or_city"])
    op.create_index("ix_healthcare_facilities_district", "healthcare_facilities", ["district"])
    op.create_index("idx_facility_type_active", "healthcare_facilities", ["facility_type", "is_active"])
    op.create_index("idx_facility_coords", "healthcare_facilities", ["latitude", "longitude"])

    op.create_table(
        "hospitals",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("facility_id", sa.String(length=36), nullable=False),
        sa.Column("hospital_code", sa.String(length=40), nullable=False),
        sa.Column("registration_number", sa.String(length=64), nullable=True),
        sa.Column("maternity_ward_count", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("nicu_incubator_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("blood_bank_units", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("ambulances_ready", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("on_duty_specialists", sa.JSON(), nullable=False),
        sa.Column("admin_user_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["admin_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["facility_id"], ["healthcare_facilities.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("facility_id"),
        sa.UniqueConstraint("hospital_code"),
    )
    op.create_index("ix_hospitals_hospital_code", "hospitals", ["hospital_code"])

    op.create_table(
        "hospital_beds",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("hospital_id", sa.String(length=36), nullable=False),
        sa.Column("ward_name", sa.String(length=120), nullable=False),
        sa.Column("bed_type", sa.String(length=32), nullable=False),
        sa.Column("total_beds", sa.Integer(), nullable=False),
        sa.Column("available_beds", sa.Integer(), nullable=False),
        sa.Column("occupied_beds", sa.Integer(), nullable=False),
        sa.Column("updated_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("total_beds >= 0", name="ck_beds_total_nonneg"),
        sa.CheckConstraint("available_beds >= 0", name="ck_beds_avail_nonneg"),
        sa.CheckConstraint("occupied_beds >= 0", name="ck_beds_occ_nonneg"),
        sa.CheckConstraint("available_beds + occupied_beds <= total_beds", name="ck_beds_sum_lte_total"),
        sa.ForeignKeyConstraint(["hospital_id"], ["hospitals.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["updated_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_hospital_beds_hospital_id", "hospital_beds", ["hospital_id"])
    op.create_index("ix_hospital_beds_bed_type", "hospital_beds", ["bed_type"])
    op.create_index("idx_beds_hospital_type", "hospital_beds", ["hospital_id", "bed_type"])

    op.create_table(
        "mothers",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=True),
        sa.Column("care_card_id", sa.String(length=40), nullable=False),
        sa.Column("abha_id", sa.String(length=32), nullable=True),
        sa.Column("full_name", sa.String(length=100), nullable=False),
        sa.Column("age_years", sa.Integer(), nullable=False),
        sa.Column("mobile_number", sa.String(length=15), nullable=False),
        sa.Column("village", sa.String(length=120), nullable=False),
        sa.Column("block", sa.String(length=120), nullable=True),
        sa.Column("district", sa.String(length=120), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("blood_group", sa.String(length=8), nullable=True),
        sa.Column("preferred_language", sa.String(length=16), nullable=False),
        sa.Column("assigned_asha_id", sa.String(length=36), nullable=True),
        sa.Column("created_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("emergency_contact_name", sa.String(length=100), nullable=True),
        sa.Column("emergency_contact_phone", sa.String(length=15), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("client_record_id", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("age_years >= 12 AND age_years <= 60", name="ck_mothers_age_range"),
        sa.ForeignKeyConstraint(["assigned_asha_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("care_card_id"),
        sa.UniqueConstraint("client_record_id"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index("ix_mothers_care_card_id", "mothers", ["care_card_id"])
    op.create_index("ix_mothers_abha_id", "mothers", ["abha_id"])
    op.create_index("ix_mothers_mobile_number", "mothers", ["mobile_number"])
    op.create_index("ix_mothers_village", "mothers", ["village"])
    op.create_index("ix_mothers_assigned_asha_id", "mothers", ["assigned_asha_id"])
    op.create_index("idx_mothers_village_asha", "mothers", ["village", "assigned_asha_id"])

    op.create_table(
        "pregnancy_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("mother_id", sa.String(length=36), nullable=False),
        sa.Column("gravida", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("para", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("lmp_date", sa.Date(), nullable=True),
        sa.Column("edd_date", sa.Date(), nullable=True),
        sa.Column("gestational_weeks", sa.Float(), nullable=False, server_default=sa.text("0")),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("current_risk_level", sa.String(length=16), nullable=False),
        sa.Column("current_risk_score", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("gravida >= 0", name="ck_pregnancy_gravida_nonneg"),
        sa.CheckConstraint("para >= 0", name="ck_pregnancy_para_nonneg"),
        sa.CheckConstraint("gestational_weeks >= 0 AND gestational_weeks <= 45", name="ck_pregnancy_weeks_range"),
        sa.ForeignKeyConstraint(["mother_id"], ["mothers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_pregnancy_records_mother_id", "pregnancy_records", ["mother_id"])
    op.create_index("ix_pregnancy_records_status", "pregnancy_records", ["status"])
    op.create_index("ix_pregnancy_records_current_risk_level", "pregnancy_records", ["current_risk_level"])
    op.create_index("idx_pregnancy_mother_status", "pregnancy_records", ["mother_id", "status"])

    op.create_table(
        "anc_checkups",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("mother_id", sa.String(length=36), nullable=False),
        sa.Column("pregnancy_id", sa.String(length=36), nullable=True),
        sa.Column("recorded_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("visited_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("gestational_weeks", sa.Float(), nullable=False),
        sa.Column("systolic_bp", sa.Float(), nullable=False),
        sa.Column("diastolic_bp", sa.Float(), nullable=False),
        sa.Column("hemoglobin_gdl", sa.Float(), nullable=False),
        sa.Column("weight_kg", sa.Float(), nullable=True),
        sa.Column("heart_rate_bpm", sa.Float(), nullable=True),
        sa.Column("danger_signs", sa.JSON(), nullable=False),
        sa.Column("asha_notes", sa.Text(), nullable=False),
        sa.Column("ai_risk_level", sa.String(length=16), nullable=False),
        sa.Column("ai_risk_tier_color", sa.String(length=16), nullable=False),
        sa.Column("ai_risk_score", sa.Integer(), nullable=True),
        sa.Column("ai_triggered_factors", sa.JSON(), nullable=False),
        sa.Column("ai_trend_analysis", sa.JSON(), nullable=True),
        sa.Column("ai_recommended_next_step", sa.Text(), nullable=True),
        sa.Column("ai_source", sa.String(length=32), nullable=False),
        sa.Column("ai_clinical_disclaimer", sa.Text(), nullable=True),
        sa.Column("synced_from_offline", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("gestational_weeks >= 0 AND gestational_weeks <= 45", name="ck_anc_weeks"),
        sa.CheckConstraint("systolic_bp >= 40 AND systolic_bp <= 300", name="ck_anc_sbp"),
        sa.CheckConstraint("diastolic_bp >= 20 AND diastolic_bp <= 200", name="ck_anc_dbp"),
        sa.CheckConstraint("hemoglobin_gdl >= 1.0 AND hemoglobin_gdl <= 25.0", name="ck_anc_hb"),
        sa.ForeignKeyConstraint(["mother_id"], ["mothers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["pregnancy_id"], ["pregnancy_records.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["recorded_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_anc_checkups_mother_id", "anc_checkups", ["mother_id"])
    op.create_index("ix_anc_checkups_pregnancy_id", "anc_checkups", ["pregnancy_id"])
    op.create_index("ix_anc_checkups_recorded_by_user_id", "anc_checkups", ["recorded_by_user_id"])
    op.create_index("ix_anc_checkups_visited_at", "anc_checkups", ["visited_at"])
    op.create_index("ix_anc_checkups_idempotency_key", "anc_checkups", ["idempotency_key"])
    op.create_index("idx_anc_mother_visited", "anc_checkups", ["mother_id", "visited_at"])
    op.create_index("idx_anc_risk_level", "anc_checkups", ["ai_risk_level"])

    op.create_table(
        "newborns",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("mother_id", sa.String(length=36), nullable=False),
        sa.Column("pregnancy_id", sa.String(length=36), nullable=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("sex", sa.String(length=16), nullable=False),
        sa.Column("date_of_birth", sa.Date(), nullable=False),
        sa.Column("birth_weight_kg", sa.Float(), nullable=True),
        sa.Column("delivery_facility_id", sa.String(length=36), nullable=True),
        sa.Column("apgar_score", sa.Integer(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "birth_weight_kg IS NULL OR (birth_weight_kg >= 0.4 AND birth_weight_kg <= 7.0)",
            name="ck_newborn_birth_weight",
        ),
        sa.ForeignKeyConstraint(["delivery_facility_id"], ["healthcare_facilities.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["mother_id"], ["mothers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["pregnancy_id"], ["pregnancy_records.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_newborns_mother_id", "newborns", ["mother_id"])
    op.create_index("ix_newborns_date_of_birth", "newborns", ["date_of_birth"])

    op.create_table(
        "vaccination_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("mother_id", sa.String(length=36), nullable=False),
        sa.Column("newborn_id", sa.String(length=36), nullable=True),
        sa.Column("vaccine_name", sa.String(length=100), nullable=False),
        sa.Column("dose_label", sa.String(length=64), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("administered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("facility_id", sa.String(length=36), nullable=True),
        sa.Column("recorded_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("batch_number", sa.String(length=64), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["facility_id"], ["healthcare_facilities.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["mother_id"], ["mothers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["newborn_id"], ["newborns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["recorded_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_vaccination_records_mother_id", "vaccination_records", ["mother_id"])
    op.create_index("ix_vaccination_records_newborn_id", "vaccination_records", ["newborn_id"])
    op.create_index("ix_vaccination_records_status", "vaccination_records", ["status"])
    op.create_index("idx_vax_mother_status", "vaccination_records", ["mother_id", "status"])
    op.create_index("idx_vax_due_date", "vaccination_records", ["due_date"])

    op.create_table(
        "referrals",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("mother_id", sa.String(length=36), nullable=False),
        sa.Column("checkup_id", sa.String(length=36), nullable=True),
        sa.Column("referred_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("assigned_doctor_id", sa.String(length=36), nullable=True),
        sa.Column("target_facility_id", sa.String(length=36), nullable=True),
        sa.Column("priority", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("trigger_reason", sa.Text(), nullable=False),
        sa.Column("ai_risk_score", sa.Integer(), nullable=True),
        sa.Column("ai_handoff_bullets", sa.JSON(), nullable=True),
        sa.Column("ai_formatted_brief", sa.Text(), nullable=True),
        sa.Column("ai_source", sa.String(length=32), nullable=False),
        sa.Column("ai_clinical_disclaimer", sa.Text(), nullable=True),
        sa.Column("asha_notes", sa.Text(), nullable=False),
        sa.Column("distance_km", sa.Float(), nullable=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["assigned_doctor_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["checkup_id"], ["anc_checkups.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["mother_id"], ["mothers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["referred_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["target_facility_id"], ["healthcare_facilities.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_referrals_mother_id", "referrals", ["mother_id"])
    op.create_index("ix_referrals_referred_by_user_id", "referrals", ["referred_by_user_id"])
    op.create_index("ix_referrals_assigned_doctor_id", "referrals", ["assigned_doctor_id"])
    op.create_index("ix_referrals_target_facility_id", "referrals", ["target_facility_id"])
    op.create_index("ix_referrals_status", "referrals", ["status"])
    op.create_index("ix_referrals_idempotency_key", "referrals", ["idempotency_key"])
    op.create_index("idx_referrals_status_priority", "referrals", ["status", "priority"])
    op.create_index("idx_referrals_facility_status", "referrals", ["target_facility_id", "status"])

    op.create_table(
        "doctor_care_instructions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("referral_id", sa.String(length=36), nullable=True),
        sa.Column("mother_id", sa.String(length=36), nullable=False),
        sa.Column("doctor_id", sa.String(length=36), nullable=False),
        sa.Column("instruction_text", sa.Text(), nullable=False),
        sa.Column("follow_up_within_hours", sa.Integer(), nullable=True),
        sa.Column("approved_by_clinician", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("acknowledged_by_asha_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("acknowledged_by_mother_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["doctor_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["mother_id"], ["mothers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["referral_id"], ["referrals.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_doctor_care_instructions_referral_id", "doctor_care_instructions", ["referral_id"])
    op.create_index("ix_doctor_care_instructions_mother_id", "doctor_care_instructions", ["mother_id"])
    op.create_index("ix_doctor_care_instructions_doctor_id", "doctor_care_instructions", ["doctor_id"])
    op.create_index("idx_care_instr_mother_created", "doctor_care_instructions", ["mother_id", "created_at"])

    op.create_table(
        "appointment_bookings",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("booking_token", sa.String(length=32), nullable=False),
        sa.Column("mother_id", sa.String(length=36), nullable=False),
        sa.Column("facility_id", sa.String(length=36), nullable=False),
        sa.Column("doctor_id", sa.String(length=36), nullable=True),
        sa.Column("booked_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("time_slot_label", sa.String(length=40), nullable=False),
        sa.Column("reason", sa.String(length=240), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["booked_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["doctor_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["facility_id"], ["healthcare_facilities.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["mother_id"], ["mothers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("booking_token"),
    )
    op.create_index("ix_appointment_bookings_booking_token", "appointment_bookings", ["booking_token"])
    op.create_index("ix_appointment_bookings_mother_id", "appointment_bookings", ["mother_id"])
    op.create_index("ix_appointment_bookings_facility_id", "appointment_bookings", ["facility_id"])
    op.create_index("ix_appointment_bookings_doctor_id", "appointment_bookings", ["doctor_id"])
    op.create_index("ix_appointment_bookings_scheduled_at", "appointment_bookings", ["scheduled_at"])
    op.create_index("ix_appointment_bookings_status", "appointment_bookings", ["status"])
    op.create_index("idx_bookings_facility_scheduled", "appointment_bookings", ["facility_id", "scheduled_at"])
    op.create_index("idx_bookings_mother_status", "appointment_bookings", ["mother_id", "status"])

    op.create_table(
        "sos_requests",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("mother_id", sa.String(length=36), nullable=True),
        sa.Column("triggered_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("facility_id", sa.String(length=36), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("emergency_type", sa.String(length=64), nullable=False),
        sa.Column("symptoms", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=28), nullable=False),
        sa.Column("ambulance_dispatched", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("dispatch_reference", sa.String(length=64), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("acknowledged_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["acknowledged_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["facility_id"], ["healthcare_facilities.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["mother_id"], ["mothers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["triggered_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sos_requests_mother_id", "sos_requests", ["mother_id"])
    op.create_index("ix_sos_requests_triggered_by_user_id", "sos_requests", ["triggered_by_user_id"])
    op.create_index("ix_sos_requests_facility_id", "sos_requests", ["facility_id"])
    op.create_index("ix_sos_requests_status", "sos_requests", ["status"])
    op.create_index("idx_sos_status_created", "sos_requests", ["status", "created_at"])

    op.create_table(
        "notifications",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("recipient_id", sa.String(length=36), nullable=False),
        sa.Column("sender_id", sa.String(length=36), nullable=True),
        sa.Column("title", sa.String(length=140), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("source", sa.String(length=24), nullable=False),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivery_channel", sa.String(length=16), nullable=False),
        sa.Column("delivery_status", sa.String(length=24), nullable=False),
        sa.Column("delivery_provider_meta", sa.JSON(), nullable=True),
        sa.Column("dedupe_key", sa.String(length=160), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["recipient_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["sender_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("recipient_id", "dedupe_key", name="uq_notifications_recipient_dedupe"),
    )
    op.create_index("ix_notifications_recipient_id", "notifications", ["recipient_id"])
    op.create_index("ix_notifications_category", "notifications", ["category"])
    op.create_index("ix_notifications_is_read", "notifications", ["is_read"])
    op.create_index("ix_notifications_scheduled_for", "notifications", ["scheduled_for"])
    op.create_index("idx_notifications_recipient_read", "notifications", ["recipient_id", "is_read"])

    op.create_table(
        "sync_idempotency_logs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("client_mutation_id", sa.String(length=128), nullable=False),
        sa.Column("entity_type", sa.String(length=48), nullable=False),
        sa.Column("entity_id", sa.String(length=36), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("response_snapshot", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "client_mutation_id", name="uq_sync_user_mutation"),
    )
    op.create_index("ix_sync_idempotency_logs_user_id", "sync_idempotency_logs", ["user_id"])
    op.create_index(
        "ix_sync_idempotency_logs_client_mutation_id",
        "sync_idempotency_logs",
        ["client_mutation_id"],
    )


def downgrade() -> None:
    op.drop_table("sync_idempotency_logs")
    op.drop_table("notifications")
    op.drop_table("sos_requests")
    op.drop_table("appointment_bookings")
    op.drop_table("doctor_care_instructions")
    op.drop_table("referrals")
    op.drop_table("vaccination_records")
    op.drop_table("newborns")
    op.drop_table("anc_checkups")
    op.drop_table("pregnancy_records")
    op.drop_table("mothers")
    op.drop_table("hospital_beds")
    op.drop_table("hospitals")
    op.drop_table("healthcare_facilities")
    op.drop_table("users")
