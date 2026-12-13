"""Greeks Intelligence v1 (spec 4.3) on the FederGEX snapshots of one channel, when the source data are
really there (the ``state`` group: SPX and SPY only; empty before the open).

Read as the provider sends them (docs/formulas/options_v1.md):

* DEX, Vanna and Charm (``state.delta``, ``state.vanna``, ``state.charm``, confirmed by the provider):
  net, positive and negative sums of each profile, in the provider's own scale (never in dollars, never
  compared with one another); the strikes of the largest positive and negative values;
* implied volatility of the calls and of the puts at the strike nearest to the spot where it is given,
  and their difference at the nearest strike where both are given (unit, expiry and method not stated by
  the provider: compared only with itself over time);
* each Greek block has its own source time: a block older than the maximum age gives no value, whatever
  the others do, and the interval between two updates of each block is measured (« ne pas supposer que
  toutes les métriques sont actualisées à la même fréquence »).

Facts announced once they held ``confirm_snapshots`` usable snapshots in a row: a net exposure changes sign
(provider convention: never a direction), the strike of an extreme moves.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Final

from fluxes.config.models import OptionsSettings
from fluxes.contracts.events import Sens
from fluxes.contracts.options import GreekExposure
from fluxes.core.metrics import MetricValue
from fluxes.core.text import magnitude
from fluxes.core.time import format_ns_iso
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
from fluxes.options.inputs import Confirmed, SnapshotInput, level_text, number, sign
from fluxes.options.series import UNDERLYING, RankKind, Reading, Reference, SeriesSpec

ENGINE: Final = "greeks"
GREEKS: Final = (("delta", "DEX", "dex"), ("vanna", "VANNA", "vanna"), ("charm", "CHARM", "charm"))
"""Provider block, event code, series prefix."""
_PROVIDER: Final = Unit.PROVIDER_DEFINED.value
_FR: Final = {"delta": "DEX", "vanna": "Vanna", "charm": "Charm"}
_SIGN_FR: Final = {1: "positif", -1: "négatif"}
_SIGN_CODE: Final = {1: "POSITIF", -1: "NEGATIF"}
_SIDES: Final = (
    ("max_positive", "POSITIF", "plus forte valeur positive"),
    ("max_negative", "NEGATIF", "plus forte valeur négative"),
)
_GAP: Final = {"max_positive": "max_pos_gap", "max_negative": "max_neg_gap"}
"""Series of the spot minus the strike of each extreme (relation with the price, channel price scale)."""


def _greek_series() -> tuple[SeriesSpec, ...]:
    out: list[SeriesSpec] = []
    for block, code, prefix in GREEKS:
        name = _FR[block]
        out.append(
            SeriesSpec(
                f"{prefix}_net", ENGINE, f"{name} net", _PROVIDER, RankKind.VARIATION, code, provided=True
            )
        )
        out.append(
            SeriesSpec(f"{prefix}_positive", ENGINE, f"{name} positif (somme)", _PROVIDER, provided=True)
        )
        out.append(
            SeriesSpec(f"{prefix}_negative", ENGINE, f"{name} négatif (somme)", _PROVIDER, provided=True)
        )
        for key, _, label in _SIDES:
            out.append(
                SeriesSpec(
                    f"{prefix}_spot_{_GAP[key]}",
                    ENGINE,
                    f"écart spot - strike de la {label} du {name}",
                    UNDERLYING,
                )
            )
    return tuple(out)


SERIES: Final[tuple[SeriesSpec, ...]] = (
    *_greek_series(),
    SeriesSpec(
        "iv_call_atm", ENGINE, "IV des calls au strike le plus proche du spot", _PROVIDER, RankKind.VARIATION,
        "IV_CALL_ATM", provided=True,
    ),
    SeriesSpec(
        "iv_put_atm", ENGINE, "IV des puts au strike le plus proche du spot", _PROVIDER, RankKind.VARIATION,
        "IV_PUT_ATM", provided=True,
    ),
    SeriesSpec(
        "iv_put_call_atm", ENGINE, "écart IV puts - calls au strike le plus proche du spot", _PROVIDER,
        RankKind.VARIATION, "IV_ECART_ATM",
    ),
    SeriesSpec("iv_strikes", ENGINE, "strikes avec IV des calls et des puts", Unit.COUNT.value),
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class AtmIv:
    """IV at the strike nearest to the spot: (strike, IV) for the calls and for the puts where each is
    given, (strike, call IV, put IV) where both are given, and how many strikes give both."""

    call: tuple[float, float] | None
    put: tuple[float, float] | None
    both: tuple[float, float, float] | None
    count: int


def nearest_iv(block: GreekExposure, spot: float) -> AtmIv:
    """Ties: lower strike first. A sentinel 0 is already UNAVAILABLE (normaliser)."""
    calls: list[tuple[float, float]] = []
    puts: list[tuple[float, float]] = []
    both: list[tuple[float, float, float]] = []
    for strike in block.strikes:
        call, _ = number(strike.metrics, "call_iv")
        put, _ = number(strike.metrics, "put_iv")
        if call is not None:
            calls.append((strike.strike, call))
        if put is not None:
            puts.append((strike.strike, put))
        if call is not None and put is not None:
            both.append((strike.strike, call, put))

    def distance(item: tuple[float, ...]) -> tuple[float, float]:
        return abs(item[0] - spot), item[0]

    return AtmIv(
        call=min(calls, key=distance) if calls else None,
        put=min(puts, key=distance) if puts else None,
        both=min(both, key=distance) if both else None,
        count=len(both),
    )


def event_kinds() -> dict[str, frozenset[str]]:
    """Every kind of event of 4.3 snapshot by snapshot, with the sens it can carry (empty: none)."""
    ways = frozenset({Sens.HAUSSE.value, Sens.BAISSE.value})
    out: dict[str, frozenset[str]] = {}
    for _, code, _ in GREEKS:
        for new in _SIGN_CODE.values():
            out[f"{OptionsFamily.SIGNE.value}_{code}_{new}"] = frozenset()
        for _, side_code, _ in _SIDES:
            out[f"{OptionsFamily.EXTREME_DEPLACE.value}_{code}_{side_code}"] = ways
    return out


class GreeksIntelligence:
    """Spec 4.3 for one channel. Feed it the usable snapshots in receipt order, close each minute."""

    engine = ENGINE
    series = SERIES

    def __init__(
        self, settings: OptionsSettings, ids: EventIds, clock: Callable[[int], str], max_age_ns: int
    ) -> None:
        self.settings = settings
        self.ids = ids
        self.clock = clock
        self.max_age_ns = max_age_ns
        needed = settings.confirm_snapshots
        self._signs = {block: Confirmed[int](needed) for block, _, _ in GREEKS}
        self._extremes = {
            (block, key): Confirmed[float](needed) for block, _, _ in GREEKS for key, _, _ in _SIDES
        }
        self._source: dict[str, int] = {}
        self.cadence: dict[str, list[float]] = {block: [] for block, _, _ in GREEKS}
        """Seconds between successive source times of each block, this day."""
        self.ages: dict[str, list[float]] = {block: [] for block, _, _ in GREEKS}
        """Age of each block at receipt, in seconds, this day."""
        self._details: dict[str, Any] = {}

    def open_day(self, reference: Reference) -> None:
        del reference
        self.gap()
        self.cadence = {block: [] for block, _, _ in GREEKS}
        self.ages = {block: [] for block, _, _ in GREEKS}

    def gap(self) -> None:
        for sign_state in self._signs.values():
            sign_state.reset()
        for extreme in self._extremes.values():
            extreme.reset()
        self._source = {}

    def _block(self, s: SnapshotInput, block: str) -> tuple[GreekExposure | None, str | None]:
        """The block if it is there and not older than the maximum age, else why not."""
        greek = s.snapshot.greeks.get(block)
        if greek is None:
            return None, f"bloc {block} absent (Greeks : SPX et SPY seulement ; vides avant l'ouverture)"
        if greek.ts_source_ns is None:
            return None, f"bloc {block} sans heure source"
        age = s.at_ns - greek.ts_source_ns
        if age > self.max_age_ns:
            limit = self.max_age_ns / 1e9
            return None, f"bloc {block} vieux de {age / 1e9:.0f} s à la réception (limite {limit:g} s)"
        return greek, None

    # ------------------------------------------------------------------ snapshots
    def on_snapshot(self, s: SnapshotInput) -> list[OptionsEvent]:
        events: list[OptionsEvent] = []
        for block, code, _ in GREEKS:
            greek = s.snapshot.greeks.get(block)
            if greek is not None and greek.ts_source_ns is not None:
                self.ages[block].append((s.at_ns - greek.ts_source_ns) / 1e9)
                before = self._source.get(block)
                if before is not None and greek.ts_source_ns > before:
                    self.cadence[block].append((greek.ts_source_ns - before) / 1e9)
                if before is None or greek.ts_source_ns > before:
                    self._source[block] = greek.ts_source_ns
            fresh, _ = self._block(s, block)
            net = number(fresh.summary, "net")[0] if fresh is not None else None
            changed = self._sign(s, block, code, fresh, net)
            if changed is not None:
                events.append(changed)
            for key, side_code, label in _SIDES:
                strike = number(fresh.summary, f"{key}.strike")[0] if fresh is not None else None
                moved = self._extreme(s, block, code, key, side_code, label, fresh, strike)
                if moved is not None:
                    events.append(moved)
        return events

    def _sign(
        self, s: SnapshotInput, block: str, code: str, greek: GreekExposure | None, net: float | None
    ) -> OptionsEvent | None:
        confirmed = self._signs[block]
        change = confirmed.update(sign(net), s.at_ns)
        if change is None:
            if confirmed.value is not None and sign(net) == confirmed.value:
                confirmed.before = (net,)  # the last response with the confirmed sign
            return None
        assert net is not None  # noqa: S101 - a sign needs a value
        assert greek is not None  # noqa: S101 - and its block
        old, new = change
        before = confirmed.before[0] if confirmed.before else None
        confirmed.before = (net,)
        text = (
            f"le {_FR[block]} net passe de {_SIGN_FR[old]} à {_SIGN_FR[new]} ({magnitude(net)}"
            + (f", avant {magnitude(before)}" if before is not None else "")
            + f" ; confirmé sur {self.settings.confirm_snapshots} réponse(s)). Convention de signe du "
            "fournisseur non divulguée : aucune direction de marché n'en est déduite"
        )
        facts: list[MetricValue] = [
            provider_fact(
                f"{block}.summary.net", net, Unit.PROVIDER_DEFINED, s.at_ns, greek.ts_source_ns, s.ref
            )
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

    def _extreme(
        self,
        s: SnapshotInput,
        block: str,
        code: str,
        key: str,
        side_code: str,
        label: str,
        greek: GreekExposure | None,
        strike: float | None,
    ) -> OptionsEvent | None:
        change = self._extremes[(block, key)].update(strike, s.at_ns)
        if change is None:
            return None
        assert greek is not None  # noqa: S101 - a strike comes from a block
        old, new = change
        value, _ = number(greek.summary, f"{key}.value")
        spot, _ = number(s.snapshot.metrics, "underlying.spot")
        where = "" if spot is None else f" ; spot {level_text(spot)}"
        text = (
            f"la {label} du profil {_FR[block]} passe du strike {level_text(old)} au strike {level_text(new)}"
            + ("" if value is None else f" ({magnitude(value)})")
            + f", confirmé sur {self.settings.confirm_snapshots} réponse(s){where}"
        )
        facts: list[MetricValue] = [
            provider_fact(
                f"{block}.summary.{key}.strike", new, s.underlying, s.at_ns, greek.ts_source_ns, s.ref
            ),
            computed_fact("strike_avant", old, s.underlying, s.at_ns, (s.ref,)),
        ]
        if value is not None:
            facts.append(
                provider_fact(
                    f"{block}.summary.{key}.value",
                    value,
                    Unit.PROVIDER_DEFINED,
                    s.at_ns,
                    greek.ts_source_ns,
                    s.ref,
                )
            )
        if spot is not None:
            facts.append(computed_fact("ecart_strike_spot", new - spot, s.underlying, s.at_ns, (s.ref,)))
        return make_event(
            self.ids,
            engine=ENGINE,
            family=OptionsFamily.EXTREME_DEPLACE,
            code=f"{code}_{side_code}",
            at_ns=s.at_ns,
            text=text,
            facts=tuple(facts),
            parameters={"confirm_snapshots": self.settings.confirm_snapshots},
            raw_refs=(s.ref,),
            sens=way(new - old),
        )

    # ------------------------------------------------------------------ minutes
    def minute(self, minute: int, fresh: SnapshotInput | None, stale: str) -> dict[str, Reading]:
        del minute
        if fresh is None:
            self._details = {}
            return {spec.name: Reading(None, stale) for spec in SERIES}
        readings: dict[str, Reading] = {}
        details: dict[str, Any] = {}
        iv_block: GreekExposure | None = None
        iv_why = "aucun bloc Greek utilisable"
        for block, _, prefix in GREEKS:
            greek, why = self._block(fresh, block)
            if greek is None:
                for part in ("net", "positive", "negative", *(f"spot_{_GAP[key]}" for key, _, _ in _SIDES)):
                    readings[f"{prefix}_{part}"] = Reading(None, why)
                iv_why = why or iv_why
                details[block] = {"raison": why}
                continue
            for part in ("net", "positive", "negative"):
                value, value_why = number(greek.summary, part)
                readings[f"{prefix}_{part}"] = (
                    Reading(value, None, fresh.ref) if value is not None else Reading(None, value_why)
                )
            spot_now, spot_now_why = number(fresh.snapshot.metrics, "underlying.spot")
            for key, _, _ in _SIDES:
                strike, strike_why = number(greek.summary, f"{key}.strike")
                readings[f"{prefix}_spot_{_GAP[key]}"] = (
                    Reading(spot_now - strike, None, fresh.ref)
                    if spot_now is not None and strike is not None
                    else Reading(None, spot_now_why or strike_why)
                )
            details[block] = {
                "age_s": None
                if greek.ts_source_ns is None
                else round((fresh.at_ns - greek.ts_source_ns) / 1e9, 3),
                "heure_source_utc": None if greek.ts_source_ns is None else format_ns_iso(greek.ts_source_ns),
                "extremes": {
                    key: [number(greek.summary, f"{key}.strike")[0], number(greek.summary, f"{key}.value")[0]]
                    for key, _, _ in _SIDES
                },
            }
            if iv_block is None and any(
                number(st.metrics, "call_iv")[0] is not None or number(st.metrics, "put_iv")[0] is not None
                for st in greek.strikes
            ):
                iv_block = greek
        spot, spot_why = number(fresh.snapshot.metrics, "underlying.spot")
        if iv_block is None or spot is None:
            why = spot_why if spot is None else f"aucune IV donnée ({iv_why})"
            for name in ("iv_call_atm", "iv_put_atm", "iv_put_call_atm", "iv_strikes"):
                readings[name] = Reading(None, why)
        else:
            atm = nearest_iv(iv_block, spot)
            readings["iv_call_atm"] = (
                Reading(atm.call[1], None, fresh.ref) if atm.call else Reading(None, "aucune IV des calls")
            )
            readings["iv_put_atm"] = (
                Reading(atm.put[1], None, fresh.ref) if atm.put else Reading(None, "aucune IV des puts")
            )
            readings["iv_put_call_atm"] = (
                Reading(atm.both[2] - atm.both[1], None, fresh.ref)
                if atm.both
                else Reading(None, "aucun strike avec les deux IV")
            )
            readings["iv_strikes"] = Reading(float(atm.count), None, fresh.ref)
            details["iv"] = {
                "bloc": iv_block.greek,
                "strike_call": atm.call[0] if atm.call else None,
                "strike_put": atm.put[0] if atm.put else None,
                "strike_deux": atm.both[0] if atm.both else None,
            }
        self._details = details
        return readings

    def details(self) -> dict[str, Any]:
        return self._details
