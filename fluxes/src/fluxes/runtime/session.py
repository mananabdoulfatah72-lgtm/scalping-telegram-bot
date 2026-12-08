"""Supervision of a session collection (``fluxes seance``): the proven collection commands run as
separate processes, side by side, until the planned end.

* Each source is its own process (``fluxes federgex suivre``, ``fluxes orderflow suivre``): one
  that stops (network, key, internal error) leaves the other running, and the CPU work of one
  never delays the receive times of the other.
* Every line a collection prints goes to its log file and, prefixed, to the console.
* Both stop by themselves at the planned end (their duration is computed at launch). Ctrl+C
  reaches them too (same console): each one stops cleanly (archive sealed, report printed) while
  the supervisor waits. One still running ``grace_s`` after the end (or after Ctrl+C) is stopped
  by force, which leaves its last archive segment open: it is reported, never hidden, and sealed
  after a line-by-line check at the end of the session (``storage.recovery``).
* Nothing here sends anything anywhere: the supervised commands only receive data.
"""

from __future__ import annotations

import os
import signal
import subprocess
import threading
import time
from collections import deque
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import IO, Final

from fluxes.core.time import NS_PER_S

TAIL_LINES: Final = 25

Printer = Callable[[str], None]


@dataclass(frozen=True, slots=True)
class ChildSpec:
    key: str
    """``federgex`` or ``orderflow``."""
    label: str
    """Console prefix of its lines."""
    argv: tuple[str, ...]
    log_path: Path


@dataclass(slots=True)
class ChildOutcome:
    spec: ChildSpec
    started_ns: int
    ended_ns: int | None = None
    returncode: int | None = None
    stopped_early: bool = False
    """Ended before the planned end, without Ctrl+C: an incident."""
    forced: bool = False
    """Still running after the grace period: stopped by force."""
    tail: deque[str] = field(default_factory=lambda: deque(maxlen=TAIL_LINES))

    @property
    def clean(self) -> bool:
        return self.returncode == 0 and not self.stopped_early and not self.forced


@dataclass(slots=True)
class SessionOutcome:
    children: list[ChildOutcome]
    interrupted: bool = False
    """Ctrl+C before the planned end."""


def child_environment(base: Mapping[str, str]) -> dict[str, str]:
    """Unbuffered UTF-8 output: lines arrive as printed, with their accents, on Windows too."""
    env = dict(base)
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


class Supervisor:
    def __init__(
        self,
        specs: Sequence[ChildSpec],
        *,
        end_ns: int,
        out: Printer,
        stamp: Callable[[int], str],
        grace_s: float = 300.0,
        early_margin_s: float = 30.0,
        poll_s: float = 0.25,
        clock_ns: Callable[[], int] = time.time_ns,
        env: Mapping[str, str] | None = None,
        cwd: Path | None = None,
    ) -> None:
        self.specs = list(specs)
        self.end_ns = end_ns
        self.out = out
        self.stamp = stamp
        self.grace_ns = int(grace_s * NS_PER_S)
        self.early_margin_ns = int(early_margin_s * NS_PER_S)
        self.poll_s = poll_s
        self.clock_ns = clock_ns
        self.env = child_environment(os.environ if env is None else env)
        self.cwd = cwd
        self._lock = threading.Lock()
        self._procs: dict[str, subprocess.Popen[bytes]] = {}
        self._readers: list[threading.Thread] = []

    # ------------------------------------------------------------------------------ output
    def say(self, text: str) -> None:
        with self._lock:
            self.out(text)

    def _pump(self, outcome: ChildOutcome, stream: IO[bytes], log: IO[str]) -> None:
        label = outcome.spec.label
        try:
            for raw in iter(stream.readline, b""):
                text = raw.decode("utf-8", errors="replace").rstrip("\r\n")
                outcome.tail.append(text)
                log.write(text + "\n")
                log.flush()
                self.say(f"{label} | {text}")
        finally:
            stream.close()
            log.close()

    # ------------------------------------------------------------------------------ control
    def _start(self, spec: ChildSpec) -> ChildOutcome:
        spec.log_path.parent.mkdir(parents=True, exist_ok=True)
        log = spec.log_path.open("w", encoding="utf-8", newline="\n")
        proc = subprocess.Popen(  # noqa: S603 - our own interpreter and command, no shell
            spec.argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            env=self.env,
            cwd=self.cwd,
        )
        outcome = ChildOutcome(spec, self.clock_ns())
        self._procs[spec.key] = proc
        if proc.stdout is None:  # pragma: no cover - stdout=PIPE always gives one
            raise RuntimeError("child process without an output pipe")
        reader = threading.Thread(
            target=self._pump, args=(outcome, proc.stdout, log), name=f"fluxes-{spec.key}", daemon=True
        )
        reader.start()
        self._readers.append(reader)
        return outcome

    def _reap(self, outcomes: list[ChildOutcome], *, interrupted: bool) -> None:
        for outcome in outcomes:
            if outcome.ended_ns is not None:
                continue
            code = self._procs[outcome.spec.key].poll()
            if code is None:
                continue
            outcome.ended_ns, outcome.returncode = self.clock_ns(), code
            if not interrupted and outcome.ended_ns < self.end_ns - self.early_margin_ns:
                outcome.stopped_early = True
                others = [o.spec.label for o in outcomes if o.ended_ns is None]
                self.say(
                    f"!! {outcome.spec.label} s'est arrêté à {self.stamp(outcome.ended_ns)} (code {code}), "
                    f"avant l'heure prévue ({self.stamp(self.end_ns)}) : voir {outcome.spec.log_path}."
                    + (f" {', '.join(others)} continue." if others else "")
                )

    def _force(self, outcomes: list[ChildOutcome]) -> None:
        for outcome in outcomes:
            if outcome.ended_ns is not None:
                continue
            proc = self._procs[outcome.spec.key]
            self.say(
                f"!! {outcome.spec.label} ne s'est pas arrêté dans les {self.grace_ns // NS_PER_S} s de "
                "grâce : arrêt forcé (son dernier segment d'archive, laissé ouvert, sera vérifié ligne par "
                "ligne et scellé en fin de séance)."
            )
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            outcome.forced = True
            outcome.ended_ns, outcome.returncode = self.clock_ns(), proc.returncode

    def _wait(self, outcomes: list[ChildOutcome], deadline_ns: int, *, interrupted: bool) -> None:
        while True:
            self._reap(outcomes, interrupted=interrupted)
            if all(o.ended_ns is not None for o in outcomes):
                return
            if self.clock_ns() > deadline_ns:
                self._force(outcomes)
                return
            time.sleep(self.poll_s)

    def run(self) -> SessionOutcome:
        outcomes = [self._start(spec) for spec in self.specs]
        result = SessionOutcome(outcomes)
        try:
            self._wait(outcomes, self.end_ns + self.grace_ns, interrupted=False)
        except KeyboardInterrupt:
            result.interrupted = True
            self.say(
                "Arrêt demandé : chaque collecte s'arrête proprement (archive scellée, bilan) ; Ctrl+C est "
                f"ignoré pendant ce temps (au plus {self.grace_ns // NS_PER_S} s)."
            )
            main = threading.current_thread() is threading.main_thread()
            previous = signal.signal(signal.SIGINT, signal.SIG_IGN) if main else None
            try:
                self._wait(outcomes, self.clock_ns() + self.grace_ns, interrupted=True)
            finally:
                if main:
                    signal.signal(signal.SIGINT, previous)
        for reader in self._readers:
            reader.join(timeout=10)
        return result
