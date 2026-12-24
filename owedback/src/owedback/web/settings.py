"""Company, rules, team, access for other software, plan, data."""

from __future__ import annotations

import sqlite3
import tempfile
from decimal import Decimal

from flask import Flask, Response, abort, g, jsonify, redirect, render_template, request, send_file, url_for

from .. import accounts, billing, books, db, explain, export
from ..books import Refused
from ..dates import later, today
from ..i18n import LOCALES
from ..letters import PAYMENT
from ..money import micros, parse_number
from . import auth
from .base import COOKIE, back, company_page, con, config, locale, me, note, say
from .public import PRICES


@company_page()
def company(ws: sqlite3.Row) -> object:
    return render_template("settings/company.html", tab="company", payments=PAYMENT, countries=auth.COUNTRIES, currencies=auth.CURRENCIES, used=_has_invoices(ws))


def _has_invoices(ws: sqlite3.Row) -> bool:
    return bool(db.one(con(), "SELECT 1 FROM invoices WHERE workspace_id = ? LIMIT 1", ws["id"]))


@company_page("owner")
def save_company(ws: sqlite3.Row) -> Response:
    form = request.form
    name = " ".join(form.get("name", "").split())[:120]
    if not name:
        raise Refused("company_missing")
    fields: dict[str, object] = {
        "name": name, "vat_ids": form.get("vat_ids", ""), "signature": form.get("signature", "").strip()[:300], "endpoint": "".join(form.get("endpoint", "").split())[:100],
        "country": form.get("country", "") if form.get("country") in auth.COUNTRIES else "", "payment": form.get("payment") if form.get("payment") in ("none", *PAYMENT) else "none",
        "follow_days": min(30, max(1, form.get("follow_days", 5, int))),
    }
    if config().ai:
        fields["ai"] = int("ai" in form)
    if form.get("currency") in auth.CURRENCIES and not _has_invoices(ws):
        fields["currency"] = form["currency"]
    accounts.settings(con(), ws, me(), **fields)
    if accounts.company_of(con(), me(), ws["id"])["vat_ids"] != ws["vat_ids"]:
        _again(ws)
    note("Saved.")
    return redirect(url_for("company"), 303)


@company_page("owner")
def save_rules(ws: sqlite3.Row) -> Response:
    form = request.form
    limits = {"tolerance": (Decimal(0), Decimal(50)), "smallest": (Decimal(0), Decimal(10000)), "creep": (Decimal(1), Decimal(100))}
    fields = {}
    for key, (low, high) in limits.items():
        value = parse_number(form.get(key, ""))
        if value is None or not low <= value <= high:
            raise Refused("bad_amount")
        fields[key] = micros(value)
    accounts.settings(con(), ws, me(), **fields)
    _again(ws)
    note("Saved. Every check was run again.")
    return redirect(url_for("company"), 303)


def _again(ws: sqlite3.Row) -> None:
    fresh = accounts.company_of(con(), me(), ws["id"])
    with db.write(con()):
        for row in db.every(con(), "SELECT id FROM suppliers WHERE workspace_id = ?", ws["id"]):
            books.recheck_supplier(con(), fresh, row["id"])


@company_page()
def account(ws: sqlite3.Row) -> object:
    return render_template("settings/account.html", tab="account")


@company_page()
def save_account(ws: sqlite3.Row) -> Response:
    form = request.form
    lang = form.get("locale", "")
    db.change(con(), "users", me(), name=" ".join(form.get("name", "").split())[:80], locale=lang if lang in LOCALES else g.user["locale"], digest=int(bool(form.get("digest"))))
    g.pop("locale", None)
    g.user = accounts.session(con(), request.cookies.get(COOKIE, ""))
    note("Saved.")
    return redirect(url_for("account"), 303)


@company_page()
def save_password(ws: sqlite3.Row) -> Response:
    if ws["is_demo"]:
        raise Refused("demo_only")
    if not accounts.allow(con(), f"signin:{g.user['email']}", 10, 900):
        raise Refused("too_many")
    accounts.sign_in(con(), g.user["email"], request.form.get("old", "")[:200])
    accounts.set_password(con(), me(), request.form.get("password", ""), keep=request.cookies.get(COOKIE, ""))
    note("Your password was changed. Your other devices were signed out.")
    return redirect(url_for("account"), 303)


@company_page()
def confirm_again(ws: sqlite3.Row) -> Response:
    if not config().mail or ws["is_demo"]:
        raise Refused("no_mail")
    if not accounts.allow(con(), f"confirm:{me()}", 5, 3600):
        raise Refused("too_many")
    auth._send_confirmation(me())
    note("A new link was sent to {email}.", email=g.user["email"])
    return redirect(url_for("account"), 303)


@company_page()
def team(ws: sqlite3.Row) -> object:
    return _team(ws)


def _team(ws: sqlite3.Row, link: str = "", invited: str = "") -> str:
    members = db.every(con(), "SELECT m.*, u.email, u.name, u.last_login_at FROM members m JOIN users u ON u.id = m.user_id WHERE m.workspace_id = ? ORDER BY m.created_at", ws["id"])
    waiting = db.every(con(), "SELECT * FROM invitations WHERE workspace_id = ? AND expires_at > ? ORDER BY id", ws["id"], later(seconds=0))
    return render_template("settings/team.html", tab="team", members=members, waiting=waiting, link=link, invited=invited, roles=accounts.ROLES)


@company_page("owner")
def invite(ws: sqlite3.Row) -> object:
    if ws["is_demo"]:
        raise Refused("demo_only")
    email = request.form.get("email", "")
    token = accounts.invite(con(), ws, me(), email, request.form.get("role", ""))
    return _team(ws, config().url + url_for("join", token=token), email.strip().lower())


@company_page("owner")
def drop_invitation(ws: sqlite3.Row, invitation_id: int) -> Response:
    if not con().execute("DELETE FROM invitations WHERE id = ? AND workspace_id = ?", (invitation_id, ws["id"])).rowcount:
        abort(404)
    return redirect(url_for("team"), 303)


@company_page("owner")
def change_role(ws: sqlite3.Row, user_id: int) -> Response:
    accounts.set_role(con(), ws, me(), user_id, request.form.get("role", ""))
    note("Saved.")
    return redirect(url_for("home" if user_id == me() else "team"), 303)


@company_page()
def access(ws: sqlite3.Row) -> object:
    return _access(ws)


def _access(ws: sqlite3.Row, token: str = "") -> str:
    rows = db.every(con(), "SELECT t.*, u.email FROM api_tokens t LEFT JOIN users u ON u.id = t.created_by WHERE t.workspace_id = ? ORDER BY t.id", ws["id"])
    return render_template("settings/access.html", tab="access", rows=rows, token=token, allowed=books.plan_of(ws)["api"])


@company_page("owner")
def new_token(ws: sqlite3.Row) -> object:
    return _access(ws, accounts.new_token(con(), ws, me(), request.form.get("name", "")))


@company_page("owner")
def drop_token(ws: sqlite3.Row, token_id: int) -> Response:
    accounts.drop_token(con(), ws, me(), token_id)
    note("Deleted.")
    return redirect(url_for("access"), 303)


@company_page()
def plan(ws: sqlite3.Row) -> object:
    if "done" in request.args:
        note("Thank you. Your plan changes as soon as the payment is confirmed, usually within a minute.")
        return redirect(url_for("plan"))
    return render_template(
        "settings/plan.html", tab="plan", plans=books.PLANS, prices=PRICES, used=books.used(con(), ws), used_ai=books.used(con(), ws, "ai_pages"), open_plans=dict(config().stripe_prices),
        people=db.value(con(), "SELECT COUNT(*) FROM members WHERE workspace_id = ?", ws["id"]),
    )


@company_page("owner")
def buy(ws: sqlite3.Row) -> Response:
    if ws["is_demo"]:
        raise Refused("demo_only")
    if ws["stripe_subscription"] and ws["plan"] != "free":
        return redirect(billing.portal(config(), ws), 303)
    return redirect(billing.checkout(config(), ws, g.user["email"], request.form.get("plan", ""), locale()), 303)


@company_page("owner")
def manage(ws: sqlite3.Row) -> Response:
    return redirect(billing.portal(config(), ws), 303)


def stripe_event() -> Response | tuple:
    """Called by Stripe, never by a person."""
    payload = request.get_data()
    if not config().billing or not billing.signed(config(), payload, request.headers.get("Stripe-Signature", "")):
        abort(400)
    try:
        billing.receive(con(), config(), request.get_json(force=True))
    except Refused:
        return jsonify(received=False), 503  # Stripe sends the event again later
    return jsonify(received=True)


@company_page()
def data(ws: sqlite3.Row) -> object:
    history = db.every(con(), "SELECT a.*, u.email, u.name FROM audit_log a LEFT JOIN users u ON u.id = a.user_id WHERE a.workspace_id = ? ORDER BY a.id DESC LIMIT 200", ws["id"])
    alone = [c["name"] for c in accounts.only_owner(con(), me())]
    return render_template("settings/data.html", tab="data", history=history, actions=explain.ACTIONS, alone=alone)


@company_page()
def export_all(ws: sqlite3.Row) -> Response:
    if not accounts.allow(con(), f"export:{ws['id']}", 10, 3600):
        raise Refused("too_many")
    target = tempfile.TemporaryFile()  # noqa: SIM115 - closed by the response
    export.everything(con(), ws, config().files, locale(), target)
    target.seek(0)
    books.log(con(), ws["id"], me(), "exported")
    return send_file(target, mimetype="application/zip", as_attachment=True, download_name=f"owedback-{today()}.zip")


@company_page("owner")
def delete_company(ws: sqlite3.Row) -> Response:
    if request.form.get("confirm", "").strip() != ws["name"]:
        raise Refused("confirm_name")
    billing.cancel(config(), ws)
    accounts.delete_company(con(), ws["id"], config().files)
    note("The company and its files were deleted.")
    return redirect(url_for("home"), 303)


@company_page()
def delete_account(ws: sqlite3.Row) -> Response:
    if request.form.get("confirm", "").strip().lower() != g.user["email"] and not ws["is_demo"]:
        raise Refused("confirm_email")
    for company in accounts.only_owner(con(), me()):
        billing.cancel(config(), company)
    accounts.delete_person(con(), me(), config().files)
    answer = redirect(url_for("front", lang=locale()), 303)
    answer.delete_cookie(COOKIE, path="/")
    return answer


@company_page()
def switch_company(ws: sqlite3.Row, company_id: int) -> Response:
    if accounts.company_of(con(), me(), company_id) is None:
        abort(404)
    con().execute("UPDATE sessions SET workspace_id = ? WHERE token_hash = ?", (company_id, g.user["token_hash"]))
    return redirect(url_for("home"), 303)


@company_page("owner")
def add_company(ws: sqlite3.Row) -> Response:
    if ws["is_demo"]:
        raise Refused("demo_only")
    form = request.form
    country, currency = form.get("country", ""), form.get("currency", "")
    ws_id = accounts.add_company(con(), me(), ws, form.get("company", ""), country if country in auth.COUNTRIES else "", currency if currency in auth.CURRENCIES else ws["currency"])
    con().execute("UPDATE sessions SET workspace_id = ? WHERE token_hash = ?", (ws_id, g.user["token_hash"]))
    note("{name} was added.", name=" ".join(form.get("company", "").split()))
    return redirect(url_for("home"), 303)


def register(app: Flask) -> None:
    add, post = app.add_url_rule, ["POST"]
    add("/app/settings", "company", company)
    add("/app/settings", "save_company", save_company, methods=post)
    add("/app/settings/rules", "save_rules", save_rules, methods=post)
    add("/app/settings/account", "account", account)
    add("/app/settings/account", "save_account", save_account, methods=post)
    add("/app/settings/password", "save_password", save_password, methods=post)
    add("/app/settings/confirm", "confirm_again", confirm_again, methods=post)
    add("/app/settings/team", "team", team)
    add("/app/settings/team", "invite", invite, methods=post)
    add("/app/settings/team/<int:user_id>", "change_role", change_role, methods=post)
    add("/app/settings/invitations/<int:invitation_id>/delete", "drop_invitation", drop_invitation, methods=post)
    add("/app/settings/access", "access", access)
    add("/app/settings/access", "new_token", new_token, methods=post)
    add("/app/settings/access/<int:token_id>/delete", "drop_token", drop_token, methods=post)
    add("/app/settings/plan", "plan", plan)
    add("/app/settings/plan", "buy", buy, methods=post)
    add("/app/settings/plan/manage", "manage", manage, methods=post)
    add("/app/settings/data", "data", data)
    add("/app/settings/export.zip", "export_all", export_all)
    add("/app/settings/delete-company", "delete_company", delete_company, methods=post)
    add("/app/settings/delete-account", "delete_account", delete_account, methods=post)
    add("/app/companies", "add_company", add_company, methods=post)
    add("/app/companies/<int:company_id>", "switch_company", switch_company, methods=post)
    add("/stripe/events", "stripe_event", stripe_event, methods=post)


__all__ = ["back", "register", "say"]
