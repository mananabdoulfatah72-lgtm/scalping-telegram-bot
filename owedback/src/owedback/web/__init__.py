"""The web application."""

from __future__ import annotations

import logging
from urllib.parse import urlsplit

from flask import Flask, Response, abort, g, redirect, request
from werkzeug.exceptions import HTTPException

from .. import accounts, db
from ..books import Refused
from ..config import Config
from . import api, auth, pages, public, settings, trial, view
from .base import COOKIE, con, ip, page_error, refused, wants_json

log = logging.getLogger("owedback.web")
_CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-src 'self'; object-src 'none'; "
    "base-uri 'none'; form-action 'self' https://checkout.stripe.com https://billing.stripe.com; frame-ancestors 'none'; manifest-src 'self'"
)
_YEAR = 365 * 86400


def create_app(config: Config) -> Flask:
    app = Flask("owedback", static_folder="static", template_folder="templates")
    app.config.update(OWEDBACK=config, MAX_CONTENT_LENGTH=64 * 1024 * 1024, MAX_FORM_MEMORY_SIZE=2 * 1024 * 1024, MAX_FORM_PARTS=4000, SEND_FILE_MAX_AGE_DEFAULT=_YEAR)
    app.config.update(SESSION_COOKIE_NAME="owb_note", SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=config.https)
    app.secret_key = config.secret
    app.jinja_env.trim_blocks = app.jinja_env.lstrip_blocks = True
    if config.proxies:
        from werkzeug.middleware.proxy_fix import ProxyFix

        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=config.proxies, x_proto=config.proxies, x_host=config.proxies)  # type: ignore[method-assign]
    db.prepare(config.database)
    view.register(app)
    for module in (public, auth, pages, settings, api, *((trial,) if config.trial else ())):
        module.register(app)
    app.before_request(_same_site)
    app.before_request(_who)
    app.after_request(_headers)
    app.teardown_appcontext(_close)
    app.register_error_handler(Refused, refused)
    app.register_error_handler(OverflowError, lambda _: refused(Refused("impossible")))  # typed amounts the database cannot hold
    app.register_error_handler(HTTPException, _http_error)
    app.register_error_handler(Exception, _crash)
    return app


def _same_site() -> None:
    """A form of another site can never act here: the browser says where a request comes from."""
    if request.method in ("GET", "HEAD", "OPTIONS") or request.path.startswith(("/api/", "/stripe/")):
        return
    where = request.headers.get("Sec-Fetch-Site")
    if where:
        if where not in ("same-origin", "none"):
            abort(403)
        return
    origin = request.headers.get("Origin")
    if origin and origin != "null" and urlsplit(origin).netloc != request.host:
        abort(403)


def _who() -> Response | None:
    """The person behind the cookie, and the token every form must send back."""
    g.user = g.ws = None
    if request.path.startswith(("/static/", "/api/", "/stripe/", "/health")):
        return None
    token = request.cookies.get(COOKIE)
    if token and len(token) < 100:
        g.user = accounts.session(con(), token)
    if g.user is not None and request.method == "POST":
        given = request.form.get("csrf") or request.headers.get("X-CSRF", "")
        if not given or given != g.user["csrf"]:
            abort(403)
    if request.method == "POST" and not accounts.allow(con(), f"post:{ip()}", 600, 600):
        abort(429)
    return None


def _headers(response: Response) -> Response:
    headers = response.headers
    headers.setdefault("Content-Security-Policy", _CSP)
    headers.setdefault("X-Content-Type-Options", "nosniff")
    headers.setdefault("X-Frame-Options", "DENY")
    headers.setdefault("Referrer-Policy", "same-origin")
    headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=(), usb=()")
    headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    if request.is_secure:
        headers.setdefault("Strict-Transport-Security", f"max-age={_YEAR}; includeSubDomains")
    if not request.path.startswith("/static/") and (g.get("user") is not None or request.path.startswith(("/app", "/api"))):
        headers["Cache-Control"] = "no-store"
    return response


def _close(_: BaseException | None) -> None:
    connection = g.pop("con", None)
    if connection is not None:
        connection.close()


def _http_error(problem: HTTPException) -> Response | tuple:
    code = problem.code or 500
    if 300 <= code < 400:
        return problem.get_response()  # type: ignore[return-value]
    return page_error(code)


def _crash(problem: Exception) -> tuple:
    log.exception("error on %s %s", request.method, request.path)
    return page_error(500)


__all__ = ["create_app", "redirect", "wants_json"]
