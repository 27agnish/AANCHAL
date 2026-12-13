"""Idempotent development seed data for Aanchal Healthcare & Facilities."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import (
    AncCheckup,
    BedType,
    DoctorCareInstruction,
    FacilityType,
    HealthcareFacility,
    Hospital,
    HospitalBed,
    Mother,
    Newborn,
    PregnancyRecord,
    PregnancyStatus,
    Referral,
    ReferralStatus,
    RiskLevel,
    User,
    UserRole,
    VaccinationRecord,
    VaccinationStatus,
)


def seed_development_data(db: Session) -> dict[str, int]:
    """Populate realistic sample users, facilities, hospitals, beds, and mothers idempotently."""
    counts = {"users": 0, "facilities": 0, "hospitals": 0, "beds": 0, "mothers": 0}

    # 1. Users (aligned with demo roles)
    demo_users = [
        ("usr-mother-priya", "Priya Devi", "9876543210", "priya.mother@aanchal.local", "Mother@123", UserRole.MOTHER.value, "Rampur, Sadar Block", None),
        ("usr-asha-meera", "Meera Devi", "9876543211", "meera.asha@aanchal.local", "Asha@1234", UserRole.ASHA.value, "Rampur, Sadar Block", None),
        ("usr-doc-ananya", "Dr. Ananya Verma", "9876543212", "dr.ananya@aanchal.local", "Doctor@123", UserRole.DOCTOR.value, "Rampur PHC", None),
        ("usr-admin-sadar", "Ramesh Verma", "9876543213", "admin.sadar@aanchal.local", "Admin@1234", UserRole.ADMIN.value, "Sadar District", None),
    ]
    for uid, name, mobile, email, pw, role, loc, asha_id in demo_users:
        if db.get(User, uid) is None:
            existing_mobile = db.execute(select(User).where(User.mobile_number == mobile)).scalar_one_or_none()
            if existing_mobile is None:
                db.add(
                    User(
                        id=uid,
                        full_name=name,
                        mobile_number=mobile,
                        email=email,
                        password_hash=hash_password(pw),
                        role=role,
                        village_or_location=loc,
                        assigned_asha_id=asha_id,
                    )
                )
                counts["users"] += 1
    db.flush()

    # 2. Healthcare Facilities (covering all 5 required facility types)
    facilities_spec = [
        {
            "id": "fac-rampur-phc",
            "name": "Rampur Primary Health Centre (PHC)",
            "facility_type": FacilityType.PHC.value,
            "address": "PHC Road, Rampur, Sadar Block, Lucknow",
            "village_or_city": "Rampur",
            "district": "Lucknow",
            "state": "Uttar Pradesh",
            "pincode": "226002",
            "latitude": 26.8612,
            "longitude": 80.9714,
            "contact_phone": "+91-522-2401101",
            "emergency_phone": "108",
            "services": ["ANC Checkup", "Normal Delivery", "UIP Immunization", "Hemoglobin Lab"],
            "doctors_available_count": 2,
            "is_24x7": True,
            "is_emergency_capable": True,
        },
        {
            "id": "fac-sitapur-chc",
            "name": "Sitapur Community Health Centre (CHC)",
            "facility_type": FacilityType.CHC.value,
            "address": "Main Highway, Sitapur Gram Panchayat, Lucknow",
            "village_or_city": "Sitapur",
            "district": "Lucknow",
            "state": "Uttar Pradesh",
            "pincode": "226004",
            "latitude": 26.8912,
            "longitude": 80.9104,
            "contact_phone": "+91-522-2402202",
            "emergency_phone": "108",
            "services": ["ANC Checkup", "Pediatrics", "Emergency OB Stabilization", "Ultrasound"],
            "doctors_available_count": 4,
            "is_24x7": True,
            "is_emergency_capable": True,
        },
        {
            "id": "fac-sadar-gov-hosp",
            "name": "District Women & Child Government Hospital Sadar",
            "facility_type": FacilityType.GOV_HOSPITAL.value,
            "address": "Civil Lines, Sadar, Lucknow",
            "village_or_city": "Sadar",
            "district": "Lucknow",
            "state": "Uttar Pradesh",
            "pincode": "226001",
            "latitude": 26.8240,
            "longitude": 80.9890,
            "contact_phone": "+91-522-2403303",
            "emergency_phone": "108",
            "services": ["24x7 OB-GYN", "C-Section OT", "NICU", "Blood Bank", "High-Risk Maternity"],
            "doctors_available_count": 9,
            "is_24x7": True,
            "is_emergency_capable": True,
        },
        {
            "id": "fac-avadh-private",
            "name": "Avadh Maternity & Neonatal Care Hospital",
            "facility_type": FacilityType.PRIVATE_HOSPITAL.value,
            "address": "Station Road, Sadar, Lucknow",
            "village_or_city": "Sadar",
            "district": "Lucknow",
            "state": "Uttar Pradesh",
            "pincode": "226001",
            "latitude": 26.8390,
            "longitude": 80.9310,
            "contact_phone": "+91-522-4015500",
            "emergency_phone": "+91-522-4015599",
            "services": ["OB-GYN", "NICU", "Doppler Scan", "Emergency Delivery"],
            "doctors_available_count": 5,
            "is_24x7": True,
            "is_emergency_capable": True,
        },
        {
            "id": "fac-108-trauma-hub",
            "name": "Sadar 108 Maternal Emergency Dispatch & Stabilization Unit",
            "facility_type": FacilityType.EMERGENCY.value,
            "address": "Ring Road Sector 4, Lucknow",
            "village_or_city": "Madhavpur",
            "district": "Lucknow",
            "state": "Uttar Pradesh",
            "pincode": "226003",
            "latitude": 26.8540,
            "longitude": 80.9621,
            "contact_phone": "108",
            "emergency_phone": "102",
            "services": ["108 Ambulance Hub", "Emergency Obstetric Stabilization", "Oxygen & IV Fluids"],
            "doctors_available_count": 2,
            "is_24x7": True,
            "is_emergency_capable": True,
        },
    ]

    for spec in facilities_spec:
        if db.get(HealthcareFacility, spec["id"]) is None:
            db.add(HealthcareFacility(**spec))
            counts["facilities"] += 1
    db.flush()

    # 3. Hospitals + Beds
    hospitals_spec = [
        {
            "id": "hosp-sadar-gov",
            "facility_id": "fac-sadar-gov-hosp",
            "hospital_code": "UP-LKO-SADAR-01",
            "registration_number": "GOV-MH-2026-001",
            "maternity_ward_count": 4,
            "nicu_incubator_count": 8,
            "blood_bank_units": 14,
            "ambulances_ready": 3,
            "on_duty_specialists": [
                {"name": "Dr. Kavita Rao", "specialty": "Senior OB-GYN", "unit": "OT-1"},
                {"name": "Dr. S. K. Mishra", "specialty": "Neonatologist", "unit": "NICU"},
            ],
            "admin_user_id": "usr-admin-sadar",
        },
        {
            "id": "hosp-rampur-phc",
            "facility_id": "fac-rampur-phc",
            "hospital_code": "UP-LKO-RMP-PHC",
            "registration_number": "GOV-PHC-2026-014",
            "maternity_ward_count": 2,
            "nicu_incubator_count": 1,
            "blood_bank_units": 4,
            "ambulances_ready": 2,
            "on_duty_specialists": [
                {"name": "Dr. Ananya Verma", "specialty": "Medical Officer (OB-GYN)", "unit": "ANC OPD"},
            ],
            "admin_user_id": "usr-admin-sadar",
        },
    ]
    for hspec in hospitals_spec:
        if db.get(Hospital, hspec["id"]) is None:
            db.add(Hospital(**hspec))
            counts["hospitals"] += 1
    db.flush()

    beds_spec = [
        ("bed-sadar-maternity", "hosp-sadar-gov", "Maternity General Ward", BedType.MATERNITY.value, 24, 6, 18),
        ("bed-sadar-highrisk", "hosp-sadar-gov", "High-Risk Maternity Ward", BedType.HIGH_RISK_MATERNITY.value, 10, 3, 7),
        ("bed-sadar-nicu", "hosp-sadar-gov", "NICU Bay B", BedType.NICU.value, 8, 3, 5),
        ("bed-rampur-obs", "hosp-rampur-phc", "PHC Observation Bay", BedType.OBSERVATION.value, 18, 14, 4),
    ]
    for bid, hid, ward, btype, total, avail, occ in beds_spec:
        if db.get(HospitalBed, bid) is None:
            db.add(
                HospitalBed(
                    id=bid,
                    hospital_id=hid,
                    ward_name=ward,
                    bed_type=btype,
                    total_beds=total,
                    available_beds=avail,
                    occupied_beds=occ,
                    updated_by_user_id="usr-admin-sadar",
                )
            )
            counts["beds"] += 1
    db.flush()

    # 4. Sample Mother + Pregnancy + Checkup + Referral + Care Instruction + Newborn + Vaccine
    if db.get(Mother, "mom-priya-001") is None:
        db.add(
            Mother(
                id="mom-priya-001",
                user_id="usr-mother-priya",
                care_card_id="ANC-RMP-2026-412",
                abha_id="91-1234-5678-9012",
                full_name="Priya Devi",
                age_years=28,
                mobile_number="9876543210",
                village="Rampur",
                block="Sadar Block",
                district="Lucknow",
                latitude=26.8467,
                longitude=80.9462,
                blood_group="B+",
                preferred_language="hi",
                assigned_asha_id="usr-asha-meera",
                created_by_user_id="usr-asha-meera",
                emergency_contact_name="Ramesh Kumar",
                emergency_contact_phone="9876500001",
            )
        )
        counts["mothers"] += 1
        db.flush()

        preg = PregnancyRecord(
            id="preg-priya-001",
            mother_id="mom-priya-001",
            gravida=2,
            para=1,
            lmp_date=date(2026, 5, 26),
            edd_date=date(2027, 3, 2),
            gestational_weeks=28.0,
            status=PregnancyStatus.HIGH_RISK.value,
            current_risk_level=RiskLevel.URGENT.value,
            current_risk_score=86,
        )
        db.add(preg)
        db.flush()

        checkup = AncCheckup(
            id="chk-priya-001",
            mother_id="mom-priya-001",
            pregnancy_id="preg-priya-001",
            recorded_by_user_id="usr-asha-meera",
            visited_at=datetime.now(timezone.utc) - timedelta(hours=3),
            gestational_weeks=28.0,
            systolic_bp=148.0,
            diastolic_bp=94.0,
            hemoglobin_gdl=8.6,
            weight_kg=61.5,
            danger_signs=["Severe headache", "Face or hand swelling"],
            asha_notes="Mild pedal edema and frontal headache reported during home visit.",
            ai_risk_level="URGENT",
            ai_risk_tier_color="RED",
            ai_risk_score=86,
            ai_triggered_factors=["Reported danger sign: Severe headache", "Moderately elevated blood pressure (148/94 mmHg)"],
            ai_recommended_next_step="Urgent PHC doctor evaluation required.",
            ai_source="offline-rules",
            ai_clinical_disclaimer="Automated clinical decision-support screening pending doctor review. Not a medical diagnosis.",
        )
        db.add(checkup)
        db.flush()

        ref = Referral(
            id="ref-priya-001",
            mother_id="mom-priya-001",
            checkup_id="chk-priya-001",
            referred_by_user_id="usr-asha-meera",
            assigned_doctor_id="usr-doc-ananya",
            target_facility_id="fac-rampur-phc",
            priority="URGENT",
            status=ReferralStatus.PENDING.value,
            trigger_reason="Elevated BP 148/94 mmHg, Hb 8.6 g/dL, severe headache",
            ai_risk_score=86,
            asha_notes="Advised mother to avoid salt and rest on left side pending PHC visit.",
            distance_km=4.2,
        )
        db.add(ref)
        db.flush()

        db.add(
            DoctorCareInstruction(
                id="instr-priya-001",
                referral_id="ref-priya-001",
                mother_id="mom-priya-001",
                doctor_id="usr-doc-ananya",
                instruction_text="Rest on left side, monitor BP twice daily, and visit Rampur PHC tomorrow at 10 AM.",
                follow_up_within_hours=24,
                approved_by_clinician=True,
            )
        )
        db.add(
            VaccinationRecord(
                id="vax-priya-tt2",
                mother_id="mom-priya-001",
                newborn_id=None,
                vaccine_name="TT-2 Booster",
                dose_label="Maternal Dose 2",
                due_date=date(2026, 11, 14),
                administered_at=datetime(2026, 11, 14, 10, 0, tzinfo=timezone.utc),
                status=VaccinationStatus.COMPLETED.value,
                facility_id="fac-rampur-phc",
                recorded_by_user_id="usr-asha-meera",
            )
        )
        db.add(
            Newborn(
                id="nb-priya-firstborn",
                mother_id="mom-priya-001",
                pregnancy_id=None,
                name="Aarav Kumar",
                sex="MALE",
                date_of_birth=date(2024, 8, 10),
                birth_weight_kg=3.1,
                delivery_facility_id="fac-rampur-phc",
                apgar_score=9,
            )
        )

    db.commit()
    return counts
