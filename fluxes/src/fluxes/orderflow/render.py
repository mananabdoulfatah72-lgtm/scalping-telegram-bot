"""French rendering of the order-flow bars, of their analysis v1 and of the end-of-stream report, and
their JSON form.

Prices are shown in points of the instrument (from its tick grid), volumes in contracts. These
outputs describe the user's market data: personal use only, never to be published.
"""

from __future__ import annotations

import itertools
import math
import statistics
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any, Final

from fluxes.contracts.events import NATURE_FR, QUALITY_FR
from fluxes.core.enums import AggressorSide, BookSide, QualityStatus
from fluxes.core.instruments import InstrumentSpec
from fluxes.core.metrics import MetricValue
from fluxes.core.text import percent
from fluxes.core.time import NS_PER_MS, NS_PER_S, format_ns_iso, ns_to_zone
from fluxes.orderflow.analysis import (
    RULES_CORRECTED,
    AbsorptionCheck,
    AnalysisStep,
    AuctionEdge,
    EventKind,
    FlowEvent,
    Revision,
    SideFlow,
    SymbolAnalyzer,
)
from fluxes.orderflow.bars import FlowBar
from fluxes.orderflow.book import Level, LevelDifference
from fluxes.orderflow.detectors import BarMeasures
from fluxes.orderflow.engine import (
    AGGRESSOR_PROVENANCE,
    EPISODE_JOIN_NS,
    HEARTBEAT_PERIOD_NS,
    LOST_AT_OPEN,
    LOST_BETWEEN_LINKS,
    LOST_IN_LINK,
    MBO_REASON,
    DelayEpisode,
    OrderFlowSettings,
    SymbolFlow,
)
from fluxes.orderflow.measures import VolumeZone

STATUS_FR: Final = QUALITY_FR
_SIDE_FR: Final[Mapping[BookSide, str]] = {BookSide.BID: "bid", BookSide.ASK: "ask"}


def price(spec: InstrumentSpec, ticks: int | None) -> str:
    return "-" if ticks is None else f"{spec.ticks_to_price(ticks):.2f}"


def _level(spec: InstrumentSpec, level: Level | None) -> str:
    return "aucun" if level is None else f"{price(spec, level[0])} x {level[1]}"


def difference_text(spec: InstrumentSpec, diff: LevelDifference) -> str:
    return (
        f"{_SIDE_FR[diff.side]} niveau {diff.index + 1} : reconstruit {_level(spec, diff.rebuilt)}, "
        f"Quantower {_level(spec, diff.platform)}"
    )


def bar_line(bar: FlowBar, spec: InstrumentSpec, settings: OrderFlowSettings) -> str:
    local = ns_to_zone(bar.start_ns, settings.display_timezone)
    parts = [f"{local:%H:%M} {local.tzname()} {bar.symbol}"]
    if bar.trades:
        parts.append(
            f"O {price(spec, bar.open_ticks)} H {price(spec, bar.high_ticks)} "
            f"B {price(spec, bar.low_ticks)} C {price(spec, bar.close_ticks)}"
        )
        unknown = f" inconnu {bar.unknown_volume}" if bar.unknown_volume else ""
        parts.append(
            f"vol {bar.volume} achats {bar.buy_volume} ventes {bar.sell_volume}{unknown} "
            f"delta {bar.delta:+d} CVD {bar.cvd:+d}"
        )
        parts.append(
            f"POC {price(spec, bar.poc_ticks)} ; {bar.trades} trans. (max {bar.max_trades_per_second}/s)"
        )
    else:
        parts.append(f"aucune transaction ; CVD {bar.cvd:+d}")
    parts.append(book_text(bar, spec, settings))
    status = STATUS_FR[bar.status]
    parts.append(status if not bar.reasons else f"{status} : " + " ; ".join(bar.reasons))
    return " | ".join(parts)


def book_text(bar: FlowBar, spec: InstrumentSpec, settings: OrderFlowSettings) -> str:
    book = bar.book_end
    if not book.usable:
        return f"carnet indisponible ({book.reason})"
    best_bid = book.bids[0] if book.bids else None
    best_ask = book.asks[0] if book.asks else None
    text = f"carnet bid {_level(spec, best_bid)} ask {_level(spec, best_ask)}"
    value = book.imbalance(settings.book_levels)
    if value is not None:
        ratio, levels = value
        bid_size = sum(size for _, size in book.bids[:levels])
        ask_size = sum(size for _, size in book.asks[:levels])
        text += f", {levels} niv. {bid_size}/{ask_size} déséq. {ratio:+.2f}"
    if bar.mean_imbalance is not None:
        text += f" (moy. {bar.mean_imbalance:+.2f} sur {bar.snapshots} instantanés)"
    if book.problems:
        text += " ; " + " ; ".join(book.problems)
    return text


def _quantile(counter: Counter[int], q: float) -> int | None:
    total = sum(counter.values())
    if not total:
        return None
    rank = max(1, math.ceil(q * total))
    seen = 0
    for value in sorted(counter):
        seen += counter[value]
        if seen >= rank:
            return value
    return max(counter)


def _counts(counter: Mapping[str, int]) -> str:
    return ", ".join(f"{n} {what}" for what, n in sorted(counter.items())) if counter else "aucune"


EPISODES_SHOWN: Final = 5
DIFFERENCES_SHOWN: Final = 5


def summary_lines(flow: SymbolFlow, busy: Sequence[tuple[int, int]] = ()) -> list[str]:
    """End-of-stream report of one symbol. ``busy``: intervals (PC clock) when FLUXES was sealing its
    archive (background compression), to tell whether a delay episode overlapped one."""
    t = flow.totals
    s = flow.settings
    spec = flow.spec
    lines = [
        f"=== Order flow {flow.symbol} ({spec.root}) : {t.bars} barre(s), {t.complete_bars} complète(s), "
        f"{t.ok_bars} sans réserve ==="
    ]
    if t.first_source_ns is not None and t.last_source_ns is not None:
        lines.append(
            f"Période (heure source) : {s.label(t.first_source_ns)} -> {s.label(t.last_source_ns)} ; "
            f"session(s) de la passerelle : {len(t.sessions)}"
        )
    lines.append(
        f"Transactions : {t.trades} ; volume {t.volume} (achats {t.buy_volume} / ventes {t.sell_volume} / "
        f"côté inconnu {t.unknown_volume}) ; delta {t.buy_volume - t.sell_volume:+d}"
    )
    known = t.buy_volume + t.sell_volume
    lines.append(
        f"Côté agresseur : {AGGRESSOR_PROVENANCE} ; présent sur {percent(known, t.volume)} du volume"
    )
    checked = sum(t.aggressor_check.values())
    if checked:
        detail = ", ".join(
            f"{what} {percent(n, checked)}"
            for what, n in sorted(t.aggressor_check.items(), key=lambda kv: -kv[1])
        )
        lines.append(
            f"  comparé au meilleur bid/ask reçu juste avant : {detail} "
            "(indicatif : l'ordre des messages transaction / meilleur prix est celui de la plateforme)"
        )
    nature = MBO_REASON if flow.mbo_observed else "par prix (MBP) : un seul identifiant actif par prix"
    book = (
        f"Carnet : {t.snapshots} instantané(s) Quantower ({t.rejected_snapshots} rejeté(s)), "
        f"{t.initial_syncs} synchronisation(s) initiale(s) ; {t.compared} comparaison(s) avec le carnet "
        f"reconstruit : {t.agreed} identique(s) ({percent(t.agreed, t.compared)})"
    )
    if t.first_difference is not None:
        when = ""
        if t.difference_log:
            first_ns = t.difference_log[0][0]
            when = f" à {s.label(first_ns)}"
            if t.initial_sync_ns is not None:
                after_s = (first_ns - t.initial_sync_ns) / NS_PER_S
                when += f" ({after_s:.1f} s après la synchronisation initiale)"
        book += f" ; premier écart{when} : {difference_text(spec, t.first_difference)}"
    lines.append(book)
    if t.differences:
        where = ", ".join(
            f"{_SIDE_FR[side]} niveau {index + 1} : {n}"
            for (side, index), n in sorted(t.differences.items(), key=lambda kv: (kv[0][0].value, kv[0][1]))
        )
        lines.append(
            f"  écarts, au premier niveau différent de chaque instantané (bid examiné d'abord) : {where}"
        )
        lines.extend(_difference_lines(flow))
    if t.compared:
        lines.append(
            f"  profondeur du carnet reconstruit avant chaque comparaison : jusqu'à "
            f"{t.max_depth[BookSide.BID]} niveau(x) bid et {t.max_depth[BookSide.ASK]} ask "
            f"({s.book_levels} demandés dans les instantanés)"
        )
    lines.append(f"  nature observée : {nature} ; carnets complets poussés : {t.dom_books}")
    in_link, at_open = t.lost_by_place[LOST_IN_LINK], t.lost_by_place[LOST_AT_OPEN]
    lines.append(
        f"Messages perdus pendant les liaisons : {in_link + at_open} (dans une liaison {in_link}, à "
        f"l'ouverture d'une liaison {at_open}) ; hors séquence ignorés : {t.out_of_order}"
    )
    between = t.lost_by_place[LOST_BETWEEN_LINKS]
    if between:
        lines.append(
            f"  Entre deux liaisons : {between} message(s) numéroté(s) par la passerelle sans être reçus, "
            f"dont {t.lost_without_receiver} qu'elle n'a pas envoyés faute de récepteur connecté (FLUXES "
            "n'était pas relié à elle, par exemple entre deux suivis : jamais envoyés, ce n'est pas une "
            "perte d'un enregistrement)"
        )
    silence = f"Silences : plus long {t.max_silence_ns / NS_PER_S:.2f} s"
    if t.max_silence_at_ns is not None:
        silence += f" (fin à {s.label(t.max_silence_at_ns)})"
    lines.append(silence + f" ; au-delà du seuil : {t.silences_flagged}")
    lines.extend(_clock_lines(flow))
    lines.extend(_episode_lines(flow, busy))
    lines.append(_heartbeat_line(flow))
    receipt = (_quantile(t.receipt_ms, 0.5), _quantile(t.receipt_ms, 0.99))
    if receipt[0] is not None:
        lines.append(
            f"Délai passerelle -> FLUXES (même horloge) : médiane {receipt[0]} ms, p99 {receipt[1]} ms, "
            f"max {max(t.receipt_ms)} ms"
        )
    lines.append(f"Heures source inexploitables : {_counts(t.unusable_source_time)}")
    lines.append(
        f"Transactions écartées : {_counts(t.excluded)} ; tardives (hors barres) : {t.late_trades} ; "
        f"sans heure source : {t.without_source_time}"
    )
    lines.append(f"Anomalies : {_counts(t.anomalies)}")
    if t.disconnections:
        lines.append(f"Connexion Quantower : {_counts(t.disconnections)}")
    if t.tick_size_note:
        lines.append(f"Attention : {t.tick_size_note}")
    return lines


def _difference_lines(flow: SymbolFlow) -> list[str]:
    t = flow.totals
    total = sum(t.differences.values())
    unseen = t.differences_never_received
    lines = [
        f"  dont {unseen} sur {total} à un prix jamais reçu par le carnet reconstruit (niveau resté hors de "
        "tous les instantanés et sans incrément depuis la synchronisation : limite de la reconstruction, "
        "pas une perte) ; les autres, à un prix connu (couvert par un instantané ou un incrément) : "
        "incrément absent ou arrivé après l'instantané"
    ]
    for t_ns, diff, never in t.difference_log[:DIFFERENCES_SHOWN]:
        nature = "prix jamais reçu" if never else "prix connu"
        lines.append(f"    {flow.settings.label(t_ns)} : {difference_text(flow.spec, diff)} ({nature})")
    if total > DIFFERENCES_SHOWN:
        lines.append(f"    ... {total - DIFFERENCES_SHOWN} autre(s)")
    return lines


def _overlaps(start: int, end: int, intervals: Sequence[tuple[int, int]]) -> bool:
    return any(a <= end and start <= b for a, b in intervals)


def _episode_text(flow: SymbolFlow, episode: DelayEpisode, busy: Sequence[tuple[int, int]]) -> str:
    s = flow.settings
    start = episode.window_start_ns - HEARTBEAT_PERIOD_NS
    end = episode.last_bridge_ns + HEARTBEAT_PERIOD_NS
    beats = flow.totals.heartbeats.window(start, end)
    text = (
        f"{s.label(episode.first_source_ns)} -> {s.label(episode.last_source_ns)} : {episode.trades} "
        f"transaction(s), jusqu'à {episode.max_excess_ns / NS_PER_MS:.0f} ms ; "
    )
    if beats.max_gap_ns is None:
        text += "battements de la passerelle : aucun autour"
    elif beats.max_gap_ns >= 2 * HEARTBEAT_PERIOD_NS:
        gap_s = beats.max_gap_ns / NS_PER_S
        text += (
            f"battements de la passerelle INTERROMPUS {gap_s:.1f} s (Quantower ou le PC ne faisait plus "
            "tourner la passerelle)"
        )
    else:
        gap_s = beats.max_gap_ns / NS_PER_S
        text += (
            f"battements réguliers (intervalle max {gap_s:.1f} s) : Quantower tournait, retard en amont "
            "(Rithmic, réseau ou traitement des données dans Quantower)"
        )
    if beats.max_ping_ms is not None:
        text += f" ; ping jusqu'à {beats.max_ping_ms:.0f} ms"
    if beats.max_queue is not None:
        text += f" ; file de la passerelle jusqu'à {beats.max_queue}"
    if busy:
        text += (
            " ; pendant un scellement de l'archive FLUXES"
            if _overlaps(start, end, busy)
            else " ; hors des scellements de l'archive FLUXES"
        )
    return text


def _episode_lines(flow: SymbolFlow, busy: Sequence[tuple[int, int]]) -> list[str]:
    t = flow.totals
    episodes = t.delay_episodes
    if not episodes:
        return []
    interrupted = sealing = 0
    for episode in episodes:
        start = episode.window_start_ns - HEARTBEAT_PERIOD_NS
        end = episode.last_bridge_ns + HEARTBEAT_PERIOD_NS
        gap = t.heartbeats.window(start, end).max_gap_ns
        interrupted += gap is not None and gap >= 2 * HEARTBEAT_PERIOD_NS
        sealing += _overlaps(start, end, busy)
    worst = sorted(episodes, key=lambda e: -e.max_excess_ns)[:EPISODES_SHOWN]
    during = f" ; pendant un scellement de l'archive FLUXES : {sealing}" if busy else ""
    lines = [
        f"  {len(episodes)} épisode(s) de retard (transactions en retard à moins de "
        f"{EPISODE_JOIN_NS / NS_PER_S:g} s d'intervalle) ; battements de la passerelle interrompus pendant "
        f"{interrupted} d'entre eux{during} ; les plus forts :"
    ]
    for episode in sorted(worst, key=lambda e: e.first_source_ns):
        lines.append(f"    {_episode_text(flow, episode, busy)}")
    return lines


def _heartbeat_line(flow: SymbolFlow) -> str:
    log = flow.totals.heartbeats
    if not len(log):
        return "Battements de la passerelle : aucun reçu"
    s = flow.settings
    text = f"Battements de la passerelle (un par seconde, depuis Quantower) : {len(log)} reçu(s)"
    pairs = [(a, b) for a, b in itertools.pairwise(log.times) if b >= a]
    if pairs:
        start, end = max(pairs, key=lambda ab: ab[1] - ab[0])
        long_gaps = len(log.gaps(2 * HEARTBEAT_PERIOD_NS - 1))
        text += (
            f" ; plus long intervalle {(end - start) / NS_PER_S:.2f} s (fin à {s.label(end)}) ; "
            f"intervalles de 2 s ou plus : {long_gaps}"
        )
    pings = [p for p in log.pings if not math.isnan(p)]
    if pings:
        text += (
            f" ; ping de la connexion annoncé par Quantower : médiane {statistics.median(pings):.0f} ms, "
            f"max {max(pings):.0f} ms"
        )
    else:
        text += " ; ping de la connexion : non fourni par Quantower"
    queues = [q for q in log.queues if q >= 0]
    if queues:
        text += f" ; file de la passerelle : max {max(queues)} message(s)"
    return text


def _clock_lines(flow: SymbolFlow) -> list[str]:
    t = flow.totals
    s = flow.settings
    if t.min_clock_gap_ns is None:
        return ["Horloge : aucune transaction horodatée, décalage non mesurable"]
    gap_ms = t.min_clock_gap_ns / NS_PER_MS
    if t.min_clock_gap_ns < 0:
        verdict = f"l'horloge du PC retarde d'au moins {-gap_ms:.0f} ms sur la source"
        if -t.min_clock_gap_ns > s.max_clock_lag_ns:
            verdict += f" (seuil {s.max_clock_lag_ns / NS_PER_MS:g} ms) : resynchronisez l'heure de Windows"
    else:
        verdict = "latence et décalage d'horloge ne sont pas séparables (écart positif)"
    lines = [
        f"Horloge : écart minimal (horloge du PC à la passerelle - heure de la transaction) {gap_ms:+.1f} ms "
        f"sur {t.clock_gap_samples} transaction(s) : {verdict}"
    ]
    median, p99 = _quantile(t.excess_ms, 0.5), _quantile(t.excess_ms, 0.99)
    worst = f"max {t.max_excess_ns / NS_PER_MS:.0f} ms"
    if t.max_excess_at_ns is not None:
        worst += f" (transaction de {s.label(t.max_excess_at_ns)})"
    lines.append(
        f"Retard au-delà du délai le plus court (fenêtre {s.delay_window_ns / NS_PER_S:g} s) : médiane "
        f"{median} ms, p99 {p99} ms, {worst} ; {t.delayed_trades} transaction(s) au-delà de "
        f"{s.max_excess_delay_ns / NS_PER_MS:g} ms"
    )
    return lines


# ---------------------------------------------------------------------------------- JSON
def _levels_json(spec: InstrumentSpec, levels: tuple[Level, ...]) -> list[list[Any]]:
    return [[price(spec, p), size] for p, size in levels]


def bar_to_dict(bar: FlowBar, spec: InstrumentSpec, settings: OrderFlowSettings) -> dict[str, Any]:
    book = bar.book_end

    def ms(value: int | None) -> float | None:
        return None if value is None else round(value / NS_PER_MS, 3)

    return {
        "symbole": bar.symbol,
        "mode": bar.data_mode.value,
        "debut_utc": format_ns_iso(bar.start_ns),
        "fin_utc": format_ns_iso(bar.end_ns),
        "debut_local": settings.label(bar.start_ns),
        "journee_cme": bar.trading_day,
        "ouverture": None if bar.open_ticks is None else price(spec, bar.open_ticks),
        "haut": None if bar.high_ticks is None else price(spec, bar.high_ticks),
        "bas": None if bar.low_ticks is None else price(spec, bar.low_ticks),
        "cloture": None if bar.close_ticks is None else price(spec, bar.close_ticks),
        "transactions": bar.trades,
        "volume": bar.volume,
        "volume_achats": bar.buy_volume,
        "volume_ventes": bar.sell_volume,
        "volume_cote_inconnu": bar.unknown_volume,
        "delta": bar.delta,
        "cvd": bar.cvd,
        "cvd_depuis_utc": format_ns_iso(bar.cvd_since_ns),
        "provenance_agresseur": AGGRESSOR_PROVENANCE,
        "transactions_max_par_seconde": bar.max_trades_per_second,
        "poc": None if bar.poc_ticks is None else price(spec, bar.poc_ticks),
        "footprint": [
            {
                "prix": price(spec, lv.price_ticks),
                "volume_bid": lv.bid_volume,
                "volume_ask": lv.ask_volume,
                "volume_cote_inconnu": lv.unknown_volume,
                "delta": lv.delta,
            }
            for lv in bar.footprint
        ],
        "carnet_fin": {
            "utilisable": book.usable,
            "raison": book.reason,
            "bids": _levels_json(spec, book.bids),
            "asks": _levels_json(spec, book.asks),
            "problemes": list(book.problems),
        },
        "instantanes_quantower": bar.snapshots,
        "comparaisons_carnet": bar.snapshots_compared,
        "comparaisons_identiques": bar.snapshots_agreed,
        "premier_ecart_carnet": None
        if bar.first_difference is None
        else difference_text(spec, bar.first_difference),
        "desequilibre_moyen": bar.mean_imbalance,
        "ecart_moyen_ticks": bar.mean_spread_ticks,
        "liquidite_ajoutee": {_SIDE_FR[side]: n for side, n in bar.liquidity_added.items()},
        "liquidite_retiree": {_SIDE_FR[side]: n for side, n in bar.liquidity_removed.items()},
        "messages_perdus": bar.lost_messages,
        "transactions_tardives": bar.late_trades,
        "transactions_ecartees": dict(bar.excluded_trades),
        "transactions_sans_heure_source": bar.trades_without_source_time,
        "silence_max_s": round(bar.max_silence_ns / NS_PER_S, 3),
        "retard_excedentaire_max_ms": ms(bar.max_excess_delay_ns),
        "ecart_horloge_min_ms": ms(bar.min_clock_gap_ns),
        "qualite": bar.status.value,
        "raisons": list(bar.reasons),
        "partielle": bar.partial,
    }


# ---------------------------------------------------------------------------------- analysis v1
KIND_FR: Final[Mapping[EventKind, str]] = {
    EventKind.DESEQUILIBRES_EMPILES: "DÉSÉQUILIBRES EMPILÉS",
    EventKind.ABSORPTION_POTENTIELLE: "ABSORPTION POTENTIELLE",
    EventKind.CONTINUATION: "CONTINUATION",
    EventKind.ECHEC_CONTINUATION: "ÉCHEC DE CONTINUATION",
    EventKind.SUIVI_INDETERMINE: "SUIVI INDÉTERMINÉ",
    EventKind.RETRAIT_LIQUIDITE: "RETRAIT DE LIQUIDITÉ",
    EventKind.RECONSTITUTION_LIQUIDITE: "RECONSTITUTION DE LIQUIDITÉ",
    EventKind.CONCENTRATION_LIQUIDITE: "CONCENTRATION DE LIQUIDITÉ",
    EventKind.PRESSION_CARNET: "PRESSION DU CARNET",
    EventKind.INSTABILITE_LIQUIDITE: "INSTABILITÉ DE LIQUIDITÉ",
    EventKind.TRAVERSEE_AGRESSIVE: "TRAVERSÉE AGRESSIVE",
    EventKind.EPUISEMENT_LIQUIDITE: "ÉPUISEMENT DE LIQUIDITÉ",
    EventKind.CHANGEMENT_RAPIDE_CARNET: "CHANGEMENTS RAPIDES DU CARNET",
    EventKind.CASSURE_REJETEE: "CASSURE REJETÉE",
    EventKind.SWEEP_POTENTIEL: "SWEEP POTENTIEL",
    EventKind.ACCELERATION_AGRESSIVE: "ACCÉLÉRATION AGRESSIVE",
    EventKind.CHANGEMENT_DESEQUILIBRE: "CHANGEMENT DE DÉSÉQUILIBRE",
    EventKind.DIVERGENCE_DELTA_PRIX: "DIVERGENCE DELTA / PRIX",
    EventKind.DELTA_SANS_PROGRESSION: "DELTA SANS PROGRESSION DU PRIX",
    EventKind.PRESSION_SANS_REACTION: "PRESSION DU CARNET SANS RÉACTION DU PRIX",
}
_AGGRESSORS_FR: Final[Mapping[AggressorSide, str]] = {
    AggressorSide.BUY: "acheteurs",
    AggressorSide.SELL: "vendeurs",
    AggressorSide.UNKNOWN: "inconnu",
}


def event_line(event: FlowEvent, settings: OrderFlowSettings) -> str:
    quality = "" if event.quality is QualityStatus.OK else f" (données {STATUS_FR[event.quality]})"
    return (
        f"  -> {settings.label(event.at_ns)} {event.symbol} {KIND_FR[event.kind]} "
        f"[{NATURE_FR[event.nature]} ; {event.validation}] : {event.text}{quality}"
    )


def revision_text(revision: Revision, settings: OrderFlowSettings) -> str:
    events = ", ".join(revision.event_ids) or "aucun"
    return (
        f"la barre de {settings.label(revision.bar_start_ns)} a reçu {revision.late_trades} transaction(s) "
        "après sa clôture : son analyse v1, et tout suivi qui l'utilise, sont incomplets ; événement(s) de "
        f"cette barre : {events}"
    )


def revision_line(revision: Revision, settings: OrderFlowSettings) -> str:
    return f"  -> ATTENTION {revision.symbol} : {revision_text(revision, settings)}"


def analysis_summary_lines(analyzer: SymbolAnalyzer) -> list[str]:
    t = analyzer.totals
    p = analyzer.params
    e = t.events
    return [
        f"--- Analyse order flow v1 {analyzer.symbol} : NON VALIDÉE STATISTIQUEMENT, paramètres de départ "
        "(config/orderflow.yaml) ---",
        f"Barres analysées : {t.bars} ; contenu complet (transactions) : {t.content_complete} ; flux du "
        f"carnet complet : {t.book_complete}",
        f"Déséquilibres diagonaux (>= {p.imbalance.ratio:g} x, >= {analyzer.min_imbalance} contrats) : "
        f"{t.imbalances[AggressorSide.BUY]} acheteurs, {t.imbalances[AggressorSide.SELL]} vendeurs ; zones "
        f"empilées ({p.imbalance.stacked_min_levels} prix ou plus) : {t.stacked[AggressorSide.BUY]} "
        f"acheteuses, {t.stacked[AggressorSide.SELL]} vendeuses",
        f"Enchères potentiellement inachevées (achats et ventes d'au moins "
        f"{p.unfinished_auction.min_volume_each_side} contrat(s) au même extrême) : {t.unfinished_high} "
        f"haut(s) et {t.unfinished_low} bas sur {t.edges_assessed} barre(s) évaluée(s)",
        f"Absorption potentielle (indice) : {e[EventKind.ABSORPTION_POTENTIELLE]} sur {t.absorption_checks} "
        f"extrême(s) examiné(s) avec une référence complète ({p.baseline_bars} barres) ; suivis : "
        f"{e[EventKind.CONTINUATION]} continuation(s), {e[EventKind.ECHEC_CONTINUATION]} échec(s) de "
        f"continuation, {e[EventKind.SUIVI_INDETERMINE]} indéterminé(s)",
        f"Liquidité : {e[EventKind.RETRAIT_LIQUIDITE]} retrait(s) inhabituel(s) (règle corrigée le "
        f"{RULES_CORRECTED}) à moins de {analyzer.settings.book_near_ticks} ticks du meilleur prix "
        "(estimation) ; reconstitution observée "
        f"à un prix (exécuté >= {p.liquidity.reconstitution_multiple:g} x l'affiché, au moins "
        f"{analyzer.reconstitution_min} au-delà) sur {t.reconstitutions_observed} côté(s) de barre sur "
        f"{2 * t.book_complete}, dont {e[EventKind.RECONSTITUTION_LIQUIDITE]} inhabituelle(s) (>= "
        f"{p.liquidity.reconstitution_reference_multiple:g} x la médiane des {p.baseline_bars} barres "
        "précédentes)",
        f"Révisions (transactions arrivées après la clôture d'une barre déjà analysée) : {t.revisions}",
        *_detector_lines(analyzer),
    ]


def _detector_lines(analyzer: SymbolAnalyzer) -> list[str]:
    d = analyzer.detectors
    t, e, p = d.totals, analyzer.totals.events, analyzer.params
    zones = d.zones
    profile = (
        f"profil de la séance en cours : moins de {p.profile.min_bars} barres, zones non calculées"
        if zones is None
        else f"profil de la séance en cours ({zones.bars} barres, POC "
        f"{price(analyzer.spec, zones.poc_ticks)}) : {len(zones.high)} zone(s) de volume élevé, "
        f"{len(zones.low)} zone(s) de faible volume"
    )
    return [
        f"Carnet (instantanés de Quantower, {t.snapshot_bars} barre(s) avec au moins {p.dom.min_snapshots} "
        f"instantanés) : {e[EventKind.CONCENTRATION_LIQUIDITE]} concentration(s), "
        f"{e[EventKind.INSTABILITE_LIQUIDITE]} instabilité(s), {e[EventKind.EPUISEMENT_LIQUIDITE]} "
        f"épuisement(s), {e[EventKind.CHANGEMENT_DESEQUILIBRE]} changement(s) de déséquilibre ; "
        f"{e[EventKind.CHANGEMENT_RAPIDE_CARNET]} seconde(s) de changements rapides ; pression aux meilleurs "
        f"prix (OFI, {t.ofi_bars} barre(s) mesurée(s)) : {e[EventKind.PRESSION_CARNET]} inhabituelle(s)",
        f"Mouvements : {t.crossings} traversée(s) d'au moins {p.moves.crossing_min_ticks} ticks en "
        f"{p.moves.crossing_max_ms} ms ({e[EventKind.TRAVERSEE_AGRESSIVE]} événement(s), un par côté et par "
        f"barre au plus) ; {t.breakouts} cassure(s) de la plage des {p.moves.range_bars} barres, "
        f"{e[EventKind.CASSURE_REJETEE]} rejetée(s), {t.breakouts_held} tenue(s) ; "
        f"{e[EventKind.SWEEP_POTENTIEL]} sweep(s) potentiel(s) (indice) ; {t.follow_ups_dropped} suivi(s) "
        "abandonné(s) faute de données",
        f"Accélérations agressives (fenêtre de {p.acceleration.window_seconds} s) : "
        f"{e[EventKind.ACCELERATION_AGRESSIVE]} ; divergences delta / prix : "
        f"{e[EventKind.DIVERGENCE_DELTA_PRIX]} ; delta sans progression du prix : "
        f"{e[EventKind.DELTA_SANS_PROGRESSION]} ; déséquilibre du carnet sans réaction du prix (règle "
        f"corrigée le {RULES_CORRECTED}) : {e[EventKind.PRESSION_SANS_REACTION]}",
        profile[0].upper() + profile[1:],
    ]


def _edge_json(spec: InstrumentSpec, edge: AuctionEdge | None) -> dict[str, Any] | None:
    if edge is None:
        return None
    return {
        "prix": price(spec, edge.price_ticks),
        "volume_bid": edge.bid_volume,
        "volume_ask": edge.ask_volume,
        "inachevee": edge.unfinished,
    }


def _flow_json(spec: InstrumentSpec, flow: SideFlow) -> dict[str, Any]:
    return {
        "ajoute_pres_du_meilleur": flow.added,
        "retire_pres_du_meilleur": flow.removed,
        "execute_contre_ce_cote": flow.executed,
        "annulations_estimees": flow.cancelled_estimate,
        "retrait_net_estime": flow.net_withdrawal,
        "execute_au_dela_de_l_affiche": [
            {"prix": price(spec, p), "execute": done, "affiche_max": shown, "ajoute_pres_du_meilleur": added}
            for p, done, shown, added in flow.beyond_displayed
        ],
    }


def _absorption_json(spec: InstrumentSpec, check: AbsorptionCheck) -> dict[str, Any]:
    return {
        "passifs": "acheteurs (bid), bas de barre"
        if check.passive is BookSide.BID
        else "vendeurs (ask), haut",
        "zone": [price(spec, check.zone[0]), price(spec, check.zone[1])],
        "volume_agressif": check.aggressive_volume,
        "volume_agressif_oppose": check.opposite_volume,
        "volume_max_a_un_prix": check.peak_volume,
        "prix_du_volume_max": price(spec, check.peak_price_ticks),
        "transactions_agressives": check.trades,
        "rebond_cloture_ticks": check.rebound_ticks,
        "reference_mediane_par_prix": check.baseline,
        "rapport_a_la_reference": None if check.ratio is None else round(check.ratio, 3),
        "indice": check.clue,
        "non_evaluee": check.missing,
    }


def _zone_json(spec: InstrumentSpec, zone: VolumeZone) -> dict[str, Any]:
    return {"bas": price(spec, zone.low_ticks), "haut": price(spec, zone.high_ticks), "volume": zone.volume}


def _measures_json(spec: InstrumentSpec, ms: BarMeasures, settings: OrderFlowSettings) -> dict[str, Any]:
    profile = ms.profile
    busiest = ms.busiest_second
    return {
        "concentration": {
            _SIDE_FR[side]: {
                "prix": price(spec, c.price_ticks),
                "quantite": c.size,
                "part": round(c.share, 4),
                "indice_herfindahl": round(c.hhi, 4),
                "distance_ticks": c.distance_ticks,
                "niveaux": c.levels,
                "total": c.total,
            }
            for side, c in ms.concentration.items()
        },
        "ofi": ms.ofi,
        "ofi_par_taille_moyenne": ms.ofi_per_depth,
        "profondeur_pres_du_meilleur": {
            _SIDE_FR[side]: {
                "instantanes": d.samples,
                "moyenne": round(d.mean, 3),
                "minimum": d.minimum,
                "maximum": d.maximum,
                "coefficient_variation": None if d.cv is None else round(d.cv, 4),
            }
            for side, d in ms.depth.items()
        },
        "increments_carnet": ms.book_updates,
        "seconde_la_plus_active": None
        if busiest is None
        else {"heure": settings.label(busiest[0] * NS_PER_S), "bid": busiest[1], "ask": busiest[2]},
        "variation_desequilibre": ms.imbalance_change,
        "fenetres_agressives": {
            ("achats" if side is AggressorSide.BUY else "ventes"): {
                "debut": settings.label(w.start_s * NS_PER_S),
                "secondes": w.seconds,
                "volume": w.volume,
                "volume_oppose": w.opposite,
                "transactions": w.trades,
            }
            for side, w in ms.windows.items()
        },
        "traversees": [
            {
                "agresseurs": "acheteurs" if c.side > 0 else "vendeurs",
                "de": price(spec, c.from_ticks),
                "a": price(spec, c.to_ticks),
                "ticks": c.ticks,
                "duree_ms": round(c.duration_ns / NS_PER_MS, 3),
                "transactions": c.trades,
                "volume": c.volume,
            }
            for c in ms.crossings
        ],
        "plage_reference": None if ms.range is None else [price(spec, ms.range[0]), price(spec, ms.range[1])],
        "profil_seance": None
        if profile is None
        else {
            "barres": profile.bars,
            "barres_incompletes": profile.incomplete_bars,
            "poc": price(spec, profile.poc_ticks),
            "mediane_par_prix": profile.median,
            "zones_volume_eleve": [_zone_json(spec, z) for z in profile.high],
            "zones_faible_volume": [_zone_json(spec, z) for z in profile.low],
        },
    }


def _fact_json(fact: MetricValue) -> dict[str, Any]:
    return {
        "nom": fact.name,
        "valeur": fact.value,
        "unite": fact.unit.value,
        "provenance": fact.provenance.value,
        "formule": fact.formula_id,
        "qualite": fact.quality.value,
        "note": fact.note,
    }


def event_to_dict(
    event: FlowEvent, spec: InstrumentSpec, settings: OrderFlowSettings, source: Mapping[str, Any]
) -> dict[str, Any]:
    return {
        "type": "evenement",
        "id": event.event_id,
        "genre": event.kind.value,
        "sens": None if event.sens is None else event.sens.value,
        "nature": event.nature.value,
        "validation": event.validation,
        "symbole": event.symbol,
        "heure_utc": format_ns_iso(event.at_ns),
        "heure_locale": settings.label(event.at_ns),
        "fenetre_source_utc": [format_ns_iso(event.window[0]), format_ns_iso(event.window[1])],
        "zone": None if event.zone is None else [price(spec, event.zone[0]), price(spec, event.zone[1])],
        "suite_de": event.refers_to,
        "texte": event.text,
        "faits": [_fact_json(fact) for fact in event.facts],
        "par_prix": [{"prix": price(spec, p), **values} for p, values in event.per_price],
        "parametres": dict(event.parameters),
        "qualite": event.quality.value,
        "raisons": list(event.reasons),
        "source": dict(source),
    }


def analysis_to_records(
    step: AnalysisStep, spec: InstrumentSpec, settings: OrderFlowSettings, source: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """The bar's analysis, then its events and revisions, as JSON-lines records."""
    a = step.bar
    flows = {flow.side: _flow_json(spec, flow) for flow in a.flows}
    record: dict[str, Any] = {
        "type": "barre",
        "symbole": a.symbol,
        "debut_utc": format_ns_iso(a.start_ns),
        "fin_utc": format_ns_iso(a.end_ns),
        "debut_local": settings.label(a.start_ns),
        "contenu_complet": not a.content_gaps,
        "lacunes_contenu": list(a.content_gaps),
        "flux_carnet_complet": not a.book_gaps,
        "lacunes_flux_carnet": list(a.book_gaps),
        "desequilibres": [
            {
                "prix": price(spec, i.price_ticks),
                "dominants": _AGGRESSORS_FR[i.side],
                "volume": i.volume,
                "prix_oppose": price(spec, i.opposite_price_ticks),
                "volume_oppose": i.opposite,
            }
            for i in a.imbalances
        ],
        "zones_empilees": [
            {
                "dominants": _AGGRESSORS_FR[z.side],
                "bas": price(spec, z.low_ticks),
                "haut": price(spec, z.high_ticks),
                "niveaux": z.levels,
            }
            for z in a.stacked
        ],
        "enchere_haut": _edge_json(spec, a.high),
        "enchere_bas": _edge_json(spec, a.low),
        "flux_carnet": {_SIDE_FR[side]: value for side, value in flows.items()} if flows else None,
        "absorption": [_absorption_json(spec, check) for check in a.absorption],
        "mesures": None if a.measures is None else _measures_json(spec, a.measures, settings),
        "validation": "NON VALIDÉ STATISTIQUEMENT",
    }
    out = [record]
    out.extend(event_to_dict(event, spec, settings, source) for event in step.events)
    out.extend(
        {
            "type": "revision",
            "symbole": r.symbol,
            "barre_debut_utc": format_ns_iso(r.bar_start_ns),
            "heure_utc": format_ns_iso(r.at_ns),
            "transactions_tardives": r.late_trades,
            "evenements_concernes": list(r.event_ids),
            "texte": revision_text(r, settings),
        }
        for r in step.revisions
    )
    return out
