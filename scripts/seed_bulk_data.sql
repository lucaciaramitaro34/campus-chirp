\set ON_ERROR_STOP on

BEGIN;

DO $$
BEGIN
    IF current_database() <> 'chirp_bulk'
       OR current_user <> 'chirp_bulk' THEN
        RAISE EXCEPTION
            'Bulk loader requires an isolated chirp_bulk database';
    END IF;

    IF EXISTS (SELECT 1 FROM users)
       OR EXISTS (SELECT 1 FROM tweets) THEN
        RAISE EXCEPTION
            'Bulk loader requires empty users and tweets tables';
    END IF;
END
$$;

INSERT INTO users (
    id_users, screen_name, name, created_at, updated_at
)
SELECT
    i,
    'user_' || i,
    'Synthetic User ' || i,
    CURRENT_TIMESTAMP,
    CURRENT_TIMESTAMP
FROM generate_series(1, 1000000) AS i;

INSERT INTO tweets (
    id_tweets, id_users, created_at, text
)
SELECT
    i,
    i,
    TIMESTAMPTZ '2021-01-01 00:00:00+00'
        + i * INTERVAL '1 second',
    'Synthetic campus message about ' ||
    CASE i % 5
        WHEN 0 THEN 'baseball'
        WHEN 1 THEN 'science'
        WHEN 2 THEN 'programming'
        WHEN 3 THEN 'college'
        ELSE 'databases'
    END
FROM generate_series(1, 1000000) AS i;

ANALYZE users;
ANALYZE tweets;

COMMIT;

SELECT COUNT(*) AS user_count FROM users;
SELECT COUNT(*) AS tweet_count FROM tweets;
