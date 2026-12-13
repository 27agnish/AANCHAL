-- Isolated Schema for Auth & Smart Notifications (SQLite / Postgres-compatible DDL)
-- Aligned with Debmallya's offline sync requirements (UUID PKs, created_at, updated_at)

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    full_name TEXT NOT NULL,
    mobile_number TEXT NOT NULL UNIQUE,
    email TEXT UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('MOTHER', 'ASHA', 'DOCTOR', 'ADMIN')),
    village_or_location TEXT NOT NULL,
    assigned_asha_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    token_version INTEGER NOT NULL DEFAULT 1,
    reset_token_hash TEXT,
    reset_token_expires_at TEXT,
    reset_attempts INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_users_mobile ON users(mobile_number);
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_users_village ON users(village_or_location);
CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);

CREATE TABLE IF NOT EXISTS notifications (
    id TEXT PRIMARY KEY,
    recipient_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    sender_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN (
        'PREGNANCY_CHECKUP',
        'CHILD_VACCINATION',
        'MATERNAL_CHECKUP',
        'MEDICINE_REMINDER',
        'DOCTOR_APPOINTMENT',
        'CHILD_GROWTH',
        'HEALTH_ANNOUNCEMENT',
        'ASHA_TASK'
    )),
    source TEXT NOT NULL DEFAULT 'SYSTEM' CHECK (source IN (
        'SYSTEM', 'ASHA', 'DOCTOR', 'ADMIN', 'AI_ENGINE', 'ROUTING'
    )),
    is_read INTEGER NOT NULL DEFAULT 0,
    read_at TEXT,
    scheduled_for TEXT,
    delivery_channel TEXT NOT NULL DEFAULT 'IN_APP' CHECK (delivery_channel IN (
        'IN_APP', 'SMS', 'EMAIL', 'PUSH'
    )),
    delivery_status TEXT NOT NULL DEFAULT 'DELIVERED' CHECK (delivery_status IN (
        'DELIVERED', 'MOCK_DELIVERED', 'PENDING', 'FAILED'
    )),
    delivery_provider_meta TEXT,
    dedupe_key TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(recipient_id, dedupe_key)
);

CREATE INDEX IF NOT EXISTS idx_notifications_recipient ON notifications(recipient_id);
CREATE INDEX IF NOT EXISTS idx_notifications_category ON notifications(category);
CREATE INDEX IF NOT EXISTS idx_notifications_is_read ON notifications(is_read);
CREATE INDEX IF NOT EXISTS idx_notifications_scheduled_for ON notifications(scheduled_for);
