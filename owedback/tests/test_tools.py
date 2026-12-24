"""The commands, the free comparison, the demonstration, the settings, and the small functions everything relies on."""

from __future__ import annotations

import os
import re
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from decimal import Decimal as D
from pathlib import Path

import pytest
from conftest import csv_invoice

from owedback import __version__, accounts, cli, compare, db, demo, readers, samples
from owedback.config import from_environment
from owedback.dates import show_day, today, working_days
from owedback.money import from_micros, micros, parse_number, show_money, show_percent

# --- commands


@pytest.fixture
def data(tmp_path: Path) -> Path:
    folder = tmp_path / "data"
    config = from_environment(folder)
    db.prepare(config.database)
    con = db.connect(config.database)
    accounts.sign_up(con, "camille@example.org", "correct horse battery", "Boulangerie du Port", "en", "FR")
    con.close()
    return folder


def run(data: Path, *words: str) -> int:
    return cli.main(["--data", str(data), *words])


def test_backup_is_a_complete_copy(data: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(data, "backup") == 0
    copy = data / "backups" / f"owedback-{today()}.db"
    con = sqlite3.connect(copy)
    assert con.execute("SELECT email FROM users").fetchall() == [("camille@example.org",)]
    con.close()
    assert "check: ok" in capsys.readouterr().out
    assert run(data, "backup", str(data / "elsewhere" / "mine.db")) == 0 and (data / "elsewhere" / "mine.db").exists()
    assert run(data / "nothing", "backup") == 1 and not (data / "nothing" / "owedback.db").exists()


def test_password_and_plan(data: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    con = db.connect(data / "owedback.db")
    user_id = db.value(con, "SELECT id FROM users")
    accounts.open_session(con, user_id)
    monkeypatch.setattr("getpass.getpass", lambda _: "a much better phrase")
    assert run(data, "password", " Camille@Example.org ") == 0
    assert accounts.sign_in(con, "camille@example.org", "a much better phrase")["id"] == user_id and db.value(con, "SELECT COUNT(*) FROM sessions") == 0
    monkeypatch.setattr("getpass.getpass", lambda _: "short")
    assert run(data, "password", "camille@example.org") == 1 and run(data, "password", "nobody@example.org") == 1
    assert run(data, "plan", "camille@example.org", "firm") == 0 and db.value(con, "SELECT plan FROM workspaces") == "firm"
    assert run(data, "plan", "nobody@example.org", "pro") == 1
    with pytest.raises(SystemExit):
        run(data, "plan", "camille@example.org", "gold")
    con.close()
    capsys.readouterr()
    assert run(data, "remind") == 0 and "not configured" in capsys.readouterr().out


def free_port() -> int:
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        return free.getsockname()[1]


@contextmanager
def served(folder: Path, **settings: str) -> Iterator[int]:
    """The real program, on a free port."""
    port = free_port()
    server = subprocess.Popen(
        [sys.executable, "-m", "owedback", "--data", str(folder), "serve", "--port", str(port)], env=os.environ | settings, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    try:
        for _ in range(100):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as answer:
                    assert answer.status == 200
                break
            except OSError:
                time.sleep(0.1)
        else:
            pytest.fail("the server did not start")
        yield port
    finally:
        server.terminate()
        server.wait(10)


def test_the_program_starts_answers_and_says_its_version(tmp_path: Path) -> None:
    said = subprocess.run([sys.executable, "-m", "owedback", "--version"], capture_output=True, text=True, check=True).stdout
    assert said.strip() == __version__
    with served(tmp_path) as port, urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as page:
        assert "Owedback" in page.read().decode()


def test_a_second_start_says_that_the_first_is_there_and_touches_nothing(tmp_path: Path) -> None:
    """Windows lets two programs share an address without a word, unless one asks for it alone. And a file being read must not be taken for a file left by a crash."""
    with served(tmp_path) as port:
        con = db.connect(tmp_path / "owedback.db")
        accounts.sign_up(con, "camille@example.org", "correct horse battery", "Boulangerie du Port", "en", "FR")
        db.add(con, "documents", workspace_id=1, filename="a.jpg", sha256="0", size=1, kind="picture", source="upload", status="reading", step="here", created_at="2026-10-05")
        second = subprocess.run([sys.executable, "-m", "owedback", "--data", str(tmp_path), "serve", "--port", str(port)], capture_output=True, text=True, timeout=30, check=False)
        assert second.returncode == 1 and f"--port {port + 1}" in second.stderr
        assert tuple(db.one(con, "SELECT status, tries FROM documents")) == ("reading", 0)
        con.close()


@pytest.mark.parametrize("behind", [True, False])
def test_the_visitor_is_known_behind_another_server_and_cannot_lie_without_one(tmp_path: Path, behind: bool) -> None:
    told = {"X-Forwarded-For": "198.51.100.7", "X-Forwarded-Proto": "https", "X-Forwarded-Host": "app.example"}
    with served(tmp_path, OWEDBACK_PROXIES="1" if behind else "0") as port:
        with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/", headers=told), timeout=5) as page:
            assert ("Strict-Transport-Security" in page.headers) == behind
        with pytest.raises(urllib.error.HTTPError):  # a wrong password, counted for the right visitor
            urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/sign-in", headers=told, data=b"email=a@example.org&password=wrong-password"), timeout=5)
    con = db.connect(tmp_path / "owedback.db")
    seen = {row["key"].split(":")[1].split("/")[0] for row in db.every(con, "SELECT key FROM hits WHERE key LIKE 'post:%'")}
    con.close()
    assert seen == {"198.51.100.7" if behind else "127.0.0.1"}


# --- settings


def test_settings_from_the_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    plain = from_environment(tmp_path)
    assert (plain.mail, plain.ai, plain.billing, plain.https) == (False, False, False, False)
    key = tmp_path / "secret.key"
    assert len(plain.secret) == 64 and from_environment(tmp_path).secret == plain.secret
    if sys.platform != "win32":
        assert key.stat().st_mode & 0o077 == 0  # nobody else on the computer can read it
    for name, value in {
        "OWEDBACK_URL": "https://app.example/", "STRIPE_SECRET_KEY": "sk_x", "STRIPE_WEBHOOK_SECRET": "whsec_x", "STRIPE_PRICE_PRO": "price_x", "SMTP_HOST": "mail.example", "MAIL_FROM": "a@app.example",
        "SMTP_PASSWORD": "very private", "OWEDBACK_SIGNUP": "closed",
    }.items():
        monkeypatch.setenv(name, value)
    full = from_environment(tmp_path)
    assert (full.url, full.https, full.billing, full.mail, full.signup, full.stripe_prices) == ("https://app.example", True, True, True, False, (("pro", "price_x"),))
    assert "very private" not in repr(full) and "sk_x" not in repr(full) and "whsec_x" not in repr(full) and full.secret not in repr(full)


# --- the free comparison and the demonstration


def test_the_comparison_finds_the_same_on_paper_and_in_the_electronic_file() -> None:
    before, after = samples.pair("en")
    results = []
    for write in (samples.pdf, samples.ubl):
        found, lines = compare.compare(readers.read(write(before), "a")[0], readers.read(write(after), "b")[0])
        assert lines >= 3
        results.append(sorted((f.code, f.amount) for f in found))
    assert results[0] == results[1] and len(results[0]) == 4 and sum(a for _, a in results[0] if a) == D("34.25")


def test_two_suppliers_are_not_compared() -> None:
    one, two = (readers.read(csv_invoice(n, "2026-11-02", (s, d, 1, "2"), supplier=who), "a.csv")[0] for n, s, d, who in (("1", "A", "Flour", "Mill SA"), ("2", "B", "Paper", "Print SAS")))
    assert not compare.same_supplier(one, two) and compare.same_supplier(one, one)


@pytest.mark.parametrize("language", ["en", "fr"])
def test_the_demonstration_shows_every_part_of_the_product(tmp_path: Path, language: str) -> None:
    config = from_environment(tmp_path)
    db.prepare(config.database)
    con = db.connect(config.database)
    _, ws_id = demo.create(con, config.files, language)
    count = lambda sql: db.value(con, sql, ws_id)  # noqa: E731
    assert count("SELECT COUNT(*) FROM invoices WHERE workspace_id = ? AND kind = 'invoice'") >= 30 and count("SELECT COUNT(*) FROM invoices WHERE workspace_id = ? AND kind = 'credit'") >= 1
    found = {r["code"] for r in db.every(con, "SELECT DISTINCT f.code FROM findings f JOIN invoices i ON i.id = f.invoice_id WHERE i.workspace_id = ?", ws_id)}
    assert {"price_up", "iban_changed", "new_charge"} <= found
    states = {r["status"] for r in db.every(con, "SELECT DISTINCT status FROM disputes WHERE workspace_id = ?", ws_id)}
    assert states & {"waiting", "promised"} and states & {"recovered", "partial"}
    names = [r["name"] for r in db.every(con, "SELECT name FROM suppliers WHERE workspace_id = ?", ws_id)]
    assert len(names) == 5 and all(n.endswith(("(sample)", "(exemple)")) for n in names)  # nobody can take them for real companies
    assert db.value(con, "SELECT is_demo FROM workspaces WHERE id = ?", ws_id) == 1
    con.close()


# --- numbers and dates


@pytest.mark.parametrize(
    ("text", "mark", "value"),
    [("1,234.56", None, "1234.56"), ("1.234,56", None, "1234.56"), ("1 234,56", None, "1234.56"), ("1'234.50", None, "1234.50"), ("12,5", ",", "12.5"), ("1.234", ",", "1234"), ("1,234", ".", "1234"), ("-3,20", ",", "-3.20"),
     ("(45.00)", ".", "-45.00"), ("12.00-", ".", "-12.00"), ("€ 19.90", ".", "19.90"), ("abc", None, None), ("", None, None), (None, None, None)],
)
def test_numbers_as_people_write_them(text: str | None, mark: str | None, value: str | None) -> None:
    assert parse_number(text, mark) == (None if value is None else D(value))


def test_amounts_are_exact_and_shown_for_each_country() -> None:
    assert from_micros(micros(D("0.1"))) + from_micros(micros(D("0.2"))) == D("0.3") and micros(None) is None
    english, french = (show_money(D("1234.5"), "EUR", x).replace("\u202f", " ").replace("\u00a0", " ") for x in ("en", "fr"))
    assert (english, french) == ("€1,234.50", "1 234,50 €")
    assert show_money(D("1234"), "JPY", "en") == "¥1,234" and "%" in show_percent(D("12.5"), "fr")


def test_working_days_skip_the_week_end() -> None:
    assert working_days(date(2026, 12, 4), 1) == date(2026, 12, 7) and working_days(date(2026, 12, 1), 7) == date(2026, 12, 10)
    assert re.sub(r"\s", " ", show_day(date(2026, 12, 1), "fr")) == "1er décembre 2026" and show_day(None) == "–"
