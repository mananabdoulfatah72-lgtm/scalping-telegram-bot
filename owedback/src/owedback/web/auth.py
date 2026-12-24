"""Accounts: create, sign in, forgotten password, confirmation of the address, invitations."""

from __future__ import annotations

from flask import Flask, abort, g, redirect, render_template, request, url_for
from werkzeug.wrappers import Response

from .. import accounts, db, explain, mailer
from ..books import Refused
from ..dates import now
from ..i18n import LOCALES
from .base import COOKIE, con, config, ip, locale, note, safe_path, say
from .public import _set_cookie

COUNTRIES = "FR BE DE NL ES IT LU IE AT PT PL SE DK FI NO CH GB US CA AU NZ MC".split()
CURRENCIES = "EUR GBP USD CHF CAD AUD NZD SEK DKK NOK PLN".split()


def _enter(user_id: int, ws_id: int | None = None, after: str = "") -> Response:
    old = request.cookies.get(COOKIE)
    if old:
        accounts.close_session(con(), old)
    token = accounts.open_session(con(), user_id, ws_id, request.headers.get("User-Agent", ""))
    answer = redirect(safe_path(after) or url_for("home"), 303)
    _set_cookie(answer, token, accounts.SESSION_DAYS * 86400)
    return answer


def _limit(key: str, count: int, seconds: int) -> None:
    if not accounts.allow(con(), key, count, seconds):
        raise Refused("too_many")


def _form(template: str, problem: Refused | None = None, status: int = 200, **more: object) -> object:
    error = explain.refused(problem.code, problem.facts, locale()) if problem else ""
    return render_template(template, error=error, form=request.form, countries=COUNTRIES, currencies=CURRENCIES, **more), 422 if problem else status


def sign_up() -> object:
    if g.user is not None and not _is_demo():
        return redirect(url_for("home"))
    if not config().signup:
        return _form("sign_up.html", Refused("signup_closed"), closed=True)
    if request.method == "GET":
        return _form("sign_up.html")
    try:
        _limit(f"signup:{ip()}", 10, 3600)
        form = request.form
        country, currency = form.get("country", ""), form.get("currency", "EUR")
        user_id, ws_id = accounts.sign_up(
            con(), form.get("email", ""), form.get("password", ""), form.get("company", ""), locale(), country if country in COUNTRIES else "", currency if currency in CURRENCIES else "EUR"
        )
    except Refused as problem:
        return _form("sign_up.html", problem)
    _send_confirmation(user_id)
    return _enter(user_id, ws_id)


def _is_demo() -> bool:
    ws = accounts.company_of(con(), g.user["user_id"], g.user["workspace_id"])
    return ws is not None and bool(ws["is_demo"])


def _send_confirmation(user_id: int) -> bool:
    if not config().mail:
        return False
    row = db.one(con(), "SELECT email FROM users WHERE id = ?", user_id)
    link = config().url + url_for("confirm_email", token=accounts.start_confirmation(con(), user_id))
    return mailer.send(
        config(), row["email"], say("Confirm your address"), say("Open this link to confirm your e-mail address for Owedback. It works for seven days.") + f"\n\n{link}\n\n"
        + say("If you did not create an account, ignore this message.") + "\n",
    )


def sign_in() -> object:
    if request.method == "GET":
        return redirect(url_for("home")) if g.user is not None and not _is_demo() else _form("sign_in.html")
    email = request.form.get("email", "").strip().lower()[:200]
    try:
        _limit(f"signin:{ip()}", 60, 900)
        _limit(f"signin:{email}", 10, 900)
        row = accounts.sign_in(con(), email, request.form.get("password", "")[:200])
    except Refused as problem:
        return _form("sign_in.html", problem)
    return _enter(row["id"], after=request.form.get("next", ""))


def sign_out() -> Response:
    token = request.cookies.get(COOKIE)
    if token:
        accounts.close_session(con(), token)
    answer = redirect(url_for("front", lang=locale()), 303)
    answer.delete_cookie(COOKIE, path="/")
    return answer


def forgot() -> object:
    """The answer is the same whether the address is known or not."""
    if request.method == "GET":
        return _form("forgot.html", sent=False)
    email = request.form.get("email", "").strip().lower()[:200]
    try:
        _limit(f"forgot:{ip()}", 10, 3600)
        if not config().mail:
            raise Refused("no_mail")
        if accounts.allow(con(), f"forgot:{email}", 3, 3600):
            token = accounts.start_reset(con(), email)
            if token:
                link = config().url + url_for("reset_password", token=token)
                mailer.send(
                    config(), email, say("Choose a new password"), say("Open this link to choose a new password for Owedback. It works for one hour.") + f"\n\n{link}\n\n"
                    + say("If you did not ask for it, ignore this message: your password has not changed.") + "\n",
                )
    except Refused as problem:
        return _form("forgot.html", problem, sent=False)
    return _form("forgot.html", sent=True)


def reset_password(token: str) -> object:
    user_id = accounts.reset_owner(con(), token)
    if user_id is None:
        return _form("forgot.html", Refused("link_expired"), sent=False)
    if request.method == "GET":
        return _form("reset.html")
    try:
        accounts.set_password(con(), user_id, request.form.get("password", ""))
    except Refused as problem:
        return _form("reset.html", problem)
    con().execute("UPDATE users SET verified_at = COALESCE(verified_at, ?) WHERE id = ?", (now(), user_id))  # the link came by e-mail
    note("Your password was changed.")
    return _enter(user_id)


def confirm_email(token: str) -> object:
    if accounts.confirm_email(con(), token):
        note("Your address is confirmed.")
        return redirect(url_for("home"))
    return _form("sign_in.html", Refused("link_expired"))


def join(token: str) -> object:
    row = accounts.invitation(con(), token)
    if row is None:
        return _form("sign_in.html", Refused("link_expired"))
    known = db.value(con(), "SELECT 1 FROM users WHERE email = ?", row["email"]) is not None
    mine = g.user is not None and g.user["email"] == row["email"]
    if request.method == "GET":
        return _form("join.html", invitation=row, known=known, mine=mine)
    try:
        if mine:
            ws_id = accounts.join(con(), db.one(con(), "SELECT * FROM users WHERE id = ?", g.user["user_id"]), token)
            return _enter(g.user["user_id"], ws_id)
        if known:
            _limit(f"signin:{row['email']}", 10, 900)
            user = accounts.sign_in(con(), row["email"], request.form.get("password", "")[:200])
            return _enter(user["id"], accounts.join(con(), user, token))
        user_id, ws_id = accounts.join_new(con(), token, request.form.get("password", ""), request.form.get("name", ""), locale())
    except Refused as problem:
        return _form("join.html", problem, invitation=row, known=known, mine=mine)
    _send_confirmation(user_id)
    return _enter(user_id, ws_id)


def no_company() -> object:
    """Somebody who left their last company."""
    if g.user is None:
        return redirect(url_for("sign_in"))
    if request.method == "GET":
        return _form("no_company.html")
    if db.value(con(), "SELECT COUNT(*) FROM members WHERE user_id = ?", g.user["user_id"]):
        abort(409)
    name = " ".join(request.form.get("company", "").split())[:120]
    if not name:
        return _form("no_company.html", Refused("company_missing"))
    country, currency = request.form.get("country", ""), request.form.get("currency", "EUR")
    ws_id = accounts.new_company(con(), g.user["user_id"], name, country if country in COUNTRIES else "", currency if currency in CURRENCIES else "EUR")
    con().execute("UPDATE sessions SET workspace_id = ? WHERE token_hash = ?", (ws_id, g.user["token_hash"]))
    return redirect(url_for("home"), 303)


def register(app: Flask) -> None:
    both = ["GET", "POST"]
    app.add_url_rule("/sign-up", "sign_up", sign_up, methods=both)
    app.add_url_rule("/sign-in", "sign_in", sign_in, methods=both)
    app.add_url_rule("/sign-out", "sign_out", sign_out, methods=["POST"])
    app.add_url_rule("/forgot", "forgot", forgot, methods=both)
    app.add_url_rule("/reset/<token>", "reset_password", reset_password, methods=both)
    app.add_url_rule("/confirm/<token>", "confirm_email", confirm_email)
    app.add_url_rule("/join/<token>", "join", join, methods=both)
    app.add_url_rule("/welcome", "no_company", no_company, methods=both)


__all__ = ["COUNTRIES", "CURRENCIES", "LOCALES", "register"]
