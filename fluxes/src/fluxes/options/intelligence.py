"""Options Intelligence v1 (spec 4.1) on the FederGEX snapshots of one channel.

Static exposure context of each usable snapshot, read as the provider sent it: net GEX by volume and by
open interest, zero gamma, major positive and negative gamma levels, spot; the position of the spot
relative to these levels. Its facts, each announced once it held ``confirm_snapshots`` usable snapshots in
a row:

* the spot crosses the zero gamma or a major level (the way it crossed, and whether the spot or the level
  moved);
* a major level moves to another price;
* the net GEX (volume, open interest) changes sign: the provider's sign convention is not disclosed, so a
  sign is a condition to study, never a market direction (« ne jamais supposer une relation universelle
  entre le signe du GEX et la direction future du marché »).

Its measures per minute (net GEX, zero gamma, levels) are ranked by the shared machinery: intraday
changes over 5 and 15 minutes and since the open, significant or not (``fluxes.options.series``).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any, Final

from fluxes.config.models import OptionsSettings
from fluxes.contracts.events import Sens
from fluxes.core.metrics import MetricValue
from fluxes.core.text import magnitude
from fluxes.core.units import Unit
from fluxes.options.events import (
    EventIds,
    OptionsEvent,
    OptionsFamily,
    computed_fact,
    make_event,
    provider_fact,
    way,
)
from fluxes.options.inputs import Confirmed, SnapshotInput, level_text, number, reading, side, sign
from fluxes.options.series import UNDERLYING, RankKind, Reading, Reference, SeriesSpec

ENGINE: Final = "options"
_PROVIDER: Final = Unit.PROVIDER_DEFINED.value

SERIES: Final[tuple[SeriesSpec, ...]] = (
    SeriesSpec(
        "gex_vol_net", ENGINE, "GEX volume net", _PROVIDER, RankKind.VARIATION, "GEX_VOL", provided=True
    ),
    SeriesSpec("gex_oi_net", ENGINE, "GEX OI net", _PROVIDER, RankKind.VARIATION, "GEX_OI", provided=True),
    SeriesSpec(
        "zero_gamma", ENGINE, "zéro gamma", UNDERLYING, RankKind.VARIATION, "ZERO_GAMMA", provided=True
    ),
    SeriesSpec("spot", ENGINE, "spot", UNDERLYING, provided=True),
    SeriesSpec("major_pos", ENGINE, "niveau gamma positif majeur", UNDERLYING, provided=True),
    SeriesSpec("major_neg", ENGINE, "niveau gamma négatif majeur", UNDERLYING, provided=True),
)

_METRICS: Final[Mapping[str, str]] = {
    "gex_vol_net": "gamma.net_gex_vol",
    "gex_oi_net": "gamma.net_gex_oi",
    "zero_gamma": "gamma.zero_gamma",
    "spot": "underlying.spot",
    "major_pos": "gamma.major_positive_vol",
    "major_neg": "gamma.major_negative_vol",
}
_LEVELS: Final = (
    ("ZERO_GAMMA", "zéro gamma", "gamma.zero_gamma"),
    ("MAJEUR_POSITIF", "niveau gamma positif majeur", "gamma.major_positive_vol"),
    ("MAJEUR_NEGATIF", "niveau gamma négatif majeur", "gamma.major_negative_vol"),
)
_SIGNS: Final = (
    ("GEX_VOL", "GEX volume net", "gamma.net_gex_vol"),
    ("GEX_OI", "GEX OI net", "gamma.net_gex_oi"),
)
_SIDE_FR: Final = {1: "au-dessus", -1: "au-dessous"}
_SIGN_FR: Final = {1: "positif", -1: "négatif"}
_SIGN_CODE: Final = {1: "POSITIF", -1: "NEGATIF"}
"""The new sign in the event code: a positive and a negative change are different facts."""


def event_kinds() -> dict[str, frozenset[str]]:
    """Every kind of event of 4.1 snapshot by snapshot, with the sens it can carry (empty: none)."""
    ways = frozenset({Sens.HAUSSE.value, Sens.BAISSE.value})
    out: dict[str, frozenset[str]] = {}
    for code, _, _ in _LEVELS:
        out[f"{OptionsFamily.CROISEMENT.value}_{code}"] = ways
        if code != "ZERO_GAMMA":
            out[f"{OptionsFamily.NIVEAU_DEPLACE.value}_{code}"] = ways
    for code, _, _ in _SIGNS:
        for new in _SIGN_CODE.values():
            out[f"{OptionsFamily.SIGNE.value}_{code}_{new}"] = frozenset()
    return out


class OptionsIntelligence:
    """Spec 4.1 for one channel. Feed it the usable snapshots in receipt order."""

    engine = ENGINE
    series = SERIES

    def __init__(self, settings: OptionsSettings, ids: EventIds, clock: Callable[[int], str]) -> None:
        self.settings = settings
        self.ids = ids
        self.clock = clock
        needed = settings.confirm_snapshots
        self._sides = {code: Confirmed[int](needed) for code, _, _ in _LEVELS}
        self._moves = {code: Confirmed[float](needed) for code, _, _ in _LEVELS if code != "ZERO_GAMMA"}
        self._signs = {code: Confirmed[int](needed) for code, _, _ in _SIGNS}

    def _all(self) -> list[Confirmed[Any]]:
        return [*self._sides.values(), *self._moves.values(), *self._signs.values()]

    def open_day(self, reference: Reference) -> None:
        del reference
        for confirmed in self._all():
            confirmed.reset()

    def gap(self) -> None:
        """A hole in the usable snapshots: what changed during it was not observed."""
        for confirmed in self._all():
            confirmed.reset()

    # ------------------------------------------------------------------ snapshots
    def on_snapshot(self, s: SnapshotInput) -> list[OptionsEvent]:
        metrics = s.snapshot.metrics
        spot, _ = number(metrics, "underlying.spot")
        events: list[OptionsEvent] = []
        for code, label, name in _LEVELS:
            level, _ = number(metrics, name)
            crossed = self._crossing(s, code, label, name, spot, level)
            if crossed is not None:
                events.append(crossed)
            if code in self._moves:
                moved = self._moved(s, code, label, name, level)
                if moved is not None:
                    events.append(moved)
        for code, label, name in _SIGNS:
            changed = self._sign(s, code, label, name, number(metrics, name)[0])
            if changed is not None:
                events.append(changed)
        return events

    def _crossing(
        self, s: SnapshotInput, code: str, label: str, name: str, spot: float | None, level: float | None
    ) -> OptionsEvent | None:
        confirmed = self._sides[code]
        change = confirmed.update(side(spot, level), s.at_ns)
        if change is None:
            if confirmed.value is not None and side(spot, level) == confirmed.value:
                confirmed.before = (spot, level)  # the last response on the confirmed side
            return None
        old, new = change
        assert spot is not None  # noqa: S101 - a side needs the spot...
        assert level is not None  # noqa: S101 - ...and the level
        spot_before, level_before = (*confirmed.before, None, None)[:2]
        confirmed.before = (spot, level)
        moved = []
        if spot_before is not None and spot_before != spot:
            moved.append(f"spot {level_text(spot_before)} -> {level_text(spot)}")
        if level_before is not None and level_before != level:
            moved.append(f"{label} {level_text(level_before)} -> {level_text(level)}")
        since = self.clock(confirmed.first_at_ns) if confirmed.first_at_ns is not None else "?"
        text = (
            f"le spot ({level_text(spot)}) passe {_SIDE_FR[new]} du {label} ({level_text(level)}), "
            f"confirmé sur {self.settings.confirm_snapshots} réponse(s) depuis {since}"
            + (f" ; depuis la dernière réponse {_SIDE_FR[old]} : {', '.join(moved)}" if moved else "")
        )
        facts = [
            provider_fact("spot", spot, s.underlying, s.at_ns, s.source_ns, s.ref),
            provider_fact(name, level, s.underlying, s.at_ns, s.source_ns, s.ref),
            computed_fact("ecart_spot_niveau", spot - level, s.underlying, s.at_ns, (s.ref,)),
        ]
        if spot_before is not None:
            facts.append(computed_fact("spot_avant", spot_before, s.underlying, s.at_ns, (s.ref,)))
        if level_before is not None:
            facts.append(computed_fact("niveau_avant", level_before, s.underlying, s.at_ns, (s.ref,)))
        return make_event(
            self.ids,
            engine=ENGINE,
            family=OptionsFamily.CROISEMENT,
            code=code,
            at_ns=s.at_ns,
            text=text,
            facts=tuple(facts),
            parameters={"confirm_snapshots": self.settings.confirm_snapshots},
            raw_refs=(s.ref,),
            sens=way(new),
        )

    def _moved(
        self, s: SnapshotInput, code: str, label: str, name: str, level: float | None
    ) -> OptionsEvent | None:
        change = self._moves[code].update(level, s.at_ns)
        if change is None:
            return None
        old, new = change
        text = (
            f"le {label} passe de {level_text(old)} à {level_text(new)} (confirmé sur "
            f"{self.settings.confirm_snapshots} réponse(s))"
        )
        facts = (
            provider_fact(name, new, s.underlying, s.at_ns, s.source_ns, s.ref),
            computed_fact("niveau_avant", old, s.underlying, s.at_ns, (s.ref,)),
            computed_fact("deplacement", new - old, s.underlying, s.at_ns, (s.ref,)),
        )
        return make_event(
            self.ids,
            engine=ENGINE,
            family=OptionsFamily.NIVEAU_DEPLACE,
            code=code,
            at_ns=s.at_ns,
            text=text,
            facts=facts,
            parameters={"confirm_snapshots": self.settings.confirm_snapshots},
            raw_refs=(s.ref,),
            sens=way(new - old),
        )

    def _sign(
        self, s: SnapshotInput, code: str, label: str, name: str, value: float | None
    ) -> OptionsEvent | None:
        confirmed = self._signs[code]
        change = confirmed.update(sign(value), s.at_ns)
        if change is None:
            if confirmed.value is not None and sign(value) == confirmed.value:
                confirmed.before = (value,)  # the last response with the confirmed sign
            return None
        old, new = change
        assert value is not None  # noqa: S101 - a sign needs a value
        before = confirmed.before[0] if confirmed.before else None
        confirmed.before = (value,)
        text = (
            f"le {label} passe de {_SIGN_FR[old]} à {_SIGN_FR[new]} ({magnitude(value)}"
            + (f", avant {magnitude(before)}" if before is not None else "")
            + f" ; confirmé sur {self.settings.confirm_snapshots} réponse(s)). Convention de signe du "
            "fournisseur non divulguée : aucune direction de marché n'en est déduite"
        )
        facts: list[MetricValue] = [
            provider_fact(name, value, Unit.PROVIDER_DEFINED, s.at_ns, s.source_ns, s.ref)
        ]
        if before is not None:
            facts.append(computed_fact("valeur_avant", before, Unit.PROVIDER_DEFINED, s.at_ns, (s.ref,)))
        return make_event(
            self.ids,
            engine=ENGINE,
            family=OptionsFamily.SIGNE,
            code=f"{code}_{_SIGN_CODE[new]}",
            at_ns=s.at_ns,
            text=text,
            facts=tuple(facts),
            parameters={"confirm_snapshots": self.settings.confirm_snapshots},
            raw_refs=(s.ref,),
            extra={"signe": _SIGN_FR[new], "signe_avant": _SIGN_FR[old]},
        )

    # ------------------------------------------------------------------ minutes
    def minute(self, minute: int, fresh: SnapshotInput | None, stale: str) -> dict[str, Reading]:
        del minute
        if fresh is None:
            return {spec.name: Reading(None, stale) for spec in SERIES}
        metrics = fresh.snapshot.metrics
        return {name: reading(metrics, metric, fresh.ref) for name, metric in _METRICS.items()}

    def details(self) -> dict[str, Any]:
        return {}
