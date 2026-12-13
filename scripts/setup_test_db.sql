CREATE ROLE chirp_test LOGIN PASSWORD :'test_password';

CREATE DATABASE test_chirp;

COMMENT ON DATABASE test_chirp
IS 'campus_chirp_disposable_test_v1';

\connect test_chirp

\i /docker-entrypoint-initdb.d/001-schema.sql

GRANT CONNECT ON DATABASE test_chirp TO chirp_test;
GRANT USAGE ON SCHEMA public TO chirp_test;

GRANT SELECT, INSERT, UPDATE, DELETE, TRUNCATE
ON users, tweets, credentials, vocabulary
TO chirp_test;

GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA public
TO chirp_test;
