"""Kinds of order-flow events and the code each one carries in its id (docs/formulas/orderflow_v1.md)."""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum
from types import MappingProxyType
from typing import Final

from fluxes.contracts.events import Sens


class EventKind(StrEnum):
    DESEQUILIBRES_EMPILES = "DESEQUILIBRES_EMPILES"
    ABSORPTION_POTENTIELLE = "ABSORPTION_POTENTIELLE"
    CONTINUATION = "CONTINUATION"
    ECHEC_CONTINUATION = "ECHEC_CONTINUATION"
    SUIVI_INDETERMINE = "SUIVI_INDETERMINE"
    RETRAIT_LIQUIDITE = "RETRAIT_LIQUIDITE"
    RECONSTITUTION_LIQUIDITE = "RECONSTITUTION_LIQUIDITE"
    # elements 4.4 B, D, F (sections 15 to 26 of the method)
    CONCENTRATION_LIQUIDITE = "CONCENTRATION_LIQUIDITE"
    PRESSION_CARNET = "PRESSION_CARNET"
    INSTABILITE_LIQUIDITE = "INSTABILITE_LIQUIDITE"
    TRAVERSEE_AGRESSIVE = "TRAVERSEE_AGRESSIVE"
    EPUISEMENT_LIQUIDITE = "EPUISEMENT_LIQUIDITE"
    CHANGEMENT_RAPIDE_CARNET = "CHANGEMENT_RAPIDE_CARNET"
    CASSURE_REJETEE = "CASSURE_REJETEE"
    SWEEP_POTENTIEL = "SWEEP_POTENTIEL"
    ACCELERATION_AGRESSIVE = "ACCELERATION_AGRESSIVE"
    CHANGEMENT_DESEQUILIBRE = "CHANGEMENT_DESEQUILIBRE"
    DIVERGENCE_DELTA_PRIX = "DIVERGENCE_DELTA_PRIX"
    # observed facts read by the contradictions engine (sections 29 and 30 of the method)
    DELTA_SANS_PROGRESSION = "DELTA_SANS_PROGRESSION"
    PRESSION_SANS_REACTION = "PRESSION_SANS_REACTION"


EVENT_CODES: Final[Mapping[EventKind, str]] = MappingProxyType(  # events of one bar (follow-ups: origin id)
    {
        EventKind.DESEQUILIBRES_EMPILES: "DES",
        EventKind.ABSORPTION_POTENTIELLE: "ABS",
        EventKind.RETRAIT_LIQUIDITE: "RET",
        EventKind.RECONSTITUTION_LIQUIDITE: "REC",
        EventKind.CONCENTRATION_LIQUIDITE: "CON",
        EventKind.PRESSION_CARNET: "PRE",
        EventKind.INSTABILITE_LIQUIDITE: "INS",
        EventKind.TRAVERSEE_AGRESSIVE: "TRA",
        EventKind.EPUISEMENT_LIQUIDITE: "EPU",
        EventKind.CHANGEMENT_RAPIDE_CARNET: "RAP",
        EventKind.CASSURE_REJETEE: "CRJ",
        EventKind.SWEEP_POTENTIEL: "SWP",
        EventKind.ACCELERATION_AGRESSIVE: "ACC",
        EventKind.CHANGEMENT_DESEQUILIBRE: "DSQ",
        EventKind.DIVERGENCE_DELTA_PRIX: "DIV",
        EventKind.DELTA_SANS_PROGRESSION: "DSP",
        EventKind.PRESSION_SANS_REACTION: "PSR",
    }
)

BOOK_KINDS: Final = frozenset(
    {
        EventKind.RETRAIT_LIQUIDITE,
        EventKind.RECONSTITUTION_LIQUIDITE,
        EventKind.CONCENTRATION_LIQUIDITE,
        EventKind.PRESSION_CARNET,
        EventKind.PRESSION_SANS_REACTION,
        EventKind.INSTABILITE_LIQUIDITE,
        EventKind.CHANGEMENT_RAPIDE_CARNET,
        EventKind.CHANGEMENT_DESEQUILIBRE,
    }
)
"""Events read from the displayed book (increments, snapshots or quotes): seen only on a bar whose book
data were complete."""
PRICE_KINDS: Final = frozenset(
    {
        EventKind.CONTINUATION,
        EventKind.ECHEC_CONTINUATION,
        EventKind.SUIVI_INDETERMINE,
        EventKind.CASSURE_REJETEE,
    }
)
"""Events read from the traded prices only (no aggressor side needed)."""

_AGGRESSOR: Final = frozenset({Sens.ACHAT, Sens.VENTE})
_MOVE: Final = frozenset({Sens.HAUSSE, Sens.BAISSE})
_BOOK_SIDE: Final = frozenset({Sens.BID, Sens.ASK})
EVENT_SENS: Final[Mapping[EventKind, frozenset[Sens]]] = MappingProxyType(
    {
        # the aggressors' side
        EventKind.DESEQUILIBRES_EMPILES: _AGGRESSOR,
        EventKind.TRAVERSEE_AGRESSIVE: _AGGRESSOR,
        EventKind.SWEEP_POTENTIEL: _AGGRESSOR,
        EventKind.ACCELERATION_AGRESSIVE: _AGGRESSOR,
        EventKind.DELTA_SANS_PROGRESSION: _AGGRESSOR,
        # the way of the price: the breakout attempted, the price move the delta diverges from
        EventKind.CASSURE_REJETEE: _MOVE,
        EventKind.DIVERGENCE_DELTA_PRIX: _MOVE,
        # the side of the book; a follow-up, the side of the absorption it follows
        EventKind.ABSORPTION_POTENTIELLE: _BOOK_SIDE,
        EventKind.CONTINUATION: _BOOK_SIDE,
        EventKind.ECHEC_CONTINUATION: _BOOK_SIDE,
        EventKind.SUIVI_INDETERMINE: _BOOK_SIDE,
        EventKind.RETRAIT_LIQUIDITE: _BOOK_SIDE,
        EventKind.RECONSTITUTION_LIQUIDITE: _BOOK_SIDE,
        EventKind.CONCENTRATION_LIQUIDITE: _BOOK_SIDE,
        EventKind.PRESSION_CARNET: _BOOK_SIDE,
        EventKind.PRESSION_SANS_REACTION: _BOOK_SIDE,
        EventKind.INSTABILITE_LIQUIDITE: _BOOK_SIDE,
        EventKind.CHANGEMENT_RAPIDE_CARNET: _BOOK_SIDE,
        EventKind.CHANGEMENT_DESEQUILIBRE: _BOOK_SIDE,
        EventKind.EPUISEMENT_LIQUIDITE: _BOOK_SIDE,
    }
)
"""The sides each kind of event can carry (detectors.py, analysis.py). CHANGEMENT_RAPIDE_CARNET has none when
both sides of the book changed as much."""
