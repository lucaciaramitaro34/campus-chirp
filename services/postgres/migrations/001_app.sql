-- Lightweight, reviewable legacy migration. It never changes historical rows.
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE SEQUENCE IF NOT EXISTS app_user_ids
    START WITH -1 INCREMENT BY -1 MINVALUE -9223372036854775807 NO MAXVALUE;
CREATE TABLE IF NOT EXISTS credentials (
    account_id BIGINT PRIMARY KEY DEFAULT nextval('app_user_ids'),
    username TEXT NOT NULL,
    screen_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE UNIQUE INDEX IF NOT EXISTS credentials_username_lower_idx
    ON credentials (lower(username));
CREATE TABLE IF NOT EXISTS vocabulary (
    word TEXT PRIMARY KEY,
    frequency BIGINT NOT NULL DEFAULT 1 CHECK (frequency > 0)
);
CREATE INDEX IF NOT EXISTS vocabulary_trgm_idx
    ON vocabulary USING gin (word gin_trgm_ops);
