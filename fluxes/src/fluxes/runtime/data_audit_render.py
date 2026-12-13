"""Report of the data audit (directive phase 1, docs/formulas/audit_donnees_v1.md): ``1_audit_donnees.md``,
its tables and the registry saying, for every field and variable, whether it is RAW, CALCULATED or an
APPROXIMATION, from which source fields, and which engine reads it. The registry is written from the code of
the engines (each entry is checked by the tests against the bridge protocol and the FederGEX mapping)."""

from __future__ import annotations

import csv
import io
import math
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from typing import Final

from fluxes.normalization.federgex_mapping import FederGexMapping
from fluxes.runtime.data_audit import DayAudit, Delays, IntegratedDay, KindAudit, quantile
from fluxes.runtime.inventory import StreamInventory

# ==================================================================================== registry
BRIDGE_FIELDS: Final[Mapping[str, tuple[tuple[str, str], ...]]] = {
    "trade": (
        ("px", "lu : prix de la transaction"),
        ("sz", "lu : quantité"),
        ("aggr", "lu : côté agresseur tel que Quantower le transmet (jamais estimé quand il manque)"),
        ("tid", "non lu : identifiant de transaction"),
        ("tdir", "non lu : direction de tick de la plateforme"),
    ),
    "quote": (
        ("bid", "lu : meilleur prix acheteur"),
        ("bsz", "lu : taille au meilleur acheteur"),
        ("ask", "lu : meilleur prix vendeur"),
        ("asz", "lu : taille au meilleur vendeur"),
    ),
    "l2": (
        ("side", "lu : côté du niveau"),
        ("px", "lu : prix du niveau"),
        ("sz", "lu : taille affichée"),
        ("closed", "lu : niveau retiré"),
        ("id", "lu seulement pour reconnaître un carnet ordre par ordre"),
        ("n", "non lu : nombre d'ordres au niveau"),
        ("prio", "non lu : priorité"),
        ("implied", "non lu : liquidité implicite"),
    ),
    "mbp": (("req", "lu : numéro de lecture du carnet (synchronisation)"),),
}
"""Per message type, every field the bridge may send (besides the times ``ts``/``tk`` and the book levels) and
what the order-flow engine (4.4) does with it."""
LEVEL_FIELDS: Final[Mapping[str, tuple[tuple[str, str], ...]]] = {
    "dom": (
        ("orders", "non lu : nombre d'ordres du niveau"),
        ("order_id", "non lu : un prix en double dans un instantané signale un carnet ordre par ordre"),
        ("closed", "lu : niveau retiré"),
    ),
    "mbp": (
        ("orders", "non lu : nombre d'ordres du niveau"),
        ("time", "non lu : heure du niveau"),
    ),
}
_ENGINES: Final = "4.1 options, 4.2 gamma, 4.3 greeks, 4.7 intermarché"
_PULSE: Final = "4.2 gamma (impulsions Flow / Build)"
_SHARE: Final = "4.2 gamma (part des ajouts)"
FEDERGEX_READ: Final[Mapping[str, str]] = {
    "ticker": "normalisation : contrôle du canal",
    "status": "fraîcheur (moniteur FederGEX)",
    "timestamp": "fraîcheur (moniteur) ; heure source des moteurs options",
    "age_ms": "fraîcheur (moniteur)",
    "fetchedAt": "validation seulement (fluxes valider options)",
    "session_id": "validation seulement (fluxes valider options)",
    "spot": _ENGINES,
    "zeroGamma": _ENGINES,
    "majorPosVol": _ENGINES,
    "majorNegVol": _ENGINES,
    "netGexVol": "4.1 options (signe et variation)",
    "netGexOi": "4.1 options (signe)",
    "strikes[].spx": "4.2 gamma (profil par strike)",
    "strikes[].gammaVol": "4.2 gamma (profil par strike)",
    "strikes[].gammaOi": "4.2 gamma (profil par strike)",
    **{f"{t}[].{k}": _PULSE for t in ("flow", "build") for k in ("price", "lastPulseTime", "lastPulseAmt")},
    **{f"{t}[].lastPulseIsAdd": _PULSE for t in ("flow", "build")},
    **{f"{t}[].{k}": _SHARE for t in ("flow", "build") for k in ("addCount", "removeCount")},
    "build[].net": "4.2 gamma (Build net)",
    "state.*.sourceTimestamp": "fraîcheur (moniteur) ; heure source de 4.3 greeks",
    "state.*.strikes[].strike": "4.3 greeks (IV par strike)",
    "state.*.strikes[].callIv": "4.3 greeks (IV par strike)",
    "state.*.strikes[].putIv": "4.3 greeks (IV par strike)",
    **{f"state.*.summary.{k}": "4.3 greeks (signes et sommes)" for k in ("net", "positive", "negative")},
    **{
        f"state.*.summary.{x}.{k}": "4.3 greeks (extrêmes)"
        for x in ("maxPositive", "maxNegative")
        for k in ("strike", "value")
    },
}
"""Paths of a FederGEX response that an engine, the freshness monitor or the validation reads."""


def federgex_class(path: str, mapping: FederGexMapping) -> tuple[str, str]:
    """(class, reader) of a leaf path: LU, NORMALISE_NON_LU, CONNU_NON_LU or INCONNU."""
    if path in FEDERGEX_READ:
        return "LU", FEDERGEX_READ[path]
    if path in mapping.mapped_paths():
        return "NORMALISE_NON_LU", "normalisé par la correspondance, lu par aucun moteur"
    if path in mapping.known_unused:
        return "CONNU_NON_LU", "connu, volontairement non normalisé (sens inconnu ou redondant)"
    return "INCONNU", "absent de la correspondance : ni normalisé ni lu"


BRUTE: Final = "BRUTE"
CALCULEE: Final = "CALCULEE"
APPROXIMATION: Final = "APPROXIMATION"
NEED_NATURE: Final[Mapping[str, tuple[str, str, str]]] = {
    "prix": (CALCULEE, "trade px, sz", "calcul exact sur les transactions reçues"),
    "agresseur": (
        CALCULEE,
        "trade aggr (champ brut de la plateforme)",
        "côté agresseur transmis par Quantower : provenance bourse non prouvée ; une transaction sans côté "
        "rend la barre incomplète, jamais estimée",
    ),
    "carnet": (
        APPROXIMATION,
        "l2, mbp (carnet agrégé par prix)",
        "ajouts et retraits déduits des variations de taille affichée : annulations et exécutions non "
        "séparables, aucun ordre individuel, aucune file d'attente",
    ),
}
"""Nature of the events of the ES stream, by what they need complete on their bar (``fusion.data_need``)."""
CONDITION_NATURE: Final = (
    ("periode", CALCULEE, "heure de la barre", "aucune"),
    ("volatilite", CALCULEE, "prix ES (4.6)", "rang parmi les valeurs de référence des séances enregistrées"),
    ("tendance_volatilite", CALCULEE, "prix ES (4.6)", "idem"),
    ("directionnalite", CALCULEE, "prix ES (4.6)", "idem"),
    ("volume", CALCULEE, "volume ES (4.6)", "idem"),
    ("structure", CALCULEE, "prix ES (4.5)", "pivots confirmés seulement après coup (délai de la méthode)"),
    ("regime_structure", CALCULEE, "prix ES (4.5)", "idem"),
    ("options_fraicheur", CALCULEE, "timestamp, age_ms, status (FederGEX)", "seuils de config/sources"),
    ("options_spot_zero_gamma", CALCULEE, "spot, zeroGamma (FederGEX)", "position du sous-jacent, pas d'ES"),
    ("options_niveaux_majeurs", CALCULEE, "spot, majorPosVol, majorNegVol", "idem"),
    ("options_gex_vol", CALCULEE, "signe de netGexVol", "échelle et convention de signe non publiées"),
    ("options_gex_oi", CALCULEE, "signe de netGexOi", "idem"),
    ("options_dex", CALCULEE, "signe de state.delta.summary.net", "idem"),
    ("options_vanna", CALCULEE, "signe de state.vanna.summary.net", "idem"),
    ("options_charm", CALCULEE, "signe de state.charm.summary.net", "idem"),
    ("options_variation_gex_vol", CALCULEE, "variation de netGexVol", "seuil de la méthode 4.1"),
    (
        "intermarche_correspondance",
        CALCULEE,
        "spot SPX et prix ES appariés (4.7)",
        "rapport mesuré, pas un fait",
    ),
    (
        "intermarche_es_",
        APPROXIMATION,
        "niveaux SPX ramenés sur ES par le rapport mesuré (4.7)",
        "un strike SPX n'est pas un niveau ES : correspondance approchée",
    ),
)
"""Nature of the conditions of the fusion table (matched by the longest prefix)."""
OPTIONS_EVENT_NATURE: Final = (
    CALCULEE,
    "champs FederGEX de la colonne « lu par »",
    "expositions dans l'échelle propre au fournisseur ; aucune échéance ni séparation calls/puts fournie",
)


def condition_nature(name: str) -> tuple[str, str, str]:
    best = max(
        (row for row in CONDITION_NATURE if name.startswith(row[0])), key=lambda r: len(r[0]), default=None
    )
    return (best[1], best[2], best[3]) if best else ("NON_CLASSEE", "-", "-")


# ===================================================================================== formats
def _fr(value: float | None, digits: int = 1) -> str:
    return (
        "-"
        if value is None or math.isnan(value) or math.isinf(value)
        else f"{value:.{digits}f}".replace(".", ",")
    )


def _pct(part: float, whole: float) -> str:
    return "-" if not whole else f"{100 * part / whole:.1f} %".replace(".", ",")


def _csv(header: Sequence[str], rows: Iterable[Sequence[object]]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";", lineterminator="\n")
    writer.writerow(header)
    for row in rows:
        writer.writerow(["" if v is None else _fr(v, 3) if isinstance(v, float) else v for v in row])
    return out.getvalue()


def _delays(d: Delays) -> str:
    if not d.n:
        return "-"
    neg = f", {d.negative} négatif(s)" if d.negative else ""
    return f"médiane ≤ {_fr(d.quantile(0.5))} ms, p95 ≤ {_fr(d.quantile(0.95))} ms, max {_fr(d.high)} ms{neg}"


def _spread(values: Sequence[float], unit: str) -> str:
    if not values:
        return "-"
    return (
        f"médiane {_fr(quantile(values, 0.5))} {unit}, p95 {_fr(quantile(values, 0.95))} {unit}, "
        f"max {_fr(max(values))} {unit} (n = {len(values)})"
    )


def _cadence(kind: KindAudit) -> tuple[float | None, float | None, int, int]:
    """Messages per second of the session: median, p95, max, seconds without any."""
    if not len(kind.per_second):
        return None, None, 0, 0
    ordered = sorted(kind.per_second)
    return quantile(ordered, 0.5), quantile(ordered, 0.95), ordered[-1], ordered.count(0)


def _top(counter: Counter[str], limit: int = 6) -> str:
    total = sum(counter.values())
    return ", ".join(f"{k} {_pct(v, total)}" for k, v in counter.most_common(limit)) or "-"


def _per_field(values: Counter[str]) -> str:
    """``field=value`` counts as « field : value share, ... » with shares within each field."""
    fields: dict[str, Counter[str]] = {}
    for key, n in values.items():
        name, _, value = key.partition("=")
        fields.setdefault(name, Counter())[value] += n
    return " ; ".join(f"{name} : {_top(counter, 12)}" for name, counter in sorted(fields.items()))


def _stream(day: DayAudit, source: str, name: str) -> StreamInventory | None:
    return next((s for s in day.inventory.streams if s.source == source and s.name == name), None)


def _usable(day: DayAudit, stream: StreamInventory | None) -> str:
    span = day.inventory.session.end_ns - day.inventory.session.start_ns
    return "-" if stream is None else f"{_pct(stream.usable_ns, span)} de la séance ({stream.status.value})"


# ======================================================================================= report
def report_lines(
    days: Sequence[DayAudit],
    integrated: Mapping[tuple[str, str], IntegratedDay],
    mapping: FederGexMapping,
    command: str,
) -> list[str]:
    lines = [
        "# 1. Audit des données et des outils",
        "",
        f"Commande : `{command}`. Lecture seule des archives scellées (chaque segment vérifié contre son "
        "manifeste) et des tables de fusion des rejeux. Aucune valeur de marché n'est écrite : comptes, "
        "parts, "
        "délais et noms de champs. Rapport sur votre PC, à ne pas publier.",
        "",
        "Trois niveaux, jamais confondus : **archivé** (ce que contiennent les segments), **exploitable** "
        "(lignes acceptées par le contrôle strict, réponses qui sont des snapshots du canal, périodes que "
        "l'inventaire n'exclut pas) et **intégré** (barres des tables de fusion, celles qu'étudie le "
        "laboratoire).",
        "",
        *_summary(days, integrated),
        *_bridge_section(days),
        *_federgex_section(days, mapping),
        *_integrated_section(integrated),
        *_registry_section(),
        *_absent_section(days),
    ]
    return lines


def _summary(days: Sequence[DayAudit], integrated: Mapping[tuple[str, str], IntegratedDay]) -> list[str]:
    lines = [
        "## 1.1 Résumé par séance",
        "",
        "| Jour | Source | Archivé | Exploitable | Intégré |",
        "|---|---|---|---|---|",
    ]
    for day in days:
        for sym, audit in sorted(day.bridge.items()):
            market = sum(k.lines for k in audit.kinds.values())
            rejected = sum(audit.rejected.values())
            bars = [v for (d, s), v in integrated.items() if d == day.day and s == sym]
            integ = (
                f"{bars[0].bars} barres, {_pct(bars[0].ok, bars[0].bars)} de qualité OK"
                if bars
                else "aucune barre"
            )
            lines.append(
                f"| {day.day} | Quantower {sym} | {market + rejected} lignes de données "
                f"({rejected} rejetée(s) par le contrôle strict) | {market} lignes de marché acceptées ; "
                "utilisable "
                f"{_usable(day, _stream(day, 'Quantower', sym))} | {integ} |"
            )
        for ch, fg in sorted(day.federgex.items()):
            stream = _stream(day, "FederGEX", ch)
            counts = stream.counts if stream else {}
            archived = fg.responses + counts.get("invalides", 0) + counts.get("erreurs_http", 0)
            readable = fg.responses - sum(fg.unreadable.values())
            lines.append(
                f"| {day.day} | FederGEX {ch} | {archived} réponses | {readable} snapshots lisibles ; "
                f"utilisable {_usable(day, stream)} | contexte des barres (voir 1.4) |"
            )
        if day.inventory.unsealed or day.inventory.corrupt:
            lines.append(
                f"| {day.day} | segments écartés | {len(day.inventory.unsealed)} non scellé(s), "
                f"{len(day.inventory.corrupt)} corrompu(s) | non utilisés | - |"
            )
    return [*lines, ""]


def _bridge_section(days: Sequence[DayAudit]) -> list[str]:
    lines = [
        "## 1.2 Quantower (Rithmic) : flux bruts de la passerelle",
        "",
        "Cadence : messages reçus pendant chaque seconde de la séance régulière. Délais : passerelle - heure "
        "source (deux horloges : la source et le PC), réception - passerelle (une horloge : le PC), "
        "réception - "
        "heure source. Délais par classes logarithmiques (≈ 12 %) : « ≤ » borne la classe ; un délai négatif "
        "est une heure source postérieure à la réception (horloges décalées).",
        "",
    ]
    for day in days:
        for sym, audit in sorted(day.bridge.items()):
            lines.append(f"### {day.day} - {sym}")
            lines.append("")
            lines.append(
                "| Type | Lignes | En séance | Cadence /s (médiane, p95, max) | Secondes sans message | "
                "Passerelle - source | Réception - passerelle | Hors ordre | Heures (U/L/N/absent) |"
            )
            lines.append("|---|---|---|---|---|---|---|---|---|")
            for name, kind in sorted(audit.kinds.items()):
                med, p95, top, empty = _cadence(kind)
                lines.append(
                    f"| {name} | {kind.lines} | {kind.in_session} | {_fr(med, 0)} ; {_fr(p95, 0)} ; {top} | "
                    f"{_pct(empty, len(kind.per_second))} | {_delays(kind.bridge_delay)} | "
                    f"{_delays(kind.local_delay)} | {kind.out_of_order} | {_top(kind.time_kinds)} |"
                )
            lines.append("")
            lines.append(
                f"- Séquence : {audit.seq_messages} messages numérotés ; perdus pendant une liaison "
                f"{audit.lost_in_link}, entre deux liaisons (passerelle sans récepteur) "
                f"{audit.lost_between_links} ; retours en arrière {audit.seq_backwards}."
            )
            if audit.rejected:
                lines.append(
                    f"- Lignes rejetées par le contrôle strict : {sum(audit.rejected.values())} "
                    f"({'; '.join(f'{r} : {n}' for r, n in audit.rejected.most_common(4))})."
                )
            lines.append(
                f"- Liaisons {len(audit.links)}, suivis {', '.join(sorted(audit.runs)) or '-'} ; battements "
                f"{audit.heartbeats} (états : {_top(audit.states)}) ; file d'attente max {audit.queue_max} ; "
                f"pertes déclarées pendant les liaisons : "
                f"{', '.join(f'{k} {v}' for k, v in sorted(audit.lost_counters.items())) or 'aucune'}."
            )
            if audit.hello:
                lines.append(f"- Configuration annoncée (hello) : {', '.join(sorted(audit.hello))}.")
            lines += _fields_lines(audit.kinds)
            lines.append("")
    return lines


def _fields_lines(kinds: Mapping[str, KindAudit]) -> list[str]:
    lines = ["", "| Type | Champ | Présent | Null | Absent | Usage par FLUXES |", "|---|---|---|---|---|---|"]
    for name, fields in BRIDGE_FIELDS.items():
        kind = kinds.get(name)
        if kind is None:
            continue
        for field_name, use in fields:
            present, null = kind.present[field_name], kind.null[field_name]
            absent = kind.lines - present - null
            lines.append(
                f"| {name} | {field_name} | {_pct(present, kind.lines)} | {_pct(null, kind.lines)} | "
                f"{_pct(absent, kind.lines)} | {use} |"
            )
    lines.append("")
    for name, kind in sorted(kinds.items()):
        if kind.values:
            lines.append(f"- {name}, valeurs : {_per_field(kind.values)}.")
        if kind.tick_checked:
            lines.append(
                f"- {name}, prix hors de la grille du tick : {kind.off_tick} sur {kind.tick_checked}."
            )
        if name == "quote" and kind.lines:
            lines.append(f"- quote, meilleur acheteur ≥ meilleur vendeur (croisé) : {kind.crossed}.")
        if name == "l2":
            lines.append(
                f"- l2, messages où un prix porte plusieurs identifiants vivants (signe d'ordre par ordre) : "
                f"{kind.several_ids}."
            )
        if name in LEVEL_FIELDS and kind.lines:
            per_side = ", ".join(f"{k} niveaux : {v}" for k, v in sorted(kind.levels.items()))
            uses = "; ".join(
                f"{f} {_pct(kind.level_fields[f], kind.level_total)} des niveaux ({use})"
                for f, use in LEVEL_FIELDS[name]
            )
            lines.append(f"- {name}, instantanés par nombre de niveaux transmis : {per_side}.")
            lines.append(f"- {name}, champs des niveaux : {uses}.")
            if name == "dom":
                lines.append(f"- dom, prix en double dans un instantané : {kind.duplicate_price}.")
    return lines


def _federgex_section(days: Sequence[DayAudit], mapping: FederGexMapping) -> list[str]:
    lines = [
        "## 1.3 FederGEX : réponses, fraîcheur et champs",
        "",
        "| Jour | Canal | Réponses valides | En séance | Illisibles | Invalides | Erreurs HTTP | Identiques "
        "à la précédente | Statuts | Intervalle entre réponses | Réception - timestamp | age_ms annoncé | "
        "Réception - plus ancien Greek |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    paths: dict[tuple[str, str], list[int]] = {}
    responses: Counter[str] = Counter()
    missing: Counter[tuple[str, str]] = Counter()
    for day in days:
        for ch, fg in sorted(day.federgex.items()):
            counts = s.counts if (s := _stream(day, "FederGEX", ch)) else {}
            lines.append(
                f"| {day.day} | {ch} | {fg.responses} | {fg.in_session} | {sum(fg.unreadable.values())} | "
                f"{counts.get('invalides', 0)} | {counts.get('erreurs_http', 0)} | "
                f"{_pct(fg.identical, fg.responses)} | {_top(fg.statuses)} | "
                f"{_spread(fg.intervals_s, 's')} | "
                f"{_spread(fg.snapshot_delay_ms, 'ms')} | {_spread(fg.age_ms, 'ms')} | "
                f"{_spread(fg.greeks_delay_ms, 'ms')} |"
            )
            responses[ch] += fg.responses - sum(fg.unreadable.values())
            for path, cell in fg.paths.items():
                total = paths.setdefault((ch, path), [0] * 6)
                for i, n in enumerate(cell):
                    total[i] += n
            missing.update({(ch, p): n for p, n in fg.missing.items()})
    lines += ["", "### Chemins des réponses (toutes les séances auditées)", ""]
    lines.append(
        "| Canal | Chemin | Classe | Lu par | Réponses qui l'ont | Valeurs | Null | Non finies | Texte ou "
        "booléen | Zéro |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for (ch, path), cell in sorted(paths.items()):
        klass, reader = federgex_class(path, mapping)
        lines.append(
            f"| {ch} | `{path}` | {klass} | {reader} | {_pct(cell[0], responses[ch])} | {cell[1]} | "
            f"{_pct(cell[2], cell[1])} | {cell[3]} | {_pct(cell[4], cell[1])} | {_pct(cell[5], cell[1])} |"
        )
    absent = sorted((ch, p) for ch in responses for p in FEDERGEX_READ if (ch, p) not in paths)
    if absent:
        lines.append("")
        lines.append(
            "Chemins lus par FLUXES mais jamais vus dans ces réponses : "
            + ", ".join(f"{ch} `{p}`" for ch, p in absent)
            + "."
        )
    if missing:
        lines.append("")
        lines.append(
            "Chemins de la correspondance absents de certaines réponses : "
            + ", ".join(f"{ch} `{p}` {n}" for (ch, p), n in missing.most_common(12))
            + "."
        )
    return [*lines, ""]


def _integrated_section(integrated: Mapping[tuple[str, str], IntegratedDay]) -> list[str]:
    lines = [
        "## 1.4 Intégré : barres des tables de fusion",
        "",
        "| Jour | Symbole | Barres | Qualité OK | Prix complets | Agresseur complet | Carnet complet | "
        "Moteur arrêté | Contexte options frais |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    if not integrated:
        return [*lines, "", "Aucune table de fusion lue : niveau intégré non mesuré.", ""]
    names: set[str] = set()
    events: Counter[tuple[str, str, str]] = Counter()
    options: Counter[str] = Counter()
    for (day, sym), entry in sorted(integrated.items()):
        names |= set(entry.known)
        events.update(entry.events)
        options.update(entry.options_events)
        lines.append(
            f"| {day} | {sym} | {entry.bars} | {_pct(entry.ok, entry.bars)} | "
            f"{_pct(entry.complete['prix'], entry.bars)} | {_pct(entry.complete['agresseur'], entry.bars)} | "
            f"{_pct(entry.complete['carnet'], entry.bars)} | {entry.stopped} | "
            f"{_pct(entry.known['options_fraicheur'], entry.bars)} |"
        )
    bars = sum(e.bars for e in integrated.values())
    lines += [
        "",
        "| Condition | Barres où elle est connue | Nature | Source | Limite |",
        "|---|---|---|---|---|",
    ]
    for name in sorted(names):
        known = sum(e.known[name] for e in integrated.values())
        nature, source, limit = condition_nature(name)
        lines.append(f"| {name} | {_pct(known, bars)} | {nature} | {source} | {limit} |")
    lines += ["", "| Événement (source/genre) | Barres | Besoin | Nature | Limite |", "|---|---|---|---|---|"]
    for (source, kind, need), n in sorted(events.items()):
        nature, _, limit = NEED_NATURE.get(need, ("NON_CLASSEE", "-", "-"))
        lines.append(f"| {source}/{kind} | {n} | {need} | {nature} | {limit} |")
    if options:
        lines.append("")
        lines.append(
            f"Événements options connus pendant une barre (nature {OPTIONS_EVENT_NATURE[0]} : "
            f"{OPTIONS_EVENT_NATURE[2]}) : "
            + ", ".join(f"{k} {v} barres" for k, v in sorted(options.items()))
            + "."
        )
    return [*lines, ""]


def _registry_section() -> list[str]:
    lines = [
        "## 1.5 Registre : brut, calculé, approximation",
        "",
        "- **BRUTE** : champ transmis tel quel par la source. **CALCULEE** : fonction exacte de champs bruts "
        "(signe, somme, rang). **APPROXIMATION** : estimation de ce qui n'est pas observé directement.",
        "- Les tableaux 1.2 (colonne « Usage par FLUXES »), 1.3 (classe et « lu par ») et 1.4 (nature) "
        "appliquent ce registre ; il est écrit d'après le code des moteurs et vérifié par les tests contre "
        "le "
        "protocole de la passerelle et la correspondance FederGEX.",
        "",
    ]
    return lines


def _absent_section(days: Sequence[DayAudit]) -> list[str]:
    trades = [k for d in days for a in d.bridge.values() for n, k in a.kinds.items() if n == "trade"]
    total = sum(k.lines for k in trades)
    tid = sum(k.present["tid"] for k in trades)
    l2 = [k for d in days for a in d.bridge.values() for n, k in a.kinds.items() if n == "l2"]
    several = sum(k.several_ids for k in l2)
    mbp = Counter[str]()
    for d in days:
        for a in d.bridge.values():
            if "mbp" in a.kinds:
                mbp.update(a.kinds["mbp"].levels)
    levels = ", ".join(f"{k} : {v}" for k, v in sorted(mbp.items()))
    lines = [
        "## 1.6 Limites mesurées des archives",
        "",
        f"- Identifiant de transaction (tid) : présent sur {_pct(tid, total)} des {total} transactions "
        "(non lu par FLUXES).",
        f"- Carnet ordre par ordre : {several} message(s) l2 avec plusieurs identifiants vivants à un prix. "
        + (
            "Signe d'un carnet ordre par ordre : le moteur invalide alors son carnet ; à examiner."
            if several
            else "Aucun signe : le carnet est agrégé par prix ; annulations, file d'attente et ordres "
            "individuels ne sont pas mesurables, les retraits du carnet sont une APPROXIMATION."
        ),
        f"- Niveaux du carnet par prix (mbp) réellement transmis : {levels or 'aucun instantané'}.",
        "- FederGEX : expositions agrégées par strike et par sous-jacent ; aucune échéance, aucune "
        "séparation "
        "calls/puts (hors IV par strike), aucune donnée par contrat d'option ni de positionnement des "
        "teneurs "
        "de marché.",
        "- Intermarché : seuls les symboles listés en 1.2 et les canaux FederGEX listés en 1.3 sont "
        "archivés.",
        "",
    ]
    return lines


# ======================================================================================= tables
def _dq(d: Delays) -> tuple[float | None, float | None, float | None, int]:
    return d.quantile(0.5), d.quantile(0.95), d.high if d.n else None, d.negative


def _q(values: Sequence[float]) -> tuple[float | None, float | None, float | None]:
    return quantile(values, 0.5), quantile(values, 0.95), max(values, default=None)


_DELAY_COLUMNS: Final = tuple(
    f"{what}_{stat}"
    for what in ("passerelle_source", "reception_passerelle", "reception_source")
    for stat in ("mediane_ms", "p95_ms", "max_ms", "negatifs")
)


def bridge_csv(days: Sequence[DayAudit]) -> str:
    rows = [
        [
            *(day.day, sym, name, k.lines, k.in_session, *_cadence(k), *_dq(k.bridge_delay)),
            *(*_dq(k.local_delay), *_dq(k.total_delay), k.out_of_order),
            *(k.time_kinds[x] for x in ("U", "L", "N", "absent")),
            *(audit.lost_in_link, audit.lost_between_links, sum(audit.rejected.values())),
        ]
        for day in days
        for sym, audit in sorted(day.bridge.items())
        for name, k in sorted(audit.kinds.items())
    ]
    header = (
        *("jour", "symbole", "type", "lignes", "en_seance", "cadence_mediane_s", "cadence_p95_s"),
        *("cadence_max_s", "secondes_sans_message", *_DELAY_COLUMNS, "hors_ordre"),
        *("heures_U", "heures_L", "heures_N", "heures_absentes"),
        *("perdus_pendant_liaison", "perdus_entre_liaisons", "lignes_rejetees"),
    )
    return _csv(header, rows)


def fields_csv(days: Sequence[DayAudit]) -> str:
    rows = []
    for day in days:
        for sym, audit in sorted(day.bridge.items()):
            for name, fields in BRIDGE_FIELDS.items():
                k = audit.kinds.get(name)
                if k is None:
                    continue
                for f, use in fields:
                    present, null = k.present[f], k.null[f]
                    rows.append(
                        [day.day, sym, name, f, k.lines, present, null, k.lines - present - null, use]
                    )
    header = ("jour", "symbole", "type", "champ", "lignes", "present", "null", "absent", "usage")
    return _csv(header, rows)


def federgex_csv(days: Sequence[DayAudit]) -> str:
    rows = []
    for day in days:
        for ch, fg in sorted(day.federgex.items()):
            counts = st.counts if (st := _stream(day, "FederGEX", ch)) else {}
            rows.append(
                [
                    *(day.day, ch, fg.responses, fg.in_session, sum(fg.unreadable.values())),
                    *(counts.get("invalides", 0), counts.get("erreurs_http", 0), fg.identical),
                    *(*_q(fg.intervals_s), *_q(fg.snapshot_delay_ms), *_q(fg.age_ms)),
                    *(*_q(fg.fetch_delay_ms), *_q(fg.greeks_delay_ms)),
                    " | ".join(f"{k}={v}" for k, v in sorted(fg.statuses.items())),
                ]
            )
    spreads = (
        "intervalle_s",
        "reception_timestamp_ms",
        "age_ms",
        "reception_fetchedat_ms",
        "reception_greeks_ms",
    )
    header = (
        *("jour", "canal", "reponses_valides", "en_seance", "illisibles", "invalides", "erreurs_http"),
        "identiques_a_la_precedente",
        *(f"{what}_{stat}" for what in spreads for stat in ("mediane", "p95", "max")),
        "statuts",
    )
    return _csv(header, rows)


def paths_csv(days: Sequence[DayAudit], mapping: FederGexMapping) -> str:
    rows = []
    for day in days:
        for ch, fg in sorted(day.federgex.items()):
            for path, cell in sorted(fg.paths.items()):
                klass, reader = federgex_class(path, mapping)
                rows.append([day.day, ch, path, klass, reader, *cell, fg.missing.get(path, 0)])
    header = (
        "jour", "canal", "chemin", "classe", "lu_par", "reponses_avec_le_chemin", "valeurs", "null",
        "non_finies", "texte_ou_booleen", "zero", "absent_de_reponses",
    )  # fmt: skip
    return _csv(header, rows)


def integrated_csv(integrated: Mapping[tuple[str, str], IntegratedDay]) -> str:
    rows = [
        [day, sym, e.bars, e.ok, e.complete["prix"], e.complete["agresseur"], e.complete["carnet"], e.stopped,
         e.known["options_fraicheur"], e.degraded_events]
        for (day, sym), e in sorted(integrated.items())
    ]  # fmt: skip
    header = (
        "jour", "symbole", "barres", "qualite_ok", "prix_complets", "agresseur_complet", "carnet_complet",
        "moteur_arrete", "contexte_options_connu", "barres_avec_evenement_degrade",
    )  # fmt: skip
    return _csv(header, rows)


def registry_csv(mapping: FederGexMapping) -> str:
    rows: list[list[object]] = []
    for name, fields in BRIDGE_FIELDS.items():
        rows += [["Quantower", f"{name}.{f}", BRUTE, use] for f, use in fields]
    for name, fields in LEVEL_FIELDS.items():
        rows += [["Quantower", f"{name}.niveau.{f}", BRUTE, use] for f, use in fields]
    for path in sorted(mapping.mapped_paths() | set(mapping.known_unused)):
        rows.append(["FederGEX", path, BRUTE, " : ".join(federgex_class(path, mapping))])
    for need, (nature, source, limit) in NEED_NATURE.items():
        rows.append(["événements ES", f"besoin {need}", nature, f"{source} ; {limit}"])
    for prefix, nature, source, limit in CONDITION_NATURE:
        rows.append(["conditions", prefix, nature, f"{source} ; {limit}"])
    rows.append(
        ["événements options", "options, gamma, greeks", OPTIONS_EVENT_NATURE[0], OPTIONS_EVENT_NATURE[2]]
    )
    return _csv(("source", "champ_ou_variable", "nature", "usage_source_limite"), rows)


def console_lines(days: Sequence[DayAudit], integrated: Mapping[tuple[str, str], IntegratedDay]) -> list[str]:
    lines = [f"Audit des données : {len(days)} jour(s) de New York lus."]
    for day in days:
        parts = []
        for sym, audit in sorted(day.bridge.items()):
            n = sum(k.lines for k in audit.kinds.values())
            lost = audit.lost_in_link + audit.lost_between_links
            parts.append(
                f"{sym} {n} lignes de marché ({lost} perdues, {sum(audit.rejected.values())} rejetées)"
            )
        for ch, fg in sorted(day.federgex.items()):
            same = f" ({_pct(fg.identical, fg.responses)} identiques à la précédente)" if fg.responses else ""
            parts.append(f"FederGEX {ch} {fg.responses} réponses{same}")
        bars = sum(e.bars for (d, _), e in integrated.items() if d == day.day)
        parts.append(f"{bars} barres intégrées")
        lines.append(f"  {day.day} : " + " ; ".join(parts))
    return lines
