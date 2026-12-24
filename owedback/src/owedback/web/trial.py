"""The pages of a trial with real invoices. They only exist when the command « owedback trial » runs, on the computer it runs on."""

from __future__ import annotations

import hmac
import sqlite3
from pathlib import Path

from flask import Flask, Response, abort, jsonify, redirect, render_template, request, url_for

from .. import accounts, trial
from ..books import Refused
from ..dates import later
from ..money import ZERO, parse_number
from . import auth, view
from .base import company_page, con, config, keep_session, locale, me, note, say, wants_json


def open_trial(key: str) -> Response:
    """The link the command opens. Its key changes each time, so that no other page or person can guess it."""
    if not hmac.compare_digest(key.encode(), config().trial.encode()):
        abort(404)
    user_id, ws_id = trial.company(con(), locale())
    answer = redirect(url_for("home"), 303)
    keep_session(answer, accounts.open_session(con(), user_id, ws_id, "trial"), accounts.SESSION_DAYS * 86400)
    return answer


def _book() -> Path:
    """One line for each trial. It stays when everything else is erased."""
    return config().data.parent / "trials.csv"


@company_page()
def trials(ws: sqlite3.Row) -> object:
    lines = trial.past(_book())
    pictures = [sum(int(x[name] or 0) for x in lines) for name in ("pictures", "pictures_alone")]
    return render_template(
        "trial.html", lines=lines, good=sum(map(trial.conclusive, lines)), pictures=pictures, money_of=lambda amount, currency: view.money(parse_number(amount) or ZERO, currency), trial=trial,
        form=request.form, countries=auth.COUNTRIES, currencies=auth.CURRENCIES, book=_book(), folder=config().data,
    )


@company_page()
def agreement(ws: sqlite3.Row) -> object:
    """The paper to print and sign before the first invoice: what a person who reads the invoices of somebody else promises (GDPR, article 28)."""
    return render_template("agreement.html", days=trial.DAYS)


@company_page("owner")
def start_trial(ws: sqlite3.Row) -> Response:
    form = request.form
    name = " ".join(form.get("name", "").split())[:120]
    if ws["name"]:
        return redirect(url_for("home"), 303)
    if not name:
        raise Refused("company_missing")
    if "agreed" not in form:
        raise Refused("no_agreement")
    country, currency = form.get("country", ""), form.get("currency", "EUR")
    accounts.settings(
        con(), ws, me(), name=name, signature=name, vat_ids=form.get("vat_ids", ""), country=country if country in auth.COUNTRIES else "", currency=currency if currency in auth.CURRENCIES else "EUR",
        expires_at=later(days=trial.DAYS),
    )
    return redirect(url_for("home"), 303)


@company_page("member")
def answer_trial(ws: sqlite3.Row) -> Response:
    """What the owner says. The page sends each answer as soon as it is given; without its script, a button sends them together."""
    left = trial.answer(con(), ws, {int(name[1:]): value for name, value in request.form.items() if name[:1] == "p" and name[1:].isdecimal()})
    text = view.count("{n} answer missing", "{n} answers missing", left) if left else say("Every problem has its answer.")
    if wants_json():
        return jsonify(left=left, text=text)
    note(text)
    return redirect(url_for("summary"), 303)


@company_page("owner")
def finish_trial(ws: sqlite3.Row) -> Response:
    """Write the line that stays, then erase the rest."""
    form = request.form
    price = parse_number(form.get("price", ""))
    if form.get("business") not in trial.BUSINESSES or form.get("pays") not in trial.PAYS or price is not None and not 0 <= price < 100_000:
        raise Refused("no_answer")
    trial.save(_book(), trial.measure(con(), ws, form["business"], form["pays"], price))
    if _erased(ws):
        note("The result is saved, and the invoices of this business are erased from Owedback. Delete too the files you received: memory stick, e-mails, phone.")
    return redirect(url_for("trial"), 303)


@company_page("owner")
def erase_trial(ws: sqlite3.Row) -> Response:
    """A false start: nothing is written down."""
    if _erased(ws):
        note("Everything about this business is erased from Owedback. Delete too the files you received: memory stick, e-mails, phone.")
    return redirect(url_for("trial"), 303)


def _erased(ws: sqlite3.Row) -> bool:
    if trial.erase(con(), config(), ws, me()):
        return True
    note("Something could not be erased. Close Owedback, then delete this folder yourself: {folder}", "error", folder=config().data)
    return False


def register(app: Flask) -> None:
    add, post = app.add_url_rule, ["POST"]
    add("/trial/<key>", "open_trial", open_trial)
    add("/app/trial", "trial", trials)
    add("/app/trial", "start_trial", start_trial, methods=post)
    add("/app/trial/agreement", "agreement", agreement)
    add("/app/summary", "answer_trial", answer_trial, methods=post)
    add("/app/trial/finish", "finish_trial", finish_trial, methods=post)
    add("/app/trial/erase", "erase_trial", erase_trial, methods=post)
