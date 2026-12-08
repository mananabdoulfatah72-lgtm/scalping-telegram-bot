"""Validation runs on the REAL archived data (``fluxes valider``).

Read-only over the raw archive and over the stored day profiles: nothing an engine keeps is written, so a
validation can be run as often as needed without changing what the next replay or follow will do. The
reports go to ``reports/validation/`` (git-ignored): they describe your own FederGEX data, for personal
use only, never to be published or redistributed.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from fluxes.config.loader import FluxesConfig
from fluxes.core.enums import DataMode
from fluxes.core.ids import deterministic_run_id
from fluxes.cross_market.engine import CrossMarketEngine, CrossStep, min_pairs
from fluxes.cross_market.render import day_lines, fr, spy_spx_lines
from fluxes.ingestion.federgex.follow import archived_records, build_monitors, first_record, merged_records
from fluxes.ingestion.quantower.orderflow_feed import bridge_archive, replay_orderflow
from fluxes.normalization.federgex_mapping import FederGexMapping
from fluxes.normalization.federgex_monitor import ChannelMonitor, MonitorSettings, SnapshotObservation
from fluxes.options.engine import OptionsEngine
from fluxes.options.render import clock_label
from fluxes.options.series import OptionsDayProfile
from fluxes.options.store import load_profiles, profiles_dir
from fluxes.orderflow.bars import FlowBar
from fluxes.orderflow.engine import OrderFlowEngine, OrderFlowSettings
from fluxes.storage.raw_archive import RawRecord
from fluxes.validation.cross_market_checks import (
    day_checks,
    lags_csv,
    minutes_csv,
    response_checks,
    spy_spx_checks,
)
from fluxes.validation.federgex_checks import (
    OptionsValidation,
    RunDigest,
    changes_csv,
    checks_csv,
    determinism_check,
    holes_csv,
    report_lines,
)

PRIVATE_NOTE = "Ces lignes décrivent vos données FederGEX : usage personnel, ne pas les publier."
PRIVATE_NOTE_BOTH = "Ces lignes décrivent vos données FederGEX et ES : usage personnel, ne pas les publier."


@dataclass(frozen=True, slots=True)
class ValidationReport:
    lines: tuple[str, ...]
    files: tuple[Path, ...] = ()
    found: bool = True
    """False when nothing was archived for the run asked: there was nothing to validate."""


def _write(folder: Path, name: str, text: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(text, encoding="utf-8-sig", newline="")
    return path


def options_validation(
    cfg: FluxesConfig,
    mapping: FederGexMapping,
    monitor: MonitorSettings,
    *,
    channels: Sequence[str],
    day: str | None,
    test_data: bool,
    folder: Path | None,
) -> ValidationReport:
    """Two passes of the monitor and the options engines over the archived responses of ``channels`` (one
    archive day, or every day): the checks of the first pass, the fingerprints of both. ``folder``: where to
    write the report and its tables (None: nothing written)."""
    archive_mode = DataMode.SYNTHETIC_TEST if test_data else DataMode.LIVE
    mode = DataMode.SYNTHETIC_TEST if test_data else DataMode.REPLAY
    data_dir = cfg.paths.data_dir
    firsts = [r for ch in channels if (r := first_record(data_dir, ch, day, mode=archive_mode)) is not None]
    if not firsts:
        return ValidationReport(
            (
                "Validation des moteurs options : aucune réponse FederGEX archivée pour "
                f"{', '.join(channels)}{f' le {day}' if day else ''} sous {data_dir}.",
                "Lancez d'abord une collecte (fluxes seance ou fluxes federgex suivre), puis relancez cette "
                "commande.",
            ),
            found=False,
        )
    label = clock_label(cfg.general.runtime.display_timezone)
    history: dict[str, list[OptionsDayProfile]] = {}
    problems: list[str] = []
    for channel in channels:
        profiles, unread = load_profiles(profiles_dir(data_dir, mode), channel)
        history[channel] = profiles
        problems.extend(unread)

    def stored(channel: str) -> Iterable[OptionsDayProfile]:
        return history.get(channel, [])

    run_id = deterministic_run_id(mode, min(r.ts_recv_ns for r in firsts), mapping.mapping_version, *channels)
    validation = OptionsValidation(monitor, label)
    digests: list[RunDigest] = []
    for first_pass in (True, False):
        monitors = build_monitors(channels, mapping, monitor, run_id=run_id, data_mode=mode)
        engine = OptionsEngine(cfg.options, monitor, mapping.underlying_unit, clock=label, history=stored)
        digest = RunDigest()
        records = (archived_records(data_dir, ch, day, mode=archive_mode) for ch in channels)
        for record in merged_records(records):
            obs = monitors[record.stream].observe(
                record.body,
                ts_recv_ns=record.ts_recv_ns,
                ts_recv_mono_ns=record.ts_recv_mono_ns,
                raw_ref=record.record_id,
            )
            step = engine.on_observation(obs)
            digest.observation(obs)
            digest.step(step)
            if first_pass:
                validation.on_observation(obs)
                validation.on_step(step)
        step = engine.finish()
        digest.step(step)
        if first_pass:
            validation.on_step(step)
        digests.append(digest)
    validation.finish()
    checks = validation.checks(determinism_check(digests[0], digests[1]))
    reference = ", ".join(f"{ch} {len(history.get(ch, []))}" for ch in channels)
    suffix = day or "tout"
    head = [
        f"Validation des moteurs options v1 sur vos réponses FederGEX archivées : "
        f"{f'journée {day}' if day else 'toutes les journées'}, canaux {', '.join(channels)}, deux passes.",
        "Règles : docs/formulas/validation_options_v1.md. A_EXAMINER : une règle attendue a échoué au moins "
        "une fois (premiers exemples donnés) ; INFO : une mesure décrite, jamais jugée. Aucune de ces lignes "
        "n'est une validation statistique des événements (phase 6).",
        f"Profils de journée en référence, lus sans être modifiés : {reference}. Heures affichées : "
        f"{cfg.general.runtime.display_timezone}.",
        *(f"Profil illisible, ignoré : {problem}" for problem in problems),
    ]
    lines = [*head, *report_lines(checks, details=False)]
    files: list[Path] = []
    if folder is not None:
        text = "\n".join([*head, *report_lines(checks), PRIVATE_NOTE]) + "\n"
        files.append(_write(folder, f"options_{suffix}.txt", text))
        files.append(_write(folder, f"options_{suffix}_controles.csv", checks_csv(checks)))
        files.append(_write(folder, f"options_{suffix}_trous.csv", holes_csv(validation.holes(), label)))
        files.append(
            _write(folder, f"options_{suffix}_regimes.csv", changes_csv(validation.changes(), label))
        )
        lines.append(
            f"Rapport détaillé (ce que mesure chaque contrôle) : {files[0]} ; tableurs (séparateur « ; ») "
            "des contrôles, des trous de séance et des changements de régime confirmés : "
            f"{', '.join(str(p) for p in files[1:])}"
        )
    lines.append(PRIVATE_NOTE)
    return ValidationReport(tuple(lines), tuple(files))


class _ArchiveBeside:
    """The archived FederGEX responses of some days, merged in receipt order and read lazily beside the ES
    bars: what was received before the end of a bar is observed before that bar."""

    def __init__(
        self,
        data_dir: Path,
        channels: Sequence[str],
        days: Sequence[str],
        mode: DataMode,
        monitors: Mapping[str, ChannelMonitor],
    ) -> None:
        def stream(channel: str) -> Iterator[RawRecord]:
            for day in days:
                yield from archived_records(data_dir, channel, day, mode=mode)

        self._records = merged_records(stream(channel) for channel in channels)
        self._next: RawRecord | None = next(self._records, None)
        self._monitors = monitors
        self.read: Counter[str] = Counter()

    def read_before(self, until_ns: int) -> list[SnapshotObservation]:
        out: list[SnapshotObservation] = []
        while self._next is not None and self._next.ts_recv_ns < until_ns:
            record = self._next
            self._next = next(self._records, None)
            monitor = self._monitors.get(record.stream)
            if monitor is None:
                continue
            out.append(
                monitor.observe(
                    record.body,
                    ts_recv_ns=record.ts_recv_ns,
                    ts_recv_mono_ns=record.ts_recv_mono_ns,
                    raw_ref=record.record_id,
                )
            )
            self.read[record.stream] += 1
        return out


def cross_market_validation(
    cfg: FluxesConfig,
    mapping: FederGexMapping,
    monitor: MonitorSettings,
    *,
    day: str | None,
    symbols: Sequence[str] | None,
    test_data: bool,
    folder: Path | None,
    bar_seconds: float = 60.0,
) -> ValidationReport:
    """The recorded ES stream (sealed bridge segments) and the archived FederGEX responses of the same days,
    replayed together through the order-flow bars and the cross-market engine v1, read-only: the measures
    of docs/formulas/cross_market_v1.md §9. ``folder``: where to write the report and its tables."""
    archive_mode = DataMode.SYNTHETIC_TEST if test_data else DataMode.LIVE
    mode = DataMode.SYNTHETIC_TEST if test_data else DataMode.REPLAY
    data_dir = cfg.paths.data_dir
    archive = bridge_archive(data_dir, mode=archive_mode, day=day)
    if not archive.manifests:
        return ValidationReport(
            (
                "Validation inter-marchés : aucun enregistrement ES scellé"
                f"{f' le {day}' if day else ''} sous {data_dir}.",
                "Enregistrez d'abord une séance (fluxes seance ou fluxes orderflow suivre), puis relancez "
                "cette commande.",
            ),
            found=False,
        )
    days = sorted({manifest.parent.name for manifest in archive.manifests})
    channels = list(cfg.federgex.channels.enabled)
    firsts = [
        r
        for ch in channels
        for d in days
        if (r := first_record(data_dir, ch, d, mode=archive_mode)) is not None
    ]
    if not firsts:
        return ValidationReport(
            (
                "Validation inter-marchés : aucune réponse FederGEX archivée pour les jours de "
                f"l'enregistrement ES ({', '.join(days)}) sous {data_dir}.",
                "Lancez la collecte FederGEX pendant la même séance (fluxes seance), puis relancez cette "
                "commande.",
            ),
            found=False,
        )
    label = clock_label(cfg.general.runtime.display_timezone)
    settings = OrderFlowSettings.from_config(
        cfg.quality,
        cfg.sessions,
        cfg.general.runtime.display_timezone,
        bar_seconds=bar_seconds,
        book_near_ticks=cfg.orderflow.book_flow.near_best_ticks,
    )
    cross = CrossMarketEngine(cfg.cross_market, monitor)
    engine = OrderFlowEngine(
        settings, cfg.instruments, data_mode=mode, symbols=symbols, on_trade=cross.on_trade
    )
    run_id = deterministic_run_id(mode, min(r.ts_recv_ns for r in firsts), mapping.mapping_version, *channels)
    feed = _ArchiveBeside(
        data_dir,
        channels,
        days,
        archive_mode,
        build_monitors(channels, mapping, monitor, run_id=run_id, data_mode=mode),
    )
    out = CrossStep()

    def collect(step: CrossStep) -> None:
        out.minutes.extend(step.minutes)
        out.days.extend(step.days)
        out.spy_spx.extend(step.spy_spx)

    def on_bar(bar: FlowBar) -> None:
        for obs in feed.read_before(bar.end_ns):
            collect(cross.on_observation(obs))
        collect(cross.on_bar(bar, engine.flows[bar.symbol].spec))

    stats = replay_orderflow(archive.manifests, engine, on_bar)
    collect(cross.finish())
    checks = response_checks(cross.skipped, cross.fresh)
    for one in out.days:
        checks.extend(day_checks(one, label))
    for ratio in out.spy_spx:
        checks.extend(spy_spx_checks(ratio))
    s = cfg.cross_market
    read = ", ".join(f"{ch} {n}" for ch, n in sorted(feed.read.items())) or "aucune"
    head = [
        "Validation du moteur inter-marchés v1 sur vos enregistrements : "
        f"{f'journée {day}' if day else 'toutes les journées'} ({', '.join(days)}), ES "
        f"{', '.join(sorted(engine.flows)) or 'aucun'}, canaux FederGEX {', '.join(channels)}.",
        "Méthode : docs/formulas/cross_market_v1.md. Toutes les lignes sont des mesures (INFO), jamais une "
        "validation statistique : elles disent si la correspondance est utilisable sur vos données, pas si "
        "un niveau prédit quoi que ce soit.",
        f"Paramètres de départ NON VALIDÉS (config/cross_market.yaml) : décalage {fr(s.lag_seconds, 1)} s, "
        f"transaction ES au plus {fr(s.es_max_age_seconds, 1)} s avant, fenêtre {s.window_minutes} min, "
        f"{fr(100 * (1 - 2 * s.quantile), 0)} % centraux, au moins {min_pairs(s.quantile)} paires. Heures "
        f"affichées : {cfg.general.runtime.display_timezone}.",
        f"Réponses FederGEX lues à côté des barres : {read} ; lignes de la passerelle lues : "
        f"{fr(stats.lines, 0)}, refusées : {fr(sum(stats.rejected.values()), 0)}.",
    ]
    lines = [*head, *report_lines(checks, details=False)]
    files: list[Path] = []
    if folder is not None:
        suffix = day or "tout"
        summary = [line for one in out.days for line in day_lines(one, label)]
        summary += [line for ratio in out.spy_spx for line in spy_spx_lines(ratio)]
        text = "\n".join([*head, *report_lines(checks), "", *summary, PRIVATE_NOTE_BOTH]) + "\n"
        files.append(_write(folder, f"intermarche_{suffix}.txt", text))
        files.append(_write(folder, f"intermarche_{suffix}_controles.csv", checks_csv(checks)))
        files.append(_write(folder, f"intermarche_{suffix}_minutes.csv", minutes_csv(out.minutes, label)))
        files.append(_write(folder, f"intermarche_{suffix}_decalages.csv", lags_csv(out.days)))
        lines.append(
            f"Rapport détaillé (ce que mesure chaque contrôle) : {files[0]} ; tableurs (séparateur « ; ») "
            "des contrôles, des minutes (basis, zone ES du spot, statut) et des décalages : "
            f"{', '.join(str(p) for p in files[1:])}"
        )
    lines.append(PRIVATE_NOTE_BOTH)
    return ValidationReport(tuple(lines), tuple(files))
