"""Validation runs on the REAL archived data (``fluxes valider``).

Read-only over the raw archive and over the stored day profiles: nothing an engine keeps is written, so a
validation can be run as often as needed without changing what the next replay or follow will do. The
reports go to ``reports/validation/`` (git-ignored): they describe your own FederGEX data, for personal
use only, never to be published or redistributed.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from fluxes.config.loader import FluxesConfig
from fluxes.core.enums import DataMode
from fluxes.core.ids import deterministic_run_id
from fluxes.ingestion.federgex.follow import archived_records, build_monitors, first_record, merged_records
from fluxes.normalization.federgex_mapping import FederGexMapping
from fluxes.normalization.federgex_monitor import MonitorSettings
from fluxes.options.engine import OptionsEngine
from fluxes.options.render import clock_label
from fluxes.options.series import OptionsDayProfile
from fluxes.options.store import load_profiles, profiles_dir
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
