"""Regimes v2 (docs/formulas/regimes_v2.md): a study apart, frozen before its own window, of the side (buy,
sell) and the regime of the session (bearish, lateral, bullish) where the frozen confluences and the specs A
to F show an edge after costs, against the bars of the same session, regime and side.

It reads, never writes: the register, the confluences, their fingerprint and their judgment
(confluences_v2) are untouched, and regimes_confluences_v1 is called, never changed. The regime is the one
of v1 (t of the drift since the open), taken at two thresholds fixed before the window: 1.0 decides, 1.96
is a sensitivity, described and never chosen. No order is ever sent. Pure: no data file is read here
(only this module's own source, for its digest).
"""

from __future__ import annotations

import bisect
import hashlib
import json
import math
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Final
from zoneinfo import ZoneInfo

from fluxes.config.models import ConfluenceSettings
from fluxes.configurations.engine import Occurrence, Stage
from fluxes.configurations.evaluation import Market, take
from fluxes.configurations.spec import Spec
from fluxes.core.enums import Direction
from fluxes.discovery import deliverables as dl
from fluxes.discovery import regime_study as v1
from fluxes.discovery.laboratory import horizon_seconds
from fluxes.intelligence.fusion import ACHAT, VENTE, FusionRow
from fluxes.multi_horizon.outcomes import OutcomeStatus
from fluxes.validation.confluences import Frozen, RowView, holm, one_contract

FORMULA_ID: Final = "regimes_v2"
FROZEN_ON: Final = date(2026, 12, 14)
"""New York day of the freeze, before its regular session opened (09:30): its window starts with it."""
LAST_DISCOVERY: Final = date(2026, 12, 13)
"""Sessions up to this day (New York) are described, never judged."""
PRIMARY: Final = 1.0
"""|t| >= 1.0: the threshold that decides (fixed before the window)."""
SENSITIVITY: Final = 1.96
"""|t| >= 1.96: the sensitivity, described beside it, never chosen in its place."""
THRESHOLDS: Final = (PRIMARY, SENSITIVITY)
LOOKS: Final = (20, 40)
"""Sessions of the window at each look: tests at the first 20, then at the first 40."""
ALPHA: Final = 0.05
ALPHA_PER_LOOK: Final = ALPHA / len(LOOKS)
"""Bonferroni over the two looks: Holm at 0.025 within each, at most 0.05 of false validation in all."""
MIN_OBS: Final = 30
MIN_SESSIONS: Final = 8
"""A test needs 30 observations on 8 sessions (the protocol's minimums, fixed here)."""
EXPLORE_OBS: Final = 10
EXPLORE_SESSIONS: Final = 2
"""Discovery: a p is shown from 10 observations on 2 sessions (exploratory, never a validation)."""
REPLICATES: Final = 4999
SEED: Final = "20261214|regimes_v2"
SLOT_MINUTES: Final = 30
LOCAL_ZONE: Final = "Europe/Paris"
"""The clock of the reader, beside New York's, for display only."""
CONFLUENCES_FROZEN_BY: Final = date(2026, 12, 13)
"""The confluences of the register frozen on or before this day; a later one is outside v2."""
CONFLUENCES_EXPECTED: Final = 4
"""Confluences of the register frozen by then when v2 was frozen: another count is shown as a warning."""
SPECS: Final = ("A", "B", "C", "D1", "D2", "E", "F")
SPEC_VERSION: Final = 1

BAISSIER: Final = v1.BAISSIER
LATERAL: Final = v1.LATERAL
HAUSSIER: Final = v1.HAUSSIER
INDETERMINE: Final = v1.INDETERMINE
REGIMES: Final = v1.REGIMES
EVERY: Final = v1.EVERY
SIDES: Final = (ACHAT, VENTE)
SIDE_OF: Final[Mapping[Direction, str]] = {Direction.LONG: ACHAT, Direction.SHORT: VENTE}

CONFLUENCE: Final = "confluence gelée"
CONFIGURATION: Final = "fiche"

ARCHIVE: Final = "découverte"
LOOK_1: Final = "regard 1"
LOOK_2: Final = "regard 2"
LATER: Final = "après la fenêtre"
PARTS: Final = (ARCHIVE, LOOK_1, LOOK_2, LATER)
WINDOW: Final = "fenêtre"

EXPLORATORY: Final = "EXPLORATOIRE"
PENDING: Final = "EN ATTENTE"
INSUFFICIENT: Final = "ÉCHANTILLON INSUFFISANT"
NOT_VALIDATED: Final = "NON VALIDÉE"
VALIDATED: Final = "VALIDÉE PAR L'ÉTUDE"
DESCRIBED: Final = "DÉCRITE"

NONE: Final = "dépourvue d'avantage démontré"
BEARISH: Final = "spécialisée dans les marchés baissiers"
BULLISH: Final = "spécialisée dans les marchés haussiers"
LATERAL_ONLY: Final = "spécialisée dans les marchés latéraux"
SEVERAL: Final = "avantage dans un seul sens, dans plusieurs régimes"
BOTH_SIDES: Final = "exploitable dans les deux directions"

OUT_OF_SESSION: Final = "barre hors de la séance régulière (régime non défini)"


def definition() -> dict[str, object]:
    """Everything v2 fixes before its window; its seal changes with any of it."""
    return {
        "formule": FORMULA_ID,
        "gel": f"{FROZEN_ON.isoformat()} avant 09:30 New York",
        "decouverte_jusqu_au": LAST_DISCOVERY.isoformat(),
        "statistique": "t = somme des n mouvements a 1 min / racine(n x variance sans biais)",
        "mouvements": {
            "horizon": v1.STEP_HORIZON,
            "minimum": v1.MIN_STEPS,
            "marge_s": v1.MARGIN_NS // 10**9,
            "depuis": "ouverture de la seance reguliere",
        },
        "seuil_primaire": PRIMARY,
        "seuil_sensibilite": SENSITIVITY,
        "regards": list(LOOKS),
        "alpha": ALPHA,
        "alpha_par_regard": ALPHA_PER_LOOK,
        "minimums": [MIN_OBS, MIN_SESSIONS],
        "minimums_exploratoires": [EXPLORE_OBS, EXPLORE_SESSIONS],
        "tirages": REPLICATES,
        "graine": SEED,
        "tranche_minutes": SLOT_MINUTES,
        "confluences_gelees_au_plus_tard": CONFLUENCES_FROZEN_BY.isoformat(),
        "confluences_attendues": CONFLUENCES_EXPECTED,
        "fenetre": (
            f"les {LOOKS[-1]} premieres seances enregistrees a partir du {FROZEN_ON.isoformat()}, "
            "aucune laissee de cote"
        ),
        "fiches": [f"{s}-v{SPEC_VERSION}" for s in SPECS],
        "horizons": "confluence : son horizon gele ; fiche : chacun de ses horizons juges",
        "positions": "confluence : chaque barre presente ; fiche : une position a la fois par sens",
        "sens": list(SIDES),
        "regimes": list(REGIMES),
        "reference": "barres eligibles de la meme seance, du meme regime, du meme sens, meme horizon",
        "test": "net > 0 et net > reference, bootstrap par seances et test exact par seance, p maximale",
        "famille": "systeme x horizon x sens x regime au seuil primaire, Holm par regard, p absente = 1",
        "validation": (
            "regard complet, p corrigee <= alpha par regard, net moyen > 0 et ecart > 0, au moins "
            f"{MIN_OBS} observations sur {MIN_SESSIONS} seances"
        ),
        "classement": (
            "sur les (sens, regime) valides au seuil primaire a l'un des deux regards : aucun = depourvue "
            "d'avantage demontre ; ACHAT et VENTE = exploitable dans les deux directions ; un seul sens et "
            "un seul regime = specialisee dans ce regime ; un seul sens, plusieurs regimes = avantage dans "
            "un seul sens ; le seuil de sensibilite ne change jamais le classement"
        ),
    }


def seal() -> str:
    """The first 16 hexadecimal digits of the sha256 of the definition (canonical JSON)."""
    text = json.dumps(definition(), sort_keys=True, ensure_ascii=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("ascii")).hexdigest()[:16]


def code_digest() -> str:
    """The first 16 hexadecimal digits of the sha256 of this module's source, line ends made LF (the same on
    every system): a change of the calculation after the freeze shows in every report."""
    source = Path(__file__).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(source).hexdigest()[:16]


def check_v1() -> None:
    """v2 rests on v1's regime: refuse to run if v1's definition ever moved."""
    found = (v1.THRESHOLD, v1.SENSITIVITY_THRESHOLD, v1.MIN_STEPS, v1.MARGIN_NS, v1.STEP_HORIZON)
    if found != (1.96, 1.0, 30, 30 * 10**9, "1 min"):
        raise RuntimeError(f"regimes_confluences_v1 a changé ({found}) : regimes_v2 refuse de s'exécuter")


# --------------------------------------------------------------------------------------------- regimes
@dataclass(frozen=True, slots=True)
class BarLabel:
    instrument: str
    day: date
    start_ns: int
    known_ns: int
    steps: int
    t: float
    primary: str
    sensitivity: str
    gap_ns: int | None
    """Moment the bar is known minus the end of the last move its regime rests on (None: no move yet)."""

    def label(self, threshold: float) -> str:
        return self.primary if threshold == PRIMARY else self.sensitivity


@dataclass(frozen=True, slots=True)
class Audit:
    """The check that no regime uses what follows its bar."""

    bars: int
    classified: int
    differences: int
    """Bars whose regime differs from the one recomputed from the past moves alone (must be 0)."""
    late: int
    """Bars resting on a move that ended after the bar was known (must be 0)."""
    min_gap_ns: int | None


def _move(row: FusionRow, horizon: str) -> float | None:
    cell = row.futures.get(horizon)
    if cell is None or cell.status != OutcomeStatus.COMPLET.value or cell.move_ticks is None:
        return None
    return float(cell.move_ticks)


def _same(a: float, b: float) -> bool:
    if math.isnan(a) or math.isnan(b):
        return math.isnan(a) and math.isnan(b)
    return a == b or math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12)


def label_bars(
    rows: Sequence[FusionRow],
    chosen: Mapping[tuple[str, date], str],
    regimes: Sequence[v1.BarRegime],
    settings: v1.RegimeSettings,
) -> tuple[dict[tuple[str, date, int], BarLabel], Audit, dict[tuple[str, date], float]]:
    """The bars of the chosen contract of their day that start in the regular session: v1's regime
    (``regimes``, from ``regime_study.label_regimes``, unchanged) at both thresholds, keyed by instrument,
    day and start of the bar; its audit: the same t recomputed apart from the moves that ended, with the
    margin, before the bar was known, and from nothing else; the drift of each session (sum of its moves,
    ticks, known at the close only: described, never used for a regime)."""
    seconds = horizon_seconds(settings.step_horizon)
    if seconds is None:
        raise ValueError(f"horizon du pas non compris : {settings.step_horizon}")
    duration = seconds * 10**9
    sessions: dict[tuple[str, date], list[int]] = defaultdict(list)
    for i, row in enumerate(rows):
        f = row.facts
        if f.symbol == chosen.get((f.instrument, f.day)):
            sessions[(f.instrument, f.day)].append(i)
    out: dict[tuple[str, date, int], BarLabel] = {}
    drift: dict[tuple[str, date], float] = {}
    bars = classified = differences = late = 0
    gaps: list[int] = []
    for (instrument, day), members in sessions.items():
        start, end = v1.session_bounds(day, settings)
        moves = sorted(
            (rows[j].facts.known_ns + settings.reaction_ns + duration, value)
            for j in members
            if start <= rows[j].facts.bar_start_ns < end
            and (value := _move(rows[j], settings.step_horizon)) is not None
        )
        ends = [e for e, _ in moves]
        total, squares = [0.0], [0.0]
        for _, value in moves:
            total.append(total[-1] + value)
            squares.append(squares[-1] + value * value)
        drift[(instrument, day)] = total[-1]
        for j in members:
            f = rows[j].facts
            if not start <= f.bar_start_ns < end:
                continue
            bars += 1
            n = bisect.bisect_right(ends, f.known_ns - settings.margin_ns)
            regime = regimes[j]
            expected = v1.drift_t(total[n], squares[n], n) if n >= settings.min_steps else math.nan
            if n != regime.steps or not _same(expected, regime.t):
                differences += 1
            gap = f.known_ns - ends[n - 1] if n else None
            if gap is not None:
                gaps.append(gap)
                late += gap < 0
            classified += regime.steps >= settings.min_steps
            out[(instrument, day, f.bar_start_ns)] = BarLabel(
                instrument,
                day,
                f.bar_start_ns,
                f.known_ns,
                regime.steps,
                regime.t,
                v1.regime_of(regime.t, regime.steps, settings, PRIMARY),
                v1.regime_of(regime.t, regime.steps, settings, SENSITIVITY),
                gap,
            )
    return out, Audit(bars, classified, differences, late, min(gaps) if gaps else None), drift


def slot_start(start_ns: int, day: date, settings: v1.RegimeSettings) -> int:
    """Start (UTC nanoseconds) of the half hour of the regular session holding ``start_ns``."""
    open_ns, _ = v1.session_bounds(day, settings)
    width = SLOT_MINUTES * 60 * 10**9
    return open_ns + max(0, (start_ns - open_ns) // width) * width


def clock(ns: int, zone: str) -> str:
    return datetime.fromtimestamp(ns / 1e9, UTC).astimezone(ZoneInfo(zone)).strftime("%H:%M")


def slot_of(start_ns: int, day: date, settings: v1.RegimeSettings) -> str:
    """Start (New York) of the half hour of the regular session holding ``start_ns``."""
    return clock(slot_start(start_ns, day, settings), settings.timezone)


# -------------------------------------------------------------------------------------------- calendar
@dataclass(frozen=True, slots=True)
class Calendar:
    archive: tuple[date, ...]
    window: tuple[date, ...]
    """The first LOOKS[-1] sessions from FROZEN_ON (fewer while they are being recorded)."""
    later: tuple[date, ...]
    left_out: tuple[date, ...]

    def days(self, part: str) -> tuple[date, ...]:
        if part == ARCHIVE:
            return self.archive
        if part == LOOK_1:
            return self.window[: LOOKS[0]]
        if part == LOOK_2:
            return self.window[: LOOKS[1]]
        return self.later

    def complete(self, part: str) -> bool:
        if part == LOOK_1:
            return len(self.window) >= LOOKS[0]
        if part == LOOK_2:
            return len(self.window) >= LOOKS[1]
        return True

    def part_of(self, day: date) -> str | None:
        if day in self.left_out:
            return None
        if day <= LAST_DISCOVERY:
            return ARCHIVE
        return WINDOW if day in self.window else LATER


def calendar(days: Iterable[date], left_out: Iterable[date] = ()) -> Calendar:
    aside = set(left_out)
    ordered = sorted(set(days))
    after = [d for d in ordered if d >= FROZEN_ON]
    return Calendar(
        tuple(d for d in ordered if d <= LAST_DISCOVERY and d not in aside),
        tuple(after[: LOOKS[-1]]),
        tuple(after[LOOKS[-1] :]),
        tuple(sorted(aside)),
    )


# -------------------------------------------------------------------------------------- distribution
@dataclass(frozen=True, slots=True)
class SessionLine:
    instrument: str
    day: date
    part: str
    bars: int
    counts: tuple[Mapping[str, int], Mapping[str, int]]
    """Bars per regime at each threshold (primary, sensitivity), INDETERMINE included."""
    episodes: tuple[Mapping[str, int], Mapping[str, int]]
    """Runs of the same regime in time order, at each threshold."""
    final_t: float | None
    drift_ticks: float | None


@dataclass(frozen=True, slots=True)
class SlotLine:
    instrument: str
    part: str
    start: str
    """New York."""
    local: str
    """The same start at LOCAL_ZONE (two values joined by « / » when the days of the part differ)."""
    counts: tuple[Mapping[str, int], Mapping[str, int]]


@dataclass(frozen=True, slots=True)
class Available:
    """The real observations of a regime in a part at a threshold: bars, sessions where it appears, runs."""

    instrument: str
    part: str
    threshold: float
    regime: str
    bars: int
    sessions: int
    episodes: int

    @property
    def enough(self) -> bool:
        """No cell of this regime can meet the minimums on fewer sessions than MIN_SESSIONS."""
        return self.sessions >= MIN_SESSIONS


def _runs(labels: Sequence[str]) -> Counter[str]:
    runs: Counter[str] = Counter()
    previous = None
    for label in labels:
        if label != previous and label != INDETERMINE:
            runs[label] += 1
        previous = label
    return runs


def distribution(
    labels: Mapping[tuple[str, date, int], BarLabel],
    instruments: Sequence[str],
    cal: Calendar,
    drift: Mapping[tuple[str, date], float],
    settings: v1.RegimeSettings,
) -> tuple[tuple[SessionLine, ...], tuple[SlotLine, ...], tuple[Available, ...]]:
    """Per instrument the systems read: the regimes of each session and of each half hour of the regular
    session, at both thresholds, and the real observations of each regime in each part."""
    by_day: dict[tuple[str, date], list[BarLabel]] = defaultdict(list)
    for (inst, day, _), lab in labels.items():
        if inst in instruments:
            by_day[(inst, day)].append(lab)
    lines: list[SessionLine] = []
    slots: dict[tuple[str, str, str], tuple[Counter[str], Counter[str]]] = {}
    local: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    seen: dict[tuple[str, str, int, str], set[date]] = defaultdict(set)
    bars: Counter[tuple[str, str, int, str]] = Counter()
    runs: Counter[tuple[str, str, int, str]] = Counter()
    for inst, day in sorted(by_day):
        part = cal.part_of(day)
        if part is None:
            continue
        ordered = sorted(by_day[(inst, day)], key=lambda b: b.start_ns)
        counts = tuple(Counter(b.label(th) for b in ordered) for th in THRESHOLDS)
        episodes = tuple(_runs([b.label(th) for b in ordered]) for th in THRESHOLDS)
        classified = [b for b in ordered if b.steps >= v1.MIN_STEPS]
        lines.append(
            SessionLine(
                inst,
                day,
                part,
                len(ordered),
                (counts[0], counts[1]),
                (episodes[0], episodes[1]),
                classified[-1].t if classified else None,
                drift.get((inst, day)),
            )
        )
        for b in ordered:
            begin = slot_start(b.start_ns, day, settings)
            key = (inst, part, clock(begin, settings.timezone))
            local[key].add(clock(begin, LOCAL_ZONE))
            pair = slots.setdefault(key, (Counter(), Counter()))
            for k, th in enumerate(THRESHOLDS):
                pair[k][b.label(th)] += 1
        for k in range(len(THRESHOLDS)):
            for regime in REGIMES:
                if counts[k].get(regime, 0):
                    seen[(inst, part, k, regime)].add(day)
                    bars[(inst, part, k, regime)] += counts[k][regime]
                    runs[(inst, part, k, regime)] += episodes[k].get(regime, 0)
    slot_lines = tuple(
        SlotLine(inst, part, start, " / ".join(sorted(local[(inst, part, start)])), pair)
        for (inst, part, start), pair in sorted(slots.items())
    )
    available = tuple(
        Available(
            inst,
            part,
            th,
            regime,
            bars[(inst, part, k, regime)],
            len(seen[(inst, part, k, regime)]),
            runs[(inst, part, k, regime)],
        )
        for inst in instruments
        for part in (ARCHIVE, WINDOW, LATER)
        for k, th in enumerate(THRESHOLDS)
        for regime in REGIMES
    )
    return tuple(lines), slot_lines, available


# ---------------------------------------------------------------------------------------- observations
@dataclass(frozen=True, slots=True)
class Obs:
    """One observation of a system on one side: a bar where a confluence is present, or a position of a
    spec; its net after costs, its regime at each threshold, the reference of its session, regime and side at
    each threshold, its half hour."""

    day: date
    start_ns: int
    net: float
    labels: tuple[str, str]
    references: tuple[float | None, float | None]
    slot: str


@dataclass(frozen=True, slots=True)
class System:
    name: str
    kind: str
    instrument: str
    """The instrument of the bars it reads (their regime): a confluence's, a spec's signal."""
    horizon: str
    frozen_side: str | None
    spacing_s: int | None
    """For the trades taken one at a time: a confluence's horizon (None: one per session); a spec's
    positions are already one at a time (0)."""
    observations: Mapping[str, tuple[Obs, ...]]
    """Per side, in time order."""
    population: int
    """Eligible bars of the regular session whose result at the horizon is complete (the reference's)."""
    excluded: Mapping[str, int]


def _references(
    items: Iterable[tuple[date, tuple[str, str], str, float]],
) -> dict[tuple[int, date, str, str], float]:
    """Mean net per threshold, session, regime and side of every eligible bar (the reference)."""
    sums: dict[tuple[int, date, str, str], list[float]] = defaultdict(list)
    for day, labels, side, net in items:
        for k in range(len(THRESHOLDS)):
            sums[(k, day, labels[k], side)].append(net)
    return {key: sum(values) / len(values) for key, values in sums.items()}


def _obs(
    day: date,
    start_ns: int,
    net: float,
    lab: BarLabel,
    side: str,
    references: Mapping[tuple[int, date, str, str], float],
    settings: v1.RegimeSettings,
) -> Obs:
    labels = (lab.primary, lab.sensitivity)
    return Obs(
        day,
        start_ns,
        net,
        labels,
        (references.get((0, day, labels[0], side)), references.get((1, day, labels[1], side))),
        slot_of(start_ns, day, settings),
    )


def confluence_system(
    frozen: Frozen,
    views: Sequence[RowView],
    chosen: Mapping[tuple[str, date], str],
    regimes: Sequence[v1.BarRegime],
    labels: Mapping[tuple[str, date, int], BarLabel],
    regime_settings: v1.RegimeSettings,
    settings: ConfluenceSettings,
) -> System:
    """The bars the protocol keeps (regime_study.entries, unchanged), in the regular session; each bar where
    the confluence is present is one observation, on each side, with the frozen position."""
    c = frozen.confluence
    entries, excluded = v1.entries(frozen, views, chosen, regimes, regime_settings, settings)
    kept: list[tuple[v1.Entry, BarLabel]] = []
    for e in entries:
        lab = labels.get((c.instrument, e.day, e.start_ns))
        if lab is None:
            excluded[OUT_OF_SESSION] += 1
        else:
            kept.append((e, lab))
    references = _references(
        (e.day, (lab.primary, lab.sensitivity), side, e.buy if side == ACHAT else e.sell)
        for e, lab in kept
        for side in SIDES
    )
    present = sorted(
        ((e, lab) for e, lab in kept if all(t is True for t in e.tests)), key=lambda x: x[0].start_ns
    )
    observations = {
        side: tuple(
            _obs(
                e.day, e.start_ns, e.buy if side == ACHAT else e.sell, lab, side, references, regime_settings
            )
            for e, lab in present
        )
        for side in SIDES
    }
    return System(
        c.confluence_id,
        CONFLUENCE,
        c.instrument,
        c.horizon,
        c.sens,
        horizon_seconds(c.horizon),
        observations,
        len(kept),
        dict(excluded),
    )


def configuration_systems(
    spec: Spec,
    market: Market,
    occurrences: Sequence[Occurrence],
    durations: Mapping[str, int | None],
    reaction_ns: int,
    labels: Mapping[tuple[str, date, int], BarLabel],
    regime_settings: v1.RegimeSettings,
) -> list[System]:
    """One system per horizon the spec judges: its triggered signals of each side, taken one position at a
    time (configurations.evaluation.take, unchanged), each position one observation."""
    rows = [r for r in market.spec_rows(spec) if market.eligible(r)]
    out: list[System] = []
    for horizon in spec.horizons:
        if horizon not in durations:
            raise ValueError(f"horizon de la fiche {spec.name} inconnu de config/horizons.yaml : {horizon}")
        population: list[tuple[date, tuple[str, str], str, float]] = []
        for row in rows:
            f = row.facts
            lab = labels.get((f.instrument, f.day, f.bar_start_ns))
            if lab is None:
                continue
            for direction, side in SIDE_OF.items():
                net = dl.bar_net(row, horizon, direction, market.costs, market.stop_ticks)
                if net is not None:
                    population.append((f.day, (lab.primary, lab.sensitivity), side, net))
        references = _references(population)
        excluded: Counter[str] = Counter()
        observations: dict[str, tuple[Obs, ...]] = {}
        for direction, side in SIDE_OF.items():
            chosen = [
                o
                for o in occurrences
                if o.stage is Stage.DECLENCHEE and o.direction is direction and market.eligible(o.row)
            ]
            taken = take(chosen, horizon, durations[horizon], reaction_ns, market)
            excluded["signal pendant une position ouverte"] += taken.busy
            excluded["position au-delà de la clôture"] += taken.after_close
            mine: list[Obs] = []
            for position in taken.positions:
                if position.result is None:
                    excluded["résultat incomplet"] += 1
                    continue
                f = position.occurrence.facts
                lab = labels.get((f.instrument, f.day, f.bar_start_ns))
                if lab is None:
                    excluded[OUT_OF_SESSION] += 1
                    continue
                mine.append(
                    _obs(
                        f.day,
                        f.bar_start_ns,
                        float(position.result.net),
                        lab,
                        side,
                        references,
                        regime_settings,
                    )
                )
            observations[side] = tuple(sorted(mine, key=lambda o: o.start_ns))
        out.append(
            System(
                spec.name,
                CONFIGURATION,
                spec.signal,
                horizon,
                None,
                0,
                observations,
                len(population) // len(SIDES),
                {k: v for k, v in excluded.items() if v},
            )
        )
    return out


# ----------------------------------------------------------------------------------------------- cells
@dataclass(frozen=True, slots=True)
class Cell:
    system: str
    kind: str
    horizon: str
    side: str
    regime: str
    """A regime of REGIMES, or EVERY (every classified bar, described)."""
    threshold: float
    part: str
    in_family: bool
    """Primary threshold, one regime: tested at each look, corrected together."""
    sessions_part: int
    exposure: int
    """Bars of the instrument in this regime in the sessions of the part (frequency per 100 bars)."""
    n: int
    sessions: int
    mean: float
    reference: float
    excess: float
    win_rate: float
    trades: v1.TradeStats
    p_net: tuple[float, float, int] | None = None
    """Mean net above 0: bootstrap by sessions, exact test by session, sessions."""
    p_excess: tuple[float, float, int] | None = None
    """Mean net above the reference of the same session, regime and side."""
    adjusted: float | None = None
    status: str = ""
    missing: tuple[str, ...] = ()
    needed: int | None = None
    """Further sessions to meet the minimums at the rates seen (0: met; None: never seen)."""

    @property
    def p_value(self) -> float | None:
        if self.p_net is None or self.p_excess is None:
            return None
        return max(self.p_net[0], self.p_net[1], self.p_excess[0], self.p_excess[1])

    @property
    def key(self) -> tuple[str, str, str, str, float]:
        return (self.system, self.horizon, self.side, self.regime, self.threshold)


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else math.nan


def _needed(n: int, sessions: int, sessions_part: int, part: str) -> int | None:
    """Discovery: the sessions a new window would need, from none, at the rates seen; window: the sessions
    still missing at the rates seen (None: never seen)."""
    if part == ARCHIVE:
        if n == 0 or sessions == 0 or sessions_part == 0:
            return None
        return max(math.ceil(MIN_OBS * sessions_part / n), math.ceil(MIN_SESSIONS * sessions_part / sessions))
    a = dl.more_sessions(n, MIN_OBS, sessions_part)
    b = dl.more_sessions(sessions, MIN_SESSIONS, sessions_part)
    return None if a is None or b is None else max(a, b)


def make_cell(
    system: System,
    side: str,
    regime: str,
    k: int,
    part: str,
    days: Sequence[date],
    exposure: int,
    complete: bool,
) -> Cell:
    """The observations of a side in a regime (threshold ``THRESHOLDS[k]``) in the sessions of a part, with
    its tests when the part allows them (discovery: exploratory minimums; a complete look: the minimums of a
    test, for the cells of the family; never for the sensitivity, EVERY or after the window)."""
    wanted = set(days)
    threshold = THRESHOLDS[k]
    obs = [
        o
        for o in system.observations[side]
        if o.day in wanted and (o.labels[k] in REGIMES if regime == EVERY else o.labels[k] == regime)
    ]
    nets: dict[date, list[float]] = defaultdict(list)
    excess: dict[date, list[float]] = defaultdict(list)
    refs: list[float] = []
    for o in obs:
        nets[o.day].append(o.net)
        ref = o.references[k]
        if ref is not None:
            refs.append(ref)
            excess[o.day].append(o.net - ref)
    n, sessions = len(obs), len(nets)
    in_family = k == 0 and regime in REGIMES
    trades = v1.trade_stats([(o.day, o.start_ns, o.net, o.slot) for o in obs], system.spacing_s)
    values = [o.net for o in obs]
    base = Cell(
        system.name,
        system.kind,
        system.horizon,
        side,
        regime,
        threshold,
        part,
        in_family,
        len(days),
        exposure,
        n,
        sessions,
        _mean(values),
        _mean(refs),
        _mean([x for v in excess.values() for x in v]),
        sum(1 for x in values if x > 0) / n if n else math.nan,
        trades,
        needed=_needed(n, sessions, len(days), part),
    )
    if part in (LOOK_1, LOOK_2) and not complete:
        return _with(base, status=f"{PENDING} ({len(days)}/{LOOKS[0 if part == LOOK_1 else 1]} séances)")
    if not in_family or part == LATER:
        return _with(base, status=EXPLORATORY if part == ARCHIVE else DESCRIBED)
    low, few = (EXPLORE_OBS, EXPLORE_SESSIONS) if part == ARCHIVE else (MIN_OBS, MIN_SESSIONS)
    missing = []
    if n < low:
        missing.append(f"{n} observation(s) < {low}")
    if sessions < few:
        missing.append(f"{sessions} séance(s) < {few}")
    if missing:
        return _with(base, status=EXPLORATORY if part == ARCHIVE else INSUFFICIENT, missing=tuple(missing))
    seed = f"{SEED}|{part}|{system.name}|{system.horizon}|{side}|{regime}|{threshold}"
    return _with(
        base,
        status=EXPLORATORY if part == ARCHIVE else "",
        p_net=dl.mean_test(nets, REPLICATES, f"{seed}|net"),
        p_excess=dl.mean_test(excess, REPLICATES, f"{seed}|référence"),
    )


def _with(cell: Cell, **changes: Any) -> Cell:
    return replace(cell, **changes)


def _or_one(p: float | None) -> float:
    return 1.0 if p is None else p


def family_size(systems: Sequence[System]) -> int:
    return len(systems) * len(SIDES) * len(REGIMES)


def correct(cells: Sequence[Cell], part: str, complete: bool) -> list[Cell]:
    """Holm over the family of a part (a missing p counts 1); in a complete look, the status of each cell of
    the family: validated when its corrected p is at most ALPHA_PER_LOOK and its net and its excess are both
    above 0, not validated otherwise, insufficient without a test."""
    family = [i for i, c in enumerate(cells) if c.part == part and c.in_family]
    adjusted = holm([_or_one(cells[i].p_value) for i in family])
    out = list(cells)
    for i, a in zip(family, adjusted, strict=True):
        c = cells[i]
        has_p = c.p_value is not None
        if part == ARCHIVE or not complete:
            out[i] = _with(c, adjusted=a if has_p else None)
        elif not has_p:
            out[i] = _with(c, status=INSUFFICIENT)
        else:
            ok = a <= ALPHA_PER_LOOK and c.mean > 0 and c.excess > 0
            out[i] = _with(c, adjusted=a, status=VALIDATED if ok else NOT_VALIDATED)
    return out


# --------------------------------------------------------------------------------------------- verdicts
@dataclass(frozen=True, slots=True)
class Verdict:
    system: str
    kind: str
    horizon: str
    label: str
    reason: str
    validated: tuple[tuple[str, str, str], ...]
    """Side, regime and look of each validated cell (primary threshold)."""
    notes: tuple[str, ...]
    """For each validated cell: the same cell at the sensitivity threshold (concordance, never a choice)."""
    unjudged: tuple[str, ...]
    """Regimes where both sides lacked a test at the last complete look."""


def classify(validated: Iterable[tuple[str, str]]) -> str:
    """The rule fixed before the window, on the (side, regime) validated at the primary threshold."""
    pairs = set(validated)
    if not pairs:
        return NONE
    if len({side for side, _ in pairs}) == 2:
        return BOTH_SIDES
    regimes = {regime for _, regime in pairs}
    if regimes == {BAISSIER}:
        return BEARISH
    if regimes == {HAUSSIER}:
        return BULLISH
    if regimes == {LATERAL}:
        return LATERAL_ONLY
    return SEVERAL


def _fr(x: float) -> str:
    return f"{x:+.2f}".replace(".", ",")


def verdicts(systems: Sequence[System], cells: Sequence[Cell], cal: Calendar) -> list[Verdict]:
    index = {(c.key, c.part): c for c in cells}
    done = [p for p in (LOOK_1, LOOK_2) if cal.complete(p)]
    out: list[Verdict] = []
    for s in systems:
        validated: list[tuple[str, str, str]] = []
        notes: list[str] = []
        for part in done:
            for side in SIDES:
                for regime in REGIMES:
                    c = index[((s.name, s.horizon, side, regime, PRIMARY), part)]
                    if c.status != VALIDATED:
                        continue
                    validated.append((side, regime, part))
                    other = index[((s.name, s.horizon, side, regime, SENSITIVITY), part)]
                    where = f"{side} en {regime} ({part})"
                    if other.n < EXPLORE_OBS:
                        notes.append(f"{where} : non vérifiable au seuil 1,96 ({other.n} observation(s))")
                    elif other.mean <= 0 or other.excess <= 0:
                        notes.append(
                            f"{where} : FRAGILE au seuil 1,96 (net {_fr(other.mean)} $, écart "
                            f"{_fr(other.excess)} $)"
                        )
                    else:
                        notes.append(f"{where} : même sens au seuil 1,96 ({other.n} observations)")
        unjudged: list[str] = []
        if done:
            last = done[-1]
            for regime in REGIMES:
                both = [index[((s.name, s.horizon, side, regime, PRIMARY), last)] for side in SIDES]
                if all(c.p_value is None for c in both):
                    worst = max(both, key=lambda c: c.n)
                    unjudged.append(f"{regime} ({worst.n} observation(s) sur {worst.sessions} séance(s))")
        label = classify((side, regime) for side, regime, _ in validated)
        if not done:
            reason = (
                f"pas encore jugée : {len(cal.window)}/{LOOKS[0]} séance(s) avant le premier regard ; les "
                "séances de découverte décrivent, elles ne démontrent rien"
            )
        elif validated:
            reason = "validée : " + ", ".join(
                f"{side} en {regime} ({part})" for side, regime, part in validated
            )
        else:
            reason = f"aucune cellule validée ({', '.join(done)})"
        out.append(
            Verdict(s.name, s.kind, s.horizon, label, reason, tuple(validated), tuple(notes), tuple(unjudged))
        )
    return out


# ------------------------------------------------------------------------------------------------ study
@dataclass(frozen=True, slots=True)
class StudyV2:
    seal: str
    calendar: Calendar
    audit: Audit
    sessions: tuple[SessionLine, ...]
    slots: tuple[SlotLine, ...]
    available: tuple[Available, ...]
    systems: tuple[System, ...]
    cells: tuple[Cell, ...]
    verdicts: tuple[Verdict, ...]
    family: int
    min_sessions: int
    """Sessions compared below which no cell can be the first validated (Holm at ALPHA_PER_LOOK)."""
    confluences: tuple[str, ...]
    ignored: tuple[str, ...]
    """Confluences frozen after CONFLUENCES_FROZEN_BY: outside v2."""
    missing_specs: tuple[str, ...]
    bars: tuple[BarLabel, ...]


def run(
    *,
    register: Sequence[Frozen],
    specs: Sequence[Spec],
    rows: Sequence[FusionRow],
    regime_settings: v1.RegimeSettings,
    confluence_settings: ConfluenceSettings,
    markets: Mapping[str, Market],
    found: Mapping[str, Sequence[Occurrence]],
    durations: Mapping[str, int | None],
    reaction_ns: int,
    left_out: Sequence[date] = (),
) -> StudyV2:
    """``markets``: per position root, the market of the base (costs and stop of the risk policy);
    ``found``: the occurrences of each spec (configurations.engine, unchanged)."""
    check_v1()
    chosen = one_contract(rows)
    regimes = v1.label_regimes(rows, chosen, regime_settings)
    labels, audit, drift = label_bars(rows, chosen, regimes, regime_settings)
    cal = calendar((r.facts.day for r in rows), left_out)
    kept = [f for f in register if f.frozen_day <= CONFLUENCES_FROZEN_BY]
    ignored = tuple(f.confluence.confluence_id for f in register if f.frozen_day > CONFLUENCES_FROZEN_BY)
    views = [RowView(r, dict(r.facts.conditions)) for r in rows]
    systems: list[System] = [
        confluence_system(f, views, chosen, regimes, labels, regime_settings, confluence_settings)
        for f in kept
    ]
    wanted = [f"{s}-v{SPEC_VERSION}" for s in SPECS]
    by_name = {s.name: s for s in specs}
    for name in wanted:
        spec = by_name.get(name)
        if spec is not None:
            systems += configuration_systems(
                spec,
                markets[spec.instrument],
                found.get(name, ()),
                durations,
                reaction_ns,
                labels,
                regime_settings,
            )
    instruments = sorted({s.instrument for s in systems})
    sessions, slots, available = distribution(labels, instruments, cal, drift, regime_settings)
    exposure: Counter[tuple[str, str, int, str]] = Counter()
    day_sets = {part: set(cal.days(part)) for part in PARTS}
    for (inst, day, _), lab in labels.items():
        for part in PARTS:
            if day in day_sets[part]:
                for k in range(len(THRESHOLDS)):
                    label = lab.label(THRESHOLDS[k])
                    exposure[(inst, part, k, label)] += 1
                    if label in REGIMES:
                        exposure[(inst, part, k, EVERY)] += 1
    cells: list[Cell] = []
    for part in PARTS:
        days = cal.days(part)
        complete = cal.complete(part)
        for s in systems:
            for side in SIDES:
                for k in range(len(THRESHOLDS)):
                    for regime in (*REGIMES, EVERY) if k == 0 else REGIMES:
                        cells.append(
                            make_cell(
                                s,
                                side,
                                regime,
                                k,
                                part,
                                days,
                                exposure[(s.instrument, part, k, regime)],
                                complete,
                            )
                        )
    for part in (ARCHIVE, LOOK_1, LOOK_2):
        cells = correct(cells, part, cal.complete(part))
    family = family_size(systems)
    return StudyV2(
        seal(),
        cal,
        audit,
        sessions,
        slots,
        available,
        tuple(systems),
        tuple(cells),
        tuple(verdicts(systems, cells, cal)),
        family,
        v1.sessions_for_validation(family, ALPHA_PER_LOOK),
        tuple(f.confluence.confluence_id for f in kept),
        ignored,
        tuple(n for n in wanted if n not in by_name),
        tuple(sorted(labels.values(), key=lambda b: (b.instrument, b.day, b.start_ns))),
    )
