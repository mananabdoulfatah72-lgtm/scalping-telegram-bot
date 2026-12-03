"""Expected FederGEX fields: CANDIDATE names to look for in real payloads - never a schema.

Every name below is copied from the FLUXES specification (section 3.1, list « Champs FederGEX
à détecter »), which relays the provider's public documentation and its support; the
``verification`` attribute records where each name comes from, not whether it exists. NO JSON
path is assumed here: the discovery tool searches real responses for these names and reports
where, and whether, they appear (first real inventory, 2026-12-03: docs/02_contrats_de_donnees.md).
A field becomes OBSERVED / CONFIRMED only through a versioned mapping file written by a human
after that inspection.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from fluxes.core.enums import FieldVerification

SPEC_SECTION: Final = "cahier des charges FLUXES, section 3.1"


class FieldGroup(StrEnum):
    CORE = "CORE"
    GAMMA = "GAMMA"
    GAMMA_PER_STRIKE = "GAMMA_PER_STRIKE"
    FLOW = "FLOW"
    BUILD = "BUILD"
    ADVANCED = "ADVANCED"


def normalize_name(name: str) -> str:
    """Case- and separator-insensitive form, used only to SUGGEST matches ('IV Calls' ~ 'ivCalls')."""
    return re.sub(r"[^0-9a-z]", "", name.lower())


@dataclass(frozen=True, slots=True)
class ExpectedField:
    name: str
    """Name exactly as written in the specification (not necessarily a JSON key)."""
    group: FieldGroup
    verification: FieldVerification
    basis: str
    note: str | None = None

    @property
    def normalized(self) -> str:
        return normalize_name(self.name)


_LISTED: Final = f"{SPEC_SECTION} (liste « Champs FederGEX à détecter »)"
_SUPPORT: Final = (
    f"{SPEC_SECTION} : annoncé par le support FederGEX pour SPX/SPY, "
    "non énuméré explicitement par la documentation publique"
)
_ADVANCED: Final = f"{SPEC_SECTION} : champ avancé « à détecter et valider s'il est réellement présent »"
_PULSE: Final = (
    "price",
    "net",
    "maxPos",
    "maxNeg",
    "addCount",
    "removeCount",
    "lastPulseAmt",
    "lastPulseTime",
    "lastPulseIsAdd",
)


def _fields(
    group: FieldGroup,
    names: tuple[str, ...],
    verification: FieldVerification,
    basis: str,
    note: str | None = None,
) -> tuple[ExpectedField, ...]:
    return tuple(ExpectedField(name, group, verification, basis, note) for name in names)


_DOC = FieldVerification.DOCUMENTED_UNVERIFIED

EXPECTED_FIELDS: Final[tuple[ExpectedField, ...]] = (
    *_fields(
        FieldGroup.CORE,
        ("ticker", "status", "session_id", "timestamp", "spot", "fetchedAt", "age_ms"),
        _DOC,
        _LISTED,
    ),
    *_fields(
        FieldGroup.GAMMA, ("zeroGamma", "majorPosVol", "majorNegVol", "netGexVol", "netGexOi"), _DOC, _LISTED
    ),
    *_fields(FieldGroup.GAMMA_PER_STRIKE, ("gammaVol", "gammaOi"), _DOC, _LISTED, "par strike"),
    *_fields(FieldGroup.FLOW, _PULSE, _DOC, _LISTED, "Gamma Flow ; mêmes noms que Gamma Build"),
    *_fields(FieldGroup.BUILD, _PULSE, _DOC, _LISTED, "Gamma Build ; mêmes noms que Gamma Flow"),
    *_fields(FieldGroup.ADVANCED, ("DEX", "Vanna", "Charm"), FieldVerification.REPORTED_UNVERIFIED, _SUPPORT),
    *_fields(
        FieldGroup.ADVANCED,
        ("IV Calls", "IV Puts"),
        _DOC,
        _ADVANCED,
        "libellé du cahier des charges, pas forcément le nom d'une clé JSON",
    ),
)

KNOWN_LIMITATIONS: Final[tuple[str, ...]] = (
    "Le GEX est agrégé sur les échéances incluses dans le modèle du fournisseur.",
    "Aucune séparation complète par échéance n'a été confirmée.",
    "Aucune contribution Calls/Puts séparée par strike n'a été confirmée.",
    "La méthodologie propriétaire n'est pas entièrement divulguée.",
    "Add/Remove dans Flow et Build ne sont pas des relevés directs de contrats achetés ou vendus.",
    "Volume et Open Interest ne sont pas interchangeables.",
    "Une variation d'OI ne prouve pas automatiquement l'ouverture de nouvelles positions intraday.",
    "Le GEX est une exposition modélisée, pas un relevé vérifié des portefeuilles des dealers.",
)
"""Spec 3.1 « Limites analytiques FederGEX »: they travel with every snapshot and explanation."""
