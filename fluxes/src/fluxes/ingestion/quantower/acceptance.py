"""Live acceptance test of the Quantower data bridge: the 8 criteria of the user's directive.

The tracker consumes the bridge lines exactly as received (``line``) plus link events
(``open_link``/``close_link``/``tick``). It measures, and never assumes:

* the depth REALLY delivered (levels per side in Quantower's book aggregated by price);
* MBP versus MBO behaviour (several live order ids at one price = order-by-order book);
* timestamp coherence (presence and nature of the source time, offsets, ordering, latency);
* continuity, message losses (sequence gaps) and their cause;
* disconnections (clean stop, link lost, silent bridge, Quantower connection state).

It is a pure state machine (times are inputs): the receiver and the replay feed it the same way,
which is how criterion 7 compares the live run with its replay.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from itertools import pairwise
from typing import Any, Final

from fluxes.config.models import QuantowerSettings
from fluxes.core.errors import SchemaError
from fluxes.core.text import percent
from fluxes.core.time import NS_PER_MS, NS_PER_S, format_ns_iso
from fluxes.ingestion.quantower.protocol import (
    SOURCE_TIMED_TYPES,
    BridgeLevel,
    BridgeMessage,
    MessageType,
    TimeKind,
    is_rithmic_vendor,
    parse_message,
)

_ROOT_RE: Final = re.compile(r"^/?(MES|ES)(?:[FGHJKMNQUVXZ]\d{1,2}\b|[\s\-_.]|$)")
_GRID_TOLERANCE: Final = 1e-6
_BRIDGE_TIME_TOLERANCE_NS: Final = 50 * NS_PER_MS
_RECV_BEFORE_SEND_TOLERANCE_NS: Final = 50 * NS_PER_MS


def instrument_root(symbol: str | None, root_field: str | None) -> str | None:
    """ES or MES from Quantower's symbol root (preferred) or name; None when neither says so."""
    for candidate in (root_field, symbol):
        if not candidate:
            continue
        text = candidate.strip().upper()
        if text in ("ES", "MES"):
            return text
        match = _ROOT_RE.match(text)
        if match:
            return match.group(1)
    return None


class Verdict(StrEnum):
    OK = "OK"
    ECHEC = "ÉCHEC"
    NON_TESTE = "NON TESTÉ"


class EventKind(StrEnum):
    LINK_OPENED = "LIAISON_OUVERTE"
    CLEAN_STOP = "ARRET_PROPRE_DE_LA_PASSERELLE"
    LINK_LOST = "LIAISON_PERDUE_SANS_ARRET_PROPRE"
    SILENT = "PASSERELLE_MUETTE"
    RESUMED = "PASSERELLE_REPRISE"
    QT_DISCONNECTED = "CONNEXION_QUANTOWER_PERDUE"
    QT_RECONNECTED = "CONNEXION_QUANTOWER_RETABLIE"
    QT_NOT_CONNECTED_AT_START = "CONNEXION_QUANTOWER_NON_CONNECTEE"
    REFUSED = "CLIENT_REFUSE"


DISCONNECTION_KINDS: Final = frozenset(
    {
        EventKind.CLEAN_STOP,
        EventKind.LINK_LOST,
        EventKind.SILENT,
        EventKind.QT_DISCONNECTED,
        EventKind.QT_NOT_CONNECTED_AT_START,
    }
)


@dataclass(frozen=True, slots=True)
class LinkEvent:
    t_ns: int
    kind: EventKind
    link_id: int | None
    symbol: str | None
    detail: str = ""


class _Sampler:
    """Deterministic bounded sample of a long series (every 2^k-th value) plus exact extremes."""

    def __init__(self, cap: int = 100_000) -> None:
        self.cap = cap
        self.values: list[int] = []
        self.stride = 1
        self._skip = 0
        self.count = 0
        self.minimum: int | None = None
        self.maximum: int | None = None

    def add(self, value: int) -> None:
        self.count += 1
        self.minimum = value if self.minimum is None else min(self.minimum, value)
        self.maximum = value if self.maximum is None else max(self.maximum, value)
        self._skip += 1
        if self._skip >= self.stride:
            self._skip = 0
            self.values.append(value)
            if len(self.values) > self.cap:
                self.values = self.values[::2]
                self.stride *= 2

    def quantile(self, q: float) -> int | None:
        if not self.values:
            return None
        ordered = sorted(self.values)
        return ordered[min(len(ordered) - 1, int(q * (len(ordered) - 1) + 0.5))]


def _tick_size_note(s: _Session) -> str:
    announced, expected = s.tick_size_announced, s.tick_size_expected
    if expected is None:
        return (
            f"{s.symbol} : pas de cotation annoncé par Quantower {announced} "
            "(aucune référence dans config/instruments.yaml)"
        )
    if announced is None:
        return (
            f"{s.symbol} : pas de cotation non transmis par Quantower ; "
            f"grille vérifiée avec la référence {expected}"
        )
    if abs(announced - expected) > _GRID_TOLERANCE * expected:
        return (
            f"{s.symbol} : ANOMALIE : pas de cotation annoncé par Quantower {announced} différent de la "
            f"spécification de la bourse {expected} (config/instruments.yaml) : vérifiez le symbole choisi"
        )
    return f"{s.symbol} : pas de cotation {announced} conforme à la spécification de la bourse"


def _ms(ns: int | None) -> str:
    return "n/d" if ns is None else f"{ns / NS_PER_MS:,.1f} ms".replace(",", " ")


@dataclass(slots=True)
class _Session:
    sid: str
    symbol: str | None = None
    root: str | None = None
    hello: Mapping[str, Any] | None = None
    links: int = 0
    counts: Counter[str] = field(default_factory=Counter)
    last_seq: int | None = None
    expect_next: int | None = None
    lost_in_link: int = 0
    lost_at_open: int = 0
    not_sent_without_receiver: int = 0
    out_of_order: int = 0
    conn_state: str | None = None
    last_counters: Mapping[str, Any] | None = None
    tick_size: float | None = None  # grid used for the off-grid check
    tick_size_announced: float | None = None  # sym_tick_size sent by Quantower
    tick_size_expected: float | None = None  # config/instruments.yaml (exchange specification)
    # time
    source_kinds: Counter[str] = field(default_factory=Counter)
    offset_ns: _Sampler = field(default_factory=_Sampler)
    recv_latency_ns: _Sampler = field(default_factory=_Sampler)
    last_source_ns: dict[str, int] = field(default_factory=dict)
    source_regressions: Counter[str] = field(default_factory=Counter)
    last_bridge_ns: int | None = None
    bridge_regressions: int = 0
    # continuity
    last_md_recv_ns: int | None = None
    max_md_gap_ns: int = 0
    max_md_gap_at_ns: int | None = None
    trade_minutes: Counter[int] = field(default_factory=Counter)
    # depth
    mbp_count: int = 0
    requested_levels: int | None = None
    bid_levels: Counter[int] = field(default_factory=Counter)
    ask_levels: Counter[int] = field(default_factory=Counter)
    full_both_sides: int = 0
    book_problems: Counter[str] = field(default_factory=Counter)
    level_time_kinds: Counter[str] = field(default_factory=Counter)
    # MBP / MBO
    live_ids: dict[tuple[str, float], set[str]] = field(default_factory=dict)
    max_ids_same_price: int = 0
    l2_without_id: int = 0
    dom_duplicate_prices: int = 0
    dom_entries_max: int = 0
    # trades
    aggressor: Counter[str] = field(default_factory=Counter)
    trades_without_id: int = 0
    off_grid_prices: int = 0


@dataclass(slots=True)
class _Link:
    link_id: int
    opened_ns: int
    last_recv_ns: int
    session_id: str | None = None
    had_bye: bool = False
    silent: bool = False
    lines: int = 0


@dataclass(frozen=True, slots=True)
class CriterionResult:
    number: int
    title: str
    verdict: Verdict
    details: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RecordingOutcome:
    enabled: bool
    reason: str
    """Why it is disabled, or on what basis it is enabled."""
    segments: tuple[str, ...] = ()
    replay_lines: int | None = None
    replay_matches: bool | None = None
    mismatch: str | None = None


@dataclass(frozen=True, slots=True)
class AcceptanceReport:
    started_ns: int
    ended_ns: int
    criteria: tuple[CriterionResult, ...]
    losses: tuple[str, ...]
    rejected_lines: int
    rejected_examples: tuple[str, ...]
    events: tuple[LinkEvent, ...]

    @property
    def overall(self) -> Verdict:
        verdicts = {c.verdict for c in self.criteria}
        if Verdict.ECHEC in verdicts:
            return Verdict.ECHEC
        if Verdict.NON_TESTE in verdicts:
            return Verdict.NON_TESTE
        return Verdict.OK

    def render(self) -> str:
        duration = (self.ended_ns - self.started_ns) / NS_PER_S
        title = {
            Verdict.OK: "RECETTE RÉUSSIE : les 8 critères sont satisfaits sur données réelles.",
            Verdict.NON_TESTE: "RECETTE INCOMPLÈTE : au moins un critère n'a pas pu être testé.",
            Verdict.ECHEC: "RECETTE EN ÉCHEC : au moins un critère n'est pas satisfait.",
        }[self.overall]
        lines = [
            "Recette de la passerelle Quantower -> FLUXES",
            f"Du {format_ns_iso(self.started_ns)} au {format_ns_iso(self.ended_ns)} ({duration:.0f} s)",
            title,
            "",
        ]
        for c in self.criteria:
            lines.append(f"[{c.verdict.value}] {c.number}. {c.title}")
            lines.extend(f"      {d}" for d in c.details)
        lines.append("")
        lines.append("Pertes et rejets :")
        lines.extend(f"      {d}" for d in self.losses)
        lines.append(f"      Lignes rejetées (protocole) : {self.rejected_lines}")
        lines.extend(f"        - {e}" for e in self.rejected_examples)
        if self.events:
            lines.append("")
            lines.append("Événements de liaison :")
            for e in self.events:
                lines.append(
                    f"      {format_ns_iso(e.t_ns)} {e.kind.value} {e.symbol or ''} {e.detail}".rstrip()
                )
        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        return {
            "started_ns": self.started_ns,
            "ended_ns": self.ended_ns,
            "overall": self.overall.value,
            "criteria": [
                {"number": c.number, "title": c.title, "verdict": c.verdict.value, "details": list(c.details)}
                for c in self.criteria
            ],
            "losses": list(self.losses),
            "rejected_lines": self.rejected_lines,
            "rejected_examples": list(self.rejected_examples),
            "events": [
                {
                    "t_ns": e.t_ns,
                    "kind": e.kind.value,
                    "link": e.link_id,
                    "symbol": e.symbol,
                    "detail": e.detail,
                }
                for e in self.events
            ],
        }


class AcceptanceTracker:
    def __init__(
        self, settings: QuantowerSettings, *, expected_tick_sizes: Mapping[str, float] | None = None
    ):
        self.settings = settings
        self.expected_tick_sizes = dict(expected_tick_sizes or {})
        self.sessions: dict[str, _Session] = {}
        self.links: dict[int, _Link] = {}
        self.events: list[LinkEvent] = []
        self.lines = 0
        self.rejected = 0
        self.rejected_examples: list[str] = []

    # ------------------------------------------------------------------ inputs
    def open_link(self, link_id: int, t_ns: int, peer: str = "") -> None:
        self.links[link_id] = _Link(link_id, t_ns, t_ns)
        self.events.append(LinkEvent(t_ns, EventKind.LINK_OPENED, link_id, None, peer))

    def refuse_link(self, t_ns: int, peer: str, reason: str) -> None:
        self.events.append(LinkEvent(t_ns, EventKind.REFUSED, None, None, f"{peer} : {reason}"))

    def close_link(self, link_id: int, t_ns: int, reason: str = "", *, by_receiver: bool = False) -> None:
        """``by_receiver``: FLUXES closed the link itself (end of the test): not a disconnection."""
        link = self.links.pop(link_id, None)
        if link is None:
            return
        session = self.sessions.get(link.session_id or "")
        symbol = session.symbol if session else None
        if link.had_bye:
            self.events.append(LinkEvent(t_ns, EventKind.CLEAN_STOP, link_id, symbol, "stratégie arrêtée"))
        elif not by_receiver:
            detail = reason or "fermeture sans message 'bye' (Quantower fermé, planté ou liaison coupée)"
            self.events.append(LinkEvent(t_ns, EventKind.LINK_LOST, link_id, symbol, detail))
        if session is not None:
            session.last_md_recv_ns = None

    def tick(self, t_ns: int) -> None:
        """Watchdog: a link that stays silent longer than the heartbeat timeout is reported once."""
        timeout_ns = int(self.settings.liveness.heartbeat_timeout_seconds * NS_PER_S)
        for link in self.links.values():
            if not link.silent and t_ns - link.last_recv_ns > timeout_ns:
                link.silent = True
                session = self.sessions.get(link.session_id or "")
                self.events.append(
                    LinkEvent(
                        t_ns,
                        EventKind.SILENT,
                        link.link_id,
                        session.symbol if session else None,
                        f"aucun message depuis {(t_ns - link.last_recv_ns) / NS_PER_S:.1f} s",
                    )
                )

    def line(self, link_id: int, raw: bytes, t_recv_ns: int) -> BridgeMessage | None:
        self.lines += 1
        link = self.links.get(link_id)
        if link is None:  # replay of a line whose link-open was not recorded
            self.open_link(link_id, t_recv_ns)
            link = self.links[link_id]
        if link.silent:
            link.silent = False
            self.events.append(
                LinkEvent(
                    t_recv_ns,
                    EventKind.RESUMED,
                    link_id,
                    None,
                    f"après {(t_recv_ns - link.last_recv_ns) / NS_PER_S:.1f} s de silence",
                )
            )
        link.last_recv_ns = t_recv_ns
        link.lines += 1
        try:
            message = parse_message(raw)
            self._consume(link, message, t_recv_ns)
        except SchemaError as exc:
            self.rejected += 1
            if len(self.rejected_examples) < 10:
                self.rejected_examples.append(f"liaison {link_id} : {exc}")
            return None
        return message

    # ------------------------------------------------------------------ message handling
    def _session(self, message: BridgeMessage) -> _Session:
        session = self.sessions.get(message.session_id)
        if session is None:
            session = _Session(message.session_id)
            self.sessions[message.session_id] = session
        if message.symbol:
            session.symbol = message.symbol
        return session

    def _consume(self, link: _Link, message: BridgeMessage, t_recv_ns: int) -> None:
        session = self._session(message)
        link.session_id = message.session_id
        session.counts[message.type.value] += 1
        f = message.fields

        if message.type is MessageType.HELLO:
            session.hello = f
            session.links += 1
            session.root = instrument_root(session.symbol, f.get("sym_root"))
            announced = f.get("sym_tick_size")
            expected = self.expected_tick_sizes.get(session.root or "")
            session.tick_size_announced = float(announced) if announced is not None else None
            session.tick_size_expected = expected
            session.tick_size = expected if expected is not None else session.tick_size_announced
            session.requested_levels = f.get("levels_requested")
            seq_next = int(f["seq_next"])
            if session.last_seq is not None and seq_next > session.last_seq + 1:
                session.not_sent_without_receiver += seq_next - session.last_seq - 1
            session.expect_next = seq_next
            session.last_md_recv_ns = None
            self._connection_state(session, f, t_recv_ns, at_hello=True)
            return

        self._sequence(session, message)
        if message.type is MessageType.BYE:
            link.had_bye = True
            session.last_counters = f
            return
        if message.type is MessageType.HEARTBEAT:
            session.last_counters = f
            self._connection_state(session, f, t_recv_ns, at_hello=False)
            return
        if message.type is MessageType.CONNECTION:
            self._connection_state(session, f, t_recv_ns, at_hello=False)
            return

        # market data
        self._timing(session, message, t_recv_ns)
        if session.last_md_recv_ns is not None:
            gap = t_recv_ns - session.last_md_recv_ns
            if gap > session.max_md_gap_ns:
                session.max_md_gap_ns = gap
                session.max_md_gap_at_ns = t_recv_ns
        session.last_md_recv_ns = t_recv_ns

        if message.type is MessageType.TRADE:
            session.trade_minutes[t_recv_ns // (60 * NS_PER_S)] += 1
            session.aggressor[str(f.get("aggr"))] += 1
            if not f.get("tid"):
                session.trades_without_id += 1
            self._grid(session, float(f["px"]))
        elif message.type is MessageType.LEVEL2:
            self._level2(session, f)
        elif message.type is MessageType.DOM:
            self._dom(session, message)
        elif message.type is MessageType.MBP:
            self._mbp(session, message)

    def _sequence(self, session: _Session, message: BridgeMessage) -> None:
        seq = message.seq
        if seq is None:  # parse_message guarantees a seq on every type but hello
            raise SchemaError(f"message {message.type.value} sans seq")
        if session.expect_next is not None:  # first message after a hello
            if seq > session.expect_next:
                session.lost_at_open += seq - session.expect_next
            session.expect_next = None
        elif session.last_seq is not None:
            if seq > session.last_seq + 1:
                session.lost_in_link += seq - session.last_seq - 1
            elif seq <= session.last_seq:
                session.out_of_order += 1
                return
        session.last_seq = seq

    def _connection_state(
        self, session: _Session, f: Mapping[str, Any], t_ns: int, *, at_hello: bool
    ) -> None:
        if not f.get("conn_found"):
            return
        state = f.get("conn_state")
        previous = session.conn_state
        session.conn_state = state
        if state == previous:
            return
        connected = state == "Connected"
        if at_hello and not connected:
            kind = EventKind.QT_NOT_CONNECTED_AT_START
        elif previous == "Connected" and not connected:
            kind = EventKind.QT_DISCONNECTED
        elif previous is not None and previous != "Connected" and connected:
            kind = EventKind.QT_RECONNECTED
        else:
            return
        if not connected:
            session.last_md_recv_ns = None  # an outage is not a continuity failure of the bridge
        self.events.append(
            LinkEvent(
                t_ns,
                kind,
                None,
                session.symbol,
                f"état {state!r} (connexion {f.get('conn_name')!r}, fournisseur {f.get('conn_vendor')!r})",
            )
        )

    def _timing(self, session: _Session, message: BridgeMessage, t_recv_ns: int) -> None:
        session.recv_latency_ns.add(t_recv_ns - message.t_bridge_ns)
        if (
            session.last_bridge_ns is not None
            and message.t_bridge_ns < session.last_bridge_ns - _BRIDGE_TIME_TOLERANCE_NS
        ):
            session.bridge_regressions += 1
        session.last_bridge_ns = max(message.t_bridge_ns, session.last_bridge_ns or message.t_bridge_ns)
        if message.type not in SOURCE_TIMED_TYPES:
            return
        kind = message.source_time_kind or TimeKind.ABSENT
        session.source_kinds[kind.value] += 1
        if message.t_source_ns is None:
            return
        session.offset_ns.add(message.t_bridge_ns - message.t_source_ns)
        key = message.type.value
        previous = session.last_source_ns.get(key)
        if previous is not None and message.t_source_ns < previous:
            session.source_regressions[key] += 1
        session.last_source_ns[key] = message.t_source_ns

    def _grid(self, session: _Session, price: float) -> None:
        tick = session.tick_size
        if tick and tick > 0:
            ratio = price / tick
            if abs(ratio - round(ratio)) > _GRID_TOLERANCE:
                session.off_grid_prices += 1

    def _level2(self, session: _Session, f: Mapping[str, Any]) -> None:
        key = (str(f["side"]), float(f["px"]))
        order_id = f.get("id")
        self._grid(session, key[1])
        if order_id is None:
            session.l2_without_id += 1
            return
        removed = bool(f["closed"]) or float(f["sz"]) == 0.0
        ids = session.live_ids.setdefault(key, set())
        if removed:
            ids.discard(order_id)
            if not ids:
                session.live_ids.pop(key, None)
        else:
            ids.add(order_id)
            session.max_ids_same_price = max(session.max_ids_same_price, len(ids))

    def _dom(self, session: _Session, message: BridgeMessage) -> None:
        for side in (message.bids, message.asks):
            session.dom_entries_max = max(session.dom_entries_max, len(side))
            prices = [level.price for level in side if not level.closed]
            session.dom_duplicate_prices += len(prices) - len(set(prices))

    def _mbp(self, session: _Session, message: BridgeMessage) -> None:
        session.mbp_count += 1
        requested = int(message.fields["req"])
        session.requested_levels = requested
        bids = [lv for lv in message.bids if lv.size > 0]
        asks = [lv for lv in message.asks if lv.size > 0]
        session.bid_levels[len(bids)] += 1
        session.ask_levels[len(asks)] += 1
        if len(bids) >= requested and len(asks) >= requested:
            session.full_both_sides += 1
        if any(lv.size <= 0 for lv in (*message.bids, *message.asks)):
            session.book_problems["niveau de quantité nulle ou négative"] += 1
        if any(a.price <= b.price for a, b in pairwise(bids)):
            session.book_problems["bids non strictement décroissants"] += 1
        if any(b.price <= a.price for a, b in pairwise(asks)):
            session.book_problems["asks non strictement croissants"] += 1
        if bids and asks and bids[0].price >= asks[0].price:
            session.book_problems["carnet croisé (meilleur bid >= meilleur ask)"] += 1
        for level in (*bids, *asks):
            self._grid(session, level.price)
            session.level_time_kinds[_level_kind(level)] += 1

    # ------------------------------------------------------------------ outputs
    def summary(self) -> dict[str, Any]:
        """Order-independent counts, compared between the live run and its replay (criterion 7)."""
        return {
            "lines": self.lines,
            "rejected": self.rejected,
            "messages": {sid: dict(sorted(s.counts.items())) for sid, s in sorted(self.sessions.items())},
        }

    def report(self, started_ns: int, ended_ns: int, recording: RecordingOutcome) -> AcceptanceReport:
        sessions = [s for s in self.sessions.values() if s.hello is not None or s.counts]
        es_mes = [s for s in sessions if s.root in ("ES", "MES")]
        criteria = (
            self._c1_connection(sessions),
            self._c2_trades(sessions, es_mes),
            self._c3_dom(es_mes),
            self._c4_depth(es_mes),
            self._c5_time(es_mes),
            self._c6_continuity(es_mes, started_ns, ended_ns),
            _c7_recording(recording),
            self._c8_disconnection(),
        )
        return AcceptanceReport(
            started_ns=started_ns,
            ended_ns=ended_ns,
            criteria=criteria,
            losses=self._losses(sessions),
            rejected_lines=self.rejected,
            rejected_examples=tuple(self.rejected_examples),
            events=tuple(self.events),
        )

    def _c1_connection(self, sessions: list[_Session]) -> CriterionResult:
        title = "Quantower est connecté au compte (connexion Rithmic active)"
        hellos = [s for s in sessions if s.hello is not None]
        if not hellos:
            return CriterionResult(1, title, Verdict.NON_TESTE, ("aucune passerelle ne s'est présentée",))
        details: list[str] = []
        ok = True
        for s in hellos:
            h = s.hello or {}
            vendor = str(h.get("conn_vendor") or "")
            details.append(
                f"{s.symbol} : connexion {h.get('conn_name')!r}, fournisseur {vendor!r}, "
                f"état au démarrage {h.get('conn_state')!r}, état final {s.conn_state!r} ; "
                f"Quantower {h.get('quantower_version')}, {h.get('runtime')}, "
                f"passerelle {h.get('bridge_version')}"
            )
            if not h.get("conn_found"):
                ok = False
                details.append(f"{s.symbol} : connexion du symbole introuvable par la passerelle")
            if not is_rithmic_vendor(vendor):
                ok = False
                details.append(
                    f"{s.symbol} : le fournisseur n'est pas Rithmic : ce n'est pas le flux Apex/Rithmic"
                )
            if h.get("conn_state") != "Connected":
                ok = False
        details.append(
            "La passerelle ne lit aucun compte (aucun accès aux ordres ni au compte) : vérifiez dans "
            "Quantower que cette connexion est bien celle de votre compte Apex."
        )
        return CriterionResult(1, title, Verdict.OK if ok else Verdict.ECHEC, tuple(details))

    def _c2_trades(self, sessions: list[_Session], es_mes: list[_Session]) -> CriterionResult:
        title = "Python reçoit les transactions ES/MES"
        if not sessions:
            return CriterionResult(2, title, Verdict.NON_TESTE, ("aucune donnée reçue",))
        others = [s.symbol for s in sessions if s not in es_mes]
        details = [f"symbole non reconnu comme ES/MES ignoré : {sym}" for sym in others]
        total = 0
        for s in es_mes:
            n = s.counts.get(MessageType.TRADE.value, 0)
            total += n
            aggr = ", ".join(f"{k}={v}" for k, v in sorted(s.aggressor.items())) or "aucun"
            details.append(
                f"{s.symbol} ({s.root}) : {n} transaction(s) ; AggressorFlag : {aggr} ; "
                f"sans TradeId : {s.trades_without_id} ; prix hors grille de cotation : {s.off_grid_prices}"
            )
            details.append(_tick_size_note(s))
        details.append(
            "Côté agresseur : valeur AggressorFlag transmise par Quantower. L'API ne permet pas de savoir "
            "si Quantower la relaie de Rithmic ou la calcule : provenance « plateforme », non prouvée bourse."
        )
        verdict = Verdict.OK if total > 0 else Verdict.ECHEC
        if total == 0:
            details.append("aucune transaction : marché fermé, symbole inactif ou abonnement absent")
        return CriterionResult(2, title, verdict, tuple(details))

    def _c3_dom(self, es_mes: list[_Session]) -> CriterionResult:
        title = "Python reçoit les mises à jour du carnet (DOM)"
        if not es_mes:
            return CriterionResult(3, title, Verdict.NON_TESTE, ("aucun symbole ES/MES",))
        details = []
        total = 0
        for s in es_mes:
            l2, dom, mbp = (
                s.counts.get(t.value, 0) for t in (MessageType.LEVEL2, MessageType.DOM, MessageType.MBP)
            )
            total += l2 + dom + mbp
            details.append(
                f"{s.symbol} : {l2} incrément(s) Level2, {dom} instantané(s) poussé(s) par Quantower, "
                f"{mbp} instantané(s) agrégé(s) par prix"
            )
        return CriterionResult(3, title, Verdict.OK if total > 0 else Verdict.ECHEC, tuple(details))

    def _c4_depth(self, es_mes: list[_Session]) -> CriterionResult:
        title = "Profondeur réelle mesurée (MBP-10 si disponible, MBP ou MBO)"
        measured = [s for s in es_mes if s.mbp_count]
        if not measured:
            return CriterionResult(4, title, Verdict.NON_TESTE, ("aucun instantané de carnet agrégé reçu",))
        details = []
        for s in measured:
            req = s.requested_levels
            bid_max, ask_max = max(s.bid_levels), max(s.ask_levels)
            details.append(
                f"{s.symbol} : {s.mbp_count} instantané(s), {req} niveau(x) demandé(s) ; "
                f"bids reçus {_dist(s.bid_levels)} (max {bid_max}) ; "
                f"asks reçus {_dist(s.ask_levels)} (max {ask_max}) ; "
                f"{percent(s.full_both_sides, s.mbp_count)} des instantanés "
                f"ont {req} niveaux des deux côtés"
            )
            if bid_max <= 1 and ask_max <= 1:
                details.append(
                    f"{s.symbol} : un seul niveau par côté : ce carnet est probablement dérivé du meilleur "
                    "bid/ask (L1) par Quantower, ce n'est PAS un carnet de profondeur"
                )
            details.append(f"{s.symbol} : {_book_nature(s)}")
            if s.book_problems:
                details.append(
                    f"{s.symbol} : anomalies du carnet : "
                    + ", ".join(f"{k} ({v})" for k, v in sorted(s.book_problems.items()))
                )
            kinds = ", ".join(f"{k}={v}" for k, v in sorted(s.level_time_kinds.items()))
            details.append(f"{s.symbol} : horodatage par niveau (QuoteTime) : {kinds or 'aucun'}")
        return CriterionResult(4, title, Verdict.OK, tuple(details))

    def _c5_time(self, es_mes: list[_Session]) -> CriterionResult:
        title = "Horodatages cohérents"
        acc = self.settings.acceptance
        timed = [s for s in es_mes if sum(s.source_kinds.values())]
        if not timed:
            return CriterionResult(5, title, Verdict.NON_TESTE, ("aucun événement de marché horodaté reçu",))
        details = []
        ok = True
        max_offset_ns = int(acc.max_abs_clock_offset_ms * NS_PER_MS)
        for s in timed:
            events = sum(s.source_kinds.values())
            with_time = events - s.source_kinds.get(TimeKind.ABSENT.value, 0)
            coverage = with_time / events
            kinds = ", ".join(f"{k}={v}" for k, v in sorted(s.source_kinds.items()))
            details.append(
                f"{s.symbol} : heure source présente sur {percent(with_time, events)} "
                f"des {events} événements ({kinds})"
            )
            if coverage < acc.min_source_time_coverage:
                ok = False
                details.append(
                    f"{s.symbol} : couverture < {100 * acc.min_source_time_coverage:.0f} % : "
                    "seule l'heure de la "
                    "passerelle est fiable pour ces événements"
                )
            median = s.offset_ns.quantile(0.5)
            if median is not None:
                details.append(
                    f"{s.symbol} : écart heure passerelle - heure source : médiane {_ms(median)}, "
                    f"p95 {_ms(s.offset_ns.quantile(0.95))}, min {_ms(s.offset_ns.minimum)}, "
                    f"max {_ms(s.offset_ns.maximum)}"
                )
                if abs(median) > max_offset_ns:
                    ok = False
                    hours = median / (3600 * NS_PER_S)
                    hint = (
                        " : décalage d'un nombre entier d'heures, heure locale lue comme UTC"
                        if abs(hours) >= 0.9 and abs(hours - round(hours)) < 0.05
                        else ""
                    )
                    details.append(
                        f"{s.symbol} : écart médian supérieur à {acc.max_abs_clock_offset_ms:g} ms{hint}"
                    )
            regress = ", ".join(f"{k}={v}" for k, v in sorted(s.source_regressions.items())) or "aucun"
            details.append(f"{s.symbol} : retours en arrière de l'heure source par flux : {regress}")
            low = s.recv_latency_ns.minimum
            details.append(
                f"{s.symbol} : délai passerelle -> FLUXES : médiane {_ms(s.recv_latency_ns.quantile(0.5))}, "
                f"p99 {_ms(s.recv_latency_ns.quantile(0.99))}, min {_ms(low)} ; "
                f"retours en arrière de l'heure passerelle : {s.bridge_regressions}"
            )
            if low is not None and low < -_RECV_BEFORE_SEND_TOLERANCE_NS:
                ok = False
                details.append(
                    f"{s.symbol} : message reçu avant d'avoir été émis selon les horloges : incohérence"
                )
            if s.hello is not None:
                details.append(
                    f"{s.symbol} : résolution mesurée de l'horloge de la passerelle : "
                    f"{s.hello.get('clock_resolution_us')} µs"
                )
        return CriterionResult(5, title, Verdict.OK if ok else Verdict.ECHEC, tuple(details))

    def _c6_continuity(self, es_mes: list[_Session], started_ns: int, ended_ns: int) -> CriterionResult:
        title = "Les événements arrivent en continu pendant une séance active"
        acc = self.settings.acceptance
        duration_s = (ended_ns - started_ns) / NS_PER_S
        active = [s for s in es_mes if s.counts.get(MessageType.TRADE.value, 0) > 0]
        if not active:
            return CriterionResult(6, title, Verdict.NON_TESTE, ("aucune transaction : séance inactive",))
        if duration_s < acc.min_duration_seconds:
            return CriterionResult(
                6,
                title,
                Verdict.NON_TESTE,
                (f"durée {duration_s:.0f} s < {acc.min_duration_seconds:g} s exigées",),
            )
        details = []
        ok = True
        limit_ns = int(acc.max_market_data_gap_seconds * NS_PER_S)
        for s in active:
            at = format_ns_iso(s.max_md_gap_at_ns) if s.max_md_gap_at_ns else "n/d"
            full_minutes = sorted(s.trade_minutes.items())[1:-1]  # first and last minutes are partial
            per_minute = [n for _, n in full_minutes]
            rate = (
                f"min {min(per_minute)}, max {max(per_minute)}" if per_minute else "n/d (moins de 3 minutes)"
            )
            details.append(
                f"{s.symbol} : plus long silence du flux de marché {s.max_md_gap_ns / NS_PER_S:.2f} s "
                f"(à {at}) ; transactions par minute complète : {rate}"
            )
            if s.max_md_gap_ns > limit_ns:
                ok = False
                details.append(f"{s.symbol} : silence supérieur à {acc.max_market_data_gap_seconds:g} s")
        silent = [e for e in self.events if e.kind is EventKind.SILENT]
        if silent:
            ok = False
            details.append(f"{len(silent)} épisode(s) de passerelle muette (battement de cœur manquant)")
        return CriterionResult(6, title, Verdict.OK if ok else Verdict.ECHEC, tuple(details))

    def _c8_disconnection(self) -> CriterionResult:
        title = "Une déconnexion de Quantower est détectée"
        detected = [e for e in self.events if e.kind in DISCONNECTION_KINDS]
        if not detected:
            return CriterionResult(
                8,
                title,
                Verdict.NON_TESTE,
                (
                    "aucune déconnexion pendant la recette : pour tester, cliquez Stop puis Run sur la "
                    "stratégie, ou déconnectez puis reconnectez la connexion Rithmic dans Quantower",
                ),
            )
        details = tuple(
            f"{format_ns_iso(e.t_ns)} {e.kind.value} {e.symbol or ''} {e.detail}".rstrip() for e in detected
        )
        return CriterionResult(8, title, Verdict.OK, details)

    def _losses(self, sessions: list[_Session]) -> tuple[str, ...]:
        out = []
        for s in sessions:
            c = s.last_counters or {}
            out.append(
                f"{s.symbol} (session {s.sid[:8]}) : perdus pendant une liaison active {s.lost_in_link}, "
                f"à l'ouverture d'une liaison {s.lost_at_open}, non transmis faute de récepteur "
                f"{s.not_sent_without_receiver} (normal hors liaison), hors ordre {s.out_of_order} ; "
                f"compteurs passerelle : sans récepteur {c.get('drop_noclient', 'n/d')}, file pleine "
                f"{c.get('drop_full', 'n/d')}, perte à l'écriture {c.get('lost_write', 'n/d')}, "
                f"erreurs {c.get('n_err', 'n/d')}"
                + (f", dernière erreur {c.get('last_error')!r}" if c.get("last_error") else "")
            )
        return tuple(out) or ("aucune session",)


def _level_kind(level: BridgeLevel) -> str:
    return "absent" if level.time_kind is None else level.time_kind.value


def _dist(counter: Counter[int]) -> str:
    return "{" + ", ".join(f"{k}: {v}" for k, v in sorted(counter.items())) + "}"


def _book_nature(s: _Session) -> str:
    if s.max_ids_same_price > 1 or s.dom_duplicate_prices > 0:
        return (
            "comportement ORDRE PAR ORDRE (MBO) observé : "
            f"jusqu'à {s.max_ids_same_price} identifiants actifs "
            f"au même prix, {s.dom_duplicate_prices} doublon(s) de prix dans les instantanés poussés"
        )
    if s.counts.get(MessageType.LEVEL2.value, 0) - s.l2_without_id > 0:
        return "comportement PAR PRIX (MBP) : un seul identifiant actif par prix dans les incréments Level2"
    return "nature MBP/MBO indéterminée (aucun incrément Level2 identifié)"


def _c7_recording(recording: RecordingOutcome) -> CriterionResult:
    title = "Les données sont enregistrées et peuvent être rejouées"
    if not recording.enabled:
        return CriterionResult(7, title, Verdict.NON_TESTE, (recording.reason,))
    if not recording.segments:
        return CriterionResult(
            7, title, Verdict.NON_TESTE, (recording.reason, recording.mismatch or "rien n'a été enregistré")
        )
    details = [recording.reason, f"segments scellés (manifestes) : {len(recording.segments)}"]
    details.extend(f"  {seg}" for seg in recording.segments[:10])
    if recording.replay_matches:
        details.append(
            f"rejeu : {recording.replay_lines} ligne(s) relues, comptes identiques à la réception live"
        )
        return CriterionResult(7, title, Verdict.OK, tuple(details))
    details.append(f"rejeu NON conforme : {recording.mismatch}")
    return CriterionResult(7, title, Verdict.ECHEC, tuple(details))
