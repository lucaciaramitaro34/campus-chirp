-- Run independently after the RUM/index work. This is intentionally not one
-- transaction with schema changes or the large RUM build.
INSERT INTO vocabulary(word, frequency)
SELECT lower(token), count(*)
FROM tweets, regexp_split_to_table(coalesce(text, ''), '[^[:alnum:]_]+') AS token
WHERE length(token) BETWEEN 3 AND 64
GROUP BY lower(token)
ON CONFLICT (word) DO UPDATE SET frequency = EXCLUDED.frequency;
ANALYZE vocabulary;
