"""What every page needs: the database, the person, the company, the language, the messages."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from functools import wraps
from urllib.parse import urlsplit

from flask import current_app, flash, g, jsonify, redirect, render_template, request, url_for
from werkzeug.wrappers import Response

from .. import accounts, db, explain
from ..books import Refused
from ..config import Config
from ..i18n import LOCALES, best, translate

COOKIE = "owb"
_RANK = {"viewer": 0, "member": 1, "owner": 2}
_STATUS = {"not_found": 404, "plan_full": 402, "plan_api": 402, "plan_members": 402, "plan_companies": 402}


def config() -> Config:
    return current_app.config["OWEDBACK"]


def con() -> sqlite3.Connection:
    if "con" not in g:
        g.con = db.connect(config().database)
    return g.con


def ip() -> str:
    return request.remote_addr or "?"


def locale() -> str:
    """The person's language; for a visitor, the one of the page, then the browser's."""
    if "locale" not in g:
        user = g.get("user")
        chosen = request.cookies.get("lang", "")
        g.locale = user["locale"] if user is not None else chosen if chosen in LOCALES else best(request.headers.get("Accept-Language", ""))
    return g.locale


def say(text: str, **values: object) -> str:
    return translate(text, locale(), **values)


def note(text: str, kind: str = "done", **values: object) -> None:
    """A short message on the next page."""
    flash(say(text, **values), kind)


def wants_json() -> bool:
    return request.path.startswith("/api/") or request.accept_mimetypes.best_match(["text/html", "application/json"]) == "application/json"


def back(fallback: str) -> Response:
    """The page the form was on, never another site."""
    wanted = request.form.get("next") or request.args.get("next") or ""
    if not wanted:
        came = urlsplit(request.headers.get("Referer", ""))
        wanted = came.path + (f"?{came.query}" if came.query else "") if came.netloc == request.host else ""
    return redirect(safe_path(wanted) or fallback, 303)


def safe_path(path: str) -> str:
    parts = urlsplit(path)
    good = path.startswith("/") and not path.startswith(("//", "/\\")) and not parts.netloc and not parts.scheme and "\n" not in path and "\r" not in path
    return path if good else ""


def company_page(role: str = "viewer") -> Callable:
    """A page of the application: signed in, inside a company, with enough rights. The company is the first argument."""

    def wrap(view: Callable) -> Callable:
        @wraps(view)
        def run(*args: object, **more: object) -> object:
            user = g.get("user")
            if user is None:
                if wants_json():
                    return jsonify(error="signed_out", message=say("You were signed out. Sign in again.")), 401
                return redirect(url_for("sign_in", next=request.full_path.rstrip("?") if request.method == "GET" else url_for("home")))
            ws = accounts.company_of(con(), user["user_id"], user["workspace_id"])
            if ws is None:
                mine = accounts.companies_of(con(), user["user_id"])
                if not mine:
                    return redirect(url_for("no_company"))
                con().execute("UPDATE sessions SET workspace_id = ? WHERE token_hash = ?", (mine[0]["id"], user["token_hash"]))
                ws = mine[0]
            if _RANK[ws["role"]] < _RANK[role]:
                return page_error(403)
            g.ws = ws
            if config().trial and not ws["name"] and request.endpoint not in ("trial", "start_trial", "agreement"):
                return redirect(url_for("trial"))  # no trial is in progress: every page starts by the name of the business
            return view(ws, *args, **more)

        return run

    return wrap


def keep_session(answer: Response, token: str, seconds: int) -> None:
    answer.set_cookie(COOKIE, token, max_age=seconds, httponly=True, samesite="Lax", secure=config().https, path="/")


def can(role: str) -> bool:
    return g.get("ws") is not None and _RANK[g.ws["role"]] >= _RANK[role]


def me() -> int:
    return g.user["user_id"]


def refused(problem: Refused) -> object:
    text = explain.refused(problem.code, problem.facts, locale())
    status = _STATUS.get(problem.code, 409)
    if wants_json():
        return jsonify(error=problem.code, message=text), status
    if problem.code == "not_found" or request.method == "GET":
        return page_error(404)
    flash(text, "error")
    return back(url_for("home") if g.get("user") is not None else "/")


def page_error(code: int) -> object:
    if wants_json():
        names = {400: "bad_request", 401: "unauthorized", 403: "forbidden", 404: "not_found", 405: "method_not_allowed", 413: "too_large", 415: "unsupported", 429: "too_many_requests"}
        return jsonify(error=names.get(code, "error"), message=explain.http_error(code, locale())), code
    try:
        return render_template("error.html", code=code, text=explain.http_error(code, locale())), code
    except Exception:  # the error page itself must never fail
        current_app.logger.exception("error page")
        return "Error", code
