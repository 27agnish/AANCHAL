BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0001_initial_schema

CREATE TABLE users (
    id VARCHAR(36) NOT NULL, 
    full_name VARCHAR(100) NOT NULL, 
    mobile_number VARCHAR(15) NOT NULL, 
    email VARCHAR(254), 
    password_hash VARCHAR(255) NOT NULL, 
    role VARCHAR(20) NOT NULL, 
    village_or_location VARCHAR(120) NOT NULL, 
    assigned_asha_id VARCHAR(36), 
    is_active BOOLEAN DEFAULT true NOT NULL, 
    token_version INTEGER DEFAULT 1 NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(assigned_asha_id) REFERENCES users (id) ON DELETE SET NULL, 
    UNIQUE (mobile_number), 
    UNIQUE (email)
);

CREATE INDEX ix_users_mobile_number ON users (mobile_number);

CREATE INDEX ix_users_email ON users (email);

CREATE INDEX ix_users_role ON users (role);

CREATE INDEX ix_users_village_or_location ON users (village_or_location);

CREATE INDEX idx_users_role_village ON users (role, village_or_location);

CREATE TABLE healthcare_facilities (
    id VARCHAR(36) NOT NULL, 
    name VARCHAR(160) NOT NULL, 
    facility_type VARCHAR(32) NOT NULL, 
    address TEXT NOT NULL, 
    village_or_city VARCHAR(120) NOT NULL, 
    district VARCHAR(120) NOT NULL, 
    state VARCHAR(80) NOT NULL, 
    pincode VARCHAR(12), 
    latitude FLOAT NOT NULL, 
    longitude FLOAT NOT NULL, 
    contact_phone VARCHAR(24) NOT NULL, 
    emergency_phone VARCHAR(24), 
    services JSON NOT NULL, 
    doctors_available_count INTEGER DEFAULT 0 NOT NULL, 
    is_24x7 BOOLEAN DEFAULT false NOT NULL, 
    is_emergency_capable BOOLEAN DEFAULT false NOT NULL, 
    is_active BOOLEAN DEFAULT true NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_facility_lat CHECK (latitude >= -90 AND latitude <= 90), 
    CONSTRAINT ck_facility_lng CHECK (longitude >= -180 AND longitude <= 180)
);

CREATE INDEX ix_healthcare_facilities_name ON healthcare_facilities (name);

CREATE INDEX ix_healthcare_facilities_facility_type ON healthcare_facilities (facility_type);

CREATE INDEX ix_healthcare_facilities_village_or_city ON healthcare_facilities (village_or_city);

CREATE INDEX ix_healthcare_facilities_district ON healthcare_facilities (district);

CREATE INDEX idx_facility_type_active ON healthcare_facilities (facility_type, is_active);

CREATE INDEX idx_facility_coords ON healthcare_facilities (latitude, longitude);

CREATE TABLE hospitals (
    id VARCHAR(36) NOT NULL, 
    facility_id VARCHAR(36) NOT NULL, 
    hospital_code VARCHAR(40) NOT NULL, 
    registration_number VARCHAR(64), 
    maternity_ward_count INTEGER DEFAULT 1 NOT NULL, 
    nicu_incubator_count INTEGER DEFAULT 0 NOT NULL, 
    blood_bank_units INTEGER DEFAULT 0 NOT NULL, 
    ambulances_ready INTEGER DEFAULT 0 NOT NULL, 
    on_duty_specialists JSON NOT NULL, 
    admin_user_id VARCHAR(36), 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(admin_user_id) REFERENCES users (id) ON DELETE SET NULL, 
    FOREIGN KEY(facility_id) REFERENCES healthcare_facilities (id) ON DELETE CASCADE, 
    UNIQUE (facility_id), 
    UNIQUE (hospital_code)
);

CREATE INDEX ix_hospitals_hospital_code ON hospitals (hospital_code);

CREATE TABLE hospital_beds (
    id VARCHAR(36) NOT NULL, 
    hospital_id VARCHAR(36) NOT NULL, 
    ward_name VARCHAR(120) NOT NULL, 
    bed_type VARCHAR(32) NOT NULL, 
    total_beds INTEGER NOT NULL, 
    available_beds INTEGER NOT NULL, 
    occupied_beds INTEGER NOT NULL, 
    updated_by_user_id VARCHAR(36), 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_beds_total_nonneg CHECK (total_beds >= 0), 
    CONSTRAINT ck_beds_avail_nonneg CHECK (available_beds >= 0), 
    CONSTRAINT ck_beds_occ_nonneg CHECK (occupied_beds >= 0), 
    CONSTRAINT ck_beds_sum_lte_total CHECK (available_beds + occupied_beds <= total_beds), 
    FOREIGN KEY(hospital_id) REFERENCES hospitals (id) ON DELETE CASCADE, 
    FOREIGN KEY(updated_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_hospital_beds_hospital_id ON hospital_beds (hospital_id);

CREATE INDEX ix_hospital_beds_bed_type ON hospital_beds (bed_type);

CREATE INDEX idx_beds_hospital_type ON hospital_beds (hospital_id, bed_type);

CREATE TABLE mothers (
    id VARCHAR(36) NOT NULL, 
    user_id VARCHAR(36), 
    care_card_id VARCHAR(40) NOT NULL, 
    abha_id VARCHAR(32), 
    full_name VARCHAR(100) NOT NULL, 
    age_years INTEGER NOT NULL, 
    mobile_number VARCHAR(15) NOT NULL, 
    village VARCHAR(120) NOT NULL, 
    block VARCHAR(120), 
    district VARCHAR(120), 
    latitude FLOAT, 
    longitude FLOAT, 
    blood_group VARCHAR(8), 
    preferred_language VARCHAR(16) NOT NULL, 
    assigned_asha_id VARCHAR(36), 
    created_by_user_id VARCHAR(36), 
    emergency_contact_name VARCHAR(100), 
    emergency_contact_phone VARCHAR(15), 
    notes TEXT, 
    client_record_id VARCHAR(128), 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_mothers_age_range CHECK (age_years >= 12 AND age_years <= 60), 
    FOREIGN KEY(assigned_asha_id) REFERENCES users (id) ON DELETE SET NULL, 
    FOREIGN KEY(created_by_user_id) REFERENCES users (id) ON DELETE SET NULL, 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL, 
    UNIQUE (care_card_id), 
    UNIQUE (client_record_id), 
    UNIQUE (user_id)
);

CREATE INDEX ix_mothers_care_card_id ON mothers (care_card_id);

CREATE INDEX ix_mothers_abha_id ON mothers (abha_id);

CREATE INDEX ix_mothers_mobile_number ON mothers (mobile_number);

CREATE INDEX ix_mothers_village ON mothers (village);

CREATE INDEX ix_mothers_assigned_asha_id ON mothers (assigned_asha_id);

CREATE INDEX idx_mothers_village_asha ON mothers (village, assigned_asha_id);

CREATE TABLE pregnancy_records (
    id VARCHAR(36) NOT NULL, 
    mother_id VARCHAR(36) NOT NULL, 
    gravida INTEGER DEFAULT 1 NOT NULL, 
    para INTEGER DEFAULT 0 NOT NULL, 
    lmp_date DATE, 
    edd_date DATE, 
    gestational_weeks FLOAT DEFAULT 0 NOT NULL, 
    status VARCHAR(24) NOT NULL, 
    current_risk_level VARCHAR(16) NOT NULL, 
    current_risk_score INTEGER, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_pregnancy_gravida_nonneg CHECK (gravida >= 0), 
    CONSTRAINT ck_pregnancy_para_nonneg CHECK (para >= 0), 
    CONSTRAINT ck_pregnancy_weeks_range CHECK (gestational_weeks >= 0 AND gestational_weeks <= 45), 
    FOREIGN KEY(mother_id) REFERENCES mothers (id) ON DELETE CASCADE
);

CREATE INDEX ix_pregnancy_records_mother_id ON pregnancy_records (mother_id);

CREATE INDEX ix_pregnancy_records_status ON pregnancy_records (status);

CREATE INDEX ix_pregnancy_records_current_risk_level ON pregnancy_records (current_risk_level);

CREATE INDEX idx_pregnancy_mother_status ON pregnancy_records (mother_id, status);

CREATE TABLE anc_checkups (
    id VARCHAR(36) NOT NULL, 
    mother_id VARCHAR(36) NOT NULL, 
    pregnancy_id VARCHAR(36), 
    recorded_by_user_id VARCHAR(36), 
    visited_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    gestational_weeks FLOAT NOT NULL, 
    systolic_bp FLOAT NOT NULL, 
    diastolic_bp FLOAT NOT NULL, 
    hemoglobin_gdl FLOAT NOT NULL, 
    weight_kg FLOAT, 
    heart_rate_bpm FLOAT, 
    danger_signs JSON NOT NULL, 
    asha_notes TEXT NOT NULL, 
    ai_risk_level VARCHAR(16) NOT NULL, 
    ai_risk_tier_color VARCHAR(16) NOT NULL, 
    ai_risk_score INTEGER, 
    ai_triggered_factors JSON NOT NULL, 
    ai_trend_analysis JSON, 
    ai_recommended_next_step TEXT, 
    ai_source VARCHAR(32) NOT NULL, 
    ai_clinical_disclaimer TEXT, 
    synced_from_offline BOOLEAN DEFAULT false NOT NULL, 
    idempotency_key VARCHAR(128), 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_anc_weeks CHECK (gestational_weeks >= 0 AND gestational_weeks <= 45), 
    CONSTRAINT ck_anc_sbp CHECK (systolic_bp >= 40 AND systolic_bp <= 300), 
    CONSTRAINT ck_anc_dbp CHECK (diastolic_bp >= 20 AND diastolic_bp <= 200), 
    CONSTRAINT ck_anc_hb CHECK (hemoglobin_gdl >= 1.0 AND hemoglobin_gdl <= 25.0), 
    FOREIGN KEY(mother_id) REFERENCES mothers (id) ON DELETE CASCADE, 
    FOREIGN KEY(pregnancy_id) REFERENCES pregnancy_records (id) ON DELETE SET NULL, 
    FOREIGN KEY(recorded_by_user_id) REFERENCES users (id) ON DELETE SET NULL, 
    UNIQUE (idempotency_key)
);

CREATE INDEX ix_anc_checkups_mother_id ON anc_checkups (mother_id);

CREATE INDEX ix_anc_checkups_pregnancy_id ON anc_checkups (pregnancy_id);

CREATE INDEX ix_anc_checkups_recorded_by_user_id ON anc_checkups (recorded_by_user_id);

CREATE INDEX ix_anc_checkups_visited_at ON anc_checkups (visited_at);

CREATE INDEX ix_anc_checkups_idempotency_key ON anc_checkups (idempotency_key);

CREATE INDEX idx_anc_mother_visited ON anc_checkups (mother_id, visited_at);

CREATE INDEX idx_anc_risk_level ON anc_checkups (ai_risk_level);

CREATE TABLE newborns (
    id VARCHAR(36) NOT NULL, 
    mother_id VARCHAR(36) NOT NULL, 
    pregnancy_id VARCHAR(36), 
    name VARCHAR(100) NOT NULL, 
    sex VARCHAR(16) NOT NULL, 
    date_of_birth DATE NOT NULL, 
    birth_weight_kg FLOAT, 
    delivery_facility_id VARCHAR(36), 
    apgar_score INTEGER, 
    notes TEXT, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_newborn_birth_weight CHECK (birth_weight_kg IS NULL OR (birth_weight_kg >= 0.4 AND birth_weight_kg <= 7.0)), 
    FOREIGN KEY(delivery_facility_id) REFERENCES healthcare_facilities (id) ON DELETE SET NULL, 
    FOREIGN KEY(mother_id) REFERENCES mothers (id) ON DELETE CASCADE, 
    FOREIGN KEY(pregnancy_id) REFERENCES pregnancy_records (id) ON DELETE SET NULL
);

CREATE INDEX ix_newborns_mother_id ON newborns (mother_id);

CREATE INDEX ix_newborns_date_of_birth ON newborns (date_of_birth);

CREATE TABLE vaccination_records (
    id VARCHAR(36) NOT NULL, 
    mother_id VARCHAR(36) NOT NULL, 
    newborn_id VARCHAR(36), 
    vaccine_name VARCHAR(100) NOT NULL, 
    dose_label VARCHAR(64) NOT NULL, 
    due_date DATE, 
    administered_at TIMESTAMP WITH TIME ZONE, 
    status VARCHAR(20) NOT NULL, 
    facility_id VARCHAR(36), 
    recorded_by_user_id VARCHAR(36), 
    batch_number VARCHAR(64), 
    notes TEXT, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(facility_id) REFERENCES healthcare_facilities (id) ON DELETE SET NULL, 
    FOREIGN KEY(mother_id) REFERENCES mothers (id) ON DELETE CASCADE, 
    FOREIGN KEY(newborn_id) REFERENCES newborns (id) ON DELETE CASCADE, 
    FOREIGN KEY(recorded_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_vaccination_records_mother_id ON vaccination_records (mother_id);

CREATE INDEX ix_vaccination_records_newborn_id ON vaccination_records (newborn_id);

CREATE INDEX ix_vaccination_records_status ON vaccination_records (status);

CREATE INDEX idx_vax_mother_status ON vaccination_records (mother_id, status);

CREATE INDEX idx_vax_due_date ON vaccination_records (due_date);

CREATE TABLE referrals (
    id VARCHAR(36) NOT NULL, 
    mother_id VARCHAR(36) NOT NULL, 
    checkup_id VARCHAR(36), 
    referred_by_user_id VARCHAR(36), 
    assigned_doctor_id VARCHAR(36), 
    target_facility_id VARCHAR(36), 
    priority VARCHAR(16) NOT NULL, 
    status VARCHAR(24) NOT NULL, 
    trigger_reason TEXT NOT NULL, 
    ai_risk_score INTEGER, 
    ai_handoff_bullets JSON, 
    ai_formatted_brief TEXT, 
    ai_source VARCHAR(32) NOT NULL, 
    ai_clinical_disclaimer TEXT, 
    asha_notes TEXT NOT NULL, 
    distance_km FLOAT, 
    acknowledged_at TIMESTAMP WITH TIME ZONE, 
    resolved_at TIMESTAMP WITH TIME ZONE, 
    idempotency_key VARCHAR(128), 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(assigned_doctor_id) REFERENCES users (id) ON DELETE SET NULL, 
    FOREIGN KEY(checkup_id) REFERENCES anc_checkups (id) ON DELETE SET NULL, 
    FOREIGN KEY(mother_id) REFERENCES mothers (id) ON DELETE CASCADE, 
    FOREIGN KEY(referred_by_user_id) REFERENCES users (id) ON DELETE SET NULL, 
    FOREIGN KEY(target_facility_id) REFERENCES healthcare_facilities (id) ON DELETE SET NULL, 
    UNIQUE (idempotency_key)
);

CREATE INDEX ix_referrals_mother_id ON referrals (mother_id);

CREATE INDEX ix_referrals_referred_by_user_id ON referrals (referred_by_user_id);

CREATE INDEX ix_referrals_assigned_doctor_id ON referrals (assigned_doctor_id);

CREATE INDEX ix_referrals_target_facility_id ON referrals (target_facility_id);

CREATE INDEX ix_referrals_status ON referrals (status);

CREATE INDEX ix_referrals_idempotency_key ON referrals (idempotency_key);

CREATE INDEX idx_referrals_status_priority ON referrals (status, priority);

CREATE INDEX idx_referrals_facility_status ON referrals (target_facility_id, status);

CREATE TABLE doctor_care_instructions (
    id VARCHAR(36) NOT NULL, 
    referral_id VARCHAR(36), 
    mother_id VARCHAR(36) NOT NULL, 
    doctor_id VARCHAR(36) NOT NULL, 
    instruction_text TEXT NOT NULL, 
    follow_up_within_hours INTEGER, 
    approved_by_clinician BOOLEAN DEFAULT true NOT NULL, 
    acknowledged_by_asha_at TIMESTAMP WITH TIME ZONE, 
    acknowledged_by_mother_at TIMESTAMP WITH TIME ZONE, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(doctor_id) REFERENCES users (id) ON DELETE RESTRICT, 
    FOREIGN KEY(mother_id) REFERENCES mothers (id) ON DELETE CASCADE, 
    FOREIGN KEY(referral_id) REFERENCES referrals (id) ON DELETE CASCADE
);

CREATE INDEX ix_doctor_care_instructions_referral_id ON doctor_care_instructions (referral_id);

CREATE INDEX ix_doctor_care_instructions_mother_id ON doctor_care_instructions (mother_id);

CREATE INDEX ix_doctor_care_instructions_doctor_id ON doctor_care_instructions (doctor_id);

CREATE INDEX idx_care_instr_mother_created ON doctor_care_instructions (mother_id, created_at);

CREATE TABLE appointment_bookings (
    id VARCHAR(36) NOT NULL, 
    booking_token VARCHAR(32) NOT NULL, 
    mother_id VARCHAR(36) NOT NULL, 
    facility_id VARCHAR(36) NOT NULL, 
    doctor_id VARCHAR(36), 
    booked_by_user_id VARCHAR(36), 
    scheduled_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    time_slot_label VARCHAR(40) NOT NULL, 
    reason VARCHAR(240) NOT NULL, 
    status VARCHAR(24) NOT NULL, 
    notes TEXT, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(booked_by_user_id) REFERENCES users (id) ON DELETE SET NULL, 
    FOREIGN KEY(doctor_id) REFERENCES users (id) ON DELETE SET NULL, 
    FOREIGN KEY(facility_id) REFERENCES healthcare_facilities (id) ON DELETE CASCADE, 
    FOREIGN KEY(mother_id) REFERENCES mothers (id) ON DELETE CASCADE, 
    UNIQUE (booking_token)
);

CREATE INDEX ix_appointment_bookings_booking_token ON appointment_bookings (booking_token);

CREATE INDEX ix_appointment_bookings_mother_id ON appointment_bookings (mother_id);

CREATE INDEX ix_appointment_bookings_facility_id ON appointment_bookings (facility_id);

CREATE INDEX ix_appointment_bookings_doctor_id ON appointment_bookings (doctor_id);

CREATE INDEX ix_appointment_bookings_scheduled_at ON appointment_bookings (scheduled_at);

CREATE INDEX ix_appointment_bookings_status ON appointment_bookings (status);

CREATE INDEX idx_bookings_facility_scheduled ON appointment_bookings (facility_id, scheduled_at);

CREATE INDEX idx_bookings_mother_status ON appointment_bookings (mother_id, status);

CREATE TABLE sos_requests (
    id VARCHAR(36) NOT NULL, 
    mother_id VARCHAR(36), 
    triggered_by_user_id VARCHAR(36), 
    facility_id VARCHAR(36), 
    latitude FLOAT, 
    longitude FLOAT, 
    emergency_type VARCHAR(64) NOT NULL, 
    symptoms JSON NOT NULL, 
    status VARCHAR(28) NOT NULL, 
    ambulance_dispatched BOOLEAN DEFAULT false NOT NULL, 
    dispatch_reference VARCHAR(64), 
    notes TEXT, 
    acknowledged_by_user_id VARCHAR(36), 
    acknowledged_at TIMESTAMP WITH TIME ZONE, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(acknowledged_by_user_id) REFERENCES users (id) ON DELETE SET NULL, 
    FOREIGN KEY(facility_id) REFERENCES healthcare_facilities (id) ON DELETE SET NULL, 
    FOREIGN KEY(mother_id) REFERENCES mothers (id) ON DELETE SET NULL, 
    FOREIGN KEY(triggered_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_sos_requests_mother_id ON sos_requests (mother_id);

CREATE INDEX ix_sos_requests_triggered_by_user_id ON sos_requests (triggered_by_user_id);

CREATE INDEX ix_sos_requests_facility_id ON sos_requests (facility_id);

CREATE INDEX ix_sos_requests_status ON sos_requests (status);

CREATE INDEX idx_sos_status_created ON sos_requests (status, created_at);

CREATE TABLE notifications (
    id VARCHAR(36) NOT NULL, 
    recipient_id VARCHAR(36) NOT NULL, 
    sender_id VARCHAR(36), 
    title VARCHAR(140) NOT NULL, 
    message TEXT NOT NULL, 
    category VARCHAR(40) NOT NULL, 
    source VARCHAR(24) NOT NULL, 
    is_read BOOLEAN DEFAULT false NOT NULL, 
    read_at TIMESTAMP WITH TIME ZONE, 
    scheduled_for TIMESTAMP WITH TIME ZONE, 
    delivery_channel VARCHAR(16) NOT NULL, 
    delivery_status VARCHAR(24) NOT NULL, 
    delivery_provider_meta JSON, 
    dedupe_key VARCHAR(160), 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(recipient_id) REFERENCES users (id) ON DELETE CASCADE, 
    FOREIGN KEY(sender_id) REFERENCES users (id) ON DELETE SET NULL, 
    CONSTRAINT uq_notifications_recipient_dedupe UNIQUE (recipient_id, dedupe_key)
);

CREATE INDEX ix_notifications_recipient_id ON notifications (recipient_id);

CREATE INDEX ix_notifications_category ON notifications (category);

CREATE INDEX ix_notifications_is_read ON notifications (is_read);

CREATE INDEX ix_notifications_scheduled_for ON notifications (scheduled_for);

CREATE INDEX idx_notifications_recipient_read ON notifications (recipient_id, is_read);

CREATE TABLE sync_idempotency_logs (
    id VARCHAR(36) NOT NULL, 
    user_id VARCHAR(36) NOT NULL, 
    client_mutation_id VARCHAR(128) NOT NULL, 
    entity_type VARCHAR(48) NOT NULL, 
    entity_id VARCHAR(36), 
    status VARCHAR(24) NOT NULL, 
    response_snapshot JSON, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    CONSTRAINT uq_sync_user_mutation UNIQUE (user_id, client_mutation_id)
);

CREATE INDEX ix_sync_idempotency_logs_user_id ON sync_idempotency_logs (user_id);

CREATE INDEX ix_sync_idempotency_logs_client_mutation_id ON sync_idempotency_logs (client_mutation_id);

INSERT INTO alembic_version (version_num) VALUES ('0001_initial_schema') RETURNING alembic_version.version_num;

COMMIT;

