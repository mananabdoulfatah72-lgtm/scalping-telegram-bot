"""Offset of the PC clock against a time server, measured with one SNTP request (RFC 4330).

Every receipt time FLUXES records comes from the PC clock, so its offset bounds how precisely
FederGEX snapshots and futures events can be placed against each other. The offset is MEASURED
and recorded with its uncertainty (half the round trip); it is never corrected silently and the
PC clock is never changed (resynchronising Windows remains your command, ``w32tm /resync``).

One UDP datagram goes to the configured server (Windows' own by default) and carries nothing but
the PC time; nothing is measured when the server does not answer.
"""

from __future__ import annotations

import socket
import struct
import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from fluxes.core.time import NS_PER_MS, NS_PER_S

NTP_PORT: Final = 123
NTP_UNIX_OFFSET_S: Final = 2_208_988_800
"""Seconds between the NTP epoch (1900-01-01) and the Unix epoch (1970-01-01)."""
_PACKET: Final = 48
_CLIENT_FIRST_BYTE: Final = (0 << 6) | (4 << 3) | 3  # no leap warning, version 4, mode 3 (client)


def to_ntp(ns: int) -> bytes:
    """Unix nanoseconds -> 64-bit NTP timestamp (32-bit seconds, 32-bit fraction)."""
    seconds, rest = divmod(ns, NS_PER_S)
    return struct.pack("!II", (seconds + NTP_UNIX_OFFSET_S) & 0xFFFFFFFF, (rest << 32) // NS_PER_S)


def from_ntp(data: bytes) -> int:
    """64-bit NTP timestamp -> Unix nanoseconds (era 0, i.e. until 2036)."""
    seconds, fraction = struct.unpack("!II", data)
    return int((seconds - NTP_UNIX_OFFSET_S) * NS_PER_S + (fraction * NS_PER_S >> 32))


@dataclass(frozen=True, slots=True)
class ClockMeasure:
    server: str
    measured_at_ns: int
    """PC clock when the request left."""
    offset_ns: int | None = None
    """Server time minus PC time: positive when the PC clock is BEHIND."""
    uncertainty_ns: int | None = None
    """Half the network round trip: the true offset lies within ``offset_ns`` +- this."""
    error: str | None = None


def _answer_error(reply: bytes, sent: bytes) -> str | None:
    if len(reply) < _PACKET:
        return f"réponse trop courte ({len(reply)} octets)"
    leap, mode, stratum = reply[0] >> 6, reply[0] & 0x7, reply[1]
    if mode != 4:
        return f"réponse qui n'est pas celle d'un serveur (mode {mode})"
    if stratum == 0:
        return "le serveur refuse de répondre (kiss-o'-death)"
    if leap == 3:
        return "le serveur se déclare lui-même non synchronisé"
    if reply[24:32] != sent:
        return "réponse qui ne correspond pas à la requête envoyée"
    if reply[40:48] == bytes(8):
        return "réponse sans heure d'émission"
    return None


def measure_clock_offset(
    server: str,
    *,
    port: int = NTP_PORT,
    timeout_s: float = 2.0,
    clock_ns: Callable[[], int] = time.time_ns,
) -> ClockMeasure:
    """One SNTP exchange with ``server``. Never raises: a failure is returned in ``error``."""
    started = clock_ns()
    try:
        family, kind, proto, _, address = socket.getaddrinfo(server, port, type=socket.SOCK_DGRAM)[0]
    except (OSError, UnicodeError) as exc:
        return ClockMeasure(server, started, error=f"adresse introuvable ({exc})")
    with socket.socket(family, kind, proto) as sock:
        sock.settimeout(timeout_s)
        t1 = clock_ns()
        sent = to_ntp(t1)
        request = bytes([_CLIENT_FIRST_BYTE]) + bytes(39) + sent
        try:
            sock.sendto(request, address)
            reply, _ = sock.recvfrom(512)
        except TimeoutError:
            return ClockMeasure(server, t1, error=f"pas de réponse en {timeout_s:g} s")
        except OSError as exc:
            return ClockMeasure(server, t1, error=f"échange impossible ({exc})")
        t4 = clock_ns()
    problem = _answer_error(reply, sent)
    if problem is not None:
        return ClockMeasure(server, t1, error=problem)
    t2, t3 = from_ntp(reply[32:40]), from_ntp(reply[40:48])
    offset = ((t2 - t1) + (t3 - t4)) // 2
    round_trip = max(0, (t4 - t1) - (t3 - t2))
    return ClockMeasure(server, t1, offset_ns=offset, uncertainty_ns=round_trip // 2)


class ClockVerdict(StrEnum):
    DANS_LA_TOLERANCE = "DANS_LA_TOLERANCE"
    HORS_TOLERANCE = "HORS_TOLERANCE"
    INCERTAIN = "INCERTAIN"
    """The tolerance lies within the measurement's uncertainty."""
    NON_MESURE = "NON_MESURE"


def clock_verdict(measure: ClockMeasure, max_abs_skew_ns: int) -> ClockVerdict:
    if measure.offset_ns is None or measure.uncertainty_ns is None:
        return ClockVerdict.NON_MESURE
    size = abs(measure.offset_ns)
    if size + measure.uncertainty_ns <= max_abs_skew_ns:
        return ClockVerdict.DANS_LA_TOLERANCE
    if size - measure.uncertainty_ns > max_abs_skew_ns:
        return ClockVerdict.HORS_TOLERANCE
    return ClockVerdict.INCERTAIN


def describe(measure: ClockMeasure) -> str:
    """French one-liner: direction, size and uncertainty of the offset, or why it is unknown."""
    if measure.offset_ns is None or measure.uncertainty_ns is None:
        return f"non mesuré ({measure.server} : {measure.error})"
    size_ms = abs(measure.offset_ns) / NS_PER_MS
    direction = "en retard" if measure.offset_ns > 0 else "en avance"
    return (
        f"horloge du PC {direction} de {size_ms:.1f} ms (± {measure.uncertainty_ns / NS_PER_MS:.1f} ms) "
        f"sur {measure.server}"
    )
