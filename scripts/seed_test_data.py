"""Load deterministic small fixtures into a fresh database."""
import os
import psycopg
from werkzeug.security import generate_password_hash

dsn = os.environ.get("DATABASE_URL", "postgresql://app:app@localhost:5432/twitter")
with psycopg.connect(dsn) as db:
    with db.cursor() as cur:
        cur.execute("""INSERT INTO credentials(username, screen_name, password_hash)
                       VALUES ('alice', 'alice', %s), ('bob', 'bob', %s)
                       ON CONFLICT DO NOTHING""", (generate_password_hash('correct horse battery staple'), generate_password_hash('bob password')))
        cur.execute("SELECT account_id, screen_name FROM credentials WHERE username IN ('alice', 'bob')")
        ids = {row[1]: row[0] for row in cur.fetchall()}
        cur.execute("""INSERT INTO tweets(id_tweets, id_users, text)
                       VALUES (nextval('app_tweet_ids'), %s, 'PostgreSQL indexing makes search fast'),
                              (nextval('app_tweet_ids'), %s, 'Welcome to the campus timeline')""", (ids['alice'], ids['bob']))
