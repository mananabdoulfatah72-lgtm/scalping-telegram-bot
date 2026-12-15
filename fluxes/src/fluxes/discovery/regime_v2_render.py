"""Report, tables and console of regimes v2 (docs/formulas/regimes_v2.md): French text, the numbers as
computed, every cell shown whatever its sign; nothing is chosen after seeing it."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from fluxes.discovery import regime_study as v1
from fluxes.discovery import regime_v2 as rv
from fluxes.discovery.flow_render import _csv, _fr, _p, _pct

TITLE = "# Régimes V2 (regimes_v2) : confluences gelées et fiches A à F, par sens et par régime de séance"
PART_TITLES: Mapping[str, str] = {
    rv.ARCHIVE: f"Séances de découverte (jusqu'au {rv.LAST_DISCOVERY.isoformat()}) : exploratoire",
    rv.LOOK_1: f"Premier regard ({rv.LOOKS[0]} premières séances de la fenêtre)",
    rv.LOOK_2: f"Second regard ({rv.LOOKS[1]} premières séances de la fenêtre)",
    rv.LATER: "Après la fenêtre (décrit seulement)",
}
ORDER = (rv.BAISSIER, rv.LATERAL, rv.HAUSSIER, rv.INDETERMINE)
NAMES: Mapping[str, str] = {
    rv.BAISSIER: "baissier",
    rv.LATERAL: "latéral",
    rv.HAUSSIER: "haussier",
    rv.INDETERMINE: "indéterminé",
    rv.EVERY: "toutes les barres classées",
}
THRESHOLD_INDEX: Mapping[float, int] = {th: k for k, th in enumerate(rv.THRESHOLDS)}


def _th(threshold: float) -> str:
    return _fr(threshold, 1 if threshold == round(threshold, 1) else 2)


def _usd(value: float) -> str:
    return "-" if not math.isfinite(value) else f"{value:+.2f} $".replace(".", ",")


def _pf(value: float) -> str:
    return "∞" if value == math.inf else _fr(value)


def _name(regime: str) -> str:
    return NAMES.get(regime, regime)


def _counts(counts: Mapping[str, int]) -> str:
    return " / ".join(str(counts.get(regime, 0)) for regime in ORDER)


def _runs(runs: Mapping[str, int]) -> str:
    return " / ".join(str(runs.get(regime, 0)) for regime in rv.REGIMES)


def _gap(ns: int | None) -> str:
    return "-" if ns is None else f"{ns / 1e9:.0f} s"


def _audit_ok(audit: rv.Audit) -> bool:
    return audit.differences == 0 and audit.late == 0


def _parts(study: rv.StudyV2) -> list[str]:
    """The parts with sessions: discovery always, then the looks and after them as the window fills."""
    cal = study.calendar
    out = [rv.ARCHIVE]
    if cal.window:
        out.append(rv.LOOK_1)
    if len(cal.window) > rv.LOOKS[0]:
        out.append(rv.LOOK_2)
    if cal.later:
        out.append(rv.LATER)
    return out


def _index(study: rv.StudyV2) -> dict[tuple[tuple[str, str, str, str, float], str], rv.Cell]:
    return {(c.key, c.part): c for c in study.cells}


def _cell(
    index: Mapping[tuple[tuple[str, str, str, str, float], str], rv.Cell],
    system: rv.System,
    side: str,
    regime: str,
    threshold: float,
    part: str,
) -> rv.Cell:
    return index[((system.name, system.horizon, side, regime, threshold), part)]


def _frequency(cell: rv.Cell) -> tuple[str, str]:
    per_session = _fr(cell.n / cell.sessions_part) if cell.sessions_part else "-"
    per_bars = _fr(100 * cell.n / cell.exposure) if cell.exposure else "-"
    return per_session, per_bars


def _status(cell: rv.Cell) -> str:
    text = cell.status
    if cell.missing:
        text += " (" + ", ".join(cell.missing) + ")"
    return text


def _window_line(study: rv.StudyV2) -> str:
    w = len(study.calendar.window)
    first = "atteint" if w >= rv.LOOKS[0] else f"{min(w, rv.LOOKS[0])}/{rv.LOOKS[0]} séances"
    second = "atteint" if w >= rv.LOOKS[1] else f"{w}/{rv.LOOKS[1]} séances"
    return (
        f"Fenêtre de la V2 : {w} séance(s) enregistrée(s) depuis le {rv.FROZEN_ON.isoformat()} ; premier "
        f"regard : {first} ; second regard : {second}."
    )


def _warnings(study: rv.StudyV2) -> list[str]:
    out: list[str] = []
    if not _audit_ok(study.audit):
        out.append(
            "**ÉCHEC du contrôle sans information future** : un régime ne correspond pas au recalcul fait "
            "sur le passé seul ; l'étude n'est pas interprétable tant que ce n'est pas corrigé."
        )
    if len(study.confluences) != rv.CONFLUENCES_EXPECTED:
        out.append(
            f"**Attention** : {len(study.confluences)} confluence(s) gelée(s) au plus tard le "
            f"{rv.CONFLUENCES_FROZEN_BY.isoformat()} dans ce registre, {rv.CONFLUENCES_EXPECTED} au gel de "
            "la V2 : la famille de tests n'est pas celle prévue."
        )
    if study.missing_specs:
        out.append(
            "**Attention** : fiche(s) absente(s) ou refusée(s) : "
            + ", ".join(study.missing_specs)
            + " ; la famille de tests n'est pas celle prévue."
        )
    if study.ignored:
        out.append(
            f"Confluence(s) gelée(s) après le {rv.CONFLUENCES_FROZEN_BY.isoformat()}, hors de la V2 : "
            + ", ".join(study.ignored)
            + "."
        )
    return out


# ------------------------------------------------------------------------------------------------ report
def report(study: rv.StudyV2, header: Sequence[str], command: str) -> list[str]:
    lines = [TITLE, "", *header, ""]
    lines += [
        f"**Sceau de la définition : `{study.seal}`** ; gelée le {rv.FROZEN_ON.isoformat()} avant 09:30 New "
        "York (15:30 Paris), avant toute séance de sa fenêtre. Étude séparée : le registre des confluences "
        "gelées est lu sans écriture ; les confluences, leur empreinte et leur jugement (confluences_v2) ne "
        "changent pas ; regimes_confluences_v1 est appelée telle quelle. Aucun ordre n'est envoyé. Une "
        "cellule validée n'est pas une preuve de rentabilité.",
        "",
        _window_line(study),
        "",
    ]
    warnings = _warnings(study)
    if warnings:
        lines += [*warnings, ""]
    lines += _question(study)
    lines += _definition()
    lines += _audit(study)
    lines += _distribution(study)
    lines += _results(study)
    lines += _sensitivity(study)
    lines += _verdicts(study)
    lines += _needed(study)
    lines += _limits(study)
    lines += [
        "## 10. Reproduction",
        "",
        f"`{command}` relit les mêmes tables et refait le même calcul (tirages à graine fixe "
        f"« {rv.SEED} », {rv.REPLICATES} tirages). Fichiers : 8_regimes_v2.md, 8_regimes_v2_cellules.csv "
        "(toutes les cellules, aux deux seuils, avec les quatre p), 8_regimes_v2_repartition.csv (par séance "
        "et par demi-heure), 8_regimes_v2_barres.csv (le régime de chaque barre et son contrôle), "
        "provenance.json. Définition : docs/formulas/regimes_v2.md.",
        "",
    ]
    return lines


def _question(study: rv.StudyV2) -> list[str]:
    lines = [
        "## 1. Question et systèmes étudiés",
        "",
        f"Les {len(study.confluences)} confluence(s) gelée(s) et les fiches A à F ont-elles un avantage "
        "directionnel réel après coûts, et si oui dans quel régime de séance (baissier, latéral, haussier) "
        "et dans quel sens (ACHAT, VENTE) ?",
        "",
        "- ACHAT et VENTE sont étudiés séparément. Pour une confluence gelée, son sens gelé reste jugé par "
        "confluences_v2, sans changement ; ici, les mêmes barres sont aussi lues dans le sens opposé, pour "
        "savoir si le résultat dépend du sens.",
        "- Une observation : pour une confluence, chaque barre de la séance régulière où elle est présente "
        "(la position de son protocole, coûts et stop de risque compris) ; pour une fiche, chaque position "
        "prise, une à la fois par sens (configurations_v1, inchangée), 1 MES, coûts et stop de risque "
        "compris.",
        "- Référence : la moyenne après coûts de toutes les barres éligibles de la même séance, du même "
        "régime, du même sens et au même horizon ; l'écart est le net moyen moins cette référence. Un "
        "système qui ne fait pas mieux qu'une entrée quelconque dans le même régime n'a pas d'avantage "
        "propre, même si son net est positif.",
        "",
        "| Système | Type | Régime lu sur | Horizon | Sens gelé | Barres éligibles (référence) | Écartées |",
        "|---|---|---|---|---|---:|---|",
    ]
    for s in study.systems:
        excluded = "; ".join(f"{k} : {v}" for k, v in sorted(s.excluded.items())) or "-"
        lines.append(
            f"| {s.name} | {s.kind} | {s.instrument} | {s.horizon} | {s.frozen_side or 'les deux (fiche)'} | "
            f"{s.population} | {excluded} |"
        )
    lines += [
        "",
        f"Famille de tests : {study.family} (système × horizon × sens × régime, au seuil "
        f"{_th(rv.PRIMARY)}) ; correction de Holm à {_fr(rv.ALPHA_PER_LOOK, 3)} à chaque regard "
        f"({_fr(rv.ALPHA)} répartis sur les deux regards). Avec {study.family} tests, une cellule ne peut "
        f"être la première validée qu'avec au moins {study.min_sessions} séances : le test exact par séance "
        f"ne descend pas sous 1/2^k et la première étape de Holm exige {_fr(rv.ALPHA_PER_LOOK, 3)}/"
        f"{study.family}.",
        "",
    ]
    return lines


def _definition() -> list[str]:
    return [
        f"## 2. Définition mathématique du régime et du seuil |t| >= {_th(rv.PRIMARY)}",
        "",
        "Pour une barre b de la séance régulière (09:30-16:00 New York, 15:30-22:00 Paris), on prend les "
        f"mouvements à {v1.STEP_HORIZON} x_1, ..., x_n (en ticks, résultat « {v1.STEP_HORIZON} » complet) "
        "des barres de la même séance dont ce mouvement était terminé, marge comprise, quand b est connue :",
        "",
        f"- la barre j compte pour b si : connue_j + réaction + 60 s + {v1.MARGIN_NS // 10**9} s <= "
        "connue_b (réaction : config/horizons.yaml) ;",
        f"- n < {v1.MIN_STEPS} : régime INDÉTERMINÉ (environ la première demi-heure) ;",
        "- moyenne m = (x_1 + ... + x_n) / n ; variance sans biais "
        "s² = (x_1² + ... + x_n² - n m²) / (n - 1) ;",
        "- t = m / (s / racine(n)) = (x_1 + ... + x_n) / racine(n s²) : la dérive depuis l'ouverture, "
        "comptée en erreurs types (la statistique t de Student de la moyenne des mouvements) ;",
        f"- HAUSSIER si t >= +{_th(rv.PRIMARY)} ; BAISSIER si t <= -{_th(rv.PRIMARY)} ; LATÉRAL si "
        f"-{_th(rv.PRIMARY)} < t < +{_th(rv.PRIMARY)} (la borne est comptée comme directionnelle) ;",
        "- s² = 0 : t = 0 si la somme est nulle, ±infini sinon (mouvements tous identiques).",
        "",
        "Ce que veut dire 1,0 : si les mouvements étaient indépendants, de même loi et de moyenne nulle "
        "(aucune dérive), |t| >= 1,0 arriverait par hasard environ une fois sur trois (Student à n - 1 "
        "degrés de liberté : 32,6 % à n = 30, 31,8 % à n = 390 ; loi normale : 31,7 %), et |t| >= 1,96 "
        "environ une fois sur vingt (6,0 % à n = 30, 5,1 % à n = 390, 5,0 %). « Baissier au seuil 1,0 » "
        "veut donc dire « la séance a baissé d'au moins une erreur type depuis l'ouverture », pas « tendance "
        "démontrée ». Le seuil 1,0 décide parce qu'il laisse assez de barres directionnelles pour juger ; "
        "1,96 est décrit à côté, jamais choisi après coup.",
        "",
        "Limites de la statistique : les mouvements à une minute ne sont pas indépendants "
        "(autocorrélation, volatilité qui varie dans la journée) : t n'a pas exactement la loi de Student ; "
        "il change lentement au fil de la séance, si bien que les barres d'une même séance ne sont pas des "
        "observations indépendantes : les tests se font par séance.",
        "",
    ]


def _audit(study: rv.StudyV2) -> list[str]:
    a = study.audit
    verdict = "RÉUSSI" if _audit_ok(a) else "ÉCHEC"
    return [
        "## 3. Aucune information future : contrôle",
        "",
        "À chaque exécution, le t de chaque barre est recalculé à part, à partir des seuls mouvements "
        "terminés (marge comprise) avant qu'elle soit connue, et comparé au régime donné par "
        "regimes_confluences_v1 ; l'écart entre le moment où la barre est connue et la fin du dernier "
        "mouvement utilisé doit être positif.",
        "",
        "| Barres de la séance régulière | Classées (n >= 30) | Régime différent du recalcul | Mouvement "
        "terminé après la barre | Écart minimal | Résultat |",
        "|---:|---:|---:|---:|---:|---|",
        f"| {a.bars} | {a.classified} | {a.differences} | {a.late} | {_gap(a.min_gap_ns)} | {verdict} |",
        "",
        "Ce qui dépend de la suite de la séance et ne sert jamais à classer une barre : la dérive finale de "
        "la séance (tableau 4.1, décrite) ; la référence (moyenne des barres de la même séance, du même "
        "régime et du même sens, connue à la clôture, point de comparaison seulement) ; le contrat retenu "
        "chaque jour (le plus présent).",
        "",
    ]


def _distribution(study: rv.StudyV2) -> list[str]:
    lines = ["## 4. Répartition des régimes", ""]
    instruments = sorted({line.instrument for line in study.sessions})
    if not instruments:
        return [*lines, "Aucune barre de la séance régulière dans ces tables.", ""]
    legend = "baissier / latéral / haussier / indéterminé"
    for inst in instruments:
        lines += [
            f"### 4.1 Par séance ({inst})",
            "",
            f"| Séance | Partie | Barres | Seuil {_th(rv.PRIMARY)} : {legend} | Épisodes (B / L / H) | Seuil "
            f"{_th(rv.SENSITIVITY)} : {legend} | t à la dernière barre classée | Dérive de la séance "
            "(ticks, connue à la clôture) |",
            "|---|---|---:|---|---|---|---:|---:|",
        ]
        for line in study.sessions:
            if line.instrument != inst:
                continue
            lines.append(
                f"| {line.day.isoformat()} | {line.part} | {line.bars} | {_counts(line.counts[0])} | "
                f"{_runs(line.episodes[0])} | {_counts(line.counts[1])} | "
                f"{_fr(line.final_t) if line.final_t is not None else '-'} | "
                f"{_fr(line.drift_ticks, 0) if line.drift_ticks is not None else '-'} |"
            )
        lines += [
            "",
            f"### 4.2 Par tranche de {rv.SLOT_MINUTES} minutes ({inst})",
            "",
            f"| Partie | Tranche (New York) | Paris | Seuil {_th(rv.PRIMARY)} : {legend} | Seuil "
            f"{_th(rv.SENSITIVITY)} : {legend} |",
            "|---|---|---|---|---|",
        ]
        for slot in study.slots:
            if slot.instrument == inst:
                lines.append(
                    f"| {slot.part} | {slot.start} | {slot.local} | {_counts(slot.counts[0])} | "
                    f"{_counts(slot.counts[1])} |"
                )
        lines.append("")
    lines += _available(study, instruments)
    return lines


def _available(study: rv.StudyV2, instruments: Sequence[str]) -> list[str]:
    lines = [
        "### 4.3 Véritables observations disponibles",
        "",
        f"Un régime ne peut être testé qu'avec des observations sur au moins {rv.MIN_SESSIONS} séances, et "
        f"validé qu'avec au moins {study.min_sessions} séances (section 1).",
        "",
        "| Instrument | Partie | Seuil | Régime | Barres | Séances où il apparaît | Épisodes | Test possible "
        f"(>= {rv.MIN_SESSIONS} séances) | Validation possible (>= {study.min_sessions} séances) |",
        "|---|---|---|---|---:|---:|---:|---|---|",
    ]
    for a in study.available:
        if a.instrument not in instruments or (a.part != rv.ARCHIVE and not a.bars):
            continue
        lines.append(
            f"| {a.instrument} | {a.part} | {_th(a.threshold)} | {_name(a.regime)} | {a.bars} | "
            f"{a.sessions} | {a.episodes} | {'oui' if a.enough else 'NON'} | "
            f"{'oui' if a.sessions >= study.min_sessions else 'NON'} |"
        )
    lines.append("")
    lines += [f"- {text}" for text in shortages(study)]
    lines.append("")
    return lines


def shortages(study: rv.StudyV2) -> list[str]:
    """The plain statements on the directional regimes of the discovery sessions at the primary threshold."""
    out: list[str] = []
    archive = len(study.calendar.archive)
    for a in study.available:
        if a.part != rv.ARCHIVE or a.threshold != rv.PRIMARY or a.regime == rv.LATERAL:
            continue
        if a.instrument not in {line.instrument for line in study.sessions}:
            continue
        name = _name(a.regime)
        if a.sessions >= study.min_sessions:
            out.append(
                f"{a.instrument}, {name} : {a.bars} barres sur {a.sessions} séances, assez pour juger."
            )
            continue
        head = (
            f"**INSUFFISANT** ({a.instrument}, {name}, seuil {_th(rv.PRIMARY)}) : {a.bars} barre(s) sur "
            f"{a.sessions} séance(s) des {archive} séances de découverte ; les archives ne contiennent pas "
            f"assez de véritables observations en régime {name} pour conclure sur les marchés {name}s"
        )
        if a.sessions == 0:
            out.append(head + " ; aucun rythme mesurable : le nombre de séances nécessaires est inconnu.")
            continue
        test = math.ceil(rv.MIN_SESSIONS * archive / a.sessions)
        valid = math.ceil(study.min_sessions * archive / a.sessions)
        out.append(
            head + f". Au rythme observé ({a.sessions} séance(s) sur {archive}), il faudrait environ {test} "
            f"séances pour en voir {rv.MIN_SESSIONS} en régime {name} (test possible), environ {valid} pour "
            f"{study.min_sessions} (validation possible) ; le second regard en compte {rv.LOOKS[1]}."
        )
    return out


def _system_title(s: rv.System) -> str:
    frozen = f", sens gelé {s.frozen_side}" if s.frozen_side else ""
    return f"### {s.name} ({s.kind}, {s.instrument}, horizon {s.horizon}{frozen})"


def _no_regime(s: rv.System) -> str:
    counts = {
        side: sum(1 for o in s.observations[side] if o.labels[0] not in rv.REGIMES) for side in rv.SIDES
    }
    return ", ".join(f"{side} {n}" for side, n in counts.items())


def _results(study: rv.StudyV2) -> list[str]:
    index = _index(study)
    parts = _parts(study)
    lines = [
        f"## 5. Résultats par système : ACHAT et VENTE séparés, par régime (seuil {_th(rv.PRIMARY)})",
        "",
        "Net moyen par observation après coûts (1 MES) ; référence et écart : section 1 ; par séance : "
        "observations par séance de la partie ; pour 100 barres : observations pour 100 barres de ce régime "
        "dans la partie ; trades : les observations prises une position à la fois (profit factor, drawdown, "
        "part de la meilleure séance et net par trade sans elle) ; p : la plus grande des quatre (bootstrap "
        "par séances et test exact par séance, pour le net au-dessus de 0 et pour l'écart au-dessus de 0) ; "
        "p Holm : corrigée sur la famille de la partie. Les séances de découverte ne démontrent rien.",
        "",
    ]
    for s in study.systems:
        lines += [
            _system_title(s),
            "",
            f"Observations sans régime (moins de {v1.MIN_STEPS} mouvements, première demi-heure), jamais "
            f"rangées dans un régime : {_no_regime(s)}.",
            "",
        ]
        for part in parts:
            sessions = len(study.calendar.days(part))
            lines += [
                f"#### {PART_TITLES[part]} : {sessions} séance(s)",
                "",
                "| Sens | Régime | Obs. | Séances | Par séance | Pour 100 barres | Net moyen | Référence | "
                "Écart | Gagnants | Trades | PF | Drawdown | Meilleure séance | Sans elle | p | p Holm | "
                "Statut |",
                "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
            ]
            for side in rv.SIDES:
                for regime in (*rv.REGIMES, rv.EVERY):
                    c = _cell(index, s, side, regime, rv.PRIMARY, part)
                    t = c.trades
                    per_session, per_bars = _frequency(c)
                    lines.append(
                        f"| {side} | {_name(regime)} | {c.n} | {c.sessions} | {per_session} | {per_bars} | "
                        f"{_usd(c.mean)} | {_usd(c.reference)} | {_usd(c.excess)} | {_pct(c.win_rate)} | "
                        f"{t.count} | {_pf(t.profit_factor) if t.count else '-'} | "
                        f"{_fr(t.max_drawdown) + ' $' if t.count else '-'} | {_pct(t.best_share)} | "
                        f"{_usd(t.without_best)} | {_p(c.p_value) if c.p_value is not None else '-'} | "
                        f"{_p(c.adjusted) if c.adjusted is not None else '-'} | {_status(c)} |"
                    )
            lines.append("")
    return lines


def concordance(primary: rv.Cell, sensitivity: rv.Cell) -> str:
    """The same side and regime at both thresholds: same sign of the net and of the excess, or not;
    never a choice between them."""
    if primary.n < rv.EXPLORE_OBS or sensitivity.n < rv.EXPLORE_OBS:
        return f"non mesurable (moins de {rv.EXPLORE_OBS} observations à un seuil)"
    same = (primary.mean > 0) == (sensitivity.mean > 0) and (primary.excess > 0) == (sensitivity.excess > 0)
    return "même signe (net et écart)" if same else "SIGNE DIFFÉRENT"


def _sensitivity(study: rv.StudyV2) -> list[str]:
    index = _index(study)
    lines = [
        f"## 6. Sensibilité : seuil {_th(rv.PRIMARY)} et seuil {_th(rv.SENSITIVITY)} côte à côte",
        "",
        f"Le seuil {_th(rv.PRIMARY)} décide, fixé avant la fenêtre ; le seuil {_th(rv.SENSITIVITY)} ne "
        "classe que les barres les plus directionnelles. Les deux sont montrés pour chaque cellule ; aucun "
        "n'est choisi d'après ses résultats. Une cellule qui change de signe d'un seuil à l'autre est "
        "fragile.",
        "",
    ]
    for part in _parts(study):
        lines += [
            f"#### {PART_TITLES[part]}",
            "",
            f"| Système | Horizon | Sens | Régime | Seuil {_th(rv.PRIMARY)} : obs. (séances), net, écart | "
            f"Seuil {_th(rv.SENSITIVITY)} : obs. (séances), net, écart | Concordance |",
            "|---|---|---|---|---|---|---|",
        ]
        for s in study.systems:
            for side in rv.SIDES:
                for regime in rv.REGIMES:
                    a = _cell(index, s, side, regime, rv.PRIMARY, part)
                    b = _cell(index, s, side, regime, rv.SENSITIVITY, part)
                    if not a.n and not b.n:
                        continue
                    lines.append(
                        f"| {s.name} | {s.horizon} | {side} | {_name(regime)} | {a.n} ({a.sessions}), "
                        f"{_usd(a.mean)}, {_usd(a.excess)} | {b.n} ({b.sessions}), {_usd(b.mean)}, "
                        f"{_usd(b.excess)} | {concordance(a, b)} |"
                    )
        lines.append("")
    return lines


def _verdicts(study: rv.StudyV2) -> list[str]:
    lines = [
        "## 7. Règle de classement (fixée avant la fenêtre) et verdicts",
        "",
        f"- Une cellule (système, horizon, sens, régime au seuil {_th(rv.PRIMARY)}) est VALIDÉE à un regard "
        f"complet si sa p corrigée par Holm est au plus {_fr(rv.ALPHA_PER_LOOK, 3)}, son net moyen et son "
        f"écart à la référence sont tous deux positifs, avec au moins {rv.MIN_OBS} observations sur "
        f"{rv.MIN_SESSIONS} séances. Sans ces minimums : ÉCHANTILLON INSUFFISANT, jamais validée.",
        "- Classement d'un système, sur les (sens, régime) validés à l'un des deux regards :",
        f"  - aucun : « {rv.NONE} » ;",
        f"  - ACHAT et VENTE validés : « {rv.BOTH_SIDES} » ;",
        f"  - un seul sens, seulement en baissier : « {rv.BEARISH} » ; seulement en haussier : "
        f"« {rv.BULLISH} » ; seulement en latéral : « {rv.LATERAL_ONLY} » ;",
        f"  - un seul sens, plusieurs régimes : « {rv.SEVERAL} ».",
        f"- Le seuil {_th(rv.SENSITIVITY)} ne change jamais le classement : chaque cellule validée y est "
        "notée « même sens », « FRAGILE » ou « non vérifiable ».",
        "- Régimes non jugés : ceux où aucun des deux sens n'a pu être testé au dernier regard complet ; "
        "le système n'y est ni bon ni mauvais, il n'y est pas mesuré.",
        "",
        "| Système | Horizon | Classement | Raison | Seuil 1,96 | Régimes non jugés |",
        "|---|---|---|---|---|---|",
    ]
    for v in study.verdicts:
        lines.append(
            f"| {v.system} | {v.horizon} | {v.label} | {v.reason} | {'; '.join(v.notes) or '-'} | "
            f"{'; '.join(v.unjudged) or '-'} |"
        )
    lines.append("")
    return lines


def _needed(study: rv.StudyV2) -> list[str]:
    index = _index(study)
    lines = [
        "## 8. Échantillons insuffisants et séances nécessaires",
        "",
        f"Au rythme des séances de découverte, nombre de séances qu'une fenêtre neuve devrait compter pour "
        f"qu'une cellule atteigne {rv.MIN_OBS} observations sur {rv.MIN_SESSIONS} séances (minimum d'un "
        f"test) ; pour être validée, il lui faut en plus au moins {study.min_sessions} séances. « jamais "
        "vu » : aucune observation, aucun rythme mesurable.",
        "",
        "| Système | Horizon | Sens | Régime | Obs. (séances) en découverte | Séances nécessaires | Premier "
        f"regard ({rv.LOOKS[0]}) | Second regard ({rv.LOOKS[1]}) |",
        "|---|---|---|---|---|---:|---|---|",
    ]
    for s in study.systems:
        for side in rv.SIDES:
            for regime in rv.REGIMES:
                c = _cell(index, s, side, regime, rv.PRIMARY, rv.ARCHIVE)
                if c.needed is None:
                    lines.append(
                        f"| {s.name} | {s.horizon} | {side} | {_name(regime)} | {c.n} ({c.sessions}) | "
                        "jamais vu | - | - |"
                    )
                    continue
                lines.append(
                    f"| {s.name} | {s.horizon} | {side} | {_name(regime)} | {c.n} ({c.sessions}) | "
                    f"{c.needed} | {'oui' if c.needed <= rv.LOOKS[0] else 'non'} | "
                    f"{'oui' if c.needed <= rv.LOOKS[1] else 'non'} |"
                )
    window = [p for p in (rv.LOOK_1, rv.LOOK_2) if study.calendar.days(p)]
    if window:
        lines += [
            "",
            "Dans la fenêtre, séances encore nécessaires au rythme observé (0 : minimums atteints) :",
            "",
            "| Système | Horizon | Sens | Régime | Partie | Obs. (séances) | Séances encore nécessaires |",
            "|---|---|---|---|---|---|---:|",
        ]
        for part in window:
            for s in study.systems:
                for side in rv.SIDES:
                    for regime in rv.REGIMES:
                        c = _cell(index, s, side, regime, rv.PRIMARY, part)
                        lines.append(
                            f"| {s.name} | {s.horizon} | {side} | {_name(regime)} | {part} | {c.n} "
                            f"({c.sessions}) | {'jamais vu' if c.needed is None else c.needed} |"
                        )
    lines.append("")
    return lines


def _limits(study: rv.StudyV2) -> list[str]:
    archive = len(study.calendar.archive)
    return [
        "## 9. Limites",
        "",
        f"- Découverte : {archive} séance(s), toutes en décembre 2026 ; la fenêtre couvre environ deux mois "
        "d'hiver : aucune conclusion au-delà de ces conditions de marché.",
        "- Le régime est une statistique de la dérive passée de la séance, pas une vérité du marché ; au "
        "seuil 1,0, environ un tiers des barres d'un marché sans dérive serait classé directionnel "
        "(section 2).",
        "- Les observations d'une confluence se chevauchent (une par barre présente) : les tests se font par "
        "séance ; profit factor et drawdown viennent des trades pris un à la fois.",
        "- Les coûts sont ceux de config/costs.yaml (1 MES, commission, un tick de glissement par côté) avec "
        "le stop de risque ; une exécution réelle peut faire moins bien.",
        "- Une cellule validée dit qu'un avantage est peu probable par hasard sur ces séances ; elle ne dit "
        "pas qu'il durera, ni qu'il couvre un compte réel. Avant toute utilisation : mode ombre, puis 1 MES "
        "avec un risque au plus égal à 250 $, exécution entièrement manuelle.",
        "",
    ]


# --------------------------------------------------------------------------------------------------- csv
def cells_csv(study: rv.StudyV2) -> str:
    header = [
        "systeme",
        "type",
        "instrument",
        "horizon",
        "sens",
        "sens_gele",
        "regime",
        "seuil",
        "partie",
        "dans_la_famille",
        "seances_partie",
        "barres_du_regime",
        "observations",
        "seances",
        "par_seance",
        "pour_100_barres",
        "net_moyen",
        "reference",
        "ecart",
        "gagnants",
        "trades",
        "net_par_trade",
        "profit_factor",
        "drawdown_max",
        "part_meilleure_seance",
        "sans_meilleure_seance",
        "p_bootstrap_net",
        "p_exact_net",
        "p_bootstrap_ecart",
        "p_exact_ecart",
        "p",
        "p_holm",
        "statut",
        "manque",
        "seances_necessaires",
    ]
    frozen = {s.name: s.frozen_side or "" for s in study.systems}
    instrument = {s.name: s.instrument for s in study.systems}
    rows = []
    for c in study.cells:
        t = c.trades
        rows.append(
            [
                c.system,
                c.kind,
                instrument.get(c.system, ""),
                c.horizon,
                c.side,
                frozen.get(c.system, ""),
                c.regime,
                c.threshold,
                c.part,
                "oui" if c.in_family else "non",
                c.sessions_part,
                c.exposure,
                c.n,
                c.sessions,
                c.n / c.sessions_part if c.sessions_part else None,
                100 * c.n / c.exposure if c.exposure else None,
                c.mean,
                c.reference,
                c.excess,
                c.win_rate,
                t.count,
                t.mean,
                t.profit_factor if t.count else None,
                t.max_drawdown if t.count else None,
                t.best_share,
                t.without_best,
                c.p_net[0] if c.p_net else None,
                c.p_net[1] if c.p_net else None,
                c.p_excess[0] if c.p_excess else None,
                c.p_excess[1] if c.p_excess else None,
                c.p_value,
                c.adjusted,
                c.status,
                " ; ".join(c.missing),
                c.needed,
            ]
        )
    return _csv(header, rows)


def distribution_csv(study: rv.StudyV2) -> str:
    header = ["niveau", "instrument", "partie", "seance", "tranche_ny", "tranche_paris", "barres"]
    header += [f"{r.lower()}_seuil_1" for r in ORDER] + [f"{r.lower()}_seuil_1_96" for r in ORDER]
    header += ["episodes_baissier_seuil_1", "episodes_lateral_seuil_1", "episodes_haussier_seuil_1"]
    header += ["t_derniere_barre", "derive_ticks"]
    rows: list[list[object]] = []
    for line in study.sessions:
        rows.append(
            [
                "seance",
                line.instrument,
                line.part,
                line.day.isoformat(),
                "",
                "",
                line.bars,
                *(line.counts[0].get(r, 0) for r in ORDER),
                *(line.counts[1].get(r, 0) for r in ORDER),
                *(line.episodes[0].get(r, 0) for r in rv.REGIMES),
                line.final_t,
                line.drift_ticks,
            ]
        )
    for slot in study.slots:
        rows.append(
            [
                "demi_heure",
                slot.instrument,
                slot.part,
                "",
                slot.start,
                slot.local,
                sum(slot.counts[0].values()),
                *(slot.counts[0].get(r, 0) for r in ORDER),
                *(slot.counts[1].get(r, 0) for r in ORDER),
                "",
                "",
                "",
                None,
                None,
            ]
        )
    return _csv(header, rows)


def bars_csv(study: rv.StudyV2, timezone: str) -> str:
    zone = ZoneInfo(timezone)

    def clock(ns: int) -> str:
        return datetime.fromtimestamp(ns / 1e9, UTC).astimezone(zone).strftime("%H:%M:%S")

    rows = [
        [
            b.instrument,
            b.day.isoformat(),
            clock(b.start_ns),
            clock(b.known_ns),
            b.steps,
            b.t,
            b.primary,
            b.sensitivity,
            None if b.gap_ns is None else b.gap_ns / 1e9,
        ]
        for b in study.bars
    ]
    header = ["instrument", "jour", "debut_ny", "connue_ny", "mouvements", "t_derive", "regime_seuil_1"]
    return _csv([*header, "regime_seuil_1_96", "ecart_dernier_mouvement_s"], rows)


# ----------------------------------------------------------------------------------------------- console
def _window_regimes(study: rv.StudyV2) -> list[str]:
    """Console: the regimes of the window at both thresholds, all its sessions together, then each session
    (described, the same counts as section 4.1 of the report; nothing here classifies or judges)."""
    cal = study.calendar
    if not cal.window:
        return []
    lines: list[str] = []
    for inst in sorted({line.instrument for line in study.sessions}):
        texts = []
        for threshold in rv.THRESHOLDS:
            parts = ", ".join(
                f"{_name(x.regime)} {x.bars} barres sur {x.sessions} séance(s)"
                for x in study.available
                if (x.instrument, x.part, x.threshold) == (inst, rv.WINDOW, threshold)
            )
            texts.append(f"seuil {_th(threshold)} : {parts}")
        lines.append(
            f"Fenêtre ({len(cal.window)}/{rv.LOOKS[-1]} séances, {inst}) : "
            + " ; ".join(texts)
            + f" (un test demande au moins {rv.MIN_SESSIONS} séances avec le régime, une validation au "
            f"moins {study.min_sessions})."
        )
        for line in study.sessions:
            if (line.instrument, line.part) != (inst, rv.WINDOW):
                continue
            texts = [
                f"seuil {_th(threshold)} : "
                + ", ".join(f"{_name(regime)} {line.counts[k].get(regime, 0)}" for regime in ORDER)
                for k, threshold in enumerate(rv.THRESHOLDS)
            ]
            lines.append(f"  {line.day.isoformat()} ({line.bars} barres) : " + " ; ".join(texts))
    return lines


def console_lines(study: rv.StudyV2) -> list[str]:
    a = study.audit
    cal = study.calendar
    specs = sorted({s.name for s in study.systems if s.kind == rv.CONFIGURATION})
    lines = [
        f"Régimes V2 (regimes_v2, sceau {study.seal}, gelée le {rv.FROZEN_ON.isoformat()} avant 09:30 New "
        f"York) : {len(study.confluences)} confluence(s) gelée(s) et {len(specs)} fiche(s), "
        f"{len(study.systems)} système(s) avec leurs horizons, {study.family} tests au seuil "
        f"{_th(rv.PRIMARY)}.",
        _window_line(study),
        f"Contrôle sans information future : {a.bars} barres, {a.differences} régime(s) différent(s) du "
        f"recalcul, {a.late} mouvement(s) après la barre, écart minimal {_gap(a.min_gap_ns)} : "
        f"{'RÉUSSI' if _audit_ok(a) else 'ÉCHEC, étude non interprétable'}.",
        *(text.replace("**", "") for text in _warnings(study)),
    ]
    by_inst: dict[tuple[str, int], list[rv.Available]] = {}
    for item in study.available:
        if item.part == rv.ARCHIVE:
            by_inst.setdefault((item.instrument, THRESHOLD_INDEX[item.threshold]), []).append(item)
    for inst in sorted({line.instrument for line in study.sessions}):
        texts = []
        for k, threshold in enumerate(rv.THRESHOLDS):
            parts = ", ".join(
                f"{_name(x.regime)} {x.bars} barres sur {x.sessions} séance(s)" for x in by_inst[(inst, k)]
            )
            texts.append(f"seuil {_th(threshold)} : {parts}")
        lines.append(f"Découverte ({len(cal.archive)} séances, {inst}) : " + " ; ".join(texts) + ".")
    lines += [f"  {text.replace('**', '')}" for text in shortages(study)]
    lines += _window_regimes(study)
    index = _index(study)
    lines.append(
        f"Par système en découverte (exploratoire, seuil {_th(rv.PRIMARY)} ; observations/séances, net moyen "
        "après coûts, écart à la référence) :"
    )
    for s in study.systems:
        for side in rv.SIDES:
            texts = []
            for regime in rv.REGIMES:
                c = _cell(index, s, side, regime, rv.PRIMARY, rv.ARCHIVE)
                texts.append(
                    f"{_name(regime)} {c.n}/{c.sessions}"
                    + (f" {_usd(c.mean)} (écart {_usd(c.excess)})" if c.n else "")
                )
            lines.append(f"  {s.name} {s.horizon} {side} : " + " | ".join(texts))
    if not any(cal.complete(p) for p in (rv.LOOK_1, rv.LOOK_2)):
        lines.append(
            f"Verdicts : aucun avant le premier regard ({len(cal.window)}/{rv.LOOKS[0]} séances) ; les "
            "séances de découverte décrivent, elles ne démontrent rien."
        )
    else:
        lines.append("Verdicts (règle fixée avant la fenêtre) :")
        lines += [f"  {v.system} {v.horizon} : {v.label} ({v.reason})" for v in study.verdicts]
    return lines
