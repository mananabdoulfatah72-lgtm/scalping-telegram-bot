"""Small servers that stand in for the outside world. Stripe's answers follow its public documentation; no payment is ever made and no message leaves this computer."""

from __future__ import annotations

import base64
import email
import email.policy
import hashlib
import hmac
import json
import socketserver
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit


class _Running:
    """Starts the server for the time of a « with » block."""

    server: socketserver.BaseServer

    def __enter__(self) -> _Running:
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
        return self

    def __exit__(self, *_: object) -> None:
        self.server.shutdown()
        self.server.server_close()

    @property
    def port(self) -> int:
        return self.server.server_address[1]


class Stripe(_Running):
    KEY, SECRET = "sk_test_simulated", "whsec_simulated"
    PRICES = (("starter", "price_starter"), ("pro", "price_pro"), ("firm", "price_firm"))

    def __init__(self) -> None:
        self.subscriptions: dict[str, dict] = {}
        self.calls: list[tuple[str, str, dict[str, str], str]] = []
        self.down = False
        world = self

        class Handler(BaseHTTPRequestHandler):
            def answer(self) -> None:
                size = int(self.headers.get("Content-Length") or 0)
                fields = {k: v[0] for k, v in parse_qs(self.rfile.read(size).decode()).items()}
                path = urlsplit(self.path).path.removeprefix("/v1/")
                right = self.headers.get("Authorization") == "Basic " + base64.b64encode(f"{world.KEY}:".encode()).decode()
                status, body = world.reply(self.command, path, fields) if right else (401, {"error": {"message": "Invalid API Key"}})
                world.calls.append((self.command, path, fields, self.headers.get("Idempotency-Key", "")))
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_POST = do_DELETE = answer  # noqa: N815

            def log_message(self, *_: object) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)

    @property
    def settings(self) -> dict[str, object]:
        return {"stripe_key": self.KEY, "stripe_webhook": self.SECRET, "stripe_prices": self.PRICES, "stripe_url": f"http://127.0.0.1:{self.port}"}

    def reply(self, method: str, path: str, fields: dict[str, str]) -> tuple[int, dict]:
        if self.down:
            return 500, {"error": {"message": "down"}}
        if (method, path) == ("POST", "checkout/sessions"):
            return 200, {"id": "cs_1", "object": "checkout.session", "url": "https://checkout.stripe.com/c/pay/cs_1"}
        if (method, path) == ("POST", "billing_portal/sessions"):
            return 200, {"object": "billing_portal.session", "url": "https://billing.stripe.com/p/session/1"}
        kind, _, name = path.partition("/")
        subscription = self.subscriptions.get(name)
        if kind != "subscriptions" or subscription is None or method == "DELETE" and subscription["status"] == "canceled":
            return 404, {"error": {"code": "resource_missing", "message": "No such subscription"}}
        if method == "DELETE":
            subscription["status"] = "canceled"
        return 200, subscription

    def subscribe(self, plan: str, workspace: int, status: str = "active", name: str = "sub_1", customer: str = "cus_1", ends: int = 1_798_761_600, ending: bool = False) -> dict:
        self.subscriptions[name] = {
            "id": name, "object": "subscription", "status": status, "customer": customer, "cancel_at_period_end": ending, "metadata": {"workspace": str(workspace)},
            "items": {"object": "list", "data": [{"id": "si_1", "price": {"id": dict(self.PRICES)[plan]}, "quantity": 1, "current_period_end": ends}]},
        }
        return self.subscriptions[name]

    @classmethod
    def event(cls, kind: str, thing: dict, name: str = "evt_1") -> bytes:
        return json.dumps({"id": name, "object": "event", "type": kind, "data": {"object": thing}}).encode()

    @classmethod
    def sign(cls, payload: bytes, secret: str = "", at: int | None = None) -> dict[str, str]:
        stamp = int(time.time()) if at is None else at
        mark = hmac.new((secret or cls.SECRET).encode(), f"{stamp}.".encode() + payload, hashlib.sha256).hexdigest()
        return {"Stripe-Signature": f"t={stamp},v1={mark},v0=old", "Content-Type": "application/json"}


class Mail(_Running):
    """Receives e-mails and keeps them."""

    def __init__(self) -> None:
        self.received: list[tuple[list[str], email.message.EmailMessage]] = []
        self.refusing = False
        world = self

        class Handler(socketserver.StreamRequestHandler):
            def say(self, text: str) -> None:
                self.wfile.write(f"{text}\r\n".encode())

            def handle(self) -> None:
                self.say("220 here")
                to: list[str] = []
                while line := self.rfile.readline().decode().strip():
                    order = line.split(":")[0].split(" ")[0].upper()
                    if order == "RCPT":
                        if world.refusing:
                            self.say("550 no")
                            continue
                        to.append(line.split("<")[1].split(">")[0])
                    if order == "DATA":
                        self.say("354 go on")
                        lines = []
                        while (part := self.rfile.readline()) != b".\r\n":
                            lines.append(part[1:] if part.startswith(b".") else part)
                        world.received.append((to, email.message_from_bytes(b"".join(lines), policy=email.policy.default)))
                        to = []
                    self.say("221 bye" if order == "QUIT" else "250 fine")
                    if order == "QUIT":
                        return

        socketserver.ThreadingTCPServer.allow_reuse_address = True
        self.server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Handler)

    @property
    def settings(self) -> dict[str, object]:
        return {"smtp_host": "127.0.0.1", "smtp_port": self.port, "mail_from": "Owedback <hello@owedback.example>"}
