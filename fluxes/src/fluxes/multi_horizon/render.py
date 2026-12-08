"""French rendering of the future results: one JSON record per observation and horizon, a Markdown
synthesis per group of observations and per horizon, and the console lines.

These outputs describe the user's market data: personal use only, never to be published. The synthesis
is a description of the sample, never a validation.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Callable, Mapping, Sequence
from decimal import Decimal
from typing import Any, Final

from fluxes.contracts.events import NOT_VALIDATED
from fluxes.core.enums import QualityStatus
from fluxes.core.instruments import InstrumentSpec
from fluxes.core.time import NS_PER_S, format_ns_iso
from fluxes.multi_horizon.outcomes import (
    ALL,
    FORMULA_ID,
    REFERENCE,
    CostAssumption,
    GroupKey,
    Horizon,
    Outcome,
    OutcomeStatus,
    OutcomeSummary,
)
from fluxes.validation.metrics import TradeStats, describe, trade_stats

Label = Callable[[int], str]

WARNING: Final = (
    "Description de l'échantillon (in-sample), PAS une validation : aucune de ces moyennes n'est un "
    "avantage démontré. Une configuration n'est retenue qu'après des tests hors échantillon, sur plusieurs "
    "semaines (phase 6). Les observations qui se chevauchent dans le temps (une barre sur deux horizons "
    "longs, par exemple) ne sont pas indépendantes : l'erreur type est alors optimiste."
)

_SOURCES: Final[Mapping[str, str]] = {
    REFERENCE: "toutes les barres de la séance (référence)",
    "orderflow": "order flow",
    "structure": "structure",
    "volatilite": "volatilité",
}
SPLIT_WARNING: Final = (
    "Découpage par condition (période de la journée, régimes) : plus on découpe, plus les groupes sont "
    "petits et plus certains paraissent bons par hasard (comparaisons multiples). Un écart entre deux "
    "régimes n'est qu'une piste à vérifier hors échantillon, jamais une règle."
)


def _points(spec: InstrumentSpec, ticks: int | None) -> float | None:
    if ticks is None:
        return None
    assert spec.tick_size is not None  # noqa: S101 - futures only
    return round(ticks * float(spec.tick_size), 6)


def _iso(ns: int | None) -> str | None:
    return None if ns is None else format_ns_iso(ns)


def _money(value: Decimal | None) -> str | None:
    return None if value is None else str(value)


def costs_json(costs: CostAssumption) -> dict[str, Any]:
    return {
        "instrument": costs.instrument,
        "modele": costs.model_id,
        "commission_aller_retour_usd": str(costs.commission_usd),
        "glissement_ticks_par_cote": str(costs.slippage_ticks),
        "valeur_du_tick_usd": str(costs.tick_value_usd),
        "ordre": costs.order_type,
        "reaction_s": costs.reaction_ns / NS_PER_S,
        "contrats": 1,
    }


def outcome_to_dict(outcome: Outcome, spec: InstrumentSpec, label: Label) -> dict[str, Any]:
    obs = outcome.observation
    return {
        "type": "resultat",
        "formule": FORMULA_ID,
        "validation": NOT_VALIDATED,
        "observation": obs.observation_id,
        "source": obs.source,
        "genre": obs.kind,
        "sens": obs.sens,
        "symbole": obs.symbol,
        "qualite_observation": obs.quality,
        "connue_utc": format_ns_iso(obs.known_ns),
        "connue_locale": label(obs.known_ns),
        "famille": outcome.horizon.family,
        "famille_libelle": outcome.horizon.label,
        "horizon": outcome.horizon.name,
        "horizon_s": outcome.horizon.seconds,
        "statut": outcome.status.value,
        "raison": outcome.reason,
        "entree_utc": _iso(outcome.entry_ns),
        "prix_entree": _points(spec, outcome.entry_ticks),
        "sortie_utc": _iso(outcome.exit_ns),
        "prix_sortie": _points(spec, outcome.exit_ticks),
        "mouvement_ticks": outcome.move_ticks,
        "plus_haut_ticks": outcome.up_ticks,
        "plus_bas_ticks": outcome.down_ticks,
        "net_achat_usd": _money(outcome.net_buy_usd),
        "net_vente_usd": _money(outcome.net_sell_usd),
        "couts": costs_json(outcome.costs),
        "contexte": dict(obs.context),
    }


def group_label(group: GroupKey, *, instrument: bool = False) -> str:
    """``instrument``: name it, when the synthesis holds several."""
    root, source, kind, sens, quality = group
    prefix = f"{root} · " if instrument else ""
    if source == REFERENCE:
        return prefix + _SOURCES[REFERENCE]
    text = f"{prefix}{_SOURCES.get(source, source)} : {kind.replace('_', ' ').lower()}"
    if sens:
        text += f" ({sens.lower()})"
    if quality == QualityStatus.DEGRADED.value:
        text += ", sur données dégradées"
    elif quality and quality != QualityStatus.OK.value:
        text += f", qualité {quality}"
    return text


def _signed(value: float | None, digits: int = 2) -> str:
    return "-" if value is None else f"{value:+.{digits}f}"


def _share(value: float | None) -> str:
    return "-" if value is None else f"{100 * value:.0f} %"


def _usd(value: Decimal | None) -> str:
    return "-" if value is None else f"{value:+.2f} $"


def _side(stats: TradeStats) -> str:
    """Net result of taking that side every time: expectancy (win rate ; average gain / average loss ;
    profit factor)."""
    if not stats.n:
        return "-"
    gain = "-" if stats.avg_win is None else f"{stats.avg_win:+.2f}"
    loss = "-" if stats.avg_loss is None else f"{stats.avg_loss:+.2f}"
    factor = "sans perte" if stats.profit_factor is None else f"{stats.profit_factor:.2f}"
    return f"{_usd(stats.expectancy)} ({_share(stats.win_rate)} ; {gain} / {loss} ; {factor})"


def _cell_row(summary: OutcomeSummary, group: GroupKey, horizon: Horizon) -> str | None:
    cell = summary.cell(group, horizon)
    if cell is None:
        return None
    moves = describe(cell.moves)
    ups, downs = describe(cell.ups), describe(cell.downs)
    buy, sell = trade_stats(cell.net_buy), trade_stats(cell.net_sell)
    if moves.n:
        error = "" if moves.std_error is None else f" ± {moves.std_error:.2f}"
        move = f"{_signed(moves.mean)}{error}"
        median = _signed(moves.median, 1)
        split = f"{_share(moves.positive_share)} / {_share(moves.negative_share)}"
        reach = (
            f"{ups.mean:.1f} / {downs.mean:.1f}" if ups.mean is not None and downs.mean is not None else "-"
        )
    else:
        move = median = split = reach = "-"
    label = group_label(group, instrument=len(summary.costs) > 1)
    return (
        f"| {label} | {moves.n} / {cell.total} | {move} | {median} | {split} | {_side(buy)} | "
        f"{_side(sell)} | {reach} |"
    )


def summary_markdown(summary: OutcomeSummary, title: str, observed: str, notes: Sequence[str] = ()) -> str:
    """``notes``: paragraphs added after the line on the observations."""
    lines = [
        f"# Résultats futurs par horizon : {title}",
        "",
        f"**{WARNING}**",
        "",
        "Méthode : `docs/formulas/resultats_futurs_v1.md`. Un contrat ; entrée à la première transaction "
        "après le temps de réaction, à partir du moment où l'information est connue (fin de la barre et "
        "son délai de grâce) ; sortie à la dernière transaction avant la fin de l'horizon, jamais après la "
        "fin de la séance régulière. Mouvement en ticks du point de vue d'un achat (sortie - entrée). "
        "Achat et vente : résultat net d'un contrat pris à chaque observation dans ce sens, après coûts ; "
        "entre parenthèses, la part des positions gagnantes, le gain moyen et la perte moyenne en dollars, "
        "puis le profit factor (gains / pertes ; « sans perte » : non défini). Plus haut et plus bas : "
        "excursions maximales depuis l'entrée (pour un achat, favorable puis défavorable ; l'inverse pour "
        "une vente).",
        "",
    ]
    for root, c in sorted(summary.costs.items()):
        lines.append(
            f"- {root} : modèle de coûts `{c.model_id}`, commission {c.commission_usd} $ aller-retour, "
            f"glissement {c.slippage_ticks} tick(s) par côté (ordre {c.order_type}), tick à "
            f"{c.tick_value_usd} $, réaction {c.reaction_ns / NS_PER_S:g} s."
        )
    lines += ["", observed, ""]
    for note in notes:
        lines += [note, ""]
    if summary.reasons:
        lines.append("Résultats non calculés, par raison :")
        lines += [f"- {reason} : {count}" for reason, count in sorted(summary.reasons.items())]
        lines.append("")
    for horizon in summary.horizons:
        lines += [
            f"## {horizon.name} (famille {horizon.family}, {horizon.label})",
            "",
            "| Observations | complets / total | mouvement moyen (ticks) ± erreur type | médiane | hausse / "
            "baisse | achat : net moyen (part gagnante ; gain / perte moyens ; profit factor) | vente : net "
            "moyen (part gagnante ; gain / perte moyens ; profit factor) | plus haut / plus bas moyens "
            "atteints (ticks) |",
            "|---|---|---|---|---|---|---|---|",
        ]
        lines += [row for g in summary.groups if (row := _cell_row(summary, g, horizon)) is not None]
        lines.append("")
    return "\n".join(lines)


def summary_lines(summary: OutcomeSummary, observations: Mapping[str, int]) -> list[str]:
    complete = sum(
        cell.statuses.get(OutcomeStatus.COMPLET, 0)
        for group in summary.groups
        for horizon in summary.horizons
        if (cell := summary.cell(group, horizon)) is not None
    )
    total = sum(
        cell.total
        for group in summary.groups
        for horizon in summary.horizons
        if (cell := summary.cell(group, horizon)) is not None
    )
    sources = " ; ".join(f"{_SOURCES.get(k, k)} : {n}" for k, n in sorted(observations.items()))
    names = ", ".join(h.name for h in summary.horizons)
    out = [
        f"--- Résultats futurs par horizon ({FORMULA_ID}) : description de l'échantillon, PAS une "
        "validation ---",
        f"Observations : {sum(observations.values())} ({sources}) ; horizons : {names}",
        f"Résultats complets : {complete} sur {total}",
    ]
    if summary.reasons:
        out.append(
            "Non calculés : "
            + " ; ".join(f"{reason} : {count}" for reason, count in sorted(summary.reasons.items()))
        )
    return out


# ---------------------------------------------------------------------------------- split by condition
SPLIT_COLUMNS: Final = (
    "instrument",
    "source",
    "genre",
    "sens",
    "qualite",
    "famille",
    "horizon",
    "dimension",
    "valeur",
    "complets",
    "total",
    "mouvement_moyen_ticks",
    "erreur_type_ticks",
    "mediane_ticks",
    "part_hausse",
    "part_baisse",
    "achat_net_moyen_usd",
    "achat_part_gagnante",
    "achat_gain_moyen_usd",
    "achat_perte_moyenne_usd",
    "achat_profit_factor",
    "vente_net_moyen_usd",
    "vente_part_gagnante",
    "vente_gain_moyen_usd",
    "vente_perte_moyenne_usd",
    "vente_profit_factor",
    "plus_haut_moyen_ticks",
    "plus_bas_moyen_ticks",
)
"""One row per group of observations, horizon and condition; ``toutes`` / ``toutes``: the whole group."""


def _fr(value: float | Decimal | None, digits: int) -> str:
    """Decimal comma, for a French spreadsheet; empty when there is no value."""
    return "" if value is None else f"{value:.{digits}f}".replace(".", ",")


def _split_row(
    group: GroupKey, horizon: Horizon, dimension: str, value: str, summary: OutcomeSummary
) -> list[str] | None:
    cell = (
        summary.cell(group, horizon)
        if dimension == ALL
        else summary.split_cell(group, horizon, dimension, value)
    )
    if cell is None:
        return None
    moves, ups, downs = describe(cell.moves), describe(cell.ups), describe(cell.downs)
    row = [*group, horizon.family, horizon.name, dimension, value, str(moves.n), str(cell.total)]
    row += [
        _fr(moves.mean, 3),
        _fr(moves.std_error, 3),
        _fr(moves.median, 1),
        _fr(moves.positive_share, 4),
        _fr(moves.negative_share, 4),
    ]
    for side in (trade_stats(cell.net_buy), trade_stats(cell.net_sell)):
        row += [
            _fr(side.expectancy, 2),
            _fr(side.win_rate, 4),
            _fr(side.avg_win, 2),
            _fr(side.avg_loss, 2),
            _fr(side.profit_factor, 3),
        ]
    row += [_fr(ups.mean, 2), _fr(downs.mean, 2)]
    return row


def split_csv(summary: OutcomeSummary) -> str:
    """The results of every group and horizon, whole then split by each condition of the observations'
    context: ``;`` separated, decimal comma (open it with a spreadsheet; write it with a byte order mark)."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    writer.writerow(SPLIT_COLUMNS)
    for group in summary.groups:
        for horizon in summary.horizons:
            for dimension, value in ((ALL, ALL), *summary.conditions):
                row = _split_row(group, horizon, dimension, value, summary)
                if row is not None:
                    writer.writerow(row)
    return buffer.getvalue()
