-- READ-ONLY legacy inspection. Run as a database owner against the existing
-- PostgreSQL 13 database; do not redirect output into a migration.
SELECT version();
SELECT current_database(), current_user;
SELECT extname, extversion FROM pg_extension ORDER BY extname;

SELECT table_schema, table_name, column_name, data_type, is_nullable, column_default
FROM information_schema.columns
WHERE table_name IN ('users', 'tweets')
ORDER BY table_name, ordinal_position;

SELECT conrelid::regclass AS table_name, conname, contype, pg_get_constraintdef(oid)
FROM pg_constraint
WHERE conrelid IN ('users'::regclass, 'tweets'::regclass)
ORDER BY 1, 2;

SELECT indexrelid::regclass AS index_name,
       (SELECT c.reltuples::bigint FROM pg_class c WHERE c.oid = s.relid) AS estimated_table_rows,
       pg_size_pretty(pg_relation_size(indexrelid)) AS size,
       pg_get_indexdef(indexrelid)
FROM pg_stat_user_indexes AS s
WHERE relid IN ('users'::regclass, 'tweets'::regclass)
ORDER BY relid::text, indexrelid::text;

SELECT 'users_null_ids' AS check_name, count(*) AS row_count FROM users WHERE id_users IS NULL
UNION ALL SELECT 'tweets_null_ids', count(*) FROM tweets WHERE id_tweets IS NULL
UNION ALL SELECT 'tweets_null_user_ids', count(*) FROM tweets WHERE id_users IS NULL;

SELECT id_users, count(*) AS duplicate_count FROM users GROUP BY id_users HAVING count(*) > 1 ORDER BY duplicate_count DESC, id_users LIMIT 100;
SELECT id_tweets, count(*) AS duplicate_count FROM tweets GROUP BY id_tweets HAVING count(*) > 1 ORDER BY duplicate_count DESC, id_tweets LIMIT 100;
SELECT lower(screen_name) AS normalized_username, count(*) AS duplicate_count
FROM users WHERE screen_name IS NOT NULL GROUP BY lower(screen_name) HAVING count(*) > 1
ORDER BY duplicate_count DESC, normalized_username LIMIT 100;

SELECT count(*) AS orphaned_tweets
FROM tweets t
WHERE NOT EXISTS (SELECT 1 FROM users u WHERE u.id_users = t.id_users);

SELECT column_name, pg_get_serial_sequence(table_name, column_name) AS sequence_name
FROM (VALUES ('users','id_users'), ('tweets','id_tweets')) AS v(table_name, column_name);

-- Only after reviewing these results, choose an application ID strategy. If
-- legacy IDs are unique/non-null, identity defaults can be added with a
-- sequence whose next value is above max(id). If not, preserve the rows and
-- use an app-owned sequence/table or a disjoint negative-ID range; do not
-- repair historical duplicates or NULLs in place.
