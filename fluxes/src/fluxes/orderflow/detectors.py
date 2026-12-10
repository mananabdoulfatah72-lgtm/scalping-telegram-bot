"""Order-flow detectors of the elements 4.4 B, D, E and F (docs/formulas/orderflow_v1.md, sections 15 to 26).

Each detector reads one closed bar, takes a measure (``measures.py``) and compares it with its reference:
the median of the same measure over the previous ``baseline_bars`` bars whose required data were complete.
An event is emitted only once that reference is full and the starting threshold of config/orderflow.yaml is
met. Nothing here is statistically validated; every event states what it is (an observed fact or a clue)
and keeps the quantities that justify it. Pure: no clock is read.

Data each detector needs complete on the bar:

* every message received (no lost message, no interruption, no excluded trade): the snapshots of the
  platform's book, the quotes, the book increments per second, the traded prices (breakouts, profile);
* the aggressor side of every trade as well: crossings, potential sweeps, accelerations, divergences,
  exhaustion of the displayed liquidity.
"""

from __future__ import annotations

import statistics
from collections import deque
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from fluxes.contracts.events import Nature, Sens
from fluxes.core.enums import AggressorSide, BookSide
from fluxes.core.metrics import MetricValue
from fluxes.core.units import Unit
from fluxes.orderflow import measures as m
from fluxes.orderflow.bars import FlowBar
from fluxes.orderflow.kinds import EventKind

if TYPE_CHECKING:
    from fluxes.orderflow.analysis import FlowEvent, SymbolAnalyzer

NS_PER_S: Final = 1_000_000_000
NS_PER_MS: Final = 1_000_000
BID: Final = BookSide.BID
ASK: Final = BookSide.ASK
BUY: Final = AggressorSide.BUY
SELL: Final = AggressorSide.SELL
_SIDE_FR: Final[Mapping[BookSide, str]] = MappingProxyType({BID: "bid", ASK: "ask"})


def _median(values: Iterable[float]) -> float:
    return float(statistics.median(values))


# ---------------------------------------------------------------------------------- results
@dataclass(frozen=True, slots=True)
class BarMeasures:
    """What the detectors measured on one bar. A missing entry or None: not measurable on this bar (the
    bar's gaps say why)."""

    concentration: Mapping[BookSide, m.Concentration]
    """Displayed book of the last platform snapshot of the bar."""
    concentration_at_ns: int | None
    ofi: int | None
    ofi_per_depth: float | None
    """OFI / mean displayed size at the best prices."""
    depth: Mapping[BookSide, m.DepthStats]
    busiest_second: tuple[int, int, int] | None
    """(Unix second, bid increments, ask increments) of the second with the most book increments."""
    book_updates: int
    imbalance_change: float | None
    """Mean depth imbalance of the bar minus that of the previous bar."""
    windows: Mapping[AggressorSide, m.WindowPeak]
    crossings: tuple[m.Crossing, ...]
    """Fastest crossings of at least ``moves.crossing_min_ticks`` ticks, one per aggressive run."""
    range: tuple[int, int] | None
    """(low, high) of the previous ``moves.range_bars`` bars of the trading day, None unless all their
    prices are known."""
    profile: m.ProfileZones | None


@dataclass(slots=True)
class DetectorTotals:
    snapshot_bars: int = 0
    """Bars with every message and at least ``dom.min_snapshots`` platform snapshots."""
    ofi_bars: int = 0
    crossings: int = 0
    breakouts: int = 0
    breakouts_held: int = 0
    """Breakouts whose close stayed beyond the level for ``moves.rejection_bars`` bars (no event)."""
    follow_ups_dropped: int = 0
    """Breakouts or potential sweeps whose follow-up met a bar with missing data (no event)."""


@dataclass(frozen=True, slots=True)
class _Mark:
    start_ns: int
    high: int
    low: int
    close: int
    cvd: int
    cvd_since_ns: int
    prices_ok: bool
    content_ok: bool


@dataclass(slots=True)
class _Breakout:
    up: bool
    level: int
    range_bars: int
    start_ns: int
    extreme: int
    bars_after: int = 0
    beyond: dict[int, list[int]] = field(default_factory=dict)
    """price beyond the level -> [aggressive buy volume, aggressive sell volume]."""

    def add(self, bar: FlowBar) -> None:
        for lv in bar.footprint:
            if (lv.price_ticks > self.level) if self.up else (lv.price_ticks < self.level):
                row = self.beyond.setdefault(lv.price_ticks, [0, 0])
                row[0] += lv.ask_volume
                row[1] += lv.bid_volume
        edge = bar.high_ticks if self.up else bar.low_ticks
        if edge is not None:
            self.extreme = max(self.extreme, edge) if self.up else min(self.extreme, edge)


@dataclass(slots=True)
class _Sweep:
    crossing: m.Crossing
    level: int
    start_ns: int
    bars_after: int = 0


# ---------------------------------------------------------------------------------- detectors
class OrderFlowDetectors:
    """Detectors of one symbol, fed by its ``SymbolAnalyzer`` with each closed bar, in order."""

    def __init__(self, host: SymbolAnalyzer) -> None:
        self.host = host
        p = host.params
        n = self.n = p.baseline_bars
        self.concentration_min = p.dom.concentration_min.get(host.spec.root)
        self._largest: dict[BookSide, deque[int]] = {BID: deque(maxlen=n), ASK: deque(maxlen=n)}
        self._ofi: deque[int] = deque(maxlen=n)
        self._cv: dict[BookSide, deque[float]] = {BID: deque(maxlen=n), ASK: deque(maxlen=n)}
        self._depth: dict[BookSide, deque[float]] = {BID: deque(maxlen=n), ASK: deque(maxlen=n)}
        self._rapid: deque[int] = deque(maxlen=n)
        self._imbalance_moves: deque[float] = deque(maxlen=n)
        self._imbalance_levels: deque[float] = deque(maxlen=n)
        """|Mean depth imbalance| of the previous bars read with enough snapshots (no-reaction reference)."""
        self._last_imbalance: tuple[int, float] | None = None
        self._windows: dict[AggressorSide, deque[int]] = {BUY: deque(maxlen=n), SELL: deque(maxlen=n)}
        self._deltas: deque[int] = deque(maxlen=n)
        self._marks: deque[_Mark] = deque(maxlen=p.moves.range_bars)
        self._day: str | None = None
        self._breakouts: dict[bool, _Breakout] = {}
        self._sweeps: list[_Sweep] = []
        self.profile = m.VolumeProfile()
        self._session: tuple[str, bool] | None = None
        self.zones: m.ProfileZones | None = None
        """High and low volume zones of the current session, as of the last bar (None before
        ``profile.min_bars`` bars)."""
        self.totals = DetectorTotals()

    # ------------------------------------------------------------------ entry point
    def on_bar(self, bar: FlowBar, content_gaps: Sequence[str]) -> tuple[BarMeasures, list[FlowEvent]]:
        prices_ok = not bar.price_gaps()
        content_ok = not content_gaps
        snapshots_ok = prices_ok and len(bar.book_samples) >= self.host.params.dom.min_snapshots
        self.totals.snapshot_bars += snapshots_ok
        if bar.trading_day != self._day:
            self._day = bar.trading_day
            self._marks.clear()
            self._breakouts.clear()
            self._sweeps.clear()
            self._last_imbalance = None
        events: list[FlowEvent] = []
        rejected = self._follow_breakouts(bar, prices_ok, events)
        self._follow_sweeps(bar, prices_ok, events)
        rng = self._range()

        concentration, concentration_at = self._concentration(bar, prices_ok, events)
        ofi, ofi_per_depth = self._pressure(bar, prices_ok, events)
        depth = self._depth_stats(bar) if snapshots_ok else {}
        self._instability(bar, depth, events)
        self._exhaustion(bar, depth, content_ok, events)
        for side, stats in depth.items():
            self._depth[side].append(stats.mean)
        busiest, updates = self._rapid_changes(bar, prices_ok, events)
        imbalance_change = self._imbalance_change(bar, snapshots_ok, events)
        self._no_reaction(bar, snapshots_ok, events)

        crossings: tuple[m.Crossing, ...] = ()
        windows: dict[AggressorSide, m.WindowPeak] = {}
        if content_ok:
            crossings = self._crossings(bar, events)
            self._sweep_starts(bar, crossings, rng, events)
            windows = self._accelerations(bar, events)
            self._divergence(bar, events)
            self._no_progress(bar, events)
            self._deltas.append(abs(bar.delta))
        if prices_ok and rng is not None:
            self._breakout_starts(bar, rng, rejected, events)
        self._mark(bar, prices_ok, content_ok)
        profile = self._profile(bar, prices_ok)
        measures = BarMeasures(
            concentration=MappingProxyType(concentration),
            concentration_at_ns=concentration_at,
            ofi=ofi,
            ofi_per_depth=ofi_per_depth,
            depth=MappingProxyType(depth),
            busiest_second=busiest,
            book_updates=updates,
            imbalance_change=imbalance_change,
            windows=MappingProxyType(windows),
            crossings=crossings,
            range=rng,
            profile=profile,
        )
        return measures, events

    # ------------------------------------------------------------------ helpers
    def _fact(self, bar: FlowBar, name: str, value: float | int, unit: Unit) -> MetricValue:
        return self.host._fact(bar, name, value, unit)

    def _ratio(self, value: float, median: float) -> float:
        return round(value / median, 3) if median else 0.0

    def _event(
        self,
        bar: FlowBar,
        kind: EventKind,
        nature: Nature,
        text: str,
        facts: Sequence[MetricValue],
        per_price: Sequence[tuple[int, Mapping[str, int]]],
        params: Mapping[str, float | int],
        zone: tuple[int, int] | None,
        sens: Sens | None,
    ) -> FlowEvent:
        return self.host._event(bar, kind, nature, text, facts, per_price, params, zone, sens)

    def _ms(self, ns: int) -> str:
        return self.host.settings.label(ns)

    # ------------------------------------------------------------------ 4.4 B: displayed book
    def _concentration(
        self, bar: FlowBar, prices_ok: bool, events: list[FlowEvent]
    ) -> tuple[dict[BookSide, m.Concentration], int | None]:
        if not bar.book_samples:
            return {}, None
        last = bar.book_samples[-1]
        q = self.host.params.dom
        out: dict[BookSide, m.Concentration] = {}
        for side, levels in ((BID, last.bids), (ASK, last.asks)):
            c = m.concentration(levels, bid=side is BID)
            if c is None:
                continue
            out[side] = c
            if not prices_ok:
                continue
            ref = self._largest[side]
            if len(ref) == self.n:
                median = _median(ref)
                if (
                    c.size >= self.concentration_min
                    and median > 0
                    and c.size >= q.concentration_multiple * median
                ):
                    events.append(self._concentration_event(bar, side, c, median, last.t_bridge_ns))
            ref.append(c.size)
        return out, last.t_bridge_ns

    def _concentration_event(
        self, bar: FlowBar, side: BookSide, c: m.Concentration, median: float, at_ns: int
    ) -> FlowEvent:
        h, q = self.host, self.host.params.dom
        text = (
            f"liquidité affichée concentrée côté {_SIDE_FR[side]} à {h._px(c.price_ticks)} : {c.size} "
            "contrats, "
            f"{c.share:.0%} des {c.total} affichés sur les {c.levels} meilleurs niveaux (indice de "
            f"concentration {c.hhi:.2f}), à {c.distance_ticks} tick(s) du meilleur prix, "
            f"{c.size / median:.1f} x la médiane {median:g} des plus gros niveaux de référence "
            f"(instantané de Quantower de {self._ms(at_ns)}). Liquidité affichée, jamais garantie : elle "
            "peut "
            "être retirée avant d'être atteinte"
        )
        facts = (
            self._fact(bar, "prix_niveau_le_plus_charge", h._points(c.price_ticks), Unit.INDEX_POINTS),
            self._fact(bar, "quantite_niveau_le_plus_charge", c.size, Unit.CONTRACTS),
            self._fact(bar, "part_du_niveau_le_plus_charge", round(c.share, 4), Unit.RATIO),
            self._fact(bar, "indice_concentration_herfindahl", round(c.hhi, 4), Unit.RATIO),
            self._fact(bar, "distance_au_meilleur_prix_ticks", c.distance_ticks, Unit.TICKS),
            self._fact(bar, "niveaux_lus", c.levels, Unit.COUNT),
            self._fact(bar, "liquidite_affichee_totale", c.total, Unit.CONTRACTS),
            self._fact(bar, "reference_mediane_plus_gros_niveau", median, Unit.CONTRACTS),
            self._fact(bar, "rapport_a_la_reference", self._ratio(c.size, median), Unit.RATIO),
        )
        params = {
            "multiple": q.concentration_multiple,
            "quantite_min": self.concentration_min,
            "barres_reference": self.n,
        }
        return self._event(
            bar,
            EventKind.CONCENTRATION_LIQUIDITE,
            Nature.FAIT_OBSERVE,
            text,
            facts,
            [(c.price_ticks, {"quantite_affichee": c.size})],
            params,
            (c.price_ticks, c.price_ticks),
            Sens.BID if side is BID else Sens.ASK,
        )

    def _pressure(
        self, bar: FlowBar, prices_ok: bool, events: list[FlowEvent]
    ) -> tuple[int | None, float | None]:
        if bar.ofi is None or not prices_ok:
            return None, None
        self.totals.ofi_bars += 1
        ofi = bar.ofi
        per_depth = round(ofi / bar.mean_best_depth, 4) if bar.mean_best_depth else None
        ref = self._ofi
        q = self.host.params.dom
        if len(ref) == self.n:
            median = _median(ref)
            if median > 0 and abs(ofi) >= q.pressure_multiple * median:
                events.append(self._pressure_event(bar, ofi, per_depth, median))
        ref.append(abs(ofi))
        return ofi, per_depth

    def _pressure_event(self, bar: FlowBar, ofi: int, per_depth: float | None, median: float) -> FlowEvent:
        side, other = ("bid", "ask") if ofi > 0 else ("ask", "bid")
        text = (
            f"pression du carnet côté {side} aux meilleurs prix : déséquilibre des flux (OFI, Cont, Kukanov "
            "et "
            f"Stoikov 2014) de {ofi:+d} contrats sur la barre ({bar.ofi_terms} mises à jour des meilleurs "
            "prix), "
            f"{abs(ofi) / median:.1f} x la médiane {median:g} des |OFI| de référence : les renforcements du "
            f"{side} et les affaiblissements de l'{other} (exécutions comprises) ont dominé"
        )
        facts = [
            self._fact(bar, "desequilibre_flux_meilleurs_prix", ofi, Unit.CONTRACTS),
            self._fact(bar, "mises_a_jour_des_meilleurs_prix", bar.ofi_terms, Unit.COUNT),
            self._fact(bar, "reference_mediane_ofi_absolu", median, Unit.CONTRACTS),
            self._fact(bar, "rapport_a_la_reference", self._ratio(abs(ofi), median), Unit.RATIO),
        ]
        if bar.mean_best_depth is not None:
            facts.append(
                self._fact(
                    bar, "taille_moyenne_aux_meilleurs_prix", round(bar.mean_best_depth, 3), Unit.CONTRACTS
                )
            )
        if per_depth is not None:
            facts.append(self._fact(bar, "ofi_par_taille_moyenne", per_depth, Unit.RATIO))
        params = {"multiple": self.host.params.dom.pressure_multiple, "barres_reference": self.n}
        return self._event(
            bar,
            EventKind.PRESSION_CARNET,
            Nature.FAIT_OBSERVE,
            text,
            facts,
            (),
            params,
            None,
            Sens.BID if ofi > 0 else Sens.ASK,
        )

    def _no_reaction(self, bar: FlowBar, snapshots_ok: bool, events: list[FlowEvent]) -> None:
        """Unusual depth imbalance of the displayed book (mean of the bar's snapshots) while the mid-price
        did not move towards the heavier side (section 30 of the method)."""
        current = bar.mean_imbalance
        if not snapshots_ok or current is None:
            return
        ref = self._imbalance_levels
        move = bar.mid_change_half_ticks
        if len(ref) == self.n and move is not None:
            median = _median(ref)
            multiple = self.host.params.dom.pressure_multiple  # the threshold of the book pressure
            if median > 0 and abs(current) >= multiple * median and move * current <= 0:
                events.append(self._no_reaction_event(bar, current, move, median))
        ref.append(abs(current))

    def _no_reaction_event(self, bar: FlowBar, imbalance: float, move: int, median: float) -> FlowEvent:
        side, way = ("bid", "aucune hausse") if imbalance > 0 else ("ask", "aucune baisse")
        levels = self.host.settings.book_levels
        text = (
            f"déséquilibre du carnet côté {side} sans réaction du prix : déséquilibre de profondeur moyen "
            f"de {imbalance:+.3f} ({levels} meilleurs niveaux, moyenne de {len(bar.book_samples)} "
            f"instantanés de Quantower), {abs(imbalance) / median:.1f} x la médiane {median:.3f} des barres "
            "de référence, mais le prix moyen (milieu du meilleur bid et du meilleur ask) a varié de "
            f"{move / 2:+g} tick(s) sur la barre : {way}. Liquidité affichée, jamais garantie"
        )
        facts = (
            self._fact(bar, "desequilibre_moyen_barre", round(imbalance, 6), Unit.RATIO),
            self._fact(bar, "variation_prix_moyen_ticks", move / 2, Unit.TICKS),
            self._fact(bar, "instantanes_lus", len(bar.book_samples), Unit.COUNT),
            self._fact(bar, "reference_mediane_desequilibre_absolu", round(median, 6), Unit.RATIO),
            self._fact(bar, "rapport_a_la_reference", self._ratio(abs(imbalance), median), Unit.RATIO),
        )
        params = {
            "multiple": self.host.params.dom.pressure_multiple,
            "barres_reference": self.n,
            "niveaux": levels,
            "instantanes_min": self.host.params.dom.min_snapshots,
        }
        return self._event(
            bar,
            EventKind.PRESSION_SANS_REACTION,
            Nature.FAIT_OBSERVE,
            text,
            facts,
            (),
            params,
            None,
            Sens.BID if imbalance > 0 else Sens.ASK,
        )

    def _depth_stats(self, bar: FlowBar) -> dict[BookSide, m.DepthStats]:
        near = self.host.settings.book_near_ticks
        out: dict[BookSide, m.DepthStats] = {}
        for side in (BID, ASK):
            stats = m.depth_stats(bar.book_samples, bid=side is BID, near_ticks=near)
            if stats is not None:
                out[side] = stats
        return out

    def _instability(
        self, bar: FlowBar, depth: Mapping[BookSide, m.DepthStats], events: list[FlowEvent]
    ) -> None:
        q = self.host.params.dom
        for side, stats in depth.items():
            if stats.cv is None:
                continue
            ref = self._cv[side]
            if len(ref) == self.n:
                median = _median(ref)
                if median > 0 and stats.cv >= q.instability_multiple * median:
                    events.append(self._instability_event(bar, side, stats, median))
            ref.append(stats.cv)

    def _instability_event(
        self, bar: FlowBar, side: BookSide, stats: m.DepthStats, median: float
    ) -> FlowEvent:
        cv = stats.cv or 0.0
        near = self.host.settings.book_near_ticks
        text = (
            f"liquidité affichée instable côté {_SIDE_FR[side]} : à moins de {near} ticks du meilleur prix, "
            f"entre {stats.minimum} et {stats.maximum} contrats (moyenne {stats.mean:.0f}) sur "
            f"{stats.samples} instantanés de Quantower, coefficient de variation {cv:.2f}, {cv / median:.1f} "
            "x "
            f"la médiane {median:.3f} de référence"
        )
        facts = [
            self._fact(bar, "coefficient_variation_profondeur", round(cv, 4), Unit.RATIO),
            self._fact(bar, "profondeur_moyenne_pres_du_meilleur", round(stats.mean, 3), Unit.CONTRACTS),
            self._fact(bar, "profondeur_minimale_pres_du_meilleur", stats.minimum, Unit.CONTRACTS),
            self._fact(bar, "profondeur_maximale_pres_du_meilleur", stats.maximum, Unit.CONTRACTS),
            self._fact(bar, "instantanes_lus", stats.samples, Unit.COUNT),
            self._fact(bar, "reference_mediane_coefficient_variation", round(median, 4), Unit.RATIO),
            self._fact(bar, "rapport_a_la_reference", self._ratio(cv, median), Unit.RATIO),
        ]
        book_gaps = bar.book_flow_gaps()
        if book_gaps:
            facts.append(
                self.host._unavailable(
                    bar,
                    "renouvellement_pres_du_meilleur",
                    Unit.RATIO,
                    "flux du carnet incomplet : " + " ; ".join(book_gaps),
                )
            )
        elif stats.mean > 0:
            moved = sum(f.added + f.removed for (s, _), f in bar.level_flow.items() if s is side)
            facts.append(
                self._fact(bar, "renouvellement_pres_du_meilleur", round(moved / stats.mean, 3), Unit.RATIO)
            )
        params = {
            "multiple": self.host.params.dom.instability_multiple,
            "instantanes_min": self.host.params.dom.min_snapshots,
            "ticks_du_meilleur_prix": near,
            "barres_reference": self.n,
        }
        return self._event(
            bar,
            EventKind.INSTABILITE_LIQUIDITE,
            Nature.FAIT_OBSERVE,
            text,
            facts,
            (),
            params,
            None,
            Sens.BID if side is BID else Sens.ASK,
        )

    def _rapid_changes(
        self, bar: FlowBar, prices_ok: bool, events: list[FlowEvent]
    ) -> tuple[tuple[int, int, int] | None, int]:
        updates = sum(bar.book_updates.values()) + bar.book_updates_untimed
        if not prices_ok or not bar.book_updates:
            return None, updates
        per_second: dict[int, list[int]] = {}
        for (second, side), count in bar.book_updates.items():
            per_second.setdefault(second, [0, 0])[0 if side is BID else 1] += count
        second, (bids, asks) = max(per_second.items(), key=lambda kv: (kv[1][0] + kv[1][1], -kv[0]))
        top = bids + asks
        ref = self._rapid
        q = self.host.params.dom
        if len(ref) == self.n:
            median = _median(ref)
            if median > 0 and top >= q.rapid_multiple * median:
                events.append(self._rapid_event(bar, second, bids, asks, updates, median))
        ref.append(top)
        return (second, bids, asks), updates

    def _rapid_event(
        self, bar: FlowBar, second: int, bids: int, asks: int, updates: int, median: float
    ) -> FlowEvent:
        top = bids + asks
        text = (
            f"changements rapides du carnet : {top} incréments reçus dans la seconde de "
            f"{self._ms(second * NS_PER_S)} ({bids} côté bid, {asks} côté ask), {top / median:.1f} x la "
            "médiane "
            f"{median:g} de la seconde la plus active des barres de référence ; {updates} incréments sur la "
            "barre"
        )
        facts = (
            self._fact(bar, "increments_seconde_la_plus_active", top, Unit.COUNT),
            self._fact(bar, "increments_bid_seconde_la_plus_active", bids, Unit.COUNT),
            self._fact(bar, "increments_ask_seconde_la_plus_active", asks, Unit.COUNT),
            self._fact(bar, "increments_de_la_barre", updates, Unit.COUNT),
            self._fact(bar, "reference_mediane_seconde_la_plus_active", median, Unit.COUNT),
            self._fact(bar, "rapport_a_la_reference", self._ratio(top, median), Unit.RATIO),
        )
        sens = Sens.BID if bids > asks else Sens.ASK if asks > bids else None
        params = {"multiple": self.host.params.dom.rapid_multiple, "barres_reference": self.n}
        return self._event(
            bar, EventKind.CHANGEMENT_RAPIDE_CARNET, Nature.FAIT_OBSERVE, text, facts, (), params, None, sens
        )

    def _imbalance_change(self, bar: FlowBar, snapshots_ok: bool, events: list[FlowEvent]) -> float | None:
        current = bar.mean_imbalance
        if not snapshots_ok or current is None:
            self._last_imbalance = None
            return None
        previous = self._last_imbalance
        self._last_imbalance = (bar.end_ns, current)
        if previous is None or previous[0] != bar.start_ns:
            return None
        change = current - previous[1]
        ref = self._imbalance_moves
        q = self.host.params.dom
        if len(ref) == self.n:
            median = _median(ref)
            if median > 0 and abs(change) >= q.imbalance_change_multiple * median:
                events.append(self._imbalance_event(bar, previous[1], current, median))
        ref.append(abs(change))
        return round(change, 6)

    def _imbalance_event(self, bar: FlowBar, before: float, after: float, median: float) -> FlowEvent:
        change = after - before
        levels = self.host.settings.book_levels
        flipped = (before > 0) != (after > 0) and before != 0 and after != 0
        towards = "bid" if change > 0 else "ask"
        text = (
            f"changement du déséquilibre de profondeur ({levels} meilleurs niveaux, moyenne des instantanés "
            "de "
            f"Quantower) : {before:+.3f} sur la barre précédente, {after:+.3f} sur celle-ci, soit "
            f"{change:+.3f} "
            f"vers le côté {towards} ({abs(change) / median:.1f} x la médiane {median:.3f} des variations de "
            f"référence){' : le côté le plus chargé a basculé' if flipped else ''}"
        )
        facts = (
            self._fact(bar, "desequilibre_moyen_barre_precedente", round(before, 6), Unit.RATIO),
            self._fact(bar, "desequilibre_moyen_barre", round(after, 6), Unit.RATIO),
            self._fact(bar, "variation_du_desequilibre", round(change, 6), Unit.RATIO),
            self._fact(bar, "basculement_du_cote_le_plus_charge", int(flipped), Unit.COUNT),
            self._fact(bar, "reference_mediane_variation_absolue", round(median, 6), Unit.RATIO),
            self._fact(bar, "rapport_a_la_reference", self._ratio(abs(change), median), Unit.RATIO),
        )
        params = {
            "multiple": self.host.params.dom.imbalance_change_multiple,
            "niveaux": levels,
            "barres_reference": self.n,
        }
        return self._event(
            bar,
            EventKind.CHANGEMENT_DESEQUILIBRE,
            Nature.FAIT_OBSERVE,
            text,
            facts,
            (),
            params,
            None,
            Sens.BID if change > 0 else Sens.ASK,
        )

    def _exhaustion(
        self, bar: FlowBar, depth: Mapping[BookSide, m.DepthStats], content_ok: bool, events: list[FlowEvent]
    ) -> None:
        if not content_ok:
            return
        q = self.host.params.dom
        for side, stats in depth.items():
            hit, other = (
                (bar.sell_volume, bar.buy_volume) if side is BID else (bar.buy_volume, bar.sell_volume)
            )
            ref = self._depth[side]
            if len(ref) < self.n or hit <= other:
                continue
            median = _median(ref)
            if median > 0 and stats.minimum <= q.exhaustion_fraction * median:
                events.append(self._exhaustion_event(bar, side, stats, median, hit, other))

    def _exhaustion_event(
        self, bar: FlowBar, side: BookSide, stats: m.DepthStats, median: float, hit: int, other: int
    ) -> FlowEvent:
        near = self.host.settings.book_near_ticks
        who = "ventes agressives" if side is BID else "achats agressifs"
        text = (
            f"épuisement de la liquidité affichée côté {_SIDE_FR[side]} : à moins de {near} ticks du "
            "meilleur "
            f"prix, {stats.minimum} contrats affichés à {self._ms(stats.minimum_at_ns)} "
            f"({stats.minimum / median:.0%} de la profondeur moyenne de référence {median:.0f}) pendant que "
            "les "
            f"{who} dominaient ({hit} contrats contre {other}). Exécutions et retraits ne sont pas séparés "
            "ici"
        )
        facts = (
            self._fact(bar, "profondeur_minimale_pres_du_meilleur", stats.minimum, Unit.CONTRACTS),
            self._fact(bar, "profondeur_moyenne_pres_du_meilleur", round(stats.mean, 3), Unit.CONTRACTS),
            self._fact(bar, "reference_mediane_profondeur_moyenne", round(median, 3), Unit.CONTRACTS),
            self._fact(bar, "part_de_la_reference", round(stats.minimum / median, 4), Unit.RATIO),
            self._fact(bar, "volume_agressif_contre_ce_cote", hit, Unit.CONTRACTS),
            self._fact(bar, "volume_agressif_oppose", other, Unit.CONTRACTS),
        )
        params = {
            "fraction": self.host.params.dom.exhaustion_fraction,
            "instantanes_min": self.host.params.dom.min_snapshots,
            "ticks_du_meilleur_prix": near,
            "barres_reference": self.n,
        }
        return self._event(
            bar,
            EventKind.EPUISEMENT_LIQUIDITE,
            Nature.FAIT_OBSERVE,
            text,
            facts,
            (),
            params,
            None,
            Sens.BID if side is BID else Sens.ASK,
        )

    # ------------------------------------------------------------------ 4.4 D and F: trades
    def _crossings(self, bar: FlowBar, events: list[FlowEvent]) -> tuple[m.Crossing, ...]:
        q = self.host.params.moves
        found = tuple(
            c
            for c in m.crossings(bar.tape, q.run_gap_ms * NS_PER_MS, q.crossing_max_ms * NS_PER_MS)
            if c.ticks >= q.crossing_min_ticks
        )
        self.totals.crossings += len(found)
        for side in (1, -1):
            mine = [c for c in found if c.side == side]
            if mine:
                best = max(mine, key=lambda c: (c.ticks, -c.start_ns))
                events.append(self._crossing_event(bar, best, len(mine)))
        return found

    def _crossing_facts(self, bar: FlowBar, c: m.Crossing) -> list[MetricValue]:
        h = self.host
        return [
            self._fact(bar, "prix_de_depart", h._points(c.from_ticks), Unit.INDEX_POINTS),
            self._fact(bar, "prix_d_arrivee", h._points(c.to_ticks), Unit.INDEX_POINTS),
            self._fact(bar, "ticks_traverses", c.ticks, Unit.TICKS),
            self._fact(bar, "duree_traversee_ms", round(c.duration_ns / NS_PER_MS, 3), Unit.MILLISECONDS),
            self._fact(bar, "transactions_traversee", c.trades, Unit.COUNT),
            self._fact(bar, "volume_traversee", c.volume, Unit.CONTRACTS),
            self._fact(bar, "instants_distincts_traversee", c.instants, Unit.COUNT),
            self._fact(bar, "transactions_sequence", c.run_trades, Unit.COUNT),
            self._fact(bar, "volume_sequence", c.run_volume, Unit.CONTRACTS),
        ]

    def _crossing_event(self, bar: FlowBar, c: m.Crossing, count: int) -> FlowEvent:
        h, q = self.host, self.host.params.moves
        who = "acheteurs" if c.side > 0 else "vendeurs"
        text = (
            f"traversée agressive des {who} de {h._px(c.from_ticks)} à {h._px(c.to_ticks)} : {c.ticks} ticks "
            "en "
            f"{c.duration_ns / NS_PER_MS:.0f} ms à partir de {self._ms(c.start_ns)}, {c.volume} contrats en "
            f"{c.trades} transactions ({c.instants} instant(s) distinct(s) de l'heure source), sans "
            "transaction "
            f"de l'autre côté ni recul du prix ; {count} traversée(s) d'au moins {q.crossing_min_ticks} "
            "ticks "
            "de ce côté dans la barre"
        )
        facts = [*self._crossing_facts(bar, c), self._fact(bar, "traversees_de_la_barre", count, Unit.COUNT)]
        params = {
            "ecart_max_ms": q.run_gap_ms,
            "duree_max_ms": q.crossing_max_ms,
            "ticks_min": q.crossing_min_ticks,
        }
        low, high = sorted((c.from_ticks, c.to_ticks))
        return self._event(
            bar,
            EventKind.TRAVERSEE_AGRESSIVE,
            Nature.FAIT_OBSERVE,
            text,
            facts,
            (),
            params,
            (low, high),
            Sens.ACHAT if c.side > 0 else Sens.VENTE,
        )

    def _sweep_starts(
        self,
        bar: FlowBar,
        crossings: Sequence[m.Crossing],
        rng: tuple[int, int] | None,
        events: list[FlowEvent],
    ) -> None:
        if rng is None or bar.close_ticks is None:
            return
        low, high = rng
        for side in (1, -1):
            beyond = [
                c
                for c in crossings
                if c.side == side
                and ((c.from_ticks <= high < c.to_ticks) if side > 0 else (c.from_ticks >= low > c.to_ticks))
            ]
            if not beyond:
                continue
            c = max(beyond, key=lambda x: (x.ticks, -x.start_ns))
            level = high if side > 0 else low
            back = bar.close_ticks <= level if side > 0 else bar.close_ticks >= level
            pending = _Sweep(c, level, bar.start_ns)
            if back:
                events.append(self._sweep_event(bar, pending))
            elif self.host.params.moves.sweep_return_bars > 0:
                self._sweeps.append(pending)

    def _follow_sweeps(self, bar: FlowBar, prices_ok: bool, events: list[FlowEvent]) -> None:
        still: list[_Sweep] = []
        for s in self._sweeps:
            if not prices_ok or bar.close_ticks is None:
                self.totals.follow_ups_dropped += 1
                continue
            s.bars_after += 1
            back = bar.close_ticks <= s.level if s.crossing.side > 0 else bar.close_ticks >= s.level
            if back:
                events.append(self._sweep_event(bar, s))
            elif s.bars_after < self.host.params.moves.sweep_return_bars:
                still.append(s)
        self._sweeps = still

    def _sweep_event(self, bar: FlowBar, s: _Sweep) -> FlowEvent:
        h, q = self.host, self.host.params.moves
        c = s.crossing
        up = c.side > 0
        who, edge, where = (
            ("acheteurs", "plus haut", "sous") if up else ("vendeurs", "plus bas", "au-dessus de")
        )
        when = "dans la même barre" if s.bars_after == 0 else f"{s.bars_after} barre(s) plus tard"
        close = bar.close_ticks if bar.close_ticks is not None else s.level
        text = (
            f"configuration potentielle de sweep : traversée agressive des {who} de {h._px(c.from_ticks)} à "
            f"{h._px(c.to_ticks)} ({c.ticks} ticks en {c.duration_ns / NS_PER_MS:.0f} ms, {c.volume} "
            "contrats) "
            f"au-delà du {edge} des {q.range_bars} barres précédentes ({h._px(s.level)}), puis clôture à "
            f"{h._px(close)}, {where} ce niveau, {when}. Indice : les ordres déclenchés ou retirés au-delà "
            "du "
            "niveau ne sont pas visibles dans les données"
        )
        facts = [
            *self._crossing_facts(bar, c),
            self._fact(bar, "niveau_de_la_plage", h._points(s.level), Unit.INDEX_POINTS),
            self._fact(bar, "depassement_ticks", abs(c.to_ticks - s.level), Unit.TICKS),
            self._fact(bar, "cloture", h._points(close), Unit.INDEX_POINTS),
            self._fact(bar, "barres_avant_le_retour", s.bars_after, Unit.COUNT),
        ]
        params = {
            "ecart_max_ms": q.run_gap_ms,
            "duree_max_ms": q.crossing_max_ms,
            "ticks_min": q.crossing_min_ticks,
            "barres_plage": q.range_bars,
            "barres_retour_max": q.sweep_return_bars,
        }
        return self._event(
            bar,
            EventKind.SWEEP_POTENTIEL,
            Nature.INDICE,
            text,
            facts,
            (),
            params,
            (s.level, s.level),
            Sens.ACHAT if up else Sens.VENTE,
        )

    def _accelerations(self, bar: FlowBar, events: list[FlowEvent]) -> dict[AggressorSide, m.WindowPeak]:
        q = self.host.params.acceleration
        flows = m.seconds(bar.tape)
        first_s, last_s = bar.start_ns // NS_PER_S, (bar.end_ns - 1) // NS_PER_S
        out: dict[AggressorSide, m.WindowPeak] = {}
        for side in (BUY, SELL):
            peak = m.strongest_window(flows, first_s, last_s, q.window_seconds, buyers=side is BUY)
            if peak is None:
                continue
            out[side] = peak
            ref = self._windows[side]
            if len(ref) == self.n:
                median = _median(ref)
                dominant = peak.volume >= q.dominance_ratio * peak.opposite
                if median > 0 and peak.volume >= q.multiple * median and dominant:
                    events.append(self._acceleration_event(bar, side, peak, median))
            ref.append(peak.volume)
        return out

    def _acceleration_event(
        self, bar: FlowBar, side: AggressorSide, peak: m.WindowPeak, median: float
    ) -> FlowEvent:
        h, q = self.host, self.host.params.acceleration
        who, other = ("achats", "ventes") if side is BUY else ("ventes", "achats")
        move = ""
        if peak.first is not None and peak.last is not None:
            move = f" ; prix de {h._px(peak.first)} à {h._px(peak.last)} ({peak.last - peak.first:+d} ticks)"
        text = (
            f"accélération des {who} agressifs : {peak.volume} contrats en {peak.seconds} s à partir de "
            f"{self._ms(peak.start_s * NS_PER_S)} ({peak.trades} transactions), {peak.volume / median:.1f} x "
            "la "
            f"médiane {median:g} de la fenêtre la plus forte des barres de référence, contre {peak.opposite} "
            "en "
            f"{other} agressives{move}"
        )
        facts = [
            self._fact(bar, "volume_agressif_fenetre", peak.volume, Unit.CONTRACTS),
            self._fact(bar, "volume_agressif_oppose_fenetre", peak.opposite, Unit.CONTRACTS),
            self._fact(bar, "transactions_fenetre", peak.trades, Unit.COUNT),
            self._fact(bar, "duree_fenetre_s", peak.seconds, Unit.SECONDS),
            self._fact(bar, "reference_mediane_fenetre_la_plus_forte", median, Unit.CONTRACTS),
            self._fact(bar, "rapport_a_la_reference", self._ratio(peak.volume, median), Unit.RATIO),
        ]
        if peak.first is not None and peak.last is not None:
            facts.append(self._fact(bar, "variation_prix_fenetre_ticks", peak.last - peak.first, Unit.TICKS))
        params = {
            "fenetre_s": q.window_seconds,
            "multiple": q.multiple,
            "dominance": q.dominance_ratio,
            "barres_reference": self.n,
        }
        return self._event(
            bar,
            EventKind.ACCELERATION_AGRESSIVE,
            Nature.FAIT_OBSERVE,
            text,
            facts,
            (),
            params,
            None,
            Sens.ACHAT if side is BUY else Sens.VENTE,
        )

    def _divergence(self, bar: FlowBar, events: list[FlowEvent]) -> None:
        marks = self._marks
        q = self.host.params
        if (
            len(marks) < q.moves.range_bars
            or len(self._deltas) < self.n
            or bar.high_ticks is None
            or bar.low_ticks is None
            or not all(mk.content_ok and mk.cvd_since_ns == bar.cvd_since_ns for mk in marks)
        ):
            return
        margin = q.divergence.delta_multiple * _median(self._deltas)
        if margin <= 0:
            return
        high = max(mk.high for mk in marks)
        low = min(mk.low for mk in marks)
        if bar.high_ticks > high:
            ref = [mk for mk in marks if mk.high == high][-1]
            if bar.cvd <= ref.cvd - margin:
                events.append(self._divergence_event(bar, True, ref, high, margin))
        if bar.low_ticks < low:
            ref = [mk for mk in marks if mk.low == low][-1]
            if bar.cvd >= ref.cvd + margin:
                events.append(self._divergence_event(bar, False, ref, low, margin))

    def _divergence_event(self, bar: FlowBar, up: bool, ref: _Mark, level: int, margin: float) -> FlowEvent:
        h, q = self.host, self.host.params
        extreme = (bar.high_ticks if up else bar.low_ticks) or level
        edge, worse = ("plus haut", "plus bas") if up else ("plus bas", "plus haut")
        text = (
            f"divergence delta / prix : nouveau {edge} à {h._px(extreme)}, au-delà du {edge} des "
            f"{q.moves.range_bars} barres précédentes ({h._px(level)}, barre de {self._ms(ref.start_ns)}), "
            f"mais delta cumulé {worse} à la clôture : {bar.cvd:+d} contre {ref.cvd:+d} (écart "
            f"{abs(bar.cvd - ref.cvd)} >= {margin:g}, {q.divergence.delta_multiple:g} x la médiane des "
            "|delta| "
            "par barre). Fait observé, pas une prévision"
        )
        facts = (
            self._fact(bar, "nouvel_extreme", h._points(extreme), Unit.INDEX_POINTS),
            self._fact(bar, "extreme_precedent", h._points(level), Unit.INDEX_POINTS),
            self._fact(bar, "delta_cumule_cloture", bar.cvd, Unit.CONTRACTS),
            self._fact(bar, "delta_cumule_extreme_precedent", ref.cvd, Unit.CONTRACTS),
            self._fact(bar, "ecart_delta_cumule", bar.cvd - ref.cvd, Unit.CONTRACTS),
            self._fact(bar, "marge_delta", round(margin, 3), Unit.CONTRACTS),
        )
        params = {
            "multiple_delta": q.divergence.delta_multiple,
            "barres_plage": q.moves.range_bars,
            "barres_reference": self.n,
        }
        return self._event(
            bar,
            EventKind.DIVERGENCE_DELTA_PRIX,
            Nature.FAIT_OBSERVE,
            text,
            facts,
            (),
            params,
            (level, level),
            Sens.HAUSSE if up else Sens.BAISSE,
        )

    def _no_progress(self, bar: FlowBar, events: list[FlowEvent]) -> None:
        """Delta of the bar unusually large, without any price progress in its direction (section 29)."""
        delta = bar.delta
        if len(self._deltas) < self.n or bar.open_ticks is None or bar.close_ticks is None or delta == 0:
            return
        median = _median(self._deltas)
        multiple = self.host.params.reaction.delta_multiple
        if median <= 0 or abs(delta) < multiple * median:
            return
        move = bar.close_ticks - bar.open_ticks
        if move * delta > 0:
            return  # the price progressed with the delta
        h = self.host
        buyers = delta > 0
        who, way = ("acheteurs", "aucune hausse") if buyers else ("vendeurs", "aucune baisse")
        text = (
            f"delta sans progression du prix : delta de {delta:+d} contrats sur la barre (les {who} "
            f"agressifs ont dominé, {abs(delta) / median:.1f} x la médiane {median:g} des |delta| de "
            "référence), mais "
            f"clôture à {h._px(bar.close_ticks)} contre une ouverture à {h._px(bar.open_ticks)} "
            f"({move:+d} tick(s)) : {way}. Fait observé, pas une prévision"
        )
        facts = (
            self._fact(bar, "delta_barre", delta, Unit.CONTRACTS),
            self._fact(bar, "reference_mediane_delta_absolu", median, Unit.CONTRACTS),
            self._fact(bar, "rapport_a_la_reference", self._ratio(abs(delta), median), Unit.RATIO),
            self._fact(bar, "ouverture", h._points(bar.open_ticks), Unit.INDEX_POINTS),
            self._fact(bar, "cloture", h._points(bar.close_ticks), Unit.INDEX_POINTS),
            self._fact(bar, "variation_ouverture_cloture_ticks", move, Unit.TICKS),
        )
        params = {"multiple_delta": multiple, "barres_reference": self.n}
        events.append(
            self._event(
                bar,
                EventKind.DELTA_SANS_PROGRESSION,
                Nature.FAIT_OBSERVE,
                text,
                facts,
                (),
                params,
                None,
                Sens.ACHAT if buyers else Sens.VENTE,
            )
        )

    # ------------------------------------------------------------------ 4.4 D: breakouts
    def _range(self) -> tuple[int, int] | None:
        marks = self._marks
        if len(marks) < self.host.params.moves.range_bars or not all(mk.prices_ok for mk in marks):
            return None
        return min(mk.low for mk in marks), max(mk.high for mk in marks)

    def _breakout_starts(
        self, bar: FlowBar, rng: tuple[int, int], rejected: set[bool], events: list[FlowEvent]
    ) -> None:
        if bar.high_ticks is None or bar.low_ticks is None or bar.close_ticks is None:
            return
        low, high = rng
        for up in (True, False):
            beyond = bar.high_ticks > high if up else bar.low_ticks < low
            if not beyond or up in rejected:
                continue
            self.totals.breakouts += 1
            level = high if up else low
            b = _Breakout(up, level, len(self._marks), bar.start_ns, bar.high_ticks if up else bar.low_ticks)
            b.add(bar)
            back = bar.close_ticks <= level if up else bar.close_ticks >= level
            if back:
                events.append(self._breakout_event(bar, b))
            else:
                self._breakouts[up] = b

    def _follow_breakouts(self, bar: FlowBar, prices_ok: bool, events: list[FlowEvent]) -> set[bool]:
        rejected: set[bool] = set()
        for up, b in list(self._breakouts.items()):
            if not prices_ok or bar.close_ticks is None:
                self.totals.follow_ups_dropped += 1
                del self._breakouts[up]
                continue
            b.bars_after += 1
            b.add(bar)
            back = bar.close_ticks <= b.level if up else bar.close_ticks >= b.level
            if back:
                events.append(self._breakout_event(bar, b))
                rejected.add(up)
                del self._breakouts[up]
            elif b.bars_after >= self.host.params.moves.rejection_bars:
                self.totals.breakouts_held += 1
                del self._breakouts[up]
        return rejected

    def _breakout_event(self, bar: FlowBar, b: _Breakout) -> FlowEvent:
        h, q = self.host, self.host.params.moves
        close = bar.close_ticks if bar.close_ticks is not None else b.level
        buys = sum(v[0] for v in b.beyond.values())
        sells = sum(v[1] for v in b.beyond.values())
        edge, where = ("plus haut", "sous") if b.up else ("plus bas", "au-dessus de")
        when = "dans la même barre" if b.bars_after == 0 else f"{b.bars_after} barre(s) après la cassure"
        text = (
            f"cassure du {edge} des {b.range_bars} barres précédentes ({h._px(b.level)}) jusqu'à "
            f"{h._px(b.extreme)} ({abs(b.extreme - b.level)} tick(s) au-delà), puis clôture à "
            f"{h._px(close)}, "
            f"{where} ce niveau, {when} : cassure suivie d'un rejet. Au-delà du niveau : {buys} contrats "
            "achetés "
            f"et {sells} vendus agressivement. Fait observé, pas une prévision"
        )
        facts = (
            self._fact(bar, "niveau_de_la_plage", h._points(b.level), Unit.INDEX_POINTS),
            self._fact(bar, "extreme_atteint", h._points(b.extreme), Unit.INDEX_POINTS),
            self._fact(bar, "depassement_ticks", abs(b.extreme - b.level), Unit.TICKS),
            self._fact(bar, "cloture", h._points(close), Unit.INDEX_POINTS),
            self._fact(bar, "retour_ticks", abs(b.level - close), Unit.TICKS),
            self._fact(bar, "achats_agressifs_au_dela", buys, Unit.CONTRACTS),
            self._fact(bar, "ventes_agressives_au_dela", sells, Unit.CONTRACTS),
            self._fact(bar, "barres_entre_cassure_et_rejet", b.bars_after, Unit.COUNT),
        )
        per_price = [
            (price, {"achats_agressifs": v[0], "ventes_agressives": v[1]})
            for price, v in sorted(b.beyond.items())
        ]
        params = {"barres_plage": q.range_bars, "barres_rejet_max": q.rejection_bars}
        return self._event(
            bar,
            EventKind.CASSURE_REJETEE,
            Nature.FAIT_OBSERVE,
            text,
            facts,
            per_price,
            params,
            (b.level, b.level),
            Sens.HAUSSE if b.up else Sens.BAISSE,
        )

    # ------------------------------------------------------------------ memory
    def _mark(self, bar: FlowBar, prices_ok: bool, content_ok: bool) -> None:
        if bar.high_ticks is None or bar.low_ticks is None or bar.close_ticks is None:
            if not prices_ok:
                self._marks.clear()  # a bar without trade and with missing messages: the range is unknown
            return
        self._marks.append(
            _Mark(
                bar.start_ns,
                bar.high_ticks,
                bar.low_ticks,
                bar.close_ticks,
                bar.cvd,
                bar.cvd_since_ns,
                prices_ok,
                content_ok,
            )
        )

    def _profile(self, bar: FlowBar, prices_ok: bool) -> m.ProfileZones | None:
        rth = self.host.settings.calendar.is_rth(bar.start_ns)
        session = (bar.trading_day, rth)
        if session != self._session:
            self._session = session
            self.profile.reset(bar.start_ns)
            self.zones = None
        self.profile.add(bar.footprint, complete=prices_ok)
        p = self.host.params.profile
        if self.profile.bars >= p.min_bars:
            self.zones = self.profile.zones(p.high_multiple, p.low_fraction, p.min_width_ticks)
        return self.zones
