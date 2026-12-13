"""Sign changes of the net exposures (DEX, Vanna, Charm, net GEX) as the fusion table gives them: two events
(``SIGNE_<X>_NEGATIF``, ``SIGNE_<X>_POSITIF``), or the two sides of one transition of sign?
(docs/formulas/laboratoire_v1.md, section 12).

The options engines announce a new sign only once it held ``confirm_snapshots`` usable responses in a row; the
first sign of a session, or the first after a hole in the responses, is a base and never a change. Within a
continuous tracking the two kinds of one family therefore alternate. What the table shows of it, per family
(an options source and an exposure, ``greeks SPY`` and DEX):

* counts per side and per session; consecutive changes of opposite sides (alternation) or of the same side (a
  reset between them, never seen as such in the table);
* minutes from each change to the next one of its session, per side (how long the new sign held, known only
  afterwards: described, never a condition);
* groups of bars defined point in time, described by the event studies only (never searched, never offered
  to a freeze, never counted in the placebo):

  - ``NEGATIF``, ``POSITIF``: the change to that sign, read exactly as a frozen confluence reads it;
  - ``CHANGEMENT``: a change, one side or the other;
  - ``CHANGEMENT_NET_15MIN``: a change with no change of either side in the 15 minutes before it, every bar of
    them in the table and known; ``ALLER_RETOUR_15MIN``: a change with a change of the other side in those
    15 minutes. Both are compared with the bars known to have no change;
  - ``ETAT_NEGATIF``, ``ETAT_POSITIF``: the bars after a change to that sign, until the next change of the
    session, the bars of the changes excluded; unknown before the first change of a session and from any bar
    missing or not known, or ending on a sign not known (both signs, the other one degraded), until the next
    change (a change may have been missed there);
  - ``SIGNE_MINUTE_NEGATIF``, ``SIGNE_MINUTE_POSITIF``, for the options context channel only: the sign of the
    exposure at the close of the bar's last minute (``options_dex`` and the like, without confirmation).

The 15 minutes are fixed before any result. Pure: no clock, no file.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import date
from typing import Final

import numpy as np
from numpy.typing import NDArray

from fluxes.core.time import NS_PER_S
from fluxes.discovery.dataset import Literal, Observations
from fluxes.validation.confluences import (
    OPTIONS_ENGINE_STOPPED,
    OPTIONS_FRESH,
    EventCondition,
    StateCondition,
    is_options_source,
)

FAMILY: Final = "transitions"
WINDOW_S: Final = 900
"""A change with a change of the other side in the 15 minutes before it is a round trip; with none, every bar
of those 15 minutes known, a net change. Fixed before any result, never adjusted on one."""
NEGATIVE: Final = "NEGATIF"
POSITIVE: Final = "POSITIF"
CHANGE: Final = "CHANGEMENT"
NET: Final = "CHANGEMENT_NET_15MIN"
BACK: Final = "ALLER_RETOUR_15MIN"
STATE_NEGATIVE: Final = "ETAT_NEGATIF"
STATE_POSITIVE: Final = "ETAT_POSITIF"
MINUTE_NEGATIVE: Final = "SIGNE_MINUTE_NEGATIF"
MINUTE_POSITIVE: Final = "SIGNE_MINUTE_POSITIF"
GROUPS: Final = (
    NEGATIVE,
    POSITIVE,
    CHANGE,
    NET,
    BACK,
    STATE_NEGATIVE,
    STATE_POSITIVE,
    MINUTE_NEGATIVE,
    MINUTE_POSITIVE,
)
GROUP_FR: Final = {
    NEGATIVE: "changement vers négatif",
    POSITIVE: "changement vers positif",
    CHANGE: "changement, un sens ou l'autre",
    NET: "changement net (aucun changement dans les 15 min avant)",
    BACK: "aller-retour (changement inverse dans les 15 min avant)",
    STATE_NEGATIVE: "état négatif confirmé (après le changement, sa barre exclue)",
    STATE_POSITIVE: "état positif confirmé (après le changement, sa barre exclue)",
    MINUTE_NEGATIVE: "signe de la minute négatif (sans confirmation)",
    MINUTE_POSITIVE: "signe de la minute positif (sans confirmation)",
}
WITHIN_MINUTES: Final = (5, 15, 60)
"""Delays (minutes) of the description of how long a new sign held."""
_KIND: Final = re.compile(r"^SIGNE_(.+)_(NEGATIF|POSITIF)$")
_MINUTE_SIGN: Final = {
    "DEX": "options_dex",
    "VANNA": "options_vanna",
    "CHARM": "options_charm",
    "GEX_VOL": "options_gex_vol",
    "GEX_OI": "options_gex_oi",
}
"""The sign of the context channel's exposure at the close of the minute, a dimension of the fusion table."""
_NONE: Final = 0
_DOWN: Final = -1
_UP: Final = 1
_BOTH: Final = 2


@dataclass(frozen=True, slots=True)
class SignFamily:
    """The confirmed sign changes of one exposure of one source, as the fusion table gives them."""

    source: str
    code: str
    negative: int
    """Bars with a change to negative (data of quality OK)."""
    positive: int
    both: int
    """Bars with a change to each sign: their order inside the bar is not known."""
    degraded: int
    """Bars with a change seen on data of another quality only (never counted)."""
    sessions: int
    """Sessions with at least one change."""
    per_session: tuple[tuple[date, int, int], ...]
    """Each session of the table: changes to negative, to positive."""
    alternating: int
    """Consecutive changes of one session of opposite sides."""
    repeated: int
    """Consecutive changes of one session of the same side: a reset between them (hole, base)."""
    after_negative: tuple[float, ...]
    """Minutes from each change to negative to the next change of its session (known only afterwards:
    how long the new sign held, as the table shows it)."""
    after_positive: tuple[float, ...]
    last: int
    """Changes with no other change after them in their session."""
    literals: Mapping[str, int]
    """Group (``GROUPS``) -> its literal in the observations of the transition studies."""

    @property
    def label(self) -> str:
        return f"{self.source} {self.code}"


def _bar_ns(starts: NDArray[np.int64], day_of: NDArray[np.int64]) -> int | None:
    """Duration of a bar: the smallest positive step between two bars of one session (None: unknown)."""
    steps = np.diff(starts)
    same = day_of[1:] == day_of[:-1]
    positive = steps[same & (steps > 0)]
    return int(positive.min()) if positive.size else None


def _fresh(obs: Observations) -> NDArray[np.bool_]:
    """The options context fresh at the bar's close and the options engines running (confluences_v2)."""
    dimension, value = OPTIONS_FRESH
    return np.array(
        [
            dict(r.facts.conditions).get(dimension) == value and OPTIONS_ENGINE_STOPPED not in r.facts.stopped
            for r in obs.rows
        ],
        dtype=bool,
    )


def _sessions(day_of: NDArray[np.int64]) -> list[NDArray[np.int64]]:
    """The rows of each session, in order (the rows are in time order)."""
    out: list[NDArray[np.int64]] = []
    for day in np.unique(day_of):
        out.append(np.flatnonzero(day_of == day).astype(np.int64))
    return out


def derive(
    obs: Observations, context_channel: str | None = None
) -> tuple[Observations, tuple[SignFamily, ...]]:
    """The observations of the transition studies (the period of the day, then the groups of each family met)
    and the families, ordered by source and exposure; ``context_channel``: the options context channel of the
    fusion table, whose minute signs are compared too."""
    n = len(obs.rows)
    marks: dict[tuple[str, str], dict[str, NDArray[np.bool_]]] = {}
    for i, row in enumerate(obs.rows):
        for token in row.facts.options_events:
            text, _, quality = token.partition(" (")
            source, _, rest = text.partition("/")
            match = _KIND.match(rest.partition("/")[0])
            if match is None or not is_options_source(source):
                continue
            found = marks.setdefault(
                (source, match[1]),
                {key: np.zeros(n, dtype=bool) for key in (NEGATIVE, POSITIVE, "degrade_n", "degrade_p")},
            )
            side = match[2]
            if quality:
                found["degrade_n" if side == NEGATIVE else "degrade_p"][i] = True
            else:
                found[side][i] = True
    periods = [j for j, lit in enumerate(obs.literals) if lit.dimension == "periode"]
    literals: list[Literal] = [obs.literals[j] for j in periods]
    true_columns: list[NDArray[np.bool_]] = [obs.true[:, j] for j in periods]
    known_columns: list[NDArray[np.bool_]] = [obs.known[:, j] for j in periods]
    families: list[SignFamily] = []
    if marks:
        fresh = _fresh(obs)
        starts = np.array([r.facts.bar_start_ns for r in obs.rows], dtype=np.int64)
        bar = _bar_ns(starts, obs.day_of_row)
        sessions = _sessions(obs.day_of_row)
        state_index = {
            (lit.dimension, lit.condition.value): j
            for j, lit in enumerate(obs.literals)
            if isinstance(lit.condition, StateCondition)
        }
        for (source, code), found in sorted(marks.items()):
            groups = _groups(found, fresh, starts, bar, sessions)
            channel = source.partition(" ")[2]
            dimension = _MINUTE_SIGN.get(code) if channel == context_channel else None
            for name, value in ((MINUTE_NEGATIVE, "NEGATIF"), (MINUTE_POSITIVE, "POSITIF")):
                j = state_index.get((dimension, value)) if dimension is not None else None
                if j is not None:
                    groups[name] = (obs.true[:, j], obs.known[:, j])
            index: dict[str, int] = {}
            for name in GROUPS:
                if name not in groups:
                    continue
                index[name] = len(literals)
                literals.append(
                    Literal(
                        EventCondition(f"{FAMILY} {source}", f"SIGNE_{code}_{name}", None),
                        FAMILY,
                        f"{FAMILY}:{source}/{code}/{name}",
                    )
                )
                true, known = groups[name]
                true_columns.append(true)
                known_columns.append(known)
            families.append(_family(source, code, found, obs, sessions, starts, index))
    width = len(literals)
    studied = replace(
        obs,
        literals=tuple(literals),
        true=np.column_stack(true_columns) if width else np.zeros((n, 0), dtype=bool),
        known=np.column_stack(known_columns) if width else np.zeros((n, 0), dtype=bool),
    )
    return studied, tuple(families)


def _directions(found: Mapping[str, NDArray[np.bool_]]) -> NDArray[np.int64]:
    negative, positive = found[NEGATIVE], found[POSITIVE]
    out = np.full(negative.shape, _NONE, dtype=np.int64)
    out[negative] = _DOWN
    out[positive] = _UP
    out[negative & positive] = _BOTH
    return out


def _groups(
    found: Mapping[str, NDArray[np.bool_]],
    fresh: NDArray[np.bool_],
    starts: NDArray[np.int64],
    bar: int | None,
    sessions: list[NDArray[np.int64]],
) -> dict[str, tuple[NDArray[np.bool_], NDArray[np.bool_]]]:
    """(true, known) of each group defined from the changes of one family."""
    negative, positive = found[NEGATIVE], found[POSITIVE]
    negative_known = negative | (fresh & ~found["degrade_n"])
    positive_known = positive | (fresh & ~found["degrade_p"])
    change = negative | positive
    change_known = change | (negative_known & positive_known)
    quiet = change_known & ~change  # known to have no change: what the derived groups are compared with
    direction = _directions(found)
    window = WINDOW_S * NS_PER_S
    net_true = np.zeros_like(change)
    back_true = np.zeros_like(change)
    state = {STATE_NEGATIVE: np.zeros_like(change), STATE_POSITIVE: np.zeros_like(change)}
    state_known = np.zeros_like(change)
    for rows in sessions:
        current: int | None = None
        previous_start: int | None = None
        for position, i in enumerate(rows.tolist()):
            if previous_start is not None and (bar is None or starts[i] - previous_start > bar):
                current = None  # a bar missing from the table: a change may have been missed there
            previous_start = int(starts[i])
            side = int(direction[i])
            if side in (_DOWN, _UP):
                before = rows[:position]
                inside = before[starts[before] >= starts[i] - window]
                if np.isin(direction[inside], (-side, _BOTH)).any():
                    back_true[i] = True
                elif (
                    _covered(rows, position, inside, starts, bar, window)
                    and not (direction[inside] != _NONE).any()
                    and change_known[inside].all()
                ):
                    net_true[i] = True
                other = found["degrade_p" if side == _DOWN else "degrade_n"]
                current = None if other[i] else side  # the other sign seen on degraded data: end not known
            elif side == _BOTH:
                current = None  # both signs in one bar: the sign it ended on is not known
            elif not change_known[i]:
                current = None
            elif current is not None:
                state_known[i] = True
                state[STATE_NEGATIVE][i] = current == _DOWN
                state[STATE_POSITIVE][i] = current == _UP
    return {
        NEGATIVE: (negative, negative_known),
        POSITIVE: (positive, positive_known),
        CHANGE: (change, change_known),
        NET: (net_true, net_true | quiet),
        BACK: (back_true, back_true | quiet),
        STATE_NEGATIVE: (state[STATE_NEGATIVE], state_known),
        STATE_POSITIVE: (state[STATE_POSITIVE], state_known),
    }


def _covered(
    rows: NDArray[np.int64],
    position: int,
    inside: NDArray[np.int64],
    starts: NDArray[np.int64],
    bar: int | None,
    window: int,
) -> bool:
    """Every bar of the ``window`` before the bar at ``position`` of its session is in the table: the session
    began before the window, and no bar of the window is missing."""
    if bar is None or position == 0:
        return False
    i = int(rows[position])
    if starts[rows[0]] > starts[i] - window:
        return False
    return inside.size >= window // bar


def _family(
    source: str,
    code: str,
    found: Mapping[str, NDArray[np.bool_]],
    obs: Observations,
    sessions: list[NDArray[np.int64]],
    starts: NDArray[np.int64],
    literals: Mapping[str, int],
) -> SignFamily:
    direction = _directions(found)
    degraded = (found["degrade_n"] | found["degrade_p"]) & (direction == _NONE)
    per_session: list[tuple[date, int, int]] = []
    alternating = repeated = last = 0
    held: dict[int, list[float]] = {_DOWN: [], _UP: []}
    with_changes = 0
    for rows in sessions:
        day = obs.days[int(obs.day_of_row[rows[0]])]
        negative = int(found[NEGATIVE][rows].sum())
        positive = int(found[POSITIVE][rows].sum())
        per_session.append((day, negative, positive))
        changes = rows[direction[rows] != _NONE]
        if not changes.size:
            continue
        with_changes += 1
        sides = direction[changes]
        for k in range(1, changes.size):
            if int(sides[k - 1]) in held:
                held[int(sides[k - 1])].append(
                    float(starts[changes[k]] - starts[changes[k - 1]]) / (60 * NS_PER_S)
                )
            if _BOTH in (sides[k], sides[k - 1]):
                continue
            if sides[k] == sides[k - 1]:
                repeated += 1
            else:
                alternating += 1
        last += 1
    return SignFamily(
        source=source,
        code=code,
        negative=int(found[NEGATIVE].sum()),
        positive=int(found[POSITIVE].sum()),
        both=int((direction == _BOTH).sum()),
        degraded=int(degraded.sum()),
        sessions=with_changes,
        per_session=tuple(per_session),
        alternating=alternating,
        repeated=repeated,
        after_negative=tuple(held[_DOWN]),
        after_positive=tuple(held[_UP]),
        last=last,
        literals=dict(literals),
    )


def within(values: tuple[float, ...], minutes: int) -> int:
    """How many of ``values`` (minutes) are at most ``minutes``."""
    return sum(1 for v in values if v <= minutes)
