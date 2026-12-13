"""Phase 2 of the research directive: the 14 order-flow dimensions, one row per bar of the regular
session (docs/formulas/dimensions_orderflow_v1.md).

Read-only over the bars of the order-flow engine v1, which is NOT changed: its bars are built from the
bridge events themselves (every trade with the aggressor side the platform gave, every quote, every
book increment, every snapshot of the platform's book). Nothing here is computed from candles alone:
each variable states its nature (``BRUTE`` a field as received, ``CALCULEE`` exact arithmetic on
received events, ``APPROXIMATION`` an estimate of something the feed does not carry) and the data it
needs. A bar that lacks that data gives no value (NaN) and the reason is counted: a missing value is
never replaced by an estimate.

The engine's own parameters are reused where a definition needs one (book window near the best price,
gap of an aggressive sequence, reference range and baseline of 20 bars, minimum snapshots per bar);
none is tuned here.
"""

from __future__ import annotations

import math
from collections import Counter, deque
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from itertools import pairwise
from statistics import median
from typing import Final

from fluxes.core.calendar import CmeCalendar
from fluxes.core.enums import BookSide
from fluxes.orderflow.bars import BookSample, FlowBar, TradeTape
from fluxes.orderflow.book import Level

FORMULA_ID: Final = "dimensions_orderflow_v1"
NS_PER_S: Final = 1_000_000_000
NAN: Final = math.nan

BRUTE: Final = "BRUTE"
CALCULEE: Final = "CALCULEE"
APPROXIMATION: Final = "APPROXIMATION"

SIGNED: Final = "signe"
"""Tested against the signed future move (a direction)."""
AMPLITUDE: Final = "amplitude"
"""Tested against the absolute future move (an activity or liquidity level, not a direction)."""
DESCRIPTIVE: Final = ""
"""Described only: not a hypothesis (a component of a tested variable, a count or a quality share)."""

# data a variable needs on its bar (``needs`` of ``Variable``)
PRICES: Final = "prix"
CONTENT: Final = "contenu"
QUOTES: Final = "cotations"
SNAPSHOTS: Final = "instantanes"
BOOK_FLOW: Final = "flux_carnet"

DIMENSIONS: Final[Mapping[int, str]] = {
    1: "Volume acheteur et vendeur, delta",
    2: "Delta cumulé (CVD)",
    3: "Order Flow Imbalance (OFI)",
    4: "OFI multi-niveaux (MLOFI)",
    5: "Profondeur du carnet",
    6: "Ajouts, retraits et annulations",
    7: "Absorption",
    8: "Déséquilibres et concentration du carnet",
    9: "Changements de pression",
    10: "Intensité et vitesse",
    11: "Épuisement",
    12: "Agressions successives",
    13: "Réactions après déséquilibres",
    14: "Divergences delta, prix et profondeur",
}

NEEDS_TEXT: Final[Mapping[str, str]] = {
    PRICES: "toutes les transactions de la barre (aucun message perdu, aucune interruption, barre entière)",
    CONTENT: "toutes les transactions avec leur côté agresseur fourni par la plateforme",
    QUOTES: "les cotations au meilleur prix de la barre (au moins une mise à jour dont la précédente est "
    "connue) et toutes les transactions",
    SNAPSHOTS: "le nombre minimal d'instantanés du carnet de la plateforme dans la barre (moteur : "
    "dom.min_snapshots) et toutes les transactions",
    BOOK_FLOW: "le carnet reconstruit synchronisé pendant toute la barre, conforme aux instantanés, et "
    "toutes les transactions avec leur côté",
}


@dataclass(frozen=True, slots=True)
class Variable:
    name: str
    dimension: int
    unit: str
    nature: str
    needs: str
    test: str
    sources: str
    formula: str


def _v(
    name: str, dimension: int, unit: str, nature: str, needs: str, test: str, sources: str, formula: str
) -> Variable:
    return Variable(name, dimension, unit, nature, needs, test, sources, formula)


_TRADES: Final = "trade.px, trade.sz, trade.aggr (côté agresseur donné par la plateforme), trade.ts"
_QUOTES: Final = "quote.bid, quote.bsz, quote.ask, quote.asz"
_SNAPS: Final = "mbp.bids[].price, mbp.bids[].size, mbp.asks[].price, mbp.asks[].size (instantanés)"
_L2: Final = "l2.side, l2.px, l2.sz, l2.closed (incréments du carnet), avec " + _TRADES

VARIABLES: Final[tuple[Variable, ...]] = (
    # 1 -------------------------------------------------------------------------------------------------
    _v(
        "achats",
        1,
        "contrats",
        CALCULEE,
        CONTENT,
        DESCRIPTIVE,
        _TRADES,
        "A = somme des quantités des transactions dont l'agresseur est l'acheteur",
    ),
    _v(
        "ventes",
        1,
        "contrats",
        CALCULEE,
        CONTENT,
        DESCRIPTIVE,
        _TRADES,
        "V = somme des quantités des transactions dont l'agresseur est le vendeur",
    ),
    _v("delta", 1, "contrats", CALCULEE, CONTENT, DESCRIPTIVE, _TRADES, "A - V"),
    _v("delta_ratio", 1, "sans unité", CALCULEE, CONTENT, SIGNED, _TRADES, "(A - V) / (A + V), dans [-1, 1]"),
    _v(
        "volume_sans_cote_part",
        1,
        "part",
        CALCULEE,
        PRICES,
        DESCRIPTIVE,
        _TRADES,
        "volume des transactions sans côté agresseur fourni / volume total",
    ),
    # 2 -------------------------------------------------------------------------------------------------
    _v(
        "cvd_seance",
        2,
        "contrats",
        CALCULEE,
        CONTENT,
        DESCRIPTIVE,
        _TRADES,
        "somme des deltas depuis la "
        "première barre de la séance régulière (09:30 NY) ; non mesuré dès qu'une barre précédente de la "
        "séance manque ou est incomplète",
    ),
    _v(
        "cvd_variation_5min",
        2,
        "contrats",
        CALCULEE,
        CONTENT,
        SIGNED,
        _TRADES,
        "CVD(t) - CVD(t - 5 min) = "
        "somme des deltas des barres des 5 dernières minutes, toutes présentes et complètes",
    ),
    # 3 -------------------------------------------------------------------------------------------------
    _v(
        "ofi",
        3,
        "contrats",
        CALCULEE,
        QUOTES,
        DESCRIPTIVE,
        _QUOTES,
        "somme sur les mises à jour de cotation "
        "n de e_n = 1{Pb_n >= Pb_n-1} qb_n - 1{Pb_n <= Pb_n-1} qb_n-1 - 1{Pa_n <= Pa_n-1} qa_n + "
        "1{Pa_n >= Pa_n-1} qa_n-1 (Cont, Kukanov et Stoikov, 2014)",
    ),
    _v(
        "ofi_norm",
        3,
        "sans unité",
        CALCULEE,
        QUOTES,
        SIGNED,
        _QUOTES,
        "OFI / profondeur moyenne au meilleur prix : moyenne de (qb + qa) / 2 sur les mises à jour de "
        "cotation de la barre",
    ),
    # 4 -------------------------------------------------------------------------------------------------
    *(
        _v(
            f"mlofi_{m}",
            4,
            "contrats",
            APPROXIMATION,
            SNAPSHOTS,
            DESCRIPTIVE,
            _SNAPS,
            f"terme de l'OFI au "
            f"niveau {m} sommé sur les paires d'instantanés successifs (Xu, Gould et Howison, 2018), le "
            "dernier instantané de la barre précédente compris quand elle est contiguë",
        )
        for m in range(1, 11)
    ),
    _v(
        "mlofi_niveaux",
        4,
        "niveaux",
        CALCULEE,
        SNAPSHOTS,
        DESCRIPTIVE,
        _SNAPS,
        "M = nombre de niveaux "
        "présents des deux côtés dans chaque paire d'instantanés de la barre (au plus les niveaux du moteur)",
    ),
    _v(
        "mlofi_somme",
        4,
        "contrats",
        APPROXIMATION,
        SNAPSHOTS,
        DESCRIPTIVE,
        _SNAPS,
        "somme des MLOFI des niveaux 1 à M",
    ),
    _v(
        "mlofi_norm",
        4,
        "sans unité",
        APPROXIMATION,
        SNAPSHOTS,
        SIGNED,
        _SNAPS,
        "somme des MLOFI 1 à M / "
        "profondeur moyenne des M niveaux, moyenne sur les instantanés de somme(qb_m + qa_m) / 2",
    ),
    # 5 -------------------------------------------------------------------------------------------------
    _v(
        "profondeur_n1_bid",
        5,
        "contrats",
        CALCULEE,
        SNAPSHOTS,
        DESCRIPTIVE,
        _SNAPS,
        "moyenne sur les instantanés de la quantité affichée au meilleur bid",
    ),
    _v(
        "profondeur_n1_ask",
        5,
        "contrats",
        CALCULEE,
        SNAPSHOTS,
        DESCRIPTIVE,
        _SNAPS,
        "moyenne sur les instantanés de la quantité affichée au meilleur ask",
    ),
    _v(
        "profondeur_10_bid",
        5,
        "contrats",
        CALCULEE,
        SNAPSHOTS,
        DESCRIPTIVE,
        _SNAPS,
        "moyenne sur les instantanés de la somme des quantités des niveaux bid reçus (au plus 10)",
    ),
    _v(
        "profondeur_10_ask",
        5,
        "contrats",
        CALCULEE,
        SNAPSHOTS,
        DESCRIPTIVE,
        _SNAPS,
        "moyenne sur les instantanés de la somme des quantités des niveaux ask reçus (au plus 10)",
    ),
    _v(
        "profondeur_10_totale",
        5,
        "contrats",
        CALCULEE,
        SNAPSHOTS,
        AMPLITUDE,
        _SNAPS,
        "profondeur_10_bid + profondeur_10_ask",
    ),
    _v(
        "niveaux_recus_min",
        5,
        "niveaux",
        BRUTE,
        SNAPSHOTS,
        DESCRIPTIVE,
        _SNAPS,
        "plus petit nombre de niveaux reçus d'un côté dans les instantanés de la barre",
    ),
    # 6 -------------------------------------------------------------------------------------------------
    _v(
        "ajouts_bid",
        6,
        "contrats",
        CALCULEE,
        BOOK_FLOW,
        DESCRIPTIVE,
        _L2,
        "somme des hausses de quantité "
        "affichée aux prix bid proches du meilleur prix (moteur : book_flow.near_best_ticks)",
    ),
    _v("ajouts_ask", 6, "contrats", CALCULEE, BOOK_FLOW, DESCRIPTIVE, _L2, "idem côté ask"),
    _v(
        "retraits_bid",
        6,
        "contrats",
        CALCULEE,
        BOOK_FLOW,
        DESCRIPTIVE,
        _L2,
        "somme des baisses de quantité affichée (valeur absolue) aux prix bid proches du meilleur prix",
    ),
    _v("retraits_ask", 6, "contrats", CALCULEE, BOOK_FLOW, DESCRIPTIVE, _L2, "idem côté ask"),
    _v(
        "annulations_est_bid",
        6,
        "contrats",
        APPROXIMATION,
        BOOK_FLOW,
        DESCRIPTIVE,
        _L2,
        "somme par prix bid "
        "de max(0, retraits(p) - volume vendeur exécuté à p) : retrait non expliqué par une exécution",
    ),
    _v(
        "annulations_est_ask",
        6,
        "contrats",
        APPROXIMATION,
        BOOK_FLOW,
        DESCRIPTIVE,
        _L2,
        "somme par prix ask de max(0, retraits(p) - volume acheteur exécuté à p)",
    ),
    _v(
        "execute_sans_retrait_bid",
        6,
        "contrats",
        APPROXIMATION,
        BOOK_FLOW,
        DESCRIPTIVE,
        _L2,
        "somme par prix "
        "bid de max(0, volume vendeur exécuté à p - retraits(p)) : exécuté sans baisse affichée équivalente",
    ),
    _v(
        "execute_sans_retrait_ask",
        6,
        "contrats",
        APPROXIMATION,
        BOOK_FLOW,
        DESCRIPTIVE,
        _L2,
        "idem côté ask avec le volume acheteur",
    ),
    _v(
        "flux_net_carnet",
        6,
        "sans unité",
        CALCULEE,
        BOOK_FLOW,
        SIGNED,
        _L2,
        "((ajouts_bid - retraits_bid) - (ajouts_ask - retraits_ask)) / (ajouts + retraits des deux côtés)",
    ),
    _v(
        "annulations_desequilibre",
        6,
        "sans unité",
        APPROXIMATION,
        BOOK_FLOW,
        SIGNED,
        _L2,
        "(annulations_est_ask - annulations_est_bid) / (annulations_est_ask + annulations_est_bid)",
    ),
    # 7 -------------------------------------------------------------------------------------------------
    _v(
        "absorption_bid",
        7,
        "contrats",
        APPROXIMATION,
        BOOK_FLOW,
        DESCRIPTIVE,
        _L2,
        "somme sur les prix bid p "
        "tenus (meilleur bid en fin de barre >= p) de min(volume vendeur exécuté à p, ajouts à p) : vendeurs "
        "absorbés par une liquidité acheteuse rechargée",
    ),
    _v(
        "absorption_ask",
        7,
        "contrats",
        APPROXIMATION,
        BOOK_FLOW,
        DESCRIPTIVE,
        _L2,
        "somme sur les prix ask p "
        "tenus (meilleur ask en fin de barre <= p) de min(volume acheteur exécuté à p, ajouts à p)",
    ),
    _v(
        "absorption_nette",
        7,
        "sans unité",
        APPROXIMATION,
        BOOK_FLOW,
        SIGNED,
        _L2,
        "(absorption_bid - absorption_ask) / (A + V)",
    ),
    _v(
        "au_dela_affiche_bid",
        7,
        "contrats",
        CALCULEE,
        BOOK_FLOW,
        DESCRIPTIVE,
        _L2,
        "somme par prix bid de "
        "max(0, volume vendeur exécuté à p - plus grande quantité affichée à p pendant la barre)",
    ),
    _v("au_dela_affiche_ask", 7, "contrats", CALCULEE, BOOK_FLOW, DESCRIPTIVE, _L2, "idem côté ask"),
    # 8 -------------------------------------------------------------------------------------------------
    _v(
        "desequilibre_n1",
        8,
        "sans unité",
        CALCULEE,
        SNAPSHOTS,
        SIGNED,
        _SNAPS,
        "moyenne sur les instantanés de (qb_1 - qa_1) / (qb_1 + qa_1)",
    ),
    _v(
        "desequilibre_10",
        8,
        "sans unité",
        CALCULEE,
        SNAPSHOTS,
        SIGNED,
        _SNAPS,
        "moyenne sur les instantanés "
        "de (somme qb - somme qa) / (somme qb + somme qa) sur les niveaux reçus des deux côtés (au plus 10)",
    ),
    _v(
        "concentration_bid",
        8,
        "sans unité",
        CALCULEE,
        SNAPSHOTS,
        DESCRIPTIVE,
        _SNAPS,
        "moyenne sur les instantanés de l'indice de Herfindahl des quantités bid : somme (q_m / somme q)^2",
    ),
    _v("concentration_ask", 8, "sans unité", CALCULEE, SNAPSHOTS, DESCRIPTIVE, _SNAPS, "idem côté ask"),
    _v(
        "concentration_ecart",
        8,
        "sans unité",
        CALCULEE,
        SNAPSHOTS,
        SIGNED,
        _SNAPS,
        "concentration_bid - concentration_ask",
    ),
    # 9 -------------------------------------------------------------------------------------------------
    _v(
        "variation_desequilibre_10",
        9,
        "sans unité",
        CALCULEE,
        SNAPSHOTS,
        SIGNED,
        _SNAPS,
        "desequilibre_10(t) - desequilibre_10(t - 1 barre), les deux barres contiguës et mesurées",
    ),
    _v(
        "variation_delta_ratio",
        9,
        "sans unité",
        CALCULEE,
        CONTENT,
        SIGNED,
        _TRADES,
        "delta_ratio(t) - delta_ratio(t - 1 barre), les deux barres contiguës et complètes",
    ),
    # 10 ------------------------------------------------------------------------------------------------
    _v(
        "transactions_par_s",
        10,
        "par seconde",
        CALCULEE,
        PRICES,
        AMPLITUDE,
        _TRADES,
        "nombre de transactions / durée de la barre",
    ),
    _v(
        "volume_par_s",
        10,
        "contrats par seconde",
        CALCULEE,
        PRICES,
        DESCRIPTIVE,
        _TRADES,
        "volume / durée de la barre",
    ),
    _v(
        "max_transactions_par_s",
        10,
        "par seconde",
        CALCULEE,
        PRICES,
        DESCRIPTIVE,
        _TRADES,
        "plus grand nombre de transactions dans une seconde (heure source)",
    ),
    _v(
        "mises_a_jour_carnet_par_s",
        10,
        "par seconde",
        CALCULEE,
        PRICES,
        AMPLITUDE,
        "l2 (nombre de messages)",
        "incréments du carnet reçus / durée de la barre",
    ),
    _v(
        "trajet_ticks",
        10,
        "ticks",
        CALCULEE,
        PRICES,
        AMPLITUDE,
        _TRADES,
        "somme des |p_i - p_i-1| entre transactions successives de la barre (ordre de réception)",
    ),
    _v(
        "efficacite_prix",
        10,
        "part",
        CALCULEE,
        PRICES,
        DESCRIPTIVE,
        _TRADES,
        "|clôture - ouverture| / trajet_ticks",
    ),
    # 11 ------------------------------------------------------------------------------------------------
    _v(
        "epuisement_haut",
        11,
        "ratio",
        CALCULEE,
        CONTENT,
        SIGNED,
        _TRADES,
        "sur une barre qui dépasse le plus haut des 20 barres précédentes de la séance "
        "(moteur : moves.range_bars) : A(t) / médiane de A sur ces 20 barres (moteur : baseline_bars) ; "
        "< 1 : nouveau sommet avec moins d'acheteurs",
    ),
    _v(
        "epuisement_bas",
        11,
        "ratio",
        CALCULEE,
        CONTENT,
        SIGNED,
        _TRADES,
        "sur une barre qui passe sous le "
        "plus bas des 20 barres précédentes : V(t) / médiane de V sur ces 20 barres",
    ),
    # 12 ------------------------------------------------------------------------------------------------
    _v(
        "rafale_max_achat",
        12,
        "contrats",
        CALCULEE,
        CONTENT,
        DESCRIPTIVE,
        _TRADES,
        "plus grand volume d'une "
        "suite de transactions acheteuses consécutives séparées d'au plus moves.run_gap_ms",
    ),
    _v("rafale_max_vente", 12, "contrats", CALCULEE, CONTENT, DESCRIPTIVE, _TRADES, "idem vendeuses"),
    _v(
        "rafales_multi_prix_achat",
        12,
        "nombre",
        CALCULEE,
        CONTENT,
        DESCRIPTIVE,
        _TRADES,
        "suites acheteuses qui touchent au moins 2 prix",
    ),
    _v(
        "rafales_multi_prix_vente",
        12,
        "nombre",
        CALCULEE,
        CONTENT,
        DESCRIPTIVE,
        _TRADES,
        "suites vendeuses qui touchent au moins 2 prix",
    ),
    _v(
        "rafale_desequilibre",
        12,
        "sans unité",
        CALCULEE,
        CONTENT,
        SIGNED,
        _TRADES,
        "(rafale_max_achat - rafale_max_vente) / (rafale_max_achat + rafale_max_vente)",
    ),
    # 14 ------------------------------------------------------------------------------------------------
    _v(
        "divergence_delta_prix",
        14,
        "-1, 0 ou 1",
        CALCULEE,
        CONTENT,
        DESCRIPTIVE,
        _TRADES,
        "signe(delta) quand delta et clôture - ouverture sont non nuls et de signes opposés, sinon 0",
    ),
    _v(
        "divergence_profondeur_prix",
        14,
        "-1, 0 ou 1",
        CALCULEE,
        SNAPSHOTS,
        DESCRIPTIVE,
        _SNAPS + ", " + _TRADES,
        "signe(variation_desequilibre_10) quand elle et clôture - ouverture sont non nulles et de "
        "signes opposés, sinon 0",
    ),
)
BY_NAME: Final[Mapping[str, Variable]] = {v.name: v for v in VARIABLES}
assert len(BY_NAME) == len(VARIABLES)  # noqa: S101 - unique names, checked at import


@dataclass(frozen=True, slots=True)
class DimensionSettings:
    bar_ns: int
    calendar: CmeCalendar
    book_levels: int
    run_gap_ns: int
    range_bars: int
    baseline_bars: int
    min_snapshots: int

    def __post_init__(self) -> None:
        if self.bar_ns <= 0 or (5 * 60 * NS_PER_S) % self.bar_ns:
            raise ValueError("la durée d'une barre doit diviser exactement 5 minutes")
        if min(self.book_levels, self.range_bars, self.baseline_bars, self.min_snapshots) < 1:
            raise ValueError("paramètres du moteur invalides")


@dataclass(slots=True)
class DimensionRow:
    symbol: str
    day: date
    start_ns: int
    index: int
    """Bar number in the regular session (0: the bar that starts at the open, 09:30 New York)."""
    minute: int
    """Minutes since the regular open at the start of the bar."""
    close_ticks: int | None
    open_ticks: int | None
    prices_ok: bool
    """Every trade of the bar is there: its close is a real last price (future moves read it)."""
    values: dict[str, float]
    """Variable name -> value; NaN when not measured on this bar."""
    missing: dict[str, str] = field(default_factory=dict)
    """Variable name -> why it was not measured."""


# ------------------------------------------------------------------------------------------- formulas
def mlofi_terms(previous: BookSample, current: BookSample, levels: int) -> list[int]:
    """OFI term of each level m (1..M) between two snapshots, M = levels present on both sides in both."""
    depth = min(levels, len(previous.bids), len(previous.asks), len(current.bids), len(current.asks))
    out = []
    for m in range(depth):
        pb0, qb0 = previous.bids[m]
        pb1, qb1 = current.bids[m]
        pa0, qa0 = previous.asks[m]
        pa1, qa1 = current.asks[m]
        term = 0
        if pb1 >= pb0:
            term += qb1
        if pb1 <= pb0:
            term -= qb0
        if pa1 <= pa0:
            term -= qa1
        if pa1 >= pa0:
            term += qa0
        out.append(term)
    return out


@dataclass(frozen=True, slots=True)
class Mlofi:
    levels: int
    per_level: tuple[int, ...]
    pairs: int
    mean_depth: float
    """Mean over the snapshots of the bar of sum over the M levels of (qb_m + qa_m) / 2."""


def mlofi(previous: BookSample | None, samples: Sequence[BookSample], levels: int) -> Mlofi | None:
    """MLOFI of a bar: per level, the sum of the terms over successive snapshots; M is the smallest
    number of levels shared by every pair (a level missing from one pair is never filled in)."""
    chain = ([previous] if previous is not None else []) + list(samples)
    if len(chain) < 2:
        return None
    terms = [mlofi_terms(a, b, levels) for a, b in pairwise(chain)]
    depth = min(len(t) for t in terms)
    if depth == 0:
        return None
    per_level = tuple(sum(t[m] for t in terms) for m in range(depth))
    sizes = [
        sum(s.bids[m][1] + s.asks[m][1] for m in range(depth)) / 2
        for s in samples
        if len(s.bids) >= depth and len(s.asks) >= depth
    ]
    mean_depth = sum(sizes) / len(sizes) if sizes else 0.0
    return Mlofi(depth, per_level, len(terms), mean_depth)


def hhi(levels: Sequence[Level], depth: int) -> float | None:
    """Herfindahl index of the displayed sizes of the first ``depth`` levels (1/k: spread evenly over k
    levels; 1: everything at one level)."""
    sizes = [size for _, size in levels[:depth]]
    total = sum(sizes)
    if total <= 0:
        return None
    return sum((s / total) ** 2 for s in sizes)


def _mean(values: Iterable[float | None]) -> float:
    kept = [v for v in values if v is not None]
    return sum(kept) / len(kept) if kept else NAN


def snapshot_measures(samples: Sequence[BookSample], levels: int) -> dict[str, float]:
    """Depth, imbalance and concentration, each a mean over the snapshots of the bar."""

    def ratio(b: float, a: float) -> float | None:
        return (b - a) / (b + a) if b + a > 0 else None

    def top(s: BookSample) -> int:
        return min(levels, len(s.bids), len(s.asks))

    usable = [s for s in samples if s.bids and s.asks]
    if not usable:
        return {}
    n1_bid = _mean(float(s.bids[0][1]) for s in usable)
    n1_ask = _mean(float(s.asks[0][1]) for s in usable)
    d_bid = _mean(float(sum(q for _, q in s.bids[:levels])) for s in usable)
    d_ask = _mean(float(sum(q for _, q in s.asks[:levels])) for s in usable)
    conc_bid = _mean(hhi(s.bids, levels) for s in usable)
    conc_ask = _mean(hhi(s.asks, levels) for s in usable)
    return {
        "profondeur_n1_bid": n1_bid,
        "profondeur_n1_ask": n1_ask,
        "profondeur_10_bid": d_bid,
        "profondeur_10_ask": d_ask,
        "profondeur_10_totale": d_bid + d_ask,
        "niveaux_recus_min": float(min(min(len(s.bids), len(s.asks)) for s in usable)),
        "desequilibre_n1": _mean(ratio(s.bids[0][1], s.asks[0][1]) for s in usable),
        "desequilibre_10": _mean(
            ratio(sum(q for _, q in s.bids[: top(s)]), sum(q for _, q in s.asks[: top(s)])) for s in usable
        ),
        "concentration_bid": conc_bid,
        "concentration_ask": conc_ask,
        "concentration_ecart": conc_bid - conc_ask,
    }


def book_flow_measures(bar: FlowBar) -> dict[str, float]:
    """Adds, removals, estimated cancellations and absorption from the per-price book flow of the bar
    and its footprint. The passive side of a buyer is the ask, of a seller the bid."""
    sold = {lv.price_ticks: lv.bid_volume for lv in bar.footprint}  # sellers hit the bid at this price
    bought = {lv.price_ticks: lv.ask_volume for lv in bar.footprint}  # buyers lifted the ask
    out: dict[str, float] = {}
    for side, executed, name in ((BookSide.BID, sold, "bid"), (BookSide.ASK, bought, "ask")):
        flows = {price: flow for (s, price), flow in bar.level_flow.items() if s is side}
        added = sum(flow.added for flow in flows.values())
        removed = sum(flow.removed for flow in flows.values())
        cancelled = sum(max(0, flow.removed - executed.get(price, 0)) for price, flow in flows.items())
        beyond_removed = sum(
            max(0, volume - (flows[price].removed if price in flows else 0))
            for price, volume in executed.items()
        )
        beyond_shown = sum(
            max(0, volume - flows[price].max_displayed)
            for price, volume in executed.items()
            if price in flows
        )
        out[f"ajouts_{name}"] = float(added)
        out[f"retraits_{name}"] = float(removed)
        out[f"annulations_est_{name}"] = float(cancelled)
        out[f"execute_sans_retrait_{name}"] = float(beyond_removed)
        out[f"au_dela_affiche_{name}"] = float(beyond_shown)
    churn = out["ajouts_bid"] + out["retraits_bid"] + out["ajouts_ask"] + out["retraits_ask"]
    out["flux_net_carnet"] = (
        ((out["ajouts_bid"] - out["retraits_bid"]) - (out["ajouts_ask"] - out["retraits_ask"])) / churn
        if churn > 0
        else NAN
    )
    cancels = out["annulations_est_ask"] + out["annulations_est_bid"]
    out["annulations_desequilibre"] = (
        (out["annulations_est_ask"] - out["annulations_est_bid"]) / cancels if cancels > 0 else NAN
    )
    end = bar.book_end
    if end.usable and end.bids and end.asks:
        best_bid, best_ask = end.bids[0][0], end.asks[0][0]
        absorbed_bid = sum(
            min(sold.get(price, 0), flow.added)
            for (s, price), flow in bar.level_flow.items()
            if s is BookSide.BID and best_bid >= price
        )
        absorbed_ask = sum(
            min(bought.get(price, 0), flow.added)
            for (s, price), flow in bar.level_flow.items()
            if s is BookSide.ASK and best_ask <= price
        )
        out["absorption_bid"] = float(absorbed_bid)
        out["absorption_ask"] = float(absorbed_ask)
        aggressive = bar.buy_volume + bar.sell_volume
        out["absorption_nette"] = (absorbed_bid - absorbed_ask) / aggressive if aggressive else NAN
    return out


@dataclass(frozen=True, slots=True)
class Runs:
    max_buy: int
    max_sell: int
    multi_price_buy: int
    multi_price_sell: int


def runs(tape: TradeTape, gap_ns: int) -> Runs:
    """Aggressive sequences of the tape (order received): consecutive trades of the same known side, at
    most ``gap_ns`` apart. A trade of the other side or without side ends the sequence."""
    best = {1: 0, -1: 0}
    multi = {1: 0, -1: 0}
    side = 0
    volume = 0
    prices: set[int] = set()
    last_ns = 0

    def close() -> None:
        if side:
            best[side] = max(best[side], volume)
            if len(prices) >= 2:
                multi[side] += 1

    for i in range(len(tape)):
        s, t = tape.side[i], tape.ns[i]
        if s != 0 and s == side and t - last_ns <= gap_ns:
            volume += tape.size[i]
            prices.add(tape.price[i])
        else:
            close()
            side, volume, prices = s, tape.size[i], {tape.price[i]}
        last_ns = t
    close()
    return Runs(best[1], best[-1], multi[1], multi[-1])


def path_ticks(tape: TradeTape) -> int:
    return sum(abs(tape.price[i] - tape.price[i - 1]) for i in range(1, len(tape)))


def _sign(value: float) -> int:
    return (value > 0) - (value < 0)


# -------------------------------------------------------------------------------------------- tracker
@dataclass(frozen=True, slots=True)
class _Past:
    """One earlier bar of the same regular session: prices None when its trades are incomplete,
    volumes None when its content is (aggressor side missing for part of the volume)."""

    start_ns: int
    high: int | None
    low: int | None
    buy: int | None
    sell: int | None
    delta: int | None


@dataclass(slots=True)
class _Memory:
    """What one symbol's earlier bars of the same regular session left for the next ones."""

    day: date | None = None
    last_start: int | None = None
    cvd: int | None = 0
    """None once a bar of the session is missing or incomplete (the CVD is no longer exact)."""
    last_sample: BookSample | None = None
    previous: dict[str, float] = field(default_factory=dict)
    recent: deque[_Past] = field(default_factory=deque)


class DimensionTracker:
    """One row per bar of the regular session, fed with every bar of the engine in order."""

    def __init__(self, settings: DimensionSettings) -> None:
        self.settings = settings
        self._memory: dict[str, _Memory] = {}
        self.skipped: Counter[str] = Counter()
        """Bars without a row, by reason."""
        self._keep = max(settings.range_bars, settings.baseline_bars, self._bars_in(5 * 60))

    def _bars_in(self, seconds: int) -> int:
        return seconds * NS_PER_S // self.settings.bar_ns

    def add(self, bar: FlowBar) -> DimensionRow | None:
        s = self.settings
        day = date.fromisoformat(bar.trading_day)
        open_ns, close_ns = s.calendar.rth_window(day)
        if not (open_ns <= bar.start_ns and bar.end_ns <= close_ns):
            self.skipped["hors séance régulière"] += 1
            return None
        memory = self._memory.setdefault(bar.symbol, _Memory())
        contiguous = memory.day == day and memory.last_start == bar.start_ns - s.bar_ns
        if memory.day != day:
            memory.day, memory.last_sample, memory.previous, memory.recent = day, None, {}, deque()
            memory.cvd = 0 if bar.start_ns == open_ns else None  # first bars missing: CVD not known
        elif not contiguous:
            memory.cvd = None
        prices_ok = not bar.price_gaps() and bar.close_ticks is not None and bar.open_ticks is not None
        content_ok = prices_ok and not bar.content_gaps()
        row = DimensionRow(
            bar.symbol,
            day,
            bar.start_ns,
            (bar.start_ns - open_ns) // s.bar_ns,
            (bar.start_ns - open_ns) // (60 * NS_PER_S),
            bar.close_ticks,
            bar.open_ticks,
            prices_ok,
            {v.name: NAN for v in VARIABLES},
        )
        need_ok = {
            PRICES: prices_ok,
            CONTENT: content_ok,
            QUOTES: prices_ok and bar.ofi is not None and bar.ofi_terms > 0,
            SNAPSHOTS: prices_ok and len(bar.book_samples) >= s.min_snapshots,
            BOOK_FLOW: content_ok and not bar.book_flow_gaps(),
        }
        values = row.values
        if prices_ok:
            self._activity(bar, values)
        if content_ok:
            self._trades(bar, values, memory)
        else:
            memory.cvd = None
        if need_ok[QUOTES] and bar.ofi is not None:
            values["ofi"] = float(bar.ofi)
            if bar.mean_best_depth:
                values["ofi_norm"] = bar.ofi / bar.mean_best_depth
        if need_ok[SNAPSHOTS]:
            self._snapshots(bar, values, memory.last_sample if contiguous else None)
        if need_ok[BOOK_FLOW]:
            values.update(book_flow_measures(bar))
        undefined = self._derived(bar, values, memory, contiguous)
        for variable in VARIABLES:
            if math.isnan(values[variable.name]):
                row.missing[variable.name] = undefined.get(variable.name) or self._why(variable, need_ok, bar)
        memory.last_start = bar.start_ns
        memory.last_sample = bar.book_samples[-1] if bar.book_samples and prices_ok else None
        memory.previous = {
            k: values[k] for k in ("desequilibre_10", "delta_ratio") if not math.isnan(values[k])
        }
        memory.recent.append(
            _Past(
                bar.start_ns,
                bar.high_ticks if prices_ok else None,
                bar.low_ticks if prices_ok else None,
                bar.buy_volume if content_ok else None,
                bar.sell_volume if content_ok else None,
                bar.delta if content_ok else None,
            )
        )
        while len(memory.recent) > self._keep:
            memory.recent.popleft()
        return row

    def _activity(self, bar: FlowBar, values: dict[str, float]) -> None:
        seconds = self.settings.bar_ns / NS_PER_S
        values["volume_sans_cote_part"] = bar.unknown_volume / bar.volume if bar.volume else NAN
        values["transactions_par_s"] = bar.trades / seconds
        values["volume_par_s"] = bar.volume / seconds
        values["max_transactions_par_s"] = float(bar.max_trades_per_second)
        values["mises_a_jour_carnet_par_s"] = (
            sum(bar.book_updates.values()) + bar.book_updates_untimed
        ) / seconds
        path = path_ticks(bar.tape)
        values["trajet_ticks"] = float(path)
        if path and bar.open_ticks is not None and bar.close_ticks is not None:
            values["efficacite_prix"] = abs(bar.close_ticks - bar.open_ticks) / path

    def _trades(self, bar: FlowBar, values: dict[str, float], memory: _Memory) -> None:
        values["achats"] = float(bar.buy_volume)
        values["ventes"] = float(bar.sell_volume)
        values["delta"] = float(bar.delta)
        aggressive = bar.buy_volume + bar.sell_volume
        if aggressive:
            values["delta_ratio"] = bar.delta / aggressive
        if memory.cvd is not None:
            memory.cvd += bar.delta
            values["cvd_seance"] = float(memory.cvd)
        r = runs(bar.tape, self.settings.run_gap_ns)
        values["rafale_max_achat"] = float(r.max_buy)
        values["rafale_max_vente"] = float(r.max_sell)
        values["rafales_multi_prix_achat"] = float(r.multi_price_buy)
        values["rafales_multi_prix_vente"] = float(r.multi_price_sell)
        if r.max_buy + r.max_sell:
            values["rafale_desequilibre"] = (r.max_buy - r.max_sell) / (r.max_buy + r.max_sell)
        if bar.open_ticks is not None and bar.close_ticks is not None:
            move = bar.close_ticks - bar.open_ticks
            opposite = bar.delta != 0 and move != 0 and _sign(bar.delta) != _sign(move)
            values["divergence_delta_prix"] = float(_sign(bar.delta)) if opposite else 0.0

    def _snapshots(self, bar: FlowBar, values: dict[str, float], previous: BookSample | None) -> None:
        levels = self.settings.book_levels
        values.update(snapshot_measures(bar.book_samples, levels))
        result = mlofi(previous, bar.book_samples, levels)
        if result is None:
            return
        for m, term in enumerate(result.per_level, start=1):
            values[f"mlofi_{m}"] = float(term)
        total = sum(result.per_level)
        values["mlofi_niveaux"] = float(result.levels)
        values["mlofi_somme"] = float(total)
        if result.mean_depth > 0:
            values["mlofi_norm"] = total / result.mean_depth

    def _derived(
        self, bar: FlowBar, values: dict[str, float], memory: _Memory, contiguous: bool
    ) -> dict[str, str]:
        """Variables that read the earlier bars of the session; returns why some are not defined."""
        undefined: dict[str, str] = {}
        if contiguous:
            for name, base in (
                ("variation_desequilibre_10", "desequilibre_10"),
                ("variation_delta_ratio", "delta_ratio"),
            ):
                if base in memory.previous and not math.isnan(values[base]):
                    values[name] = values[base] - memory.previous[base]
        change = values["variation_desequilibre_10"]
        if not math.isnan(change) and bar.open_ticks is not None and bar.close_ticks is not None:
            move = bar.close_ticks - bar.open_ticks
            opposite = change != 0 and move != 0 and _sign(change) != _sign(move)
            values["divergence_profondeur_prix"] = float(_sign(change)) if opposite else 0.0
        recent = list(memory.recent)
        window = self._bars_in(5 * 60) - 1
        last = recent[-window:] if window else []
        if not math.isnan(values["delta"]) and len(last) == window and self._chained(last, bar.start_ns):
            deltas = [past.delta for past in last if past.delta is not None]
            if len(deltas) == window:
                values["cvd_variation_5min"] = values["delta"] + sum(deltas)
        self._exhaustion(bar, values, recent, undefined)
        return undefined

    def _exhaustion(
        self, bar: FlowBar, values: dict[str, float], recent: list[_Past], undefined: dict[str, str]
    ) -> None:
        s = self.settings
        reference, base = recent[-s.range_bars :], recent[-s.baseline_bars :]
        if (
            len(reference) < s.range_bars
            or len(base) < s.baseline_bars
            or not self._chained(reference, bar.start_ns)
            or not self._chained(base, bar.start_ns)
        ):
            return
        highs = [p.high for p in reference if p.high is not None]
        lows = [p.low for p in reference if p.low is not None]
        buys = [p.buy for p in base if p.buy is not None]
        sells = [p.sell for p in base if p.sell is not None]
        if math.isnan(values["achats"]) or len(highs) < len(reference) or len(buys) < len(base):
            pass
        elif bar.high_ticks is None or bar.high_ticks <= max(highs):
            undefined["epuisement_haut"] = "pas de nouveau plus haut des barres de référence (non défini)"
        elif median(buys) > 0:
            values["epuisement_haut"] = bar.buy_volume / median(buys)
        if math.isnan(values["ventes"]) or len(lows) < len(reference) or len(sells) < len(base):
            return
        if bar.low_ticks is None or bar.low_ticks >= min(lows):
            undefined["epuisement_bas"] = "pas de nouveau plus bas des barres de référence (non défini)"
        elif median(sells) > 0:
            values["epuisement_bas"] = bar.sell_volume / median(sells)

    def _chained(self, items: Sequence[_Past], start_ns: int) -> bool:
        """The bars just before ``start_ns``, one per period without a hole."""
        step = self.settings.bar_ns
        n = len(items)
        return all(item.start_ns == start_ns - (n - i) * step for i, item in enumerate(items))

    def _why(self, variable: Variable, need_ok: Mapping[str, bool], bar: FlowBar) -> str:
        if not need_ok[variable.needs]:
            if not need_ok[PRICES]:
                return "transactions de la barre incomplètes (perte, interruption ou barre partielle)"
            if variable.needs == SNAPSHOTS:
                return f"moins de {self.settings.min_snapshots} instantanés du carnet dans la barre"
            if variable.needs == QUOTES:
                return "aucune mise à jour de cotation exploitable"
            if not need_ok[CONTENT]:
                return "côté agresseur non fourni pour une partie du volume"
            return "flux du carnet incomplet (carnet non synchronisé ou différent des instantanés)"
        if variable.dimension in (2, 9, 11) or variable.name == "divergence_profondeur_prix":
            return "barres précédentes de la séance absentes ou incomplètes"
        if variable.dimension == 4:
            return "niveaux absents d'un instantané, ou aucun instantané précédent"
        return "dénominateur nul (aucun volume, aucune profondeur ou aucun flux)"
