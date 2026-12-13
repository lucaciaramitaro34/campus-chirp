#!/bin/sh
set -eu

if [ -z "${APP_DB_USER:-}" ] && [ -z "${APP_DB_PASSWORD:-}" ]; then
    exit 0
fi

: "${APP_DB_USER:?Set APP_DB_USER}"
: "${APP_DB_PASSWORD:?Set APP_DB_PASSWORD}"

psql --username "$POSTGRES_USER" \
    --dbname "$POSTGRES_DB" \
    -v ON_ERROR_STOP=1 \
    -v app_user="$APP_DB_USER" \
    -v app_password="$APP_DB_PASSWORD" \
    -v db_name="$POSTGRES_DB" <<'SQL'

CREATE ROLE :"app_user" LOGIN PASSWORD :'app_password'
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION;

GRANT CONNECT ON DATABASE :"db_name" TO :"app_user";

REVOKE CREATE ON SCHEMA public FROM PUBLIC;

GRANT USAGE ON SCHEMA public TO :"app_user";

GRANT SELECT ON users, tweets, credentials, vocabulary
TO :"app_user";

GRANT INSERT ON credentials, tweets TO :"app_user";

GRANT USAGE ON SEQUENCE app_user_ids, app_tweet_ids
TO :"app_user";

SQL
