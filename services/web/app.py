"""Twitter-style Flask application backed by PostgreSQL."""
import os
import re
import secrets
from contextlib import contextmanager
from datetime import timedelta

import psycopg
from psycopg.rows import dict_row
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_urlsafe(32),
    DATABASE_URL=os.environ.get("DATABASE_URL", "postgresql://app:app@localhost:5432/twitter"),
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1",
)

PAGE_SIZE = 20
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{1,50}$")


def get_db():
    if "db" not in g:
        g.db = psycopg.connect(app.config["DATABASE_URL"], row_factory=dict_row)
    return g.db


@app.teardown_appcontext
def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


@contextmanager
def transaction():
    db = get_db()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise


def page_number(value):
    try:
        page = int(value)
    except (TypeError, ValueError):
        return 1
    return max(1, min(page, 1000000))


def csrf_token():
    token = session.get("csrf_token")
    if not token:
        import secrets
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


@app.context_processor
def inject_globals():
    return {"current_user": session.get("user"), "csrf_token": csrf_token()}


@app.before_request
def enforce_csrf():
    if request.method == "POST":
        supplied = request.form.get("csrf_token", "")
        if not supplied or supplied != session.get("csrf_token"):
            abort(400, description="Invalid CSRF token")


def logged_in_required():
    if not session.get("user"):
        flash("Please log in to continue.", "error")
        return redirect(url_for("login"))
    return None


def feed_rows(page):
    offset = (page - 1) * PAGE_SIZE
    with get_db().cursor() as cur:
        cur.execute(
            """SELECT t.id_tweets, t.text, t.created_at,
                      COALESCE(c.screen_name, u.screen_name, '[deleted user]') AS screen_name
               FROM tweets AS t
               LEFT JOIN credentials AS c ON c.account_id = t.id_users AND t.id_users < 0
               LEFT JOIN LATERAL (
                   SELECT hu.screen_name
                   FROM users AS hu
                   WHERE hu.id_users = t.id_users
                   ORDER BY hu.updated_at DESC NULLS LAST,
                            hu.created_at DESC NULLS LAST,
                            hu.ctid DESC
                   LIMIT 1
               ) AS u ON t.id_users > 0
               ORDER BY t.created_at DESC NULLS LAST, t.id_tweets DESC
               LIMIT %s OFFSET %s""", (PAGE_SIZE + 1, offset))
        rows = cur.fetchall()
    has_next = len(rows) > PAGE_SIZE
    return rows[:PAGE_SIZE], has_next


@app.get("/")
def home():
    page = page_number(request.args.get("page", 1))
    rows, has_next = feed_rows(page)
    return render_template("home.html", tweets=rows, page=page, has_next=has_next)


@app.route("/login", methods=("GET", "POST"))
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        with get_db().cursor() as cur:
            cur.execute("SELECT c.account_id, c.screen_name, c.password_hash FROM credentials c WHERE lower(c.username) = lower(%s)", (username,))
            user = cur.fetchone()
        if not user or not check_password_hash(user["password_hash"], password):
            flash("Incorrect username or password.", "error")
        else:
            session.clear()
            session["user"] = {"id": user["account_id"], "screen_name": user["screen_name"]}
            session["csrf_token"] = csrf_token()
            return redirect(url_for("home"))
    return render_template("login.html")


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


@app.route("/create_account", methods=("GET", "POST"))
def create_account():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirmation = request.form.get("confirmation", "")
        if not USERNAME_RE.fullmatch(username):
            flash("Username must contain only letters, numbers, and underscores.", "error")
        elif len(password) < 8:
            flash("Password must be at least 8 characters.", "error")
        elif password != confirmation:
            flash("Passwords do not match.", "error")
        else:
            try:
                with transaction() as db, db.cursor() as cur:
                    cur.execute("SELECT 1 FROM users WHERE lower(screen_name) = lower(%s) LIMIT 1", (username,))
                    if cur.fetchone():
                        flash("That username is already in use.", "error")
                        return render_template("create_account.html")
                    cur.execute("""INSERT INTO credentials
                        (account_id, username, screen_name, password_hash)
                        VALUES (nextval('app_user_ids'), %s, %s, %s)
                        RETURNING account_id""",
                                (username, username, generate_password_hash(password)))
                flash("Account created. You can now log in.", "success")
                return redirect(url_for("login"))
            except psycopg.errors.UniqueViolation:
                flash("That username is already in use.", "error")
    return render_template("create_account.html")


@app.route("/create_message", methods=("GET", "POST"))
def create_message():
    auth_redirect = logged_in_required()
    if auth_redirect:
        return auth_redirect
    if request.method == "POST":
        body = request.form.get("message", "").strip()
        if not body:
            flash("Message cannot be empty.", "error")
        else:
            with transaction() as db, db.cursor() as cur:
                cur.execute("""INSERT INTO tweets (id_tweets, id_users, created_at, text)
                               VALUES (nextval('app_tweet_ids'), %s, CURRENT_TIMESTAMP, %s)""",
                            (session["user"]["id"], body))
            flash("Message posted.", "success")
            return redirect(url_for("home"))
    return render_template("create_message.html")


def search_terms(query):
    return [word for word in re.findall(r"[A-Za-z0-9_]+", query.lower()) if len(word) >= 3][:5]


@app.template_filter("highlight_search")
def highlight_search(value):
    """Escape PostgreSQL headline output, then allow only fixed mark tags."""
    from markupsafe import Markup, escape
    escaped = str(escape(value))
    return Markup(escaped.replace("__MARK_OPEN__", "<mark>").replace("__MARK_CLOSE__", "</mark>"))


@app.get("/search")
def search():
    query = request.args.get("q", "").strip()
    page = page_number(request.args.get("page", 1))
    rows, has_next, suggestions = [], False, []
    if query:
        offset = (page - 1) * PAGE_SIZE
        with get_db().cursor() as cur:
            cur.execute(
                """WITH q AS (
                    SELECT websearch_to_tsquery('english', %s) AS query
                )
                SELECT t.id_tweets, t.id_users, t.text, t.created_at,
                       (to_tsvector('english', coalesce(t.text, ''))
                        <=> q.query) AS distance
                FROM tweets t
                CROSS JOIN q
                WHERE to_tsvector('english', coalesce(t.text, '')) @@ q.query
                ORDER BY distance ASC
                LIMIT %s OFFSET %s""",
                (query, PAGE_SIZE + 1, offset)
            )
            rows = cur.fetchall()
            has_next = len(rows) > PAGE_SIZE
            rows = rows[:PAGE_SIZE]

            if rows:
                cur.execute(
                    """SELECT COALESCE(c.screen_name, u.screen_name,
                                      '[deleted user]') AS screen_name
                    FROM unnest(%s::bigint[]) WITH ORDINALITY
                         AS a(id_users, position)
                    LEFT JOIN credentials AS c
                        ON c.account_id = a.id_users AND a.id_users < 0
                    LEFT JOIN LATERAL (
                        SELECT hu.screen_name
                        FROM users AS hu
                        WHERE hu.id_users = a.id_users
                        ORDER BY hu.updated_at DESC NULLS LAST,
                                 hu.created_at DESC NULLS LAST,
                                 hu.ctid DESC
                        LIMIT 1
                    ) AS u ON a.id_users > 0
                    ORDER BY a.position""",
                    ([row["id_users"] for row in rows],)
                )
                for row, author in zip(rows, cur.fetchall()):
                    row["screen_name"] = author["screen_name"]

            for row in rows:
                cur.execute("""SELECT ts_headline('english', coalesce(%s, ''), websearch_to_tsquery('english', %s),
                                  'StartSel=__MARK_OPEN__, StopSel=__MARK_CLOSE__, MaxFragments=2') AS highlighted""",
                            (row["text"], query))
                row["highlighted"] = cur.fetchone()["highlighted"]
            for word in search_terms(query):
                cur.execute("SELECT 1 FROM vocabulary WHERE word = lower(%s) LIMIT 1", (word,))
                if cur.fetchone():
                    continue
                cur.execute("""SELECT word FROM vocabulary
                               WHERE word %% %s
                               AND similarity(word, %s) >= 0.4
                               ORDER BY similarity(word, %s) DESC, frequency DESC
                               LIMIT 3""", (word, word, word))
                suggestions.extend(row["word"] for row in cur.fetchall())
    return render_template("search.html", tweets=rows, query=query, page=page, has_next=has_next, suggestions=list(dict.fromkeys(suggestions))[:5])


@app.get("/health")
def health():
    with get_db().cursor() as cur:
        cur.execute("SELECT 1")
    return {"status": "ok"}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")))
