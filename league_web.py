"""Render entry point. Keep local SQLite settings and the demo separate."""
import os
from pathlib import Path

from flask import redirect, request, url_for
from flask_login import current_user
from flask_migrate import upgrade
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError
from werkzeug.middleware.proxy_fix import ProxyFix

from app import create_app, db


def postgres_url(value):
    try:
        url = make_url(value.strip())
        if url.get_backend_name() not in {"postgres", "postgresql"} or not (
            url.host and url.username and url.password and url.database
        ):
            raise ValueError
    except (ValueError, ArgumentError):
        raise RuntimeError("Set DATABASE_URL to the complete PostgreSQL connection string.") from None
    url = url.set(drivername="postgresql+psycopg")
    if url.query.get("sslmode") not in {"require", "verify-ca", "verify-full"}:
        url = url.update_query_dict({"sslmode": "require"})
    return url


secret = os.environ.get("SECRET_KEY", "")
if len(secret) < 32:
    raise RuntimeError("Set SECRET_KEY to a persistent random value of at least 32 characters.")

app = create_app({
    "SECRET_KEY": secret,
    "SQLALCHEMY_DATABASE_URI": postgres_url(os.environ.get("DATABASE_URL", "")),
    "SQLALCHEMY_ENGINE_OPTIONS": {
        "pool_pre_ping": True, "pool_size": 4, "max_overflow": 1,
        "connect_args": {"connect_timeout": 15, "prepare_threshold": None},
    },
    "SESSION_COOKIE_SECURE": True,
    "REMEMBER_COOKIE_SECURE": True,
    "DEBUG": False,
})
# Trust only the HTTPS scheme supplied by Render's reverse proxy.
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1)


@app.before_request
def public_entry():
    if request.method not in {"GET", "HEAD"}:
        return None
    if request.endpoint == "auth.login":
        return redirect(url_for("main.home"))
    if request.endpoint == "main.home" and not current_user.is_authenticated:
        return app.view_functions["auth.login"]()


@app.post("/")
def sign_in():
    if current_user.is_authenticated:
        return redirect(url_for("main.home"))
    return app.view_functions["auth.login"]()


@app.get("/healthz")
def health():
    return {"ok": True}


if __name__ == "__main__":
    with app.app_context():
        upgrade(directory=str(Path(__file__).resolve().parent / "migrations"))
        db.session.execute(text('SELECT id FROM "user" LIMIT 1'))
