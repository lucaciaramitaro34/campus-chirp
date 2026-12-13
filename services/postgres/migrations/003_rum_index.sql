-- Run independently during a reviewed maintenance window; requires rum.
CREATE EXTENSION IF NOT EXISTS rum;
CREATE INDEX IF NOT EXISTS tweets_fts_rum_idx
    ON tweets USING rum
    (to_tsvector('english', coalesce(text, '')) rum_tsvector_ops);
