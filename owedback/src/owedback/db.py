"""SQLite storage: one file, exact amounts (integers, in millionths), one company never sees another."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE users (
    id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE, name TEXT NOT NULL DEFAULT '', password TEXT NOT NULL, locale TEXT NOT NULL DEFAULT 'en',
    digest INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL, verified_at TEXT, last_login_at TEXT);
CREATE TABLE workspaces (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, currency TEXT NOT NULL DEFAULT 'EUR', country TEXT NOT NULL DEFAULT '', vat_ids TEXT NOT NULL DEFAULT '',
    signature TEXT NOT NULL DEFAULT '', endpoint TEXT NOT NULL DEFAULT '', payment TEXT NOT NULL DEFAULT 'none', follow_days INTEGER NOT NULL DEFAULT 5,
    tolerance INTEGER NOT NULL DEFAULT 1000000, smallest INTEGER NOT NULL DEFAULT 1000000, creep INTEGER NOT NULL DEFAULT 5000000,
    plan TEXT NOT NULL DEFAULT 'free', plan_status TEXT NOT NULL DEFAULT '', plan_until TEXT, stripe_customer TEXT, stripe_subscription TEXT,
    is_demo INTEGER NOT NULL DEFAULT 0, expires_at TEXT, disputes INTEGER NOT NULL DEFAULT 0, digest_on TEXT, created_at TEXT NOT NULL);
CREATE TABLE members (
    workspace_id INTEGER NOT NULL REFERENCES workspaces ON DELETE CASCADE, user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('owner', 'member', 'viewer')), created_at TEXT NOT NULL, PRIMARY KEY (workspace_id, user_id));
CREATE INDEX members_user ON members (user_id);
CREATE TABLE sessions (
    token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE, workspace_id INTEGER REFERENCES workspaces ON DELETE SET NULL,
    csrf TEXT NOT NULL, agent TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, seen_at TEXT NOT NULL, expires_at TEXT NOT NULL);
CREATE INDEX sessions_user ON sessions (user_id);
CREATE TABLE resets (
    token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE, purpose TEXT NOT NULL DEFAULT 'password', expires_at TEXT NOT NULL);
CREATE TABLE invitations (
    id INTEGER PRIMARY KEY, workspace_id INTEGER NOT NULL REFERENCES workspaces ON DELETE CASCADE, email TEXT NOT NULL, role TEXT NOT NULL,
    token_hash TEXT NOT NULL UNIQUE, invited_by INTEGER REFERENCES users ON DELETE SET NULL, created_at TEXT NOT NULL, expires_at TEXT NOT NULL);
CREATE TABLE api_tokens (
    id INTEGER PRIMARY KEY, workspace_id INTEGER NOT NULL REFERENCES workspaces ON DELETE CASCADE, name TEXT NOT NULL, prefix TEXT NOT NULL,
    token_hash TEXT NOT NULL UNIQUE, created_by INTEGER REFERENCES users ON DELETE SET NULL, created_at TEXT NOT NULL, last_used_at TEXT);
CREATE TABLE suppliers (
    id INTEGER PRIMARY KEY, workspace_id INTEGER NOT NULL REFERENCES workspaces ON DELETE CASCADE, name TEXT NOT NULL, vat_id TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '', phone TEXT NOT NULL DEFAULT '', language TEXT NOT NULL DEFAULT '', endpoint TEXT NOT NULL DEFAULT '',
    note TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL);
CREATE INDEX suppliers_workspace ON suppliers (workspace_id, name);
CREATE TABLE supplier_keys (
    workspace_id INTEGER NOT NULL REFERENCES workspaces ON DELETE CASCADE, key TEXT NOT NULL,
    supplier_id INTEGER NOT NULL REFERENCES suppliers ON DELETE CASCADE, PRIMARY KEY (workspace_id, key));
CREATE TABLE supplier_ibans (
    supplier_id INTEGER NOT NULL REFERENCES suppliers ON DELETE CASCADE, iban TEXT NOT NULL, confirmed_by INTEGER REFERENCES users ON DELETE SET NULL,
    created_at TEXT NOT NULL, PRIMARY KEY (supplier_id, iban));
CREATE TABLE items (
    id INTEGER PRIMARY KEY, supplier_id INTEGER NOT NULL REFERENCES suppliers ON DELETE CASCADE, name TEXT NOT NULL, sku TEXT NOT NULL DEFAULT '',
    tolerance INTEGER, created_at TEXT NOT NULL);
CREATE INDEX items_supplier ON items (supplier_id);
CREATE TABLE item_keys (
    supplier_id INTEGER NOT NULL REFERENCES suppliers ON DELETE CASCADE, key TEXT NOT NULL, item_id INTEGER NOT NULL REFERENCES items ON DELETE CASCADE,
    PRIMARY KEY (supplier_id, key));
CREATE INDEX item_keys_item ON item_keys (item_id);
CREATE TABLE agreed_prices (
    id INTEGER PRIMARY KEY, item_id INTEGER NOT NULL REFERENCES items ON DELETE CASCADE, price INTEGER NOT NULL, valid_from TEXT,
    note TEXT NOT NULL DEFAULT '', created_by INTEGER REFERENCES users ON DELETE SET NULL, created_at TEXT NOT NULL);
CREATE INDEX agreed_item ON agreed_prices (item_id);
CREATE TABLE documents (
    id INTEGER PRIMARY KEY, workspace_id INTEGER NOT NULL REFERENCES workspaces ON DELETE CASCADE, filename TEXT NOT NULL, sha256 TEXT NOT NULL,
    size INTEGER NOT NULL, kind TEXT NOT NULL, source TEXT NOT NULL, status TEXT NOT NULL, error TEXT NOT NULL DEFAULT '', detail TEXT NOT NULL DEFAULT '',
    reader TEXT NOT NULL DEFAULT '', uploaded_by INTEGER REFERENCES users ON DELETE SET NULL, created_at TEXT NOT NULL, UNIQUE (workspace_id, sha256));
CREATE TABLE invoices (
    id INTEGER PRIMARY KEY, workspace_id INTEGER NOT NULL REFERENCES workspaces ON DELETE CASCADE, supplier_id INTEGER NOT NULL REFERENCES suppliers,
    document_id INTEGER REFERENCES documents ON DELETE SET NULL, kind TEXT NOT NULL, number TEXT NOT NULL, issue_date TEXT, due_date TEXT,
    currency TEXT NOT NULL, net_total INTEGER, vat_total INTEGER, gross_total INTEGER, payable INTEGER, reading TEXT NOT NULL, source TEXT NOT NULL,
    content TEXT NOT NULL DEFAULT '', data TEXT NOT NULL, void INTEGER NOT NULL DEFAULT 0, paid_at TEXT,
    dispute_id INTEGER REFERENCES disputes ON DELETE SET NULL, created_at TEXT NOT NULL);
CREATE INDEX invoices_workspace ON invoices (workspace_id, issue_date);
CREATE INDEX invoices_supplier ON invoices (supplier_id, issue_date);
CREATE INDEX invoices_document ON invoices (document_id);
CREATE TABLE lines (
    id INTEGER PRIMARY KEY, invoice_id INTEGER NOT NULL REFERENCES invoices ON DELETE CASCADE, item_id INTEGER REFERENCES items ON DELETE SET NULL,
    position INTEGER NOT NULL, description TEXT NOT NULL, quantity INTEGER, unit TEXT NOT NULL DEFAULT '', price INTEGER, list_price INTEGER, net INTEGER,
    vat_rate INTEGER, UNIQUE (invoice_id, position));
CREATE INDEX lines_item ON lines (item_id);
CREATE TABLE findings (
    id INTEGER PRIMARY KEY, invoice_id INTEGER NOT NULL REFERENCES invoices ON DELETE CASCADE, position INTEGER, code TEXT NOT NULL, level TEXT NOT NULL,
    amount INTEGER, facts TEXT NOT NULL DEFAULT '{}', status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'accepted', 'disputed', 'settled')),
    manual INTEGER NOT NULL DEFAULT 0, dispute_id INTEGER REFERENCES disputes ON DELETE SET NULL, decided_by INTEGER REFERENCES users ON DELETE SET NULL,
    decided_at TEXT, created_at TEXT NOT NULL);
CREATE INDEX findings_invoice ON findings (invoice_id);
CREATE INDEX findings_dispute ON findings (dispute_id);
CREATE TABLE disputes (
    id INTEGER PRIMARY KEY, workspace_id INTEGER NOT NULL REFERENCES workspaces ON DELETE CASCADE, supplier_id INTEGER NOT NULL REFERENCES suppliers,
    number INTEGER NOT NULL, status TEXT NOT NULL CHECK (status IN ('draft', 'waiting', 'promised', 'recovered', 'partial', 'refused', 'dropped')),
    language TEXT NOT NULL, payment TEXT NOT NULL DEFAULT '', currency TEXT NOT NULL, claimed INTEGER NOT NULL DEFAULT 0, recovered INTEGER NOT NULL DEFAULT 0, sent_on TEXT, next_on TEXT,
    reminders INTEGER NOT NULL DEFAULT 0, closed_on TEXT, created_by INTEGER REFERENCES users ON DELETE SET NULL, created_at TEXT NOT NULL,
    UNIQUE (workspace_id, number));
CREATE INDEX disputes_supplier ON disputes (supplier_id);
CREATE TABLE dispute_events (
    id INTEGER PRIMARY KEY, dispute_id INTEGER NOT NULL REFERENCES disputes ON DELETE CASCADE, kind TEXT NOT NULL, day TEXT NOT NULL, amount INTEGER,
    invoice_id INTEGER REFERENCES invoices ON DELETE SET NULL, text TEXT NOT NULL DEFAULT '', user_id INTEGER REFERENCES users ON DELETE SET NULL,
    created_at TEXT NOT NULL);
CREATE INDEX events_dispute ON dispute_events (dispute_id);
CREATE TABLE audit_log (
    id INTEGER PRIMARY KEY, workspace_id INTEGER REFERENCES workspaces ON DELETE CASCADE, user_id INTEGER REFERENCES users ON DELETE SET NULL,
    action TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '', at TEXT NOT NULL);
CREATE INDEX audit_workspace ON audit_log (workspace_id, id);
CREATE TABLE usage (
    workspace_id INTEGER NOT NULL REFERENCES workspaces ON DELETE CASCADE, month TEXT NOT NULL, invoices INTEGER NOT NULL DEFAULT 0,
    ai_pages INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (workspace_id, month));
CREATE TABLE hits (key TEXT NOT NULL, slot INTEGER NOT NULL, count INTEGER NOT NULL, PRIMARY KEY (key, slot));
CREATE TABLE stripe_events (id TEXT PRIMARY KEY, received_at TEXT NOT NULL);
"""
MIGRATIONS = [
    SCHEMA,
    # scans and photos may be sent to the AI; times it was asked for a file without answering
    "ALTER TABLE workspaces ADD COLUMN ai INTEGER NOT NULL DEFAULT 1; ALTER TABLE documents ADD COLUMN tries INTEGER NOT NULL DEFAULT 0",
    # who reads a scan that waits: this computer (here) or the AI (ai). Before this column, only the AI did
    "ALTER TABLE documents ADD COLUMN step TEXT NOT NULL DEFAULT 'ai'",
    # what the owner of a business says of a problem during a trial with real invoices (see trial.py)
    "ALTER TABLE findings ADD COLUMN verdict TEXT NOT NULL DEFAULT ''",
    # several photos, one invoice: the file that holds it, the place of each page, a person said they are not together, and what was copied while nothing proves it
    "ALTER TABLE documents ADD COLUMN page_of INTEGER REFERENCES documents ON DELETE CASCADE; ALTER TABLE documents ADD COLUMN page INTEGER NOT NULL DEFAULT 1; "
    "ALTER TABLE documents ADD COLUMN apart INTEGER NOT NULL DEFAULT 0; ALTER TABLE documents ADD COLUMN copies TEXT NOT NULL DEFAULT ''; CREATE INDEX documents_page ON documents (page_of)",
]


def connect(path: Path | str) -> sqlite3.Connection:
    con = sqlite3.connect(path, timeout=10, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA busy_timeout = 10000")
    con.execute("PRAGMA synchronous = NORMAL")
    return con


def prepare(path: Path) -> None:
    """Create the database or bring it up to date."""
    path.parent.mkdir(parents=True, exist_ok=True)
    con = connect(path)
    try:
        con.execute("PRAGMA journal_mode = WAL")
        version = con.execute("PRAGMA user_version").fetchone()[0]
        for number, script in enumerate(MIGRATIONS[version:], version + 1):
            con.executescript(f"BEGIN IMMEDIATE;{script};PRAGMA user_version = {number};COMMIT;")
    finally:
        con.close()


@contextmanager
def write(con: sqlite3.Connection) -> Iterator[None]:
    """All or nothing. Nested calls join the open transaction."""
    if con.in_transaction:
        yield
        return
    con.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        con.execute("ROLLBACK")
        raise
    con.execute("COMMIT")


def one(con: sqlite3.Connection, sql: str, *values: object) -> sqlite3.Row | None:
    return con.execute(sql, values).fetchone()


def every(con: sqlite3.Connection, sql: str, *values: object) -> list[sqlite3.Row]:
    return con.execute(sql, values).fetchall()


def value(con: sqlite3.Connection, sql: str, *values: object) -> object:
    row = con.execute(sql, values).fetchone()
    return None if row is None else row[0]


def add(con: sqlite3.Connection, table: str, **fields: object) -> int:
    names = ", ".join(fields)
    marks = ", ".join("?" * len(fields))
    return con.execute(f"INSERT INTO {table} ({names}) VALUES ({marks})", tuple(fields.values())).lastrowid or 0  # noqa: S608 - names come from the code


def change(con: sqlite3.Connection, table: str, row: int, **fields: object) -> None:
    names = ", ".join(f"{name} = ?" for name in fields)
    con.execute(f"UPDATE {table} SET {names} WHERE id = ?", (*fields.values(), row))  # noqa: S608 - names come from the code


def pack(facts: dict[str, str]) -> str:
    return json.dumps(facts, ensure_ascii=False, separators=(",", ":"))


def unpack(text: str) -> dict[str, str]:
    return json.loads(text) if text else {}
