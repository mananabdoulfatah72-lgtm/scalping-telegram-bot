"""Kinds of order-flow events and the code each one carries in its id (docs/formulas/orderflow_v1.md)."""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum
from types import MappingProxyType
from typing import Final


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
