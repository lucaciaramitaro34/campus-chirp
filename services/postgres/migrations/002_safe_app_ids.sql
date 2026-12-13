-- Reviewable application-ID migration. Do not run this in a transaction with
-- full-scale index or vocabulary work. Negative values are disjoint from all
-- verified positive historical IDs; the max-value guard prevents reset.
CREATE SEQUENCE IF NOT EXISTS app_user_ids
    START WITH -1 INCREMENT BY -1 MINVALUE -9223372036854775807 NO MAXVALUE;
CREATE SEQUENCE IF NOT EXISTS app_tweet_ids
    START WITH -1 INCREMENT BY -1 MINVALUE -9223372036854775807 NO MAXVALUE;

ALTER TABLE credentials ALTER COLUMN account_id SET DEFAULT nextval('app_user_ids');

CREATE INDEX IF NOT EXISTS users_id_lookup_idx
    ON users (id_users, updated_at DESC NULLS LAST, created_at DESC NULLS LAST);
CREATE INDEX IF NOT EXISTS users_screen_name_lower_idx
    ON users (lower(screen_name));
CREATE INDEX IF NOT EXISTS tweets_feed_idx
    ON tweets (created_at DESC NULLS LAST, id_tweets DESC);

-- Partial indexes document/enforce the disjoint application range without
-- imposing uniqueness on duplicate historical IDs.
CREATE UNIQUE INDEX IF NOT EXISTS users_app_negative_id_uidx
    ON users (id_users) WHERE id_users < 0;
CREATE UNIQUE INDEX IF NOT EXISTS tweets_app_negative_id_uidx
    ON tweets (id_tweets) WHERE id_tweets < 0;
