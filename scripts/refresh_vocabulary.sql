-- Run after migration/index creation. This is intentionally separate because it
-- scans the full historical dataset and may be long-running.
-- Full-scale refresh: aggregate in PostgreSQL and insert in one set-based
-- operation; no client-side vocabulary is materialized in Python memory.
INSERT INTO vocabulary(word, frequency)
SELECT lower(token), count(*)
FROM tweets, regexp_split_to_table(coalesce(text, ''), '[^[:alnum:]_]+') AS token
WHERE length(token) BETWEEN 3 AND 64
GROUP BY lower(token)
ON CONFLICT (word) DO UPDATE SET frequency = EXCLUDED.frequency;
ANALYZE vocabulary;
