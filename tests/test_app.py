import os
from urllib.parse import urlparse

import psycopg
import pytest
from werkzeug.security import generate_password_hash

from app import app


@pytest.fixture()
def client():
    database_url = os.environ.get("TEST_DATABASE_URL")
    if not database_url:
        pytest.fail("TEST_DATABASE_URL must explicitly identify a disposable test database")
    parsed = urlparse(database_url)
    database_name = parsed.path.lstrip("/").lower()
    if not database_name.startswith(("test_", "test-")) or database_name in {"twitter", "postgres"}:
        pytest.fail("TEST_DATABASE_URL must target a test-only database name")
    if os.environ.get("TEST_DATABASE_MARKER") != "campus_chirp_disposable_test_v1":
        pytest.fail("TEST_DATABASE_MARKER must confirm the disposable test database")
    if parsed.username in {"postgres", "root", "admin"}:
        pytest.fail("TEST_DATABASE_URL must use a non-privileged test role")
    app.config.update(
        TESTING=True,
        DATABASE_URL=database_url,
        SECRET_KEY="test-secret",
    )
    try:
        with psycopg.connect(app.config["DATABASE_URL"], connect_timeout=1) as db:
            with db.cursor() as cur:
                cur.execute("""
                    SELECT current_database(), current_user,
                           shobj_description(d.oid, 'pg_database'),
                           r.rolsuper
                    FROM pg_database d
                    JOIN pg_roles r ON r.rolname = current_user
                    WHERE d.datname = current_database()
                """)
                if cur.fetchone() != (
                    "test_chirp", "chirp_test",
                    "campus_chirp_disposable_test_v1", False
                ):
                    pytest.fail("Unsafe test database; refusing to truncate")
                cur.execute("TRUNCATE credentials, vocabulary, tweets, users")
                cur.execute("""INSERT INTO users(id_users, screen_name, name, created_at, updated_at)
                               VALUES (42, 'older', '<old>', '2020-01-01', '2020-01-01'),
                                      (42, 'newer', '<script>alert(1)</script>', '2021-01-01', '2024-01-01')""")
                cur.execute("""INSERT INTO tweets(id_tweets, id_users, text, created_at)
                               VALUES (100, 42, %s, '2024-01-01'),
                                      (101, 999999, %s, '2024-01-02')""",
                            ("duplicate user record PostgreSQL", "<script>alert('tweet')</script>"))
                cur.execute("""INSERT INTO credentials(account_id, username, screen_name, password_hash)
                               VALUES (nextval('app_user_ids'), 'alice', 'alice', %s)""", (generate_password_hash("correct horse battery staple"),))
                cur.execute("INSERT INTO vocabulary(word, frequency) VALUES ('postgresql', 10), ('database', 8)")
    except psycopg.OperationalError as exc:
        pytest.fail(f"PostgreSQL test database is unavailable: {exc}")
    with app.test_client() as c:
        c.get("/login")
        yield c


def token(client):
    with client.session_transaction() as session:
        return session["csrf_token"]


def test_health_and_feed_preserve_unmatched_tweets(client):
    assert client.get("/health").status_code == 200
    response = client.get("/")
    assert response.status_code == 200
    assert b"@newer" in response.data
    assert b"[deleted user]" in response.data
    assert b"<script>alert" not in response.data


def test_account_creation_duplicate_rejection_and_login_logout(client):
    response = client.post("/create_account", data={"csrf_token": token(client), "username": "charlie", "password": "new password", "confirmation": "new password"})
    assert response.status_code == 302
    response = client.post("/create_account", data={"csrf_token": token(client), "username": "ALICE", "password": "new password", "confirmation": "new password"}, follow_redirects=True)
    assert b"already in use" in response.data
    response = client.post("/login", data={"csrf_token": token(client), "username": "ALICE", "password": "correct horse battery staple"})
    assert response.status_code == 302
    assert response.location.endswith("/")
    assert client.post("/logout", data={"csrf_token": token(client)}).status_code == 302


def test_authenticated_post_pagination_and_xss(client):
    client.post("/login", data={"csrf_token": token(client), "username": "alice", "password": "correct horse battery staple"})
    response = client.post("/create_message", data={"csrf_token": token(client), "message": "safe <script>alert(9)</script>"})
    assert response.status_code == 302
    assert b"<script>alert(9)</script>" not in client.get("/").data
    assert client.get("/?page=999999999").status_code == 200

    for index in range(21):
        client.post("/create_message", data={"csrf_token": token(client), "message": f"pagination fixture {index}"})
    assert b"Older" in client.get("/").data
    assert b"@alice" in client.get("/").data


def test_search_highlighting_spelling_and_injection(client):
    response = client.get("/search?q=postgresql")
    assert response.status_code == 200
    assert b"<mark>" in response.data
    assert b"<script>alert" not in response.data
    assert b"Maybe you meant:" not in response.data
    assert b"Maybe you meant" in client.get("/search?q=postgresqll").data
    assert client.get("/search?q=%27%20OR%201%3D1%20--").status_code == 200


def test_csrf_rejects_missing_token(client):
    assert client.post("/logout", data={}).status_code == 400
