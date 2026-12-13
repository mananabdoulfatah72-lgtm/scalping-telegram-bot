"""Diagnostic of the same-hour placebo of the event studies (docs/formulas/etudes_evenements_v1.md, 9).

On six real sessions the data fell below every permutation of that placebo (fewer hypotheses above their
95th centile than any of the 720 arrangements). Pure chance does that about once in 720 when the sessions
are interchangeable, so something makes the placebo stricter than the data. The first suspect is the
coverage: a permutation gives a bar the result of the bar at the same second of another session, and when
that session has no bar there the bar is lost, so the arrangements rest on fewer bars than the data.

This module measures it without changing the placebo (``event_stats``, unchanged, is run as it is):

* the bars of every session, and the share of its bars at hours that every session has;
* for every permutation, the share of the bars that keep a result;
* the same placebo three times: on all the bars (the run of phase 3), on the hours present in every
  session only (no permutation can then lose a bar), and on those hours without the least covered session;
* per horizon, the share of the hypotheses at p <= 5 % (about 5 % expected from chance alone, less when
  the draws tie).

If the deficit disappears once every session has every hour, the coverage made the placebo too strict;
if it stays, the cause is elsewhere and is said so. Read only: nothing is validated or frozen.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date
from typing import Final

import numpy as np
from numpy.typing import NDArray

from fluxes.discovery import event_stats
from fluxes.discovery.dataset import Observations
from fluxes.discovery.event_stats import EventSettings, NullFamily
from fluxes.discovery.flow_render import _csv, _fr, _p, _pct

FORMULA_ID: Final = "diagnostic_heure_v1"
SHIFT_DRAWS: Final = 999
"""The shift placebo is run only because the same-hour placebo tests what it can test: the fewest draws
it accepts, its results are not used here."""

ALL: Final = "toutes les barres (comme la phase 3)"
COMMON: Final = "heures présentes dans toutes les séances"
WITHOUT: Final = "heures communes, sans la séance la moins couverte"


@dataclass(frozen=True, slots=True)
class Coverage:
    day: date
    bars: int
    common: int
    """Its bars at a second of the day that every session has."""


@dataclass(frozen=True, slots=True)
class HorizonShare:
    horizon: str
    tested: int
    low: int
    """Hypotheses of the same-hour family at p <= 5 % (before correction)."""


@dataclass(frozen=True, slots=True)
class Variant:
    name: str
    days: tuple[date, ...]
    bars: int
    family: NullFamily | None
    horizons: tuple[HorizonShare, ...]
    note: str
    """Why the placebo could not run on these bars (empty when it ran)."""


@dataclass(frozen=True, slots=True)
class HourCheck:
    coverage: tuple[Coverage, ...]
    kept: NDArray[np.float64]
    """Per permutation of the sessions: the share of the bars that keep a result."""
    exact: bool
    variants: tuple[Variant, ...]


def subset(obs: Observations, keep: NDArray[np.bool_]) -> Observations:
    """The observations of the rows in ``keep`` (sessions left without a row are dropped)."""
    index = np.flatnonzero(keep)
    old_days = obs.day_of_row[index]
    present = sorted(set(old_days.tolist()))
    remap = np.full(len(obs.days), -1, dtype=np.int64)
    remap[present] = np.arange(len(present), dtype=np.int64)
    return replace(
        obs,
        rows=tuple(obs.rows[i] for i in index.tolist()),
        days=tuple(obs.days[d] for d in present),
        day_of_row=remap[old_days],
        true=obs.true[index],
        known=obs.known[index],
        eligible=obs.eligible[index],
        net=obs.net[index],
        move=obs.move[index],
        favourable=obs.favourable[index],
        adverse=obs.adverse[index],
    )


def common_rows(obs: Observations, slots: NDArray[np.int64], days: Sequence[int]) -> NDArray[np.bool_]:
    """Rows of ``days`` at a second of the day that every one of ``days`` has."""
    wanted = set(days)
    shared: set[int] | None = None
    for d in wanted:
        seconds = set(slots[obs.day_of_row == d].tolist())
        shared = seconds if shared is None else shared & seconds
    if not shared:
        return np.zeros(len(obs.rows), dtype=bool)
    in_days = np.isin(obs.day_of_row, list(wanted))
    out: NDArray[np.bool_] = in_days & np.isin(slots, sorted(shared))
    return out


def kept_shares(
    obs: Observations, slots: NDArray[np.int64], settings: EventSettings
) -> tuple[NDArray[np.float64], bool]:
    """Per permutation (the ones the placebo draws): the share of the bars that keep a result."""
    table, column = event_stats.swap_table(obs, slots)
    perms, exact = event_stats.permutations(len(obs.days), settings)
    n = len(obs.rows)
    if not n:
        return np.zeros(0), exact
    out = np.array([float((table[p[obs.day_of_row], column] != n).mean()) for p in perms], dtype=np.float64)
    return out, exact


def _variant(name: str, obs: Observations, settings: EventSettings) -> Variant:
    days = obs.days
    if len(days) < event_stats.MIN_SESSIONS or not obs.rows:
        return Variant(name, days, len(obs.rows), None, (), "moins de deux séances sur ces barres")
    result = event_stats.run(obs, replace(settings, draws=SHIFT_DRAWS))
    if result.swap is None:
        return Variant(name, days, len(obs.rows), None, (), result.swap_note or "placebo impossible")
    shares = []
    for h, horizon in enumerate(obs.horizons):
        p = [x.hour_p for x in result.hypotheses if x.horizon == h and math.isfinite(x.hour_p)]
        shares.append(HorizonShare(horizon, len(p), sum(1 for v in p if v <= event_stats.LEVEL)))
    return Variant(name, days, len(obs.rows), result.swap, tuple(shares), "")


def run(obs: Observations, settings: EventSettings) -> HourCheck:
    """The diagnostic on the observations of the event studies (same horizons, same literals)."""
    slots = event_stats.time_slots(obs, settings.timezone)
    everyone = list(range(len(obs.days)))
    common = common_rows(obs, slots, everyone)
    coverage = tuple(
        Coverage(
            day,
            int((obs.day_of_row == d).sum()),
            int((common & (obs.day_of_row == d)).sum()),
        )
        for d, day in enumerate(obs.days)
    )
    kept, exact = kept_shares(obs, slots, settings)
    variants = [_variant(ALL, obs, settings), _variant(COMMON, subset(obs, common), settings)]
    if len(obs.days) > event_stats.MIN_SESSIONS:
        least = min(everyone, key=lambda d: (coverage[d].bars, d))
        others = [d for d in everyone if d != least]
        name = f"{WITHOUT} ({obs.days[least].isoformat()})"
        variants.append(_variant(name, subset(obs, common_rows(obs, slots, others)), settings))
    return HourCheck(coverage, kept, exact, tuple(variants))


# ------------------------------------------------------------------------------------------- reading
def deficit(family: NullFamily) -> tuple[float, float, float]:
    """Hypotheses above their 95th centile: the data, the median and the 5th centile of chance."""
    if not family.hits.size:
        return float(family.observed_hits), math.nan, math.nan
    return (
        float(family.observed_hits),
        float(np.median(family.hits)),
        float(np.quantile(family.hits, event_stats.LEVEL)),
    )


def calm(family: NullFamily) -> bool:
    """The data among the 5 % calmest arrangements of the placebo (fewer hypotheses above their 95th centile
    than at least 95 % of the draws): what chance alone does once in twenty."""
    return family.global_p >= 1 - event_stats.LEVEL


def verdict(check: HourCheck) -> str:
    """What the runs say, in one sentence (the reading is rule-based, written before any data)."""
    whole = check.variants[0] if check.variants else None
    if whole is None or whole.family is None:
        return (
            "Diagnostic impossible : le placebo à heure identique n'a pas pu tourner sur toutes les barres."
        )
    if not calm(whole.family):
        return (
            "Rien d'anormal : sur toutes les barres, les données ne sont pas parmi les 5 % d'arrangements "
            "les "
            "plus calmes ; le placebo à heure identique se lit tel quel."
        )
    common = check.variants[1] if len(check.variants) > 1 else None
    if common is None or common.family is None:
        return (
            "Les données sont parmi les arrangements les plus calmes, et les heures communes à toutes les "
            "séances ne suffisent pas pour refaire le placebo : la couverture ne peut pas être isolée."
        )
    if not calm(common.family):
        return (
            "Le déficit disparaît quand toutes les séances ont toutes les heures : la couverture inégale "
            "rendait "
            "le placebo trop strict ; lisez-le sur les heures communes."
        )
    return (
        "Le déficit reste sur les heures communes : la couverture ne l'explique pas ; la cause est dans les "
        "données (structure des séances) et ce placebo reste trop strict pour trancher sur ces séances."
    )


# ------------------------------------------------------------------------------------------- report
def _family_cells(variant: Variant) -> list[str]:
    family = variant.family
    if family is None:
        return [variant.note, "-", "-", "-", "-", "-"]
    data, median, low = deficit(family)
    return [
        f"{family.draws}{' (toutes)' if family.exact else ''}",
        str(family.tested),
        f"{data:.0f} / {_fr(median, 0)} / {_fr(low, 0)}",
        _p(family.global_p),
        str(family.fdr_retained),
        str(family.family_retained),
    ]


def report_lines(check: HourCheck, header: Sequence[str], command: str) -> list[str]:
    """Report 4 bis: the diagnostic of the same-hour placebo."""
    kept = check.kept
    lines = [
        "# Rapport 4 bis : diagnostic du placebo à heure identique",
        "",
        "**EXPLORATOIRE - NON VALIDÉ.** Ce diagnostic ne change ni le placebo ni les résultats des rapports "
        "3 "
        "et 4 : il relance le même placebo, avec la même règle, sur d'autres jeux de barres.",
        "",
        *header,
        "",
        "## 1. Couverture des séances",
        "",
        "| Séance | Barres | Barres aux heures présentes dans toutes les séances |",
        "|---|---|---|",
    ]
    lines += [
        f"| {c.day.isoformat()} | {c.bars} | {c.common} ({_pct(c.common / c.bars if c.bars else math.nan)}) |"
        for c in check.coverage
    ]
    lines.append("")
    if kept.size:
        lines.append(
            f"Barres qui gardent un résultat dans une permutation ({kept.size} permutations"
            f"{', toutes' if check.exact else ''}) : moyenne {_pct(float(kept.mean()))}, de "
            f"{_pct(float(kept.min()))} à {_pct(float(kept.max()))}. Les données, elles, gardent toutes "
            "leurs "
            "barres : une permutation repose donc sur moins de barres, ses écarts sont plus dispersés."
        )
        lines.append("")
    lines += [
        "## 2. Le même placebo sur trois jeux de barres",
        "",
        "Dépassements : hypothèses au-dessus du 95e centile de leur placebo, données / médiane du hasard / "
        "5e "
        "centile du hasard. p global : part des tirages avec au moins autant de dépassements que les données "
        "(proche de 1 : les données sont parmi les arrangements les plus calmes).",
        "",
        "| Barres | Séances | Nombre | Tirages | Famille | Dépassements | p global | FDR | Ensemble |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for v in check.variants:
        lines.append(f"| {v.name} | {len(v.days)} | {v.bars} | " + " | ".join(_family_cells(v)) + " |")
    lines += ["", "## 3. Par horizon : hypothèses à p <= 5 % au placebo à heure identique", ""]
    lines += ["Le hasard seul en donne environ 5 % (moins quand les tirages sont à égalité).", ""]
    names = [v.name for v in check.variants if v.horizons]
    if names:
        lines += ["| Horizon | " + " | ".join(names) + " |", "|---" * (len(names) + 1) + "|"]
        horizons = [s.horizon for s in next(v for v in check.variants if v.horizons).horizons]
        for i, horizon in enumerate(horizons):
            cells = []
            for v in check.variants:
                if not v.horizons:
                    continue
                share = v.horizons[i]
                rate = share.low / share.tested if share.tested else math.nan
                cells.append(f"{share.low} / {share.tested} ({_pct(rate)})")
            lines.append(f"| {horizon} | " + " | ".join(cells) + " |")
        lines.append("")
    lines += [
        "## 4. Lecture",
        "",
        verdict(check),
        "",
        "Règle de lecture, fixée avant les données : données parmi les 5 % d'arrangements les plus calmes "
        "(p global >= 0,95) sur toutes les barres mais plus sur les heures communes : la couverture explique "
        "le "
        "déficit ; toujours parmi les plus calmes sur les heures communes : elle ne l'explique pas.",
        "",
        "## 5. Reproduire",
        "",
        f"`{command}` (graine et permutations identiques : mêmes nombres).",
        "",
    ]
    return lines


def csv_text(check: HourCheck) -> str:
    rows: list[list[object]] = []
    for v in check.variants:
        family = v.family
        data, median, low = deficit(family) if family is not None else (math.nan, math.nan, math.nan)
        for share in v.horizons or (HorizonShare("", 0, 0),):
            rows.append(
                [
                    v.name,
                    len(v.days),
                    v.bars,
                    family.draws if family else "",
                    family.tested if family else "",
                    data,
                    median,
                    low,
                    family.global_p if family else math.nan,
                    family.fdr_retained if family else "",
                    family.family_retained if family else "",
                    share.horizon,
                    share.tested,
                    share.low,
                    v.note,
                ]
            )
    header = [
        "barres",
        "seances",
        "nombre_barres",
        "tirages",
        "famille",
        "depassements_donnees",
        "depassements_hasard_mediane",
        "depassements_hasard_5e_centile",
        "p_global",
        "retenues_fdr",
        "retenues_ensemble",
        "horizon",
        "hypotheses_horizon",
        "p_inf_5pct_horizon",
        "note",
    ]
    return _csv(header, rows)


def console_lines(check: HourCheck) -> list[str]:
    out = []
    for c in check.coverage:
        out.append(f"  {c.day.isoformat()} : {c.bars} barres, dont {c.common} aux heures communes à toutes")
    if check.kept.size:
        out.append(
            f"  Barres gardées par permutation : moyenne {_pct(float(check.kept.mean()))} "
            f"(de {_pct(float(check.kept.min()))} à {_pct(float(check.kept.max()))})"
        )
    for v in check.variants:
        if v.family is None:
            out.append(f"  {v.name} : {v.note}")
            continue
        data, median, _ = deficit(v.family)
        out.append(
            f"  {v.name} : {len(v.days)} séances, {v.bars} barres, dépassements {data:.0f} contre "
            f"{_fr(median, 0)} au hasard, p global {_p(v.family.global_p)}, FDR {v.family.fdr_retained}, "
            f"ensemble {v.family.family_retained}"
        )
    out.append("  " + verdict(check))
    return out
