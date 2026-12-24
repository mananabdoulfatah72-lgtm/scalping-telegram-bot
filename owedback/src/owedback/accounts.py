"""People, companies, sessions, invitations, access tokens and rate limits.

Passwords are kept as scrypt digests. Session, invitation, reset and access tokens are random 32-byte values: the database only
holds their SHA-256, so a stolen copy opens nothing.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import shutil
import sqlite3
import time
from base64 import b64decode, b64encode
from pathlib import Path

from . import db
from .books import Refused, log, plan_of
from .dates import later, now
from .matching import tax_id

EMAIL = re.compile(r"^[^@\s\"'<>(),;:\\]{1,64}@[A-Za-z0-9](?:[A-Za-z0-9.-]{0,200})\.[A-Za-z]{2,24}$")
ROLES = ("owner", "member", "viewer")
SESSION_DAYS = 30
_N, _R, _P = 2**15, 8, 1
_COMMON = {"password", "123456789", "1234567890", "motdepasse", "qwertyuiop", "azertyuiop", "0123456789", "password123", "11111111111"}


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# --- passwords ------------------------------------------------------------------------------------------------------------


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    key = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, maxmem=64 * 1024 * 1024)
    return f"scrypt${_N}${_R}${_P}${b64encode(salt).decode()}${b64encode(key).decode()}"


def password_ok(password: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, key = stored.split("$")
        found = hashlib.scrypt(password.encode(), salt=b64decode(salt), n=int(n), r=int(r), p=int(p), maxmem=64 * 1024 * 1024)
    except (ValueError, MemoryError):
        return False
    return hmac.compare_digest(found, b64decode(key))


_NOBODY = hash_password(secrets.token_hex(16))


def check_password(password: str, email: str = "") -> None:
    if len(password) < 10 or len(password) > 200:
        raise Refused("password_short")
    plain = password.lower()
    if plain in _COMMON or len(set(plain)) < 4 or (email and plain in (email, email.partition("@")[0])):
        raise Refused("password_weak")


# --- people ---------------------------------------------------------------------------------------------------------------


def clean_email(text: str) -> str:
    email = text.strip().lower()
    if not EMAIL.match(email) or ".." in email:
        raise Refused("bad_email")
    return email


def sign_up(con: sqlite3.Connection, email: str, password: str, company: str, locale: str = "en", country: str = "", currency: str = "EUR", name: str = "") -> tuple[int, int]:
    """A person and their first company."""
    email = clean_email(email)
    check_password(password, email)
    company = " ".join(company.split())[:120]
    if not company:
        raise Refused("company_missing")
    secret = hash_password(password)
    with db.write(con):
        if db.one(con, "SELECT 1 FROM users WHERE email = ?", email):
            raise Refused("email_taken")
        user_id = db.add(con, "users", email=email, name=name.strip()[:80], password=secret, locale=locale, created_at=now())
        ws_id = new_company(con, user_id, company, country, currency)
    return user_id, ws_id


def new_company(con: sqlite3.Connection, user_id: int, name: str, country: str = "", currency: str = "EUR", **more: object) -> int:
    ws_id = db.add(con, "workspaces", name=name, country=country.upper()[:2], currency=currency.upper()[:3], signature=name, created_at=now(), **more)
    db.add(con, "members", workspace_id=ws_id, user_id=user_id, role="owner", created_at=now())
    log(con, ws_id, user_id, "company_created", name)
    return ws_id


def add_company(con: sqlite3.Connection, user_id: int, plan_ws: sqlite3.Row, name: str, country: str, currency: str) -> int:
    """Another company for an accountant or a group, inside the limit of the plan that pays for it."""
    name = " ".join(name.split())[:120]
    if not name:
        raise Refused("company_missing")
    owned = db.value(con, "SELECT COUNT(*) FROM members WHERE user_id = ? AND role = 'owner'", user_id)
    if owned >= plan_of(plan_ws)["companies"]:
        raise Refused("plan_companies", limit=plan_of(plan_ws)["companies"])
    with db.write(con):
        return new_company(con, user_id, name, country, currency, plan=plan_ws["plan"], plan_status="shared", stripe_subscription=plan_ws["stripe_subscription"])


def sign_in(con: sqlite3.Connection, email: str, password: str) -> sqlite3.Row:
    row = db.one(con, "SELECT * FROM users WHERE email = ?", email.strip().lower())
    good = password_ok(password, row["password"] if row else _NOBODY)
    if row is None or not good:
        raise Refused("bad_login")
    db.change(con, "users", row["id"], last_login_at=now())
    return row


def set_password(con: sqlite3.Connection, user_id: int, password: str, keep: str = "") -> None:
    """Change the password and close every other session."""
    row = db.one(con, "SELECT email FROM users WHERE id = ?", user_id)
    check_password(password, row["email"] if row else "")
    secret = hash_password(password)
    with db.write(con):
        db.change(con, "users", user_id, password=secret)
        con.execute("DELETE FROM sessions WHERE user_id = ? AND token_hash != ?", (user_id, digest(keep) if keep else ""))
        con.execute("DELETE FROM resets WHERE user_id = ? AND purpose = 'password'", (user_id,))


def start_reset(con: sqlite3.Connection, email: str) -> str | None:
    """A one-hour token, or None when nobody has this address (the page says the same thing in both cases)."""
    user_id = db.value(con, "SELECT id FROM users WHERE email = ?", email.strip().lower())
    return _link(con, user_id, "password", hours=1) if user_id else None


def start_confirmation(con: sqlite3.Connection, user_id: int) -> str:
    return _link(con, user_id, "email", days=7)


def _link(con: sqlite3.Connection, user_id: int, purpose: str, **span: float) -> str:
    token = secrets.token_urlsafe(32)
    with db.write(con):
        con.execute("DELETE FROM resets WHERE user_id = ? AND purpose = ?", (user_id, purpose))
        db.add(con, "resets", token_hash=digest(token), user_id=user_id, purpose=purpose, expires_at=later(**span))
    return token


def reset_owner(con: sqlite3.Connection, token: str, purpose: str = "password") -> int | None:
    return db.value(con, "SELECT user_id FROM resets WHERE token_hash = ? AND purpose = ? AND expires_at > ?", digest(token), purpose, now())


def confirm_email(con: sqlite3.Connection, token: str) -> bool:
    """The person opened the link sent to this address."""
    user_id = reset_owner(con, token, "email")
    if user_id is None:
        return False
    with db.write(con):
        db.change(con, "users", user_id, verified_at=now())
        con.execute("DELETE FROM resets WHERE token_hash = ?", (digest(token),))
    return True


# --- sessions -------------------------------------------------------------------------------------------------------------


def open_session(con: sqlite3.Connection, user_id: int, ws_id: int | None = None, agent: str = "", hours: int = SESSION_DAYS * 24) -> str:
    token = secrets.token_urlsafe(32)
    if ws_id is None:
        ws_id = db.value(con, "SELECT workspace_id FROM members WHERE user_id = ? ORDER BY created_at, workspace_id LIMIT 1", user_id)
    with db.write(con):
        db.add(
            con, "sessions", token_hash=digest(token), user_id=user_id, workspace_id=ws_id, csrf=secrets.token_urlsafe(24), agent=agent[:200], created_at=now(), seen_at=now(),
            expires_at=later(hours=hours),
        )
    return token


def session(con: sqlite3.Connection, token: str) -> sqlite3.Row | None:
    row = db.one(
        con, "SELECT s.*, u.email, u.name, u.locale, u.digest, u.verified_at FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash = ? AND s.expires_at > ?", digest(token), now()
    )
    if row and row["seen_at"][:13] != now()[:13]:
        con.execute("UPDATE sessions SET seen_at = ? WHERE token_hash = ?", (now(), row["token_hash"]))
    return row


def close_session(con: sqlite3.Connection, token: str) -> None:
    con.execute("DELETE FROM sessions WHERE token_hash = ?", (digest(token),))


def company_of(con: sqlite3.Connection, user_id: int, ws_id: int | None) -> sqlite3.Row | None:
    """The company with the role of this person in it. None when the person is not a member."""
    return db.one(con, "SELECT w.*, m.role FROM workspaces w JOIN members m ON m.workspace_id = w.id WHERE w.id = ? AND m.user_id = ?", ws_id, user_id)


def companies_of(con: sqlite3.Connection, user_id: int) -> list[sqlite3.Row]:
    return db.every(con, "SELECT w.*, m.role FROM workspaces w JOIN members m ON m.workspace_id = w.id WHERE m.user_id = ? ORDER BY w.name COLLATE NOCASE", user_id)


# --- team -----------------------------------------------------------------------------------------------------------------


def invite(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int, email: str, role: str) -> str:
    """A link valid for seven days. It is shown once, to be sent by the person who invites."""
    email = clean_email(email)
    if role not in ROLES:
        raise Refused("bad_role")
    if db.one(con, "SELECT 1 FROM members m JOIN users u ON u.id = m.user_id WHERE m.workspace_id = ? AND u.email = ?", ws["id"], email):
        raise Refused("already_member")
    with db.write(con):
        con.execute("DELETE FROM invitations WHERE workspace_id = ? AND (email = ? OR expires_at < ?)", (ws["id"], email, now()))
        people = db.value(con, "SELECT (SELECT COUNT(*) FROM members WHERE workspace_id = ?1) + (SELECT COUNT(*) FROM invitations WHERE workspace_id = ?1)", ws["id"])
        if people >= plan_of(ws)["members"]:
            raise Refused("plan_members", limit=plan_of(ws)["members"])
        token = secrets.token_urlsafe(32)
        db.add(
            con, "invitations", workspace_id=ws["id"], email=email, role=role, token_hash=digest(token), invited_by=user_id, created_at=now(), expires_at=later(days=7)
        )
        log(con, ws["id"], user_id, "invited", f"{email} {role}")
    return token


def invitation(con: sqlite3.Connection, token: str) -> sqlite3.Row | None:
    return db.one(
        con, "SELECT i.*, w.name AS company FROM invitations i JOIN workspaces w ON w.id = i.workspace_id WHERE i.token_hash = ? AND i.expires_at > ?", digest(token), now()
    )


def join(con: sqlite3.Connection, user: sqlite3.Row, token: str) -> int:
    """Only the invited address can use the link."""
    row = invitation(con, token)
    if row is None:
        raise Refused("link_expired")
    if user["email"] != row["email"]:
        raise Refused("other_address", email=row["email"])
    with db.write(con):
        con.execute(
            "INSERT OR IGNORE INTO members (workspace_id, user_id, role, created_at) VALUES (?, ?, ?, ?)", (row["workspace_id"], user["id"], row["role"], now())
        )
        con.execute("DELETE FROM invitations WHERE id = ?", (row["id"],))
        log(con, row["workspace_id"], user["id"], "joined", user["email"])
    return row["workspace_id"]


def join_new(con: sqlite3.Connection, token: str, password: str, name: str, locale: str) -> tuple[int, int]:
    """Accept an invitation without having an account yet."""
    row = invitation(con, token)
    if row is None:
        raise Refused("link_expired")
    if db.one(con, "SELECT 1 FROM users WHERE email = ?", row["email"]):
        raise Refused("email_taken")
    check_password(password, row["email"])
    with db.write(con):
        user_id = db.add(con, "users", email=row["email"], name=name.strip()[:80], password=hash_password(password), locale=locale, created_at=now())
        ws_id = join(con, db.one(con, "SELECT * FROM users WHERE id = ?", user_id), token)
    return user_id, ws_id


def set_role(con: sqlite3.Connection, ws: sqlite3.Row, by: int, user_id: int, role: str) -> None:
    """Change a role, or remove the person when `role` is empty. A company always keeps an owner."""
    row = db.one(con, "SELECT m.*, u.email FROM members m JOIN users u ON u.id = m.user_id WHERE m.workspace_id = ? AND m.user_id = ?", ws["id"], user_id)
    if row is None or (role and role not in ROLES):
        raise Refused("not_found")
    owners = db.value(con, "SELECT COUNT(*) FROM members WHERE workspace_id = ? AND role = 'owner'", ws["id"])
    if row["role"] == "owner" and role != "owner" and owners <= 1:
        raise Refused("last_owner")
    with db.write(con):
        if role:
            con.execute("UPDATE members SET role = ? WHERE workspace_id = ? AND user_id = ?", (role, ws["id"], user_id))
        else:
            con.execute("DELETE FROM members WHERE workspace_id = ? AND user_id = ?", (ws["id"], user_id))
            con.execute("UPDATE sessions SET workspace_id = NULL WHERE workspace_id = ? AND user_id = ?", (ws["id"], user_id))
        log(con, ws["id"], by, "role_changed" if role else "member_removed", f"{row['email']} {role}".strip())


# --- access tokens for other software -----------------------------------------------------------------------------------------


def new_token(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int, name: str) -> str:
    if not plan_of(ws)["api"]:
        raise Refused("plan_api")
    name = " ".join(name.split())[:60]
    if not name:
        raise Refused("name_missing")
    token = "owb_" + secrets.token_urlsafe(32)
    with db.write(con):
        db.add(con, "api_tokens", workspace_id=ws["id"], name=name, prefix=token[:10], token_hash=digest(token), created_by=user_id, created_at=now())
        log(con, ws["id"], user_id, "token_created", name)
    return token


def drop_token(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int, token_id: int) -> None:
    with db.write(con):
        if not con.execute("DELETE FROM api_tokens WHERE id = ? AND workspace_id = ?", (token_id, ws["id"])).rowcount:
            raise Refused("not_found")
        log(con, ws["id"], user_id, "token_removed", str(token_id))


def company_of_token(con: sqlite3.Connection, token: str) -> sqlite3.Row | None:
    row = db.one(con, "SELECT * FROM api_tokens WHERE token_hash = ?", digest(token))
    if row is None:
        return None
    if (row["last_used_at"] or "")[:13] != now()[:13]:
        con.execute("UPDATE api_tokens SET last_used_at = ? WHERE id = ?", (now(), row["id"]))
    ws = db.one(con, "SELECT w.*, 'member' AS role FROM workspaces w WHERE w.id = ?", row["workspace_id"])
    return ws if ws and plan_of(ws)["api"] else None


# --- limits, deletion, housekeeping --------------------------------------------------------------------------------------------


def allow(con: sqlite3.Connection, key: str, limit: int, seconds: int) -> bool:
    """At most `limit` actions per period for this key."""
    slot = int(time.time() // seconds)
    con.execute("INSERT INTO hits (key, slot, count) VALUES (?, ?, 1) ON CONFLICT DO UPDATE SET count = count + 1", (f"{key}/{seconds}", slot))
    return db.value(con, "SELECT count FROM hits WHERE key = ? AND slot = ?", f"{key}/{seconds}", slot) <= limit


def settings(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int, **fields: object) -> None:
    if "vat_ids" in fields:
        fields["vat_ids"] = " ".join(dict.fromkeys(t for part in re.split(r"[,;\n]", str(fields["vat_ids"])) if len(t := tax_id(part)) >= 6))[:300]
    with db.write(con):
        db.change(con, "workspaces", ws["id"], **fields)
        log(con, ws["id"], user_id, "settings_changed", " ".join(k for k, v in fields.items() if ws[k] != v))


def delete_company(con: sqlite3.Connection, ws_id: int, root: Path) -> None:
    """Everything goes: rows and files."""
    with db.write(con):
        for table in ("dispute_events", "findings"):
            owner = "disputes" if table == "dispute_events" else "invoices"
            column = "dispute_id" if table == "dispute_events" else "invoice_id"
            con.execute(f"DELETE FROM {table} WHERE {column} IN (SELECT id FROM {owner} WHERE workspace_id = ?)", (ws_id,))
        con.execute("UPDATE invoices SET dispute_id = NULL WHERE workspace_id = ?", (ws_id,))
        for table in ("disputes", "invoices", "documents", "suppliers"):
            con.execute(f"DELETE FROM {table} WHERE workspace_id = ?", (ws_id,))
        con.execute("DELETE FROM workspaces WHERE id = ?", (ws_id,))
    shutil.rmtree(root / str(ws_id), ignore_errors=True)


def only_owner(con: sqlite3.Connection, user_id: int) -> list[sqlite3.Row]:
    """The companies that would have no owner without this person."""
    return db.every(
        con, "SELECT w.* FROM workspaces w JOIN members m ON m.workspace_id = w.id WHERE m.user_id = ? AND m.role = 'owner' "
        "AND NOT EXISTS (SELECT 1 FROM members o WHERE o.workspace_id = w.id AND o.role = 'owner' AND o.user_id != m.user_id) ORDER BY w.id", user_id,
    )


def delete_person(con: sqlite3.Connection, user_id: int, root: Path) -> None:
    """The account, and every company that has no other owner."""
    for row in only_owner(con, user_id):
        delete_company(con, row["id"], root)
    with db.write(con):
        con.execute("DELETE FROM users WHERE id = ?", (user_id,))


def tidy(con: sqlite3.Connection, root: Path) -> int:
    """Remove expired demonstrations, sessions, links and counters."""
    ended = db.every(con, "SELECT w.id, m.user_id FROM workspaces w LEFT JOIN members m ON m.workspace_id = w.id WHERE w.is_demo = 1 AND w.expires_at < ?", now())
    for row in ended:
        delete_company(con, row["id"], root)
        if row["user_id"]:
            con.execute("DELETE FROM users WHERE id = ? AND email LIKE '%@demo.invalid'", (row["user_id"],))
    with db.write(con):
        con.execute("DELETE FROM sessions WHERE expires_at < ?", (now(),))
        con.execute("DELETE FROM resets WHERE expires_at < ?", (now(),))
        con.execute("DELETE FROM invitations WHERE expires_at < ?", (now(),))
        con.execute("DELETE FROM hits WHERE slot * CAST(substr(key, instr(key, '/') + 1) AS INTEGER) < ?", (int(time.time()) - 2 * 86400,))
    return len(ended)
