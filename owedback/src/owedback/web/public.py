"""Pages anybody can read, the free comparison and the demonstration."""

from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal
from functools import cache, wraps

from flask import Flask, Response, abort, g, jsonify, make_response, redirect, render_template, request, url_for

from .. import accounts, compare, db, demo, explain, letters, readers, samples
from ..books import PICTURES, PLANS
from ..checks import Finding
from ..dates import parse, today, working_days
from ..i18n import LOCALES, best
from ..model import Invoice, ReadError
from . import view
from .base import COOKIE, back, con, config, ip, locale, safe_path, say

PRICES = {"free": Decimal(0), "starter": Decimal(19), "pro": Decimal(49), "firm": Decimal(99)}  # euros a month, before VAT
_PAGES: list[tuple[str, str]] = []


def _page(rule: str, methods: tuple[str, ...] = ("GET",)) -> Callable:
    """One page, two addresses: /pricing in English, /fr/pricing in French."""

    def wrap(function: Callable) -> Callable:
        @wraps(function)
        def run(lang: str) -> object:
            g.locale = lang
            g.public_endpoints = {name for _, name in _PAGES}
            return function()

        _PAGES.append((rule, function.__name__))
        run.options = {"methods": list(methods)}  # type: ignore[attr-defined]
        _VIEWS[function.__name__] = run
        return run

    return wrap


_VIEWS: dict[str, Callable] = {}


@cache
def _example(lang: str, day: str) -> tuple[Invoice, Invoice, list[Finding]]:
    """The two sample invoices, written as PDF then read and compared like any other file."""
    before, after = (readers.read(samples.pdf(s), "sample.pdf")[0] for s in samples.pair(lang))
    return before, after, compare.compare(before, after)[0]


def example() -> tuple[Invoice, Invoice, list[Finding]]:
    return _example(locale(), today().isoformat())


@_page("/")
def front() -> object:
    if request.path == "/" and "lang" not in request.cookies and best(request.headers.get("Accept-Language", "")) == "fr" and set(request.args) <= {"demo"}:
        return redirect(url_for("front", lang="fr", **request.args))
    before, after, found = example()
    paper = view.paper(after, view.notes_of(found, after))
    lines = {line.position: line for line in after.lines}
    issues = [
        letters.Issue(
            f.code, after.number, after.issue_date, after.currency, lines[f.line].description if f.line in lines else "", lines[f.line].quantity if f.line in lines else None,
            lines[f.line].unit if f.line in lines else "", f.amount, f.facts,
        )
        for f in found
    ]
    messages = {
        code: letters.claim(issues, code, working_days(today(), 5), samples.BUYER["fr" if code == "fr" else "en"][0], "OWB-1") for code in letters.LANGUAGES
    }
    return render_template("front.html", paper=paper, before=before, total=letters.total(issues), messages=messages, prices=PRICES)


@_page("/pricing")
def pricing() -> object:
    return render_template("pricing.html", plans=PLANS, prices=PRICES)


@_page("/compare", methods=("GET", "POST"))
def compare_page() -> object:
    """Two files in, the differences out. The files are read in memory and forgotten."""
    if request.method == "GET":
        if "sample" not in request.args:
            return render_template("compare.html", errors={})
        before, after, found = example()
        return _result(before, after, found, True)
    if not accounts.allow(con(), f"compare:{ip()}", 30, 3600):
        abort(429)
    invoices, errors = [], {}
    for name in ("one", "two"):
        file = request.files.get(name)
        if file is None or not file.filename:
            errors[name] = say("Choose at least one file.") if name == "one" else say("Choose a second file.")
            continue
        try:
            invoices.append(readers.read(file.read(readers.MAX_FILE + 1), file.filename)[0])
        except ReadError as problem:
            picture = problem.code in PICTURES and config().scanner
            errors[name] = say("Scans and photos are read once you have an account. On this page, give a PDF that contains text, an XML or a CSV file.") if picture else explain.file_error(problem.code, problem.detail, locale())
    if errors:
        return render_template("compare.html", errors=errors), 422
    before, after = compare.in_order(*invoices)
    found, same = compare.compare(before, after)
    if not same and not compare.same_supplier(before, after):
        errors["two"] = say("These invoices come from two suppliers, {one} and {two}. Give two invoices of the same one.", one=before.seller.name, two=after.seller.name)
        return render_template("compare.html", errors=errors), 422
    return _result(before, after, found, False)


def _result(before: Invoice, after: Invoice, found: list[Finding], sample: bool) -> object:
    _, same = compare.compare(before, after)
    paper = view.paper(after, view.notes_of(found, after))
    total = sum((f.amount for f in found if f.amount and f.level != "info"), view.ZERO)
    return render_template("compare_result.html", before=before, after=after, paper=paper, total=total, same=same, sample=sample)


@_page("/privacy")
def privacy() -> object:
    return render_template("privacy.html")


@_page("/terms")
def terms() -> object:
    return render_template("terms.html", plans=PLANS)


@_page("/security")
def security() -> object:
    return render_template("security.html")


@_page("/developers")
def developers() -> object:
    return render_template("developers.html")


def sample_file(name: str) -> Response:
    """The two sample invoices, to try the comparison or the application."""
    lang, _, rest = name.partition("-")
    which, _, form = rest.partition(".")
    if lang not in LOCALES or which not in ("1", "2") or form not in ("pdf", "xml"):
        abort(404)
    sample = samples.pair(lang)[int(which) - 1]
    data = samples.pdf(sample) if form == "pdf" else samples.ubl(sample)
    answer = make_response(data)
    answer.headers["Content-Type"] = "application/pdf" if form == "pdf" else "application/xml"
    answer.headers["Content-Disposition"] = f'attachment; filename="{sample.number}.{form}"'
    return answer


def start_demo() -> Response:
    """A private copy of the demonstration company for each visitor, deleted after a day."""
    user = g.get("user")
    if user is not None:
        ws = accounts.company_of(con(), user["user_id"], user["workspace_id"])
        if ws is not None and ws["is_demo"]:
            return redirect(url_for("home"), 303)
    if not accounts.allow(con(), f"demo:{ip()}", 10, 3600):
        abort(429)
    lang = request.form.get("lang", "")
    user_id, ws_id = demo.create(con(), config().files, lang if lang in LOCALES else locale())
    token = accounts.open_session(con(), user_id, ws_id, "demo", hours=demo.HOURS)
    answer = redirect(url_for("home"), 303)
    _set_cookie(answer, token, demo.HOURS * 3600)
    return answer


def _set_cookie(answer: Response, token: str, seconds: int) -> None:
    answer.set_cookie(COOKIE, token, max_age=seconds, httponly=True, samesite="Lax", secure=config().https, path="/")


def change_language(code: str) -> Response:
    if code not in LOCALES:
        abort(404)
    if g.get("user") is not None:
        db.change(con(), "users", g.user["user_id"], locale=code)
    answer = back(url_for("front", lang=code))
    wanted = safe_path(request.args.get("next", ""))
    if wanted:
        answer = redirect(wanted, 303)
    answer.set_cookie("lang", code, max_age=365 * 86400, samesite="Lax", secure=config().https)
    return answer


def health() -> Response:
    db.one(con(), "SELECT 1")
    return jsonify(status="ok")


def robots() -> Response:
    text = f"User-agent: *\nDisallow: /app\nDisallow: /api/\nDisallow: /reset/\nDisallow: /join/\nSitemap: {config().url}/sitemap.xml\n"
    return Response(text, mimetype="text/plain")


def sitemap() -> Response:
    base = config().url
    rows = []
    for _, name in _PAGES:
        links = "".join(f'<xhtml:link rel="alternate" hreflang="{code}" href="{base}{url_for(name, lang=code)}"/>' for code in LOCALES)
        rows += [f"<url><loc>{base}{url_for(name, lang=code)}</loc>{links}</url>" for code in LOCALES]
    text = '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">' + "".join(rows) + "</urlset>"
    return Response(text, mimetype="application/xml")


def register(app: Flask) -> None:
    others = ",".join(code for code in LOCALES if code != "en")
    for rule, name in _PAGES:
        run = _VIEWS[name]
        options = run.options  # type: ignore[attr-defined]
        app.add_url_rule(rule, name, run, defaults={"lang": "en"}, **options)
        app.add_url_rule(f"/<any({others}):lang>{rule}", name, run, **options)
    app.add_url_rule("/samples/<name>", "sample_file", sample_file)
    app.add_url_rule("/demo", "start_demo", start_demo, methods=["POST"])
    app.add_url_rule("/language/<code>", "change_language", change_language)
    app.add_url_rule("/health", "health", health)
    app.add_url_rule("/robots.txt", "robots", robots)
    app.add_url_rule("/sitemap.xml", "sitemap", sitemap)


__all__ = ["parse", "register"]
