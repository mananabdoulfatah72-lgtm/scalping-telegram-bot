"""Every sentence of the interface exists in French, with the same blanks, and nothing useless is kept."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest
from flask import Flask
from jinja2 import nodes

import owedback
from owedback import books, explain, i18n, i18n_fr, trial
from owedback.web import public, view

ROOT = Path(owedback.__file__).parent
BLANKS = re.compile(r"{(\w+)}")


def sentences(app: Flask) -> dict[str, str]:
    """What the templates and the code send to the translator, with the place where it was found."""
    found: dict[str, str] = {}

    def add(value: object, where: str) -> None:
        if isinstance(value, str) and re.search(r"[A-Za-z]{2}", value):
            found.setdefault(value, where)

    for path in (ROOT / "templates").rglob("*.html"):
        for call in app.jinja_env.parse(path.read_text(encoding="utf-8")).find_all(nodes.Call):
            if isinstance(call.node, nodes.Name) and call.node.name in ("t", "rich", "count"):
                for argument in call.args[: 2 if call.node.name == "count" else 1]:
                    for constant in [argument] if isinstance(argument, nodes.Const) else argument.find_all(nodes.Const):
                        add(constant.value, path.name)
    for path in ROOT.rglob("*.py"):
        if path.name in ("i18n_fr.py", "i18n.py", "letters.py", "samples.py", "demo.py"):
            continue
        for call in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(call, ast.Call) or not call.args:
                continue
            name = call.func.id if isinstance(call.func, ast.Name) else getattr(call.func, "attr", "")
            if name in ("say", "note", "translate", "plural") or name == "count" and isinstance(call.func, ast.Attribute) and len(call.args) > 2:
                for argument in call.args[: 2 if name in ("plural", "count") else 1]:
                    for constant in ast.walk(argument):
                        if isinstance(constant, ast.Constant):
                            add(constant.value, path.name)
    for name in ("TITLES", "WHAT", "TODO", "DOUBTS", "UNSURE", "FILES", "COLUMNS", "REFUSED", "ACTIONS", "HTTP", "STATES", "DISPUTES", "READING", "SOURCES", "KINDS", "FOUND", "EVENTS"):
        for value in getattr(explain, name).values():
            add(value, f"explain.{name}")
    for name in ("LANGUAGE_NAMES", "ROLES", "PLAN_NAMES", "FIELDS"):
        for value in getattr(view, name).values():
            add(value, f"view.{name}")
    for name in ("ANSWERS", "BUSINESSES", "PAYS"):
        for value in getattr(trial, name).values():
            add(value, f"trial.{name}")
    for path in ("export.py",):  # the first line of each table
        for node in ast.walk(ast.parse((ROOT / path).read_text(encoding="utf-8"))):
            if isinstance(node, ast.List) and len(node.elts) > 2 and all(isinstance(e, ast.Constant) and isinstance(e.value, str) for e in node.elts):
                for e in node.elts:
                    add(e.value, path)
    return found


def test_every_sentence_has_its_french(app: Flask) -> None:
    missing = {text: where for text, where in sentences(app).items() if text not in i18n_fr.FR}
    # what a template passes along but never shows as a sentence
    missing = {t: w for t, w in missing.items() if " " in t or t[:1].isupper()}
    assert missing == {}


def test_the_same_blanks_in_both_languages() -> None:
    for english, french in i18n_fr.FR.items():
        assert set(BLANKS.findall(english)) == set(BLANKS.findall(french)), english
        assert french.strip(), english


def test_no_french_sentence_without_use(app: Flask) -> None:
    source = "\n".join(p.read_text(encoding="utf-8") for p in ROOT.rglob("*") if p.suffix in (".py", ".html") and p.name != "i18n_fr.py")
    used = sentences(app)
    unused = [text for text in i18n_fr.FR if text not in used and text not in source]
    assert unused == []


def test_french_typography() -> None:
    for english, french in i18n_fr.FR.items():
        assert not re.search(r"[^\u00a0\u202f\s] ?[;!?](?:\s|$)", re.sub(r"https?://\S+", "", french)) or re.search(r"[\u00a0\u202f][;!?]", french), (english, french)
        assert "'" not in re.sub(r"`[^`]*`", "", french), french


def test_every_refusal_can_be_explained() -> None:
    raised = set()
    for path in ROOT.rglob("*.py"):
        raised |= set(re.findall(r'Refused\(\s*"(\w+)"', path.read_text(encoding="utf-8")))
        raised |= {a for pair in re.findall(r'Refused\(\s*"(\w+)" if [^)]*? else "(\w+)"', path.read_text(encoding="utf-8")) for a in pair}
    assert raised <= set(explain.REFUSED), raised - set(explain.REFUSED)
    files = set()
    for path in (ROOT / "readers").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        files |= set(re.findall(r'ReadError\(\s*"(\w+)"', text)) | set(re.findall(r'"error": "(\w+)"', text))
    assert files <= set(explain.FILES), files - set(explain.FILES)


@pytest.mark.parametrize(("header", "expected"), [("fr-FR,fr;q=0.9,en;q=0.8", "fr"), ("de-DE,de;q=0.9,fr;q=0.5", "fr"), ("de,ja", "en"), ("", "en"), ("en;q=0.2,fr;q=0.9", "fr"), ("x;q=zz", "en")])
def test_the_language_of_the_browser(header: str, expected: str) -> None:
    assert i18n.best(header) == expected


def test_every_plan_has_a_price_and_a_name() -> None:
    assert list(books.PLANS) == list(public.PRICES) == list(view.PLAN_NAMES)
