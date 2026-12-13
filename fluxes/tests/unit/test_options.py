"""Options engines v1: spec 4.1 Options Intelligence, 4.2 Gamma Dynamics, 4.3 Greeks Intelligence.

Every FederGEX response here is SYNTHETIC_TEST (tests/federgex_synthetic.py): the field NAMES of real
responses with fictitious values. Nothing here represents, imitates or replaces real FederGEX data, and no
expected value comes from a real session.
"""

from __future__ import annotations

import json
import shutil
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest

from federgex_synthetic import MS, NS, body, payload, pulse, record
from fluxes import cli
from fluxes.config.loader import load_config
from fluxes.config.models import OptionsSettings
from fluxes.contracts.events import NOT_VALIDATED, Sens
from fluxes.contracts.options import OptionsExposureSnapshot
from fluxes.core.enums import DataMode, Provenance, QualityStatus
from fluxes.core.errors import ContractViolationError
from fluxes.core.ids import IdSequence
from fluxes.core.time import datetime_to_ns
from fluxes.core.units import Unit
from fluxes.gamma.engine import (
    build_net,
    concentration,
    count_increments,
    near_level,
    new_pulses,
    profile_distance,
)
from fluxes.greeks.engine import AtmIv, GreeksIntelligence, nearest_iv
from fluxes.normalization.federgex import build_snapshot, parse_snapshot
from fluxes.normalization.federgex_mapping import FederGexMapping, load_mapping
from fluxes.normalization.federgex_monitor import ChannelMonitor, settings_from_hhmm
from fluxes.options.engine import (
    ChannelOptions,
    OptionsEngine,
    OptionsState,
    OptionsStep,
    absent_context,
    cadence_stats,
    context_dimensions,
    event_kinds,
)
from fluxes.options.events import EventIds, OptionsEvent
from fluxes.options.inputs import Confirmed, SnapshotInput, side, sign
from fluxes.options.render import (
    clock_label,
    event_line,
    event_lines,
    event_to_dict,
    profile_line,
    state_to_dict,
    summary_lines,
)
from fluxes.options.series import (
    NOT_SIGNIFICANT,
    SIGNIFICANT,
    UNDETERMINED,
    UNUSUALLY_HIGH,
    UNUSUALLY_LOW,
    USUAL,
    OptionsDayProfile,
    RankKind,
    Reading,
    Reference,
    SeriesSpec,
    horizon_name,
    percentile,
    rank_change,
    rank_level,
)
from fluxes.options.store import load_profiles, profile_path, profiles_dir, save_profile
from fluxes.storage.compression import zstd_available
from fluxes.storage.raw_archive import RawArchiveWriter, RawRecord

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
MAPPING_REL = Path("config/mappings/federgex_snapshot_v1.yaml")
ZONE = "America/New_York"
MONITOR = settings_from_hhmm(30.0, 30.0, ZONE, "09:30", "16:00")
OPEN = datetime_to_ns(datetime(2026, 12, 3, 14, 30, tzinfo=UTC))  # Thursday 09:30 New York (UTC-5)
DAY = date(2026, 12, 3)
PREVIOUS = (date(2026, 11, 27), date(2026, 11, 30), date(2026, 12, 1), date(2026, 12, 2))
LABEL = clock_label(ZONE)
CODEC = "zstd" if zstd_available() else "gzip"


def at(minute: int, second: int = 0) -> int:
    """Receipt time ``minute`` min and ``second`` s after the open of 2026-12-03 (09:30 New York)."""
    return OPEN + minute * 60 * NS + second * NS


def response(at_ns: int, *, channel: str = "SPX", spot: float = 6000.0, **fields: Any) -> dict[str, Any]:
    """A SYNTHETIC_TEST response received at ``at_ns`` (provider time 0.4 s earlier, Greeks 1.4 s
    earlier), ``fields`` replacing top-level values."""
    data = payload(channel, ts_ms=at_ns // MS - 400, spot=spot)
    data.update(fields)
    return data


def snapshot(mapping: FederGexMapping, data: dict[str, Any], at_ns: int = OPEN) -> OptionsExposureSnapshot:
    parsed = parse_snapshot(body(data), data["ticker"], mapping)
    assert parsed.data is not None, parsed.error
    snap, _ = build_snapshot(
        parsed,
        mapping,
        quality=QualityStatus.OK,
        event_id="fgxo-test-0000000001",
        data_mode=DataMode.SYNTHETIC_TEST,
        ts_recv_ns=at_ns,
        ts_recv_mono_ns=at_ns,
    )
    return snap


def profile(
    day: date,
    series: dict[str, Any] | None = None,
    pulses: dict[str, Any] | None = None,
    *,
    channel: str = "SPX",
    minutes: int = 390,
) -> OptionsDayProfile:
    return OptionsDayProfile(channel, day, minutes, series or {}, pulses or {})


def every_minute(value: Any) -> tuple[tuple[int, float], ...]:
    """(minute, value) for each minute of the regular session; ``value`` may depend on the minute."""
    return tuple((m, float(value(m) if callable(value) else value)) for m in range(390))


class Feed:
    """The monitor and the options engines of one channel, fed with SYNTHETIC_TEST responses."""

    def __init__(
        self,
        mapping: FederGexMapping,
        settings: OptionsSettings,
        *,
        channel: str = "SPX",
        history: tuple[OptionsDayProfile, ...] | list[OptionsDayProfile] = (),
    ) -> None:
        self.channel = channel
        self.monitor = ChannelMonitor(
            channel, mapping, MONITOR, ids=IdSequence("fgxo", "test"), data_mode=DataMode.SYNTHETIC_TEST
        )
        self.engine = ChannelOptions(
            channel,
            settings,
            MONITOR,
            mapping.underlying_unit(channel) or Unit.UNKNOWN,
            clock=LABEL,
            history=history,
        )
        self.vocabulary = event_kinds(settings)
        self.sent = 0

    def send(self, at_ns: int, data: dict[str, Any] | None = None, **fields: Any) -> OptionsStep:
        """The response received at ``at_ns``, archived as ``ref-<n>``."""
        if data is None:
            data = response(at_ns, channel=self.channel, **fields)
        self.sent += 1
        obs = self.monitor.observe(
            body(data), ts_recv_ns=at_ns, ts_recv_mono_ns=at_ns, raw_ref=f"ref-{self.sent}"
        )
        step = self.engine.on_observation(obs)
        for event in step.events:  # what a confluence may name (confluences_v2): every event given is in it
            allowed = self.vocabulary[event.engine].get(event.kind)
            assert allowed is not None, f"{event.engine} {event.kind} absent de event_kinds"
            assert (event.sens.value in allowed) if event.sens else not allowed, (event.kind, event.sens)
        return step


@pytest.fixture(scope="module")
def mapping() -> FederGexMapping:
    return load_mapping(ROOT / MAPPING_REL)


@pytest.fixture(scope="module")
def settings() -> OptionsSettings:
    return load_config(ROOT, environ={}).options


# ================================================================================ shared rules
def test_percentile_counts_half_of_the_ties() -> None:
    assert percentile([1.0, 2.0, 2.0, 3.0], 2.0) == 0.5
    assert percentile([1.0, 2.0, 3.0], 0.0) == 0.0
    assert percentile([1.0, 2.0, 3.0], 4.0) == 1.0
    assert percentile([5.0] * 4, 5.0) == 0.5


def test_a_reading_has_a_value_or_the_reason_it_has_none() -> None:
    assert Reading(0.0, None, "ref-1").value == 0.0
    assert Reading(None, "périmée").reason == "périmée"
    for value, reason in ((None, None), (1.0, "les deux")):
        with pytest.raises(ContractViolationError):
            Reading(value, reason)
    assert (horizon_name(5), horizon_name(None)) == ("5min", "seance")


def test_the_reference_reads_the_same_minutes_of_the_previous_sessions_only() -> None:
    values = {"gex_vol_net": tuple((m, float(m)) for m in range(10, 21))}
    reference = Reference(
        [
            profile(date(2026, 12, 1), values, {"flow": ((15, 0.3), (16, 0.1), (100, 9.0))}),
            profile(date(2026, 12, 2), values, {"flow": ((14, 0.2),)}),
            profile(date(2026, 12, 2), values, minutes=210),  # a shorter session is never compared
        ],
        390,
        2,
    )
    assert reference.sessions == 2
    # minutes 13 to 17: the changes over 5 min need the values of minutes 8 to 12 (known from 10)
    assert reference.changes("gex_vol_net", 15, 5) == ([5.0] * 6, 2)
    assert reference.changes("gex_vol_net", 15, None) == ([], 0)  # minute 0 unknown
    assert reference.changes("gex_vol_net", 1, 5) == ([], 0)  # before the open
    assert reference.changes("absente", 15, 5) == ([], 0)
    assert reference.levels("gex_vol_net", 15) == ([13.0, 14.0, 15.0, 16.0, 17.0] * 2, 2)
    assert reference.levels("gex_vol_net", 25) == ([], 0)
    assert reference.pulse_amounts("flow", 15) == ([0.1, 0.2, 0.3], 2)
    assert reference.pulse_amounts("build", 15) == ([], 0)


def test_changes_and_levels_are_ranked_among_their_reference_without_absolute_threshold(
    settings: OptionsSettings,
) -> None:
    values = {"gex_vol_net": every_minute(lambda m: 1e9 + 1e6 * m)}
    reference = Reference([profile(d, values) for d in PREVIOUS[1:]], 390, 15)
    spec = SeriesSpec(
        "gex_vol_net", "options", "GEX volume net", Unit.PROVIDER_DEFINED.value, RankKind.VARIATION, "GEX_VOL"
    )
    q = settings.quantiles
    # 3 sessions x 31 minutes: fewer than 100 values, nothing is classified
    rank = rank_change(reference, spec, 100, 5, 6e6, None, q, 100, 95)
    assert (rank.label, rank.value, rank.rank, rank.reference_values, rank.reference_sessions) == (
        UNDETERMINED,
        6e6,
        None,
        93,
        3,
    )
    assert rank.reason == (
        "référence insuffisante : 93 valeur(s) de 3 séance(s) précédente(s) aux mêmes heures (minimum 100)"
    )
    unknown = rank_change(reference, spec, 100, 5, None, "valeur inconnue", q, 100, None)
    assert (unknown.label, unknown.reason) == (UNDETERMINED, "valeur inconnue")
    # every reference change is 5e6: as large is not significant, larger is, whatever its sign
    assert rank_change(reference, spec, 100, 5, 5e6, None, q, 50, 95).label == NOT_SIGNIFICANT
    larger = rank_change(reference, spec, 100, 5, -6e6, None, q, 50, 95)
    assert (larger.label, larger.value, larger.rank, larger.base_minute) == (SIGNIFICANT, -6e6, 1.0, 95)
    assert rank_level(reference, spec, 100, 1e9 + 2e8, None, q, 50).label == UNUSUALLY_HIGH
    assert rank_level(reference, spec, 100, 1e9, None, q, 50).label == UNUSUALLY_LOW
    middle = rank_level(reference, spec, 100, 1e9 + 1e8, None, q, 50)
    assert (middle.label, middle.rank) == (USUAL, 0.5)
    assert rank_level(reference, spec, 100, 1e9, None, q, 100).label == UNDETERMINED


def test_a_day_profile_round_trips_and_refuses_what_is_not_one() -> None:
    day = OptionsDayProfile(
        "SPX",
        DAY,
        390,
        {"spot": ((0, 6000.0), (1, 6001.5))},
        {"flow": ((0, 0.5),)},
        {"gamma": {"n": 2.0, "mediane_s": 5.0, "p90_s": 5.0}},
    )
    data = json.loads(json.dumps(day.to_dict()))
    assert OptionsDayProfile.from_dict(data) == day
    assert day.values == 3
    assert day.column("spot")[:3] == [6000.0, 6001.5, None]
    for bad in (
        {**data, "formule": "autre"},
        {**data, "minutes_seance": 0},
        {**data, "series": {"spot": [[0, True]]}},
    ):
        with pytest.raises(ContractViolationError):
            OptionsDayProfile.from_dict(bad)


def test_profiles_are_kept_per_channel_and_day_and_a_fuller_one_is_never_replaced(tmp_path: Path) -> None:
    folder = profiles_dir(tmp_path, DataMode.LIVE)
    assert (
        folder == profiles_dir(tmp_path, DataMode.REPLAY) != profiles_dir(tmp_path, DataMode.SYNTHETIC_TEST)
    )
    full = profile(DAY, {"spot": tuple((m, 6000.0) for m in range(10))})
    partial = profile(DAY, {"spot": ((0, 6000.0),)})
    assert save_profile(folder, full) == (
        f"profil options SPX 2026-12-03 enregistré (10 valeurs, 10 minute(s) avec une valeur) : "
        f"{profile_path(folder, 'SPX', DAY)}"
    )
    assert save_profile(folder, partial) == (
        "profil options SPX 2026-12-03 conservé : celui déjà enregistré a plus de valeurs connues "
        "(10 contre 1)"
    )
    assert load_profiles(folder, "SPX") == ([full], [])
    assert load_profiles(folder, "SPY") == ([], [])
    assert load_profiles(tmp_path / "absent", "SPX") == ([], [])
    # unreadable, or the content of another day under this name: skipped, with the reason
    (folder / "SPX_2026-12-04.json").write_text("{", encoding="utf-8")
    shutil.copy(profile_path(folder, "SPX", DAY), folder / "SPX_2026-12-02.json")
    profiles, problems = load_profiles(folder, "SPX")
    assert profiles == [full]
    assert problems[0] == "SPX_2026-12-02.json : contenu d'un autre canal ou d'une autre journée"
    assert problems[1].startswith("SPX_2026-12-04.json : JSONDecodeError")


def test_a_change_is_announced_only_once_the_new_state_held() -> None:
    state = Confirmed[int](3)
    assert state.update(1, 1) is None and state.value == 1  # the first known state is never a change
    assert state.update(-1, 2) is None and state.update(-1, 3) is None
    assert state.update(None, 4) is None  # an unknown state breaks the run
    assert [state.update(-1, t) for t in (5, 6, 7)] == [None, None, (1, -1)]
    assert (state.value, state.first_at_ns) == (-1, 5)
    assert state.update(-1, 8) is None
    state.reset()
    cleared: tuple[object, ...] = (state.value, state.count, state.first_at_ns, state.before)
    assert cleared == (None, 0, None, ())
    assert (side(1.0, 1.0), side(2.0, 1.0), side(None, 1.0)) == (None, 1, None)
    assert (sign(0.0), sign(-2.0), sign(None)) == (None, -1, None)


# =================================================================================== measures
def test_concentration_nearest_strikes_and_profile_distance() -> None:
    values = {6000.0: 1.0, 6005.0: 3.0, 5995.0: -2.0}
    share, top, why = concentration(values, 2)
    assert (share, why) == (5 / 6, None)
    assert top == [(6005.0, 3.0, 0.5), (5995.0, -2.0, 2 / 6)]
    assert concentration({}, 3) == (None, [], "aucun strike avec une valeur")
    assert concentration({6000.0: 0.0}, 3) == (None, [], "valeur nulle sur tous les strikes")
    assert concentration({6005.0: 1.0, 5995.0: -1.0}, 1)[1] == [(5995.0, -1.0, 0.5)]  # tie: lower strike
    assert near_level(values, 6001.0, 2) == (4.0, [6000.0, 6005.0])
    assert near_level({5995.0: 1.0, 6005.0: 2.0}, 6000.0, 1) == (1.0, [5995.0])  # tie: lower strike
    # the two exposures are compared as normalised profiles, never in their raw scales
    same, why = profile_distance(values, {k: 10 * v for k, v in values.items()})
    assert same is not None and why is None
    assert same == pytest.approx(0.0)
    assert profile_distance({6000.0: 1.0}, {6005.0: -4.0}) == (1.0, None)
    assert profile_distance({}, values) == (None, "profil absent")
    assert profile_distance({6000.0: 0.0}, values) == (None, "profil nul sur tous les strikes")


def test_new_pulses_are_the_levels_whose_last_pulse_time_advanced(mapping: FederGexMapping) -> None:
    t0 = at(30)
    ts0 = t0 // MS - 400
    first, later = response(t0), response(t0 + 5 * NS)
    first["flow"].append(pulse(6020.0, last_ms=ts0 - 5_000))
    later["flow"] += [
        pulse(6010.0, last_ms=ts0 + 1_000),  # absent before, after the previous provider time: new
        pulse(6015.0, last_ms=ts0 - 10_000),  # absent before, older than the previous response: not new
        pulse(6020.0, last_ms=ts0 - 5_000),  # same last pulse time: not new
        pulse(6025.0, last_ms=ts0 + 2_000),  # new, without amount
    ]
    later["flow"][2]["lastPulseAmt"] = 1.25
    del later["flow"][5]["lastPulseAmt"]
    later["flow"][0].update(addCount=5, removeCount=2)  # 3 -> 5 Add, 1 -> 2 Remove
    later["flow"][4]["addCount"] = 2  # went down: a reset, not used
    before, now = snapshot(mapping, first, t0), snapshot(mapping, later, t0 + 5 * NS)
    pulses, unpriced = new_pulses("flow", before, now)
    assert [(p.strike, p.amount, p.is_add) for p in pulses] == [(6000.0, 0.5, True), (6010.0, 1.25, True)]
    assert pulses[0].time_ns == (ts0 + 3_000) * MS
    assert unpriced == 1  # the level at price 0 and the sentinel time 0 are never pulses
    assert [(p.strike, p.is_add) for p in new_pulses("build", before, now)[0]] == [(6005.0, False)]
    assert count_increments("flow", before, now) == (2, 1, 1)
    assert count_increments("build", before, now) == (0, 0, 0)
    assert build_net(now.build) == (1.0, None)
    assert build_net(None) == (None, "Build absent")


def test_the_iv_nearest_to_the_spot_skips_the_sentinels(mapping: FederGexMapping) -> None:
    data = response(at(30))
    # sentinel 0: no call IV at 6005, no put IV at 5995 (UNAVAILABLE, never a 0 % volatility)
    assert nearest_iv(snapshot(mapping, data).greeks["delta"], 6000.0) == AtmIv(
        call=(5995.0, 0.21), put=(6005.0, 0.18), both=None, count=0
    )
    for block in data["state"].values():
        block["strikes"] += [
            {"strike": 6010.0, "value": 1.0, "callIv": 0.2, "putIv": 0.25, "priors": [1.0, 2.0, 3.0]},
            {"strike": 5990.0, "value": 1.0, "callIv": 0.22, "putIv": 0.24, "priors": [1.0, 2.0, 3.0]},
        ]
    atm = nearest_iv(snapshot(mapping, data).greeks["delta"], 6000.0)
    assert (atm.both, atm.count, atm.call) == ((5990.0, 0.22, 0.24), 2, (5995.0, 0.21))  # tie: lower


def test_a_greek_block_older_than_the_maximum_age_gives_no_value(
    mapping: FederGexMapping, settings: OptionsSettings
) -> None:
    t = at(30)
    data = response(t)
    data["state"]["delta"]["sourceTimestamp"] = t // MS - 12_000
    s = SnapshotInput("SPX", snapshot(mapping, data, t), t, "ref-1", 30, None, Unit.INDEX_POINTS)
    greeks = GreeksIntelligence(settings, EventIds("SPX"), LABEL, max_age_ns=10 * NS)
    assert greeks.on_snapshot(s) == []
    readings = greeks.minute(30, s, "")
    assert readings["dex_net"] == Reading(None, "bloc delta vieux de 12 s à la réception (limite 10 s)")
    assert readings["vanna_net"] == Reading(6.0, None, "ref-1")
    assert readings["vanna_spot_max_pos_gap"] == Reading(-5.0, None, "ref-1")  # spot - strike
    assert (readings["iv_call_atm"].value, readings["iv_put_atm"].value) == (0.21, 0.18)
    assert readings["iv_put_call_atm"] == Reading(None, "aucun strike avec les deux IV")
    assert greeks.details()["iv"]["bloc"] == "vanna"
    assert (greeks.ages["delta"], greeks.ages["vanna"]) == ([12.0], [1.4])
    absent = SnapshotInput(
        "SPX", snapshot(mapping, payload(greeks=False), t), t, "ref-2", 30, None, Unit.INDEX_POINTS
    )
    assert greeks.minute(30, absent, "")["charm_net"] == Reading(
        None, "bloc charm absent (Greeks : SPX et SPY seulement ; vides avant l'ouverture)"
    )


# ============================================================================ snapshot events
def test_a_crossing_of_the_zero_gamma_is_announced_once_confirmed(
    mapping: FederGexMapping, settings: OptionsSettings
) -> None:
    feed = Feed(mapping, settings)
    assert feed.send(at(0, 10)).events == ()  # the first state is never a change
    steps = [feed.send(at(0, 15 + 5 * i), zeroGamma=6015.0) for i in range(3)]
    assert [len(step.events) for step in steps] == [0, 0, 1]
    event = steps[2].events[0]
    assert (event.engine, event.kind, event.sens, event.at_ns) == (
        "options",
        "CROISEMENT_ZERO_GAMMA",
        Sens.BAISSE,
        at(0, 25),
    )
    assert event.text == (
        "le spot (6000.00) passe au-dessous du zéro gamma (6015.00), confirmé sur 3 réponse(s) depuis "
        "09:30:15 EST ; depuis la dernière réponse au-dessus : zéro gamma 5985.00 -> 6015.00"
    )
    assert [(f.name, f.value, f.provenance) for f in event.facts] == [
        ("spot", 6000.0, Provenance.SOURCE_PROVIDED),
        ("gamma.zero_gamma", 6015.0, Provenance.SOURCE_PROVIDED),
        ("ecart_spot_niveau", -15.0, Provenance.INTERNALLY_CALCULATED),
        ("spot_avant", 6000.0, Provenance.INTERNALLY_CALCULATED),
        ("niveau_avant", 5985.0, Provenance.INTERNALLY_CALCULATED),
    ]
    assert {f.unit for f in event.facts} == {Unit.INDEX_POINTS}
    assert (event.raw_refs, event.validation, event.from_minute) == (("ref-4",), NOT_VALIDATED, False)
    assert event.event_id == "SPX-20261203T143025Z-CROISEMENT_ZERO_GAMMA-1"
    assert event_line(event, LABEL) == (
        "  -> 09:30:25 EST SPX OPTIONS [fait observé ; NON VALIDÉ STATISTIQUEMENT] : " + event.text
    )
    row = json.loads(json.dumps(event_to_dict(event, LABEL, {"donnees": "test"})))
    assert (row["moteur"], row["chapitre"], row["genre"], row["sens"], row["references_brutes"]) == (
        "options",
        "4.1",
        "CROISEMENT_ZERO_GAMMA",
        "BAISSE",
        ["ref-4"],
    )
    assert feed.engine.totals.events == {("options", "CROISEMENT_ZERO_GAMMA"): 1}


def test_a_major_level_that_moved_and_a_net_gex_that_changed_sign(
    mapping: FederGexMapping, settings: OptionsSettings
) -> None:
    feed = Feed(mapping, settings)
    feed.send(at(0, 10))
    events = [
        e for i in range(3) for e in feed.send(at(0, 15 + 5 * i), majorPosVol=6035.0, netGexVol=-2.0e8).events
    ]
    assert [e.kind for e in events] == ["NIVEAU_DEPLACE_MAJEUR_POSITIF", "SIGNE_GEX_VOL_NEGATIF"]
    moved, changed = events
    assert moved.sens is Sens.HAUSSE
    assert (
        moved.text == "le niveau gamma positif majeur passe de 6025.00 à 6035.00 (confirmé sur 3 réponse(s))"
    )
    assert [(f.name, f.value) for f in moved.facts] == [
        ("gamma.major_positive_vol", 6035.0),
        ("niveau_avant", 6025.0),
        ("deplacement", 10.0),
    ]
    # a sign is a condition, never a direction: no sens
    assert changed.sens is None
    assert changed.text == (
        "le GEX volume net passe de positif à négatif (-200.00 M, avant 1.23 G ; confirmé sur 3 réponse(s)). "
        "Convention de signe du fournisseur non divulguée : aucune direction de marché n'en est déduite"
    )
    assert dict(changed.extra) == {"signe": "négatif", "signe_avant": "positif"}
    assert [(f.name, f.unit) for f in changed.facts] == [
        ("gamma.net_gex_vol", Unit.PROVIDER_DEFINED),
        ("valeur_avant", Unit.PROVIDER_DEFINED),
    ]


def test_greek_sign_changes_and_extremes_that_moved(
    mapping: FederGexMapping, settings: OptionsSettings
) -> None:
    feed = Feed(mapping, settings)
    feed.send(at(0, 10))
    events: list[OptionsEvent] = []
    for i in range(3):
        t = at(0, 15 + 5 * i)
        data = response(t)
        data["state"]["delta"]["summary"]["net"] = -3.0
        data["state"]["vanna"]["summary"]["maxPositive"] = {"strike": 6010.0, "value": 4.0}
        events += feed.send(t, data).events
    assert [(e.engine, e.kind, e.sens) for e in events] == [
        ("greeks", "SIGNE_DEX_NEGATIF", None),
        ("greeks", "EXTREME_DEPLACE_VANNA_POSITIF", Sens.HAUSSE),
    ]
    changed, extreme = events
    assert changed.text.startswith(
        "le DEX net passe de positif à négatif (-3.00, avant 6.00 ; confirmé sur 3"
    )
    assert extreme.text == (
        "la plus forte valeur positive du profil Vanna passe du strike 6005.00 au strike 6010.00 (4.00), "
        "confirmé sur 3 réponse(s) ; spot 6000.00"
    )
    assert [(f.name, f.value) for f in extreme.facts] == [
        ("vanna.summary.max_positive.strike", 6010.0),
        ("strike_avant", 6005.0),
        ("vanna.summary.max_positive.value", 4.0),
        ("ecart_strike_spot", 10.0),
    ]


def test_a_hole_in_the_responses_resets_what_was_being_confirmed(
    mapping: FederGexMapping, settings: OptionsSettings
) -> None:
    feed = Feed(mapping, settings)
    feed.send(at(0, 10))
    feed.send(at(0, 15), zeroGamma=6015.0)
    feed.send(at(0, 20), zeroGamma=6015.0)
    # 31 s without a usable response: what changed during the hole was not observed
    assert feed.send(at(0, 51), zeroGamma=6015.0).events == ()
    assert feed.engine.totals.gaps == 1
    # the state after the hole is the first known one, never a change
    assert all(not feed.send(at(0, 52 + i), zeroGamma=6015.0).events for i in range(3))


def test_out_of_order_and_unusable_responses_are_never_used(
    mapping: FederGexMapping, settings: OptionsSettings
) -> None:
    feed = Feed(mapping, settings)
    feed.send(at(0, 20))
    assert feed.send(at(0, 10)).ignored == "reçue avant une réponse déjà lue (heure du PC reculée ?)"
    assert feed.send(at(0, 25), status="delayed").ignored == "verdict PERIME"
    assert feed.engine.totals.usable == 1
    assert dict(feed.engine.totals.ignored) == {
        "reçue avant une réponse déjà lue (heure du PC reculée ?)": 1,
        "verdict PERIME": 1,
    }
    spy = ChannelMonitor("SPY", mapping, MONITOR, ids=IdSequence("o", "t"), data_mode=DataMode.SYNTHETIC_TEST)
    other = spy.observe(body(response(at(0, 30), channel="SPY")), ts_recv_ns=at(0, 30), ts_recv_mono_ns=1)
    with pytest.raises(ContractViolationError):
        feed.engine.on_observation(other)


# ==================================================================================== minutes
def test_each_minute_takes_the_last_usable_response_received_before_its_end(
    mapping: FederGexMapping, settings: OptionsSettings
) -> None:
    feed = Feed(mapping, settings)
    feed.send(at(5, 10))
    feed.send(at(5, 40), spot=6001.0)
    step = feed.send(at(6, 20), spot=6002.0)
    assert [s.minute for s in step.states] == [5]  # the minutes before the first response are never closed
    fifth = step.states[0]
    assert (fifth.fresh, fifth.snapshot_ref, fifth.snapshot_at_ns) == (True, "ref-2", at(5, 40))
    assert (fifth.start_ns, fifth.end_ns) == (at(5), at(6))
    assert fifth.readings["spot"] == Reading(6001.0, None, "ref-2")
    assert fifth.readings["spot_zero_gap"] == Reading(15.0, None, "ref-2")
    assert dict(fifth.context) == {
        "options_fraicheur": "OK",
        "options_spot_zero_gamma": "AU_DESSUS",
        "options_niveaux_majeurs": "ENTRE_LES_DEUX",
        "options_gex_vol": "POSITIF",
        "options_gex_oi": "NEGATIF",
        "options_dex": "POSITIF",
        "options_vanna": "POSITIF",
        "options_charm": "POSITIF",
        "options_variation_gex_vol_5min": "INDETERMINE",
    }
    ranks = {(r.series, r.horizon): r for r in fifth.ranks}
    assert ranks[("gex_vol_net", "5min")].reason == "valeur inconnue à la fin de la minute de 09:30"
    assert ranks[("gex_vol_net", "15min")].reason == "moins de 15 min depuis l'ouverture de la séance"
    assert ranks[("strike_move_vol", None)].reason == "minute précédente sans donnée utilisable"
    row = json.loads(json.dumps(state_to_dict(fifth, feed.engine.specs, LABEL)))
    assert (row["type"], row["minute"], row["debut_local"], row["perimee"]) == (
        "etat",
        5,
        "09:35:00 EST",
        None,
    )
    assert row["mesures"]["spot"] == {
        "moteur": "options",
        "valeur": 6001.0,
        "unite": "UNDERLYING",
        "fournie": True,
        "raison": None,
    }
    feed.send(at(6, 50), spot=6003.0)
    later = feed.engine.close_until(at(8))
    assert [s.minute for s in later.states] == [6, 7]
    sixth, seventh = later.states
    assert sixth.readings["spot"] == Reading(6003.0, None, "ref-4")
    # a minute is never computed from a stale response
    assert (
        seventh.stale == "dernière réponse utilisable reçue 70 s avant la fin de la minute (âge maximal 30 s)"
    )
    assert seventh.readings["gex_vol_net"] == Reading(None, seventh.stale)
    assert dict(seventh.context)["options_fraicheur"] == "PERIME"
    assert {value for _, value in seventh.context[1:]} == {UNDETERMINED}
    assert feed.engine.state_at(at(7, 30)) is sixth  # the last minute ended by then
    assert feed.engine.state_at(at(5, 59)) is None  # no minute ended yet
    assert feed.engine.state_at(at(9, 30)) is None  # the last one ended more than 1 min before


def test_a_change_is_significant_against_the_same_minutes_of_the_previous_sessions(
    mapping: FederGexMapping, settings: OptionsSettings
) -> None:
    values = {"gex_vol_net": every_minute(lambda m: 1e9 + 1e6 * m)}
    later_day = profile(date(2026, 12, 4), {"gex_vol_net": every_minute(lambda m: 1e12 * m)})
    feed = Feed(mapping, settings, history=[*(profile(d, values) for d in PREVIOUS), later_day])
    events: list[OptionsEvent] = []
    states: list[OptionsState] = []
    for minute in range(30, 37):
        for second in range(5, 60, 10):
            step = feed.send(at(minute, second), netGexVol=1.5e9 if minute >= 35 else 1.0e9)
            events += step.events
            states += step.states
    step = feed.send(at(37, 5), netGexVol=1.5e9)
    events += step.events
    states += step.states
    # a later session never leaks into the reference: 4 sessions x 31 minutes
    assert feed.engine.totals.history_sessions == 4
    assert [e.kind for e in events] == ["VARIATION_GEX_VOL_5MIN"]  # once, when it became significant
    event = events[0]
    assert (event.engine, event.sens, event.at_ns, event.from_minute) == (
        "options",
        Sens.HAUSSE,
        at(36),
        True,
    )
    assert event.text == (
        "variation significative du GEX volume net sur 5 min : +500.00 M (de 1.00 G à 1.50 G, fin de la "
        "minute de 10:00 à celle de 10:05), rang 1.00 parmi 124 variations de 4 séance(s) précédente(s) "
        "aux mêmes heures"
    )
    assert [(f.name, f.value, f.provenance) for f in event.facts] == [
        ("gex_vol_net", 1.5e9, Provenance.SOURCE_PROVIDED),
        ("gex_vol_net_debut", 1.0e9, Provenance.SOURCE_PROVIDED),
        ("variation", 5e8, Provenance.INTERNALLY_CALCULATED),
        ("rang", 1.0, Provenance.INTERNALLY_CALCULATED),
        ("valeurs_de_reference", 124, Provenance.INTERNALLY_CALCULATED),
        ("seances_de_reference", 4, Provenance.INTERNALLY_CALCULATED),
    ]
    assert event.raw_refs == ("ref-6", "ref-36")
    assert dict(event.extra) == {
        "mesure": "gex_vol_net",
        "horizon": "5min",
        "minute_debut": 30,
        "minute": 35,
        "court": "GEX volume net sur 5 min +500.00 M (rang 1.00)",
    }
    assert dict(event.parameters) == {
        "reference_sessions": 20,
        "reference_minutes": 15,
        "min_values": 100,
        "significant": 0.95,
        "horizon": "5min",
    }
    contexts = {s.minute: dict(s.context)["options_variation_gex_vol_5min"] for s in states}
    assert contexts == {
        30: UNDETERMINED,
        31: UNDETERMINED,
        32: UNDETERMINED,
        33: UNDETERMINED,
        34: UNDETERMINED,
        35: "HAUSSE_SIGNIFICATIVE",
        36: "HAUSSE_SIGNIFICATIVE",
    }
    ranks = {(r.series, r.horizon): r for r in states[-1].ranks}
    assert ranks[("gex_vol_net", "15min")].reason == "valeur inconnue à la fin de la minute de 09:51"
    assert ranks[("gex_oi_net", "5min")].reason == (
        "référence insuffisante : 0 valeur(s) de 0 séance(s) précédente(s) aux mêmes heures (minimum 100)"
    )
    (day,) = feed.engine.finish().closed_days
    assert day.series["gex_vol_net"] == tuple((m, 1.0e9 if m < 35 else 1.5e9) for m in range(30, 37))
    assert feed.engine.history[DAY] is day


def test_an_unusual_level_is_announced_when_it_becomes_unusual(
    mapping: FederGexMapping, settings: OptionsSettings
) -> None:
    history = [profile(d, {"vol_oi_gap": every_minute(0.05)}) for d in PREVIOUS]
    feed = Feed(mapping, settings, history=history)
    events: list[OptionsEvent] = []
    for minute in range(30, 34):
        for second in (5, 25, 45):
            t = at(minute, second)
            data = response(t)
            if minute != 32:  # the gamma by open interest all on one strike: far from the volume profile
                for strike, oi in zip(data["strikes"], (0.0, 0.0, 60.0), strict=True):
                    strike["gammaOi"] = oi
            events += feed.send(t, data).events
    events += feed.send(at(34, 5)).events
    # high at 10:00 (event), still high at 10:01, low at 10:02 (no event on that side), high again at 10:03
    assert [(e.kind, e.at_ns) for e in events] == [
        ("INHABITUEL_ECART_VOL_OI_HAUT", at(31)),
        ("INHABITUEL_ECART_VOL_OI_HAUT", at(34)),
    ]
    event = events[0]
    assert event.text == (
        "écart entre les profils GEX volume et GEX OI inhabituellement haut : 83.3 % à la fin de la minute "
        "de 10:00, rang 1.00 parmi 124 valeurs de 4 séance(s) précédente(s) aux mêmes heures"
    )
    assert event.facts[0].provenance is Provenance.INTERNALLY_CALCULATED  # computed from provider values
    assert event_lines(events[:1], LABEL) == [
        "  -> 10:01:00 EST SPX FIN DE MINUTE [NON VALIDÉ STATISTIQUEMENT] : GAMMA écart entre les profils "
        "GEX volume et GEX OI inhabituellement haut 83.3 % (rang 1.00)"
    ]
    lines = summary_lines(feed.engine)
    assert lines[0].startswith("--- Moteurs options v1 SPX (4.1 Options Intelligence, 4.2 Gamma Dynamics")
    assert "Minutes de séance closes : 4, dont 4 avec une réponse utilisable (100 %)" in lines
    assert "Événements GAMMA (4.2) : INHABITUEL_ECART_VOL_OI_HAUT 2" in lines
    niveaux = next(line for line in lines if line.startswith("Niveaux : "))
    assert "inhabituellement haut 3" in niveaux and "inhabituellement bas 1" in niveaux


def test_a_pulse_of_unusual_amount_is_announced_as_the_provider_classifies_it(
    mapping: FederGexMapping, settings: OptionsSettings
) -> None:
    history = [profile(d, pulses={"flow": every_minute(0.1)}) for d in PREVIOUS]
    feed = Feed(mapping, settings, history=history)
    assert feed.send(at(30, 5)).events == ()  # no previous response: no pulse can be dated
    events = feed.send(at(30, 10)).events
    assert [e.kind for e in events] == ["PULSATION_FLOW_AJOUT"]  # Build: no reference, no event
    event = events[0]
    assert event.text == (
        "impulsion Flow au strike 6000.00 : 0.50 (ajout selon le fournisseur, pas une transaction), rang "
        "1.00 parmi 124 impulsions de 4 séance(s) aux mêmes heures ; strike +0.00 du spot (6000.00)"
    )
    assert event.raw_refs == ("ref-2", "ref-1")
    facts = {f.name: f.value for f in event.facts}
    assert (facts["montant_impulsion"], facts["ajout"], facts["rang"]) == (0.5, True, 1.0)
    assert feed.engine.gamma.pulses_seen == {"flow": [(30, 0.5)], "build": [(30, 0.5)]}


def test_the_session_closes_at_16_00_and_its_day_is_kept_for_the_next_sessions(
    mapping: FederGexMapping, settings: OptionsSettings
) -> None:
    feed = Feed(mapping, settings)
    for i in range(4):
        feed.send(at(389, 5 + 10 * i), spot=6000.0 + i)
    step = feed.engine.close_until(at(390))
    assert [s.minute for s in step.states] == [389]
    (day,) = step.closed_days
    assert (day.channel, day.trading_day, day.minutes, day.series["spot"]) == (
        "SPX",
        DAY,
        390,
        ((389, 6003.0),),
    )
    # the provider values changed every 10 s (the first change cannot be timed); each Greek block too
    assert dict(day.cadence["gamma"]) == {"n": 2.0, "mediane_s": 10.0, "p90_s": 10.0}
    assert dict(day.cadence["delta"]) == {"n": 3.0, "mediane_s": 10.0, "p90_s": 10.0}
    # the Build level moved with the spot and its last pulse is older than the previous response: none new
    assert (day.pulses["flow"], day.pulses["build"]) == (((389, 0.5),) * 3, ())
    assert profile_line(day) == (
        f"Journée 2026-12-03 SPX (options) : 1 minute(s) sur 390 avec une valeur, {day.values} valeurs de "
        "référence ; impulsions Build 0, Flow 3 ; mises à jour : gamma médiane 10 s, 90 % sous 10 s "
        "(2 intervalle(s)) ; DEX médiane 10 s, 90 % sous 10 s (3 intervalle(s)) ; Vanna médiane 10 s, 90 % "
        "sous 10 s (3 intervalle(s)) ; Charm médiane 10 s, 90 % sous 10 s (3 intervalle(s))"
    )
    after = feed.send(at(390, 10))
    assert (after.ignored, after.states, after.closed_days) == ("verdict HORS_SEANCE", (), ())
    assert feed.engine.finish() == OptionsStep()
    assert (feed.engine.totals.days, feed.engine.history[DAY]) == (1, day)
    ages = next(line for line in summary_lines(feed.engine) if line.startswith("Âge des blocs"))
    assert "DEX médiane 1.4 s, 90 % sous 1.4 s (4 mesure(s))" in ages
    assert cadence_stats([]) == {"n": 0.0}
    assert cadence_stats([1.0, 2.0, 3.0, 10.0]) == {"n": 4.0, "mediane_s": 2.5, "p90_s": 10.0}


def test_the_options_engine_gives_the_context_of_its_context_channel(
    mapping: FederGexMapping, settings: OptionsSettings
) -> None:
    def history(channel: str) -> list[OptionsDayProfile]:
        return [profile(date(2026, 12, 2), {"spot": ((0, 1.0),)}, channel=channel)]

    engine = OptionsEngine(settings, MONITOR, mapping.underlying_unit, clock=LABEL, history=history)
    names = context_dimensions(settings)
    assert engine.context_names == names and names[-1] == "options_variation_gex_vol_5min"
    assert engine.context(at(10)) == absent_context(names)
    assert absent_context(names)[:2] == (
        ("options_fraicheur", "ABSENTE"),
        ("options_spot_zero_gamma", UNDETERMINED),
    )
    for channel, spot in (("SPY", 600.0), ("SPX", 6000.0)):
        monitor = ChannelMonitor(
            channel, mapping, MONITOR, ids=IdSequence("o", "t"), data_mode=DataMode.SYNTHETIC_TEST
        )
        data = response(at(10, 40), channel=channel, spot=spot)
        engine.on_observation(monitor.observe(body(data), ts_recv_ns=at(10, 40), ts_recv_mono_ns=1))
    assert (engine.channel("SPY").underlying, engine.channel("SPX").underlying) == (
        Unit.PRICE_USD,
        Unit.INDEX_POINTS,
    )
    assert list(engine.channel("SPY").history) == [date(2026, 12, 2)]
    step = engine.advance(at(11))
    assert [(s.channel, s.minute) for s in step.states] == [("SPX", 10), ("SPY", 10)]
    assert dict(engine.context(at(11, 30)))["options_fraicheur"] == "OK"
    assert engine.context(at(12, 30)) == absent_context(names)  # no minute closed in the last minute
    assert [p.channel for p in engine.finish().closed_days] == ["SPX", "SPY"]


# ======================================================================================== CLI
@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    shutil.copytree(ROOT / "config", tmp_path / "config")
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    monkeypatch.setenv("FLUXES_HOME", str(tmp_path))
    for name in ("FLUXES_DATA_DIR", "FLUXES_LOG_DIR", "FLUXES_REPORT_DIR"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


def archive(data_dir: Path, records: list[RawRecord]) -> None:
    with RawArchiveWriter(data_dir, data_mode=DataMode.SYNTHETIC_TEST, run_id="test", compression=CODEC) as w:
        for item in records:
            w.append(item)


def test_cli_federgex_replay_runs_the_options_engines(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    records = []
    for i in range(35):  # 10:00:05 to 10:02:55, every 5 s; the spot goes below the zero gamma at 10:01:05
        t = at(30, 5 + 5 * i)
        records.append(record("SPX", response(t, zeroGamma=6015.0 if i >= 12 else 5985.0), t, i + 1))
    archive(project / "data", records)
    assert cli.main(["federgex", "rejouer", "--donnees-de-test", "--resume"]) == 0
    out = capsys.readouterr().out
    path = project / "reports" / "options" / "options_rejeu_tout.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert [row["type"] for row in rows] == ["etat", "evenement", "etat", "journee"]
    assert (rows[1]["genre"], rows[1]["heure_locale"], rows[1]["references_brutes"]) == (
        "CROISEMENT_ZERO_GAMMA",
        "10:01:15 EST",
        ["fgx-test-0000000015"],
    )
    assert rows[1]["source"] == {"donnees": "FederGEX, archive brute FLUXES rejouée", "journee": None}
    assert rows[3]["minutes_avec_valeur"] == 2
    stored = profile_path(profiles_dir(project / "data", DataMode.SYNTHETIC_TEST), "SPX", DAY)
    assert stored.is_file()
    assert "--- Moteurs options v1 SPX (4.1 Options Intelligence" in out
    assert "Événements OPTIONS (4.1) : CROISEMENT_ZERO_GAMMA 1" in out
    assert "Journée 2026-12-03 SPX (options) : 2 minute(s) sur 390 avec une valeur" in out
    assert "Profil options SPX 2026-12-03 enregistré (" in out and f") : {stored}" in out
    assert f"Moteurs options v1 détaillés (états par minute, événements, journées) : {path}" in out
    # reproducible: the same archive gives the same file, byte for byte (the stored day is only ever the
    # reference of the LATER days)
    first = path.read_bytes()
    assert cli.main(["federgex", "rejouer", "--donnees-de-test", "--resume"]) == 0
    assert path.read_bytes() == first


def test_options_errors_stop_the_options_engines_only(
    project: Path, mapping: FederGexMapping, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg = load_config(project, environ={})
    output = cli._OptionsOutput(cfg, mapping, MONITOR, DataMode.SYNTHETIC_TEST, None, quiet=True, source={})

    def broken(obs: object) -> OptionsStep:
        raise ValueError("panne simulée")

    output.engine.on_observation = broken  # type: ignore[method-assign]
    monitor = ChannelMonitor(
        "SPX", mapping, MONITOR, ids=IdSequence("o", "t"), data_mode=DataMode.SYNTHETIC_TEST
    )
    obs = monitor.observe(body(response(at(0, 5))), ts_recv_ns=at(0, 5), ts_recv_mono_ns=1)
    assert output.on_observation(obs) is None
    assert "MOTEURS OPTIONS v1 ARRÊTÉS (erreur interne ValueError : panne simulée)" in capsys.readouterr().out
    assert output.advance(at(1)) is None
    assert output.context(at(1)) == absent_context(output.engine.context_names)
    output.finish()
    assert output.report_lines()[-1] == (
        "Moteurs options v1 arrêtés en cours de flux par une erreur interne : ValueError : panne simulée"
    )
