"""What an analysis event states, shared by every engine (order flow, market structure, ...).

An event is either an observed fact, an estimate of a quantity the data do not give, or a clue (an
interpretation): never presented as more than it is (spec 4.4 C). Nothing an engine produces is
statistically validated until the validation engine says so: every event carries ``NOT_VALIDATED``.
"""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum
from types import MappingProxyType
from typing import Final

from fluxes.core.enums import QualityStatus

NOT_VALIDATED: Final = "NON VALIDÉ STATISTIQUEMENT"


class Nature(StrEnum):
    """What an event states (spec 4.4 C: a clue is never shown as an observed fact)."""

    FAIT_OBSERVE = "FAIT_OBSERVE"
    """Observed in the stream, or a fixed comparison of observed quantities by a documented rule."""
    ESTIMATION = "ESTIMATION"
    """A quantity the data do not give directly, estimated by a stated model."""
    INDICE = "INDICE"
    """An interpretation of observed facts: a clue, never a proof."""


class Sens(StrEnum):
    """Which way the fact points, stated as observed (never a trade direction): lets results be
    measured separately for each side instead of being mixed (spec 5 and 6)."""

    HAUSSE = "HAUSSE"
    """A price move, a break or a level crossed upwards."""
    BAISSE = "BAISSE"
    ACHAT = "ACHAT"
    """Aggressive buyers dominate."""
    VENTE = "VENTE"
    BID = "BID"
    """The fact concerns the bid side of the book (passive buyers)."""
    ASK = "ASK"


SENS_FR: Final[Mapping[Sens, str]] = MappingProxyType(
    {
        Sens.HAUSSE: "hausse",
        Sens.BAISSE: "baisse",
        Sens.ACHAT: "achat",
        Sens.VENTE: "vente",
        Sens.BID: "bid",
        Sens.ASK: "ask",
    }
)


NATURE_FR: Final[Mapping[Nature, str]] = MappingProxyType(
    {
        Nature.FAIT_OBSERVE: "fait observé",
        Nature.ESTIMATION: "estimation",
        Nature.INDICE: "indice",
    }
)

QUALITY_FR: Final[Mapping[QualityStatus, str]] = MappingProxyType(
    {
        QualityStatus.OK: "OK",
        QualityStatus.DEGRADED: "DÉGRADÉ",
        QualityStatus.STALE: "PÉRIMÉ",
        QualityStatus.INVALID: "INVALIDE",
        QualityStatus.DISCONNECTED: "DÉCONNECTÉ",
        QualityStatus.UNKNOWN: "INCONNU",
    }
)
"""French names of the data-quality statuses, as every engine shows them."""
