"""Report 7: the regimes of the frozen confluences, a study apart
(docs/formulas/regimes_confluences_v1.md)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import UTC, date, datetime
from typing import Final
from zoneinfo import ZoneInfo

from fluxes.config.models import ConfluenceSettings
from fluxes.discovery.flow_render import _csv, _fr, _p, _pct
from fluxes.discovery.regime_study import (
    ADAPTED,
    BAISSIER,
    EVERY,
    EXPLORATORY,
    HAUSSIER,
    INDETERMINE,
    LATERAL,
    MIN_STEPS,
    REGIMES,
    SENSITIVITY_THRESHOLD,
    STEP_HORIZON,
    CellResult,
    ConfluenceStudy,
    RegimeStudy,
    sessions_for_validation,
)

STAMP: Final = (
    "**Étude séparée, EXPLORATOIRE sur les séances de découverte. Elle ne modifie ni les confluences gelées, "
    "ni leur registre, ni leur empreinte, ni leur jugement (`uv run fluxes confluences evaluer`).**"
)
REGIME_TEXT: Final = {BAISSIER: "baissier", LATERAL: "latéral", HAUSSIER: "haussier", EVERY: "tous"}


def _usd(value: float | None) -> str:
    return "-" if value is None or not math.isfinite(value) else f"{value:+.2f} $".replace(".", ",")


def _pf(value: float) -> str:
    return "∞" if value == math.inf else _fr(value)


def _policy(policy: str) -> str:
    return "ADAPTÉE" if policy == ADAPTED else policy


def _num(value: float) -> str:
    return "-" if not math.isfinite(value) else _fr(value)


def _weakest(cell: CellResult) -> float | None:
    others = [c.difference for c in cell.comparisons[1:] if c.difference is not None]
    return min(others) if others else None


def _p_text(cell: CellResult) -> str:
    if cell.p_value is None:
        return "-"
    adjusted = "-" if cell.adjusted_p is None else _p(cell.adjusted_p)
    boot = "-" if cell.p_bootstrap is None else _p(cell.p_bootstrap)
    sessions = "-" if cell.p_sessions is None else _p(cell.p_sessions)
    return f"{boot} / {sessions} ({adjusted})"


CELL_HEADER: Final = (
    "| Sens | Régime | Barres (séances) | Net/barre | Barres gagnantes | Écart vs absente | Écart vs sans "
    "une "
    "condition (le plus faible) | Trades | Gagnants | Net/trade | Facteur de profit | Pire creux | Part de "
    "la "
    "meilleure séance | Net/trade sans elle | Statut | p bootstrap / p par séance (p Holm) |"
)
CELL_COLUMNS: Final = CELL_HEADER.count("|") - 1


def _cell_row(cell: CellResult) -> str:
    t = cell.trades
    absent = cell.comparisons[0].difference if cell.comparisons else None
    cells = [
        _policy(cell.spec.policy),
        REGIME_TEXT[cell.spec.regime],
        f"{cell.present.n} ({cell.present.days})",
        _usd(cell.present.mean),
        _pct(cell.win_rate),
        _usd(absent),
        _usd(_weakest(cell)),
        str(t.count),
        _pct(t.wins / t.count) if t.count else "-",
        _usd(t.mean),
        _pf(t.profit_factor),
        f"{_fr(t.max_drawdown)} $" if t.count else "-",
        _pct(t.best_share),
        _usd(t.without_best),
        cell.status,
        _p_text(cell),
    ]
    return "| " + " | ".join(cells) + " |"


def _cells_table(cells: Sequence[CellResult]) -> list[str]:
    return [CELL_HEADER, "|---" * CELL_COLUMNS + "|", *[_cell_row(c) for c in cells]]


def _usage_table(cells: Sequence[CellResult]) -> list[str]:
    rows = [c for c in cells if c.spec.regime == EVERY]
    out = [
        "| Usage | Barres (séances) | Net/barre | Écart vs absente | Trades | Gagnants | Net/trade | Facteur "
        "de "
        "profit | Pire creux | Statut |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for cell in rows:
        t = cell.trades
        name = {ADAPTED: "adaptée au régime"}.get(cell.spec.policy, f"{cell.spec.policy} seule")
        out.append(
            f"| {name} | {cell.present.n} ({cell.present.days}) | {_usd(cell.present.mean)} | "
            f"{_usd(cell.comparisons[0].difference if cell.comparisons else None)} | {t.count} | "
            f"{_pct(t.wins / t.count) if t.count else '-'} | {_usd(t.mean)} | {_pf(t.profit_factor)} | "
            f"{_fr(t.max_drawdown) + ' $' if t.count else '-'} | {cell.status} |"
        )
    return out


def _concentration(cells: Sequence[CellResult]) -> list[str]:
    out = []
    for cell in cells:
        t = cell.trades
        if not t.count:
            continue
        sessions = " ; ".join(f"{d.isoformat()} {n} trade(s) {_usd(v)}" for d, _, n, v in t.by_session if n)
        periods = " ; ".join(f"{p} {n} trade(s) {_usd(v)}" for p, n, v in t.by_period)
        out.append(
            f"* {_policy(cell.spec.policy)} {REGIME_TEXT[cell.spec.regime]} : {sessions}"
            + (f" | {periods}" if periods else "")
        )
    return out or ["Aucun trade."]


def _part(title: str, cells: Sequence[CellResult], note: str) -> list[str]:
    return [
        f"#### {title}",
        "",
        note,
        "",
        *_cells_table(cells),
        "",
        "Usages comparés :",
        "",
        *_usage_table(cells),
        "",
        "Concentration (par séance et par période de la journée) :",
        "",
        *_concentration(cells),
        "",
    ]


def _confluence_section(number: int, study: ConfluenceStudy, settings: ConfluenceSettings) -> list[str]:
    f = study.frozen
    c = f.confluence
    lines = [
        f"### 3.{number}. {c.confluence_id}",
        "",
        f"Conditions : {c.describe()} ; sens gelé : {c.sens} ; horizon : {c.horizon} ; gelée le "
        f"{f.frozen_day.isoformat()} ; empreinte {f.fingerprint} ; jugée par le protocole sur "
        f"{c.evaluation_days} séances.",
        "",
        f"**Classement (règle fixée d'avance, section 6) : {study.verdict}** - {study.verdict_reason}.",
        "",
    ]
    if study.excluded or study.unknown_regime:
        parts = [f"{reason} : {n}" for reason, n in sorted(study.excluded.items())]
        parts.append(
            f"régime indéterminé (moins de {MIN_STEPS} pas depuis l'ouverture) : {study.unknown_regime}"
        )
        lines += ["Barres écartées : " + " ; ".join(parts) + ".", ""]
    lines += _part(
        f"Séances de découverte ({len(study.archive_days)} : "
        f"{', '.join(d.isoformat() for d in study.archive_days) or 'aucune'})",
        study.archive,
        "EXPLORATOIRE : la confluence a été trouvée sur ces séances ; rien n'y est testé, les nombres y sont "
        "attendus trop favorables.",
    )
    window = study.window_days
    lines += _part(
        f"Fenêtre du protocole ({len(window)} séance(s) sur {c.evaluation_days} après le gel)",
        study.window,
        f"Testée une fois complète, avec la correction de Holm sur tous les tests de l'étude (alpha "
        f"{_fr(settings.alpha)}). Avant : EN ATTENTE, nombres intermédiaires sans verdict."
        if window
        else "Aucune séance après le gel pour l'instant.",
    )
    if study.later_days:
        lines += _part(
            f"Après la fenêtre ({len(study.later_days)} séance(s))",
            study.later,
            "Décrites seulement : jamais utilisées pour un verdict de cette version de l'étude.",
        )
    return lines


def report(
    result: RegimeStudy, header: Sequence[str], command: str, settings: ConfluenceSettings
) -> list[str]:
    """Report 7."""
    rs = result.settings
    lines = [
        "# Rapport 7 : régimes des confluences gelées (étude séparée)",
        "",
        STAMP,
        "",
        *header,
        "",
        "## 1. Ce que fait l'étude",
        "",
        f"* {len(result.studies)} confluence(s) lue(s) dans le registre, qui n'est jamais écrit : mêmes "
        "conditions, sens, horizon, position et empreinte qu'au gel. Leur verdict reste celui du protocole.",
        "* Pour chacune : la vente et l'achat dans chaque régime ; sur toutes les barres classées, le sens "
        "gelé (décrit, jamais testé ici), le sens opposé et la version adaptée au régime (achat si "
        "haussier, vente si baissier, sens gelé si latéral).",
        "* Groupes, statistique et exigences du protocole gelé, dans le régime et le sens de chaque "
        "cellule : barres où toutes les conditions sont vraies contre leur absence et contre chaque "
        "condition retirée, net par barre après coûts de la position gelée, au moins "
        f"{settings.min_present} barres présentes sur {settings.min_present_days} séances et "
        f"{settings.min_compared} barres par groupe, bootstrap par séances ({settings.replicates} tirages), "
        "p unilatérale, la plus grande des comparaisons.",
        "* En plus, un test exact par séance : dans chaque séance où les deux groupes ont des barres, "
        "l'écart de leurs moyennes ; sans effet, chaque écart est aussi souvent positif que négatif "
        "(toutes les combinaisons de signes jusqu'à 16 séances). Le bootstrap par séances valide trop "
        "souvent quand les séances sont peu nombreuses, ce qui est le cas d'un régime ; une cellule n'est "
        "validée que si les deux tests concluent (la plus grande des deux p).",
        "* Séances de découverte (le jour du gel ou avant) : décrites, jamais testées. Fenêtre du "
        "protocole (les premières séances après le gel) : testée une fois complète, Holm sur les "
        f"{result.family} tests de l'étude. Séances suivantes : décrites.",
        f"* Sans autre cellule validée avant elle, une cellule ne peut l'être qu'avec au moins "
        f"{sessions_for_validation(result.family, settings.alpha)} séances comparées : avec k séances, la p "
        f"du test par séance vaut au moins 1/2^k, et le premier seuil de Holm est "
        f"{_fr(settings.alpha)}/{result.family}.",
        "",
        "## 2. Régimes (définition fixée avant toute donnée)",
        "",
        "Pour chaque barre, au moment où elle est connue : t de la dérive de l'ES depuis l'ouverture de la "
        f"séance régulière ({rs.open_time:%H:%M}-{rs.close_time:%H:%M}, {rs.timezone}), à partir des "
        f"mouvements à {STEP_HORIZON} de ses barres (prix réels des transactions, résultats de la table de "
        f"fusion) terminés au moins {rs.margin_ns // 10**9} s avant ce moment. **Haussier** si t >= "
        f"{_fr(rs.threshold)}, **baissier** si t <= -{_fr(rs.threshold)}, **latéral** entre les deux, "
        f"**indéterminé** avant {rs.min_steps} mouvements. Aucune information postérieure à la barre n'entre "
        "dans son régime. Variable CALCULÉE (dérivée des prix), indépendante des conditions des confluences.",
        "",
        "| Instrument | Séance | Barres | Baissier | Latéral | Haussier | Indéterminé | Au seuil "
        f"{_fr(SENSITIVITY_THRESHOLD)} : baissier / latéral / haussier |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for instrument, day, counts, loose in result.by_day:
        total = sum(counts.values())
        lines.append(
            f"| {instrument} | {day.isoformat()}{' (laissée de côté)' if day in result.left_out else ''} | "
            f"{total} | {counts.get(BAISSIER, 0)} | {counts.get(LATERAL, 0)} | {counts.get(HAUSSIER, 0)} | "
            f"{counts.get(INDETERMINE, 0)} | {loose.get(BAISSIER, 0)} / {loose.get(LATERAL, 0)} / "
            f"{loose.get(HAUSSIER, 0)} |"
        )
    lines += ["", "## 3. Par confluence", ""]
    for k, study in enumerate(result.studies, start=1):
        lines += _confluence_section(k, study, settings)
    lines += [
        "## 4. Échantillons insuffisants",
        "",
        "Les cellules sous les minimums du protocole. Pour la découverte : les séances qu'une fenêtre "
        "réunirait, au même rythme, pour les atteindre ; pour la fenêtre : les séances de plus qu'il "
        "faudrait. "
        "Une projection, pas une promesse : les régimes des séances à venir ne sont pas connus.",
        "",
    ]
    for study in result.studies:
        days = study.frozen.confluence.evaluation_days
        for label, cells in (("découverte", study.archive), ("fenêtre", study.window)):
            for cell in cells:
                if not cell.reasons:
                    continue
                if label == "découverte":
                    more = (
                        "un groupe jamais observé : aucune projection possible"
                        if cell.projected is None
                        else f"au même rythme, environ {cell.projected} séance(s) pour les minimums ("
                        + ("dans" if cell.projected <= days else "au-delà de")
                        + f" la fenêtre de {days})"
                    )
                else:
                    more = (
                        "un groupe jamais observé : aucune estimation possible"
                        if cell.sessions_needed is None
                        else f"au rythme observé, {cell.sessions_needed} séance(s) de plus"
                    )
                lines.append(
                    f"* {study.frozen.confluence.confluence_id}, {label}, {_policy(cell.spec.policy)} "
                    f"{REGIME_TEXT[cell.spec.regime]} : {' ; '.join(cell.reasons)} - {more}."
                )
    lines += [
        "",
        f"## 5. Sensibilité du seuil (|t| >= {_fr(SENSITIVITY_THRESHOLD)}, décrite seulement)",
        "",
        "Le sens gelé dans chaque régime, sur les séances de découverte, avec le seuil de l'étude et avec un "
        "seuil plus lâche. Ce second seuil n'est jamais testé ni choisi : il montre si la lecture dépend du "
        "seuil.",
        "",
        f"| Confluence | Régime | Seuil {_fr(rs.threshold)} : barres (séances), net/barre | Seuil "
        f"{_fr(SENSITIVITY_THRESHOLD)} : barres (séances), net/barre |",
        "|---|---|---|---|",
    ]
    for study in result.studies:
        side = study.frozen.confluence.sens
        main = {c.spec.regime: c for c in study.archive if c.spec.policy == side and c.spec.regime in REGIMES}
        for wide in study.sensitivity:
            m = main[wide.spec.regime]
            lines.append(
                f"| {study.frozen.confluence.confluence_id} | {REGIME_TEXT[wide.spec.regime]} | "
                f"{m.present.n} ({m.present.days}), {_usd(m.present.mean)} | {wide.present.n} "
                f"({wide.present.days}), {_usd(wide.present.mean)} |"
            )
    lines += [
        "",
        "## 6. Règle de classement (fixée avant toute donnée, sur la fenêtre seulement)",
        "",
        "Sur les cellules d'un régime (vente ou achat en baissier, latéral, haussier) validées après la "
        "correction de Holm :",
        "",
        "* **Exploitable dans les deux directions** : au moins une cellule validée à la vente ET une à "
        "l'achat, chacune dans son régime.",
        "* **Spécialisée dans les marchés baissiers** (ou **haussiers**) : toutes les cellules validées sont "
        "dans ce régime.",
        "* Validées seulement en latéral, ou dans plusieurs régimes mais dans un seul sens : dit tel quel. "
        "Aucune cellule d'un régime, mais le sens opposé ou la version adaptée validés sur toutes les barres "
        "classées : « avantage démontré seulement sur l'ensemble des régimes », sans ranger la confluence "
        "parmi les quatre réponses.",
        "* **Dépourvue d'avantage démontré** : rien de validé, y compris quand la fenêtre n'est pas complète "
        "ou que l'échantillon manque. Les séances de découverte ne démontrent jamais rien.",
        "",
        "## 7. Limites",
        "",
        "* Le régime est celui de la séance depuis son ouverture, connu à chaque barre ; ce n'est pas un "
        "régime de plusieurs semaines, qu'il faudrait des dizaines de séances pour décrire. La première "
        "demi-heure reste indéterminée.",
        "* Le t de la dérive ignore l'autocorrélation des mouvements : c'est une règle de classement, pas un "
        "test de tendance.",
        f"* Avec {settings.min_present_days} séances présentes exigées par cellule, aucun régime des séances "
        "de découverte ne peut être testé ; ces séances sont aussi celles où les confluences ont été "
        "trouvées.",
        f"* Holm sur {result.family} tests et test exact par séance : seul un écart net, régulier et répété "
        "sur assez de séances peut passer. NON SUPÉRIEURE ou ÉCHANTILLON INSUFFISANT ne prouvent pas "
        "l'absence d'effet.",
        "* Même fenêtre que le protocole, autres questions : le verdict de la confluence telle que gelée "
        "reste le sien.",
        "",
        "## 8. Reproduire",
        "",
        f"`{command}` (mêmes tables, même registre : mêmes nombres).",
        "",
    ]
    return lines


def cells_csv(result: RegimeStudy) -> str:
    header = [
        "confluence",
        "partie",
        "sens",
        "regime",
        "dans_la_famille",
        "seances",
        "barres",
        "seances_presentes",
        "net_barre",
        "barres_gagnantes",
        "ecart_absente",
        "ecart_sans_condition_min",
        "trades",
        "gagnants",
        "net_trade",
        "total_trades",
        "facteur_profit",
        "pire_creux",
        "part_meilleure_seance",
        "sans_meilleure_seance",
        "statut",
        "p",
        "p_bootstrap",
        "p_par_seance",
        "p_holm",
        "manque",
        "seances_supplementaires",
        "par_seance",
        "par_periode",
    ]
    rows: list[list[object]] = []
    for study in result.studies:
        for cell in (*study.archive, *study.window, *study.later):
            t = cell.trades
            rows.append(
                [
                    study.frozen.confluence.confluence_id,
                    cell.part,
                    cell.spec.policy,
                    cell.spec.regime,
                    "oui" if cell.spec.tested else "non",
                    cell.sessions,
                    cell.present.n,
                    cell.present.days,
                    cell.present.mean,
                    cell.win_rate,
                    cell.comparisons[0].difference if cell.comparisons else None,
                    _weakest(cell),
                    t.count,
                    t.wins,
                    t.mean,
                    t.total,
                    t.profit_factor,
                    t.max_drawdown,
                    t.best_share,
                    t.without_best,
                    cell.status,
                    cell.p_value,
                    cell.p_bootstrap,
                    cell.p_sessions,
                    cell.adjusted_p,
                    " ; ".join(cell.reasons),
                    cell.sessions_needed,
                    " ; ".join(f"{d.isoformat()}:{b}:{n}:{v:.2f}" for d, b, n, v in t.by_session),
                    " ; ".join(f"{p}:{n}:{v:.2f}" for p, n, v in t.by_period),
                ]
            )
    return _csv(header, rows)


def bars_csv(result: RegimeStudy, timezone: str) -> str:
    zone = ZoneInfo(timezone)
    rows = [
        [
            instrument,
            day.isoformat(),
            datetime.fromtimestamp(start / 1e9, UTC).astimezone(zone).strftime("%H:%M"),
            regime.steps,
            regime.t,
            regime.label,
            loose,
        ]
        for instrument, day, start, regime, loose in result.bars
    ]
    return _csv(["instrument", "jour", "debut_ny", "pas", "t_derive", "regime", "regime_seuil_1"], rows)


def console_lines(result: RegimeStudy) -> list[str]:
    """The totals leave out the sessions set aside (--sans-seance), named apart: they enter no cell."""
    totals: dict[str, int] = {}
    loose_totals: dict[str, int] = {}
    aside: dict[date, int] = {}
    for _, day, counts, loose in result.by_day:
        if day in result.left_out:
            aside[day] = aside.get(day, 0) + sum(counts.values())
            continue
        for label, n in counts.items():
            totals[label] = totals.get(label, 0) + n
        for label, n in loose.items():
            loose_totals[label] = loose_totals.get(label, 0) + n
    set_aside = (
        " ; laissée(s) de côté, hors totaux : "
        + ", ".join(f"{d.isoformat()} ({n} barres)" for d, n in sorted(aside.items()))
        if aside
        else ""
    )
    out = [
        f"  Barres par régime : baissier {totals.get(BAISSIER, 0)}, latéral {totals.get(LATERAL, 0)}, "
        f"haussier {totals.get(HAUSSIER, 0)}, indéterminé {totals.get(INDETERMINE, 0)} ; au seuil "
        f"{_fr(SENSITIVITY_THRESHOLD)} (décrit seulement) : baissier {loose_totals.get(BAISSIER, 0)}, "
        f"latéral {loose_totals.get(LATERAL, 0)}, haussier {loose_totals.get(HAUSSIER, 0)}{set_aside} ; "
        f"tests de l'étude : {result.family}."
    ]
    for study in result.studies:
        c = study.frozen.confluence
        out.append(f"  {c.confluence_id} ({c.sens} {c.horizon}) : {study.verdict} - {study.verdict_reason}")
        archive = [
            f"{_policy(x.spec.policy)} {REGIME_TEXT[x.spec.regime]} {x.present.n} barres "
            f"({x.present.days} séance(s)) {_usd(x.present.mean)}/barre"
            for x in study.archive
            if x.spec.regime in REGIMES and x.present.n
        ]
        out.append(
            f"    découverte ({len(study.archive_days)} séances, {EXPLORATORY.lower()}) : "
            + ("; ".join(archive) if archive else "aucune barre présente")
        )
        out.append(
            f"    fenêtre du protocole : {len(study.window_days)}/{c.evaluation_days} séance(s) après le gel"
        )
    return out
