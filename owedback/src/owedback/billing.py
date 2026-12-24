"""Subscriptions with Stripe, through its public HTTP interface. Card numbers never reach this server."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request

from . import db
from .books import Refused, log
from .config import Config
from .dates import now

logger = logging.getLogger("owedback.billing")
_PAID = {"active", "trialing", "past_due"}


def _call(config: Config, method: str, path: str, fields: dict[str, object] | None = None, key: str = "", gone: bool = False) -> dict:
    """One request to Stripe. With `gone`, something Stripe no longer knows is an empty answer, not a failure."""
    data = urllib.parse.urlencode({k: v for k, v in (fields or {}).items() if v is not None}).encode() if method == "POST" else None
    request = urllib.request.Request(f"{config.stripe_url}/v1/{path}", data=data, method=method)  # noqa: S310 - the address comes from the settings
    request.add_header("Authorization", "Basic " + base64.b64encode(f"{config.stripe_key}:".encode()).decode())
    if key:
        request.add_header("Idempotency-Key", key)
    try:
        with urllib.request.urlopen(request, timeout=20) as answer:  # noqa: S310
            return json.loads(answer.read())
    except (urllib.error.URLError, TimeoutError, ValueError) as problem:
        if gone and isinstance(problem, urllib.error.HTTPError) and problem.code == 404:
            return {}
        detail = problem.read()[:300].decode("utf-8", "replace") if isinstance(problem, urllib.error.HTTPError) else type(problem).__name__
        logger.warning("stripe refused %s %s: %s", method, path, detail)
        raise Refused("billing_failed") from None


def checkout(config: Config, ws: sqlite3.Row, email: str, plan: str, locale: str) -> str:
    """The address of Stripe's payment page for this plan."""
    price = dict(config.stripe_prices).get(plan)
    if not config.billing or not price:
        raise Refused("billing_failed")
    fields: dict[str, object] = {
        "mode": "subscription", "line_items[0][price]": price, "line_items[0][quantity]": 1, "client_reference_id": ws["id"], "subscription_data[metadata][workspace]": ws["id"],
        "success_url": f"{config.url}/app/settings/plan?done=1", "cancel_url": f"{config.url}/app/settings/plan", "locale": locale, "billing_address_collection": "required",
        "tax_id_collection[enabled]": "true",
    }
    if ws["stripe_customer"]:
        fields |= {"customer": ws["stripe_customer"], "customer_update[name]": "auto", "customer_update[address]": "auto"}
    else:
        fields["customer_email"] = email
    return _call(config, "POST", "checkout/sessions", fields, f"checkout-{ws['id']}-{plan}-{int(time.time() // 60)}")["url"]


def portal(config: Config, ws: sqlite3.Row) -> str:
    """Stripe's page to change card, download invoices or cancel."""
    if not config.billing or not ws["stripe_customer"]:
        raise Refused("billing_failed")
    return _call(config, "POST", "billing_portal/sessions", {"customer": ws["stripe_customer"], "return_url": f"{config.url}/app/settings/plan"})["url"]


def cancel(config: Config, ws: sqlite3.Row) -> None:
    """Before a company disappears: nobody goes on paying for something that no longer exists."""
    if config.billing and ws["stripe_subscription"] and ws["plan"] != "free" and ws["plan_status"] != "shared":
        _call(config, "DELETE", f"subscriptions/{urllib.parse.quote(ws['stripe_subscription'], safe='')}", gone=True)


def signed(config: Config, payload: bytes, header: str, clock: float | None = None) -> bool:
    """Did this event really come from Stripe, less than five minutes ago?"""
    stamps, marks = "", []
    for part in header.split(","):
        name, _, value = part.strip().partition("=")
        if name == "t":
            stamps = value
        elif name == "v1":
            marks.append(value)
    if not stamps.isdigit() or abs((clock or time.time()) - int(stamps)) > 300 or not config.stripe_webhook:
        return False
    expected = hmac.new(config.stripe_webhook.encode(), f"{stamps}.".encode() + payload, hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(expected, mark) for mark in marks)


def receive(con: sqlite3.Connection, config: Config, event: dict) -> None:
    """Events may arrive twice or out of order: the subscription is read again from Stripe each time."""
    if db.one(con, "SELECT 1 FROM stripe_events WHERE id = ?", event.get("id", "")):
        return
    thing = event.get("data", {}).get("object", {})
    kind = event.get("type", "")
    subscription_id = thing.get("id") if kind.startswith("customer.subscription.") else thing.get("subscription") if kind == "checkout.session.completed" else None
    if subscription_id:
        subscription = _call(config, "GET", f"subscriptions/{urllib.parse.quote(str(subscription_id), safe='')}")
        ws_id = thing.get("client_reference_id") or subscription.get("metadata", {}).get("workspace")
        _apply(con, config, subscription, int(ws_id) if str(ws_id or "").isdigit() else None)
    con.execute("INSERT OR IGNORE INTO stripe_events (id, received_at) VALUES (?, ?)", (event.get("id", ""), now()))


def _apply(con: sqlite3.Connection, config: Config, subscription: dict, ws_id: int | None) -> None:
    items = subscription.get("items", {}).get("data") or [{}]
    plans = {price: plan for plan, price in config.stripe_prices}
    plan = plans.get(items[0].get("price", {}).get("id", ""), "")
    status = subscription.get("status", "")
    ends = items[0].get("current_period_end") or subscription.get("current_period_end")
    fields = {
        "plan": plan if plan and status in _PAID else "free", "plan_status": "ending" if status in _PAID and subscription.get("cancel_at_period_end") else status,
        "plan_until": time.strftime("%Y-%m-%d", time.gmtime(ends)) if isinstance(ends, int | float) else None, "stripe_customer": subscription.get("customer"),
        "stripe_subscription": subscription.get("id"),
    }
    with db.write(con):
        paying = db.one(con, "SELECT id FROM workspaces WHERE id = ?", ws_id) if ws_id else None
        targets = {r["id"] for r in db.every(con, "SELECT id FROM workspaces WHERE stripe_subscription = ?", subscription.get("id"))}
        if paying:
            targets.add(paying["id"])
        for target in targets:
            shared = paying is not None and target != paying["id"]
            db.change(con, "workspaces", target, **{**fields, **({"plan_status": "shared"} if shared and status in _PAID else {})})
            log(con, target, None, "plan_changed", fields["plan"])
