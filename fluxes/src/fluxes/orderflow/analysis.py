"""Order-flow analysis v1 on the closed bars of one symbol (ES / MES).

Methodology, formulas, units and limits: docs/formulas/orderflow_v1.md (``FORMULA_ID``). Parameters:
config/orderflow.yaml (starting values). NOTHING here is statistically validated, and every event
says so.

It reads the bars only (built from the bridge stream on source time): a replay gives the same
analysis as the live run. Per bar:

* diagonal imbalances and stacked zones, unfinished auctions at the extremes (complete content);
* book flow per side near the best price: liquidity added, removed, executed, cancellations
  ESTIMATED as removals beyond the executions at the same price, executions beyond the largest
  displayed size (complete book flow);
* potential absorption at each extreme, checked against the previous complete bars, then followed:
  continuation, failure to continue, or undetermined;
* events: stacked imbalances, potential absorption and its follow-up, unusual net liquidity
  withdrawal, liquidity reconstitution.

What it never does: present a clue as a fact (each event has a ``Nature``), treat displayed liquidity
as guaranteed, claim to know hidden or stop orders, weigh clues into a score, or analyse a bar whose
content is incomplete (it says why instead).
"""

from __future__ import annotations

import statistics
from collections import Counter, deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Final

from fluxes.config.models import OrderFlowAnalysisSettings
from fluxes.contracts.events import NOT_VALIDATED, Nature, Sens
from fluxes.core.enums import AggressorSide, BookSide, Provenance, QualityStatus, Source
from fluxes.core.instruments import InstrumentSpec
from fluxes.core.metrics import MetricValue
from fluxes.core.time import format_ns_iso, ns_to_zone
from fluxes.core.units import Unit
from fluxes.orderflow.bars import FlowBar, FootprintLevel, worse
from fluxes.orderflow.detectors import BarMeasures, OrderFlowDetectors
from fluxes.orderflow.engine import OrderFlowSettings
from fluxes.orderflow.kinds import EVENT_CODES as _CODES
from fluxes.orderflow.kinds import EventKind as EventKind

FORMULA_ID: Final = "orderflow_v1"
"""Every computed fact references docs/formulas/orderflow_v1.md (rules of its sections 7 and 30
corrected on 2026-12-10: section 31)."""
RULES_CORRECTED: Final = "2026-12-10"
"""Date of the correction of the withdrawal and no-reaction rules, shown in the summary of an analysis."""
_EVENTS_REMEMBERED: Final = 240
"""Bars whose event ids are kept, to say which events a late trade made incomplete."""


# ---------------------------------------------------------------------------------- results
@dataclass(frozen=True, slots=True)
class Imbalance:
    """Diagonal imbalance at one price: ``side`` are the dominant aggressors."""

    price_ticks: int
    side: AggressorSide
    volume: int
    """Aggressive volume of ``side`` at the price."""
    opposite_price_ticks: int
    """One tick below for buyers (bid volume there), one tick above for sellers (ask volume)."""
    opposite: int


@dataclass(frozen=True, slots=True)
class StackedZone:
    side: AggressorSide
    low_ticks: int
    high_ticks: int
    levels: int


@dataclass(frozen=True, slots=True)
class AuctionEdge:
    """One extreme of a bar: an auction is potentially unfinished there when both aggressive sides
    traded at least the configured volume at that price."""

    price_ticks: int
    bid_volume: int
    ask_volume: int
    unfinished: bool


@dataclass(frozen=True, slots=True)
class SideFlow:
    """Book flow of one side near the best price during a bar, in contracts."""

    side: BookSide
    added: int
    removed: int
    executed: int
    """Aggressive volume executed against this side (sellers on the bid, buyers on the ask)."""
    cancelled_estimate: int
    """ESTIMATION: sum over prices of max(0, removed - executed at that price)."""
    beyond_displayed: tuple[tuple[int, int, int, int], ...]
    """(price, executed, largest displayed size, added near the best) where executed > displayed."""

    @property
    def net_withdrawal(self) -> int:
        """ESTIMATION: cancellations beyond additions (> 0: more pulled than added; < 0: added)."""
        return self.cancelled_estimate - self.added


@dataclass(frozen=True, slots=True)
class AbsorptionCheck:
    """Potential absorption at one extreme: passive BID buyers at the low against aggressive sellers,
    or passive ASK sellers at the high against aggressive buyers."""

    passive: BookSide
    zone: tuple[int, int]
    aggressive_volume: int
    opposite_volume: int
    peak_price_ticks: int
    peak_volume: int
    trades: int
    rebound_ticks: int
    baseline: float | None
    """Median aggressive volume per price (same side) of the previous complete bars."""
    ratio: float | None
    clue: bool
    missing: str | None
    """Why the check could not be made (None when it was)."""


@dataclass(frozen=True, slots=True)
class FlowEvent:
    event_id: str
    kind: EventKind
    nature: Nature
    symbol: str
    at_ns: int
    """Source time from which the event is known: end of the last bar it rests on."""
    window: tuple[int, int]
    """Source-time window of the bars it rests on."""
    text: str
    """French statement of what was observed, estimated or inferred, prices in points."""
    facts: tuple[MetricValue, ...]
    per_price: tuple[tuple[int, Mapping[str, int]], ...]
    """The traded / displayed quantities per price that justify it (contracts)."""
    parameters: Mapping[str, float | int]
    quality: QualityStatus
    reasons: tuple[str, ...]
    zone: tuple[int, int] | None = None
    refers_to: str | None = None
    sens: Sens | None = None
    """Dominant aggressors (stacked imbalances) or book side (absorption, liquidity); a follow-up
    keeps the one of its origin."""
    validation: str = NOT_VALIDATED


@dataclass(frozen=True, slots=True)
class Revision:
    """Trades received after their bar was closed: its analysis was published without them."""

    symbol: str
    bar_start_ns: int
    late_trades: int
    at_ns: int
    event_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class BarAnalysis:
    symbol: str
    start_ns: int
    end_ns: int
    content_gaps: tuple[str, ...]
    book_gaps: tuple[str, ...]
    imbalances: tuple[Imbalance, ...]
    stacked: tuple[StackedZone, ...]
    high: AuctionEdge | None
    low: AuctionEdge | None
    flows: tuple[SideFlow, ...]
    absorption: tuple[AbsorptionCheck, ...]
    measures: BarMeasures | None = None
    """Measures of the elements 4.4 B, D, E, F (``detectors.py``)."""


@dataclass(frozen=True, slots=True)
class AnalysisStep:
    bar: BarAnalysis
    events: tuple[FlowEvent, ...]
    revisions: tuple[Revision, ...]


@dataclass(slots=True)
class AnalysisTotals:
    bars: int = 0
    content_complete: int = 0
    book_complete: int = 0
    imbalances: Counter[AggressorSide] = field(default_factory=Counter)
    stacked: Counter[AggressorSide] = field(default_factory=Counter)
    edges_assessed: int = 0
    unfinished_high: int = 0
    unfinished_low: int = 0
    absorption_checks: int = 0
    """Extremes checked with a complete reference."""
    reconstitutions_observed: int = 0
    """Sides of complete book flows with a reconstitution observed at a price, unusual or not."""
    events: Counter[EventKind] = field(default_factory=Counter)
    revisions: int = 0


# ---------------------------------------------------------------------------------- formulas
def diagonal_imbalances(
    footprint: Sequence[FootprintLevel], low: int, high: int, ratio: float, min_volume: int
) -> list[Imbalance]:
    """Buyers at p: ask(p) >= min_volume and ask(p) >= ratio x bid(p - 1); sellers at p: bid(p) >=
    min_volume and bid(p) >= ratio x ask(p + 1). The opposite price must be inside the bar's range
    [low, high]; an untraded price inside it counts 0 (so a zero opposite volume is an imbalance)."""
    bid = {lv.price_ticks: lv.bid_volume for lv in footprint}
    ask = {lv.price_ticks: lv.ask_volume for lv in footprint}
    out = []
    for lv in footprint:
        p = lv.price_ticks
        if p - 1 >= low:
            opposite = bid.get(p - 1, 0)
            if lv.ask_volume >= min_volume and lv.ask_volume >= ratio * opposite:
                out.append(Imbalance(p, AggressorSide.BUY, lv.ask_volume, p - 1, opposite))
        if p + 1 <= high:
            opposite = ask.get(p + 1, 0)
            if lv.bid_volume >= min_volume and lv.bid_volume >= ratio * opposite:
                out.append(Imbalance(p, AggressorSide.SELL, lv.bid_volume, p + 1, opposite))
    return out


def stacked_zones(imbalances: Sequence[Imbalance], min_levels: int) -> list[StackedZone]:
    """Runs of at least ``min_levels`` consecutive prices (one tick apart) imbalanced on one side."""
    zones = []
    for side in (AggressorSide.BUY, AggressorSide.SELL):
        prices = sorted({i.price_ticks for i in imbalances if i.side is side})
        start = 0
        for i in range(1, len(prices) + 1):
            if i == len(prices) or prices[i] != prices[i - 1] + 1:
                if i - start >= min_levels:
                    zones.append(StackedZone(side, prices[start], prices[i - 1], i - start))
                start = i
    return zones


def side_flows(bar: FlowBar) -> tuple[SideFlow, ...]:
    executed = {
        BookSide.BID: {lv.price_ticks: lv.bid_volume for lv in bar.footprint if lv.bid_volume},
        BookSide.ASK: {lv.price_ticks: lv.ask_volume for lv in bar.footprint if lv.ask_volume},
    }
    out = []
    for side in (BookSide.BID, BookSide.ASK):
        added = removed = cancelled = 0
        beyond = []
        for (flow_side, price), flow in bar.level_flow.items():
            if flow_side is not side:
                continue
            done = executed[side].get(price, 0)
            added += flow.added
            removed += flow.removed
            cancelled += max(0, flow.removed - done)
            if done > flow.max_displayed:
                beyond.append((price, done, flow.max_displayed, flow.added))
        for price, done in executed[side].items():  # traded where the book never showed the price
            if (side, price) not in bar.level_flow:
                beyond.append((price, done, 0, 0))
        out.append(
            SideFlow(side, added, removed, sum(executed[side].values()), cancelled, tuple(sorted(beyond)))
        )
    return tuple(out)


def _book_sens(side: BookSide) -> Sens:
    return Sens.BID if side is BookSide.BID else Sens.ASK


def _median(values: Sequence[float]) -> float:
    return float(statistics.median(values))


# ---------------------------------------------------------------------------------- analyzer
@dataclass(slots=True)
class _FollowUp:
    event: FlowEvent
    passive: BookSide
    zone: tuple[int, int]
    next_start_ns: int
    bars: int = 0
    extreme: int | None = None
    last_end_ns: int = 0
    status: QualityStatus = QualityStatus.OK
    gaps: list[str] = field(default_factory=list)


class SymbolAnalyzer:
    """Analysis v1 of ONE symbol, fed with its closed bars in order."""

    def __init__(
        self,
        symbol: str,
        spec: InstrumentSpec,
        settings: OrderFlowSettings,
        params: OrderFlowAnalysisSettings,
    ) -> None:
        self.symbol = symbol
        self.spec = spec
        self.settings = settings
        self.params = params
        root = spec.root
        self.min_imbalance = params.imbalance.min_volume.get(root)
        self.withdrawal_min = params.liquidity.withdrawal_min.get(root)
        self.reconstitution_min = params.liquidity.reconstitution_min.get(root)
        n = params.baseline_bars
        self._levels: dict[BookSide, deque[tuple[int, ...]]] = {
            BookSide.BID: deque(maxlen=n),
            BookSide.ASK: deque(maxlen=n),
        }
        """Aggressive volumes per price (> 0) against each side, in the previous complete bars."""
        self._cancelled: dict[BookSide, deque[int]] = {
            BookSide.BID: deque(maxlen=n),
            BookSide.ASK: deque(maxlen=n),
        }
        """Estimated cancellations of each side near the best price, in the previous complete book flows."""
        self._refills: dict[BookSide, deque[int]] = {
            BookSide.BID: deque(maxlen=n),
            BookSide.ASK: deque(maxlen=n),
        }
        """Largest reconstitution observed on each side (contracts beyond the displayed size, 0 when
        none), in the previous complete book flows."""
        self._pending: list[_FollowUp] = []
        self._events_by_bar: dict[int, tuple[str, ...]] = {}
        self._rank = 0
        self.totals = AnalysisTotals()
        self.detectors = OrderFlowDetectors(self)

    # ------------------------------------------------------------------ entry points
    def on_bar(self, bar: FlowBar) -> AnalysisStep:
        revisions = self._revisions(bar)
        events = self._follow(bar)
        self._rank = 0
        content = tuple(bar.content_gaps())
        book = tuple(bar.book_flow_gaps())
        t = self.totals
        t.bars += 1
        imbalances: list[Imbalance] = []
        stacked: list[StackedZone] = []
        high = low = None
        checks: tuple[AbsorptionCheck, ...] = ()
        low_ticks, high_ticks = bar.low_ticks, bar.high_ticks
        traded = bar.trades > 0 and low_ticks is not None and high_ticks is not None
        mine: list[FlowEvent] = []
        if not content:
            t.content_complete += 1
        close_ticks = bar.close_ticks
        if not content and low_ticks is not None and high_ticks is not None and close_ticks is not None:
            imbalances = diagonal_imbalances(
                bar.footprint, low_ticks, high_ticks, self.params.imbalance.ratio, self.min_imbalance
            )
            stacked = stacked_zones(imbalances, self.params.imbalance.stacked_min_levels)
            t.imbalances.update(i.side for i in imbalances)
            t.stacked.update(z.side for z in stacked)
            mine.extend(self._stacked_event(bar, zone, imbalances) for zone in stacked)
            high, low = self._edges(bar)
            checks = tuple(
                self._absorption(bar, side, low_ticks, high_ticks, close_ticks)
                for side in (BookSide.BID, BookSide.ASK)
            )
            for check in checks:
                t.absorption_checks += check.missing is None
                if check.clue and check.baseline is not None and check.ratio is not None:
                    event = self._absorption_event(bar, check, check.baseline, check.ratio, book)
                    mine.append(event)
                    self._pending.append(_FollowUp(event, check.passive, check.zone, bar.end_ns))
        flows: tuple[SideFlow, ...] = ()
        if not book:
            t.book_complete += 1
            flows = side_flows(bar)
            mine.extend(self._liquidity_events(bar, flows))
        measures, detected = self.detectors.on_bar(bar, content)
        mine.extend(detected)
        self._remember(bar, flows, content, traded)
        for event in mine:
            t.events[event.kind] += 1
        self._events_by_bar[bar.start_ns] = tuple(e.event_id for e in mine)
        while len(self._events_by_bar) > _EVENTS_REMEMBERED:
            del self._events_by_bar[next(iter(self._events_by_bar))]
        analysis = BarAnalysis(
            self.symbol,
            bar.start_ns,
            bar.end_ns,
            content,
            book,
            tuple(imbalances),
            tuple(stacked),
            high,
            low,
            flows,
            checks,
            measures,
        )
        return AnalysisStep(analysis, tuple(events + mine), revisions)

    def finish(self) -> list[FlowEvent]:
        """End of the stream: the follow-ups still open are undetermined."""
        why = "flux terminé avant la fin du suivi"
        out = [self._verdict(f, EventKind.SUIVI_INDETERMINE, why) for f in self._pending]
        self._pending = []
        return out

    # ------------------------------------------------------------------ helpers
    def _px(self, ticks: int) -> str:
        return f"{self.spec.ticks_to_price(ticks):.2f}"

    def _points(self, ticks: int) -> float:
        return float(self.spec.ticks_to_price(ticks))

    def _zone_text(self, zone: tuple[int, int]) -> str:
        low, high = zone
        return self._px(low) if low == high else f"{self._px(low)} à {self._px(high)}"

    def _metric(
        self,
        name: str,
        value: float | int,
        unit: Unit,
        *,
        ts_ns: int,
        refs: tuple[str, ...],
        quality: QualityStatus,
        estimated: bool = False,
    ) -> MetricValue:
        """A computed fact (formula docs/formulas/orderflow_v1.md), known at the end of the bar ``ts_ns``,
        computed when that bar closed (end + close grace, stream time)."""
        return MetricValue(
            name=name,
            value=value,
            unit=unit,
            provenance=Provenance.MODEL_ESTIMATED if estimated else Provenance.INTERNALLY_CALCULATED,
            source=Source.FLUXES,
            ts_computed_ns=ts_ns + self.settings.close_grace_ns,
            ts_event_ns=ts_ns,
            formula_id=FORMULA_ID,
            input_refs=refs,
            quality=quality,
        )

    def _fact(
        self, bar: FlowBar, name: str, value: float | int, unit: Unit, *, estimated: bool = False
    ) -> MetricValue:
        return self._metric(
            name,
            value,
            unit,
            ts_ns=bar.end_ns,
            refs=(_bar_ref(bar),),
            quality=bar.status,
            estimated=estimated,
        )

    def _unavailable(self, bar: FlowBar, name: str, unit: Unit, reason: str) -> MetricValue:
        ts = bar.end_ns + self.settings.close_grace_ns
        return MetricValue.unavailable(name, unit, Source.FLUXES, ts, reason)

    def _event(
        self,
        bar: FlowBar,
        kind: EventKind,
        nature: Nature,
        text: str,
        facts: Sequence[MetricValue],
        per_price: Sequence[tuple[int, Mapping[str, int]]],
        parameters: Mapping[str, float | int],
        zone: tuple[int, int] | None,
        sens: Sens | None,
    ) -> FlowEvent:
        """An event of the bar being analysed; its id: symbol, bar start (UTC), kind, rank in the bar."""
        self._rank += 1
        stamp = ns_to_zone(bar.start_ns, "UTC")
        return FlowEvent(
            event_id=f"{self.symbol}-{stamp:%Y%m%dT%H%M%S}Z-{_CODES[kind]}-{self._rank}",
            kind=kind,
            nature=nature,
            symbol=self.symbol,
            at_ns=bar.end_ns,
            window=(bar.start_ns, bar.end_ns),
            text=text,
            facts=tuple(facts),
            per_price=tuple(per_price),
            parameters=MappingProxyType(dict(parameters)),
            quality=bar.status,
            reasons=bar.reasons,
            zone=zone,
            sens=sens,
        )

    # ------------------------------------------------------------------ imbalances and auctions
    def _stacked_event(self, bar: FlowBar, zone: StackedZone, imbalances: Sequence[Imbalance]) -> FlowEvent:
        levels = sorted(
            (
                i
                for i in imbalances
                if i.side is zone.side and zone.low_ticks <= i.price_ticks <= zone.high_ticks
            ),
            key=lambda i: i.price_ticks,
        )
        ratio = self.params.imbalance.ratio
        if zone.side is AggressorSide.BUY:
            who, rule = "acheteurs", f"achats agressifs >= {ratio:g} x les ventes agressives un tick plus bas"
        else:
            who, rule = "vendeurs", f"ventes agressives >= {ratio:g} x les achats agressifs un tick plus haut"
        dominant = sum(i.volume for i in levels)
        opposite = sum(i.opposite for i in levels)
        text = (
            f"{zone.levels} déséquilibres diagonaux {who} empilés de "
            f"{self._zone_text((zone.low_ticks, zone.high_ticks))} (à chaque prix : {rule}, et au moins "
            f"{self.min_imbalance} contrats) ; {dominant} contrats contre {opposite}"
        )
        facts = (
            self._fact(bar, "niveaux_empiles", zone.levels, Unit.COUNT),
            self._fact(bar, "volume_dominant_zone", dominant, Unit.CONTRACTS),
            self._fact(bar, "volume_oppose_diagonal_zone", opposite, Unit.CONTRACTS),
            self._fact(bar, "bas_zone", self._points(zone.low_ticks), Unit.INDEX_POINTS),
            self._fact(bar, "haut_zone", self._points(zone.high_ticks), Unit.INDEX_POINTS),
        )
        per_price = [
            (i.price_ticks, {"volume_dominant": i.volume, "volume_oppose_diagonal": i.opposite})
            for i in levels
        ]
        params = {
            "ratio": ratio,
            "volume_min": self.min_imbalance,
            "niveaux_min": self.params.imbalance.stacked_min_levels,
        }
        return self._event(
            bar,
            EventKind.DESEQUILIBRES_EMPILES,
            Nature.FAIT_OBSERVE,
            text,
            facts,
            per_price,
            params,
            (zone.low_ticks, zone.high_ticks),
            Sens.ACHAT if zone.side is AggressorSide.BUY else Sens.VENTE,
        )

    def _edges(self, bar: FlowBar) -> tuple[AuctionEdge | None, AuctionEdge | None]:
        if bar.high_ticks is None or bar.low_ticks is None or bar.high_ticks == bar.low_ticks:
            return None, None
        m = self.params.unfinished_auction.min_volume_each_side
        levels = {lv.price_ticks: lv for lv in bar.footprint}
        edges = []
        for price in (bar.high_ticks, bar.low_ticks):
            lv = levels[price]
            edges.append(
                AuctionEdge(price, lv.bid_volume, lv.ask_volume, lv.bid_volume >= m and lv.ask_volume >= m)
            )
        high, low = edges
        t = self.totals
        t.edges_assessed += 1
        t.unfinished_high += high.unfinished
        t.unfinished_low += low.unfinished
        return high, low

    # ------------------------------------------------------------------ absorption
    def _absorption(
        self, bar: FlowBar, passive: BookSide, low: int, high: int, close: int
    ) -> AbsorptionCheck:
        p = self.params.absorption
        width = p.zone_ticks - 1
        if passive is BookSide.BID:
            zone = (low, min(low + width, high))
            rebound = close - low
        else:
            zone = (max(high - width, low), high)
            rebound = high - close
        inside = [lv for lv in bar.footprint if zone[0] <= lv.price_ticks <= zone[1]]
        if passive is BookSide.BID:
            volumes = [(lv.price_ticks, lv.bid_volume) for lv in inside]
            opposite = sum(lv.ask_volume for lv in inside)
            trades = sum(lv.bid_trades for lv in inside)
        else:
            volumes = [(lv.price_ticks, lv.ask_volume) for lv in inside]
            opposite = sum(lv.bid_volume for lv in inside)
            trades = sum(lv.ask_trades for lv in inside)
        aggressive = sum(v for _, v in volumes)
        peak_price, peak = max(volumes, key=lambda pv: (pv[1], pv[0])) if volumes else (zone[0], 0)
        history = self._levels[passive]
        baseline: float | None = None
        ratio: float | None = None
        missing: str | None = None
        if len(history) < self.params.baseline_bars:
            missing = (
                f"référence incomplète : {len(history)} barre(s) complète(s) sur {self.params.baseline_bars}"
            )
        else:
            values = [v for bar_values in history for v in bar_values]
            if values:
                baseline = _median(values)
                ratio = peak / baseline
            else:
                missing = "référence vide : aucune transaction de ce côté dans les barres précédentes"
        clue = (
            missing is None
            and ratio is not None
            and ratio >= p.volume_multiple
            and aggressive > opposite
            and trades >= p.min_trades
            and rebound >= p.min_rebound_ticks
        )
        return AbsorptionCheck(
            passive,
            zone,
            aggressive,
            opposite,
            peak_price,
            peak,
            trades,
            rebound,
            baseline,
            ratio,
            clue,
            missing,
        )

    def _absorption_event(
        self, bar: FlowBar, check: AbsorptionCheck, baseline: float, ratio: float, book_gaps: Sequence[str]
    ) -> FlowEvent:
        p = self.params.absorption
        if check.passive is BookSide.BID:
            who, verb, where = "acheteurs passifs au bas de la barre", "vendus", "au-dessus du bas"
        else:
            who, verb, where = "vendeurs passifs au haut de la barre", "achetés", "sous le haut"
        facts = [
            self._fact(bar, "volume_agressif_zone", check.aggressive_volume, Unit.CONTRACTS),
            self._fact(bar, "volume_agressif_oppose_zone", check.opposite_volume, Unit.CONTRACTS),
            self._fact(bar, "volume_max_a_un_prix_zone", check.peak_volume, Unit.CONTRACTS),
            self._fact(bar, "prix_du_volume_max", self._points(check.peak_price_ticks), Unit.INDEX_POINTS),
            self._fact(bar, "reference_mediane_par_prix", baseline, Unit.CONTRACTS),
            self._fact(bar, "rapport_a_la_reference", round(ratio, 3), Unit.RATIO),
            self._fact(bar, "transactions_agressives_zone", check.trades, Unit.COUNT),
            self._fact(bar, "rebond_cloture_ticks", check.rebound_ticks, Unit.TICKS),
        ]
        per_price: list[tuple[int, Mapping[str, int]]] = []
        levels = {lv.price_ticks: lv for lv in bar.footprint}
        flows = bar.level_flow
        beyond_total: int | None = None
        if not book_gaps:
            beyond_total = 0
        for price in range(check.zone[0], check.zone[1] + 1):
            lv = levels.get(price)
            done = 0 if lv is None else lv.bid_volume if check.passive is BookSide.BID else lv.ask_volume
            other = 0 if lv is None else lv.ask_volume if check.passive is BookSide.BID else lv.bid_volume
            detail = {"volume_agressif": done, "volume_agressif_oppose": other}
            flow = flows.get((check.passive, price))
            if not book_gaps:
                shown = 0 if flow is None else flow.max_displayed
                detail["affiche_max"] = shown
                detail["ajoute_pres_du_meilleur"] = 0 if flow is None else flow.added
                if beyond_total is not None:
                    beyond_total += max(0, done - shown)
            per_price.append((price, detail))
        if beyond_total is None:
            reason = "flux du carnet incomplet : " + " ; ".join(book_gaps)
            facts.append(self._unavailable(bar, "execute_au_dela_de_l_affiche_zone", Unit.CONTRACTS, reason))
            book_text = "renouvellement de la liquidité affichée non évaluable (flux du carnet incomplet)"
        else:
            facts.append(self._fact(bar, "execute_au_dela_de_l_affiche_zone", beyond_total, Unit.CONTRACTS))
            book_text = (
                f"{beyond_total} contrat(s) exécuté(s) au-delà de la quantité affichée maximale dans la zone "
                "(liquidité affichée renouvelée)"
                if beyond_total
                else "aucune exécution au-delà de la quantité affichée maximale dans la zone"
            )
        text = (
            f"absorption potentielle par des {who} ({self._zone_text(check.zone)}) : "
            f"{check.aggressive_volume} "
            f"contrats {verb} agressivement dans la zone en {check.trades} transactions (contre "
            f"{check.opposite_volume} dans l'autre sens), jusqu'à {check.peak_volume} à "
            f"{self._px(check.peak_price_ticks)}, {ratio:.1f} x la référence {baseline:g} ; clôture à "
            f"{check.rebound_ticks} tick(s) {where} ; "
            f"{book_text}. Indice, pas une preuve de retournement : suivi sur {p.continuation_bars} barre(s)"
        )
        params = {
            "zone_ticks": p.zone_ticks,
            "multiple_volume": p.volume_multiple,
            "transactions_min": p.min_trades,
            "rebond_min_ticks": p.min_rebound_ticks,
            "barres_reference": self.params.baseline_bars,
            "barres_suivi": p.continuation_bars,
        }
        return self._event(
            bar,
            EventKind.ABSORPTION_POTENTIELLE,
            Nature.INDICE,
            text,
            facts,
            per_price,
            params,
            check.zone,
            _book_sens(check.passive),
        )

    def _follow(self, bar: FlowBar) -> list[FlowEvent]:
        out: list[FlowEvent] = []
        still: list[_FollowUp] = []
        for f in self._pending:
            verdict = self._advance(f, bar)
            if verdict is None:
                still.append(f)
            else:
                out.append(verdict)
        self._pending = still
        return out

    def _advance(self, f: _FollowUp, bar: FlowBar) -> FlowEvent | None:
        if bar.start_ns != f.next_start_ns:
            label = self.settings.label
            gap = f"aucune barre de {label(f.next_start_ns)} à {label(bar.start_ns)}"
            return self._verdict(f, EventKind.SUIVI_INDETERMINE, gap)
        f.bars += 1
        f.next_start_ns = f.last_end_ns = bar.end_ns
        f.status = worse(f.status, bar.status)
        edge = bar.low_ticks if f.passive is BookSide.BID else bar.high_ticks
        if edge is not None:
            if f.extreme is None:
                f.extreme = edge
            else:
                f.extreme = min(f.extreme, edge) if f.passive is BookSide.BID else max(f.extreme, edge)
        beyond = edge is not None and (edge < f.zone[0] if f.passive is BookSide.BID else edge > f.zone[1])
        if beyond:
            return self._verdict(f, EventKind.CONTINUATION, None)
        gaps = bar.content_gaps()
        if gaps:
            f.gaps.append(f"barre de {self.settings.label(bar.start_ns)} : {', '.join(gaps)}")
        if f.bars >= self.params.absorption.continuation_bars:
            if f.gaps:
                return self._verdict(f, EventKind.SUIVI_INDETERMINE, " ; ".join(f.gaps))
            return self._verdict(f, EventKind.ECHEC_CONTINUATION, None)
        return None

    def _verdict(self, f: _FollowUp, kind: EventKind, why: str | None) -> FlowEvent:
        origin = f.event
        sellers = f.passive is BookSide.BID
        flow, beyond_word = ("ventes agressives", "sous") if sellers else ("achats agressifs", "au-dessus de")
        k = self.params.absorption.continuation_bars
        reached = "aucune transaction" if f.extreme is None else f"extrême atteint {self._px(f.extreme)}"
        zone = self._zone_text(f.zone)
        if kind is EventKind.CONTINUATION:
            text = (
                f"suite de {origin.event_id} : transaction(s) {beyond_word} la zone ({zone}) "
                f"dans la barre suivante n° {f.bars} ({reached}) : les {flow} ont continué, "
                "l'indice d'absorption n'a pas tenu"
            )
        elif kind is EventKind.ECHEC_CONTINUATION:
            text = (
                f"suite de {origin.event_id} : aucune transaction {beyond_word} la zone ({zone}) "
                f"pendant les {k} barres suivantes ({reached}) : échec de continuation des {flow} "
                "(fait observé, pas une prévision)"
            )
        else:
            text = f"suite de {origin.event_id} : indéterminée ({why})"
        ts = f.last_end_ns or origin.at_ns
        values: list[tuple[str, float | int, Unit]] = [("barres_suivies", f.bars, Unit.COUNT)]
        if f.extreme is not None:
            distance = f.extreme - f.zone[0] if sellers else f.zone[1] - f.extreme
            values.append(("extreme_atteint_pendant_le_suivi", self._points(f.extreme), Unit.INDEX_POINTS))
            values.append(("ecart_au_bord_de_zone_ticks", distance, Unit.TICKS))
        facts = [
            self._metric(name, value, unit, ts_ns=ts, refs=(origin.event_id,), quality=f.status)
            for name, value, unit in values
        ]
        event = FlowEvent(
            event_id=f"{origin.event_id}-SUIVI",
            kind=kind,
            nature=Nature.FAIT_OBSERVE,
            symbol=self.symbol,
            at_ns=ts,
            window=(origin.window[0], ts),
            text=text,
            facts=tuple(facts),
            per_price=(),
            parameters=MappingProxyType({"barres_suivi": k}),
            quality=f.status,
            reasons=tuple(f.gaps),
            zone=f.zone,
            refers_to=origin.event_id,
            sens=origin.sens,
        )
        self.totals.events[kind] += 1
        return event

    # ------------------------------------------------------------------ liquidity
    def _liquidity_events(self, bar: FlowBar, flows: Sequence[SideFlow]) -> list[FlowEvent]:
        out: list[FlowEvent] = []
        q = self.params.liquidity
        for flow in flows:
            side_fr = "bid" if flow.side is BookSide.BID else "ask"
            history = self._cancelled[flow.side]
            cancelled = flow.cancelled_estimate
            change = flow.added - flow.removed  # < 0: the displayed liquidity near the best decreased
            if len(history) >= self.params.baseline_bars and cancelled >= self.withdrawal_min and change < 0:
                median = _median(history)
                if median > 0 and cancelled >= q.withdrawal_multiple * median:
                    ratio = round(cancelled / median, 3)
                    text = (
                        f"retrait de liquidité inhabituel côté {side_fr} près du meilleur prix "
                        f"(estimation) : {cancelled} contrats retirés hors exécutions ({ratio:.1f} x la "
                        f"médiane {median:g} des {len(history)} barres précédentes), et plus de liquidité "
                        f"retirée ({flow.removed}, exécutions comprises) qu'ajoutée ({flow.added}) ; "
                        "liquidité affichée, jamais garantie"
                    )
                    facts: tuple[MetricValue, ...] = (
                        self._fact(bar, "liquidite_ajoutee_pres_du_meilleur", flow.added, Unit.CONTRACTS),
                        self._fact(bar, "liquidite_retiree_pres_du_meilleur", flow.removed, Unit.CONTRACTS),
                        self._fact(bar, "variation_liquidite_pres_du_meilleur", change, Unit.CONTRACTS),
                        self._fact(bar, "volume_execute_contre_ce_cote", flow.executed, Unit.CONTRACTS),
                        self._fact(bar, "annulations_estimees", cancelled, Unit.CONTRACTS, estimated=True),
                        self._fact(
                            bar, "retrait_net_estime", flow.net_withdrawal, Unit.CONTRACTS, estimated=True
                        ),
                        self._fact(
                            bar,
                            "reference_mediane_annulations_estimees",
                            median,
                            Unit.CONTRACTS,
                            estimated=True,
                        ),
                        self._fact(bar, "rapport_a_la_reference", ratio, Unit.RATIO, estimated=True),
                    )
                    params = {
                        "multiple_retrait": q.withdrawal_multiple,
                        "retrait_min": self.withdrawal_min,
                        "barres_reference": self.params.baseline_bars,
                        "ticks_du_meilleur_prix": self.settings.book_near_ticks,
                    }
                    out.append(
                        self._event(
                            bar,
                            EventKind.RETRAIT_LIQUIDITE,
                            Nature.ESTIMATION,
                            text,
                            facts,
                            (),
                            params,
                            None,
                            _book_sens(flow.side),
                        )
                    )
            best = self._refill(flow)
            refills = self._refills[flow.side]
            if best is not None:
                self.totals.reconstitutions_observed += 1
            if best is not None and len(refills) >= self.params.baseline_bars:
                beyond, price, done, shown, added = best
                median = _median(refills)
                if beyond < q.reconstitution_reference_multiple * median:
                    continue  # observed, as in almost every bar: kept in the bar record, not an event
                who = "acheteurs passifs (bid)" if flow.side is BookSide.BID else "vendeurs passifs (ask)"
                ratio_text = f"{beyond / median:.1f} x" if median else "au-dessus de"
                text = (
                    f"reconstitution de liquidité inhabituelle des {who} à {self._px(price)} : {done} "
                    f"contrats exécutés pour au plus {shown} affichés à la fois ({beyond} au-delà, "
                    f"{ratio_text} la médiane {median:g} des {len(refills)} barres précédentes ; {added} "
                    "ajoutés à ce prix près du meilleur) : liquidité affichée renouvelée pendant la barre "
                    "(nouveaux ordres ou ordres à quantité partiellement affichée : les données ne "
                    "permettent pas de distinguer)"
                )
                facts = (
                    self._fact(bar, "prix", self._points(price), Unit.INDEX_POINTS),
                    self._fact(bar, "volume_execute_au_prix", done, Unit.CONTRACTS),
                    self._fact(bar, "quantite_affichee_maximale_au_prix", shown, Unit.CONTRACTS),
                    self._fact(bar, "execute_au_dela_de_l_affiche", beyond, Unit.CONTRACTS),
                    self._fact(bar, "ajoute_au_prix_pres_du_meilleur", added, Unit.CONTRACTS),
                    self._fact(bar, "reference_mediane_au_dela_de_l_affiche", median, Unit.CONTRACTS),
                )
                per_price = [
                    (p, {"volume_execute": d, "affiche_max": s, "ajoute_pres_du_meilleur": a})
                    for p, d, s, a in flow.beyond_displayed
                ]
                params = {
                    "multiple_reconstitution": q.reconstitution_multiple,
                    "au_dela_min": self.reconstitution_min,
                    "multiple_reference": q.reconstitution_reference_multiple,
                    "barres_reference": self.params.baseline_bars,
                }
                out.append(
                    self._event(
                        bar,
                        EventKind.RECONSTITUTION_LIQUIDITE,
                        Nature.FAIT_OBSERVE,
                        text,
                        facts,
                        per_price,
                        params,
                        (price, price),
                        _book_sens(flow.side),
                    )
                )
        return out

    def _refill(self, flow: SideFlow) -> tuple[int, int, int, int, int] | None:
        """The price of the side with the largest reconstitution observed in the bar, if any:
        (beyond, price, executed, max displayed, added near the best)."""
        q = self.params.liquidity
        candidates = [
            (done - shown, price, done, shown, added)
            for price, done, shown, added in flow.beyond_displayed
            if done >= q.reconstitution_multiple * shown and done - shown >= self.reconstitution_min
        ]
        return max(candidates) if candidates else None

    # ------------------------------------------------------------------ history
    def _remember(
        self, bar: FlowBar, flows: Sequence[SideFlow], content: Sequence[str], traded: bool
    ) -> None:
        if not content and traded:
            for side, values in (
                (BookSide.BID, tuple(lv.bid_volume for lv in bar.footprint if lv.bid_volume)),
                (BookSide.ASK, tuple(lv.ask_volume for lv in bar.footprint if lv.ask_volume)),
            ):
                self._levels[side].append(values)
        for flow in flows:
            self._cancelled[flow.side].append(flow.cancelled_estimate)
            best = self._refill(flow)
            self._refills[flow.side].append(best[0] if best is not None else 0)

    def _revisions(self, bar: FlowBar) -> tuple[Revision, ...]:
        out = []
        for start, count in bar.late_trades_by_bar.items():
            out.append(Revision(self.symbol, start, count, bar.end_ns, self._events_by_bar.get(start, ())))
        self.totals.revisions += len(out)
        return tuple(out)


def _bar_ref(bar: FlowBar) -> str:
    return f"barre {bar.symbol} {format_ns_iso(bar.start_ns)}"


class OrderFlowAnalysis:
    """One ``SymbolAnalyzer`` per symbol, created on its first bar."""

    def __init__(self, settings: OrderFlowSettings, params: OrderFlowAnalysisSettings) -> None:
        self.settings = settings
        self.params = params
        self.analyzers: dict[str, SymbolAnalyzer] = {}

    def on_bar(self, bar: FlowBar, spec: InstrumentSpec) -> AnalysisStep:
        analyzer = self.analyzers.get(bar.symbol)
        if analyzer is None:
            analyzer = self.analyzers[bar.symbol] = SymbolAnalyzer(
                bar.symbol, spec, self.settings, self.params
            )
        return analyzer.on_bar(bar)

    def finish(self) -> list[FlowEvent]:
        out: list[FlowEvent] = []
        for symbol in sorted(self.analyzers):
            out.extend(self.analyzers[symbol].finish())
        return out
