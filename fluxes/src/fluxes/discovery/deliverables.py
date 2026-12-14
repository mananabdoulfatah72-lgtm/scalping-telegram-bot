"""Deliverables 5, 6 and 7 of the research (docs/formulas/livrables_v1.md). Pure: no clock is read, nothing
is written, no order is ever sent.

* **L5, configurations A to F measured.** Every spec v1, on every session read, as one position of 1 MES at a
  time per side policy (BUY only, SELL only, both) and horizon, entered as the configurations engine enters
  it: raw and taken occurrences, sessions, net result after costs (MES, and 1 ES with the same exit), win
  rate, profit factor, drawdown, MFE and MAE, distribution, costs, per session, per regime, sensitivity
  (slippage, risk stop, contract, horizon), p before and after Holm's correction, and a level from rules
  fixed in advance: 2 promising, 1 exploratory. Level 3 belongs to ``fluxes configurations evaluer`` alone
  (the sessions after each spec was written, its own procedure).
* **L6, the regimes.** The regimes the data can classify: the drift of the session (regimes_confluences_v1)
  and the states of the engines declared in config/decouverte.yaml: distribution, changes, agreement with
  the drift, and ES alone in each regime against the other bars of the same sessions (exploratory).
* **L7, the contradictions engine measured.** How often each market rule can be evaluated and is present;
  for the three rules with a direction, whether a position in the contradicted direction does worse when
  the rule is present than when it is absent (tested on the sessions after ``STUDY_DAY``); whether the
  hypotheses the engine blocks do worse than those it lets through.

Every test is one-sided and twofold, as in regimes_confluences_v1: the day bootstrap of the protocol and the
exact test by session (signs); the p kept is the larger. Nothing here changes a frozen confluence, a spec, the
contradictions engine or a judgment.
"""

from __future__ import annotations

import math
import random
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Final

import numpy as np

from fluxes.configurations.engine import Occurrence, Stage
from fluxes.configurations.evaluation import Market, Position, Taken, take
from fluxes.configurations.spec import Spec
from fluxes.contradictions.engine import (
    MARKET_RULES,
    CheckStatus,
    Rule,
    Rules,
    market_checks,
)
from fluxes.core.enums import Direction
from fluxes.discovery import regime_study
from fluxes.discovery.interactions import EXPLORATORY, PROMISING
from fluxes.intelligence.fusion import UNKNOWN_VALUES, FusionRow
from fluxes.multi_horizon.outcomes import CostAssumption
from fluxes.multi_horizon.position import outcome
from fluxes.validation.confluences import GroupStats, holm

FORMULA_ID: Final = "livrables_v1"
STUDY_DAY: Final = date(2026, 12, 13)
"""Day (New York) the tests of L7 were written: only the sessions after it can validate them."""

OK_QUALITY: Final = "OK"
PERIOD: Final = regime_study.PERIOD
DRIFT: Final = "regime_derive"
"""Name of the drift regime of regimes_confluences_v1 among the regime dimensions."""
UNKNOWN: Final = "INCONNU"
REGIME_ORDER: Final = (*regime_study.REGIMES, regime_study.INDETERMINE)

BUY: Final = "ACHAT seule"
SELL: Final = "VENTE seule"
BOTH: Final = "ACHAT et VENTE"
POLICY_SIDES: Final[Mapping[str, frozenset[Direction]]] = {
    BUY: frozenset({Direction.LONG}),
    SELL: frozenset({Direction.SHORT}),
    BOTH: frozenset({Direction.LONG, Direction.SHORT}),
}
SIDE_FR: Final[Mapping[Direction, str]] = {Direction.LONG: "ACHAT", Direction.SHORT: "VENTE"}

BASE: Final = "base"
NO_SLIPPAGE: Final = "glissement 0 tick"
MORE_SLIPPAGE: Final = "glissement 2 ticks"
NO_STOP: Final = "sans stop de risque"
ES_POLICY: Final = "1 ES au risque de la politique"
VARIANTS: Final = (BASE, NO_SLIPPAGE, MORE_SLIPPAGE, NO_STOP, ES_POLICY)

NO_EDGE: Final = "AUCUN AVANTAGE OBSERVÉ"
EMPTY: Final = "AUCUNE POSITION"
INSUFFICIENT: Final = "ÉCHANTILLON INSUFFISANT"
NOT_SIGNIFICANT: Final = "non significative"
BEFORE_ONLY: Final = "p ≤ α avant correction seulement"
AFTER: Final = "p ≤ α après correction (exploratoire)"
DESCRIBED: Final = "DÉCRITE (aucune direction affirmée)"
PENDING: Final = "EN ATTENTE"
VALIDATED: Final = "VALIDÉE PAR L'ÉTUDE"
NOT_BETTER: Final = "NON SUPÉRIEURE"

ARCHIVE: Final = regime_study.ARCHIVE
WINDOW: Final = regime_study.WINDOW
LATER: Final = regime_study.LATER
PARTS: Final = (ARCHIVE, WINDOW, LATER)

QUANTILES: Final = (0.0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0)
DIRECTIONAL: Final = (
    Rule.DELTA_SANS_PROGRESSION,
    Rule.ABSORPTION_PUIS_POURSUITE,
    Rule.PRESSION_SANS_REACTION,
)
"""Market rules whose contradiction has a direction (the reading it contradicts points up or down)."""


@dataclass(frozen=True, slots=True)
class Minimums:
    present: int
    present_days: int
    compared: int


@dataclass(frozen=True, slots=True)
class TestSettings:
    alpha: float
    replicates: int
    seed: str
    exploratory: Minimums
    """What is large enough to be described with a p (config/decouverte.yaml, descriptive)."""
    protocol: Minimums
    """What a validation requires (the protocol of the confluences, config/confluences.yaml)."""
    window: int
    """Sessions after ``STUDY_DAY`` that judge the tests of L7 (the protocol's evaluation days)."""


# ------------------------------------------------------------------------------------------ measures
@dataclass(frozen=True, slots=True)
class Trade:
    day: date
    known_ns: int
    side: Direction
    net: float
    """MES (the position's contract), after costs, dollars."""
    net_es: float | None
    """1 ES with the same exit (its costs), dollars: the scale, outside the risk policy past 250 $."""
    favourable: int
    adverse: int
    stopped: bool
    excess: float | None
    """Net minus the mean of every eligible bar of the same session and side (the reference)."""
    regime: str
    period: str
    blocked: bool
    verdict: str
    rules: tuple[str, ...]
    """Market rules of the major contradictions that block it (empty when not blocked by one)."""


@dataclass(frozen=True, slots=True)
class Sheet:
    n: int
    sessions: int
    longs: int
    shorts: int
    mean: float
    total: float
    mean_es: float
    total_es: float
    wins: int
    profit_factor: float
    max_drawdown: float
    losing_streak: int
    stops: int
    favourable: float
    adverse: float
    quantiles: tuple[float, ...]
    mean_gain: float
    mean_loss: float
    excess: float
    by_session: tuple[tuple[date, int, float, int], ...]
    """Session, positions, their total net, winning positions."""
    by_regime: tuple[tuple[str, int, float], ...]
    best_share: float
    """Share of the total brought by the best session (NaN when the total is not positive)."""
    without_best: float
    """Net per position without the best session (NaN with one session)."""
    not_blocked: tuple[int, float]
    blocked: tuple[int, float]

    @property
    def win_rate(self) -> float:
        return self.wins / self.n if self.n else math.nan

    @property
    def positive_sessions(self) -> int:
        return sum(1 for _, _, total, _ in self.by_session if total > 0)


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else math.nan


def sheet(trades: Iterable[Trade]) -> Sheet:
    ordered = sorted(trades, key=lambda t: (t.day, t.known_ns))
    nets = [t.net for t in ordered]
    n, total = len(nets), sum(nets)
    es = [t.net_es for t in ordered if t.net_es is not None]
    gains = [x for x in nets if x > 0]
    losses = [x for x in nets if x < 0]
    loss_sum = -sum(losses)
    profit_factor = sum(gains) / loss_sum if loss_sum > 0 else (math.inf if gains else math.nan)
    level = peak = drawdown = 0.0
    streak = worst = 0
    for x in nets:
        level += x
        peak = max(peak, level)
        drawdown = max(drawdown, peak - level)
        streak = streak + 1 if x < 0 else 0
        worst = max(worst, streak)
    days: dict[date, list[float]] = defaultdict(list)
    regimes: dict[str, list[float]] = defaultdict(list)
    for t in ordered:
        days[t.day].append(t.net)
        regimes[t.regime].append(t.net)
    by_session = tuple((d, len(v), sum(v), sum(1 for x in v if x > 0)) for d, v in sorted(days.items()))
    order = [r for r in REGIME_ORDER if r in regimes] + sorted(r for r in regimes if r not in REGIME_ORDER)
    best_share = without_best = math.nan
    if by_session:
        _, best_n, best_total, _ = max(by_session, key=lambda s: s[2])
        if total > 0:
            best_share = best_total / total
        if len(by_session) > 1 and n > best_n:
            without_best = (total - best_total) / (n - best_n)
    excess = [t.excess for t in ordered if t.excess is not None]
    free = [t.net for t in ordered if not t.blocked]
    held = [t.net for t in ordered if t.blocked]
    return Sheet(
        n=n,
        sessions=len(days),
        longs=sum(1 for t in ordered if t.side is Direction.LONG),
        shorts=sum(1 for t in ordered if t.side is Direction.SHORT),
        mean=_mean(nets),
        total=total,
        mean_es=_mean(es),
        total_es=sum(es),
        wins=len(gains),
        profit_factor=profit_factor,
        max_drawdown=drawdown,
        losing_streak=worst,
        stops=sum(1 for t in ordered if t.stopped),
        favourable=_mean([float(t.favourable) for t in ordered]),
        adverse=_mean([float(t.adverse) for t in ordered]),
        quantiles=(
            tuple(float(q) for q in np.quantile(np.array(nets), QUANTILES))
            if nets
            else tuple(math.nan for _ in QUANTILES)
        ),
        mean_gain=_mean(gains),
        mean_loss=_mean(losses),
        excess=_mean(excess),
        by_session=by_session,
        by_regime=tuple((r, len(regimes[r]), sum(regimes[r])) for r in order),
        best_share=best_share,
        without_best=without_best,
        not_blocked=(len(free), _mean(free)),
        blocked=(len(held), _mean(held)),
    )


# --------------------------------------------------------------------------------------------- tests
def mean_test(by_day: Mapping[date, Sequence[float]], replicates: int, seed: str) -> tuple[float, float, int]:
    """One-sided p of « mean not above 0 »: the day bootstrap of the protocol (sessions drawn with
    replacement, the same shift rule) and the exact test by session (signs of the session totals); with the
    sessions."""
    days = [d for d in sorted(by_day) if by_day[d]]
    sums = [float(sum(by_day[d])) for d in days]
    counts = [len(by_day[d]) for d in days]
    k = len(days)
    if k == 0:
        return 1.0, 1.0, 0
    observed = sum(sums) / sum(counts)
    rng = random.Random(seed)  # noqa: S311 - statistics, reproducible by design
    exceed = 0
    for _ in range(replicates):
        drawn = Counter(rng.randrange(k) for _ in range(k))
        n = sum(counts[i] * c for i, c in drawn.items())
        mean = sum(sums[i] * c for i, c in drawn.items()) / n
        if mean - observed >= observed:
            exceed += 1
    flip, compared = regime_study.sign_flip(sums, counts, [0.0] * k, [1] * k, replicates, f"{seed}|séances")
    return (1 + exceed) / (replicates + 1), flip, compared


@dataclass(frozen=True, slots=True)
class Compared:
    """Two groups of bars of the same sessions: the « present » group and the one it is compared with."""

    present: GroupStats
    other: GroupStats
    p_bootstrap: float | None
    p_sessions: float | None
    sessions_compared: int
    missing: tuple[str, ...]
    """Minimums not met (no p then)."""

    @property
    def difference(self) -> float:
        if self.present.mean is None or self.other.mean is None:
            return math.nan
        return self.present.mean - self.other.mean

    @property
    def p_value(self) -> float | None:
        if self.p_bootstrap is None or self.p_sessions is None:
            return None
        return max(self.p_bootstrap, self.p_sessions)


def _stats(values: Mapping[date, Sequence[float]]) -> GroupStats:
    n = sum(len(v) for v in values.values())
    total = sum(sum(v) for v in values.values())
    return GroupStats(n, sum(1 for v in values.values() if v), total / n if n else None)


def compare(
    present: Mapping[date, Sequence[float]],
    other: Mapping[date, Sequence[float]],
    minimums: Minimums,
    replicates: int,
    seed: str,
) -> Compared:
    """Is the present group better than the other, bar for bar, in the same sessions? Both tests of
    regimes_confluences_v1 when the minimums are met."""
    days = sorted({d for d in present if present[d]} | {d for d in other if other[d]})
    p_stats, o_stats = _stats(present), _stats(other)
    missing = []
    if p_stats.n < minimums.present:
        missing.append(f"{p_stats.n} barre(s) présente(s) < {minimums.present}")
    if p_stats.days < minimums.present_days:
        missing.append(f"{p_stats.days} séance(s) < {minimums.present_days}")
    if o_stats.n < minimums.compared:
        missing.append(f"{o_stats.n} barre(s) comparée(s) < {minimums.compared}")
    if missing or p_stats.mean is None or o_stats.mean is None:
        return Compared(p_stats, o_stats, None, None, 0, tuple(missing) or ("groupe vide",))
    p_sum = [float(sum(present.get(d, ()))) for d in days]
    p_n = [len(present.get(d, ())) for d in days]
    o_sum = [float(sum(other.get(d, ()))) for d in days]
    o_n = [len(other.get(d, ())) for d in days]
    boot, _ = regime_study.bootstrap(p_stats, [o_stats], p_sum, p_n, [o_sum], [o_n], replicates, seed)
    flip, k = regime_study.sign_flip(p_sum, p_n, o_sum, o_n, replicates, f"{seed}|séances")
    return Compared(p_stats, o_stats, boot[0], flip, k, ())


def correction_status(p: float | None, adjusted: float | None, alpha: float) -> str:
    if p is None:
        return INSUFFICIENT
    if adjusted is not None and adjusted <= alpha:
        return AFTER
    return BEFORE_ONLY if p <= alpha else NOT_SIGNIFICANT


def adjust(p_values: Sequence[float | None]) -> list[float | None]:
    """Holm over the tested ones (a missing p is not a test)."""
    tested = [i for i, p in enumerate(p_values) if p is not None]
    adjusted = holm([p for p in p_values if p is not None])
    out: list[float | None] = [None] * len(p_values)
    for i, a in zip(tested, adjusted, strict=True):
        out[i] = a
    return out


def more_sessions(have: int, need: int, sessions: int) -> int | None:
    """Sessions to add to reach ``need`` at the rate seen over ``sessions`` (None: never seen)."""
    if have >= need:
        return 0
    if have <= 0 or sessions <= 0:
        return None
    return math.ceil((need - have) * sessions / have)


# ------------------------------------------------------------------------------------ helpers on rows
def conditions_of(row: FusionRow) -> dict[str, str]:
    return dict(row.facts.conditions)


def regular_rows(
    rows: Sequence[FusionRow],
    chosen: Mapping[tuple[str, date], str],
    instrument: str,
    settings: regime_study.RegimeSettings,
) -> list[FusionRow]:
    """The rows of ``instrument``, its chosen contract of the day, bars starting in the regular session,
    quality OK, in time order."""
    out = []
    bounds: dict[date, tuple[int, int]] = {}
    for row in rows:
        f = row.facts
        if f.instrument != instrument or f.symbol != chosen.get((f.instrument, f.day)):
            continue
        if f.bar_quality != OK_QUALITY:
            continue
        start, end = bounds.setdefault(f.day, regime_study.session_bounds(f.day, settings))
        if start <= f.bar_start_ns < end:
            out.append(row)
    return sorted(out, key=lambda r: (r.facts.day, r.facts.bar_start_ns))


def drift_labels(
    rows: Sequence[FusionRow], chosen: Mapping[tuple[str, date], str], settings: regime_study.RegimeSettings
) -> dict[tuple[str, int], str]:
    """The drift regime of every row (regimes_confluences_v1), by contract and start of its bar."""
    labels = regime_study.label_regimes(rows, chosen, settings)
    return {(r.facts.symbol, r.facts.bar_start_ns): b.label for r, b in zip(rows, labels, strict=True)}


def part_of(day: date, window_days: Sequence[date]) -> str:
    if day <= STUDY_DAY:
        return ARCHIVE
    return WINDOW if day in window_days else LATER


# ------------------------------------------------------------------------------------- L5 configurations
@dataclass(frozen=True, slots=True)
class PolicyCell:
    spec: Spec
    policy: str
    horizon: str
    variant: str
    judged: bool
    """A horizon the spec judges, written in it before any result: only these get a test and a level."""
    raw: int
    """Occurrences DECLENCHEE of the policy's sides (raw signals)."""
    taken: Taken
    trades: tuple[Trade, ...]
    sheet: Sheet
    p_net: tuple[float, float, int] | None = None
    """Mean net above 0: bootstrap, by session, sessions."""
    p_excess: tuple[float, float, int] | None = None
    """Mean net above the reference of the same session and side."""
    adjusted_p: float | None = None
    level: str = ""
    reasons: tuple[str, ...] = ()
    sessions_needed: int | None = None

    @property
    def p_value(self) -> float | None:
        if self.p_net is None or self.p_excess is None:
            return None
        return max(self.p_net[0], self.p_net[1], self.p_excess[0], self.p_excess[1])


@dataclass(frozen=True, slots=True)
class SpecStudy:
    spec: Spec
    bars: int
    sessions: tuple[date, ...]
    after_written: tuple[date, ...]
    """Sessions after the spec was written: those « fluxes configurations evaluer » judges."""
    stages: Mapping[str, Counter[Stage]]
    """Per side (ACHAT, VENTE): every occurrence by stage."""
    why: Mapping[str, tuple[tuple[str, int], ...]]
    """Per side and stage: the most frequent reasons."""
    cells: tuple[PolicyCell, ...]


@dataclass(frozen=True, slots=True)
class ConfigurationStudy:
    studies: tuple[SpecStudy, ...]
    sessions: tuple[date, ...]
    family: int
    """Tests corrected together (judged horizons of every spec and policy, base)."""
    costs: Mapping[str, CostAssumption]
    """Per variant: the position's costs."""
    stops: Mapping[str, int | None]


def _trade(
    position: Position,
    market: Market,
    es_costs: CostAssumption,
    regimes: Mapping[tuple[str, int], str],
) -> Trade | None:
    result = position.result
    if result is None:
        return None
    occ = position.occurrence
    cell = occ.row.futures.get(position.horizon)
    es = None if cell is None else outcome(cell, occ.direction, es_costs, market.stop_ticks)
    reference = position.reference
    return Trade(
        day=occ.facts.day,
        known_ns=occ.facts.known_ns,
        side=occ.direction,
        net=float(result.net),
        net_es=None if es is None else float(es.net),
        favourable=result.favourable,
        adverse=result.adverse,
        stopped=result.stopped,
        excess=None if reference is None else float(result.net - reference),
        regime=regimes.get((occ.facts.symbol, occ.facts.bar_start_ns), regime_study.INDETERMINE),
        period=conditions_of(occ.row).get(PERIOD, "?"),
        blocked=occ.blocked,
        verdict=occ.assessment.verdict.value,
        rules=tuple(sorted({c.rule.value for c in occ.assessment.major})),
    )


def _why(occurrences: Iterable[Occurrence]) -> tuple[tuple[str, int], ...]:
    texts: Counter[str] = Counter()
    for occ in occurrences:
        if occ.stage in (Stage.HORS_CONTEXTE, Stage.CONTEXTE_INCONNU):
            texts[f"{occ.stage.value} : {occ.context.text}"] += 1
        elif occ.stage in (Stage.INVALIDEE, Stage.INVALIDATION_INCONNUE):
            texts[f"{occ.stage.value} : {occ.invalidations.text}"] += 1
        elif occ.stage in (Stage.NON_CONFIRMEE, Stage.CONFIRMATION_INCONNUE):
            texts[f"{occ.stage.value} : {occ.confirmations.text}"] += 1
    return tuple(texts.most_common(4))


def _level(
    cell: PolicyCell, sessions: int, settings: TestSettings, min_trades: int, min_days: int
) -> PolicyCell:
    s = cell.sheet
    if s.n == 0:
        return _with(cell, EMPTY, ("aucune position prise",), more_sessions(0, min_trades, sessions))
    checks = (
        (s.n >= min_trades, f"{s.n} position(s) < {min_trades}"),
        (s.sessions >= min_days, f"{s.sessions} séance(s) avec une position < {min_days}"),
        (s.mean > 0, "net moyen après coûts ≤ 0"),
        (s.excess > 0, "pas mieux que la référence de la même séance et du même sens"),
        (s.profit_factor > 1, "profit factor ≤ 1"),
        (s.without_best > 0, "net ≤ 0 sans la meilleure séance (ou une seule séance)"),
        (2 * s.positive_sessions > s.sessions, "positive sur la moitié des séances ou moins"),
        (cell.p_value is not None and cell.p_value <= settings.alpha, "p avant correction > α"),
    )
    failed = tuple(text for ok, text in checks if not ok)
    for_trades = more_sessions(s.n, min_trades, sessions)
    for_days = more_sessions(s.sessions, min_days, sessions)
    needed = None if for_trades is None or for_days is None else max(for_trades, for_days)
    if not failed:
        return _with(cell, PROMISING, (), needed)
    if s.mean > 0 and s.excess > 0:
        return _with(cell, EXPLORATORY, failed, needed)
    return _with(cell, NO_EDGE, failed, needed)


def _with(cell: PolicyCell, level: str, reasons: tuple[str, ...], needed: int | None) -> PolicyCell:
    return PolicyCell(
        cell.spec,
        cell.policy,
        cell.horizon,
        cell.variant,
        cell.judged,
        cell.raw,
        cell.taken,
        cell.trades,
        cell.sheet,
        cell.p_net,
        cell.p_excess,
        cell.adjusted_p,
        level,
        reasons,
        needed,
    )


def study_configurations(
    specs: Sequence[Spec],
    found: Mapping[str, Sequence[Occurrence]],
    durations: Mapping[str, int | None],
    reaction_ns: int,
    variants: Mapping[str, Mapping[str, Market]],
    es_costs: CostAssumption,
    regimes: Mapping[tuple[str, int], str],
    settings: TestSettings,
    min_trades: int,
    min_trade_days: int,
) -> ConfigurationStudy:
    """``variants``: per variant of ``VARIANTS``, the market of each position root (the base first)."""
    partial: list[tuple[SpecStudy, list[PolicyCell]]] = []
    every_day: set[date] = set()
    for spec in specs:
        base = variants[BASE][spec.instrument]
        rows = base.spec_rows(spec)
        days = tuple(sorted({r.facts.day for r in rows}))
        every_day.update(days)
        occurrences = list(found.get(spec.name, ()))
        stages: dict[str, Counter[Stage]] = {}
        why: dict[str, tuple[tuple[str, int], ...]] = {}
        for direction, side in SIDE_FR.items():
            mine = [o for o in occurrences if o.direction is direction]
            if any(b.direction is direction for b in spec.blocks):
                stages[side] = Counter(o.stage for o in mine)
                why[side] = _why(mine)
        sides = {b.direction for b in spec.blocks}
        policies = [
            p for p, wanted in POLICY_SIDES.items() if wanted <= sides and (p != BOTH or len(sides) == 2)
        ]
        cells: list[PolicyCell] = []
        for policy in policies:
            chosen = [
                o
                for o in occurrences
                if o.stage is Stage.DECLENCHEE
                and o.direction in POLICY_SIDES[policy]
                and base.eligible(o.row)
            ]
            for horizon, duration in durations.items():
                judged = horizon in spec.horizons
                for variant in VARIANTS if judged else (BASE,):
                    market = variants[variant][spec.instrument]
                    taken = take(chosen, horizon, duration, reaction_ns, market)
                    trades = tuple(
                        t
                        for t in (_trade(p, market, es_costs, regimes) for p in taken.positions)
                        if t is not None
                    )
                    cell = PolicyCell(
                        spec, policy, horizon, variant, judged, len(chosen), taken, trades, sheet(trades)
                    )
                    if judged and variant == BASE:
                        seed = f"{settings.seed}|{FORMULA_ID}|{spec.name}|{policy}|{horizon}"
                        nets: dict[date, list[float]] = defaultdict(list)
                        excess: dict[date, list[float]] = defaultdict(list)
                        for t in trades:
                            nets[t.day].append(t.net)
                            if t.excess is not None:
                                excess[t.day].append(t.excess)
                        if cell.sheet.n >= settings.exploratory.present and cell.sheet.sessions >= max(
                            2, settings.exploratory.present_days
                        ):
                            cell = PolicyCell(
                                *_head(cell),
                                p_net=mean_test(nets, settings.replicates, f"{seed}|net"),
                                p_excess=mean_test(excess, settings.replicates, f"{seed}|référence"),
                            )
                    cells.append(cell)
        partial.append(
            (
                SpecStudy(spec, len(rows), days, tuple(d for d in days if d > spec.written), stages, why, ()),
                cells,
            )
        )
    tested = [c for _, cells in partial for c in cells if c.judged and c.variant == BASE]
    adjusted = adjust([c.p_value for c in tested])
    by_id = {id(c): a for c, a in zip(tested, adjusted, strict=True)}
    sessions = len(every_day)
    studies = []
    for study, cells in partial:
        done = []
        for c in cells:
            if c.judged and c.variant == BASE:
                c = PolicyCell(*_head(c), p_net=c.p_net, p_excess=c.p_excess, adjusted_p=by_id[id(c)])
                c = _level(c, sessions, settings, min_trades, min_trade_days)
            done.append(c)
        studies.append(
            SpecStudy(
                study.spec,
                study.bars,
                study.sessions,
                study.after_written,
                study.stages,
                study.why,
                tuple(done),
            )
        )
    return ConfigurationStudy(
        tuple(studies),
        tuple(sorted(every_day)),
        sum(1 for c in tested if c.p_value is not None),
        {v: next(iter(m.values())).costs for v, m in variants.items()},
        {v: next(iter(m.values())).stop_ticks for v, m in variants.items()},
    )


def _head(cell: PolicyCell) -> tuple[Spec, str, str, str, bool, int, Taken, tuple[Trade, ...], Sheet]:
    return (
        cell.spec,
        cell.policy,
        cell.horizon,
        cell.variant,
        cell.judged,
        cell.raw,
        cell.taken,
        cell.trades,
        cell.sheet,
    )


def written_policy(spec: Spec) -> str:
    """The policy of the spec as written: both sides when it has both blocks."""
    sides = {b.direction for b in spec.blocks}
    if len(sides) == 2:
        return BOTH
    return BUY if Direction.LONG in sides else SELL


def written_trades(study: ConfigurationStudy) -> list[Trade]:
    """The positions of every spec as written, at the first horizon it judges (base): those L7 splits into
    blocked and not blocked."""
    return [
        t
        for s in study.studies
        if s.spec.horizons
        for c in s.cells
        if c.variant == BASE and c.policy == written_policy(s.spec) and c.horizon == s.spec.horizons[0]
        for t in c.trades
    ]


# ---------------------------------------------------------------------------------------- L6 regimes
@dataclass(frozen=True, slots=True)
class Spread:
    dimension: str
    value: str
    bars: int
    sessions: int
    share: float
    """Of the bars where the dimension is known."""
    drift: tuple[int, ...]
    """Bars in each drift regime (BAISSIER, LATERAL, HAUSSIER, unknown); empty for the drift itself."""


@dataclass(frozen=True, slots=True)
class Persistence:
    dimension: str
    known: int
    unknown: int
    changes: float
    """Changes of value per session, between consecutive known bars."""
    run: float
    """Mean length of a stretch of one value, bars."""


@dataclass(frozen=True, slots=True)
class RegimeCell:
    dimension: str
    value: str
    side: Direction
    horizon: str
    compared: Compared
    adjusted_p: float | None
    status: str


@dataclass(frozen=True, slots=True)
class RegimeAnalysis:
    dimensions: tuple[str, ...]
    absent: tuple[str, ...]
    """Declared dimensions never present in the rows."""
    bars: int
    sessions: tuple[date, ...]
    spreads: tuple[Spread, ...]
    persistence: tuple[Persistence, ...]
    cells: tuple[RegimeCell, ...]
    family: int


DRIFT_COLUMNS: Final = (*regime_study.REGIMES, UNKNOWN)


def _value(row: FusionRow, dimension: str, drift: Mapping[tuple[str, int], str]) -> str:
    if dimension == DRIFT:
        label = drift.get((row.facts.symbol, row.facts.bar_start_ns), regime_study.INDETERMINE)
        return UNKNOWN if label == regime_study.INDETERMINE else label
    value = conditions_of(row).get(dimension)
    return UNKNOWN if value is None or value in UNKNOWN_VALUES else value


def bar_net(
    row: FusionRow, horizon: str, side: Direction, costs: CostAssumption, stop: int | None
) -> float | None:
    cell = row.futures.get(horizon)
    if cell is None:
        return None
    result = outcome(cell, side, costs, stop)
    return None if result is None else float(result.net)


def bar_nets(
    rows: Sequence[FusionRow], horizons: Sequence[str], costs: CostAssumption, stop: int | None
) -> dict[tuple[Direction, str], list[float | None]]:
    """The net of one position at every row, per side and horizon (None: no complete result)."""
    return {
        (side, h): [bar_net(r, h, side, costs, stop) for r in rows]
        for side in (Direction.LONG, Direction.SHORT)
        for h in horizons
    }


def analyse_regimes(
    rows: Sequence[FusionRow],
    drift: Mapping[tuple[str, int], str],
    dimensions: Sequence[str],
    horizons: Sequence[str],
    costs: CostAssumption,
    stop: int | None,
    settings: TestSettings,
) -> RegimeAnalysis:
    """``rows``: the studied rows (``regular_rows``). ES alone in each regime value, against the bars of the
    same sessions where the dimension is known with another value: exploratory, never validated here."""
    present_dims = {d for r in rows for d, _ in r.facts.conditions}
    dims = [DRIFT, *[d for d in dimensions if d in present_dims and d != DRIFT]]
    absent = tuple(d for d in dimensions if d not in present_dims)
    values = {d: [_value(r, d, drift) for r in rows] for d in dims}
    days = tuple(sorted({r.facts.day for r in rows}))
    spreads: list[Spread] = []
    persistence: list[Persistence] = []
    for d in dims:
        known = [i for i, v in enumerate(values[d]) if v != UNKNOWN]
        for value, bars in sorted(Counter(values[d][i] for i in known).items()):
            idx = [i for i in known if values[d][i] == value]
            in_drift = Counter(values[DRIFT][i] for i in idx)
            spreads.append(
                Spread(
                    d,
                    value,
                    bars,
                    len({rows[i].facts.day for i in idx}),
                    bars / len(known),
                    () if d == DRIFT else tuple(in_drift[r] for r in DRIFT_COLUMNS),
                )
            )
        changes = runs = 0
        previous: dict[date, str] = {}
        for i in known:
            day, v = rows[i].facts.day, values[d][i]
            if previous.get(day) != v:
                runs += 1
                if day in previous:
                    changes += 1
            previous[day] = v
        persistence.append(
            Persistence(
                d,
                len(known),
                len(rows) - len(known),
                changes / len(previous) if previous else math.nan,
                len(known) / runs if runs else math.nan,
            )
        )
    nets = bar_nets(rows, horizons, costs, stop)
    cells: list[RegimeCell] = []
    for d in dims:
        for value in sorted({v for v in values[d] if v != UNKNOWN}):
            for side in (Direction.LONG, Direction.SHORT):
                for horizon in horizons:
                    inside: dict[date, list[float]] = defaultdict(list)
                    outside: dict[date, list[float]] = defaultdict(list)
                    for i, net in enumerate(nets[(side, horizon)]):
                        v = values[d][i]
                        if v == UNKNOWN or net is None:
                            continue
                        (inside if v == value else outside)[rows[i].facts.day].append(net)
                    seed = f"{settings.seed}|{FORMULA_ID}|L6|{d}|{value}|{side.value}|{horizon}"
                    compared = compare(inside, outside, settings.exploratory, settings.replicates, seed)
                    cells.append(RegimeCell(d, value, side, horizon, compared, None, ""))
    adjusted = adjust([c.compared.p_value for c in cells])
    done = tuple(
        RegimeCell(
            c.dimension,
            c.value,
            c.side,
            c.horizon,
            c.compared,
            a,
            correction_status(c.compared.p_value, a, settings.alpha),
        )
        for c, a in zip(cells, adjusted, strict=True)
    )
    return RegimeAnalysis(
        tuple(dims),
        absent,
        len(rows),
        days,
        tuple(spreads),
        tuple(persistence),
        done,
        sum(1 for c in cells if c.compared.p_value is not None),
    )


# -------------------------------------------------------------------------------- L7 contradictions
@dataclass(frozen=True, slots=True)
class Coverage:
    rule: Rule
    present: int
    absent: int
    unknown: int
    sessions_present: int
    against: tuple[int, int]
    """Contradictions of a reading pointing up (LONG), and down (SHORT)."""
    reasons: tuple[tuple[str, int], ...]
    """Most frequent reasons of NON_EVALUABLE."""
    absent_reasons: tuple[tuple[str, int], ...] = ()
    """Most frequent reasons of ABSENTE, as the engine writes them: an absence can be a lack of data (no
    options on the bar, a mapping not measured), never to be read as a condition checked and false."""


@dataclass(frozen=True, slots=True)
class RuleCell:
    rule: Rule
    against: Direction
    """The contradicted reading: LONG (up), SHORT (down); NONE for a rule without a direction."""
    side: Direction
    """The position measured: the contradicted direction for a rule with one."""
    horizon: str
    part: str
    absent: GroupStats
    """Bars where the rule is ABSENTE (known): the position's net."""
    present: GroupStats
    """Bars where the rule is PRESENTE (against this side, for a rule with a direction)."""
    compared: Compared | None
    """The claim of a rule with a direction: absent better than present for the contradicted side."""
    amplitude: tuple[float, float]
    """Mean absolute move (ticks), present then absent."""
    adjusted_p: float | None = None
    status: str = ""

    @property
    def difference(self) -> float:
        """Absent minus present: positive when the contradiction warned well."""
        if self.absent.mean is None or self.present.mean is None:
            return math.nan
        return self.absent.mean - self.present.mean


@dataclass(frozen=True, slots=True)
class BlockingCell:
    part: str
    compared: Compared
    """Positions not blocked (« present ») against blocked ones, per session."""
    by_verdict: tuple[tuple[str, int, float], ...]
    by_rule: tuple[tuple[str, int, float], ...]
    adjusted_p: float | None = None
    status: str = ""


@dataclass(frozen=True, slots=True)
class ContradictionStudy:
    bars: int
    sessions: tuple[date, ...]
    window_days: tuple[date, ...]
    coverage: tuple[Coverage, ...]
    cells: tuple[RuleCell, ...]
    blocking: tuple[BlockingCell, ...]
    family: int
    """Tests corrected together in each part, fixed in advance: every rule with a direction, contradicted
    side and horizon, and the blocking test (a missing p counts as 1)."""


def family_keys(horizons: Sequence[str]) -> list[tuple[str, str, str]]:
    return [
        (r.value, a.value, h)
        for r in DIRECTIONAL
        for a in (Direction.LONG, Direction.SHORT)
        for h in horizons
    ]


def _blocking(trades: Sequence[Trade], part: str, settings: TestSettings, minimums: Minimums) -> BlockingCell:
    free: dict[date, list[float]] = defaultdict(list)
    held: dict[date, list[float]] = defaultdict(list)
    verdicts: dict[str, list[float]] = defaultdict(list)
    rules: dict[str, list[float]] = defaultdict(list)
    for t in trades:
        (held if t.blocked else free)[t.day].append(t.net)
        verdicts[t.verdict].append(t.net)
        for rule in t.rules:
            rules[rule].append(t.net)
    seed = f"{settings.seed}|{FORMULA_ID}|L7|blocage|{part}"
    return BlockingCell(
        part,
        compare(free, held, minimums, settings.replicates, seed),
        tuple((v, len(x), _mean(x)) for v, x in sorted(verdicts.items())),
        tuple((r, len(x), _mean(x)) for r, x in sorted(rules.items())),
    )


def _status(p: float | None, adjusted: float | None, part: str, have: int, settings: TestSettings) -> str:
    if part == ARCHIVE:
        return correction_status(p, adjusted, settings.alpha)
    if part == LATER:
        return "décrite (après la fenêtre)"
    if have < settings.window:
        return f"{PENDING} ({have}/{settings.window} séances)"
    if p is None:
        return INSUFFICIENT
    return VALIDATED if adjusted is not None and adjusted <= settings.alpha else NOT_BETTER


def study_contradictions(
    rows: Sequence[FusionRow],
    rules: Rules,
    horizons: Sequence[str],
    costs: CostAssumption,
    stop: int | None,
    trades: Sequence[Trade],
    settings: TestSettings,
) -> ContradictionStudy:
    """``rows``: the studied rows (``regular_rows``); ``trades``: the positions of the specs (L5, base, the
    first horizon each judges) for the value of blocking."""
    days = tuple(sorted({r.facts.day for r in rows}))
    window_days = tuple(d for d in days if d > STUDY_DAY)[: settings.window]
    parts = [part_of(r.facts.day, window_days) for r in rows]
    checks = [{c.rule: c for c in market_checks(r.facts, rules)} for r in rows]
    coverage: list[Coverage] = []
    for rule in MARKET_RULES:
        statuses = [c[rule] for c in checks]
        hit_rows = [i for i, c in enumerate(statuses) if c.status is CheckStatus.PRESENTE]
        pointing = Counter(x.against for i in hit_rows for x in statuses[i].contradictions)
        unknown = Counter(c.reason for c in statuses if c.status is CheckStatus.NON_EVALUABLE)
        absences = Counter(c.reason for c in statuses if c.status is CheckStatus.ABSENTE)
        coverage.append(
            Coverage(
                rule,
                len(hit_rows),
                sum(absences.values()),
                sum(unknown.values()),
                len({rows[i].facts.day for i in hit_rows}),
                (pointing[Direction.LONG], pointing[Direction.SHORT]),
                tuple(unknown.most_common(3)),
                tuple(absences.most_common(3)),
            )
        )
    nets = bar_nets(rows, horizons, costs, stop)
    cells: list[RuleCell] = []
    for rule in MARKET_RULES:
        directional = rule in DIRECTIONAL
        for against in (Direction.LONG, Direction.SHORT) if directional else (Direction.NONE,):
            for side in (against,) if directional else (Direction.LONG, Direction.SHORT):
                for horizon in horizons:
                    groups: dict[str, tuple[dict[date, list[float]], dict[date, list[float]]]] = {
                        p: (defaultdict(list), defaultdict(list)) for p in PARTS
                    }
                    moves: dict[str, tuple[list[float], list[float]]] = {p: ([], []) for p in PARTS}
                    for i, net in enumerate(nets[(side, horizon)]):
                        check = checks[i][rule]
                        if net is None or check.status is CheckStatus.NON_EVALUABLE:
                            continue
                        hit = check.status is CheckStatus.PRESENTE
                        if (
                            hit
                            and directional
                            and not any(x.against is against for x in check.contradictions)
                        ):
                            continue
                        absent, present = groups[parts[i]]
                        (present if hit else absent)[rows[i].facts.day].append(net)
                        move = rows[i].futures[horizon].move_ticks
                        if move is not None:
                            moves[parts[i]][0 if hit else 1].append(abs(float(move)))
                    for part in PARTS:
                        absent, present = groups[part]
                        if not absent and not present:
                            continue
                        compared = None
                        if directional and part != LATER:
                            minimums = settings.protocol if part == WINDOW else settings.exploratory
                            seed = f"{settings.seed}|{FORMULA_ID}|L7|{rule.value}|{against.value}"
                            seed += f"|{horizon}|{part}"
                            # the claim: the contradicted side does better where the rule is absent
                            compared = compare(absent, present, minimums, settings.replicates, seed)
                        cells.append(
                            RuleCell(
                                rule,
                                against,
                                side,
                                horizon,
                                part,
                                _stats(absent),
                                _stats(present),
                                compared,
                                (_mean(moves[part][0]), _mean(moves[part][1])),
                            )
                        )
    by_part: dict[str, list[Trade]] = defaultdict(list)
    for t in trades:
        by_part[part_of(t.day, window_days)].append(t)
    blocking = {
        p: _blocking(by_part[p], p, settings, settings.protocol if p == WINDOW else settings.exploratory)
        for p in PARTS
        if by_part[p]
    }
    keys = family_keys(horizons)
    out_cells: list[RuleCell] = []
    out_blocking: list[BlockingCell] = []
    for part in PARTS:
        mine = [c for c in cells if c.part == part]
        block = blocking.get(part)
        adjusted: dict[tuple[str, str, str], float] = {}
        block_adjusted: float | None = None
        if part != LATER:
            p_of = {
                (c.rule.value, c.against.value, c.horizon): c.compared.p_value
                for c in mine
                if c.compared is not None
            }
            p_values = [p_of.get(k) for k in keys] + [None if block is None else block.compared.p_value]
            holm_p = holm([1.0 if p is None else p for p in p_values])
            adjusted = {k: a for k, a, p in zip(keys, holm_p, p_values, strict=False) if p is not None}
            if block is not None and block.compared.p_value is not None:
                block_adjusted = holm_p[-1]
        for c in mine:
            if c.compared is None:
                status = DESCRIBED if c.rule not in DIRECTIONAL else _status(None, None, part, 0, settings)
                out_cells.append(_rule_cell(c, None, status))
                continue
            a = adjusted.get((c.rule.value, c.against.value, c.horizon))
            out_cells.append(
                _rule_cell(c, a, _status(c.compared.p_value, a, part, len(window_days), settings))
            )
        if block is not None:
            status = _status(block.compared.p_value, block_adjusted, part, len(window_days), settings)
            out_blocking.append(
                BlockingCell(
                    block.part, block.compared, block.by_verdict, block.by_rule, block_adjusted, status
                )
            )
    return ContradictionStudy(
        len(rows), days, window_days, tuple(coverage), tuple(out_cells), tuple(out_blocking), len(keys) + 1
    )


def _rule_cell(c: RuleCell, adjusted: float | None, status: str) -> RuleCell:
    return RuleCell(
        c.rule,
        c.against,
        c.side,
        c.horizon,
        c.part,
        c.absent,
        c.present,
        c.compared,
        c.amplitude,
        adjusted,
        status,
    )
