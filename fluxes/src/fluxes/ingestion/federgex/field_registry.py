"""Expected FederGEX fields: CANDIDATE names to look for in real payloads - never a schema.

Every name below is copied from the FLUXES specification (section 3.1, list « Champs FederGEX
à détecter »), which relays the provider's public documentation and its support (``basis``).
NO JSON path is assumed here: the discovery tool searches real responses for these names and
reports where, and whether, they appear (first real inventory, 2026-12-03:
docs/02_contrats_de_donnees.md); the paths live in the versioned mapping written by a human
after that inspection (config/mappings/federgex_snapshot_v1.yaml).

``verification`` is the evidence for each name:

* CONFIRMED: seen in real responses since 2026-12-03, and meaning, unit and timestamp stated by
  the provider's written support reply of 2026-12-04 (kept by the user, never published). For
  the exposures the stated unit is the provider's own scale, never a monetary one;
* OBSERVED: seen in real responses, but the provider does not state everything needed to use it
  (the implied volatilities: unit, expiration and method).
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
_ZEROS: Final = "les entrées au prix 0 et lastPulseTime = 0 restent inexpliquées (sentinelles supposées)"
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


_CONFIRMED = FieldVerification.CONFIRMED

EXPECTED_FIELDS: Final[tuple[ExpectedField, ...]] = (
    ExpectedField(
        "ticker",
        FieldGroup.CORE,
        FieldVerification.OBSERVED,
        _LISTED,
        "nom du canal, non décrit par le support",
    ),
    *_fields(
        FieldGroup.CORE,
        ("status", "session_id", "timestamp", "spot", "fetchedAt", "age_ms"),
        _CONFIRMED,
        _LISTED,
        "horodatages en millisecondes Unix ; spot dans l'échelle de prix du sous-jacent ; "
        "valeurs possibles de status non publiées (vues : live, stale)",
    ),
    *_fields(
        FieldGroup.GAMMA,
        ("zeroGamma", "majorPosVol", "majorNegVol", "netGexVol", "netGexOi"),
        _CONFIRMED,
        _LISTED,
        "niveaux dans l'échelle de prix du sous-jacent ; GEX dans l'échelle du fournisseur, "
        "sans unité monétaire",
    ),
    *_fields(
        FieldGroup.GAMMA_PER_STRIKE,
        ("gammaVol", "gammaOi"),
        _CONFIRMED,
        _LISTED,
        "par strike ; échelle du fournisseur, sans unité monétaire",
    ),
    *_fields(
        FieldGroup.FLOW,
        _PULSE,
        _CONFIRMED,
        _LISTED,
        f"Gamma Flow : variations les plus significatives du GEX ; mêmes noms que Gamma Build ; {_ZEROS}",
    ),
    *_fields(
        FieldGroup.BUILD,
        _PULSE,
        _CONFIRMED,
        _LISTED,
        "Gamma Build : cumul du GEX Volume par strike depuis la référence du début de séance régulière ; "
        f"mêmes noms que Gamma Flow ; {_ZEROS}",
    ),
    *_fields(
        FieldGroup.ADVANCED,
        ("DEX", "Vanna", "Charm"),
        _CONFIRMED,
        _SUPPORT,
        "state.delta (DEX), state.vanna, state.charm ; SPX et SPY seulement ; échelle native indiquée par "
        "le champ units ; conventions de signe non divulguées",
    ),
    *_fields(
        FieldGroup.ADVANCED,
        ("IV Calls", "IV Puts"),
        FieldVerification.OBSERVED,
        _ADVANCED,
        "callIv / putIv dans state.*.strikes[] ; sens confirmé (IV des calls et des puts, quand elle est "
        "disponible) ; unité, échéance et méthode non précisées",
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

SUPPORT_LIMITATIONS: Final[tuple[str, ...]] = (
    "Les expositions (GEX, DEX, Vanna, Charm) sont dans l'échelle propre au fournisseur : aucune unité "
    "monétaire, et deux expositions différentes ne se comparent pas directement sans normalisation.",
    "Formules, conventions de signe et normalisation ne sont pas divulguées : le sens d'un signe n'est "
    "jamais supposé, toute lecture directionnelle exige une validation statistique.",
    "DEX, Vanna et Charm sont des représentations analytiques, pas une observation des positions des "
    "teneurs de marché ni une classification des intervenants.",
    "La volatilité implicite des calls et des puts n'est fournie que lorsqu'elle est disponible ; son "
    "unité, son échéance et sa méthode ne sont pas précisées.",
)
"""Limits stated by the provider's written support reply (2026-12-04), in FLUXES's own words."""

SOURCE_LIMITATIONS: Final[tuple[str, ...]] = KNOWN_LIMITATIONS + SUPPORT_LIMITATIONS
"""What every FederGEX snapshot carries: the specification's limits, then the provider's."""
