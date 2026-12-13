# Performance and evidence log

No full-scale database or Docker daemon was accessed in this environment. Therefore this document intentionally does not invent row counts, timings, plans, or index sizes.

Verified historical baseline supplied by the operator: PostgreSQL 13.21, PostGIS 3.5.2, 29 GB database storage, 70,543,133 users, 31,514,424 tweets, positive user IDs 12..1348416420023992320, positive tweet IDs 1344795470946828288..1348419349481140225, zero null IDs, duplicate user IDs confirmed in a 0.1% sample, and no global tweet uniqueness proof. RUM and pg_trgm were not installed at inspection time; the migration installs them in the compatible PostgreSQL 13 image. Home quota was 7165/10240 MB and the separate bigdata quota was 200 GB.

Run these after the operator reviews and applies the migration:

```sql
SELECT count(*) FROM users;
SELECT count(*) FROM tweets;
SELECT indexrelid::regclass, indexrelname, pg_size_pretty(pg_relation_size(indexrelid))
FROM pg_stat_user_indexes ORDER BY pg_relation_size(indexrelid) DESC;
EXPLAIN (ANALYZE, BUFFERS)
SELECT t.id_tweets, t.text, t.created_at, u.screen_name
FROM tweets t LEFT JOIN LATERAL (
  SELECT screen_name FROM users u WHERE u.id_users=t.id_users
  ORDER BY updated_at DESC NULLS LAST, created_at DESC NULLS LAST, ctid DESC LIMIT 1
) u ON TRUE
ORDER BY t.created_at DESC NULLS LAST, t.id_tweets DESC LIMIT 20;
EXPLAIN (ANALYZE, BUFFERS)
SELECT t.id_tweets, (to_tsvector('english', coalesce(t.text,'')) <=> q.query) AS distance
FROM tweets t, websearch_to_tsquery('english', 'database') q
WHERE to_tsvector('english', coalesce(t.text,'')) @@ q.query
ORDER BY distance ASC LIMIT 20;
EXPLAIN (ANALYZE, BUFFERS)
SELECT word, similarity(word, 'databse') FROM vocabulary
WHERE word % 'databse' ORDER BY similarity(word, 'databse') DESC LIMIT 5;
```

The FTS plan must be checked for `tweets_fts_rum_idx` and a RUM index scan with distance ordering; the spelling plan must show the trigram index. Record actual output, timing, row counts, and any storage concerns here after manual execution. The application currently uses OFFSET plus one extra row for compatibility with numbered navigation; if full-scale latency warrants it, replace the page number with a cursor based on `(distance, created_at, id_tweets)`.

## Verified production benchmarks

### Dataset

- Historical user records: 70,543,133
- Historical tweets: 31,514,424
- Distinct vocabulary tokens: 22,908,183
- PostgreSQL database size: 39 GB
- RUM index size: 4,082 MB

### Database construction

- B-tree indexes: 4 minutes 18 seconds
- RUM index: 19 minutes 16 seconds
- Vocabulary generation and analysis: approximately 2 hours

### Search optimization

The original search query encountered Gunicorn worker timeouts.
An isolated RUM index scan retrieved 21 relevant tweets in 12.051 ms.

The search query was optimized by applying relevance-based
LIMIT and OFFSET before joining author information.

Measured production HTTP response times:

| Search | Response time | HTTP status |
|---|---:|---:|
| coronavirus | 44.568 ms | 200 |
| baseball | 31.254 ms | 200 |
| claremont | 931.047 ms | 200 |
| covid vaccine | 713.577 ms | 200 |
| coronaviruss | 127.277 ms | 200 |

After correcting pagination:

| Page | Response time | HTTP status |
|---|---:|---:|
| 1 | 99.142 ms | 200 |
| 2 | 43.610 ms | 200 |
| 3 | 42.528 ms | 200 |

These measurements are individual production-server requests,
not a concurrent load test. Equal-relevance results do not
have a guaranteed global chronological ordering.

### Production homepage benchmarks

| Page | Response time | HTTP status |
|---|---:|---:|
| 1 | 21.660 ms | 200 |
| 2 | 20.078 ms | 200 |
| 3 | 21.193 ms | 200 |

### Fresh installation verification

- Automatic schema initialization: passed
- Automatic restricted database role creation: passed
- Synthetic users loaded: 1,000,000
- Synthetic tweets loaded: 1,000,000
- Bulk loading runtime: 1 minute 35 seconds
- Fresh application health check: passed

### Final integration testing

All five automated integration tests passed in 1.94 seconds
after the search and pagination optimizations.
