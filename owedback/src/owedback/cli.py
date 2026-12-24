"""Commands: serve, demo, trial, backup, password, remind, plan."""

from __future__ import annotations

import argparse
import errno
import getpass
import locale
import logging
import secrets
import socket
import sqlite3
import sys
import tempfile
import threading
import webbrowser
from importlib.util import find_spec
from pathlib import Path

from . import __version__, accounts, db, jobs, scans
from .books import PLANS, Refused
from .config import Config, folder_of, from_environment
from .dates import now, today
from .i18n import translate


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="owedback", description="Supplier invoices, checked and chased.")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--data", type=Path, default=None, help="folder of the database and the files (default: OWEDBACK_DATA or ./data)")
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="start the application")
    demo = commands.add_parser("demo", help="try it on this computer: temporary data, the browser opens by itself")
    for command in (serve, demo):
        command.add_argument("--host", default="127.0.0.1", help="address to listen on (0.0.0.0 inside a container)")
        command.add_argument("--port", type=int, default=8080)
    trial = commands.add_parser("trial", help="check the real invoices of a business on this computer, then erase them")
    trial.add_argument("--port", type=int, default=8080)
    trial.set_defaults(host="127.0.0.1")  # nobody else can connect
    for command in (demo, trial):
        command.add_argument("--no-browser", action="store_true")
    backup = commands.add_parser("backup", help="copy the database while it runs")
    backup.add_argument("target", type=Path, nargs="?", help="file to write (default: data/backups/owedback-DATE.db)")
    password = commands.add_parser("password", help="give a person a new password")
    password.add_argument("email")
    plan = commands.add_parser("plan", help="give a company a plan without a payment")
    plan.add_argument("email", help="address of its owner")
    plan.add_argument("plan", choices=list(PLANS))
    commands.add_parser("remind", help="run the cleaning and today's e-mails now")
    options = parser.parse_args(arguments)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    try:
        return {"serve": _serve, "demo": _demo, "trial": _trial, "backup": _backup, "password": _password, "plan": _plan, "remind": _remind}[options.command](options)
    except KeyboardInterrupt:
        print()
        return 0


def _serve(options: argparse.Namespace) -> int:
    return _listen(options, from_environment(options.data))


def _demo(options: argparse.Namespace) -> int:
    with tempfile.TemporaryDirectory(prefix="owedback-", ignore_cleanup_errors=True) as folder:
        config = from_environment(Path(folder), url=f"http://{options.host}:{options.port}")
        return _listen(options, config, f"{config.url}/?demo", f"Owedback: {config.url}", say("Temporary data, deleted when you stop it with Ctrl+C."))


def _trial(options: argparse.Namespace) -> int:
    """Real invoices wait in a folder of this computer until the trial is finished on its page. Nothing leaves: no AI, no e-mail, no payment."""
    folder, key = folder_of(options.data) / "trial", secrets.token_urlsafe(24)
    config = from_environment(folder, url=f"http://{options.host}:{options.port}", trial=key, signup=False, proxies=0, smtp_host="", anthropic_key="", stripe_key="")
    link = f"{config.url}/trial/{key}"
    return _listen(
        options, config, link, say("Trial with real invoices"), link,
        say("They stay in {folder}, on this computer only, until you finish the trial on its page.", folder=folder), say("To stop: Ctrl+C. The same command goes on where you left."),
    )


def say(text: str, **values: object) -> str:
    """A sentence for the person in front of this computer, in its language."""
    return translate(text, "fr" if (locale.getlocale()[0] or "").lower().startswith("fr") else "en", **values)


def _listen(options: argparse.Namespace, config: Config, page: str = "", *lines: str) -> int:
    """`page`: what the browser opens. `lines`: what the window says."""
    if config.ai and not (find_spec("anthropic") and find_spec("PIL")):
        print("ANTHROPIC_API_KEY is set, but the part that asks the AI is not installed. Install it with: uv sync --extra scans --extra ai", file=sys.stderr)
        return 1
    try:
        # taken before anything else: a browser that comes early waits, and a second start stops before it touches what the first one is reading
        door = socket.create_server((options.host, options.port), family=socket.AF_INET6 if ":" in options.host else socket.AF_INET)
    except OSError as problem:
        told = say(
            "Owedback cannot open at {address}. If it is already open in another window, use that one. If not, another program may have this address: add --port {port} to your command.",
            address=f"http://{options.host}:{options.port}", port=options.port + 1,
        )
        print(told if problem.errno == errno.EADDRINUSE else f"{told} ({problem.strerror})", file=sys.stderr)
        return 1
    if lines:
        print("", *(f"  {line}" for line in lines), "", sep="\n", flush=True)
    if page and not options.no_browser:
        threading.Thread(target=webbrowser.open, args=(page,), daemon=True).start()

    from waitress import serve

    from .web import create_app

    app = create_app(config)
    jobs.Clock(config).start()
    if config.anthropic_key and not config.ai:
        print("ANTHROPIC_API_KEY is set without OWEDBACK_AI_MODEL: the AI will not be asked.", file=sys.stderr)
    if not (config.scanner or config.ai):
        told = say("Scans and photos are kept but not read. To read them on this computer (70 MB to download, free), use this command:")
        print(f"{told} uv run --extra scans owedback {options.command}", file=sys.stderr)
    scans.start(config)
    # behind another server, its headers say who the visitor is and that the connection is safe: without this they are removed
    serve(app, sockets=[door], threads=8, ident=None, max_request_body_size=70 * 1024 * 1024, clear_untrusted_proxy_headers=not config.proxies)
    return 0


def _backup(options: argparse.Namespace) -> int:
    config = from_environment(options.data)
    if not config.database.exists():
        print(f"No database in {config.data}", file=sys.stderr)
        return 1
    target = options.target or config.data / "backups" / f"owedback-{today()}.db"
    target.parent.mkdir(parents=True, exist_ok=True)
    source, copy = db.connect(config.database), sqlite3.connect(target)
    try:
        source.backup(copy)
        state = copy.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        copy.close()
        source.close()
    print(f"{target} ({target.stat().st_size // 1024} KB, check: {state}). The original files are in {config.files}: copy that folder too.")
    return 0 if state == "ok" else 1


def _password(options: argparse.Namespace) -> int:
    config = from_environment(options.data)
    db.prepare(config.database)
    con = db.connect(config.database)
    try:
        user_id = db.value(con, "SELECT id FROM users WHERE email = ?", options.email.strip().lower())
        if user_id is None:
            print("Nobody has this address.", file=sys.stderr)
            return 1
        accounts.set_password(con, user_id, getpass.getpass("New password: "))
    except Refused as problem:
        print(problem.code, file=sys.stderr)
        return 1
    finally:
        con.close()
    print("Done. Every open session of this person was closed.")
    return 0


def _plan(options: argparse.Namespace) -> int:
    config = from_environment(options.data)
    db.prepare(config.database)
    con = db.connect(config.database)
    try:
        done = con.execute(
            "UPDATE workspaces SET plan = ?, plan_status = 'given' WHERE is_demo = 0 AND id IN (SELECT m.workspace_id FROM members m JOIN users u ON u.id = m.user_id WHERE u.email = ? AND m.role = 'owner')",
            (options.plan, options.email.strip().lower()),
        ).rowcount
    finally:
        con.close()
    print(f"{done} company changed to {options.plan} on {now()}." if done else "Nobody with this address owns a company.")
    return 0 if done else 1


def _remind(options: argparse.Namespace) -> int:
    config = from_environment(options.data)
    db.prepare(config.database)
    sent = jobs.run(config, at_once=True)
    print(f"{sent} e-mail(s) sent." if config.mail else "E-mail is not configured (SMTP_HOST and MAIL_FROM): only the cleaning was done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
