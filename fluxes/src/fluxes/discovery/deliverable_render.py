"""Reports of the deliverables 5, 6 and 7 (docs/formulas/livrables_v1.md): Markdown, CSV and console lines.
Every number is written as measured; nothing is rounded into a verdict."""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Sequence
from datetime import UTC, date, datetime
from typing import Final
from zoneinfo import ZoneInfo

from fluxes.configurations.engine import STAGE_FR, Stage
from fluxes.configurations.render import spec_lines
from fluxes.contradictions.engine import RULE_FR, Rule
from fluxes.core.enums import Direction
from fluxes.discovery import deliverables as dl
from fluxes.discovery import regime_study
from fluxes.discovery.flow_render import _csv, _fr, _p, _pct
from fluxes.discovery.interactions import EXPLORATORY, PROMISING
from fluxes.validation.confluences import GroupStats

STAMP: Final = (
    "**EXPLORATOIRE, NON VALIDÉ.** Les niveaux 1 et 2 sont des pistes, jamais une preuve de rentabilité. "
    "Rien "
    "ici ne modifie une confluence gelée, son registre, son empreinte, une fiche de configuration, le moteur "
    "de contradictions ou un jugement. Aucun ordre n'est passé : l'exécution reste manuelle."
)
PRIVATE_NOTE: Final = (
    "Usage personnel : ces rapports dérivent de vos données FederGEX et Rithmic ; ne pas les publier ni les "
    "redistribuer."
)
SIDE: Final = {Direction.LONG: "ACHAT", Direction.SHORT: "VENTE", Direction.NONE: "-"}
READING: Final = {Direction.LONG: "haussière", Direction.SHORT: "baissière", Direction.NONE: "sans sens"}


def _usd(value: float | None) -> str:
    return "-" if value is None or not math.isfinite(value) else f"{value:+.2f} $".replace(".", ",")


def _pf(value: float) -> str:
    return "∞" if value == math.inf else _fr(value)


def _dd(sheet: dl.Sheet) -> str:
    if not sheet.n:
        return "-"
    return _usd(-sheet.max_drawdown) if sheet.max_drawdown > 0 else "0,00 $"


def _opt_p(value: float | None) -> str:
    return "-" if value is None else _p(value)


def _group(stats: GroupStats) -> str:
    return f"{stats.n} ({stats.days}) ; {_usd(stats.mean)}"


def _ny(ns: int, tz: str) -> str:
    return datetime.fromtimestamp(ns / 1e9, tz=UTC).astimezone(ZoneInfo(tz)).strftime("%H:%M:%S")


# ---------------------------------------------------------------------------------------------- L5
def _cell_p(cell: dl.PolicyCell) -> str:
    if cell.p_net is None or cell.p_excess is None:
        return "-"
    return (
        f"net {_p(cell.p_net[0])} / {_p(cell.p_net[1])} ; réf. {_p(cell.p_excess[0])} / "
        f"{_p(cell.p_excess[1])}"
    )


SUMMARY_HEADER: Final = (
    "| Fiche | Politique | Horizon jugé | Occurrences | Positions | Séances | Net/position MES | Total MES | "
    "Net/position ES | Gagnantes | PF | DD max MES | Écart réf. | p brut | p Holm | Niveau |",
    "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
)


def _summary_row(cell: dl.PolicyCell) -> str:
    s = cell.sheet
    return (
        f"| {cell.spec.name} | {cell.policy} | {cell.horizon} | {cell.raw} | {s.n} | {s.sessions} | "
        f"{_usd(s.mean)} | {_usd(s.total) if s.n else '-'} | {_usd(s.mean_es)} | {_pct(s.win_rate)} | "
        f"{_pf(s.profit_factor)} | {_dd(s)} | {_usd(s.excess)} | "
        f"{_opt_p(cell.p_value)} | {_opt_p(cell.adjusted_p)} | {cell.level} |"
    )


FULL_HEADER: Final = (
    "| Politique | Horizon | Occ. | Positions | Ignorées (position ouverte) | Après la clôture | Séances | "
    "Net MES | Total MES | Net ES | Total ES | Gagnantes | PF | DD max | Pire série | Stops | MFE / MAE "
    "(ticks) | Écart réf. | Non bloquées / bloquées (net) |",
    "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
)


def _full_row(cell: dl.PolicyCell) -> str:
    s = cell.sheet
    split = (
        f"{s.not_blocked[0]} ({_usd(s.not_blocked[1])}) / {s.blocked[0]} ({_usd(s.blocked[1])})"
        if s.n
        else "-"
    )
    mark = " (jugé)" if cell.judged else ""
    return (
        f"| {cell.policy} | {cell.horizon}{mark} | {cell.raw} | {s.n} | {cell.taken.busy} | "
        f"{cell.taken.after_close} | {s.sessions} | {_usd(s.mean)} | {_usd(s.total) if s.n else '-'} | "
        f"{_usd(s.mean_es)} | "
        f"{_usd(s.total_es) if s.n else '-'} | {_pct(s.win_rate)} | {_pf(s.profit_factor)} | "
        f"{_dd(s)} | {s.losing_streak} | {s.stops} | "
        f"{_fr(s.favourable, 1)} / {_fr(s.adverse, 1)} | {_usd(s.excess)} | {split} |"
    )


def _distribution(cells: Sequence[dl.PolicyCell]) -> list[str]:
    lines = [
        "| Politique | Horizon | min | P10 | P25 | médiane | P75 | P90 | max | gain moyen | perte moyenne |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for c in cells:
        q = " | ".join(_usd(x) for x in c.sheet.quantiles)
        lines.append(
            f"| {c.policy} | {c.horizon} | {q} | {_usd(c.sheet.mean_gain)} | {_usd(c.sheet.mean_loss)} |"
        )
    return lines


def _by_session(cells: Sequence[dl.PolicyCell], days: Sequence[date]) -> list[str]:
    head = "| Politique | Horizon | " + " | ".join(d.isoformat() for d in days) + " |"
    lines = [head, "|---|---|" + "---:|" * len(days)]
    for c in cells:
        found = {d: (n, total, wins) for d, n, total, wins in c.sheet.by_session}
        parts = []
        for d in days:
            got = found.get(d)
            parts.append("-" if got is None else f"{got[0]} / {_usd(got[1])}")
        lines.append(f"| {c.policy} | {c.horizon} | " + " | ".join(parts) + " |")
    return lines


def _by_regime(cells: Sequence[dl.PolicyCell]) -> list[str]:
    lines = [
        "| Politique | Horizon | " + " | ".join(dl.REGIME_ORDER) + " |",
        "|---|---|" + "---:|" * len(dl.REGIME_ORDER),
    ]
    for c in cells:
        found = {r: (n, total) for r, n, total in c.sheet.by_regime}
        parts = [
            "-" if r not in found else f"{found[r][0]} ; {_usd(found[r][1] / found[r][0])}"
            for r in dl.REGIME_ORDER
        ]
        lines.append(f"| {c.policy} | {c.horizon} | " + " | ".join(parts) + " |")
    return lines


def _sensitivity(study: dl.SpecStudy) -> list[str]:
    lines = [
        "| Politique | Horizon | " + " | ".join(dl.VARIANTS) + " |",
        "|---|---|" + "---:|" * len(dl.VARIANTS),
    ]
    order = list(dl.POLICY_SIDES)
    judged = sorted(
        {(c.policy, c.horizon) for c in study.cells if c.judged}, key=lambda k: (order.index(k[0]), k[1])
    )
    for policy, horizon in judged:
        parts = []
        for variant in dl.VARIANTS:
            cell = next(
                (
                    c
                    for c in study.cells
                    if c.policy == policy and c.horizon == horizon and c.variant == variant
                ),
                None,
            )
            parts.append("-" if cell is None else f"{_usd(cell.sheet.mean)} ({cell.sheet.n})")
        lines.append(f"| {policy} | {horizon} | " + " | ".join(parts) + " |")
    return lines


def _funnel(study: dl.SpecStudy) -> list[str]:
    lines = []
    for side, counts in study.stages.items():
        total = sum(counts.values())
        detail = ", ".join(f"{STAGE_FR[s]} {counts[s]}" for s in Stage if counts[s]) or "aucune"
        lines.append(f"- {side} : {total} occurrence(s) d'un déclencheur — {detail}")
        for text, n in study.why.get(side, ()):
            lines.append(f"  - {n} × {text}")
    return lines


def _level_lines(study: dl.SpecStudy) -> list[str]:
    lines = []
    for c in study.cells:
        if not (c.judged and c.variant == dl.BASE):
            continue
        need = (
            "nombre de séances supplémentaires inconnu (aucune position ou aucune séance)"
            if c.sessions_needed is None
            else f"environ {c.sessions_needed} séance(s) de plus pour les minimums d'échantillon"
            if c.sessions_needed
            else "minimums d'échantillon atteints"
        )
        why = " ; ".join(c.reasons) if c.reasons else "toutes les conditions du niveau 2 réunies"
        lines.append(f"- {c.policy}, {c.horizon} : **{c.level}** — {why} ; {need}.")
    return lines


def configurations_report(
    study: dl.ConfigurationStudy,
    header: Sequence[str],
    command: str,
    settings: dl.TestSettings,
    min_trades: int,
    min_trade_days: int,
) -> list[str]:
    base = study.costs[dl.BASE]
    es_policy = study.costs[dl.ES_POLICY]
    stop = study.stops[dl.BASE]
    es_stop = study.stops[dl.ES_POLICY]
    per_position = float(base.commission_usd + 2 * base.slippage_ticks * base.tick_value_usd)
    per_es = float(es_policy.commission_usd + 2 * es_policy.slippage_ticks * es_policy.tick_value_usd)
    judged = [c for s in study.studies for c in s.cells if c.judged and c.variant == dl.BASE]
    counts = {level: sum(1 for c in judged if c.level == level) for level in (PROMISING, EXPLORATORY)}
    blind = [
        f"- **{s.spec.name} : aucune barre {s.spec.signal} n'a l'empreinte des moteurs de la fiche "
        f"({s.spec.fingerprint}).** Rejouez avec ses paramètres (barres de {s.spec.bar_seconds} s) ; rien "
        "n'est mesuré pour elle."
        for s in study.studies
        if not s.bars
    ]
    lines = [
        f"# Livrable 5 — Configurations A à F chiffrées ({dl.FORMULA_ID})",
        "",
        STAMP,
        "",
        *header,
        "",
        "## 1. Ce que mesure ce rapport",
        "",
        f"- Fiches lues sans modification : {len(study.studies)} (sceau vérifié à la lecture). Séances lues "
        f"à l'empreinte des fiches : {len(study.sessions)} "
        f"({', '.join(d.isoformat() for d in study.sessions) or 'aucune'}).",
        *blind,
        f"- Position : 1 {base.instrument} à la fois par politique (ACHAT seule, VENTE seule, ACHAT et "
        "VENTE), entrée comme le moteur des configurations (délai de réaction, ordre au marché) ; coûts "
        f"{base.instrument} : commission {_fr(float(base.commission_usd))} $ aller-retour et glissement "
        f"{base.slippage_ticks} tick(s) par côté, soit {_fr(per_position)} $ par position ; stop de risque "
        f"{stop if stop is not None else 'aucun'} tick(s) (politique de risque, coûts compris).",
        f"- Colonne ES : le même trade sur 1 {es_policy.instrument} (mêmes ticks, coûts ES de "
        f"{_fr(per_es)} $ par position, même sortie) : l'échelle du résultat ; une perte de plus de 250 $ y "
        f"sort de votre politique. La variante « {dl.ES_POLICY} » (stop {es_stop} ticks) est en sensibilité.",
        "- Signaux bruts = occurrences « déclenchée » (configuration réunie) ; signaux indépendants = "
        "positions prises, une à la fois (une occurrence pendant une position ouverte est ignorée).",
        "- Tests, seulement aux horizons jugés écrits dans chaque fiche avant tout résultat (les autres "
        "horizons sont décrits, jamais classés) : net moyen > 0 après coûts, et net > référence (toutes les "
        "barres de la même séance, même sens) ; chacun par bootstrap des journées et par test exact par "
        f"séance ; p brut = le plus grand des quatre ; Holm sur {study.family} test(s) ; α = "
        f"{_fr(settings.alpha)}.",
        f"- Niveau 2 (PROMETTEUSE, à valider) si toutes ces conditions : au moins {min_trades} positions, au "
        f"moins {min_trade_days} séances avec une position, net moyen > 0, écart à la référence > 0, profit "
        "factor > 1, net > 0 sans la meilleure séance, positive sur plus de la moitié des séances, p brut ≤ "
        "α. "
        "Niveau 1 (PISTE EXPLORATOIRE) : net > 0 et écart > 0, au moins une autre condition manque. Sinon : "
        f"{dl.NO_EDGE}.",
        "- Niveau 3 (VALIDÉE) : jamais ici. Il appartient à `uv run fluxes configurations evaluer`, sur les "
        "séances après l'écriture de chaque fiche, avec ses propres minimums.",
        "",
        "## 2. Synthèse aux horizons jugés",
        "",
        f"Niveau 2 : {counts[PROMISING]} ; niveau 1 : {counts[EXPLORATORY]} ; sur {len(judged)} cellule(s).",
        "",
        *SUMMARY_HEADER,
        *(_summary_row(c) for c in judged),
        "",
        "## 3. Fiches",
    ]
    for s in study.studies:
        mine = [c for c in s.cells if c.variant == dl.BASE]
        judged_cells = [c for c in mine if c.judged]
        lines += [
            "",
            f"### {s.spec.name} — {s.spec.title}",
            "",
            "```",
            *spec_lines(s.spec),
            "```",
            "",
            f"Barres lues : {s.bars} sur {len(s.sessions)} séance(s) ; après l'écriture du "
            f"{s.spec.written.isoformat()} : {len(s.after_written)} séance(s) (celles que juge "
            "`fluxes configurations evaluer`).",
            "",
            "#### Entonnoir (toutes les occurrences d'un déclencheur)",
            "",
            *_funnel(s),
            "",
            "#### Mesures, tous horizons (base)",
            "",
            *FULL_HEADER,
            *(_full_row(c) for c in mine),
            "",
            "#### Distribution des résultats par position (horizons jugés, MES)",
            "",
            *_distribution(judged_cells),
            "",
            "#### Par séance (positions / total MES, horizons jugés)",
            "",
            *_by_session(judged_cells, list(study.sessions)),
            "",
            "#### Par régime de la séance à l'entrée (positions ; net moyen MES, horizons jugés)",
            "",
            *_by_regime(judged_cells),
            "",
            "#### Sensibilité (net moyen par position, positions)",
            "",
            *_sensitivity(s),
            "",
            "#### Niveau",
            "",
            *_level_lines(s),
        ]
    lines += [
        "",
        "## 4. Limites",
        "",
        "- Peu de séances : une moyenne positive ici peut venir d'une seule journée (voir « par séance » et "
        "la "
        "part de la meilleure séance). Un niveau 1 ou 2 n'est pas une stratégie.",
        "- Le stop de risque est supposé atteint avant tout gain quand l'excursion adverse le touche "
        "(l'ordre "
        "des plus hauts et plus bas n'est pas connu) : lecture prudente.",
        "- Les variantes de sensibilité ne sont jamais classées ; aucun paramètre d'une fiche n'est changé : "
        "une "
        "évolution serait une fiche v2, datée, jugée seulement sur les séances qui suivent son écriture.",
        "- Les positions de plusieurs fiches peuvent se chevaucher : leurs résultats ne s'additionnent pas.",
        "",
        "## 5. Reproduire",
        "",
        f"`{command}` (mêmes tables, même résultat : graines fixes).",
        "",
        PRIVATE_NOTE,
    ]
    return lines


POSITION_COLUMNS: Final = (
    "fiche",
    "politique",
    "horizon",
    "jour",
    "heure_ny",
    "sens",
    "regime",
    "periode",
    "net_mes_usd",
    "net_es_usd",
    "mfe_ticks",
    "mae_ticks",
    "stop_atteint",
    "ecart_reference_usd",
    "bloquee",
    "verdict_contradictions",
    "regles_bloquantes",
)


def positions_csv(study: dl.ConfigurationStudy, tz: str) -> str:
    rows = [
        (
            c.spec.name,
            c.policy,
            c.horizon,
            t.day.isoformat(),
            _ny(t.known_ns, tz),
            SIDE[t.side],
            t.regime,
            t.period,
            t.net,
            t.net_es,
            t.favourable,
            t.adverse,
            int(t.stopped),
            t.excess,
            int(t.blocked),
            t.verdict,
            " ".join(t.rules),
        )
        for s in study.studies
        for c in s.cells
        if c.judged and c.variant == dl.BASE
        for t in c.trades
    ]
    return _csv(POSITION_COLUMNS, rows)


CELL_COLUMNS: Final = (
    "fiche",
    "politique",
    "horizon",
    "horizon_juge",
    "variante",
    "occurrences",
    "positions",
    "ignorees_position_ouverte",
    "apres_cloture",
    "seances",
    "achats",
    "ventes",
    "net_moyen_mes_usd",
    "total_mes_usd",
    "net_moyen_es_usd",
    "total_es_usd",
    "part_gagnante",
    "profit_factor",
    "drawdown_max_usd",
    "pire_serie",
    "stops",
    "mfe_moyen_ticks",
    "mae_moyen_ticks",
    "min_usd",
    "p10_usd",
    "p25_usd",
    "mediane_usd",
    "p75_usd",
    "p90_usd",
    "max_usd",
    "ecart_reference_usd",
    "seances_positives",
    "part_meilleure_seance",
    "net_sans_meilleure_seance_usd",
    "non_bloquees",
    "bloquees",
    "p_net_bootstrap",
    "p_net_seance",
    "p_reference_bootstrap",
    "p_reference_seance",
    "p_brut",
    "p_holm",
    "niveau",
)


def configurations_csv(study: dl.ConfigurationStudy) -> str:
    rows = []
    for s in study.studies:
        for c in s.cells:
            h = c.sheet
            rows.append(
                (
                    c.spec.name,
                    c.policy,
                    c.horizon,
                    int(c.judged),
                    c.variant,
                    c.raw,
                    h.n,
                    c.taken.busy,
                    c.taken.after_close,
                    h.sessions,
                    h.longs,
                    h.shorts,
                    h.mean,
                    h.total,
                    h.mean_es,
                    h.total_es,
                    h.win_rate,
                    h.profit_factor,
                    h.max_drawdown,
                    h.losing_streak,
                    h.stops,
                    h.favourable,
                    h.adverse,
                    *h.quantiles,
                    h.excess,
                    h.positive_sessions,
                    h.best_share,
                    h.without_best,
                    h.not_blocked[0],
                    h.blocked[0],
                    None if c.p_net is None else c.p_net[0],
                    None if c.p_net is None else c.p_net[1],
                    None if c.p_excess is None else c.p_excess[0],
                    None if c.p_excess is None else c.p_excess[1],
                    c.p_value,
                    c.adjusted_p,
                    c.level,
                )
            )
    return _csv(CELL_COLUMNS, rows)


def configurations_console(study: dl.ConfigurationStudy) -> list[str]:
    judged = [c for s in study.studies for c in s.cells if c.judged and c.variant == dl.BASE]
    levels = Counter(c.level for c in judged)
    lines = [
        f"Livrable 5 : {len(study.studies)} fiche(s) sur {len(study.sessions)} séance(s) ; {len(judged)} "
        f"cellule(s) aux horizons jugés ; Holm sur {study.family} test(s) ; "
        + " ; ".join(f"{level} : {n}" for level, n in sorted(levels.items()))
        + ".",
        "  Net moyen par position, après coûts. Entre parenthèses : le même trade sur 1 ES (même sortie) ; "
        f"l'échelle du résultat, hors de votre politique de risque au-delà de 250 $ (1 ES au stop de 250 $ : "
        f"variante « {dl.ES_POLICY} » du rapport).",
    ]
    empty = []
    for s in study.studies:
        if not s.bars:
            lines.append(f"  {s.spec.name} : aucune barre à l'empreinte de la fiche ({s.spec.fingerprint})")
            continue
        mine = [c for c in s.cells if c.judged and c.variant == dl.BASE and c.sheet.n]
        if not mine:
            empty.append(s.spec.name)
        for c in mine:
            h = c.sheet
            lines.append(
                f"  {c.spec.name} {c.policy} {c.horizon} : {h.n} position(s) / {h.sessions} séance(s), net "
                f"moyen {_usd(h.mean)} MES ({_usd(h.mean_es)} ES), PF {_pf(h.profit_factor)}, p "
                f"{_opt_p(c.p_value)} (Holm {_opt_p(c.adjusted_p)}) -> {c.level}"
            )
    if empty:
        lines.append("  Aucune position aux horizons jugés : " + ", ".join(empty))
    return lines


# ---------------------------------------------------------------------------------------------- L6
ORIGINS: Final = {
    dl.DRIFT: "dérive de la séance (regimes_confluences_v1) : calculée sur les barres ES closes et connues",
    "periode": "heure de la barre dans la séance régulière de New York",
    "regime_structure": "moteur structure de marché (4.5) : calculé sur les barres ES",
}


def _origin(dimension: str) -> str:
    if dimension in ORIGINS:
        return ORIGINS[dimension]
    if dimension.startswith("options_"):
        return "moteur options (4.1 à 4.3) : état calculé à partir des valeurs FederGEX SPX/SPY"
    if dimension.startswith("intermarche_"):
        return "moteur inter-marchés (4.7) : niveau SPX projeté sur ES (APPROXIMATION)"
    return "moteur volatilité et régime (4.6) : calculé sur les barres ES"


REGIME_CELL_HEADER: Final = (
    "| Dimension | Valeur | Sens | Horizon | Dans la valeur : barres (séances) ; net/barre | Autres valeurs "
    "| "
    "Écart | p bootstrap / p par séance | p Holm | Statut |",
    "|---|---|---|---|---|---|---:|---|---:|---|",
)


def _regime_cell(c: dl.RegimeCell) -> str:
    k = c.compared
    p = "-" if k.p_value is None else f"{_opt_p(k.p_bootstrap)} / {_opt_p(k.p_sessions)}"
    return (
        f"| {c.dimension} | {c.value} | {SIDE[c.side]} | {c.horizon} | {_group(k.present)} | "
        f"{_group(k.other)} | {_usd(k.difference)} | {p} | {_opt_p(c.adjusted_p)} | {c.status} |"
    )


def regimes_report(
    analysis: dl.RegimeAnalysis, header: Sequence[str], command: str, settings: dl.TestSettings, top: int
) -> list[str]:
    tested = [c for c in analysis.cells if c.compared.p_value is not None]
    by_status = {s: sum(1 for c in analysis.cells if c.status == s) for s in (dl.AFTER, dl.BEFORE_ONLY)}
    shown = sorted(tested, key=lambda c: (c.compared.p_value or 1.0, c.dimension, c.value))[:top]
    lines = [
        f"# Livrable 6 — Analyse des régimes ({dl.FORMULA_ID})",
        "",
        STAMP,
        "",
        *header,
        "",
        "## 1. Les régimes que les données permettent de classer",
        "",
        "Aucun régime n'est une donnée brute : chacun est calculé par un moteur. Une valeur INDETERMINE ou "
        "INDISPONIBLE n'est jamais classée : elle est comptée « inconnue », à part.",
        "",
        "| Dimension | Origine et nature |",
        "|---|---|",
        *(f"| {d} | {_origin(d)} |" for d in analysis.dimensions),
    ]
    if analysis.absent:
        lines += [
            "",
            "Déclarées mais absentes des tables (non classées) : " + ", ".join(analysis.absent) + ".",
        ]
    lines += [
        "",
        "## 2. Répartition et persistance",
        "",
        f"{analysis.bars} barre(s) ES de la séance régulière, qualité OK, sur {len(analysis.sessions)} "
        f"séance(s) ({', '.join(d.isoformat() for d in analysis.sessions)}).",
        "",
        "| Dimension | Barres connues | Inconnues | Changements de valeur par séance | Durée moyenne d'une "
        "valeur "
        "(barres) |",
        "|---|---:|---:|---:|---:|",
        *(
            f"| {p.dimension} | {p.known} | {p.unknown} | {_fr(p.changes, 1)} | {_fr(p.run, 1)} |"
            for p in analysis.persistence
        ),
        "",
        "| Dimension | Valeur | Barres | Séances | Part des barres connues | Dérive : "
        + " / ".join(dl.DRIFT_COLUMNS)
        + " |",
        "|---|---|---:|---:|---:|---|",
        *(
            f"| {s.dimension} | {s.value} | {s.bars} | {s.sessions} | {_pct(s.share)} | "
            f"{' / '.join(str(x) for x in s.drift) if s.drift else '-'} |"
            for s in analysis.spreads
        ),
        "",
        "## 3. ES seul dans chaque régime (exploratoire)",
        "",
        "Une position de 1 MES à chaque barre de la valeur, comparée aux barres des mêmes séances où la "
        "dimension a une autre valeur connue (même sens, même horizon, coûts compris). Deux tests "
        "unilatéraux "
        "(bootstrap des journées, test exact par séance) ; Holm sur "
        f"{analysis.family} test(s). Aucune validation ici : une cellule « après correction » reste une "
        "piste "
        "à juger sur des séances futures.",
        "",
        f"Cellules : {len(analysis.cells)} ; testées : {len(tested)} ; {dl.BEFORE_ONLY} : "
        f"{by_status[dl.BEFORE_ONLY]} ; {dl.AFTER} : {by_status[dl.AFTER]}.",
        "",
        f"Les {len(shown)} plus petites p (toutes dans L6_cellules.csv) :",
        "",
        *REGIME_CELL_HEADER,
        *(_regime_cell(c) for c in shown),
        "",
        "## 4. Configurations et confluences par régime",
        "",
        "- Les 4 confluences gelées, VENTE et ACHAT dans chaque régime de dérive : `uv run fluxes recherche "
        "regimes` (rapport 7_regimes_confluences.md), étude séparée qui ne modifie ni le registre ni le "
        "jugement.",
        "- Les configurations A à F par régime à l'entrée : livrable 5, section « par régime ».",
        "",
        "## 5. Limites",
        "",
        "- Un régime calculé sur la séance en cours n'est connu qu'après assez de barres : le début de "
        "séance "
        "reste « inconnu » pour la dérive (30 pas d'une minute au moins).",
        "- Les barres d'une même séance ne sont pas indépendantes : seuls les tests par séance comptent, et "
        f"avec k séances le test par séance ne descend pas sous 1/2^k ({len(analysis.sessions)} séance(s) "
        "ici).",
        "- Les dimensions d'un même moteur se recouvrent (volatilité, tendance, directionnalité) : leurs "
        "cellules ne sont pas des preuves indépendantes.",
        "",
        "## 6. Reproduire",
        "",
        f"`{command}`",
        "",
        PRIVATE_NOTE,
    ]
    return lines


REGIME_COLUMNS: Final = (
    "dimension",
    "valeur",
    "sens",
    "horizon",
    "barres",
    "seances",
    "net_moyen_usd",
    "barres_autres",
    "seances_autres",
    "net_moyen_autres_usd",
    "ecart_usd",
    "p_bootstrap",
    "p_seance",
    "seances_comparees",
    "p",
    "p_holm",
    "statut",
)


def regimes_csv(analysis: dl.RegimeAnalysis) -> str:
    return _csv(
        REGIME_COLUMNS,
        (
            (
                c.dimension,
                c.value,
                SIDE[c.side],
                c.horizon,
                c.compared.present.n,
                c.compared.present.days,
                c.compared.present.mean,
                c.compared.other.n,
                c.compared.other.days,
                c.compared.other.mean,
                c.compared.difference,
                c.compared.p_bootstrap,
                c.compared.p_sessions,
                c.compared.sessions_compared,
                c.compared.p_value,
                c.adjusted_p,
                c.status,
            )
            for c in analysis.cells
        ),
    )


def spread_csv(analysis: dl.RegimeAnalysis) -> str:
    header = ("dimension", "valeur", "barres", "seances", "part", *(f"derive_{r}" for r in dl.DRIFT_COLUMNS))
    return _csv(
        header,
        (
            (s.dimension, s.value, s.bars, s.sessions, s.share, *(s.drift or (None,) * len(dl.DRIFT_COLUMNS)))
            for s in analysis.spreads
        ),
    )


def regimes_console(analysis: dl.RegimeAnalysis) -> list[str]:
    tested = [c for c in analysis.cells if c.compared.p_value is not None]
    after = [c for c in analysis.cells if c.status == dl.AFTER]
    before = [c for c in analysis.cells if c.status == dl.BEFORE_ONLY]
    lines = [
        f"Livrable 6 : {len(analysis.dimensions)} dimension(s) de régime, {analysis.bars} barre(s), "
        f"{len(analysis.sessions)} séance(s) ; {len(tested)} cellule(s) testée(s) sur {len(analysis.cells)} "
        "; "
        f"p ≤ α avant correction seulement : {len(before)} ; après correction : {len(after)} (exploratoire)."
    ]
    for c in sorted(tested, key=lambda c: c.compared.p_value or 1.0)[:5]:
        k = c.compared
        lines.append(
            f"  {c.dimension} = {c.value}, {SIDE[c.side]} {c.horizon} : {_usd(k.present.mean)} contre "
            f"{_usd(k.other.mean)} ({k.present.n} barres / {k.present.days} séances), p {_opt_p(k.p_value)} "
            f"(Holm {_opt_p(c.adjusted_p)})"
        )
    return lines


# ---------------------------------------------------------------------------------------------- L7
RULE_HEADER: Final = (
    "| Règle | Lecture contredite | Horizon | Partie | Absente : barres (séances) ; net/barre | Présente | "
    "Écart (absente − présente) | Mouvement absolu présente / absente (ticks) | p bootstrap / p par séance | "
    "p Holm | Statut |",
    "|---|---|---|---|---|---|---:|---|---|---:|---|",
)


def _rule_row(c: dl.RuleCell) -> str:
    k = c.compared
    p = "-" if k is None or k.p_value is None else f"{_opt_p(k.p_bootstrap)} / {_opt_p(k.p_sessions)}"
    return (
        f"| {c.rule.value} | {READING[c.against]} ({SIDE[c.side]}) | {c.horizon} | {c.part} | "
        f"{_group(c.absent)} | {_group(c.present)} | {_usd(c.difference)} | "
        f"{_fr(c.amplitude[0], 1)} / {_fr(c.amplitude[1], 1)} | {p} | {_opt_p(c.adjusted_p)} | {c.status} |"
    )


def contradictions_report(
    study: dl.ContradictionStudy, header: Sequence[str], command: str, settings: dl.TestSettings
) -> list[str]:
    need = regime_study.sessions_for_validation(study.family, settings.alpha)
    directional = [c for c in study.cells if c.rule in dl.DIRECTIONAL]
    plain = [c for c in study.cells if c.rule not in dl.DIRECTIONAL]
    lines = [
        f"# Livrable 7 — Analyse du moteur de contradictions ({dl.FORMULA_ID})",
        "",
        STAMP,
        "",
        *header,
        "",
        "## 1. Ce qui est mesuré",
        "",
        "Le moteur de contradictions v1 lit chaque barre et signale six contradictions du marché (règles "
        "écrites avant ces séances, jamais modifiées ici) ; il bloque une hypothèse sur des données "
        "périmées, "
        "une contradiction majeure, des données manquantes ou trop peu de confirmations. Trois questions :",
        "",
        "1. Chaque règle peut-elle être évaluée, et à quelle fréquence est-elle présente ?",
        "2. Pour les trois règles qui ont un sens (delta sans progression, absorption puis poursuite, "
        "pression "
        "du carnet sans réaction) : une position dans le sens de la lecture contredite fait-elle moins bien "
        "quand la règle est présente que quand elle est absente ? (affirmation testée, unilatérale)",
        "3. Les positions des configurations que le moteur bloque font-elles moins bien que celles qu'il "
        "laisse passer ?",
        "",
        f"Parties : séances jusqu'au {dl.STUDY_DAY.isoformat()} (inclus) = découverte, décrite avec ses p "
        f"(exploratoire) ; les {settings.window} séances suivantes = fenêtre, seule à pouvoir valider ; les "
        "suivantes = décrites. Famille fixée à l'avance dans chaque partie : "
        f"{study.family} tests (3 règles × 2 lectures × {(study.family - 1) // 6} horizon(s) déclaré(s) + le "
        "blocage), Holm, une p absente comptant 1. Test par séance : sans autre validation "
        f"avant lui, un test ne peut être le premier validé qu'avec au moins {need} séances comparées.",
        "",
        f"Fenêtre : {len(study.window_days)} séance(s) sur {settings.window}"
        + (f" ({', '.join(d.isoformat() for d in study.window_days)})" if study.window_days else "")
        + ".",
        "",
        "## 2. Couverture des six règles",
        "",
        "| Règle | Présente | Absente | Non évaluable | Séances où présente | Contre une lecture haussière / "
        "baissière | Raisons d'absence les plus fréquentes | Raisons de non-évaluation les plus fréquentes |",
        "|---|---:|---:|---:|---:|---|---|---|",
        *(
            f"| {c.rule.value} ({RULE_FR[c.rule]}) | {c.present} | {c.absent} | {c.unknown} | "
            f"{c.sessions_present} | {c.against[0]} / {c.against[1]} | "
            + ("; ".join(f"{n} × {r}" for r, n in c.absent_reasons) or "-")
            + " | "
            + ("; ".join(f"{n} × {r}" for r, n in c.reasons) or "-")
            + " |"
            for c in study.coverage
        ),
        "",
        "« Absente » reprend le moteur de contradictions sans le changer : pour une règle de données, une "
        "barre sans aucune donnée options, ou dont la correspondance SPX vers ES n'est pas mesurée, y est "
        "comptée absente. Une telle absence ne dit rien de la règle : la colonne des raisons d'absence le "
        "montre.",
        "",
        "## 3. Règles avec un sens : la lecture contredite fait-elle moins bien ?",
        "",
        "Écart positif = la position dans le sens contredit gagne moins (ou perd plus) quand la règle est "
        "présente : la contradiction avertissait bien. Position de 1 MES par barre, coûts compris.",
        "",
        *RULE_HEADER,
        *(_rule_row(c) for c in directional),
        "",
        "## 4. Règles sans sens (décrites, jamais testées)",
        "",
        "Contexte options périmé, correspondance SPX vers ES rejetée et gamma positif en expansion ne disent "
        "pas dans quel sens le prix devrait aller : aucune affirmation à tester. Les deux sens sont décrits.",
        "",
        *RULE_HEADER,
        *(_rule_row(c) for c in plain),
        "",
        "## 5. Valeur du blocage des configurations",
        "",
        "Positions des fiches A à F (livrable 5, politique de la fiche, premier horizon jugé, base) : non "
        "bloquées contre bloquées, par séance. Affirmation testée : les non bloquées font mieux.",
        "",
        "| Partie | Non bloquées : positions (séances) ; net moyen | Bloquées | Écart | p bootstrap / p par "
        "séance | p Holm | Statut |",
        "|---|---|---|---:|---|---:|---|",
    ]
    if not study.blocking:
        lines.append("| aucune position de configuration | - | - | - | - | - | - |")
    for b in study.blocking:
        k = b.compared
        p = "-" if k.p_value is None else f"{_opt_p(k.p_bootstrap)} / {_opt_p(k.p_sessions)}"
        lines.append(
            f"| {b.part} | {_group(k.present)} | {_group(k.other)} | {_usd(k.difference)} | {p} | "
            f"{_opt_p(b.adjusted_p)} | {b.status} |"
        )
    for b in study.blocking:
        if b.by_verdict:
            lines += [
                "",
                f"Par verdict du moteur ({b.part}) : "
                + " ; ".join(f"{v} {n} position(s), {_usd(m)}" for v, n, m in b.by_verdict)
                + ".",
            ]
        if b.by_rule:
            lines.append(
                f"Par règle d'une contradiction majeure ({b.part}) : "
                + " ; ".join(f"{r} {n} position(s), {_usd(m)}" for r, n, m in b.by_rule)
                + "."
            )
    lines += [
        "",
        "## 6. Limites",
        "",
        "- Les événements order flow qui portent ces règles sont calculés sur le flux ES de la passerelle "
        "(côté agresseur fourni par la plateforme, carnet MBP) : ce sont des variables CALCULÉES, pas des "
        "messages bruts du carnet ordre par ordre.",
        "- Une règle rarement présente ne peut pas être jugée : la table de couverture dit combien de barres "
        "et de séances la portent.",
        "- Le blocage mélange des fiches et des horizons différents ; il mesure le moteur tel qu'il est "
        "branché sur les fiches v1, pas une règle isolée.",
        "",
        "## 7. Reproduire",
        "",
        f"`{command}`",
        "",
        PRIVATE_NOTE,
    ]
    return lines


RULE_COLUMNS: Final = (
    "regle",
    "lecture_contredite",
    "sens_position",
    "horizon",
    "partie",
    "barres_absente",
    "seances_absente",
    "net_moyen_absente_usd",
    "barres_presente",
    "seances_presente",
    "net_moyen_presente_usd",
    "ecart_absente_moins_presente_usd",
    "mouvement_abs_presente_ticks",
    "mouvement_abs_absente_ticks",
    "p_bootstrap",
    "p_seance",
    "p",
    "p_holm",
    "statut",
)


def contradictions_csv(study: dl.ContradictionStudy) -> str:
    rows: list[tuple[object, ...]] = [
        (
            c.rule.value,
            READING[c.against],
            SIDE[c.side],
            c.horizon,
            c.part,
            c.absent.n,
            c.absent.days,
            c.absent.mean,
            c.present.n,
            c.present.days,
            c.present.mean,
            c.difference,
            c.amplitude[0],
            c.amplitude[1],
            None if c.compared is None else c.compared.p_bootstrap,
            None if c.compared is None else c.compared.p_sessions,
            None if c.compared is None else c.compared.p_value,
            c.adjusted_p,
            c.status,
        )
        for c in study.cells
    ]
    rows += [
        (
            "BLOCAGE_CONFIGURATIONS",
            "-",
            "-",
            "-",
            b.part,
            b.compared.other.n,
            b.compared.other.days,
            b.compared.other.mean,
            b.compared.present.n,
            b.compared.present.days,
            b.compared.present.mean,
            -b.compared.difference,
            None,
            None,
            b.compared.p_bootstrap,
            b.compared.p_sessions,
            b.compared.p_value,
            b.adjusted_p,
            b.status,
        )
        for b in study.blocking
    ]
    return _csv(RULE_COLUMNS, rows)


def contradictions_console(study: dl.ContradictionStudy) -> list[str]:
    lines = [
        f"Livrable 7 : {study.bars} barre(s), {len(study.sessions)} séance(s) ; fenêtre "
        f"{len(study.window_days)} séance(s) ; famille de {study.family} test(s)."
    ]
    for c in study.coverage:
        why = (
            " ; absente : " + "; ".join(f"{n} × {r}" for r, n in c.absent_reasons)
            if c.rule not in dl.DIRECTIONAL and c.absent_reasons
            else ""
        )
        lines.append(
            f"  {c.rule.value} : présente {c.present}, absente {c.absent}, non évaluable {c.unknown} "
            f"({c.sessions_present} séance(s) où présente){why}"
        )
    for b in study.blocking:
        k = b.compared
        lines.append(
            f"  Blocage ({b.part}) : non bloquées {k.present.n} ({_usd(k.present.mean)}), bloquées "
            f"{k.other.n} ({_usd(k.other.mean)}), p {_opt_p(k.p_value)} -> {b.status}"
        )
    return lines


def rule_label(rule: Rule) -> str:
    return f"{rule.value} ({RULE_FR[rule]})"
