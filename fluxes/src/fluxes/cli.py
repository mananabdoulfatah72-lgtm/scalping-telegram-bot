"""FLUXES command line. A manual decision-support tool: no command ever sends an order.

    fluxes status                 configuration, secret PRESENCE (never values), blockers
    fluxes config check           validate every YAML file (exit code 1 on error)
    fluxes federgex status        FederGEX API configuration and request budget
    fluxes federgex probe         a few REAL snapshots, archived byte for byte, then a discovery report
    fluxes federgex discover      discovery report from snapshots already archived
    fluxes federgex suivre        REAL snapshots polled, archived, normalised and graded, one line each
    fluxes federgex rejouer       the same engine over the local archive (offline), then the field audit
    fluxes conformite             compliance with the specification: status of every requirement
    fluxes quantower recette      live acceptance test of the Quantower data bridge (8 criteria)
    fluxes orderflow rejouer      order-flow bars (delta, CVD, footprint, book) over the recorded bridge
    fluxes orderflow suivre       the same bars live, from the Quantower bridge (raw stream recorded)
    fluxes seance                 a whole session in ONE command: checks, both collections, inventory
    fluxes inventaire             what a trading day holds in the local archive, and its gaps
    fluxes valider options        checks of the options engines on the REAL archived FederGEX responses
    fluxes valider intermarche    measures of the cross-market mapping on the recorded ES stream and the
                                  archived FederGEX responses of the same days

Messages are in French (the user's language); exceptions keep their English technical text.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import hashlib
import json
import os
import re
import shutil
import signal
import sys
import threading
import time
from collections import Counter, deque
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import replace
from datetime import date, datetime, timedelta
from datetime import time as clock_time
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Final, TextIO

import numpy as np
from threadpoolctl import threadpool_limits

from fluxes import __version__
from fluxes.config.loader import FluxesConfig, find_project_root, load_config, load_secrets
from fluxes.config.yaml_strict import load_yaml_file
from fluxes.configurations.engine import HOLDING_FAMILIES, Stage
from fluxes.configurations.engine import occurrences as configuration_occurrences
from fluxes.configurations.evaluation import Market
from fluxes.configurations.evaluation import evaluate as evaluate_configurations
from fluxes.configurations.render import occurrences_csv, positions_csv
from fluxes.configurations.render import report_lines as configuration_report_lines
from fluxes.configurations.render import spec_lines as configuration_spec_lines
from fluxes.configurations.spec import Spec as ConfigurationSpec
from fluxes.configurations.spec import parse_spec
from fluxes.configurations.spec import problems as spec_problems
from fluxes.configurations.spec import set_problems as spec_set_problems
from fluxes.contracts.events import Sens
from fluxes.contradictions.engine import Rules as ContradictionRules
from fluxes.contradictions.engine import market_checks
from fluxes.contradictions.render import checks_csv
from fluxes.contradictions.render import summarize as summarize_contradictions
from fluxes.contradictions.render import summary_lines as contradiction_summary_lines
from fluxes.core.canonical import to_jsonable
from fluxes.core.enums import DataMode, Direction, InstrumentKind, QualityStatus, RiskVerdict, Source
from fluxes.core.errors import ConfigurationError, ContractViolationError, FluxesError
from fluxes.core.ids import IdSequence, deterministic_run_id, new_run_id
from fluxes.core.instruments import InstrumentSpec
from fluxes.core.time import NS_PER_MS, NS_PER_S, datetime_to_ns, format_ns_iso, ns_to_zone
from fluxes.cross_market.engine import FORMULA_ID as CROSS_FORMULA
from fluxes.cross_market.engine import CrossDay, CrossMarketEngine, CrossStep, SpySpxDay
from fluxes.cross_market.engine import absent_context as cross_absent_context
from fluxes.cross_market.engine import context_values as cross_context_values
from fluxes.cross_market.render import day_lines as cross_day_lines
from fluxes.cross_market.render import day_to_dict as cross_day_to_dict
from fluxes.cross_market.render import minute_to_dict as cross_minute_to_dict
from fluxes.cross_market.render import skipped_lines as cross_skipped_lines
from fluxes.cross_market.render import spy_spx_lines, spy_spx_to_dict
from fluxes.discovery import dataset as discovery_dataset
from fluxes.discovery import (
    deliverable_render,
    deliverables,
    event_render,
    event_stats,
    flow_dimensions,
    flow_render,
    flow_stats,
    hour_check,
    interaction_render,
    interactions,
    lab_render,
    laboratory,
    regime_render,
    regime_study,
    regime_v2,
    regime_v2_render,
)
from fluxes.discovery import library as discovery_library
from fluxes.discovery import search as discovery_search
from fluxes.discovery.descriptive import restricted
from fluxes.discovery.render import report_lines as discovery_report_lines
from fluxes.ingestion.federgex.capture import Classification, SnapshotCapture
from fluxes.ingestion.federgex.client import FederGexClient, key_injection_from_env, limiter_windows
from fluxes.ingestion.federgex.discovery import discover, render_markdown
from fluxes.ingestion.federgex.follow import (
    CalmDisplay,
    VerdictLog,
    archived_records,
    build_monitors,
    first_record,
    follow,
    format_observation,
    merged_records,
    replay,
)
from fluxes.ingestion.federgex.probe import run_probe
from fluxes.ingestion.quantower.acceptance import AcceptanceTracker, Verdict
from fluxes.ingestion.quantower.orderflow_feed import (
    FeedStats,
    bridge_archive,
    follow_orderflow,
    replay_orderflow,
    seal_intervals,
)
from fluxes.ingestion.quantower.recette import run_recette
from fluxes.ingestion.quantower.recorder import BridgeRecording, open_bridge_recording
from fluxes.intelligence import fusion as fusion_table
from fluxes.market_structure.engine import FORMULA_ID as STRUCTURE_FORMULA
from fluxes.market_structure.engine import (
    DaySummary,
    MarketStructure,
    Regime,
    StructureEvent,
    StructureKind,
    StructureState,
    StructureStep,
    Trend,
)
from fluxes.market_structure.render import (
    event_line as structure_event_line,
)
from fluxes.market_structure.render import (
    event_to_dict as structure_event_to_dict,
)
from fluxes.market_structure.render import (
    state_to_dict,
    structure_summary_lines,
    summary_line,
    summary_to_dict,
)
from fluxes.market_structure.store import days_dir, load_history, save_summary
from fluxes.multi_horizon.outcomes import FORMULA_ID as OUTCOMES_FORMULA
from fluxes.multi_horizon.outcomes import (
    REFERENCE,
    CostAssumption,
    Observation,
    Outcome,
    OutcomeCollector,
    OutcomeSummary,
    cost_assumption,
    horizons_from,
)
from fluxes.multi_horizon.position import risk_stop_ticks
from fluxes.multi_horizon.render import SPLIT_WARNING, outcome_to_dict, split_csv, summary_markdown
from fluxes.multi_horizon.render import summary_lines as outcome_summary_lines
from fluxes.normalization.federgex_mapping import FederGexMapping, load_mapping
from fluxes.normalization.federgex_monitor import (
    FieldAudit,
    MonitorSettings,
    SnapshotObservation,
    settings_from_hhmm,
)
from fluxes.observability.logging_setup import configure_logging
from fluxes.options.engine import OptionsEngine, OptionsStep, absent_context
from fluxes.options.engine import context_values as options_context_values
from fluxes.options.engine import event_kinds as options_event_kinds
from fluxes.options.events import OptionsEvent
from fluxes.options.render import clock_label
from fluxes.options.render import event_lines as options_event_lines
from fluxes.options.render import event_to_dict as options_event_to_dict
from fluxes.options.render import profile_line as options_profile_line
from fluxes.options.render import profile_to_dict as options_profile_to_dict
from fluxes.options.render import state_to_dict as options_state_to_dict
from fluxes.options.render import summary_lines as options_summary_lines
from fluxes.options.series import FORMULA_ID as OPTIONS_FORMULA
from fluxes.options.series import OptionsDayProfile
from fluxes.options.store import load_profiles as load_options_profiles
from fluxes.options.store import profiles_dir as options_profiles_dir
from fluxes.options.store import save_profile as save_options_profile
from fluxes.orderflow.analysis import FORMULA_ID as ORDERFLOW_FORMULA
from fluxes.orderflow.analysis import AnalysisStep, FlowEvent, OrderFlowAnalysis
from fluxes.orderflow.analysis import EventKind as FlowEventKind
from fluxes.orderflow.bars import FlowBar
from fluxes.orderflow.engine import OrderFlowEngine, OrderFlowSettings
from fluxes.orderflow.kinds import EVENT_SENS as FLOW_EVENT_SENS
from fluxes.orderflow.render import (
    analysis_summary_lines,
    analysis_to_records,
    bar_line,
    bar_to_dict,
    event_line,
    event_to_dict,
    revision_line,
    summary_lines,
)
from fluxes.risk.account import AccountSnapshot
from fluxes.risk.controller import RiskController, TradePlan
from fluxes.risk.render import assessment_lines
from fluxes.runtime import clock_check, data_audit, data_audit_render, preflight
from fluxes.runtime.inventory import (
    DayInventory,
    InventorySettings,
    build_inventory,
    render_lines,
    write_inventory,
)
from fluxes.runtime.session import ChildSpec, SessionOutcome, Supervisor
from fluxes.runtime.validation_runs import cross_market_validation, options_validation
from fluxes.storage.layout import inventory_dir, raw_stream_dir
from fluxes.storage.raw_archive import RawArchiveWriter, RawRecord, iter_records
from fluxes.storage.recovery import RecoveryReport, seal_interrupted
from fluxes.tools import conformite as conf
from fluxes.validation.confluences import FORMULA_ID as CONFLUENCE_FORMULA
from fluxes.validation.confluences import (
    FORMULA_V1,
    Confluence,
    Frozen,
    PositionPricing,
    Vocabulary,
    chain_problems,
    evaluate,
    frozen_from_dict,
    frozen_to_dict,
    one_contract,
    parse_confluence,
    row_view,
)
from fluxes.validation.confluences import problems as confluence_problems
from fluxes.validation.confluences_render import evaluation_csv, frozen_line, report_lines
from fluxes.volatility.engine import FORMULA_ID as VOLATILITY_FORMULA
from fluxes.volatility.engine import LABELS as VOLATILITY_LABELS
from fluxes.volatility.engine import (
    UNDETERMINED,
    DayProfile,
    Dimension,
    VolatilityEngine,
    VolatilityEvent,
    VolatilityKind,
    VolatilityState,
    VolatilityStep,
)
from fluxes.volatility.render import event_line as volatility_event_line
from fluxes.volatility.render import event_to_dict as volatility_event_to_dict
from fluxes.volatility.render import (
    profile_line,
    profile_to_dict,
    volatility_summary_lines,
)
from fluxes.volatility.render import state_to_dict as volatility_state_to_dict
from fluxes.volatility.store import load_profiles, profiles_dir, save_profile

_SEGMENT_SUFFIXES = (".jsonl", ".jsonl.zst", ".jsonl.gz")


def _setup(args: argparse.Namespace) -> FluxesConfig:
    cfg = load_config()
    log = cfg.general.logging
    configure_logging(
        cfg.paths.log_dir,
        level=log.level,
        json_file=log.json_file,
        max_bytes=log.max_bytes,
        backup_count=log.backup_count,
        console=bool(getattr(args, "verbose", False)),
    )
    return cfg


def _yes(flag: bool) -> str:
    return "oui" if flag else "non"


# ----------------------------------------------------------------------------------- status
def _federgex_lines(cfg: FluxesConfig) -> list[str]:
    fgx = cfg.federgex
    if not fgx.api_configured:
        return [f"FederGEX : NON CONFIGURÉ - champs manquants : {', '.join(fgx.missing_api_fields())}"]
    limits = fgx.api.documented_rate_limit
    injection = key_injection_from_env(os.environ)
    windows = ", ".join(f"{n} req / {w / NS_PER_S:g} s" for n, w in limiter_windows(fgx))
    lines = [
        f"FederGEX : API configurée - {fgx.api.base_url}{fgx.api.snapshot_path_template}",
        f"  Authentification : en-tête {fgx.api.auth.name} (injection de la clé : {injection})",
        f"  Limites documentées : {limits.max_requests_per_minute}/min par clé, "
        f"{limits.max_requests_per_minute_per_ip}/min par IP, "
        f"{limits.burst_max_requests} requêtes / {limits.burst_window_seconds:g} s",
        f"  Plafonds appliqués par FLUXES : {windows} ; au moins "
        f"{fgx.polling.min_interval_seconds:g} s entre deux requêtes d'un même canal",
        f"  Canaux actifs : {', '.join(fgx.channels.enabled)} "
        f"(intervalle {fgx.polling.interval_seconds:g} s)",
    ]
    if injection == "client":
        present = load_secrets(cfg.paths.project_root).presence()["FLUXES_FEDERGEX_API_KEY"]
        lines.append(f"  Clé FLUXES_FEDERGEX_API_KEY présente dans .env : {_yes(present)}")
    return lines


def cmd_status(args: argparse.Namespace) -> int:
    cfg = _setup(args)
    policy = cfg.risk_policy
    blockers = cfg.rithmic.connection_blockers()
    lines = [
        f"FLUXES {__version__} - racine : {cfg.paths.project_root}",
        f"Mode de données : {cfg.general.runtime.data_mode} | "
        f"empreinte de configuration : {cfg.config_hash[:16]}",
        *_federgex_lines(cfg),
        "Rithmic : " + ("BLOQUÉ - " + "; ".join(blockers) if blockers else "configuration complète"),
        f"Politique de risque Apex : {len(policy.missing_fields())} champ(s) manquant(s), "
        f"vérifiée : {_yes(policy.verified)}",
        "Ordres : AUCUN - FLUXES ne transmet jamais d'ordre ; toute exécution reste manuelle.",
    ]
    print("\n".join(lines))
    return 0


def cmd_config_check(args: argparse.Namespace) -> int:
    cfg = _setup(args)
    print(f"Configuration valide ({len(cfg.instruments)} instruments) - empreinte {cfg.config_hash}")
    return 0


def cmd_federgex_status(args: argparse.Namespace) -> int:
    print("\n".join(_federgex_lines(_setup(args))))
    return 0


# ----------------------------------------------------------------------------------- probe
def _write_reports(cfg: FluxesConfig, tag: str, bodies: dict[str, list[bytes]]) -> list[Path]:
    out_dir = cfg.paths.report_dir / "federgex"
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for channel, channel_bodies in bodies.items():
        if not channel_bodies:
            continue
        report = discover(channel_bodies, label=f"{channel} - {tag}")
        md_path = out_dir / f"discovery_{tag}_{channel}.md"
        md_path.write_text(render_markdown(report), encoding="utf-8")
        json_path = md_path.with_suffix(".json")
        json_path.write_text(json.dumps(to_jsonable(report), ensure_ascii=False, indent=2), encoding="utf-8")
        written += [md_path, json_path]
    return written


def cmd_federgex_probe(args: argparse.Namespace) -> int:
    cfg = _setup(args)
    fgx = cfg.federgex
    injection = key_injection_from_env(os.environ)
    api_key = (
        load_secrets(cfg.paths.project_root).require("federgex_api_key") if injection == "client" else None
    )
    channels: list[str] = args.channels or list(fgx.channels.enabled)
    interval = args.interval if args.interval is not None else fgx.polling.interval_seconds
    run_id = new_run_id(DataMode.LIVE, time.time_ns())
    raw = cfg.general.storage.raw
    print(
        f"Sonde FederGEX {run_id} : {args.samples} échantillon(s) x {len(channels)} canal(aux) "
        f"({', '.join(channels)}), intervalle {interval:g} s"
    )
    with RawArchiveWriter(
        cfg.paths.data_dir,
        data_mode=DataMode.LIVE,
        run_id=run_id,
        rotation=raw.rotation,
        max_segment_bytes=raw.max_segment_mb * 1024 * 1024,
        fsync_every_records=raw.fsync_every_records,
        fsync_every_seconds=raw.fsync_every_seconds,
        compression=raw.compression_on_seal,
    ) as writer:
        capture = SnapshotCapture(
            writer, ids=IdSequence("fgx", run_id), data_mode=DataMode.LIVE, keep_bodies=True
        )

        async def main() -> dict[str, object]:
            async with FederGexClient(
                fgx, api_key=api_key, key_injection=injection, on_response=capture
            ) as client:
                return dict(
                    await run_probe(client, channels=channels, samples=args.samples, interval_s=interval)
                )

        try:
            outcomes = asyncio.run(main())
        finally:
            for c in capture.captured:
                print(
                    f"  {c.ticker:<4} HTTP {c.status_code} {c.classification.value:<10} "
                    f"{'(identique au précédent) ' if c.duplicate_of_previous else ''}"
                    f"{c.parse_error or ''} -> {c.record_ref}"
                )
    for channel, outcome in outcomes.items():
        errors = getattr(outcome, "errors", [])
        successes = getattr(outcome, "successes", 0)
        print(f"{channel} : {successes} snapshot(s) reçu(s), {len(errors)} erreur(s)")
        for error in errors:
            print(f"    {error}")
    valid = sum(1 for c in capture.captured if c.classification is Classification.SNAPSHOT)
    print(f"Réponses archivées : {len(capture.captured)} (JSON lisible : {valid}) sous {cfg.paths.data_dir}")
    for path in _write_reports(cfg, run_id, {ch: capture.bodies[ch] for ch in channels}):
        print(f"Rapport : {path}")
    print("Ces fichiers contiennent vos données FederGEX : usage personnel, ne pas les publier.")
    return 0


def cmd_federgex_discover(args: argparse.Namespace) -> int:
    cfg = _setup(args)
    channels: list[str] = args.channels or list(cfg.federgex.channels.enabled)
    bodies: dict[str, list[bytes]] = {}
    for channel in channels:
        stream_dir = raw_stream_dir(cfg.paths.data_dir, DataMode.LIVE, Source.FEDERGEX, channel)
        segments = sorted(
            p for p in stream_dir.rglob("*") if p.is_file() and p.name.endswith(_SEGMENT_SUFFIXES)
        )
        records = sorted(
            (record for segment in segments for record in iter_records(segment)), key=lambda r: r.ts_recv_ns
        )
        bodies[channel] = [record.body for record in records][-args.last :]
        print(f"{channel} : {len(bodies[channel])} snapshot(s) archivé(s) pris en compte")
    tag = time.strftime("offline-%Y%m%dT%H%M%SZ", time.gmtime())
    for path in _write_reports(cfg, tag, bodies):
        print(f"Rapport : {path}")
    return 0


# ------------------------------------------------------------------------ suivre / rejouer
def _federgex_engine(cfg: FluxesConfig) -> tuple[FederGexMapping, MonitorSettings]:
    mapping = load_mapping(cfg.paths.config_dir / cfg.federgex.mapping_file)
    fresh = cfg.federgex.freshness
    cash = cfg.sessions.us_cash_equities
    settings = settings_from_hhmm(
        fresh.max_snapshot_age_seconds,
        fresh.frozen_after_seconds,
        cash.timezone,
        cash.regular_session.start,
        cash.regular_session.end,
    )
    return mapping, settings


def _engine_banner(mapping: FederGexMapping, settings: MonitorSettings) -> list[str]:
    return [
        f"Correspondance {mapping.mapping_version} ({mapping.basis}).",
        f"Fraîcheur : âge maximal {settings.max_age_ns / NS_PER_S:g} s ; contenu figé au-delà de "
        f"{settings.frozen_after_ns / NS_PER_S:g} s sans changement ; séance régulière "
        f"{settings.session_start:%H:%M}-{settings.session_end:%H:%M} ({settings.session_timezone}, "
        "jours fériés non connus).",
        "Heures affichées : New York. Valeurs du fournisseur, dans son échelle propre (jamais en "
        "dollars) ; conventions de signe non divulguées : aucun signe n'est lu comme une direction.",
        "Moteurs options v1 (4.1 Options Intelligence, 4.2 Gamma Dynamics, 4.3 Greeks Intelligence) NON "
        "VALIDÉS STATISTIQUEMENT, paramètres de départ dans config/options.yaml : variations et niveaux "
        "classés aux mêmes heures des séances précédentes du même canal (indéterminés tant que la référence "
        "est insuffisante), jamais calculés sur une réponse périmée.",
    ]


# ------------------------------------------------------------------------- options engines
class _OptionsOutput:
    """Options engines v1 (4.1 Options Intelligence, 4.2 Gamma Dynamics, 4.3 Greeks Intelligence) of the
    FederGEX observations: events printed, minute states, events and days appended to a JSON-lines file,
    day profiles stored as the reference of the next sessions (with ``mode``'s data). An error stops these
    engines only, never the collection, its archive, the bars nor the other analyses."""

    def __init__(
        self,
        cfg: FluxesConfig,
        mapping: FederGexMapping,
        monitor: MonitorSettings,
        mode: DataMode,
        path: Path | None,
        *,
        quiet: bool,
        source: Mapping[str, object],
    ) -> None:
        self.folder = options_profiles_dir(cfg.paths.data_dir, mode)
        self.label = clock_label(cfg.general.runtime.display_timezone)
        self.quiet = quiet
        self.source = dict(source)
        self.path = path
        self.error: str | None = None
        self.days: list[OptionsDayProfile] = []
        self.notes: list[str] = []
        self.engine = OptionsEngine(
            cfg.options, monitor, mapping.underlying_unit, clock=self.label, history=self._history
        )
        self._file: TextIO | None = None
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            self._file = path.open("w", encoding="utf-8")

    def _history(self, channel: str) -> list[OptionsDayProfile]:
        profiles, problems = load_options_profiles(self.folder, channel)
        for problem in problems:
            print(f"  Profil options illisible, ignoré : {problem}", flush=True)
        return profiles

    def _failed(self, exc: Exception) -> None:
        self.error = f"{type(exc).__name__} : {exc}"
        print(
            f"  MOTEURS OPTIONS v1 ARRÊTÉS (erreur interne {self.error}) : la collecte, l'archive, les "
            "barres et les autres analyses continuent ; signalez cette erreur.",
            flush=True,
        )

    def _record(self, record: dict[str, object]) -> None:
        if self._file is not None:
            self._file.write(json.dumps(record, ensure_ascii=False) + "\n")

    def _emit(self, step: OptionsStep) -> None:
        if not self.quiet:
            for line in options_event_lines(step.events, self.label):
                print(line, flush=True)
        for state in step.states:
            specs = self.engine.channels[state.channel].specs
            self._record(options_state_to_dict(state, specs, self.label))
        for event in step.events:
            self._record(options_event_to_dict(event, self.label, self.source))
        for profile in step.closed_days:
            self.days.append(profile)
            self._record(options_profile_to_dict(profile))
            self.notes.append(save_options_profile(self.folder, profile))
        if self._file is not None:
            self._file.flush()

    def _run(self, action: Callable[[], OptionsStep]) -> OptionsStep | None:
        """``action``'s step, emitted; None once the engines are stopped."""
        if self.error is not None:
            return None
        try:
            step = action()
            self._emit(step)
        except Exception as exc:  # noqa: BLE001 - the options engines never stop the rest
            self._failed(exc)
            return None
        return step

    def on_observation(self, obs: SnapshotObservation) -> OptionsStep | None:
        return self._run(lambda: self.engine.on_observation(obs))

    def advance(self, until_ns: int) -> OptionsStep | None:
        return self._run(lambda: self.engine.advance(until_ns))

    def context(self, at_ns: int) -> Context:
        if self.error is None:
            try:
                return self.engine.context(at_ns)
            except Exception as exc:  # noqa: BLE001 - same isolation
                self._failed(exc)
        return absent_context(self.engine.context_names)

    def finish(self) -> None:
        """End of the stream: the session under way is stored as far as its minutes were closed."""
        self._run(self.engine.finish)

    def close(self) -> None:
        if self._file is not None:
            self._file.close()
            self._file = None

    def report_lines(self) -> list[str]:
        lines: list[str] = []
        for name in sorted(self.engine.channels):
            lines.extend(options_summary_lines(self.engine.channels[name]))
            lines.extend(options_profile_line(day) for day in self.days if day.channel == name)
        lines.extend(note[:1].upper() + note[1:] for note in self.notes)
        if self.error is not None:
            lines.append(f"Moteurs options v1 arrêtés en cours de flux par une erreur interne : {self.error}")
        if self.path is not None and self.engine.channels:
            lines.append(
                f"Moteurs options v1 détaillés (états par minute, événements, journées) : {self.path}"
            )
        return lines


class _OptionsFeed:
    """The archived FederGEX responses beside the ES bars of a replay with ``--resultats``, merged by time
    and read lazily (never the whole archive at once): at the end of each bar, the options engines read the
    responses received before it, then close their minutes ended by it; the conditions of the context
    channel (config/options.yaml) at that time join the bar's. Only the archive days of the ES segments
    are read; the responses of the days before the first bar are skipped. ``listeners`` (the cross-market
    engine) are given each observation read during the ES stream."""

    def __init__(
        self,
        cfg: FluxesConfig,
        mapping: FederGexMapping,
        settings: MonitorSettings,
        mode: DataMode,
        days: Sequence[str],
        output: _OptionsOutput,
    ) -> None:
        self.settings = settings
        self.output = output
        channels = list(cfg.federgex.channels.enabled)
        archive_mode = DataMode.SYNTHETIC_TEST if mode is DataMode.SYNTHETIC_TEST else DataMode.LIVE

        def stream(channel: str) -> Iterator[RawRecord]:
            for day in days:
                yield from archived_records(cfg.paths.data_dir, channel, day, mode=archive_mode)

        firsts = [
            r
            for ch in channels
            for day in days
            if (r := first_record(cfg.paths.data_dir, ch, day, mode=archive_mode)) is not None
        ]
        self.found = bool(firsts)
        start = min((r.ts_recv_ns for r in firsts), default=1)
        run_id = deterministic_run_id(mode, start, mapping.mapping_version, *channels)
        self.monitors = build_monitors(channels, mapping, settings, run_id=run_id, data_mode=mode)
        self._records: Iterator[RawRecord] = (
            merged_records(stream(ch) for ch in channels) if firsts else iter(())
        )
        self._next: RawRecord | None = next(self._records, None)
        self.read: Counter[str] = Counter()
        self.skipped = 0
        self.listeners: list[Callable[[SnapshotObservation], None]] = []
        self._floor_ns: int | None = None
        self._last_ns: int | None = None

    def _day_start(self, ts_ns: int, days: int = 0) -> int:
        """Midnight (session time zone) of the day of ``ts_ns``, plus ``days``."""
        zone = self.settings.session_timezone
        day = ns_to_zone(ts_ns, zone).date() + timedelta(days=days)
        return datetime_to_ns(datetime.combine(day, clock_time(0), tzinfo=ns_to_zone(ts_ns, zone).tzinfo))

    def _read_before(self, until_ns: int, events: list[OptionsEvent] | None) -> None:
        """``events`` None: the end of the ES stream (the rest of its last day, for the day profiles of the
        options engines): nothing then goes to the listeners, whose ES prices stopped with the stream."""
        while self._next is not None and self._next.ts_recv_ns < until_ns:
            record = self._next
            self._next = next(self._records, None)
            monitor = self.monitors.get(record.stream)
            if monitor is None or (self._floor_ns is not None and record.ts_recv_ns < self._floor_ns):
                self.skipped += 1
                continue
            obs = monitor.observe(
                record.body,
                ts_recv_ns=record.ts_recv_ns,
                ts_recv_mono_ns=record.ts_recv_mono_ns,
                raw_ref=record.record_id,
            )
            self.read[record.stream] += 1
            step = self.output.on_observation(obs)
            if events is None:
                continue
            if step is not None:
                events.extend(step.events)
            for listener in self.listeners:
                listener(obs)

    def advance(self, until_ns: int) -> list[OptionsEvent]:
        """The options events known by ``until_ns`` (the end of an ES bar)."""
        if self._floor_ns is None:
            self._floor_ns = self._day_start(until_ns)
        if self._last_ns is not None and until_ns <= self._last_ns:
            return []
        self._last_ns = until_ns
        events: list[OptionsEvent] = []
        self._read_before(until_ns, events)
        step = self.output.advance(until_ns)
        if step is not None:
            events.extend(step.events)
        return events

    def context(self, at_ns: int) -> Context:
        return self.output.context(at_ns)

    def finish(self) -> None:
        """End of the ES stream: the rest of its last day is read (complete day profiles), then stored;
        nothing read now is ever an observation of the results (no bar after it)."""
        if self._last_ns is not None:
            self._read_before(self._day_start(self._last_ns, 1), None)
        self.output.finish()

    def report_lines(self) -> list[str]:
        if not self.found:
            return [
                "Contexte options : aucune réponse FederGEX archivée pour les jours de ces barres (contexte "
                "ABSENTE pour toutes les observations)."
            ]
        read = ", ".join(f"{ch} {n}" for ch, n in sorted(self.read.items())) or "aucune"
        return [
            f"Réponses FederGEX lues à côté des barres : {read} ; écartées (jours antérieurs à la première "
            f"barre) : {self.skipped}",
            *self.output.report_lines(),
        ]


class _CrossOutput:
    """Cross-market mapping v1 (4.7) in a replay with ``--resultats``: fed the ES trades, the FederGEX
    observations read beside the bars (``_OptionsFeed.listeners``) and the closed bars; its conditions
    join each bar's (mapping status of the context channel's spot, where the close stands against the
    mapped levels); its minutes, sessions and SPY / SPX days are appended to a JSON-lines file. An error
    stops this engine only, never the bars, the recording nor the other analyses."""

    def __init__(
        self, cfg: FluxesConfig, monitor: MonitorSettings, path: Path | None, *, quiet: bool
    ) -> None:
        self.engine = CrossMarketEngine(cfg.cross_market, monitor)
        self.label = clock_label(cfg.general.runtime.display_timezone)
        self.path = path
        self.quiet = quiet
        self.error: str | None = None
        self.days: list[CrossDay] = []
        self.spy_spx: list[SpySpxDay] = []
        self._file: TextIO | None = None
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            self._file = path.open("w", encoding="utf-8")

    def _failed(self, exc: Exception) -> None:
        self.error = f"{type(exc).__name__} : {exc}"
        print(
            f"  MOTEUR INTER-MARCHÉS v1 ARRÊTÉ (erreur interne {self.error}) : les barres et les autres "
            "analyses continuent ; signalez cette erreur.",
            flush=True,
        )

    def _emit(self, step: CrossStep) -> None:
        self.days.extend(step.days)
        self.spy_spx.extend(step.spy_spx)
        if not self.quiet:
            for day in step.days:
                for line in cross_day_lines(day, self.label):
                    print(line, flush=True)
        if self._file is None:
            return
        records = [cross_minute_to_dict(minute, self.label) for minute in step.minutes]
        records += [cross_day_to_dict(day, self.label) for day in step.days]
        records += [spy_spx_to_dict(day) for day in step.spy_spx]
        for record in records:
            self._file.write(json.dumps(record, ensure_ascii=False) + "\n")
        if records:
            self._file.flush()

    def _run(self, action: Callable[[], CrossStep]) -> CrossStep | None:
        """``action``'s step, emitted; None once the engine is stopped."""
        if self.error is not None:
            return None
        try:
            step = action()
            self._emit(step)
        except Exception as exc:  # noqa: BLE001 - the cross-market engine never stops the rest
            self._failed(exc)
            return None
        return step

    def on_trade(self, symbol: str, ts_ns: int, price_ticks: int) -> None:
        if self.error is None:
            try:
                self.engine.on_trade(symbol, ts_ns, price_ticks)
            except Exception as exc:  # noqa: BLE001 - same isolation
                self._failed(exc)

    def on_observation(self, obs: SnapshotObservation) -> None:
        self._run(lambda: self.engine.on_observation(obs))

    def on_bar(self, bar: FlowBar, spec: InstrumentSpec) -> Context:
        """The conditions at the end of ``bar`` (NON_MESURE then INDETERMINE once the engine is stopped)."""
        step = self._run(lambda: self.engine.on_bar(bar, spec))
        return cross_absent_context() if step is None else step.context

    def finish(self) -> None:
        """End of the stream: the waiting responses are paired with the ES trades received, the sessions
        under way are closed as far as the ES stream went."""
        self._run(self.engine.finish)

    def close(self) -> None:
        if self._file is not None:
            self._file.close()
            self._file = None

    def report_lines(self) -> list[str]:
        lines = [line for day in self.days for line in cross_day_lines(day, self.label)]
        lines += [line for day in self.spy_spx for line in spy_spx_lines(day)]
        lines += cross_skipped_lines(self.engine.skipped, self.engine.fresh)
        if self.error is not None:
            lines.append(
                f"Moteur inter-marchés v1 arrêté en cours de flux par une erreur interne : {self.error}"
            )
        if self.path is not None and (self.days or self.spy_spx):
            lines.append(f"Inter-marchés v1 détaillé (minutes, journées, SPY / SPX) : {self.path}")
        return lines


def _trades_to(*outputs: _OutcomeOutput | _CrossOutput | None) -> Callable[[str, int, int], None] | None:
    """One listener of the ES trades for the outputs that follow them (each isolates its own errors)."""
    listeners = [output.on_trade for output in outputs if output is not None]
    if not listeners:
        return None

    def on_trade(symbol: str, ts_ns: int, price_ticks: int) -> None:
        for listener in listeners:
            listener(symbol, ts_ns, price_ticks)

    return on_trade


def cmd_federgex_rejouer(args: argparse.Namespace) -> int:
    cfg = _setup(args)
    mapping, settings = _federgex_engine(cfg)
    test_data = bool(args.donnees_de_test)
    archive_mode = DataMode.SYNTHETIC_TEST if test_data else DataMode.LIVE
    mode = DataMode.SYNTHETIC_TEST if test_data else DataMode.REPLAY
    channels: list[str] = args.canaux or list(cfg.federgex.channels.enabled)
    data_dir = cfg.paths.data_dir
    firsts = [r for ch in channels if (r := first_record(data_dir, ch, args.jour, mode=archive_mode))]
    if not firsts:
        print(f"Rejeu FederGEX : {', '.join(f'{ch} 0 réponse(s)' for ch in channels)}")
        print(f"Aucune réponse archivée sous {data_dir} : lancez d'abord « fluxes federgex suivre ».")
        return 1
    print(f"Rejeu FederGEX : {', '.join(channels)} (archive lue au fil de l'eau, dans l'ordre de réception)")
    first = min(r.ts_recv_ns for r in firsts)
    run_id = deterministic_run_id(mode, first, mapping.mapping_version, *channels)
    monitors = build_monitors(channels, mapping, settings, run_id=run_id, data_mode=mode)
    print("\n".join(_engine_banner(mapping, settings)))
    suffix = args.jour or "tout"
    options = _OptionsOutput(
        cfg,
        mapping,
        settings,
        mode,
        None if args.sans_fichier else cfg.paths.report_dir / "options" / f"options_rejeu_{suffix}.jsonl",
        quiet=args.resume,
        source={"donnees": "FederGEX, archive brute FLUXES rejouée", "journee": args.jour},
    )
    records = {ch: archived_records(data_dir, ch, args.jour, mode=archive_mode) for ch in channels}
    try:
        audit = replay(records, monitors, out=print, quiet=args.resume, observer=options.on_observation)
        options.finish()
    finally:
        options.close()
    print(audit.render(mapping.mapping_version))
    for line in options.report_lines():
        print(line)
    print("Ces lignes décrivent vos données FederGEX : usage personnel, ne pas les publier.")
    return 0


def cmd_federgex_suivre(args: argparse.Namespace) -> int:
    cfg = _setup(args)
    fgx = cfg.federgex
    mapping, settings = _federgex_engine(cfg)
    injection = key_injection_from_env(os.environ)
    api_key = (
        load_secrets(cfg.paths.project_root).require("federgex_api_key") if injection == "client" else None
    )
    channels: list[str] = args.canaux or list(fgx.channels.enabled)
    interval = args.intervalle if args.intervalle is not None else fgx.polling.interval_seconds
    if interval < fgx.polling.min_interval_seconds:
        print(f"Intervalle porté à {fgx.polling.min_interval_seconds:g} s (minimum de la configuration).")
        interval = fgx.polling.min_interval_seconds
    run_id = new_run_id(DataMode.LIVE, time.time_ns())
    raw = cfg.general.storage.raw
    print(
        f"Suivi FederGEX {run_id} : {', '.join(channels)} toutes les {interval:g} s pendant "
        f"{args.duree:g} s (Ctrl+C pour arrêter). Chaque réponse est archivée telle quelle."
    )
    print("\n".join(_engine_banner(mapping, settings)))
    monitors = build_monitors(channels, mapping, settings, run_id=run_id, data_mode=DataMode.LIVE)
    audit = FieldAudit()
    verdicts = VerdictLog(cfg.paths.report_dir / "federgex" / f"fraicheur_direct_{run_id}.jsonl")
    calm = CalmDisplay(print) if args.calme else None
    if calm is not None:
        print(
            "Affichage calme : une ligne par changement d'état d'un canal, un résumé toutes les 5 minutes, "
            "les événements des moteurs options."
        )
    options = _OptionsOutput(
        cfg,
        mapping,
        settings,
        DataMode.LIVE,
        cfg.paths.report_dir / "options" / f"options_direct_{run_id}.jsonl",
        quiet=False,
        source={"donnees": "FederGEX en direct", "suivi": run_id},
    )

    def show(obs: SnapshotObservation) -> None:
        verdicts(obs)
        if calm is not None:
            calm(obs)
        else:
            print(format_observation(obs))
        options.on_observation(obs)

    with RawArchiveWriter(
        cfg.paths.data_dir,
        data_mode=DataMode.LIVE,
        run_id=run_id,
        rotation=raw.rotation,
        max_segment_bytes=raw.max_segment_mb * 1024 * 1024,
        fsync_every_records=raw.fsync_every_records,
        fsync_every_seconds=raw.fsync_every_seconds,
        compression=raw.compression_on_seal,
    ) as writer:
        capture = SnapshotCapture(writer, ids=IdSequence("fgx", run_id), data_mode=DataMode.LIVE)

        async def main() -> None:
            async with FederGexClient(
                fgx, api_key=api_key, key_injection=injection, on_response=capture
            ) as client:
                await follow(
                    client,
                    capture,
                    monitors,
                    duration_s=args.duree,
                    interval_s=interval,
                    out=print,
                    audit=audit,
                    show=show,
                )

        try:
            asyncio.run(main())
        except KeyboardInterrupt:
            print("Arrêt demandé.")
        finally:
            verdicts.close()
            options.finish()
            options.close()
    print(audit.render(mapping.mapping_version))
    for line in options.report_lines():
        print(line)
    print(
        f"Réponses archivées : {len(capture.captured)} sous {cfg.paths.data_dir} "
        "(rejouables : fluxes federgex rejouer)."
    )
    print("Ces lignes décrivent vos données FederGEX : usage personnel, ne pas les publier.")
    return 0


# -------------------------------------------------------------------------------- orderflow
Context = tuple[tuple[str, str], ...]
"""Conditions of an observation, as (dimension, value)."""
_CONTEXT_DIMENSIONS: Final = ("periode", *(d.value for d in Dimension), "structure", "regime_structure")
"""Conditions attached to every observation of a replay: its results are also split by each of them."""
_OUTSIDE_PERIODS: Final = "HORS_PERIODE"
"""Period of a bar outside every period of config/volatility.yaml."""
_CONTEXT_BARS: Final = 64
"""Contexts kept per symbol, to give an event resting on an earlier bar the context of that bar."""


def _regime_context(volatility: VolatilityState | None, structure: StructureState | None) -> Context:
    """The conditions at the end of a bar as the engines saw them then: period of the day, volatility
    regimes, market structure; INDETERMINE when one is unknown (too little data, or engine stopped)."""
    period = UNDETERMINED if volatility is None else (volatility.period or _OUTSIDE_PERIODS)
    out = [("periode", period)]
    out += [(d.value, UNDETERMINED if volatility is None else volatility.label(d)) for d in Dimension]
    out.append(("structure", UNDETERMINED if structure is None else structure.trend.value))
    out.append(("regime_structure", UNDETERMINED if structure is None else structure.regime.value))
    return tuple(out)


def _parameters_fingerprint(cfg: FluxesConfig, settings: OrderFlowSettings) -> str:
    """What gives the conditions of the fusion table their meaning: formula versions, bar duration and the
    parameters of every engine, horizons and costs. A confluence frozen under one is evaluated on its rows."""
    return fusion_table.parameters_fingerprint(
        {
            "formules": [
                ORDERFLOW_FORMULA,
                STRUCTURE_FORMULA,
                VOLATILITY_FORMULA,
                OPTIONS_FORMULA,
                CROSS_FORMULA,
                OUTCOMES_FORMULA,
                fusion_table.FORMULA_ID,
            ],
            "barre_ns": settings.bar_ns,
            "grace_ns": settings.close_grace_ns,
            "orderflow": cfg.orderflow.model_dump(mode="json"),
            "structure": cfg.market_structure.model_dump(mode="json"),
            "volatilite": cfg.volatility.model_dump(mode="json"),
            "options": cfg.options.model_dump(mode="json"),
            "intermarche": cfg.cross_market.model_dump(mode="json"),
            "horizons": cfg.horizons.model_dump(mode="json"),
            "couts": cfg.costs.model_dump(mode="json"),
        }
    )


class _OutcomeOutput:
    """Future results of a replay (``--resultats``): every bar of the regular session (the reference)
    and every event become observations, each with the conditions known at the end of its bar (period of
    the day, regimes); their results per horizon are written once their trading day is over, then
    summarised, whole and split by condition. An error stops the results only, never the bars nor the
    analyses."""

    def __init__(
        self,
        cfg: FluxesConfig,
        settings: OrderFlowSettings,
        folder: Path,
        suffix: str,
        extra_dimensions: Sequence[str] = (),
    ) -> None:
        """``extra_dimensions``: conditions added after the order-flow ones (the options context)."""
        self.cfg = cfg
        self.settings = settings
        self.dimensions: tuple[str, ...] = (*_CONTEXT_DIMENSIONS, *extra_dimensions)
        self.horizons = horizons_from(cfg.horizons)
        self.costs: dict[str, CostAssumption] = {}
        self.specs: dict[str, InstrumentSpec] = {}
        self.collector = OutcomeCollector(
            settings.calendar, self.horizons, self.costs.__getitem__, clock=settings.label
        )
        self.summary = OutcomeSummary(self.horizons)
        self.path = folder / f"resultats_rejeu_{suffix}.jsonl"
        self.synthesis_path = folder / f"synthese_rejeu_{suffix}.md"
        self.split_path = folder / f"regimes_rejeu_{suffix}.csv"
        self.fusion_path = folder / f"fusion_rejeu_{suffix}.csv"
        self.fingerprint = _parameters_fingerprint(cfg, settings)
        self.fusion = fusion_table.FusionAssembler([h.name for h in self.horizons])
        self.fusion_rows = 0
        self._bar_events: list[Observation] | None = None
        """Events observed while a bar is given (its events), for that bar's row of the fusion table."""
        self.title = f"rejeu {suffix}"
        self.observed: Counter[str] = Counter()
        self.error: str | None = None
        self._pending: list[tuple[int, Observation]] = []
        """Events of the bar being read, with the time they rest on: observed once its context is known."""
        self._contexts: dict[str, deque[tuple[int, Context]]] = {}
        self._unknown: Context = tuple((d, UNDETERMINED) for d in self.dimensions)
        self._options: list[OptionsEvent] = []
        """Options events not yet given to every symbol (known at their receipt, PC clock)."""
        self._options_cursor: dict[str, int] = {}
        """Per symbol: index in ``_options`` of the first event it has not been given."""
        folder.mkdir(parents=True, exist_ok=True)
        self._file: TextIO | None = self.path.open("w", encoding="utf-8")
        self._fusion_file: TextIO | None = self.fusion_path.open("w", encoding="utf-8-sig", newline="")
        self._fusion_file.write(
            fusion_table.csv_line(fusion_table.header(self.dimensions, [h.name for h in self.horizons]))
        )

    def _failed(self, exc: Exception) -> None:
        self.error = f"{type(exc).__name__} : {exc}"
        print(
            f"  RÉSULTATS FUTURS ARRÊTÉS (erreur interne {self.error}) : les barres et les analyses "
            "continuent ; signalez cette erreur.",
            flush=True,
        )

    def on_trade(self, symbol: str, ts_ns: int, price_ticks: int) -> None:
        if self.error is None:
            try:
                self.collector.on_trade(symbol, ts_ns, price_ticks)
            except Exception as exc:  # noqa: BLE001 - the results never stop the bars
                self._failed(exc)

    def _observe(self, observation: Observation) -> bool:
        """Follow ``observation`` if it was known during the regular session; True when followed."""
        if not self.settings.calendar.is_rth(observation.known_ns):
            return False
        self.collector.observe(observation)
        self.observed[observation.source] += 1
        if self._bar_events is not None and observation.source != REFERENCE:
            self._bar_events.append(observation)
        return True

    def _context_at(self, symbol: str, at_ns: int) -> Context:
        """The conditions at the end of the last bar of ``symbol`` ended by ``at_ns``."""
        for end_ns, context in reversed(self._contexts.get(symbol, ())):
            if end_ns <= at_ns:
                return context
        return self._unknown

    def _flush(self, bar: FlowBar | None = None) -> None:
        """Observe the pending events of ``bar``'s symbol resting on bars ended by its end, with their
        context; every pending event at the end of the stream (``bar`` None)."""
        keep: list[tuple[int, Observation]] = []
        for at_ns, observation in self._pending:
            if bar is not None and (observation.symbol != bar.symbol or at_ns > bar.end_ns):
                keep.append((at_ns, observation))
            else:
                self._observe(replace(observation, context=self._context_at(observation.symbol, at_ns)))
        self._pending = keep

    def on_options_events(self, events: Sequence[OptionsEvent]) -> None:
        """Options events of the FederGEX channels: each becomes an observation of every ES/MES symbol,
        known at its receipt, given with the symbol's first bar ended at or after it."""
        if self.error is None:
            self._options.extend(events)

    def _give_options(self, bar: FlowBar) -> None:
        """The options events known by the end of ``bar`` that its symbol was not given yet: an event older
        than the symbol's first bar is never given to it (no bar of it then)."""
        start = self._options_cursor.get(bar.symbol)
        if start is None:
            start = next(
                (i for i, e in enumerate(self._options) if e.at_ns >= bar.start_ns), len(self._options)
            )
        index = start
        while index < len(self._options) and self._options[index].at_ns <= bar.end_ns:
            event = self._options[index]
            index += 1
            observation = Observation(
                f"{event.event_id}-{bar.symbol}",
                f"{event.engine} {event.channel}",
                event.kind,
                None if event.sens is None else event.sens.value,
                bar.symbol,
                event.at_ns,
                event.quality.value,
                self._context_at(bar.symbol, event.at_ns),
            )
            self._observe(observation)
        self._options_cursor[bar.symbol] = index
        done = min(self._options_cursor.values())
        if done > 256:  # forget what every symbol was given
            del self._options[:done]
            for symbol in self._options_cursor:
                self._options_cursor[symbol] -= done

    def on_bar(
        self, bar: FlowBar, spec: InstrumentSpec, context: Context = (), stopped: Sequence[str] = ()
    ) -> None:
        """``context``: the conditions at the end of ``bar``, once every engine has read it; ``stopped``:
        the engines stopped by an internal error by then (their events of the bar are unknown)."""
        if self.error is not None:
            return
        try:
            if bar.symbol not in self.costs:
                self.costs[bar.symbol] = cost_assumption(self.cfg.costs, self.cfg.horizons, spec)
                self.specs[bar.symbol] = spec
            known = context or self._unknown
            history = self._contexts.get(bar.symbol)
            if history is None:
                history = self._contexts[bar.symbol] = deque(maxlen=_CONTEXT_BARS)
            history.append((bar.end_ns, known))
            events: list[Observation] = []
            self._bar_events = events
            try:
                self._flush(bar)  # the events of this bar first: an earlier day is resolved by the next line
                self._give_options(bar)
            finally:
                self._bar_events = None
            self._write(self.collector.on_bar(bar))
            stamp = ns_to_zone(bar.start_ns, "UTC")
            reference = Observation(
                f"{bar.symbol}-{stamp:%Y%m%dT%H%M%S}Z-BARRE",
                REFERENCE,
                "BARRE",
                None,
                bar.symbol,
                bar.end_ns + self.settings.close_grace_ns,
                bar.status.value,
                known,
            )
            if self._observe(reference):
                self.fusion.bar(reference.observation_id, self._facts(bar, spec, reference, events, stopped))
        except Exception as exc:  # noqa: BLE001 - the results never stop the bars
            self._failed(exc)

    def _facts(
        self,
        bar: FlowBar,
        spec: InstrumentSpec,
        reference: Observation,
        events: Sequence[Observation],
        stopped: Sequence[str],
    ) -> fusion_table.BarFacts:
        """What the row of ``bar`` in the fusion table holds before its results."""
        stream: set[str] = set()
        degraded: set[str] = set()
        options: set[str] = set()
        for event in events:
            token = fusion_table.event_token(event.source, event.kind, event.sens)
            if event.source not in fusion_table.STREAM_SOURCES:
                ok = event.quality == QualityStatus.OK.value
                options.add(token if ok else f"{token} ({event.quality})")
            elif event.quality == QualityStatus.OK.value:
                stream.add(token)
            else:
                degraded.add(token)
        return fusion_table.BarFacts(
            symbol=bar.symbol,
            instrument=spec.root,
            day=self.settings.calendar.trading_day(bar.start_ns),
            bar_start_ns=bar.start_ns,
            known_ns=reference.known_ns,
            known_label=self.settings.label(reference.known_ns),
            bar_quality=bar.status.value,
            complete={
                fusion_table.PRICES: not bar.price_gaps(),
                fusion_table.SIDES: not bar.content_gaps(),
                fusion_table.BOOK: not bar.book_flow_gaps(),
            },
            stopped=tuple(stopped),
            costs=fusion_table.costs_text(self.costs[bar.symbol]),
            fingerprint=self.fingerprint,
            conditions=reference.context,
            events=frozenset(stream),
            degraded_events=frozenset(degraded),
            options_events=frozenset(options),
        )

    def on_events(self, source: str, events: Sequence[FlowEvent | StructureEvent | VolatilityEvent]) -> None:
        if self.error is not None:
            return
        try:
            for event in events:
                if isinstance(event, StructureEvent) and event.kind is StructureKind.NIVEAU:
                    continue  # an announcement of levels, not a market fact of its own
                observation = Observation(
                    event.event_id,
                    source,
                    event.kind.value,
                    None if event.sens is None else event.sens.value,
                    event.symbol,
                    event.at_ns + self.settings.close_grace_ns,
                    event.quality.value,
                )
                self._pending.append((event.at_ns, observation))
        except Exception as exc:  # noqa: BLE001 - the results never stop the bars
            self._failed(exc)

    def _write(self, outcomes: Sequence[Outcome]) -> None:
        if self._file is None:
            return
        names = [h.name for h in self.horizons]
        for outcome in outcomes:
            symbol = outcome.observation.symbol
            self.summary.add(outcome)
            record = outcome_to_dict(outcome, self.specs[symbol], self.settings.label)
            self._file.write(json.dumps(record, ensure_ascii=False) + "\n")
            row = self.fusion.outcome(outcome)
            if row is not None and self._fusion_file is not None:
                self._fusion_file.write(
                    fusion_table.csv_line(fusion_table.row_cells(row, self.dimensions, names))
                )
                self.fusion_rows += 1

    def close(self) -> list[str]:
        """The last days' results, the synthesis file; returns the lines of the final report."""
        try:
            if self.error is None:
                try:
                    self._flush()
                    self._write(self.collector.finish())
                except Exception as exc:  # noqa: BLE001 - same isolation as during the stream
                    self._failed(exc)
        finally:
            if self._file is not None:
                self._file.close()
                self._file = None
            if self._fusion_file is not None:
                self._fusion_file.close()
                self._fusion_file = None
        if self.error is not None:
            return [f"Résultats futurs arrêtés par une erreur interne : {self.error}"]
        observed = " ; ".join(f"{name} : {n}" for name, n in sorted(self.observed.items()))
        split = (
            f"Les mêmes résultats par condition de l'observation ({', '.join(self.dimensions)}) : "
            f"`{self.split_path.name}` (tableur, séparateur « ; »). {SPLIT_WARNING}"
        )
        self.synthesis_path.write_text(
            summary_markdown(
                self.summary,
                self.title,
                f"Observations suivies (connues pendant la séance régulière) : {observed or 'aucune'}.",
                [split],
            )
            + "\n",
            encoding="utf-8",
        )
        self.split_path.write_text(split_csv(self.summary), encoding="utf-8-sig", newline="")
        return [
            *outcome_summary_lines(self.summary, self.observed),
            f"Résultats détaillés (une ligne par observation et par horizon) : {self.path}",
            f"Synthèse par groupe d'observations et par horizon : {self.synthesis_path}",
            f"Résultats par période de la journée et par régime (tableur) : {self.split_path}",
            f"Table de fusion v1 ({self.fusion_rows} barre(s) de la séance, une ligne par barre : "
            "conditions de tous les moteurs, événements de la barre, résultats par horizon à part ; "
            f"empreinte des paramètres {self.fingerprint}) : {self.fusion_path}",
        ]


class _VolatilityOutput:
    """Volatility and market regime v1 of the bars: events printed, states, events and days appended to a
    JSON-lines file, day profiles stored as the reference of the next sessions (with ``mode``'s data).
    An error stops this engine only, never the bars, the other analyses nor the recording."""

    def __init__(
        self,
        cfg: FluxesConfig,
        settings: OrderFlowSettings,
        mode: DataMode,
        path: Path | None,
        *,
        quiet: bool,
        source: Mapping[str, object],
    ) -> None:
        self.folder = profiles_dir(cfg.paths.data_dir, mode)
        self.label = settings.label
        self.quiet = quiet
        self.source = dict(source)
        self.path = path
        self.error: str | None = None
        self.days: list[DayProfile] = []
        self.notes: list[str] = []
        self.engine = VolatilityEngine(
            settings.calendar,
            cfg.volatility,
            display_timezone=settings.display_timezone,
            close_grace_ns=settings.close_grace_ns,
            history=self._history,
        )
        self._file: TextIO | None = None
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            self._file = path.open("w", encoding="utf-8")

    def _history(self, root: str) -> list[DayProfile]:
        profiles, problems = load_profiles(self.folder, root)
        for problem in problems:
            print(f"  Profil de volatilité illisible, ignoré : {problem}", flush=True)
        return profiles

    def _failed(self, exc: Exception) -> None:
        self.error = f"{type(exc).__name__} : {exc}"
        print(
            f"  VOLATILITÉ v1 ARRÊTÉE (erreur interne {self.error}) : les barres, les autres analyses et "
            "l'enregistrement continuent ; signalez cette erreur.",
            flush=True,
        )

    def _record(self, record: dict[str, object]) -> None:
        if self._file is not None:
            self._file.write(json.dumps(record, ensure_ascii=False) + "\n")

    def _emit(self, events: Sequence[VolatilityEvent]) -> None:
        for event in events:
            if not self.quiet:
                print(volatility_event_line(event, self.label), flush=True)
            self._record(volatility_event_to_dict(event, self.label, self.source))

    def _day_closed(self, profile: DayProfile) -> None:
        self.days.append(profile)
        self._record(profile_to_dict(profile))
        self.notes.append(save_profile(self.folder, profile))

    def on_bar(self, bar: FlowBar, spec: InstrumentSpec) -> VolatilityStep | None:
        """The step of ``bar``; None once the engine is stopped."""
        if self.error is not None:
            return None
        try:
            step = self.engine.on_bar(bar, spec)
            self._record(volatility_state_to_dict(step.state, self.label))
            self._emit(step.events)
            if step.closed_day is not None:
                self._day_closed(step.closed_day)
            if self._file is not None:
                self._file.flush()
        except Exception as exc:  # noqa: BLE001 - the volatility never stops the bars nor the recording
            self._failed(exc)
            return None
        return step

    def finish(self) -> list[VolatilityEvent]:
        """End of the stream: the period under way and the last day are summarised, the day stored."""
        out: list[VolatilityEvent] = []
        if self.error is not None:
            return out
        try:
            for events, profile in self.engine.finish():
                self._emit(events)
                out.extend(events)
                if profile is not None:
                    self._day_closed(profile)
        except Exception as exc:  # noqa: BLE001 - same isolation as during the stream
            self._failed(exc)
        return out

    def close(self) -> None:
        if self._file is not None:
            self._file.close()
            self._file = None

    def report_lines(self, symbol: str) -> list[str]:
        engine = self.engine.engines.get(symbol)
        if engine is None:
            return []
        return [
            *volatility_summary_lines(engine),
            *(profile_line(day) for day in self.days if day.symbol == symbol),
        ]


class _BarOutput:
    """Prints each closed bar (one line) and appends it, footprint included, to a local JSON-lines file;
    then its analysis v1: events printed, analysis records appended to a second JSON-lines file; then
    its market structure v1: events printed, states and events appended to a third one, day summaries
    stored for the next days; then its volatility and regimes v1 (``_VolatilityOutput``); then, in a
    replay with ``--resultats``, the observations of the bar and of its events, with the conditions at
    its end. An error in an analysis stops that analysis only, never the bars nor the recording.
    ``keep``: also keep each bar's JSON form, to compare a replay with the live bars."""

    def __init__(
        self,
        engine: OrderFlowEngine,
        path: Path | None,
        *,
        quiet: bool,
        keep: bool = False,
        analysis: OrderFlowAnalysis | None = None,
        analysis_path: Path | None = None,
        source: dict[str, object] | None = None,
        structure: MarketStructure | None = None,
        structure_path: Path | None = None,
        days_folder: Path | None = None,
        outcomes: _OutcomeOutput | None = None,
        volatility: _VolatilityOutput | None = None,
        options: _OptionsFeed | None = None,
        cross: _CrossOutput | None = None,
    ) -> None:
        self.engine = engine
        self.path = path
        self.quiet = quiet
        self.bars = 0
        self.kept: list[dict[str, object]] | None = [] if keep else None
        self.analysis = analysis
        self.analysis_path = analysis_path if analysis is not None else None
        self.analysis_error: str | None = None
        self.source = source or {}
        self.structure = structure
        self.structure_path = structure_path if structure is not None else None
        self.structure_error: str | None = None
        self.days_folder = days_folder if structure is not None else None
        self.days: list[DaySummary] = []
        self.days_notes: list[str] = []
        self.outcomes = outcomes
        self.outcome_lines: list[str] = []
        self.volatility = volatility
        self.options = options
        self.cross = cross
        self._file = self._open(path)
        self._analysis_file = self._open(self.analysis_path)
        self._structure_file = self._open(self.structure_path)

    @staticmethod
    def _open(path: Path | None) -> TextIO | None:
        if path is None:
            return None
        path.parent.mkdir(parents=True, exist_ok=True)
        return path.open("w", encoding="utf-8")

    def __call__(self, bar: FlowBar) -> None:
        flow = self.engine.flows[bar.symbol]
        self.bars += 1
        if not self.quiet:
            print(bar_line(bar, flow.spec, self.engine.settings), flush=True)
        if self.analysis is not None and self.analysis_error is None:
            try:
                self._analysed(self.analysis.on_bar(bar, flow.spec))
            except Exception as exc:  # noqa: BLE001 - the analysis never stops the bars nor the recording
                self._analysis_failed(exc)
        structure: StructureState | None = None
        if self.structure is not None and self.structure_error is None:
            try:
                step = self.structure.on_bar(bar, flow.spec)
                structure = step.state
                self._structured(step)
            except Exception as exc:  # noqa: BLE001 - nor does the market structure
                self._structure_failed(exc)
        volatility: VolatilityState | None = None
        if self.volatility is not None:
            measured = self.volatility.on_bar(bar, flow.spec)
            if measured is not None:
                volatility = measured.state
                if self.outcomes is not None:
                    self.outcomes.on_events("volatilite", measured.events)
        options_context: Context = ()
        if self.options is not None:
            options_events = self.options.advance(bar.end_ns)
            if self.outcomes is not None:
                self.outcomes.on_options_events(options_events)
            options_context = self.options.context(bar.end_ns)
        cross_context: Context = ()
        if self.cross is not None:
            cross_context = self.cross.on_bar(bar, flow.spec)
        if self.outcomes is not None:
            context = _regime_context(volatility, structure) + options_context + cross_context
            self.outcomes.on_bar(bar, flow.spec, context, self._stopped())
        if self._file is None and self.kept is None:
            return
        line = json.dumps(bar_to_dict(bar, flow.spec, self.engine.settings), ensure_ascii=False)
        if self.kept is not None:
            self.kept.append(json.loads(line))  # read back as the live file is: lists, not tuples
        if self._file is not None:
            self._file.write(line + "\n")
            self._file.flush()

    def _stopped(self) -> list[str]:
        """Engines that are not running (absent, or stopped by an internal error): for the fusion table."""
        running = {
            "orderflow": self.analysis is not None and self.analysis_error is None,
            "structure": self.structure is not None and self.structure_error is None,
            "volatilite": self.volatility is not None and self.volatility.error is None,
            "options": self.options is not None and self.options.output.error is None,
            "intermarche": self.cross is not None and self.cross.error is None,
        }
        return [name for name, on in running.items() if not on]

    def _analysed(self, step: AnalysisStep) -> None:
        settings = self.engine.settings
        if self.outcomes is not None:
            self.outcomes.on_events("orderflow", step.events)
        if not self.quiet:
            for event in step.events:
                print(event_line(event, settings), flush=True)
            for revision in step.revisions:
                print(revision_line(revision, settings), flush=True)
        if self._analysis_file is not None:
            spec = self.engine.flows[step.bar.symbol].spec
            for record in analysis_to_records(step, spec, settings, self.source):
                self._analysis_file.write(json.dumps(record, ensure_ascii=False) + "\n")
            self._analysis_file.flush()

    def _analysis_failed(self, exc: Exception) -> None:
        self.analysis_error = f"{type(exc).__name__} : {exc}"
        print(
            f"  ANALYSE v1 ARRÊTÉE (erreur interne {self.analysis_error}) : les barres et l'enregistrement "
            "continuent ; signalez cette erreur.",
            flush=True,
        )

    def _structured(self, step: StructureStep) -> None:
        label = self.engine.settings.label
        if self.outcomes is not None:
            self.outcomes.on_events("structure", step.events)
        spec = self.engine.flows[step.state.symbol].spec
        if not self.quiet:
            for event in step.events:
                print(structure_event_line(event, label), flush=True)
        if self._structure_file is not None:
            records = [state_to_dict(step.state, spec, label)]
            records.extend(structure_event_to_dict(event, spec, label, self.source) for event in step.events)
            if step.closed_day is not None:
                records.append(summary_to_dict(step.closed_day, spec))
            for record in records:
                self._structure_file.write(json.dumps(record, ensure_ascii=False) + "\n")
            self._structure_file.flush()
        if step.closed_day is not None:
            self._day_closed(step.closed_day)

    def _day_closed(self, summary: DaySummary) -> None:
        self.days.append(summary)
        if self.days_folder is not None:
            self.days_notes.append(save_summary(self.days_folder, summary))

    def _structure_finished(self, events: Sequence[StructureEvent], summary: DaySummary | None) -> None:
        label = self.engine.settings.label
        for event in events:
            if not self.quiet:
                print(structure_event_line(event, label), flush=True)
            if self._structure_file is not None:
                spec = self.engine.flows[event.symbol].spec
                record = structure_event_to_dict(event, spec, label, self.source)
                self._structure_file.write(json.dumps(record, ensure_ascii=False) + "\n")
        if summary is not None:
            if self._structure_file is not None:
                spec = self.engine.flows[summary.symbol].spec
                self._structure_file.write(
                    json.dumps(summary_to_dict(summary, spec), ensure_ascii=False) + "\n"
                )
            self._day_closed(summary)

    def _structure_failed(self, exc: Exception) -> None:
        self.structure_error = f"{type(exc).__name__} : {exc}"
        print(
            f"  STRUCTURE DE MARCHÉ v1 ARRÊTÉE (erreur interne {self.structure_error}) : les barres, "
            "l'analyse order flow et l'enregistrement continuent ; signalez cette erreur.",
            flush=True,
        )

    def _finished(self, events: Sequence[FlowEvent]) -> None:
        settings = self.engine.settings
        for event in events:
            if not self.quiet:
                print(event_line(event, settings), flush=True)
            if self._analysis_file is not None:
                spec = self.engine.flows[event.symbol].spec
                record = event_to_dict(event, spec, settings, self.source)
                self._analysis_file.write(json.dumps(record, ensure_ascii=False) + "\n")

    def close(self) -> None:
        """End of the stream: the follow-ups still open are closed (undetermined), the period under way
        and the last trading day are summarised and stored, then the files are closed. What the end of
        the stream closes says nothing of the market (only that the stream stopped): never an
        observation of the results."""
        try:
            if self.analysis is not None and self.analysis_error is None:
                try:
                    self._finished(self.analysis.finish())
                except Exception as exc:  # noqa: BLE001 - same isolation as during the stream
                    self._analysis_failed(exc)
            if self.structure is not None and self.structure_error is None:
                try:
                    for events, summary in self.structure.finish():
                        self._structure_finished(events, summary)
                except Exception as exc:  # noqa: BLE001 - same isolation as during the stream
                    self._structure_failed(exc)
            if self.volatility is not None:
                self.volatility.finish()
            if self.options is not None:
                self.options.finish()
            if self.cross is not None:
                self.cross.finish()
            if self.outcomes is not None:
                self.outcome_lines = self.outcomes.close()
        finally:
            for handle in (self._file, self._analysis_file, self._structure_file):
                if handle is not None:
                    handle.close()
            self._file = self._analysis_file = self._structure_file = None
            if self.volatility is not None:
                self.volatility.close()
            if self.options is not None:
                self.options.output.close()
            if self.cross is not None:
                self.cross.close()


def _orderflow_settings(cfg: FluxesConfig, args: argparse.Namespace) -> OrderFlowSettings:
    return OrderFlowSettings.from_config(
        cfg.quality,
        cfg.sessions,
        cfg.general.runtime.display_timezone,
        bar_seconds=args.barre,
        book_near_ticks=cfg.orderflow.book_flow.near_best_ticks,
    )


def _market_structure(cfg: FluxesConfig, settings: OrderFlowSettings, mode: DataMode) -> MarketStructure:
    """The market-structure engine v1, with the stored day summaries of ``mode``'s data."""
    folder = days_dir(cfg.paths.data_dir, mode)

    def history(symbol: str) -> list[DaySummary]:
        summaries, problems = load_history(folder, symbol)
        for problem in problems:
            print(f"  Résumé de journée illisible, ignoré : {problem}", flush=True)
        return summaries

    return MarketStructure(
        settings.calendar,
        cfg.market_structure,
        display_timezone=settings.display_timezone,
        close_grace_ns=settings.close_grace_ns,
        history=history,
    )


def _orderflow_banner(settings: OrderFlowSettings) -> str:
    bar_s, grace_s = settings.bar_ns / NS_PER_S, settings.close_grace_ns / NS_PER_S
    return (
        f"Barres de {bar_s:g} s à l'heure source, closes {grace_s:g} s après leur fin ; carnet sur "
        f"{settings.book_levels} niveaux ; côté agresseur fourni par la plateforme (jamais estimé) ; "
        "analyse v1 (déséquilibres, absorption potentielle, liquidité), structure de marché v1 (niveaux, "
        "VWAP, sommets et creux, BOS/MSS, cassures, consolidations, régimes) et volatilité v1 (régimes "
        "classés aux mêmes heures des séances précédentes, volumes inhabituels, périodes de la journée) NON "
        "VALIDÉES STATISTIQUEMENT, paramètres de départ dans config/orderflow.yaml, "
        "config/market_structure.yaml et config/volatility.yaml ; aucune commande d'ordre n'existe dans "
        "FLUXES."
    )


def _orderflow_report(
    engine: OrderFlowEngine,
    stats: FeedStats,
    output: _BarOutput,
    busy: Sequence[tuple[int, int]] = (),
    after: Sequence[str] = (),
) -> None:
    """``busy``: when the FLUXES archive was being sealed (PC clock); ``after``: lines printed before
    the closing notice."""
    print()
    analyzers = output.analysis.analyzers if output.analysis is not None else {}
    structures = output.structure.engines if output.structure is not None else {}
    for symbol in sorted(engine.flows):
        print("\n".join(summary_lines(engine.flows[symbol], busy)))
        if symbol in analyzers:
            print("\n".join(analysis_summary_lines(analyzers[symbol])))
        if symbol in structures:
            print("\n".join(structure_summary_lines(structures[symbol])))
            for day in output.days:
                if day.symbol == symbol:
                    print(summary_line(day, engine.flows[symbol].spec))
        if output.volatility is not None:
            for line in output.volatility.report_lines(symbol):
                print(line)
    if output.options is not None:
        for line in output.options.report_lines():
            print(line)
    if output.cross is not None:
        for line in output.cross.report_lines():
            print(line)
    notes = [*output.days_notes, *(output.volatility.notes if output.volatility is not None else ())]
    for note in notes:
        print(note[:1].upper() + note[1:])
    if output.analysis_error is not None:
        print(f"Analyse v1 arrêtée en cours de flux par une erreur interne : {output.analysis_error}")
    if output.structure_error is not None:
        print(
            "Structure de marché v1 arrêtée en cours de flux par une erreur interne : "
            f"{output.structure_error}"
        )
    if output.volatility is not None and output.volatility.error is not None:
        print(f"Volatilité v1 arrêtée en cours de flux par une erreur interne : {output.volatility.error}")
    rejected = sum(stats.rejected.values())
    print(f"Lignes lues : {stats.lines} ; rejetées (non conformes au protocole) : {rejected}")
    for reason, count in stats.rejected.most_common(5):
        print(f"  {count} x {reason}")
    if engine.ignored:
        print("Messages ignorés : " + ", ".join(f"{n} {why}" for why, n in engine.ignored.most_common()))
    if stats.ignored:
        print(
            "Liaisons écartées (ni barres ni enregistrement) : "
            + ", ".join(f"{n} ligne(s), {why}" for why, n in stats.ignored.most_common())
        )
    if output.path is not None and output.bars:
        print(f"Barres détaillées (footprint compris) : {output.path}")
    if output.analysis_path is not None and output.bars:
        print(f"Analyse v1 détaillée (barres, événements, faits justificatifs) : {output.analysis_path}")
    if output.structure_path is not None and output.bars:
        print(
            "Structure de marché v1 détaillée (états par barre, événements, journées) : "
            f"{output.structure_path}"
        )
    if output.volatility is not None and output.volatility.path is not None and output.bars:
        print(
            "Volatilité et régimes v1 détaillés (états par barre, événements, journées) : "
            f"{output.volatility.path}"
        )
    for line in output.outcome_lines:
        print(line)
    for line in after:
        print(line)
    print("Ces résultats décrivent vos données de marché : usage personnel, ne pas les publier.")


def _compare_with_live(live_path: Path, replayed: list[dict[str, object]]) -> list[str]:
    """Bars of a replayed follow against the bars written live: identical but for their mode."""
    live = [json.loads(line) for line in live_path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def content(bar: dict[str, object]) -> dict[str, object]:
        return {key: value for key, value in bar.items() if key != "mode"}

    differing = [i for i, (a, b) in enumerate(zip(live, replayed, strict=False)) if content(a) != content(b)]
    head = f"Comparaison avec les barres du direct ({live_path.name}) : "
    if not differing and len(live) == len(replayed):
        return [head + f"{len(live)} barre(s) sur {len(live)} identiques (le champ « mode » mis à part)"]
    lines = [
        head + f"{len(live)} en direct, {len(replayed)} rejouée(s), {len(differing)} différente(s) parmi les "
        f"{min(len(live), len(replayed))} premières"
    ]
    if differing:
        i = differing[0]
        keys = sorted(
            k
            for k in content(live[i]).keys() | content(replayed[i]).keys()
            if live[i].get(k) != replayed[i].get(k)
        )
        lines.append(
            f"  première différence : barre {live[i].get('debut_local')}, champ(s) {', '.join(keys)}"
        )
    lines.append(
        "  Une version de FLUXES différente de celle du direct peut expliquer un écart ; sinon, signalez-le."
    )
    return lines


def cmd_orderflow_rejouer(args: argparse.Namespace) -> int:
    cfg = _setup(args)
    settings = _orderflow_settings(cfg, args)
    test_data = bool(args.donnees_de_test)
    archive = bridge_archive(
        cfg.paths.data_dir,
        mode=DataMode.SYNTHETIC_TEST if test_data else DataMode.LIVE,
        day=args.jour,
        run_id=args.enregistrement,
    )
    if archive.unsealed:
        print(
            f"{len(archive.unsealed)} segment(s) non scellé(s) ignoré(s) (enregistrement interrompu : "
            "son intégrité ne peut pas être vérifiée ; « fluxes sceller » les vérifie ligne par ligne et "
            "les scelle)."
        )
    if not archive.manifests:
        which = f" pour l'enregistrement {args.enregistrement}" if args.enregistrement else ""
        print(
            f"Aucune archive scellée de la passerelle Quantower{which} sous {cfg.paths.data_dir} : "
            "enregistrez d'abord une séance avec « fluxes orderflow suivre » (enregistrement actif par "
            "défaut) ou « fluxes quantower recette »."
        )
        return 1
    mode = DataMode.SYNTHETIC_TEST if test_data else DataMode.REPLAY
    suffix = args.enregistrement or args.jour or "tout"
    outcomes: _OutcomeOutput | None = None
    options: _OptionsFeed | None = None
    cross: _CrossOutput | None = None
    if args.resultats:
        mapping, monitor = _federgex_engine(cfg)
        days = sorted({manifest.parent.name for manifest in archive.manifests})
        options_output = _OptionsOutput(
            cfg,
            mapping,
            monitor,
            mode,
            None
            if args.sans_fichier
            else cfg.paths.report_dir / "options" / f"options_rejeu_es_{suffix}.jsonl",
            quiet=args.resume,
            source={
                "donnees": "FederGEX, archive brute FLUXES rejouée à côté des barres ES",
                "journees": days,
            },
        )
        options = _OptionsFeed(cfg, mapping, monitor, mode, days, options_output)
        cross = _CrossOutput(
            cfg,
            monitor,
            None
            if args.sans_fichier
            else cfg.paths.report_dir / "intermarche" / f"intermarche_rejeu_es_{suffix}.jsonl",
            quiet=args.resume,
        )
        options.listeners.append(cross.on_observation)
        outcomes = _OutcomeOutput(
            cfg,
            settings,
            cfg.paths.report_dir / "resultats",
            suffix,
            extra_dimensions=(*options_output.engine.context_names, *cross.engine.context_names),
        )
    engine = OrderFlowEngine(
        settings,
        cfg.instruments,
        data_mode=mode,
        symbols=args.symboles,
        on_trade=_trades_to(outcomes, cross),
    )
    folder = cfg.paths.report_dir / "orderflow"
    path = None if args.sans_fichier else folder / f"barres_rejeu_{suffix}.jsonl"
    analysis_path = None if args.sans_fichier else folder / f"analyse_rejeu_{suffix}.jsonl"
    live_path = (
        cfg.paths.report_dir / "orderflow" / f"barres_direct_{args.enregistrement}.jsonl"
        if args.enregistrement
        else None
    )
    compare = live_path is not None and live_path.is_file()
    source: dict[str, object] = {
        "donnees": "passerelle Quantower (connexion Rithmic), archive brute FLUXES rejouée",
        "enregistrement": args.enregistrement,
        "journee": args.jour,
        "flux_brut": "archivé localement : rejouable sur la fenêtre de l'événement",
    }
    output = _BarOutput(
        engine,
        path,
        quiet=args.resume,
        keep=compare,
        analysis=OrderFlowAnalysis(settings, cfg.orderflow),
        analysis_path=analysis_path,
        source=source,
        structure=_market_structure(cfg, settings, mode),
        structure_path=None
        if args.sans_fichier
        else cfg.paths.report_dir / "structure" / f"structure_rejeu_{suffix}.jsonl",
        days_folder=days_dir(cfg.paths.data_dir, mode),
        outcomes=outcomes,
        volatility=_VolatilityOutput(
            cfg,
            settings,
            mode,
            None
            if args.sans_fichier
            else cfg.paths.report_dir / "volatilite" / f"volatilite_rejeu_{suffix}.jsonl",
            quiet=args.resume,
            source=source,
        ),
        options=options,
        cross=cross,
    )
    print(f"Rejeu order flow : {len(archive.manifests)} segment(s) scellé(s), chacun vérifié avant lecture.")
    print(_orderflow_banner(settings))
    if options is not None:
        print(
            f"Contexte options (--resultats) : réponses FederGEX archivées des mêmes jours, lues au fil des "
            f"barres ; conditions du canal {cfg.options.context_channel} à la fin de chaque barre (moteurs "
            "options v1 NON VALIDÉS STATISTIQUEMENT, config/options.yaml) ; chaque événement options devient "
            "une observation de chaque symbole, connue à sa réception (heure du PC)."
        )
    if cross is not None:
        s = cfg.cross_market
        print(
            f"Contexte inter-marchés (--resultats) : niveaux du canal {s.context_channel} portés sur la "
            f"grille de chaque symbole par le rapport ES / spot mesuré sur les {s.window_minutes} dernières "
            "minutes (moteur inter-marchés v1 NON VALIDÉ STATISTIQUEMENT, config/cross_market.yaml) ; "
            "position de la clôture de chaque barre face au zéro gamma et aux niveaux majeurs, INDETERMINE "
            "quand la correspondance n'est pas OK."
        )
    try:
        stats = replay_orderflow(archive.manifests, engine, output)
    finally:
        output.close()
    busy = seal_intervals(archive.manifests)
    after: list[str] = []
    if args.enregistrement and busy:
        after.append(
            "Scellements de l'archive FLUXES pendant cet enregistrement (compression en arrière-plan) : "
            + ", ".join(
                f"{settings.label(a)} -> {settings.label(b)} ({(b - a) / NS_PER_S:.1f} s)" for a, b in busy
            )
        )
    if compare and live_path is not None and output.kept is not None:
        after.extend(_compare_with_live(live_path, output.kept))
    _orderflow_report(engine, stats, output, busy, after)
    return 0


@contextlib.contextmanager
def _ctrl_c_ignored() -> Iterator[None]:
    """Ctrl+C is ignored inside (main thread only): for the few seconds of a final seal, which an
    interruption would leave unverifiable, hence never replayed."""
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    previous = signal.signal(signal.SIGINT, signal.SIG_IGN)
    try:
        yield
    finally:
        signal.signal(signal.SIGINT, previous)


def _free_space(path: Path) -> str:
    folder = path
    while not folder.exists() and folder != folder.parent:
        folder = folder.parent
    try:
        return f"{shutil.disk_usage(folder).free / 1e9:.0f} Go libres"
    except OSError:
        return "espace libre inconnu"


def _seal_recording(recording: BridgeRecording | None) -> str | None:
    """Seal what was recorded; returns the error, if any (the report reads the archive from disk)."""
    if recording is None or recording.recorder is None:
        return None
    print("Scellement de l'archive brute (Ctrl+C est ignoré pendant ce temps)...", flush=True)
    with _ctrl_c_ignored():
        try:
            recording.close()
        except (FluxesError, OSError) as exc:
            return f"{type(exc).__name__} : {exc}"
    return None


def _recording_report(data_dir: Path, recording: BridgeRecording | None, error: str | None) -> None:
    if recording is None:
        print("Archive brute : désactivée pour ce suivi (--sans-enregistrement) : rien n'a été stocké.")
        return
    archive = bridge_archive(data_dir, mode=recording.data_mode, run_id=recording.run_id)
    if error is not None:
        print(f"Archive brute : ÉCHEC du scellement ({error}).")
    if not archive.manifests and not archive.unsealed:
        vendors = ", ".join(sorted(recording.not_recorded_vendors))
        why = f"aucune liaison Rithmic ; fournisseur(s) : {vendors}" if vendors else "aucune passerelle reçue"
        print(f"Archive brute : rien n'a été enregistré ({why}).")
        return
    compressed = 0
    for manifest_path in archive.manifests:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        compressed += manifest_path.with_name(manifest["segment"]).stat().st_size
    folders = sorted({str(m.parent) for m in (*archive.manifests, *archive.unsealed)})
    print(
        f"Archive brute {recording.run_id} : {len(archive.manifests)} segment(s) scellé(s), "
        f"{compressed / 1e6:.1f} Mo sur le disque, dans {', '.join(folders)}"
    )
    if archive.unsealed:
        print(
            f"  ATTENTION : {len(archive.unsealed)} segment(s) NON scellé(s) (intégrité non vérifiable, "
            "jamais rejoués ; « fluxes sceller » les vérifie ligne par ligne et les scelle) : "
            + ", ".join(p.name for p in archive.unsealed)
        )
    test = " --donnees-de-test" if recording.data_mode is DataMode.SYNTHETIC_TEST else ""
    command = f"uv run fluxes orderflow rejouer --enregistrement {recording.run_id}{test}"
    print(f"  Rejouer exactement ce suivi : {command}")


def cmd_orderflow_suivre(args: argparse.Namespace) -> int:
    cfg = _setup(args)
    settings = _orderflow_settings(cfg, args)
    qt = cfg.quantower
    port = args.port if args.port is not None else qt.bridge.port
    mode = DataMode.SYNTHETIC_TEST if args.donnees_de_test else DataMode.LIVE
    run_id = new_run_id(mode, time.time_ns())
    engine = OrderFlowEngine(settings, cfg.instruments, data_mode=mode, symbols=args.symboles)
    record = (bool(args.enregistrer) or qt.recording.default_enabled) and not args.sans_enregistrement
    recording = (
        open_bridge_recording(
            cfg.paths.data_dir, cfg.general.storage.raw, qt.recording, data_mode=mode, run_id=run_id
        )
        if record
        else None
    )
    folder = cfg.paths.report_dir / "orderflow"
    path = None if args.sans_fichier else folder / f"barres_direct_{run_id}.jsonl"
    source: dict[str, object] = {
        "donnees": "passerelle Quantower (connexion Rithmic), en direct",
        "enregistrement": run_id if record else None,
        "flux_brut": "archivé localement : rejouable sur la fenêtre de l'événement"
        if record
        else "non enregistré (--sans-enregistrement)",
    }
    output = _BarOutput(
        engine,
        path,
        quiet=False,
        analysis=OrderFlowAnalysis(settings, cfg.orderflow),
        analysis_path=None if args.sans_fichier else folder / f"analyse_direct_{run_id}.jsonl",
        source=source,
        structure=_market_structure(cfg, settings, mode),
        structure_path=None
        if args.sans_fichier
        else cfg.paths.report_dir / "structure" / f"structure_direct_{run_id}.jsonl",
        days_folder=days_dir(cfg.paths.data_dir, mode),
        volatility=_VolatilityOutput(
            cfg,
            settings,
            mode,
            None
            if args.sans_fichier
            else cfg.paths.report_dir / "volatilite" / f"volatilite_direct_{run_id}.jsonl",
            quiet=False,
            source=source,
        ),
    )
    print(
        f"Order flow en direct {run_id} : écoute sur 127.0.0.1:{port} pendant {args.duree:g} s "
        "(Ctrl+C pour arrêter)."
    )
    print(
        "Dans Quantower : lancez la stratégie « FLUXES - passerelle de donnees » sur ES ou MES avec ce port. "
        "Seules les liaisons d'une connexion Rithmic sont utilisées."
    )
    print(
        "Enregistrement brut : "
        + (
            f"ACTIVÉ, en local ({qt.recording.rights_reference or 'votre décision explicite'}) ; "
            f"{cfg.paths.data_dir} ({_free_space(cfg.paths.data_dir)}) ; --sans-enregistrement pour ne rien "
            "stocker"
            if record
            else "désactivé (rien n'est stocké)"
        )
    )
    print(_orderflow_banner(settings))
    stats = FeedStats()

    def event(text: str) -> None:
        print(f"  [{time.strftime('%H:%M:%S')}] {text}", flush=True)

    try:
        asyncio.run(
            follow_orderflow(
                qt.bridge,
                engine,
                duration_s=args.duree,
                on_bar=output,
                on_event=event,
                port=port,
                stats=stats,
                recording=recording,
            )
        )
    except KeyboardInterrupt:
        print("Arrêt demandé.")
        for bar in engine.flush():
            output(bar)
    finally:
        output.close()
        error = _seal_recording(recording)
    _orderflow_report(engine, stats, output)
    _recording_report(cfg.paths.data_dir, recording, error)
    return 0 if error is None else 1


# ----------------------------------------------------------------------------------- seance
_SEANCE_LABELS = {"federgex": "FederGEX", "orderflow": "ES/MES  "}
_CLOSE_MARGIN_S = 15.0
"""With an end time (16:00 by default, or --jusqua), the order flow collection runs this much longer so
that the last bar before the end closes by itself, its grace period included, even with a PC clock a
few seconds ahead. Stopped at the end time, that bar could be cut short: it would be partial, and so
would the session's high, low and last price that the next day uses."""


def _inventory_settings(cfg: FluxesConfig) -> InventorySettings:
    cash = cfg.sessions.us_cash_equities
    return InventorySettings(
        timezone=cash.timezone,
        session_start=cash.regular_session.start,
        session_end=cash.regular_session.end,
        federgex_channels=tuple(cfg.federgex.channels.enabled),
        federgex_max_gap_s=cfg.quality.feeds.federgex_snapshot.max_receive_gap_seconds,
        bridge_heartbeat_timeout_s=cfg.quantower.liveness.heartbeat_timeout_seconds,
        bridge_market_gap_s=cfg.quantower.acceptance.max_market_data_gap_seconds,
    )


def _inventory(cfg: FluxesConfig, day: date, mode: DataMode) -> tuple[DayInventory, Path]:
    inv = build_inventory(
        cfg.paths.data_dir,
        cfg.paths.report_dir,
        day,
        _inventory_settings(cfg),
        mode=mode,
        built_at_ns=time.time_ns(),
        fluxes_version=__version__,
    )
    return inv, write_inventory(inv, inventory_dir(cfg.paths.data_dir, mode))


_UNLOCKED_QUIET_S: Final = 600.0
"""A segment whose run left no lock file (FLUXES version without locks, or a writer whose seal
failed at ``close()``) is sealed only once unchanged for this long: a safety margin against
sealing a file that is still being written, not an analysis threshold."""


def _seal_interrupted(cfg: FluxesConfig, mode: DataMode) -> RecoveryReport:
    return seal_interrupted(
        cfg.paths.data_dir, mode, cfg.general.storage.raw.compression_on_seal, quiet_s=_UNLOCKED_QUIET_S
    )


def _recovery_lines(report: RecoveryReport, data_dir: Path, tz: str) -> list[str]:
    def rel(path: Path) -> str:
        try:
            return path.relative_to(data_dir).as_posix()
        except ValueError:
            return str(path)

    def hms(ns: int | None) -> str:
        return "?" if ns is None else f"{ns_to_zone(ns, tz):%H:%M:%S}"

    if report.nothing_found:
        return ["Archive : aucun segment laissé ouvert par une collecte interrompue."]
    lines = [
        "Archive : segments laissés ouverts par une collecte interrompue (coupure, plantage, arrêt forcé)"
    ]
    for item in report.sealed:
        lines.append(
            f"  SCELLÉ : {rel(item.segment)} - {item.records} ligne(s), chacune vérifiée, reçues de "
            f"{hms(item.first_ts_ns)} à {hms(item.last_ts_ns)} (New York)"
        )
        if item.cut_bytes:
            lines.append(
                f"    dernière ligne coupée par l'interruption ({item.cut_bytes} octet(s)) : mise de côté "
                "dans le fichier .corrupt-tail voisin, jamais utilisée"
            )
    for path in report.running:
        lines.append(f"  EN COURS : {rel(path)} - une collecte écrit encore dedans : laissé tel quel")
    for path in report.recent:
        lines.append(
            f"  RÉCENT : {rel(path)} - modifié il y a moins de {_UNLOCKED_QUIET_S / 60:g} min et sans verrou "
            "à interroger : laissé tel quel, relancez « fluxes sceller » plus tard"
        )
    for path, why in report.failed:
        lines.append(f"  ILLISIBLE : {rel(path)} - {why} : laissé tel quel, jamais utilisé")
    if report.sealed:
        lines.append(
            "  Les segments scellés sont lus comme les autres (inventaire, validations, rejeu) ; leur "
            "manifeste indique qu'ils ont été récupérés. Ce qui n'était pas encore écrit sur le disque au "
            "moment de la coupure manque : l'inventaire le montre comme un trou."
        )
    return lines


def cmd_sceller(args: argparse.Namespace) -> int:
    cfg = _setup(args)
    mode = DataMode.SYNTHETIC_TEST if args.donnees_de_test else DataMode.LIVE
    report = _seal_interrupted(cfg, mode)
    print("\n".join(_recovery_lines(report, cfg.paths.data_dir, cfg.sessions.us_cash_equities.timezone)))
    return 1 if report.failed else 0


def cmd_inventaire(args: argparse.Namespace) -> int:
    cfg = _setup(args)
    tz = cfg.sessions.us_cash_equities.timezone
    try:
        day = date.fromisoformat(args.jour) if args.jour else ns_to_zone(time.time_ns(), tz).date()
    except ValueError:
        print(f"Date invalide {args.jour!r} : AAAA-MM-JJ attendu (jour de New York).")
        return 1
    mode = DataMode.SYNTHETIC_TEST if args.donnees_de_test else DataMode.LIVE
    print(f"Lecture vérifiée des archives du {day.isoformat()} (chaque segment contre son manifeste)...")
    inv, path = _inventory(cfg, day, mode)
    print("\n".join(render_lines(inv)))
    print(f"Inventaire écrit : {path}")
    print("Cet inventaire décrit vos données : usage personnel, ne pas le publier.")
    return 0


def cmd_audit_donnees(args: argparse.Namespace) -> int:
    """Audit of the recorded data, source by source (docs/formulas/audit_donnees_v1.md): archived, exploitable
    and integrated, per day; read only, written to reports/audit/<date_heure>."""
    cfg = _setup(args)
    tz = cfg.sessions.us_cash_equities.timezone
    mode = DataMode.SYNTHETIC_TEST if args.donnees_de_test else DataMode.LIVE
    settings = _inventory_settings(cfg)
    try:
        days = (
            sorted({date.fromisoformat(d) for d in args.jours})
            if args.jours
            else data_audit.recorded_days(cfg.paths.data_dir, mode, settings.federgex_channels, tz)
        )
    except ValueError:
        print("Jour invalide : AAAA-MM-JJ attendu (jour de New York).")
        return 1
    if not days:
        print(f"Aucun segment scellé dans {cfg.paths.data_dir} : rien à auditer.")
        return 1
    mapping = load_mapping(cfg.paths.config_dir / cfg.federgex.mapping_file)
    audited = {kind: tuple(f for f, _ in fields) for kind, fields in data_audit_render.BRIDGE_FIELDS.items()}
    audits = []
    for day in days:
        started = time.monotonic()
        audits.append(
            data_audit.audit_day(
                cfg.paths.data_dir,
                cfg.paths.report_dir,
                day,
                settings,
                mapping,
                audited,
                mode=mode,
                built_at_ns=time.time_ns(),
                fluxes_version=__version__,
            )
        )
        print(f"  {day.isoformat()} lu en {time.monotonic() - started:.0f} s")
    integrated: dict[tuple[str, str], data_audit.IntegratedDay] = {}
    tables = "aucune table de fusion"
    if not args.sans_fusion:
        read = _read_fusion_rows(cfg, args.tables, "niveau intégré non mesuré")
        if read is not None:
            rows, tables = read
            wanted = {d.isoformat() for d in days}
            integrated = {k: v for k, v in data_audit.integrated(rows).items() if k[0] in wanted}
    for line in data_audit_render.console_lines(audits, integrated):
        print(line)
    command = "uv run fluxes audit donnees" + (" --jours " + " ".join(args.jours) if args.jours else "")
    now = time.time_ns()
    out = cfg.paths.report_dir / "audit" / ns_to_zone(now, tz).strftime("%Y-%m-%d_%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    files = {
        "1_audit_donnees.md": "\n".join(data_audit_render.report_lines(audits, integrated, mapping, command))
        + "\n",
        "audit_passerelle.csv": data_audit_render.bridge_csv(audits),
        "audit_passerelle_champs.csv": data_audit_render.fields_csv(audits),
        "audit_federgex.csv": data_audit_render.federgex_csv(audits),
        "audit_federgex_chemins.csv": data_audit_render.paths_csv(audits, mapping),
        "audit_integre.csv": data_audit_render.integrated_csv(integrated),
        "audit_registre.csv": data_audit_render.registry_csv(mapping),
    }
    for name, text in files.items():
        (out / name).write_text(text, encoding="utf-8-sig" if name.endswith(".csv") else "utf-8", newline="")
    provenance = {
        "commande": command,
        "jours": [d.isoformat() for d in days],
        "mode": mode.value,
        "tables_de_fusion": tables,
        "correspondance_federgex": mapping.mapping_version,
        "cree_utc": format_ns_iso(now),
        "version_code": _code_version(cfg.paths.project_root),
        "version_fluxes": __version__,
        "fichiers": [*files, "provenance.json"],
    }
    (out / "provenance.json").write_text(json.dumps(provenance, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print(f"Rapport (sur votre PC, exclu de Git ; usage personnel) : {out}")
    print("  " + " ; ".join(provenance["fichiers"]))
    return 0


RESEARCH_BARS_FILE: Final = "2_dimensions_par_barre.csv"


def _research_source(
    folder: Path, tz: str
) -> tuple[list[flow_dimensions.DimensionRow], dict[str, Any], int] | str:
    """The bars measured by an earlier ``fluxes recherche orderflow`` (its per-bar file), its provenance and
    the duration of its bars in seconds; or why they cannot be used (nothing is guessed or repaired)."""
    bars_path = folder / RESEARCH_BARS_FILE
    provenance_path = folder / "provenance.json"
    if not bars_path.is_file() or not provenance_path.is_file():
        return (
            f"Dossier sans barres mesurées : {folder} ({RESEARCH_BARS_FILE} et provenance.json attendus, "
            "écrits par « fluxes recherche orderflow »)."
        )
    try:
        source = json.loads(provenance_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return f"Provenance illisible ({provenance_path}) : {exc}"
    if not isinstance(source, dict):
        return f"Provenance illisible ({provenance_path}) : un objet JSON est attendu."
    if source.get("formule") != flow_dimensions.FORMULA_ID:
        return (
            f"Barres mesurées avec une autre formule ({source.get('formule')} ; celle de ce code : "
            f"{flow_dimensions.FORMULA_ID}) : relancez la mesure sans --barres."
        )
    raw = bars_path.read_bytes()
    recorded = source.get("sha256_par_barre")
    if recorded is not None and recorded != hashlib.sha256(raw).hexdigest():
        return f"{bars_path} a changé depuis sa mesure (empreinte différente) : il n'est pas repris."
    bar_s = source.get("barre_s")
    if bar_s is None:  # reports written before this field: "60 s, à l'heure source (...)"
        parameters = source.get("parametres")
        text = str(parameters.get("barre", "")) if isinstance(parameters, dict) else ""
        found = re.match(r"(\d+) s\b", text)
        bar_s = int(found.group(1)) if found else None
    if not isinstance(bar_s, int) or bar_s <= 0:
        return f"Durée des barres introuvable dans {provenance_path}."
    try:
        rows = flow_render.read_rows_csv(raw.decode("utf-8-sig"), tz)
    except (UnicodeDecodeError, ValueError) as exc:
        return f"{bars_path} illisible : {exc}"
    if len(rows) != source.get("barres"):
        return (
            f"{bars_path} : {len(rows)} barre(s) lue(s), {source.get('barres')} écrite(s) à la mesure : "
            "fichier incomplet ou modifié, il n'est pas repris."
        )
    return rows, source, bar_s


def cmd_recherche_orderflow(args: argparse.Namespace) -> int:
    """Phase 2 of the research directive (docs/formulas/dimensions_orderflow_v1.md): the 14 order-flow
    dimensions per bar of the regular session, from the bars of the order-flow engine v1 (unchanged)
    replayed over the sealed bridge archive, or taken back from the per-bar file of an earlier run
    (--barres); statistics with their controls (phase 3), report 2 and its tables in
    reports/recherche/<date_heure>. Read only: nothing is written to the engines or their tables."""
    cfg = _setup(args)
    tz = cfg.sessions.us_cash_equities.timezone
    try:
        wanted = sorted({date.fromisoformat(d) for d in args.jours}) if args.jours else None
    except ValueError:
        print("Jour invalide : AAAA-MM-JJ attendu (jour de New York).")
        return 1
    bar_s = round(args.barre)
    if bar_s != args.barre or bar_s <= 0 or 300 % bar_s:
        print("--barre : un nombre entier de secondes qui divise 5 minutes (ex. 60).")
        return 1
    if args.tirages < 100:
        print("--tirages : au moins 100 (défaut 5000).")
        return 1
    settings = _orderflow_settings(cfg, args)
    of = cfg.orderflow
    fingerprint = _engine_fingerprint(cfg, bar_s)
    source: dict[str, Any] | None = None
    if args.barres:
        loaded = _research_source(Path(args.barres), tz)
        if isinstance(loaded, str):
            print(loaded)
            return 1
        everything, source, source_bar_s = loaded
        if source_bar_s != bar_s:
            print(
                f"--barre {bar_s} : les barres reprises durent {source_bar_s} s ; relancez avec "
                f"--barre {source_bar_s}, ou sans --barres pour une nouvelle mesure."
            )
            return 1
        rows = [
            r
            for r in everything
            if (wanted is None or r.day in wanted) and (not args.symboles or r.symbol in args.symboles)
        ]
        segments, lines_read = source.get("segments"), source.get("lignes")
        print(
            f"Barres reprises de {args.barres} (mesurées le {source.get('cree_utc')} : {segments} segment(s) "
            f"scellé(s), {lines_read} lignes) : aucun rejeu ; {len(rows)} barre(s) de la séance régulière."
        )
        if not rows:
            print("Aucune barre de ces jours ou symboles dans le fichier repris : rien à mesurer.")
            return 1
        same = source.get("empreinte_moteurs") == fingerprint
        data = (
            f"Données : barres reprises de `{args.barres}`, mesurées le {source.get('cree_utc')} par "
            f"« {source.get('commande')} » ({segments} segment(s) scellé(s), {lines_read} lignes lues) : "
            f"aucun rejeu. {len(rows)} barres de la séance régulière. Les motifs d'absence des valeurs "
            "sont dans le rapport d'origine (le fichier par barre ne garde que les valeurs). Empreinte des "
            f"moteurs à la mesure : {source.get('empreinte_moteurs')} ; de votre configuration aujourd'hui : "
            f"{fingerprint}"
            + (" (identique)." if same else " : DIFFÉRENTE, ces barres restent celles de la mesure.")
        )
    else:
        test_data = bool(args.donnees_de_test)
        archive = bridge_archive(
            cfg.paths.data_dir, mode=DataMode.SYNTHETIC_TEST if test_data else DataMode.LIVE
        )
        manifests = archive.manifests
        if wanted is not None:  # UTC folders: the regular session of a New York day lies in the same date
            names = {d.isoformat() for d in wanted}
            manifests = tuple(m for m in manifests if m.parent.name in names)
        if not manifests:
            print(
                f"Aucune archive scellée de la passerelle Quantower sous {cfg.paths.data_dir} : rien à "
                "mesurer."
            )
            return 1
        engine = OrderFlowEngine(
            settings,
            cfg.instruments,
            data_mode=DataMode.SYNTHETIC_TEST if test_data else DataMode.REPLAY,
            symbols=args.symboles,
        )
        tracker = flow_dimensions.DimensionTracker(
            flow_dimensions.DimensionSettings(
                bar_ns=settings.bar_ns,
                calendar=settings.calendar,
                book_levels=settings.book_levels,
                run_gap_ns=of.moves.run_gap_ms * NS_PER_MS,
                range_bars=of.moves.range_bars,
                baseline_bars=of.baseline_bars,
                min_snapshots=of.dom.min_snapshots,
            )
        )
        rows = []

        def on_bar(bar: FlowBar) -> None:
            row = tracker.add(bar)
            if row is not None and (wanted is None or row.day in wanted):
                rows.append(row)

        print(
            f"Rejeu du moteur order flow v1 (inchangé) sur {len(manifests)} segment(s) scellé(s), chacun "
            f"vérifié avant lecture ; barres de {bar_s} s ; mesures des 14 dimensions sur la séance "
            "régulière."
        )
        started = time.monotonic()
        feed = replay_orderflow(manifests, engine, on_bar)
        segments, lines_read = len(manifests), feed.lines
        print(
            f"  lu en {time.monotonic() - started:.0f} s : {feed.lines} lignes, "
            f"{sum(feed.rejected.values())} rejetée(s) ; {len(rows)} barre(s) de la séance régulière."
        )
        if not rows:
            print("Aucune barre de la séance régulière dans ces archives : rien à mesurer.")
            return 1
        data = (
            f"Données : barres du moteur order flow v1 rejoué sur {len(manifests)} segment(s) scellé(s) de "
            f"la passerelle ; {feed.lines} lignes lues, {sum(feed.rejected.values())} rejetée(s) par le "
            f"contrôle strict ; {len(rows)} barres de la séance régulière ; "
            f"{sum(tracker.skipped.values())} barre(s) hors séance régulière ignorée(s). Empreinte des "
            "moteurs de votre configuration : "
            f"{fingerprint} (cette commande ne la change pas : elle ne touche ni aux moteurs, ni à leurs "
            "tables)."
        )
    windows = [settings.calendar.rth_window(day) for day in sorted({r.day for r in rows})]
    stats_settings = flow_stats.StatsSettings(
        bar_seconds=bar_s,
        bars_per_session=max(end - start for start, end in windows) // settings.bar_ns,  # early closes
        horizons_bars=(1, *(minutes * 60 // bar_s for minutes in (5, 15, 60))),
        draws=args.tirages,
        seed=args.graine,
        reaction_multiple=of.dom.pressure_multiple,
        baseline_bars=of.baseline_bars,
        hour_window=max(1, 120 // bar_s),
    )
    started = time.monotonic()
    result = flow_stats.run_statistics(rows, stats_settings)
    print(f"  statistiques en {time.monotonic() - started:.0f} s ({result.tests} tests, et leurs contrôles).")
    for line in flow_render.console_lines(rows, result, stats_settings):
        print(line)
    command = "uv run fluxes recherche orderflow"
    if args.barres:
        command += f" --barres {args.barres}"
    if args.jours:
        command += " --jours " + " ".join(args.jours)
    if args.symboles:
        command += " --symboles " + " ".join(args.symboles)
    if bar_s != 60:
        command += f" --barre {bar_s}"
    if args.tirages != 5000 or args.graine != 20261213:
        command += f" --tirages {args.tirages} --graine {args.graine}"
    parameters = {
        "barre": f"{bar_s} s, à l'heure source (moteur order flow v1)",
        "horizons": ", ".join(stats_settings.horizon_label(h) for h in stats_settings.horizons_bars),
        "flux du carnet": f"à {of.book_flow.near_best_ticks} ticks au plus du meilleur prix (book_flow)",
        "niveaux du carnet": f"{settings.book_levels} au plus (moteur) ; nombre réellement reçu mesuré",
        "instantanés par barre": f"au moins {of.dom.min_snapshots} (dom.min_snapshots)",
        "suites agressives": f"au plus {of.moves.run_gap_ms} ms entre deux transactions (moves.run_gap_ms)",
        "épuisement": f"plus haut / plus bas des {of.moves.range_bars} barres précédentes, médiane des "
        f"{of.baseline_bars} barres précédentes (moves.range_bars, baseline_bars)",
        "réactions": f"|X| >= {of.dom.pressure_multiple:g} x médiane de |X| sur les {of.baseline_bars} "
        "barres précédentes de la séance (dom.pressure_multiple, baseline_bars)",
        "contrôle de l'heure": f"moyenne des mêmes minutes (± {stats_settings.hour_window} barre(s)) des "
        "autres séances",
        "tirages": f"{args.tirages} (placebo et intervalles), graine {args.graine}",
    }
    header = [f"Commande : `{command}`", "", data]
    now = time.time_ns()
    stamp = ns_to_zone(now, tz).strftime("%Y-%m-%d_%H%M%S")
    out = cfg.paths.report_dir / "recherche" / stamp
    copy = 1
    while out.exists():  # two runs in the same second: never write over an earlier report
        copy += 1
        out = cfg.paths.report_dir / "recherche" / f"{stamp}_{copy}"
    out.mkdir(parents=True)
    files = {
        "2_dimensions_orderflow.md": "\n".join(
            flow_render.report_lines(rows, result, stats_settings, parameters, header)
        )
        + "\n",
        RESEARCH_BARS_FILE: flow_render.rows_csv(rows, tz),
        "2_variables.csv": flow_render.variables_csv(result),
        "2_liens_futurs.csv": flow_render.links_csv(result, stats_settings),
        "2_evenements.csv": flow_render.events_csv(result, stats_settings),
        "2_controle_mesure.csv": flow_render.checks_csv(result),
    }
    for name, text in files.items():
        (out / name).write_text(text, encoding="utf-8-sig" if name.endswith(".csv") else "utf-8", newline="")
    provenance: dict[str, Any] = {
        "commande": command,
        "formule": flow_dimensions.FORMULA_ID,
        "jours": sorted({r.day.isoformat() for r in rows}),
        "symboles": sorted({r.symbol for r in rows}),
        "segments": segments,
        "lignes": lines_read,
        "barres": len(rows),
        "barre_s": bar_s,
        "sha256_par_barre": hashlib.sha256((out / RESEARCH_BARS_FILE).read_bytes()).hexdigest(),
        "tirages": args.tirages,
        "graine": args.graine,
        "empreinte_moteurs": fingerprint,
        "parametres": parameters,
        "cree_utc": format_ns_iso(now),
        "version_code": _code_version(cfg.paths.project_root),
        "version_fluxes": __version__,
        "fichiers": [*files, "provenance.json"],
    }
    if source is not None:
        provenance["source_barres"] = {
            "dossier": str(args.barres),
            **{
                key: source.get(key)
                for key in ("commande", "cree_utc", "empreinte_moteurs", "version_code", "sha256_par_barre")
            },
        }
    (out / "provenance.json").write_text(json.dumps(provenance, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print(f"Rapport (sur votre PC, exclu de Git ; usage personnel) : {out}")
    print("  " + " ; ".join(provenance["fichiers"]))
    return 0


def _clock_check(measure: clock_check.ClockMeasure, max_ms: float, *, accept: bool) -> preflight.Check:
    verdict = clock_check.clock_verdict(measure, int(max_ms * NS_PER_MS))
    text = f"{clock_check.describe(measure)} ; tolérance {max_ms:g} ms (config/quality.yaml)"
    status = preflight.CheckStatus
    if verdict is clock_check.ClockVerdict.DANS_LA_TOLERANCE:
        return preflight.Check("Horloge du PC", status.OK, text)
    if verdict is clock_check.ClockVerdict.HORS_TOLERANCE and not accept:
        return preflight.Check(
            "Horloge du PC",
            status.BLOQUANT,
            f"{text} : dans un PowerShell administrateur, « w32tm /resync », puis relancez (ou relancez "
            "avec --malgre-horloge : l'écart sera inscrit au bilan).",
        )
    if verdict is clock_check.ClockVerdict.NON_MESURE:
        return preflight.Check("Horloge du PC", status.ATTENTION, text + " : écart inconnu, noté au bilan")
    return preflight.Check("Horloge du PC", status.ATTENTION, text + " : noté au bilan")


def _measure_clock(cfg: FluxesConfig, enabled: bool) -> clock_check.ClockMeasure | None:
    server = cfg.general.session_collection.clock_reference_server
    if not enabled or server is None:
        return None
    return clock_check.measure_clock_offset(server)


def _child_argv(*parts: str) -> tuple[str, ...]:
    return (sys.executable, "-m", "fluxes.cli", *parts)


def _seance_specs(
    cfg: FluxesConfig,
    args: argparse.Namespace,
    folder: Path,
    seance_id: str,
    duration_s: float,
    close_margin_s: float = 0.0,
) -> list[ChildSpec]:
    specs: list[ChildSpec] = []
    duration = f"{duration_s:.0f}"
    if not args.sans_federgex:
        specs.append(
            ChildSpec(
                "federgex",
                _SEANCE_LABELS["federgex"],
                _child_argv("federgex", "suivre", "--duree", duration, "--calme"),
                folder / f"{seance_id}_federgex.log",
            )
        )
    if not args.sans_orderflow:
        port = args.port if args.port is not None else cfg.quantower.bridge.port
        extra: list[str] = ["--port", str(port), "--barre", f"{args.barre:g}"]
        if args.symboles:
            extra += ["--symboles", *args.symboles]
        if args.donnees_de_test:
            extra.append("--donnees-de-test")
        specs.append(
            ChildSpec(
                "orderflow",
                _SEANCE_LABELS["orderflow"],
                _child_argv("orderflow", "suivre", "--duree", f"{duration_s + close_margin_s:.0f}", *extra),
                folder / f"{seance_id}_orderflow.log",
            )
        )
    return specs


def _bilan_lines(
    seance_id: str,
    tz: str,
    started_ns: int,
    end_ns: int,
    checks: Sequence[preflight.Check],
    clocks: tuple[clock_check.ClockMeasure | None, clock_check.ClockMeasure | None],
    outcome: SessionOutcome,
    inv: DayInventory,
    inventory_path: Path,
    root: Path,
) -> list[str]:
    def hms(ns: int) -> str:
        return ns_to_zone(ns, tz).strftime("%H:%M:%S")

    def rel(path: Path) -> str:
        try:
            return path.relative_to(root).as_posix()
        except ValueError:
            return str(path)

    lines = [
        f"Bilan de la séance {seance_id} - {inv.day} (heures de New York)",
        f"Collecte lancée à {hms(started_ns)}, fin prévue à {hms(end_ns)}"
        + (" ; arrêtée par Ctrl+C" if outcome.interrupted else ""),
        "Contrôles avant départ :",
        *(f"  [{c.status.value}] {c.name} : {c.detail}" for c in checks),
    ]
    start_clock, end_clock = clocks
    if start_clock is not None or end_clock is not None:
        lines.append(
            "Horloge du PC : au départ "
            + (clock_check.describe(start_clock) if start_clock else "non mesurée")
            + " ; à la fin "
            + (clock_check.describe(end_clock) if end_clock else "non mesurée")
        )
    lines.append("Collectes :")
    for child in outcome.children:
        spec = child.spec
        ended = hms(child.ended_ns) if child.ended_ns is not None else "?"
        state = "terminée normalement" if child.clean else "INCIDENT"
        detail = f"code {child.returncode}"
        if child.stopped_early:
            detail += ", arrêtée AVANT l'heure prévue"
        if child.forced:
            detail += ", arrêt FORCÉ après le délai de grâce (dernier segment laissé ouvert)"
        lines.append(
            f"  {spec.label.strip()} ({' '.join(spec.argv[3:5])}) : {state} à {ended} ({detail}) ; "
            f"journal complet : {rel(spec.log_path)}"
        )
        if not child.clean and child.tail:
            lines += [f"      | {line}" for line in list(child.tail)[-8:]]
    lines += render_lines(inv)
    lines.append(f"Inventaire (pour la recherche) : {rel(inventory_path)}")
    lines.append("Ce bilan décrit vos données : usage personnel, ne pas le publier.")
    return lines


def cmd_seance(args: argparse.Namespace) -> int:
    cfg = _setup(args)
    tz = cfg.sessions.us_cash_equities.timezone
    test = bool(args.donnees_de_test)
    if test and not args.sans_federgex:
        print("--donnees-de-test : FederGEX n'a pas de données de test ; ajoutez --sans-federgex.")
        return 1
    if args.sans_federgex and args.sans_orderflow:
        print("Rien à collecter : --sans-federgex et --sans-orderflow ensemble.")
        return 1
    mode = DataMode.SYNTHETIC_TEST if test else DataMode.LIVE
    now = time.time_ns()
    if args.duree is not None:
        if args.duree <= 0:
            print("--duree : un nombre de secondes positif est attendu.")
            return 1
        end_ns = now + int(args.duree * NS_PER_S)
    else:
        hhmm = args.jusqua or cfg.sessions.us_cash_equities.regular_session.end
        end_ns = preflight.end_of_day_ns(now, hhmm, tz)
        if end_ns - now < 60 * NS_PER_S:
            print(
                f"Fin prévue à {hhmm} (New York) : déjà passée ou dans moins d'une minute. Pour une autre "
                "heure : --jusqua HH:MM ; pour une durée : --duree SECONDES."
            )
            return 1
    day = ns_to_zone(now, tz).date()
    hours = (end_ns - now) / preflight.NS_PER_HOUR
    qt = cfg.quantower
    port = args.port if args.port is not None else qt.bridge.port
    margin_s = 0.0 if args.duree is not None or args.sans_orderflow else _CLOSE_MARGIN_S
    margin = (
        f" (order flow : {margin_s:g} s de plus, pour que la dernière barre se ferme d'elle-même)"
        if margin_s
        else ""
    )
    print(
        f"Séance du {day.isoformat()} : collecte jusqu'à {ns_to_zone(end_ns, tz):%H:%M} (New York){margin}, "
        f"soit {hours:.2f} h. Aucune commande d'ordre n'existe dans FLUXES."
    )
    print("Contrôles avant départ...")
    checks: list[preflight.Check] = []
    if not args.sans_federgex:
        injection = key_injection_from_env(os.environ)
        present = (
            injection != "client"
            or load_secrets(cfg.paths.project_root).presence()["FLUXES_FEDERGEX_API_KEY"]
        )
        checks.append(preflight.check_secret(present, "FLUXES_FEDERGEX_API_KEY"))
    if not args.sans_orderflow:
        checks.append(preflight.check_port(qt.bridge.host, port))
    clock_start = _measure_clock(cfg, not args.sans_horloge)
    if clock_start is not None:
        checks.append(
            _clock_check(clock_start, cfg.quality.clock.max_abs_skew_ms, accept=bool(args.malgre_horloge))
        )
    streams = [(Source.FEDERGEX, ch) for ch in ([] if args.sans_federgex else cfg.federgex.channels.enabled)]
    if not args.sans_orderflow:
        streams.append((Source.QUANTOWER, "bridge"))
    checks.append(
        preflight.check_disk(
            cfg.paths.data_dir,
            streams,
            hours=hours,
            max_segment_bytes=cfg.general.storage.raw.max_segment_mb * 1024 * 1024,
            mode=mode,
        )
    )
    for check in checks:
        print(f"  [{check.status.value}] {check.name} : {check.detail}")
    if preflight.blocking(checks):
        print("Séance NON lancée : corrigez ce qui est BLOQUANT ci-dessus, puis relancez la même commande.")
        return 1
    seance_id = new_run_id(mode, now)
    folder = cfg.paths.report_dir / "seance" / day.isoformat()
    if not args.sans_orderflow:
        print(
            "Dans Quantower : la stratégie « FLUXES - passerelle de donnees » doit tourner sur ES (et MES) "
            f"avec le port {port}."
        )
    print(
        f"Séance {seance_id} : les collectes démarrent (journaux complets dans {folder}). Ctrl+C arrête "
        "proprement les deux ; sinon elles s'arrêtent seules à l'heure prévue."
    )
    supervisor = Supervisor(
        _seance_specs(cfg, args, folder, seance_id, (end_ns - time.time_ns()) / NS_PER_S, margin_s),
        end_ns=end_ns,
        out=lambda text: print(text, flush=True),
        stamp=lambda ns: ns_to_zone(ns, tz).strftime("%H:%M:%S"),
        grace_s=cfg.general.session_collection.grace_seconds,
        cwd=cfg.paths.project_root,
    )
    outcome = supervisor.run()
    clock_end = _measure_clock(cfg, not args.sans_horloge)
    try:  # a collection stopped by force, or an earlier one cut by a power failure
        recovery = _seal_interrupted(cfg, mode)
    except Exception as exc:  # noqa: BLE001 - never costs the inventory and the bilan
        print(
            f"Archive : scellement des segments interrompus impossible ({exc}) ; « fluxes sceller » "
            "plus tard."
        )
    else:
        if not recovery.nothing_found:
            print("\n".join(_recovery_lines(recovery, cfg.paths.data_dir, tz)), flush=True)
    print("Inventaire du jour (lecture vérifiée des archives)...", flush=True)
    inv, inventory_path = _inventory(cfg, day, mode)
    lines = _bilan_lines(
        seance_id,
        tz,
        now,
        end_ns,
        checks,
        (clock_start, clock_end),
        outcome,
        inv,
        inventory_path,
        cfg.paths.project_root,
    )
    bilan = folder / f"bilan_{seance_id}.md"
    bilan.parent.mkdir(parents=True, exist_ok=True)
    bilan.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print()
    print("\n".join(lines))
    print(f"Bilan écrit : {bilan}")
    _day_validations(args, day, test)
    return 0 if all(child.clean for child in outcome.children) else 1


def _day_validations(args: argparse.Namespace, day: date, test: bool) -> None:
    """After the bilan: the checks of the options engines and, when ES was collected, of the
    cross-market mapping, on the day just archived (read-only, the same as « fluxes valider »). A check
    that fails is reported and never costs the bilan, already written."""
    if test or args.sans_federgex:
        return  # both checks need FederGEX answers, which have no test data
    jour = day.isoformat()
    runs: list[tuple[str, Callable[[argparse.Namespace], int], argparse.Namespace]] = [
        (
            "options",
            cmd_valider_options,
            argparse.Namespace(canaux=None, jour=jour, sans_fichier=False, donnees_de_test=False),
        )
    ]
    if not args.sans_orderflow:
        runs.append(
            (
                "intermarche",
                cmd_valider_intermarche,
                argparse.Namespace(
                    jour=jour,
                    symboles=args.symboles,
                    barre=args.barre,
                    sans_fichier=False,
                    donnees_de_test=False,
                ),
            )
        )
    print()
    print("Validations du jour sur vos données réelles (lecture seule, quelques minutes)...", flush=True)
    for name, command, namespace in runs:
        print()
        try:
            command(namespace)
        except Exception as exc:  # noqa: BLE001 - the session and its bilan are already done
            print(
                f"Validation {name} du jour impossible ({type(exc).__name__} : {exc}) : relancez "
                f"« uv run fluxes valider {name} --jour {jour} »."
            )


# ------------------------------------------------------------------------------- conformite
_LARGEUR = 46


# ------------------------------------------------------------------------------- valider
def cmd_valider_options(args: argparse.Namespace) -> int:
    """Checks of the options engines v1 on the archived REAL FederGEX responses (read-only)."""
    cfg = _setup(args)
    mapping, settings = _federgex_engine(cfg)
    channels: list[str] = args.canaux or list(cfg.federgex.channels.enabled)
    folder = None if args.sans_fichier else cfg.paths.report_dir / "validation"
    print(
        f"Validation des moteurs options sur l'archive FederGEX ({', '.join(channels)}"
        f"{f', journée {args.jour}' if args.jour else ', toutes les journées'}) : lecture seule, deux passes."
    )
    report = options_validation(
        cfg,
        mapping,
        settings,
        channels=channels,
        day=args.jour,
        test_data=bool(args.donnees_de_test),
        folder=folder,
    )
    for line in report.lines:
        print(line)
    return 0 if report.found else 1


def cmd_valider_intermarche(args: argparse.Namespace) -> int:
    """Measures of the cross-market mapping v1 on the recorded ES stream and the archived FederGEX
    responses of the same days (read-only)."""
    cfg = _setup(args)
    mapping, monitor = _federgex_engine(cfg)
    folder = None if args.sans_fichier else cfg.paths.report_dir / "validation"
    print(
        "Validation du moteur inter-marchés sur vos enregistrements ES et FederGEX "
        f"({f'journée {args.jour}' if args.jour else 'toutes les journées'}) : lecture seule."
    )
    report = cross_market_validation(
        cfg,
        mapping,
        monitor,
        day=args.jour,
        symbols=args.symboles,
        test_data=bool(args.donnees_de_test),
        folder=folder,
        bar_seconds=args.barre,
    )
    for line in report.lines:
        print(line)
    return 0 if report.found else 1


# -------------------------------------------------------------------------------- confluences
def _confluence_vocabulary(cfg: FluxesConfig) -> Vocabulary:
    """What a confluence may refer to: the conditions of the common replay with their known values, its
    events, its horizons, the futures instruments."""
    values: dict[str, frozenset[str]] = {
        "periode": frozenset({*(p.name for p in cfg.volatility.periods), _OUTSIDE_PERIODS}),
        **{d.value: frozenset(VOLATILITY_LABELS[d]) for d in Dimension},
        "structure": frozenset(t.value for t in Trend),
        "regime_structure": frozenset(r.value for r in Regime),
        **options_context_values(cfg.options),
        **cross_context_values(),
    }
    return Vocabulary(
        values=values,
        event_kinds={
            "orderflow": frozenset(k.value for k in FlowEventKind),
            "structure": frozenset(k.value for k in StructureKind if k is not StructureKind.NIVEAU),
            "volatilite": frozenset(k.value for k in VolatilityKind),
        },
        sens={
            # orderflow: the aggressors' side, the way of the price or the side of the book, per kind
            # (orderflow.kinds.EVENT_SENS); structure and volatility: the way of the price
            **{f"orderflow/{kind}": frozenset(sides) for kind, sides in FLOW_EVENT_SENS.items()},
            "structure": frozenset({Sens.HAUSSE, Sens.BAISSE}),
            "volatilite": frozenset({Sens.HAUSSE, Sens.BAISSE}),
        },
        horizons=tuple(h.name for h in horizons_from(cfg.horizons)),
        instruments=frozenset(
            spec.root for spec in cfg.instruments.values() if spec.kind is InstrumentKind.FUTURE
        ),
        options_events=_options_event_vocabulary(cfg),
    )


def _options_event_vocabulary(cfg: FluxesConfig) -> dict[str, dict[str, frozenset[str]]]:
    """confluences_v2: per source ``<engine> <CHANNEL>`` of the FederGEX channels FLUXES follows (``enabled``:
    the event of a channel never polled is never known absent), the kinds of event its options engine can
    give, with their sens (the engines' own list)."""
    kinds = options_event_kinds(cfg.options)
    channels = sorted(set(cfg.federgex.channels.enabled))
    return {f"{engine} {channel}": kinds[engine] for engine in kinds for channel in channels}


def _position_pricing(cfg: FluxesConfig, instrument: str, position: str) -> PositionPricing:
    """The position judged (confluences_v2, laboratory, discovery): one contract of ``position``, with its
    commission and slippage and the risk stop of the risk policy, on the grid of ticks of ``instrument``,
    whose rows give the entry and the move."""
    by_root = {spec.root: spec for spec in cfg.instruments.values()}
    signal, judged = by_root.get(instrument), by_root.get(position)
    if signal is None or judged is None:
        raise ConfigurationError(f"{instrument} ou {position} absent de config/instruments.yaml")
    if signal.tick_size is None or signal.tick_size != judged.tick_size:
        raise ConfigurationError(
            f"{position} n'a pas la grille de cotation de {instrument} ({judged.tick_size} contre "
            f"{signal.tick_size}) : un mouvement en ticks ne se transpose pas"
        )
    costs = cost_assumption(cfg.costs, cfg.horizons, judged)
    limit = cfg.risk_policy.internal_limits.max_risk_per_trade_usd
    stop = None if limit is None else risk_stop_ticks(costs, limit)
    return PositionPricing.of(costs, stop, limit)


def _read_register(path: Path) -> tuple[list[Frozen], list[str]]:
    """The frozen confluences, each checked against its seal; the problems refuse the whole register."""
    if not path.is_file():
        return [], []
    frozen: list[Frozen] = []
    problems: list[str] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            problems.append(f"ligne {number} : vide (le registre n'a que des lignes écrites au gel)")
            continue
        try:
            frozen.append(frozen_from_dict(json.loads(line)))
        except ValueError as exc:  # json.JSONDecodeError included
            problems.append(f"ligne {number} : {exc}")
    if not problems:
        problems = chain_problems(frozen)
    return frozen, problems


def cmd_confluences_geler(args: argparse.Namespace) -> int:
    """Freeze the candidate confluences of the user's file: appended to the register with their seal, the
    parameters fingerprint and the date; judged only on the sessions after that date."""
    cfg = _setup(args)
    settings = cfg.confluences
    root = cfg.paths.project_root
    path = Path(args.fichier) if args.fichier else root / settings.candidates_file
    register_path = root / settings.register_file
    if not path.is_file():
        print(
            f"Aucun fichier de confluences candidates : {path}. Copiez l'exemple "
            "research/confluences_exemple.yaml à cet endroit, écrivez vos confluences avec leur hypothèse, "
            "puis relancez « fluxes confluences geler »."
        )
        return 1
    try:
        raw = load_yaml_file(path)
    except ConfigurationError as exc:
        print(f"Fichier des confluences illisible : {exc}")
        return 1
    items = raw.get("confluences") if isinstance(raw, Mapping) else None
    if not isinstance(items, list) or not items:
        print(f"{path} : une liste « confluences: » est attendue (voir research/confluences_exemple.yaml).")
        return 1
    register, problems = _read_register(register_path)
    if problems:
        print(f"Registre des confluences gelées refusé ({register_path}) : rien n'est gelé.")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    vocabulary = _confluence_vocabulary(cfg)
    known = {f.confluence.confluence_id: f for f in register}
    errors: list[str] = []
    new: dict[str, object] = {}
    unchanged: list[Frozen] = []
    candidates = []
    pricing: dict[str, PositionPricing] = {}
    for number, item in enumerate(items, start=1):
        try:
            confluence = parse_confluence(item, settings.default_evaluation_days, cfg.discovery.position)
        except ValueError as exc:
            errors.append(f"confluence n° {number} : {exc}")
            continue
        found = confluence_problems(confluence, vocabulary, settings)
        name = confluence.confluence_id
        if not found and confluence.position is not None:
            try:
                pricing[name] = _position_pricing(cfg, confluence.instrument, confluence.position)
            except (ConfigurationError, ContractViolationError) as exc:
                found = [f"position {confluence.position} : {exc}"]
        if found:
            errors += [f"{name} : {problem}" for problem in found]
        elif name in new:
            errors.append(f"{name} : deux fois dans le fichier")
        elif name in known:
            earlier = known[name]
            same = earlier.confluence.content_digest == confluence.content_digest or (
                earlier.formula == FORMULA_V1
                and "position" not in item
                and earlier.confluence.content_digest == replace(confluence, position=None).content_digest
            )
            if same:
                unchanged.append(earlier)
            else:
                errors.append(
                    f"{name} : déjà gelée le {earlier.frozen_day.isoformat()} avec un autre contenu ; une "
                    "confluence gelée ne se modifie jamais : donnez à la nouvelle version un nouvel "
                    f"identifiant (par exemple {name}-v2)"
                )
        else:
            new[name] = confluence
            candidates.append(confluence)
    if errors:
        print(
            "Aucune confluence gelée : corrigez d'abord ces points "
            "(rien n'est gelé tant qu'un seul est faux)."
        )
        for error in errors:
            print(f"  - {error}")
        return 1
    for earlier in unchanged:
        print(
            f"Déjà gelée, inchangée : {earlier.confluence.confluence_id} "
            f"(le {earlier.frozen_day.isoformat()})."
        )
    if not candidates:
        print("Rien de nouveau à geler.")
        return 0
    now = time.time_ns()
    tz = cfg.sessions.us_cash_equities.timezone
    moment = ns_to_zone(now, tz)
    fingerprint = _parameters_fingerprint(cfg, _orderflow_settings(cfg, args))
    frozen: list[Frozen] = []
    previous = register[-1].seal if register else ""
    for confluence in candidates:
        frozen.append(
            Frozen(
                confluence,
                now,
                moment.date(),
                fingerprint,
                previous,
                CONFLUENCE_FORMULA,
                pricing[confluence.confluence_id],
            )
        )
        previous = frozen[-1].seal
    register_path.parent.mkdir(parents=True, exist_ok=True)
    with register_path.open("a", encoding="utf-8") as handle:
        for item in frozen:
            handle.write(json.dumps(frozen_to_dict(item), ensure_ascii=False) + "\n")
    label = f"{moment:%H:%M:%S} New York"
    print(f"Confluence(s) gelée(s) le {moment.date().isoformat()} à {label} ({CONFLUENCE_FORMULA}) :")
    for item in frozen:
        print(f"  {frozen_line(item, label)}")
        print(f"    Conditions : {item.confluence.describe()}")
        if item.pricing is not None:
            print(f"    Position jugée : {item.pricing.describe()}")
    print(
        f"Registre : {register_path} (sur votre PC, exclu de Git). Seules les séances APRÈS le "
        f"{moment.date().isoformat()} les jugeront ; une confluence gelée ne se modifie jamais."
    )
    return 0


def _read_fusion_rows(
    cfg: FluxesConfig, tables: Sequence[str] | None, refusal: str
) -> tuple[list[fusion_table.FusionRow], str] | None:
    """The bars of the fusion tables of the replays (default: all of reports/resultats), each counted once,
    and what was read; None, after saying why, when there is no table or a bar is in two of them."""
    folder = cfg.paths.report_dir / "resultats"
    paths = [Path(p) for p in tables] if tables else sorted(folder.glob("fusion_rejeu_*.csv"))
    if not paths:
        print(
            f"Aucune table de fusion dans {folder} : lancez d'abord « fluxes orderflow rejouer --resultats »."
        )
        return None
    rows: list[fusion_table.FusionRow] = []
    seen: dict[tuple[str, int], str] = {}
    overlaps: Counter[tuple[str, str]] = Counter()
    notes: list[str] = []
    for path in paths:
        if not path.is_file():
            print(f"Table introuvable : {path}")
            return None
        with path.open(encoding="utf-8-sig", newline="") as handle:
            table = fusion_table.read_table(path.name, handle)
        notes.extend(table.problems)
        for row in table.rows:
            key = (row.facts.symbol, row.facts.bar_start_ns)
            other = seen.get(key)
            if other is not None:
                overlaps[(other, path.name)] += 1
                continue
            seen[key] = path.name
            rows.append(row)
    if overlaps:
        print(
            f"Des barres figurent dans plusieurs tables de fusion : {refusal} (une barre ne "
            "compte qu'une fois). Choisissez les tables avec --tables."
        )
        for (first, second), n in sorted(overlaps.items()):
            print(f"  - {first} et {second} : {n} barre(s) en commun")
        everything = folder / "fusion_rejeu_tout.csv"
        if everything in paths:
            print(f"Par exemple, la seule table du rejeu de tous les jours : --tables {everything}")
        return None
    for note in notes[:10]:
        print(f"  Ligne écartée : {note}")
    if len(notes) > 10:
        print(f"  ... et {len(notes) - 10} autre(s) ligne(s) écartée(s)")
    days = sorted({row.facts.day for row in rows})
    label = f"{len(paths)} fichier(s), {len(rows)} barre(s)" + (
        f", séances du {days[0].isoformat()} au {days[-1].isoformat()}" if days else ""
    )
    return rows, label


def cmd_confluences_evaluer(args: argparse.Namespace) -> int:
    """Judge the frozen confluences on the fusion tables of the replays (read-only)."""
    cfg = _setup(args)
    settings = cfg.confluences
    register_path = cfg.paths.project_root / settings.register_file
    register, problems = _read_register(register_path)
    if problems:
        print(f"Registre des confluences gelées refusé ({register_path}) : aucune évaluation.")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    if not register:
        print(
            f"Aucune confluence gelée ({register_path}) : écrivez vos candidates dans "
            f"{settings.candidates_file}, puis « fluxes confluences geler »."
        )
        return 1
    read = _read_fusion_rows(cfg, args.tables, "aucune évaluation")
    if read is None:
        return 1
    rows, tables = read
    evaluations = evaluate(register, rows, settings)
    lines = report_lines(evaluations, settings, tables)
    for line in lines:
        print(line)
    if not args.sans_fichier:
        out = cfg.paths.report_dir / "confluences"
        out.mkdir(parents=True, exist_ok=True)
        stamp = ns_to_zone(time.time_ns(), cfg.sessions.us_cash_equities.timezone).date().isoformat()
        text_path = out / f"evaluation_{stamp}.md"
        csv_path = out / f"evaluation_{stamp}.csv"
        text_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        csv_path.write_text(evaluation_csv(evaluations), encoding="utf-8-sig", newline="")
        print(f"Rapport : {text_path} ; tableur : {csv_path}")
    return 0


def cmd_contradictions_analyser(args: argparse.Namespace) -> int:
    """The market rules of the contradictions engine on every bar of the fusion tables (read-only)."""
    cfg = _setup(args)
    rules = ContradictionRules(cfg.contradictions)
    read = _read_fusion_rows(cfg, args.tables, "aucune analyse")
    if read is None:
        return 1
    rows, tables = read
    checked = [(row.facts, market_checks(row.facts, rules)) for row in rows]
    lines = contradiction_summary_lines(summarize_contradictions(checked), tables)
    for line in lines:
        print(line)
    if not args.sans_fichier:
        out = cfg.paths.report_dir / "contradictions"
        out.mkdir(parents=True, exist_ok=True)
        stamp = ns_to_zone(time.time_ns(), cfg.sessions.us_cash_equities.timezone).date().isoformat()
        text_path = out / f"contradictions_{stamp}.md"
        csv_path = out / f"contradictions_{stamp}.csv"
        text_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        csv_path.write_text(checks_csv(checked), encoding="utf-8-sig", newline="")
        print(f"Rapport : {text_path} ; tableur (une ligne par barre) : {csv_path}")
    return 0


# -------------------------------------------------------------------------------- découverte
def _discovery_pricing(cfg: FluxesConfig) -> discovery_dataset.Pricing:
    """The position the discovery judges (config/decouverte.yaml, « position »): its costs and the risk stop
    of the risk policy, on the grid of ticks of the instrument whose rows are studied (the same position as
    a confluence frozen under v2)."""
    settings = cfg.discovery
    try:
        judged = _position_pricing(cfg, settings.instrument, settings.position)
    except ConfigurationError as exc:
        raise ConfigurationError(f"config/decouverte.yaml : {exc}") from exc
    by_root = {spec.root: spec for spec in cfg.instruments.values()}
    costs = cost_assumption(cfg.costs, cfg.horizons, by_root[settings.position])
    return discovery_dataset.Pricing(costs, judged.stop_ticks)


def _discovery_rows(
    cfg: FluxesConfig, tables: Sequence[str] | None, refusal: str
) -> tuple[list[fusion_table.FusionRow], str, int] | None:
    """The rows of the instrument studied, with the results of the position judged (MES) in place of the
    tables' own, what was read and its rows (every instrument); None, after saying why, when they cannot be
    read or priced."""
    read = _read_fusion_rows(cfg, tables, refusal)
    if read is None:
        return None
    rows, text = read
    try:
        pricing = _discovery_pricing(cfg)
    except ConfigurationError as exc:
        print(f"Découverte refusée : {exc}")
        return None
    studied = [r for r in rows if r.facts.instrument == cfg.discovery.instrument]
    return discovery_dataset.reprice(studied, pricing), text, len(rows)


def cmd_decouverte_explorer(args: argparse.Namespace) -> int:
    """Search new confluences in the fusion tables (docs/formulas/decouverte_v1.md): the oldest sessions
    explored, the most recent ones judged, the candidates kept in the library with their provenance."""
    cfg = _setup(args)
    settings = cfg.discovery
    root = cfg.paths.project_root
    folder = root / settings.library_dir
    library = folder / discovery_library.LIBRARY_FILE
    existing, broken = discovery_library.read_library(library)
    if broken and not args.diagnostic:
        print(f"Bibliothèque de la découverte refusée ({library}) : rien n'est écrit.")
        for problem in broken:
            print(f"  - {problem}")
        return 1
    read = _discovery_rows(cfg, args.tables, "aucune découverte")
    if read is None:
        return 1
    rows, tables, _ = read
    try:
        obs = discovery_dataset.build(rows, settings.instrument, args.empreinte, settings.ok_bars_only)
    except discovery_dataset.DatasetRefusedError as exc:
        print(f"Découverte refusée : {exc}")
        return 1
    split = discovery_dataset.split_days(
        obs.days,
        settings.exploration_share,
        settings.embargo_days,
        settings.min_exploration_days,
        settings.min_validation_days,
    )
    if not split.exploration_ready and not args.diagnostic:
        print(
            f"Découverte impossible pour l'instant : {len(obs.days)} séance(s) {obs.instrument} "
            "enregistrée(s)."
        )
        for reason in split.reasons:
            print(f"  - {reason}")
        print(
            "Rien n'est écrit. « fluxes decouverte explorer --diagnostic » montre ce que le moteur voit "
            "déjà, sans rien écrire ni valider."
        )
        return 1
    result = discovery_search.search(obs, split.exploration, settings)
    run = discovery_library.run_id(obs, settings)
    if args.diagnostic:
        candidates = [
            discovery_library.Candidate(
                number,
                stats,
                discovery_library.confluence_of(obs, stats, run, number, 1),
                None,
                discovery_library.EXPLORATORY,
                "diagnostic : aucune validation",
            )
            for number, stats in enumerate(result.retained, start=1)
        ]
        lines = discovery_report_lines(obs, split, result, candidates, settings, tables, run, diagnostic=True)
        print("\n".join(lines))
        return 0
    candidates = discovery_library.validate(obs, split, result, rows, settings, run)
    lines = discovery_report_lines(obs, split, result, candidates, settings, tables, run, diagnostic=False)
    for line in lines:
        print(line)
    if any(r.get("type") == "execution" and r.get("execution") == run for r in existing):
        print(
            f"Exécution {run} déjà dans la bibliothèque (mêmes données, mêmes conventions) : rien n'est "
            "ajouté."
        )
    else:
        records = [
            discovery_library.run_record(run, time.time_ns(), obs, split, result, settings, tables),
            *(discovery_library.candidate_record(run, obs, c) for c in candidates),
        ]
        discovery_library.append_records(library, records)
        existing += records
    runs = sum(1 for r in existing if r.get("type") == "execution")
    judged = [r for r in existing if r.get("type") == "candidate"]
    ever = sum(1 for r in judged if r.get("statut") == discovery_library.VALIDATED)
    print(
        f"Bibliothèque : {library} (sur votre PC, exclue de Git) : {runs} exécution(s), {len(judged)} "
        f"candidate(s) depuis le début, dont {ever} validée(s). Chaque exécution ajoute des hypothèses : une "
        "validée passe encore par le test après son gel."
    )
    freeze = discovery_library.freeze_file(candidates, settings)
    if freeze is not None:
        bounds = cfg.confluences
        if not bounds.min_evaluation_days <= settings.prospective_days <= bounds.max_evaluation_days:
            print(
                f"prospective_days {settings.prospective_days} hors des bornes de config/confluences.yaml "
                f"({bounds.min_evaluation_days} à {bounds.max_evaluation_days}) : fichier à geler non écrit."
            )
        else:
            current = _engine_fingerprint(cfg, 60)
            if current != obs.fingerprint:
                print(
                    f"Attention : les tables étudiées ont l'empreinte des moteurs {obs.fingerprint} ; la "
                    f"configuration actuelle (barres de 60 s) donne {current}. Gelées maintenant, les "
                    "candidates seraient jugées avec les moteurs actuels, pas ceux de leur découverte."
                )
            freeze_path = folder / f"a_geler_{run}.yaml"
            freeze_path.write_text(freeze, encoding="utf-8")
            relative = freeze_path.relative_to(root) if freeze_path.is_relative_to(root) else freeze_path
            print(
                "Pour juger les candidates validées sur les séances APRÈS leur gel (jamais avant) : "
                f"uv run fluxes confluences geler --fichier {relative}"
            )
    out = cfg.paths.report_dir / "decouverte"
    out.mkdir(parents=True, exist_ok=True)
    report = out / f"decouverte_{run}.md"
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Rapport : {report}")
    return 0


def _code_version(root: Path) -> str:
    """The version of FLUXES and the Git commit of the checkout (read from .git, no program run)."""
    for folder in (root, *root.parents):
        git = folder / ".git"
        head = git / "HEAD"
        if not head.is_file():
            continue
        text = head.read_text(encoding="utf-8").strip()
        if not text.startswith("ref: "):
            return f"{__version__}, commit {text[:12]}"
        ref = text.removeprefix("ref: ")
        loose = git / ref
        if loose.is_file():
            return f"{__version__}, commit {loose.read_text(encoding='utf-8').strip()[:12]}"
        packed = git / "packed-refs"
        if packed.is_file():
            for line in packed.read_text(encoding="utf-8").splitlines():
                sha, _, name = line.partition(" ")
                if name == ref:
                    return f"{__version__}, commit {sha[:12]}"
        return f"{__version__}, commit inconnu ({ref})"
    return f"{__version__}, hors d'un dépôt Git"


_LAB_SIDE: Final = {Direction.LONG: "ACHAT", Direction.SHORT: "VENTE"}
_UNDECIDED: Final = frozenset(
    {Stage.CONTEXTE_INCONNU, Stage.CONFIRMATION_INCONNUE, Stage.INVALIDATION_INCONNUE}
)


def _configuration_marks(
    cfg: FluxesConfig, rows: Sequence[fusion_table.FusionRow], pricing: discovery_dataset.Pricing
) -> tuple[list[laboratory.ConfigurationMarks], list[str]]:
    """The research configurations A to F as their own engine reads them on ``rows`` (the laboratory describes
    them like events), and why a spec is not read."""
    specs, refused = _read_specs(cfg)
    notes = [f"fiche refusée : {why}" for why in refused]
    horizons = horizons_from(cfg.horizons)
    families = {h.name: HOLDING_FAMILIES[h.family] for h in horizons if h.family in HOLDING_FAMILIES}
    rules = ContradictionRules(cfg.contradictions)
    market = Market(rows, one_contract(rows), pricing.costs, pricing.stop_ticks, cfg.configurations)
    marks: list[laboratory.ConfigurationMarks] = []

    def key(row: fusion_table.FusionRow) -> tuple[str, int]:
        return (row.facts.symbol, row.facts.bar_start_ns)

    for spec in specs:
        read = market.spec_rows(spec)
        if not read:
            notes.append(
                f"{spec.name} : aucune barre {spec.signal} écrite avec l'empreinte des moteurs de la fiche "
                f"({spec.fingerprint}) : non lue"
            )
            continue
        bars = frozenset(key(r) for r in read)
        views = [row_view(r) for r in read]
        found = configuration_occurrences(spec, read, rules, families)
        for block in spec.blocks:
            mine = [o for o in found if o.direction is block.direction]
            seen = [[t.test(v) for t in block.triggers] for v in views]
            marks.append(
                laboratory.ConfigurationMarks(
                    spec.name,
                    _LAB_SIDE[block.direction],
                    bars,
                    frozenset(key(o.row) for o in mine),
                    frozenset(
                        key(v.row)
                        for v, tests in zip(views, seen, strict=True)
                        if True not in tests and None in tests
                    ),
                    frozenset(key(o.row) for o in mine if o.stage is Stage.DECLENCHEE),
                    frozenset(key(o.row) for o in mine if o.stage in _UNDECIDED),
                    frozenset(key(o.row) for o in mine if o.stage is Stage.DECLENCHEE and o.blocked),
                )
            )
    return marks, notes


def _frozen_refs(cfg: FluxesConfig) -> tuple[list[event_render.FrozenRef], str]:
    """The frozen confluences of one condition, read only (their seals are checked, never shown), and why
    the register could not be read ("" when it was)."""
    path = cfg.paths.project_root / cfg.confluences.register_file
    register, problems = _read_register(path)
    if problems:
        return [], f"registre des confluences gelées illisible ({path}) : hypothèses gelées non montrées"
    refs = [
        event_render.FrozenRef(
            f.confluence.confluence_id,
            f.confluence.conditions[0].label,
            f.confluence.sens,
            f.confluence.horizon,
        )
        for f in register
        if len(f.confluence.conditions) == 1
    ]
    return refs, ""


def _progress_printer(every: float = 30.0) -> Callable[[str, int, int], None]:
    """Says how far a long calculation is, at most once every ``every`` seconds (display only)."""
    started = time.monotonic()
    last = started

    def show(name: str, done: int, total: int) -> None:
        nonlocal last
        now = time.monotonic()
        if total and now - last >= every:
            last = now
            print(
                f"  ... placebo « {name} » : {100 * done // total} % des tirages "
                f"({now - started:.0f} s écoulées)",
                flush=True,
            )

    return show


def _studied_observations(
    cfg: FluxesConfig,
    tables: Sequence[str] | None,
    fingerprint: str | None,
    purpose: str,
    excluded: Sequence[str] | None = None,
) -> tuple[discovery_dataset.Observations, discovery_dataset.Pricing, list[str], str, int, int] | None:
    """The observations of the event studies (phase 3): every condition of the laboratory, the options events
    and the configurations A to F, on the horizons of the event studies, without the ``excluded`` sessions
    (their conditions computed as before, their bars left out); None when refused (said why)."""
    settings = cfg.discovery
    read = _discovery_rows(cfg, tables, purpose)
    if read is None:
        return None
    rows, table_text, total = read
    try:
        base = discovery_dataset.build(rows, settings.instrument, fingerprint, settings.ok_bars_only)
    except discovery_dataset.DatasetRefusedError as exc:
        print(f"Données refusées : {exc}")
        return None
    pricing = _discovery_pricing(cfg)
    marks, notes = _configuration_marks(cfg, rows, pricing)
    obs, _ = laboratory.with_options_events(base)
    obs, _ = laboratory.with_configurations(obs, marks)
    present = [h for h in settings.descriptive.event_horizons if h in obs.horizons]
    if not present:
        print(
            "Aucun horizon des études d'événements (config/decouverte.yaml, descriptive.event_horizons) dans "
            "ces tables : rien à tester."
        )
        return None
    obs = restricted(obs, present)
    if excluded:
        dropped: list[date] = []
        for text in excluded:
            try:
                day = date.fromisoformat(text)
            except ValueError:
                print(f"--sans-seance : date AAAA-MM-JJ attendue (reçu « {text} »).")
                return None
            if day not in obs.days:
                print(
                    f"--sans-seance : pas de séance le {day.isoformat()} dans ces tables (séances : "
                    + ", ".join(d.isoformat() for d in obs.days)
                    + ")."
                )
                return None
            dropped.append(day)
        keep = np.array([obs.days[d] not in dropped for d in obs.day_of_row.tolist()], dtype=bool)
        if not keep.any():
            print("--sans-seance : il ne reste aucune séance.")
            return None
        obs = hour_check.subset(obs, keep)
        table_text += " ; séance(s) laissée(s) de côté : " + ", ".join(d.isoformat() for d in sorted(dropped))
    return obs, pricing, notes, table_text, total, len(rows)


def _research_folder(cfg: FluxesConfig, tz: str) -> Path:
    """A new folder reports/recherche/<date_heure> (never an earlier one)."""
    stamp = ns_to_zone(time.time_ns(), tz).strftime("%Y-%m-%d_%H%M%S")
    out = cfg.paths.report_dir / "recherche" / stamp
    copy = 1
    while out.exists():
        copy += 1
        out = cfg.paths.report_dir / "recherche" / f"{stamp}_{copy}"
    out.mkdir(parents=True)
    return out


def cmd_recherche_heure(args: argparse.Namespace) -> int:
    """Diagnostic of the same-hour placebo (report 4 bis): coverage of the sessions, bars kept by the
    permutations, the same placebo on the hours every session has. Read only; seconds, not minutes."""
    cfg = _setup(args)
    tz = cfg.sessions.us_cash_equities.timezone
    if args.coeurs < 1:
        print("--coeurs : au moins 1 (défaut 1).")
        return 1
    studied = _studied_observations(cfg, args.tables, args.empreinte, "aucun diagnostic", args.sans_seance)
    if studied is None:
        return 1
    obs, _, _, table_text, total, instrument_rows = studied
    print(
        f"Diagnostic du placebo à heure identique sur {len(obs.rows)} barres de {len(obs.days)} séance(s) "
        f"({table_text}), {len(obs.literals)} conditions, {len(obs.horizons)} horizons."
    )
    settings = event_stats.EventSettings(draws=hour_check.SHIFT_DRAWS, seed=args.graine, timezone=tz)
    started = time.monotonic()
    with threadpool_limits(limits=args.coeurs, user_api="blas"):
        check = hour_check.run(obs, settings)
    print(f"  calculé en {time.monotonic() - started:.0f} s sur {args.coeurs} cœur(s).")
    for line in hour_check.console_lines(check):
        print(line)
    if args.sans_fichier:
        return 0
    command = "uv run fluxes recherche heure"
    if args.tables:
        command += " --tables " + " ".join(args.tables)
    if args.empreinte:
        command += f" --empreinte {args.empreinte}"
    command += "".join(f" --sans-seance {d}" for d in args.sans_seance or [])
    command += f" --graine {args.graine}"
    header = [
        f"Commande : `{command}`",
        "",
        f"Données : tables de fusion de vos rejeux ({table_text}) ; {total} barres lues, "
        f"{instrument_rows} de l'instrument, {len(obs.rows)} retenues ; empreinte des données {obs.digest}. "
        "Aucun rejeu.",
    ]
    out = _research_folder(cfg, tz)
    files = {
        "4bis_diagnostic_heure.md": "\n".join(hour_check.report_lines(check, header, command)),
        "4bis_diagnostic_heure.csv": hour_check.csv_text(check),
    }
    for name, text in files.items():
        (out / name).write_text(text, encoding="utf-8-sig" if name.endswith(".csv") else "utf-8", newline="")
    provenance = {
        "commande": command,
        "formule": hour_check.FORMULA_ID,
        "graine": args.graine,
        "seances_laissees_de_cote": list(args.sans_seance or []),
        "jours": [d.isoformat() for d in obs.days],
        "barres": len(obs.rows),
        "empreinte_donnees": obs.digest,
        "coeurs_calcul": args.coeurs,
        "fichiers": [*files, "provenance.json"],
        "cree_utc": format_ns_iso(time.time_ns()),
    }
    (out / "provenance.json").write_text(
        json.dumps(provenance, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Rapport écrit dans {out}")
    return 0


def _es_terms(cfg: FluxesConfig, pricing: discovery_dataset.Pricing) -> interactions.EsTerms | None:
    """MES results read as the same trades on ES (ES costs), when ES is a configured instrument."""
    by_root = {spec.root: spec for spec in cfg.instruments.values()}
    if "ES" not in by_root:
        return None
    es = cost_assumption(cfg.costs, cfg.horizons, by_root["ES"])
    mes = pricing.costs
    return interactions.EsTerms(
        float(mes.tick_value_usd), float(-mes.net_usd(0)), float(es.tick_value_usd), float(-es.net_usd(0))
    )


def cmd_recherche_interactions(args: argparse.Namespace) -> int:
    """Phase 4 (docs/formulas/interactions_v1.md): conditions alone, by two and by three, by family of
    sources A to H, with the placebos of the event studies over the whole family, the leads in three levels
    and the value of each family against ES alone; reports 5 and 6. Read only: nothing is validated, frozen
    or written to the engines, and no order is ever sent."""
    cfg = _setup(args)
    tz = cfg.sessions.us_cash_equities.timezone
    if args.tirages < 999:
        print("--tirages : au moins 999 (défaut 1999).")
        return 1
    if args.coeurs < 1 or args.max_conjonctions < 0:
        print("--coeurs : au moins 1 ; --max-conjonctions : au moins 0.")
        return 1
    studied = _studied_observations(
        cfg, args.tables, args.empreinte, "aucune recherche d'interactions", args.sans_seance
    )
    if studied is None:
        return 1
    obs, pricing, notes, table_text, total, instrument_rows = studied
    isettings = interactions.InteractionSettings(
        max_conjunctions=args.max_conjonctions, triplets=not args.sans_triplets
    )
    measures_note = "mesures order flow de la phase 2 : non fournies (--barres)"
    if args.barres:
        loaded = _research_source(Path(args.barres), tz)
        if isinstance(loaded, str):
            print(loaded)
            return 1
        flow_rows, _, _ = loaded
        obs, matched, used = interactions.with_flow_measures(
            obs, flow_rows, flow_dimensions.VARIABLES, isettings.min_history
        )
        measures_note = (
            f"mesures order flow de la phase 2 ({args.barres}) : {len(used)} variables, {matched} barres "
            f"appariées sur {len(obs.rows)}"
        )
    print(
        f"Interactions sur {len(obs.rows)} barres de {len(obs.days)} séance(s) ({table_text}) : "
        f"{len(obs.literals)} conditions seules ; {measures_note}."
    )
    print(
        f"  Calcul sur {args.coeurs} cœur(s) (charge limitée : le PC reste frais), avancement toutes les 30 "
        "s."
    )
    settings = event_stats.EventSettings(draws=args.tirages, seed=args.graine, timezone=tz)
    started = time.monotonic()
    with threadpool_limits(limits=args.coeurs, user_api="blas"):
        result = interactions.run(
            obs, settings, isettings, pricing.stop_ticks, _es_terms(cfg, pricing), _progress_printer()
        )
    conjunctions = len(result.obs.literals) - result.base_literals
    print(
        f"  calculé en {time.monotonic() - started:.0f} s : {result.base_literals} conditions seules et "
        f"{conjunctions} conjonctions, {len(result.hypotheses)} hypothèses."
    )
    for line in interaction_render.console_lines(result):
        print(line)
    chosen, refused = _freeze_choice(cfg, result)
    print(
        f"  Candidates au gel (règle fixée d'avance, au plus {interactions.FREEZE_MAX}) : {len(chosen)}"
        + (f" ; écartées au contrôle du gel : {len(refused)}" if refused else "")
    )
    for lead, block in chosen:
        t = lead.trades
        print(
            f"    {block['id']} : {interaction_render.name(result, lead.hypothesis)} {block['sens']} "
            f"{block['horizon']} ({t.count} trades sur {t.sessions} séances)"
        )
    if args.sans_fichier:
        return 0
    command = "uv run fluxes recherche interactions"
    if args.tables:
        command += " --tables " + " ".join(args.tables)
    if args.empreinte:
        command += f" --empreinte {args.empreinte}"
    if args.barres:
        command += f" --barres {args.barres}"
    command += "".join(f" --sans-seance {d}" for d in args.sans_seance or [])
    command += f" --tirages {args.tirages} --graine {args.graine} --max-conjonctions {args.max_conjonctions}"
    if args.sans_triplets:
        command += " --sans-triplets"
    header = [
        f"Commande : `{command}`",
        "",
        f"Données : tables de fusion de vos rejeux ({table_text}) ; {total} barres lues, "
        f"{instrument_rows} de l'instrument, {len(obs.rows)} retenues ; empreinte des données {obs.digest} ; "
        f"{measures_note}. Aucun rejeu.",
    ]
    if notes:
        header += ["", "Configurations A à F : " + " ; ".join(notes) + "."]
    out = _research_folder(cfg, tz)
    freeze_path = out / interaction_render.FREEZE_FILE
    root = cfg.paths.project_root
    shown = freeze_path.relative_to(root) if freeze_path.is_relative_to(root) else freeze_path
    freeze_text = _freeze_lines(result, chosen, refused, shown if chosen else None)
    files = {
        "5_interactions.md": "\n".join(
            interaction_render.interactions_report(result, header, command, freeze_text)
        ),
        "5_hypotheses.csv": interaction_render.hypotheses_csv(result),
        "5_pistes.csv": interaction_render.leads_csv(result),
        "6_sources.md": "\n".join(interaction_render.sources_report(result, header)),
        "6_sources.csv": interaction_render.sources_csv(result),
    }
    if chosen:
        origin = f"Phase 4 : {command} ; données {obs.digest[:16]} ; empreinte des moteurs {obs.fingerprint}."
        files[interaction_render.FREEZE_FILE] = interaction_render.freeze_file(result, chosen, origin)
    for name, text in files.items():
        (out / name).write_text(text, encoding="utf-8-sig" if name.endswith(".csv") else "utf-8", newline="")
    provenance = {
        "commande": command,
        "formule": interactions.FORMULA_ID,
        "seances_laissees_de_cote": list(args.sans_seance or []),
        "candidates_au_gel": [str(block["id"]) for _, block in chosen],
        "tirages": args.tirages,
        "graine": args.graine,
        "max_conjonctions": args.max_conjonctions,
        "triplets": not args.sans_triplets,
        "jours": [d.isoformat() for d in obs.days],
        "barres": len(obs.rows),
        "empreinte_donnees": obs.digest,
        "conditions_seules": result.base_literals,
        "conjonctions": conjunctions,
        "hypotheses": len(result.hypotheses),
        "coeurs_calcul": args.coeurs,
        "fichiers": [*files, "provenance.json"],
        "cree_utc": format_ns_iso(time.time_ns()),
    }
    (out / "provenance.json").write_text(
        json.dumps(provenance, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Rapports écrits dans {out}")
    if chosen:
        current = _engine_fingerprint(cfg, 60)
        if current != obs.fingerprint:
            print(
                f"Attention : les tables étudiées ont l'empreinte des moteurs {obs.fingerprint} ; la "
                f"configuration actuelle (barres de 60 s) donne {current}. Gelées maintenant, les "
                "candidates seraient jugées avec les moteurs actuels, pas ceux de leur découverte."
            )
        print(
            "Candidates à juger sur les séances APRÈS leur gel (relisez-les d'abord ; rien n'est gelé "
            f"automatiquement) : uv run fluxes confluences geler --fichier {shown}"
        )
    return 0


def _regime_left_out(texts: Sequence[str] | None, days: Sequence[date], last: date) -> list[date] | str:
    """The discovery sessions set aside by --sans-seance, or why they are refused: a session of the
    protocol's window is never left out (it would choose the sessions after seeing them)."""
    out: list[date] = []
    for text in texts or []:
        try:
            day = date.fromisoformat(text)
        except ValueError:
            return f"--sans-seance : date AAAA-MM-JJ attendue (reçu « {text} »)."
        if day > last:
            return (
                f"--sans-seance : le {day.isoformat()} suit le gel du {last.isoformat()} ; seules les "
                "séances "
                "de découverte (le jour du gel ou avant) peuvent être laissées de côté, jamais une séance de "
                "la fenêtre du protocole."
            )
        if day not in days:
            return (
                f"--sans-seance : pas de séance le {day.isoformat()} dans ces tables (séances : "
                + ", ".join(d.isoformat() for d in days)
                + ")."
            )
        out.append(day)
    return out


def cmd_recherche_regimes(args: argparse.Namespace) -> int:
    """The regimes of the frozen confluences, a study apart (docs/formulas/regimes_confluences_v1.md): each
    side in each regime of the session, the opposite side and the side adapted to the regime; exploratory on
    the discovery sessions, tested once the protocol's window is complete. Read only: the register, the
    confluences and their judgment are never changed, and no order is ever sent."""
    cfg = _setup(args)
    tz = cfg.sessions.us_cash_equities.timezone
    settings = cfg.confluences
    register_path = cfg.paths.project_root / settings.register_file
    register, problems = _read_register(register_path)
    if problems:
        print(f"Registre des confluences gelées refusé ({register_path}) : aucune étude des régimes.")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    if not register:
        print(f"Aucune confluence gelée ({register_path}) : rien à étudier.")
        return 1
    register_digest = hashlib.sha256(register_path.read_bytes()).hexdigest()
    read = _read_fusion_rows(cfg, args.tables, "aucune étude des régimes")
    if read is None:
        return 1
    rows, table_text = read
    step = regime_study.STEP_HORIZON
    if not any(step in row.futures for row in rows):
        print(f"Aucun résultat à {step} dans ces tables : le régime de la séance ne peut pas être calculé.")
        return 1
    days = sorted({row.facts.day for row in rows})
    left_out = _regime_left_out(args.sans_seance, days, min(f.frozen_day for f in register))
    if isinstance(left_out, str):
        print(left_out)
        return 1
    regime_settings = _regime_settings(cfg)
    started = time.monotonic()
    result = regime_study.run(register, rows, settings, regime_settings, left_out)
    print(
        f"Régimes des {len(register)} confluence(s) gelée(s) ({table_text}) ; registre lu sans écriture "
        f"({register_digest[:16]}) ; calculé en {time.monotonic() - started:.0f} s."
    )
    for line in regime_render.console_lines(result):
        print(line)
    if args.sans_fichier:
        return 0
    command = "uv run fluxes recherche regimes"
    if args.tables:
        command += " --tables " + " ".join(args.tables)
    command += "".join(f" --sans-seance {d}" for d in args.sans_seance or [])
    header = [
        f"Commande : `{command}`",
        "",
        f"Données : tables de fusion de vos rejeux ({table_text}). Registre : {settings.register_file}, "
        f"{len(register)} confluence(s), lu sans écriture (sha256 {register_digest[:16]}). Aucun rejeu.",
    ]
    if left_out:
        header += [
            "",
            "Séance(s) de découverte laissée(s) de côté : " + ", ".join(d.isoformat() for d in left_out),
        ]
    out = _research_folder(cfg, tz)
    files = {
        "7_regimes_confluences.md": "\n".join(regime_render.report(result, header, command, settings)),
        "7_regimes_cellules.csv": regime_render.cells_csv(result),
        "7_regimes_barres.csv": regime_render.bars_csv(result, tz),
    }
    for name, text in files.items():
        (out / name).write_text(text, encoding="utf-8-sig" if name.endswith(".csv") else "utf-8", newline="")
    provenance = {
        "commande": command,
        "formule": regime_study.FORMULA_ID,
        "registre": settings.register_file,
        "registre_sha256": register_digest,
        "confluences": [f.confluence.confluence_id for f in register],
        "sceaux": [f.seal for f in register],
        "seances_laissees_de_cote": [d.isoformat() for d in left_out],
        "jours": [d.isoformat() for d in days],
        "barres": len(rows),
        "tests_de_l_etude": result.family,
        "seuil_t": regime_settings.threshold,
        "pas_minimum": regime_settings.min_steps,
        "fichiers": [*files, "provenance.json"],
        "cree_utc": format_ns_iso(time.time_ns()),
    }
    (out / "provenance.json").write_text(
        json.dumps(provenance, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Rapport écrit dans {out}")
    return 0


def _regime_settings(cfg: FluxesConfig) -> regime_study.RegimeSettings:
    """The regime of the session (regimes_confluences_v1) with the reaction time and regular session of the
    configuration."""
    regular = cfg.sessions.us_cash_equities.regular_session
    return regime_study.RegimeSettings(
        reaction_ns=round(cfg.horizons.reaction_seconds * 1e9),
        timezone=cfg.sessions.us_cash_equities.timezone,
        open_time=clock_time.fromisoformat(regular.start),
        close_time=clock_time.fromisoformat(regular.end),
    )


def cmd_recherche_livrables(args: argparse.Namespace) -> int:
    """Deliverables 5, 6 and 7 (docs/formulas/livrables_v1.md): the specs A to F measured, the regimes, the
    contradictions engine measured. Read only: no spec, frozen confluence, register or judgment is changed,
    and no order is ever sent."""
    cfg = _setup(args)
    tz = cfg.sessions.us_cash_equities.timezone
    settings = cfg.configurations
    desc = cfg.discovery.descriptive
    specs, refused = _read_specs(cfg)
    if not specs:
        print(
            f"Aucune fiche de configuration acceptée dans {cfg.paths.project_root / settings.specs_dir} : "
            "aucun livrable."
        )
        for why in refused:
            print(f"  - {why}")
        return 1
    signals = sorted({s.signal for s in specs})
    by_root = {spec.root: spec for spec in cfg.instruments.values()}
    if len(signals) != 1 or signals[0] not in by_root:
        print(f"Fiches sur plusieurs contrats de signal ({', '.join(signals)}) : livrable 5 non prévu en v1.")
        return 1
    read = _read_fusion_rows(cfg, args.tables, "aucun livrable")
    if read is None:
        return 1
    rows, table_text = read
    step = regime_study.STEP_HORIZON
    if not any(step in row.futures for row in rows):
        print(f"Aucun résultat à {step} dans ces tables : le régime de la séance ne peut pas être calculé.")
        return 1
    days = sorted({row.facts.day for row in rows})
    left_out = _regime_left_out(args.sans_seance, days, deliverables.STUDY_DAY)
    if isinstance(left_out, str):
        print(left_out)
        return 1
    if left_out:
        rows = [r for r in rows if r.facts.day not in set(left_out)]
    try:
        pricing = _discovery_pricing(cfg)
    except ConfigurationError as exc:
        print(f"Livrables refusés : {exc}")
        return 1
    chosen = one_contract(rows)
    regime_settings = _regime_settings(cfg)
    started = time.monotonic()
    drift = deliverables.drift_labels(rows, chosen, regime_settings)
    limit = cfg.risk_policy.internal_limits.max_risk_per_trade_usd
    es_costs = cost_assumption(cfg.costs, cfg.horizons, by_root[signals[0]])
    es_stop = None if limit is None else risk_stop_ticks(es_costs, limit)
    variants: dict[str, dict[str, Market]] = {v: {} for v in deliverables.VARIANTS}
    for root in sorted({s.instrument for s in specs}):
        costs = cost_assumption(cfg.costs, cfg.horizons, by_root[root])
        stop = None if limit is None else risk_stop_ticks(costs, limit)
        variants[deliverables.BASE][root] = Market(rows, chosen, costs, stop, settings)
        variants[deliverables.NO_SLIPPAGE][root] = Market(
            rows, chosen, replace(costs, slippage_ticks=Decimal(0)), stop, settings
        )
        variants[deliverables.MORE_SLIPPAGE][root] = Market(
            rows, chosen, replace(costs, slippage_ticks=Decimal(2)), stop, settings
        )
        variants[deliverables.NO_STOP][root] = Market(rows, chosen, costs, None, settings)
        variants[deliverables.ES_POLICY][root] = Market(rows, chosen, es_costs, es_stop, settings)
    horizons = horizons_from(cfg.horizons)
    durations = {h.name: None if h.seconds is None else h.seconds * NS_PER_S for h in horizons}
    families = {h.name: HOLDING_FAMILIES[h.family] for h in horizons if h.family in HOLDING_FAMILIES}
    rules = ContradictionRules(cfg.contradictions)
    base = variants[deliverables.BASE]
    found = {
        s.name: configuration_occurrences(s, base[s.instrument].spec_rows(s), rules, families) for s in specs
    }
    tests = deliverables.TestSettings(
        alpha=settings.alpha,
        replicates=settings.replicates,
        seed=str(settings.seed),
        exploratory=deliverables.Minimums(desc.min_present, desc.min_present_days, desc.min_compared),
        protocol=deliverables.Minimums(
            cfg.confluences.min_present, cfg.confluences.min_present_days, cfg.confluences.min_compared
        ),
        window=cfg.confluences.default_evaluation_days,
    )
    reaction_ns = round(cfg.horizons.reaction_seconds * NS_PER_S)
    l5 = deliverables.study_configurations(
        specs,
        found,
        durations,
        reaction_ns,
        variants,
        es_costs,
        drift,
        tests,
        settings.min_trades,
        settings.min_trade_days,
    )
    studied = deliverables.regular_rows(rows, chosen, cfg.discovery.instrument, regime_settings)
    l6 = deliverables.analyse_regimes(
        studied, drift, desc.regimes, desc.horizons, pricing.costs, pricing.stop_ticks, tests
    )
    as_written = deliverables.written_trades(l5)
    l7 = deliverables.study_contradictions(
        studied, rules, desc.horizons, pricing.costs, pricing.stop_ticks, as_written, tests
    )
    aside = f" (sans {', '.join(d.isoformat() for d in left_out)}, laissée(s) de côté)" if left_out else ""
    print(
        f"Livrables 5, 6 et 7 ({table_text}) : {len(specs)} fiche(s), {len(studied)} barre(s) "
        f"{cfg.discovery.instrument} de la séance régulière{aside} ; calculé en "
        f"{time.monotonic() - started:.0f} s."
    )
    for line in (
        *deliverable_render.configurations_console(l5),
        *deliverable_render.regimes_console(l6),
        *deliverable_render.contradictions_console(l7),
    ):
        print(line)
    if args.sans_fichier:
        return 0
    command = "uv run fluxes recherche livrables"
    if args.tables:
        command += " --tables " + " ".join(args.tables)
    command += "".join(f" --sans-seance {d}" for d in args.sans_seance or [])
    header = [
        f"Commande : `{command}`",
        "",
        f"Données : tables de fusion de vos rejeux ({table_text}), lues sans écriture. Aucun rejeu.",
    ]
    if left_out:
        header += ["", "Séance(s) laissée(s) de côté : " + ", ".join(d.isoformat() for d in left_out)]
    if refused:
        header += ["", "Fiches refusées (non lues) : " + " ; ".join(refused)]
    out = _research_folder(cfg, tz)
    files = {
        "L5_configurations.md": "\n".join(
            deliverable_render.configurations_report(
                l5, header, command, tests, settings.min_trades, settings.min_trade_days
            )
        ),
        "L5_cellules.csv": deliverable_render.configurations_csv(l5),
        "L5_positions.csv": deliverable_render.positions_csv(l5, tz),
        "L6_regimes.md": "\n".join(deliverable_render.regimes_report(l6, header, command, tests, desc.top)),
        "L6_cellules.csv": deliverable_render.regimes_csv(l6),
        "L6_repartition.csv": deliverable_render.spread_csv(l6),
        "L7_contradictions.md": "\n".join(
            deliverable_render.contradictions_report(l7, header, command, tests)
        ),
        "L7_cellules.csv": deliverable_render.contradictions_csv(l7),
    }
    for name, text in files.items():
        (out / name).write_text(text, encoding="utf-8-sig" if name.endswith(".csv") else "utf-8", newline="")
    provenance = {
        "commande": command,
        "formule": deliverables.FORMULA_ID,
        "fiches": [s.name for s in specs],
        "sceaux": [s.seal for s in specs],
        "seances_laissees_de_cote": [d.isoformat() for d in left_out],
        "jours": [d.isoformat() for d in sorted({r.facts.day for r in rows})],
        "barres_etudiees": len(studied),
        "tests_livrable_5": l5.family,
        "tests_livrable_6": l6.family,
        "tests_livrable_7_par_partie": l7.family,
        "jour_d_ecriture_des_tests_7": deliverables.STUDY_DAY.isoformat(),
        "fichiers": [*files, "provenance.json"],
        "cree_utc": format_ns_iso(time.time_ns()),
    }
    (out / "provenance.json").write_text(
        json.dumps(provenance, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Rapports écrits dans {out}")
    return 0


def cmd_recherche_regimes_v2(args: argparse.Namespace) -> int:
    """Regimes v2 (docs/formulas/regimes_v2.md), a study apart frozen before its own window: each side of the
    frozen confluences and of the specs A to F in each regime of the session, against the bars of the same
    session, regime and side. Read only: the register, the confluences, their fingerprint and judgment, the
    specs and regimes v1 are never changed, and no order is ever sent."""
    cfg = _setup(args)
    tz = cfg.sessions.us_cash_equities.timezone
    settings = cfg.confluences
    register_path = cfg.paths.project_root / settings.register_file
    register, problems = _read_register(register_path)
    if problems:
        print(f"Registre des confluences gelées refusé ({register_path}) : aucune étude des régimes V2.")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    if not register:
        print(
            f"Aucune confluence gelée ({register_path}) : la V2 étudie les confluences gelées au plus tard "
            f"le {regime_v2.CONFLUENCES_FROZEN_BY.isoformat()} avec les fiches A à F ; aucune étude."
        )
        return 1
    register_digest = hashlib.sha256(register_path.read_bytes()).hexdigest()
    specs, refused = _read_specs(cfg)
    by_root = {spec.root: spec for spec in cfg.instruments.values()}
    unknown = sorted({s.instrument for s in specs} - set(by_root))
    if unknown:
        print(f"Fiches sur un instrument absent de la configuration ({', '.join(unknown)}) : aucune étude.")
        return 1
    read = _read_fusion_rows(cfg, args.tables, "aucune étude des régimes V2")
    if read is None:
        return 1
    rows, table_text = read
    step = regime_study.STEP_HORIZON
    if not any(step in row.futures for row in rows):
        print(f"Aucun résultat à {step} dans ces tables : le régime de la séance ne peut pas être calculé.")
        return 1
    days = sorted({row.facts.day for row in rows})
    for text in args.sans_seance or []:
        try:
            asked = date.fromisoformat(text)
        except ValueError:
            continue  # said by _regime_left_out
        if asked >= regime_v2.FROZEN_ON:
            print(
                f"--sans-seance : le {asked.isoformat()} appartient à la fenêtre de regimes_v2 (gelée le "
                f"{regime_v2.FROZEN_ON.isoformat()} avant 09:30 New York) ; seules les séances de "
                f"découverte, jusqu'au {regime_v2.LAST_DISCOVERY.isoformat()}, peuvent être laissées de côté."
            )
            return 1
    left_out = _regime_left_out(args.sans_seance, days, regime_v2.LAST_DISCOVERY)
    if isinstance(left_out, str):
        print(left_out)
        return 1
    if left_out:
        aside = set(left_out)
        rows = [r for r in rows if r.facts.day not in aside]
    started = time.monotonic()
    chosen = one_contract(rows)
    limit = cfg.risk_policy.internal_limits.max_risk_per_trade_usd
    markets: dict[str, Market] = {}
    for root in sorted({s.instrument for s in specs}):
        costs = cost_assumption(cfg.costs, cfg.horizons, by_root[root])
        stop = None if limit is None else risk_stop_ticks(costs, limit)
        markets[root] = Market(rows, chosen, costs, stop, cfg.configurations)
    horizons = horizons_from(cfg.horizons)
    durations = {h.name: None if h.seconds is None else h.seconds * NS_PER_S for h in horizons}
    families = {h.name: HOLDING_FAMILIES[h.family] for h in horizons if h.family in HOLDING_FAMILIES}
    rules = ContradictionRules(cfg.contradictions)
    found = {
        s.name: configuration_occurrences(s, markets[s.instrument].spec_rows(s), rules, families)
        for s in specs
    }
    study = regime_v2.run(
        register=register,
        specs=specs,
        rows=rows,
        regime_settings=_regime_settings(cfg),
        confluence_settings=settings,
        markets=markets,
        found=found,
        durations=durations,
        reaction_ns=round(cfg.horizons.reaction_seconds * NS_PER_S),
        left_out=left_out,
    )
    print(
        f"Régimes V2 ({table_text}) ; registre lu sans écriture ({register_digest[:16]}) ; calculé en "
        f"{time.monotonic() - started:.0f} s."
    )
    for line in regime_v2_render.console_lines(study):
        print(line)
    if args.sans_fichier:
        return 0
    command = "uv run fluxes recherche regimes-v2"
    if args.tables:
        command += " --tables " + " ".join(args.tables)
    command += "".join(f" --sans-seance {d}" for d in args.sans_seance or [])
    code = regime_v2.code_digest()
    header = [
        f"Commande : `{command}`",
        "",
        f"Données : tables de fusion de vos rejeux ({table_text}), lues sans écriture. Registre : "
        f"{settings.register_file}, {len(register)} confluence(s), lu sans écriture (sha256 "
        f"{register_digest[:16]}). Fiches : {', '.join(s.name for s in specs) or 'aucune'}. Aucun rejeu. "
        f"Code de calcul de la V2 : regime_v2.py, sha256 {code} (fins de ligne normalisées).",
    ]
    if left_out:
        header += [
            "",
            "Séance(s) de découverte laissée(s) de côté : " + ", ".join(d.isoformat() for d in left_out),
        ]
    if refused:
        header += ["", "Fiches refusées (non lues) : " + " ; ".join(refused)]
    out = _research_folder(cfg, tz)
    files = {
        "8_regimes_v2.md": "\n".join(regime_v2_render.report(study, header, command)),
        "8_regimes_v2_cellules.csv": regime_v2_render.cells_csv(study),
        "8_regimes_v2_repartition.csv": regime_v2_render.distribution_csv(study),
        "8_regimes_v2_barres.csv": regime_v2_render.bars_csv(study, tz),
    }
    for name, text in files.items():
        (out / name).write_text(text, encoding="utf-8-sig" if name.endswith(".csv") else "utf-8", newline="")
    audit = study.audit
    provenance = {
        "commande": command,
        "formule": regime_v2.FORMULA_ID,
        "sceau_definition": study.seal,
        "code_regime_v2_sha256": code,
        "definition": regime_v2.definition(),
        "registre": settings.register_file,
        "registre_sha256": register_digest,
        "confluences": list(study.confluences),
        "sceaux_confluences": [f.seal for f in register if f.confluence.confluence_id in study.confluences],
        "confluences_hors_v2": list(study.ignored),
        "fiches": [s.name for s in specs],
        "sceaux_fiches": [s.seal for s in specs],
        "fiches_absentes": list(study.missing_specs),
        "seances_laissees_de_cote": [d.isoformat() for d in left_out],
        "decouverte": [d.isoformat() for d in study.calendar.archive],
        "fenetre": [d.isoformat() for d in study.calendar.window],
        "apres_la_fenetre": [d.isoformat() for d in study.calendar.later],
        "barres": len(rows),
        "tests_par_regard": study.family,
        "seances_minimum_pour_valider": study.min_sessions,
        "controle_sans_information_future": {
            "barres": audit.bars,
            "classees": audit.classified,
            "differences": audit.differences,
            "en_retard": audit.late,
            "ecart_minimal_s": None if audit.min_gap_ns is None else audit.min_gap_ns / 1e9,
        },
        "fichiers": [*files, "provenance.json"],
        "cree_utc": format_ns_iso(time.time_ns()),
    }
    (out / "provenance.json").write_text(
        json.dumps(provenance, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Rapport écrit dans {out}")
    return 0


def _confluence_key(confluence: Confluence) -> tuple[str, str, str, tuple[str, ...]]:
    """What a confluence tests, whatever its name: instrument, side, horizon and conditions."""
    return (
        confluence.instrument,
        confluence.sens,
        confluence.horizon,
        tuple(
            sorted(json.dumps(c.to_dict(), sort_keys=True, ensure_ascii=False) for c in confluence.conditions)
        ),
    )


def _freeze_choice(
    cfg: FluxesConfig, result: interactions.InteractionResult
) -> tuple[list[tuple[interactions.Lead, dict[str, Any]]], list[str]]:
    """The candidates of the rule (``interactions.freeze_shortlist``), each checked as the freeze checks it
    (format and vocabulary) and against the register (never one already frozen, whatever its name); the
    first FREEZE_MAX kept. Returns them with the reasons of the ones set aside."""
    settings = cfg.confluences
    days = cfg.discovery.prospective_days
    if not settings.min_evaluation_days <= days <= settings.max_evaluation_days:
        return [], [
            f"prospective_days {days} hors des bornes de config/confluences.yaml "
            f"({settings.min_evaluation_days} à {settings.max_evaluation_days}) : aucune candidate"
        ]
    position = cfg.discovery.position
    vocabulary = _confluence_vocabulary(cfg)
    register, problems = _read_register(cfg.paths.project_root / settings.register_file)
    if problems:
        return [], ["registre des confluences gelées illisible : aucune candidate"]
    frozen = {_confluence_key(f.confluence) for f in register}
    chosen: list[tuple[interactions.Lead, dict[str, Any]]] = []
    refused: list[str] = []
    for lead in interactions.freeze_shortlist(result):
        if len(chosen) >= interactions.FREEZE_MAX:
            break
        block = interaction_render.freeze_item(result, lead, result.obs.instrument, position, days)
        try:
            confluence = parse_confluence(block, settings.default_evaluation_days, position)
        except ValueError as exc:
            refused.append(f"{block['id']} : {exc}")
            continue
        found = confluence_problems(confluence, vocabulary, settings)
        if found:
            refused.append(f"{block['id']} : " + " ; ".join(found))
        elif _confluence_key(confluence) in frozen:
            refused.append(f"{block['id']} : déjà gelée (mêmes conditions, même sens, même horizon)")
        else:
            chosen.append((lead, block))
    return chosen, refused


def _freeze_lines(
    result: interactions.InteractionResult,
    chosen: Sequence[tuple[interactions.Lead, Mapping[str, Any]]],
    refused: Sequence[str],
    path: Path | None,
) -> list[str]:
    """Section 7 of report 5: the rule, the candidates kept and the ones set aside."""
    lines = [
        "Règle fixée avant de la lancer (docs/formulas/interactions_v1.md, section 12) : une piste de niveau "
        "1 "
        "ou 2 ; placebo de la même heure p <= 5 % ; des conditions qu'une confluence peut nommer (états, "
        "événements du flux ES ou des moteurs options : ni mesure de la phase 2, ni configuration A à F) ; "
        "pour une conjonction, chaque condition retirée lui fait perdre (le test du protocole gelé) ; "
        "positive sans sa meilleure séance ; au-dessus des autres jours à la même heure ; une par groupe de "
        f"trades ; au plus {interactions.FREEZE_MAX}, dans l'ordre des pistes ; chacune contrôlée comme au "
        "gel et jamais une confluence déjà gelée. Rien n'est gelé automatiquement.",
        "",
    ]
    if not chosen:
        lines.append("Aucune piste ne satisfait la règle : rien n'est proposé au gel.")
    else:
        lines += [
            "| Identifiant | Configuration | Sens | Horizon | Trades (séances) | Net moyen MES | Sans sa "
            "meilleure séance | Autres jours, même heure | p même heure |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for lead, block in chosen:
            t = lead.trades
            lines.append(
                f"| {block['id']} | {interaction_render.name(result, lead.hypothesis)} | {block['sens']} | "
                f"{block['horizon']} | {t.count} ({t.sessions}) | {interaction_render.usd(t.mean)} | "
                f"{interaction_render.usd(t.without_best)} | {interaction_render.usd(lead.same_hour)} | "
                f"{interaction_render.pvalue(lead.hypothesis.hour_p)} |"
            )
        if path is not None:
            lines += [
                "",
                f"Fichier : `{path}`. Chaque confluence gelée compte dans la correction de Holm de toutes "
                "les confluences gelées (vos hypothèses déjà gelées comprises) : relisez et retirez avant le "
                f"gel. Pour juger : `uv run fluxes confluences geler --fichier {path}`.",
            ]
    if refused:
        lines += ["", "Écartées au contrôle du gel :", *[f"* {r}" for r in refused]]
    return lines


def cmd_recherche_evenements(args: argparse.Namespace) -> int:
    """Phase 3 of the research directive (docs/formulas/etudes_evenements_v1.md): every condition of the
    laboratory, both sides, every horizon of the event studies, on the fusion tables of the replays (no
    replay here), with two placebos of thousands of draws, the corrections over the whole family and the
    controls; reports 3 and 4 and their tables in reports/recherche/<date_heure>. Read only: nothing is
    validated, frozen or written to the library, the register or the engines."""
    cfg = _setup(args)
    tz = cfg.sessions.us_cash_equities.timezone
    if args.tirages is not None and args.tirages < 999:
        print("--tirages : au moins 999 (défaut : automatique, 20 par hypothèse et au moins 9999).")
        return 1
    if args.coeurs < 1:
        print("--coeurs : au moins 1 (défaut 1).")
        return 1
    settings = cfg.discovery
    read = _discovery_rows(cfg, args.tables, "aucune étude d'événements")
    if read is None:
        return 1
    rows, tables, total = read
    try:
        base = discovery_dataset.build(rows, settings.instrument, args.empreinte, settings.ok_bars_only)
    except discovery_dataset.DatasetRefusedError as exc:
        print(f"Études d'événements refusées : {exc}")
        return 1
    pricing = _discovery_pricing(cfg)  # read above: the configuration is valid
    marks, notes = _configuration_marks(cfg, rows, pricing)
    obs, _ = laboratory.with_options_events(base)
    obs, _ = laboratory.with_configurations(obs, marks)
    present = [h for h in settings.descriptive.event_horizons if h in obs.horizons]
    if not present:
        print(
            "Aucun horizon des études d'événements (config/decouverte.yaml, descriptive.event_horizons) dans "
            "ces tables : rien à tester."
        )
        return 1
    studied = restricted(obs, present)
    hypotheses = len(studied.literals) * len(present) * len(discovery_dataset.SIDES)
    draws = args.tirages if args.tirages is not None else max(9_999, 20 * hypotheses - 1)
    event_settings = event_stats.EventSettings(draws=draws, seed=args.graine, timezone=tz)
    print(
        f"Études d'événements sur {len(studied.rows)} barres de {len(studied.days)} séance(s) ({tables}) : "
        f"{hypotheses} hypothèses, {draws} tirages du placebo, aucun rejeu."
    )
    cores = f"{args.coeurs} cœur{'s' if args.coeurs > 1 else ''}"
    print(
        f"  Calcul sur {cores} du processeur (charge limitée : le PC reste frais), "
        "avancement toutes les 30 s."
    )
    started = time.monotonic()
    # numpy's matrix products use every core by default: a sustained full load can switch a laptop off
    with threadpool_limits(limits=args.coeurs, user_api="blas"):
        result = event_stats.run(studied, event_settings, pricing.stop_ticks, _progress_printer())
    print(f"  calculé en {time.monotonic() - started:.0f} s.")
    frozen, frozen_note = _frozen_refs(cfg)
    if frozen_note:
        print(f"  {frozen_note}.")
    for line in event_render.console_lines(result, frozen):
        print(line)
    if args.sans_fichier:
        return 0
    command = "uv run fluxes recherche evenements"
    if args.tables:
        command += " --tables " + " ".join(args.tables)
    if args.empreinte:
        command += f" --empreinte {args.empreinte}"
    command += f" --tirages {draws} --graine {args.graine}"
    data = (
        f"Données : tables de fusion de vos rejeux ({tables}) ; {total} barres lues, {len(rows)} de "
        f"l'instrument {settings.instrument}, {len(studied.rows)} retenues (qualité OK, un contrat par jour, "
        f"empreinte des moteurs {studied.fingerprint}) ; empreinte des données {studied.digest}. Aucun rejeu."
    )
    header = [f"Commande : `{command}`", "", data]
    if notes:
        header += ["", "Configurations A à F : " + " ; ".join(notes) + "."]
    if frozen_note:
        header += ["", frozen_note[0].upper() + frozen_note[1:] + "."]
    now = time.time_ns()
    stamp = ns_to_zone(now, tz).strftime("%Y-%m-%d_%H%M%S")
    out = cfg.paths.report_dir / "recherche" / stamp
    copy = 1
    while out.exists():  # two runs in the same second: never write over an earlier report
        copy += 1
        out = cfg.paths.report_dir / "recherche" / f"{stamp}_{copy}"
    out.mkdir(parents=True)
    files = {
        "3_etudes_evenements.md": "\n".join(event_render.events_report(result, header, frozen, command))
        + "\n",
        "3_etudes_evenements.csv": event_render.hypotheses_csv(result),
        "4_statistiques_placebo.md": "\n".join(event_render.statistics_report(result, header, command))
        + "\n",
        "4_placebo_tirages.csv": event_render.draws_csv(result),
    }
    for name, text in files.items():
        (out / name).write_text(text, encoding="utf-8-sig" if name.endswith(".csv") else "utf-8", newline="")
    provenance: dict[str, Any] = {
        "commande": command,
        "formule": event_stats.FORMULA_ID,
        "tables": tables,
        "barres_lues": total,
        "barres_retenues": len(studied.rows),
        "jours": [d.isoformat() for d in studied.days],
        "empreinte_moteurs": studied.fingerprint,
        "empreinte_donnees": studied.digest,
        "couts": studied.costs,
        "horizons": list(studied.horizons),
        "hypotheses": len(result.hypotheses),
        "testees": len(result.tested),
        "parametres": dict(event_render.provenance_parameters(result)),
        "coeurs_calcul": args.coeurs,
        "cree_utc": format_ns_iso(now),
        "version_code": _code_version(cfg.paths.project_root),
        "version_fluxes": __version__,
        "fichiers": [*files, "provenance.json"],
    }
    (out / "provenance.json").write_text(
        json.dumps(provenance, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Rapports (sur votre PC, exclus de Git ; usage personnel) : {out}")
    print("  " + " ; ".join([*files, "provenance.json"]))
    return 0


def cmd_laboratoire(args: argparse.Namespace) -> int:
    """The quantitative laboratory (docs/formulas/laboratoire_v1.md): what the recorded sessions say of ES
    after each event, read only, every figure EXPLORATOIRE - NON VALIDÉ; seven reports, their tables and the
    provenance in reports/laboratoire/<date_heure>. Nothing is validated, frozen or written to the library."""
    cfg = _setup(args)
    settings = cfg.discovery
    read = _discovery_rows(cfg, args.tables, "aucune analyse")
    if read is None:
        return 1
    rows, tables, total = read
    try:
        obs = discovery_dataset.build(rows, settings.instrument, args.empreinte, settings.ok_bars_only)
    except discovery_dataset.DatasetRefusedError as exc:
        print(f"Laboratoire refusé : {exc}")
        return 1
    split = discovery_dataset.split_days(
        obs.days,
        settings.exploration_share,
        settings.embargo_days,
        settings.min_exploration_days,
        settings.min_validation_days,
    )
    pricing = _discovery_pricing(cfg)  # read above: the configuration is valid
    marks, notes = _configuration_marks(cfg, rows, pricing)
    lab = laboratory.run(obs, split, settings, marks, pricing.stop_ticks, cfg.options.context_channel)
    command = "uv run fluxes laboratoire"
    if args.tables:
        command += " --tables " + " ".join(args.tables)
    if args.empreinte:
        command += f" --empreinte {args.empreinte}"
    now = time.time_ns()
    prov = lab_render.Provenance(
        command=command,
        tables=tables,
        rows_read=total,
        rows_instrument=len(rows),
        created_utc=format_ns_iso(now),
        code_version=_code_version(cfg.paths.project_root),
        configuration_notes=tuple(notes),
    )
    for line in lab_render.console_lines(lab, settings, prov):
        print(line)
    if args.sans_fichier:
        return 0
    local = ns_to_zone(now, cfg.sessions.us_cash_equities.timezone)
    out = cfg.paths.report_dir / "laboratoire" / local.strftime("%Y-%m-%d_%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    for name, render in lab_render.REPORTS:
        (out / name).write_text("\n".join(render(lab, settings, prov)) + "\n", encoding="utf-8")
        written.append(name)
    for name, table in lab_render.TABLES:
        (out / name).write_text(table(lab), encoding="utf-8-sig", newline="")
        written.append(name)
    candidates = lab_render.freeze_candidates(lab, settings, prov, cfg.confluences.default_evaluation_days)
    if candidates is not None:
        (out / lab_render.FREEZE_FILE).write_text(candidates, encoding="utf-8")
        written.append(lab_render.FREEZE_FILE)
    provenance = lab_render.provenance_record(lab, settings, prov, written)
    (out / "provenance.json").write_text(
        json.dumps(provenance, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Rapports (sur votre PC, exclus de Git ; usage personnel) : {out}")
    print("  " + " ; ".join([*written, "provenance.json"]))
    if candidates is not None:
        path = out / lab_render.FREEZE_FILE
        try:
            shown = path.relative_to(cfg.paths.project_root)
        except ValueError:
            shown = path
        print(
            "Hypothèses PROMETTEUSES au format du gel (protocole confluences_v2), à relire avant le gel ; "
            "seules les séances des jours APRÈS le jour du gel (date de New York) les jugeront :"
        )
        print(f"  uv run fluxes confluences geler --fichier {shown}")
    return 0


_SPEC_FILE: Final = re.compile(r"^v([1-9][0-9]*)\.yaml$")


def _read_specs(cfg: FluxesConfig) -> tuple[list[ConfigurationSpec], list[str]]:
    """The research specs (research/specs/<ID>/v<N>.yaml), each checked alone, then against the others; the
    refused ones with why. A refused spec is never evaluated, nor a spec whose control is refused."""
    root = cfg.paths.project_root
    folder = root / cfg.configurations.specs_dir
    vocabulary = _confluence_vocabulary(cfg)
    rules = ContradictionRules(cfg.contradictions)
    specs: list[ConfigurationSpec] = []
    refused: list[str] = []
    for path in sorted(folder.glob("*/*.yaml")) if folder.is_dir() else []:
        where = path.relative_to(root).as_posix()
        number = _SPEC_FILE.match(path.name)
        if number is None:
            refused.append(f"{where} : nom de fichier v<N>.yaml attendu (v1.yaml, v2.yaml, ...)")
            continue
        try:
            spec = parse_spec(load_yaml_file(path))
        except (ValueError, ConfigurationError) as exc:
            refused.append(f"{where} : {exc}")
            continue
        found = spec_problems(spec, vocabulary, cfg.configurations, rules)
        if spec.config_id != path.parent.name:
            found.append(f"identifiant {spec.config_id!r} rangé dans le dossier {path.parent.name}")
        if spec.version != int(number.group(1)):
            found.append(f"version {spec.version} dans le fichier {path.name}")
        refused += [f"{where} : {problem}" for problem in found]
        if not found:
            specs.append(spec)
    while problems := spec_set_problems(specs):
        refused += [f"{name} : {problem}" for name, found in sorted(problems.items()) for problem in found]
        specs = [s for s in specs if s.name not in problems]
    return sorted(specs, key=lambda s: (s.config_id, s.version)), refused


def _engine_fingerprint(cfg: FluxesConfig, bar_seconds: int) -> str:
    """The fingerprint of the fusion tables a replay with bars of ``bar_seconds`` writes today."""
    return _parameters_fingerprint(
        cfg, _orderflow_settings(cfg, argparse.Namespace(barre=float(bar_seconds)))
    )


def cmd_configurations_lister(args: argparse.Namespace) -> int:
    """The research specs as written, checked (read-only)."""
    cfg = _setup(args)
    folder = cfg.paths.project_root / cfg.configurations.specs_dir
    specs, refused = _read_specs(cfg)
    current: dict[int, str] = {}
    for spec in specs:
        if spec.bar_seconds not in current:
            current[spec.bar_seconds] = _engine_fingerprint(cfg, spec.bar_seconds)
        print()
        for line in configuration_spec_lines(spec):
            print(line)
        if spec.fingerprint == current[spec.bar_seconds]:
            print("    Empreinte des moteurs : celle de votre configuration actuelle.")
        else:
            print(
                "    Empreinte des moteurs : votre configuration actuelle donne "
                f"{current[spec.bar_seconds]} ; seules les barres des rejeux faits avec les paramètres de la "
                "fiche seront lues."
            )
    if refused:
        print()
        print("Fiches refusées (jamais évaluées) :")
        for why in refused:
            print(f"  - {why}")
    print()
    print(
        f"{len(specs)} fiche(s) acceptée(s), {len(refused)} refus, dans {folder}. Une fiche publiée ne se "
        "modifie jamais : une nouvelle version est un nouveau fichier v<N>.yaml."
    )
    return 0 if specs and not refused else 1


def cmd_configurations_evaluer(args: argparse.Namespace) -> int:
    """Evaluate the research specs on the fusion tables of the replays (read-only; no order, ever)."""
    cfg = _setup(args)
    settings = cfg.configurations
    specs, refused = _read_specs(cfg)
    if not specs:
        print(
            f"Aucune fiche de configuration acceptée dans {cfg.paths.project_root / settings.specs_dir} : "
            "aucune évaluation."
        )
        for why in refused:
            print(f"  - {why}")
        return 1
    read = _read_fusion_rows(cfg, args.tables, "aucune évaluation")
    if read is None:
        return 1
    rows, tables = read
    chosen = one_contract(rows)
    limit = cfg.risk_policy.internal_limits.max_risk_per_trade_usd
    by_root = {spec.root: spec for spec in cfg.instruments.values()}
    markets: dict[str, Market] = {}
    for root in sorted({s.instrument for s in specs}):
        costs = cost_assumption(cfg.costs, cfg.horizons, by_root[root])
        stop = None if limit is None else risk_stop_ticks(costs, limit)
        markets[root] = Market(rows, chosen, costs, stop, settings)
    horizons = horizons_from(cfg.horizons)
    durations = {h.name: None if h.seconds is None else h.seconds * NS_PER_S for h in horizons}
    families = {h.name: HOLDING_FAMILIES[h.family] for h in horizons if h.family in HOLDING_FAMILIES}
    rules = ContradictionRules(cfg.contradictions)
    found = {
        s.name: configuration_occurrences(s, markets[s.instrument].spec_rows(s), rules, families)
        for s in specs
    }
    reaction_ns = round(cfg.horizons.reaction_seconds * NS_PER_S)
    results = evaluate_configurations(specs, found, durations, reaction_ns, markets, settings)
    lines = configuration_report_lines(results, settings, tables, markets, refused)
    for line in lines:
        print(line)
    if not args.sans_fichier:
        out = cfg.paths.report_dir / "configurations"
        out.mkdir(parents=True, exist_ok=True)
        stamp = ns_to_zone(time.time_ns(), cfg.sessions.us_cash_equities.timezone).date().isoformat()
        text_path = out / f"configurations_{stamp}.md"
        positions_path = out / f"positions_{stamp}.csv"
        journal_path = out / f"occurrences_{stamp}.csv"
        text_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        positions_path.write_text(positions_csv(results), encoding="utf-8-sig", newline="")
        journal = [occ for result in results for occ in result.occurrences]
        journal_path.write_text(
            occurrences_csv(journal, list(durations), markets, sorted(_confluence_vocabulary(cfg).values)),
            encoding="utf-8-sig",
            newline="",
        )
        print(
            f"Rapport : {text_path} ; positions : {positions_path} ; journal des occurrences : {journal_path}"
        )
    return 0


def _ligne_comptes(titre: str, exigences: tuple[conf.Exigence, ...]) -> str:
    compte = conf.compter(exigences)
    titre = titre if len(titre) <= _LARGEUR else titre[: _LARGEUR - 1] + "…"
    cellules = "".join(f"{compte[s]:>9}" for s in conf.Statut)
    return f"  {titre:<{_LARGEUR}}{len(exigences):>6}{cellules}"


def cmd_quantower_recette(args: argparse.Namespace) -> int:
    cfg = _setup(args)
    qt = cfg.quantower
    port = args.port if args.port is not None else qt.bridge.port
    record = (bool(args.enregistrer) or qt.recording.default_enabled) and not args.sans_enregistrement
    if args.duree < qt.acceptance.min_duration_seconds:
        print(
            f"Attention : {args.duree:g} s < {qt.acceptance.min_duration_seconds:g} s : le critère 6 "
            "(continuité) sera NON TESTÉ."
        )
    ticks = {
        root: float(spec.tick_size) for root, spec in cfg.instruments.items() if spec.tick_size is not None
    }
    print(f"Recette de la passerelle Quantower : écoute sur 127.0.0.1:{port} pendant {args.duree:g} s.")
    print("Dans Quantower : Strategies manager > + > « FLUXES - passerelle de donnees » ; Symbol = contrat")
    print(f"ES (et une 2e instance pour MES) ; Port local FLUXES = {port} ; puis Run.")
    print("Pour le critère 8 : pendant la recette, cliquez Stop puis Run, ou déconnectez puis reconnectez")
    print("la connexion Rithmic dans Quantower.")
    print(
        "Enregistrement brut : "
        + (
            f"ACTIVÉ, en local ({qt.recording.rights_reference or 'votre décision explicite'})"
            if record
            else "désactivé"
        )
    )

    def status(now_ns: int, tracker: AcceptanceTracker) -> None:
        parts = []
        for session in tracker.sessions.values():
            c = session.counts
            parts.append(
                f"{session.symbol}: {c.get('trade', 0)} trades, {c.get('l2', 0)} L2, "
                f"{c.get('mbp', 0)} carnets, état {session.conn_state}"
            )
        print(
            f"  [{time.strftime('%H:%M:%S')}] liaisons {len(tracker.links)} ; "
            + (" | ".join(parts) or "en attente")
        )

    result = asyncio.run(
        run_recette(
            qt,
            duration_s=args.duree,
            record=record,
            data_dir=cfg.paths.data_dir,
            raw_storage=cfg.general.storage.raw,
            port=port,
            expected_tick_sizes=ticks,
            on_status=status,
        )
    )
    text = result.report.render()
    print()
    print(text)
    out_dir = cfg.paths.report_dir / "quantower"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"recette_{result.run_id}.txt").write_text(text + "\n", encoding="utf-8")
    (out_dir / f"recette_{result.run_id}.json").write_text(
        json.dumps(to_jsonable(result.report.to_dict()), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"\nRapport : {out_dir / f'recette_{result.run_id}.txt'} (et .json)")
    print("Ce rapport décrit vos données de marché : usage personnel, ne pas le publier.")
    return {Verdict.OK: 0, Verdict.NON_TESTE: 2, Verdict.ECHEC: 1}[result.report.overall]


def cmd_conformite(args: argparse.Namespace) -> int:
    racine = find_project_root()
    registre = conf.charger_registre(racine)
    ref = registre.reference
    entete = "".join(f"{conf.LIBELLES[s]:>9}" for s in conf.Statut)
    lignes = [
        f"Conformité au cahier des charges : {ref.lignes} lignes, reçu le {ref.recu_le}, "
        f"empreinte {ref.empreinte_sha256[:16]}…",
        "",
        f"  {'Chapitre':<{_LARGEUR}}{'Total':>6}{entete}",
        *(_ligne_comptes(f"{c.numero}. {c.titre}", c.exigences) for c in registre.chapitres),
        _ligne_comptes("TOTAL", registre.exigences),
        "",
        "Éléments extérieurs attendus :",
    ]
    for cle, description in registre.dependances.items():
        nombre = sum(1 for e in registre.exigences if cle in e.depend_de)
        lignes.append(f"  {cle} ({nombre} exigence(s)) : {description}")
    if args.details or args.statut or args.chapitre:
        lignes += ["", "Détail :"]
        for e in registre.exigences:
            if args.statut and e.statut not in args.statut:
                continue
            if args.chapitre and e.chapitre not in args.chapitre:
                continue
            suite = f" | reste : {e.reste}" if e.reste else ""
            suite += f" | dépend de : {', '.join(e.depend_de)}" if e.depend_de else ""
            lignes.append(f"  {e.id:<16}{conf.LIBELLES[e.statut]:<9}{e.texte}{suite}")
    problemes = conf.problemes_internes(registre, racine)
    lignes.append("")
    if problemes:
        lignes.append(f"Contrôle interne : {len(problemes)} PROBLÈME(S)")
        lignes += [f"  - {p}" for p in problemes]
    else:
        lignes.append(
            "Contrôle interne : OK - chaque preuve citée existe et rien n'est « Fait » sans test, "
            "essai réel ou contrôle."
        )
    matrice = racine / conf.MATRICE_MD
    rendu = conf.rendre_markdown(registre)
    if args.ecrire:
        matrice.write_text(rendu, encoding="utf-8", newline="\n")
        lignes.append(f"Matrice écrite : {matrice}")
    elif not matrice.is_file() or matrice.read_text(encoding="utf-8") != rendu:
        problemes.append("matrice périmée")
        lignes.append(f"Matrice {conf.MATRICE_MD} : PÉRIMÉE - relancez avec --ecrire")
    else:
        lignes.append(f"Matrice {conf.MATRICE_MD} : à jour")
    cahier = args.cahier if args.cahier is not None else racine / conf.CAHIER_REFERENCE
    rapport = conf.verifier_couverture(conf.lire_cahier(cahier), registre)
    lignes.append(
        f"Couverture du cahier {cahier} : {rapport.lignes_rattachees}/{rapport.lignes_cahier} lignes "
        f"rattachées, texte identique à la référence reçue : {_yes(rapport.meme_empreinte)}"
    )
    for section in rapport.debuts_introuvables:
        lignes.append(f"  - début de la section {section} introuvable dans ce texte")
    for ligne in rapport.hors_section:
        lignes.append(f"  - ligne avant la première section : {ligne}")
    for ecart in rapport.ecarts:
        lignes += [f"  - section {ecart.section}, absente du registre : {t}" for t in ecart.manquantes]
        lignes += [f"  - section {ecart.section}, absente du cahier : {t}" for t in ecart.en_trop]
    if not rapport.complet:
        problemes.append("couverture incomplète")
    print("\n".join(lignes))
    return 1 if problemes else 0


# ----------------------------------------------------------------------------------- parser
# ----------------------------------------------------------------------------------- risque
_RISK_HORIZONS: Final = {"scalping": "A", "intraday": "B", "journee": "C"}
_RISK_JOURNAL: Final = Path("research") / "private" / "journal_risque.jsonl"
_RISK_CODES: Final = {
    RiskVerdict.RISK_ACCEPTABLE: 0,
    RiskVerdict.RISK_WARNING: 1,
    RiskVerdict.RISK_REJECTED: 2,
}


def _price_ticks(text: str, spec: InstrumentSpec, name: str) -> int:
    """A price typed in points (6850.25 or 6850,25), on the instrument's grid, as ticks."""
    if spec.tick_size is None:
        raise ValueError(f"{spec.root} : pas de grille de cotation")
    try:
        value = Decimal(text.replace(",", "."))
    except InvalidOperation as exc:
        raise ValueError(f"{name} : prix illisible {text!r}") from exc
    ticks = value / spec.tick_size
    if ticks != ticks.to_integral_value():
        raise ValueError(
            f"{name} : {text} n'est pas sur la grille de {spec.tick_size} point(s) de {spec.root}"
        )
    return int(ticks)


def _money_arg(text: str | None, name: str) -> Decimal | None:
    if text is None:
        return None
    try:
        return Decimal(text.replace(",", ".").replace(" ", ""))
    except InvalidOperation as exc:
        raise ValueError(f"{name} : montant illisible {text!r}") from exc


def _held(items: Sequence[str] | None) -> dict[str, int]:
    held: dict[str, int] = {}
    for item in items or ():
        root, _, count = item.partition("=")
        if not root or not count.isdigit():
            raise ValueError(f"--detenus : RACINE=NOMBRE attendu (ex. MES=2), reçu {item!r}")
        held[root.upper()] = held.get(root.upper(), 0) + int(count)
    return held


def cmd_risque_evaluer(args: argparse.Namespace) -> int:
    """Checks one trade plan you typed against your risk policy (spec 11). Nothing is sent anywhere."""
    cfg = _setup(args)
    spec = cfg.instruments.get(args.instrument.upper())
    if spec is None or spec.tick_size is None:
        print(f"Instrument inconnu ou sans grille de cotation : {args.instrument} (ES ou MES).")
        return 2
    cash = cfg.sessions.us_cash_equities
    tz = cash.timezone
    now = time.time_ns()
    planned = preflight.end_of_day_ns(now, args.heure, tz) if args.heure else now
    family_id = _RISK_HORIZONS[args.horizon]
    family = cfg.horizons.families.get(family_id)  # type: ignore[call-overload]
    exit_by: int | None = None
    if family is not None:
        if family.seconds:
            reaction = round(cfg.horizons.reaction_seconds * NS_PER_S)
            exit_by = planned + reaction + max(family.seconds) * NS_PER_S
        else:
            exit_by = preflight.end_of_day_ns(planned, cash.regular_session.end, tz)
    try:
        entry = _price_ticks(args.entree, spec, "--entree")
        stop = _price_ticks(args.stop, spec, "--stop")
        target = None if args.objectif is None else _price_ticks(args.objectif, spec, "--objectif")
        account = AccountSnapshot(
            balance_usd=_money_arg(args.solde, "--solde"),
            peak_balance_usd=_money_arg(args.plus_haut, "--plus-haut"),
            day_pnl_usd=_money_arg(args.resultat_jour, "--resultat-jour"),
            consecutive_losses=args.pertes_consecutives,
            open_contracts=_held(args.detenus),
            source="saisie",
        )
    except (ValueError, FluxesError) as exc:
        print(f"Plan illisible : {exc}")
        return 2
    plan = TradePlan(
        instrument=spec.root,
        direction=Direction.LONG if args.sens == "achat" else Direction.SHORT,
        contracts=args.contrats,
        entry_ticks=entry,
        stop_ticks=stop,
        target_ticks=target,
        planned_ns=planned,
        exit_by_ns=exit_by,
        horizon=f"{args.horizon} ({family_id})",
        stop_method="prix saisi par vous",
        target_method="prix saisi par vous" if target is not None else "aucun objectif",
    )
    assessment = RiskController(cfg.risk_policy, cfg.costs, cfg.instruments).assess(plan, account)
    print("\n".join(assessment_lines(assessment, spec)))
    if not args.sans_journal:
        path = cfg.paths.project_root / _RISK_JOURNAL
        path.parent.mkdir(parents=True, exist_ok=True)
        record = {"ecrit_utc": format_ns_iso(time.time_ns()), "fluxes": __version__, **assessment.to_dict()}
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(f"Décision journalisée sur votre PC (hors Git) : {path}")
    return _RISK_CODES[assessment.verdict]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fluxes", description="FLUXES - aide à la décision (aucun ordre).")
    parser.add_argument("--version", action="version", version=f"FLUXES {__version__}")
    parser.add_argument("-v", "--verbose", action="store_true", help="journaux aussi sur la console")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="état de la configuration et des blocages").set_defaults(func=cmd_status)
    config = sub.add_parser("config", help="configuration").add_subparsers(
        dest="config_command", required=True
    )
    config.add_parser("check", help="valider les fichiers YAML").set_defaults(func=cmd_config_check)

    fgx = sub.add_parser("federgex", help="source FederGEX").add_subparsers(
        dest="federgex_command", required=True
    )
    fgx.add_parser("status", help="configuration et budget de requêtes").set_defaults(
        func=cmd_federgex_status
    )
    probe = fgx.add_parser("probe", help="quelques snapshots réels, archivés, puis rapport de découverte")
    probe.add_argument("--channels", nargs="+", metavar="CANAL", help="par défaut : canaux actifs")
    probe.add_argument("--samples", type=int, default=3, help="échantillons par canal (1 à 50, défaut 3)")
    probe.add_argument("--interval", type=float, default=None, help="secondes entre deux tours")
    probe.set_defaults(func=cmd_federgex_probe)
    disc = fgx.add_parser("discover", help="rapport de découverte à partir de l'archive locale")
    disc.add_argument("--channels", nargs="+", metavar="CANAL")
    disc.add_argument("--last", type=int, default=500, help="nombre maximal de snapshots récents par canal")
    disc.set_defaults(func=cmd_federgex_discover)
    suivre = fgx.add_parser("suivre", help="snapshots réels normalisés et contrôlés, une ligne par réponse")
    suivre.add_argument("--canaux", nargs="+", metavar="CANAL", help="par défaut : canaux actifs (SPX SPY)")
    suivre.add_argument("--duree", type=float, default=600.0, help="durée en secondes (défaut 600)")
    suivre.add_argument("--intervalle", type=float, default=None, help="secondes entre deux tours (défaut 5)")
    suivre.add_argument(
        "--calme",
        action="store_true",
        help="n'afficher qu'un changement d'état par canal et un résumé toutes les 5 minutes",
    )
    suivre.set_defaults(func=cmd_federgex_suivre)
    rejouer = fgx.add_parser(
        "rejouer", help="le même moteur sur les réponses archivées, puis l'audit des champs"
    )
    rejouer.add_argument("--canaux", nargs="+", metavar="CANAL", help="par défaut : canaux actifs (SPX SPY)")
    rejouer.add_argument("--jour", metavar="AAAA-MM-JJ", help="un seul jour d'archive (défaut : tous)")
    rejouer.add_argument(
        "--resume",
        action="store_true",
        help="seulement l'audit des champs et le bilan des moteurs options, sans les lignes",
    )
    rejouer.add_argument(
        "--sans-fichier",
        action="store_true",
        help="ne pas écrire les états et événements des moteurs options dans reports/options",
    )
    rejouer.add_argument("--donnees-de-test", action="store_true", help=argparse.SUPPRESS)
    rejouer.set_defaults(func=cmd_federgex_rejouer)

    qtw = sub.add_parser("quantower", help="passerelle de données Quantower (ES/MES)").add_subparsers(
        dest="quantower_command", required=True
    )
    recette = qtw.add_parser("recette", help="recette live en 8 critères de la passerelle Quantower")
    recette.add_argument("--duree", type=float, default=300.0, help="durée d'écoute en secondes (défaut 300)")
    recette.add_argument(
        "--port", type=int, default=None, help="port local (défaut : config/sources/quantower.yaml)"
    )
    stockage = recette.add_mutually_exclusive_group()
    stockage.add_argument(
        "--enregistrer",
        action="store_true",
        help="enregistrer les messages bruts puis les rejouer (critère 7) ; "
        "actif par défaut si config/sources/quantower.yaml le prévoit",
    )
    stockage.add_argument(
        "--sans-enregistrement",
        action="store_true",
        help="ne rien stocker pendant cette recette (le critère 7 reste alors NON TESTÉ)",
    )
    recette.set_defaults(func=cmd_quantower_recette)

    ofl = sub.add_parser("orderflow", help="moteur order flow (ES/MES, passerelle Quantower)").add_subparsers(
        dest="orderflow_command", required=True
    )
    of_rejouer = ofl.add_parser("rejouer", help="barres order flow sur la passerelle enregistrée")
    of_rejouer.add_argument(
        "--jour", metavar="AAAA-MM-JJ", help="un seul jour d'archive (UTC ; défaut : tous)"
    )
    of_rejouer.add_argument(
        "--resume", action="store_true", help="seulement le bilan, sans une ligne par barre"
    )
    of_rejouer.add_argument(
        "--enregistrement",
        metavar="IDENTIFIANT",
        help="un seul enregistrement (identifiant affiché à la fin de « suivre » ; défaut : tous)",
    )
    of_rejouer.add_argument(
        "--resultats",
        action="store_true",
        help="mesurer ce qui a suivi chaque barre de la séance et chaque événement, par horizon, après "
        "coûts (config/horizons.yaml) : description de l'échantillon, pas une validation",
    )
    of_rejouer.add_argument("--donnees-de-test", action="store_true", help=argparse.SUPPRESS)
    of_suivre = ofl.add_parser("suivre", help="barres order flow en direct depuis la passerelle Quantower")
    of_suivre.add_argument(
        "--duree", type=float, default=3600.0, help="durée d'écoute en secondes (défaut 3600)"
    )
    of_suivre.add_argument(
        "--port", type=int, default=None, help="port local (défaut : config/sources/quantower.yaml)"
    )
    of_stockage = of_suivre.add_mutually_exclusive_group()
    of_stockage.add_argument(
        "--enregistrer",
        action="store_true",
        help="enregistrer le flux brut (liaisons Rithmic) ; actif par défaut si "
        "config/sources/quantower.yaml le prévoit",
    )
    of_stockage.add_argument(
        "--sans-enregistrement", action="store_true", help="ne rien stocker pendant ce suivi"
    )
    of_suivre.add_argument("--donnees-de-test", action="store_true", help=argparse.SUPPRESS)
    for command in (of_rejouer, of_suivre):
        command.add_argument("--symboles", nargs="+", metavar="SYMBOLE", help="ex. ESZ6 (défaut : tous)")
        command.add_argument(
            "--barre", type=float, default=60.0, help="durée d'une barre en secondes (défaut 60)"
        )
        command.add_argument(
            "--sans-fichier",
            action="store_true",
            help="ne pas écrire les barres détaillées dans reports/orderflow",
        )
    of_rejouer.set_defaults(func=cmd_orderflow_rejouer)
    of_suivre.set_defaults(func=cmd_orderflow_suivre)

    seance = sub.add_parser(
        "seance", help="une séance entière en une commande : contrôles, FederGEX et ES/MES, inventaire"
    )
    fin = seance.add_mutually_exclusive_group()
    fin.add_argument(
        "--jusqua",
        metavar="HH:MM",
        help="heure de fin, New York (défaut : fin de la séance régulière, 16:00)",
    )
    fin.add_argument(
        "--duree", type=float, default=None, help="durée en secondes (au lieu d'une heure de fin)"
    )
    seance.add_argument("--sans-federgex", action="store_true", help="ne collecter que ES/MES")
    seance.add_argument("--sans-orderflow", action="store_true", help="ne collecter que FederGEX")
    seance.add_argument(
        "--port", type=int, default=None, help="port local (défaut : config/sources/quantower.yaml)"
    )
    seance.add_argument("--symboles", nargs="+", metavar="SYMBOLE", help="ex. ESZ6 (défaut : tous)")
    seance.add_argument("--barre", type=float, default=60.0, help="durée d'une barre en secondes (défaut 60)")
    seance.add_argument(
        "--sans-horloge", action="store_true", help="ne pas mesurer l'écart de l'horloge du PC"
    )
    seance.add_argument(
        "--malgre-horloge",
        action="store_true",
        help="collecter même si l'horloge du PC est hors tolérance (l'écart est inscrit au bilan)",
    )
    seance.add_argument("--donnees-de-test", action="store_true", help=argparse.SUPPRESS)
    seance.set_defaults(func=cmd_seance)

    sceller = sub.add_parser(
        "sceller",
        help="sceller, après vérification de chaque ligne, les segments d'archive laissés ouverts par une "
        "collecte interrompue (coupure, plantage)",
    )
    sceller.add_argument("--donnees-de-test", action="store_true", help=argparse.SUPPRESS)
    sceller.set_defaults(func=cmd_sceller)

    inventaire = sub.add_parser(
        "inventaire", help="ce que contient l'archive locale pour un jour de séance, et ses trous"
    )
    inventaire.add_argument("--jour", metavar="AAAA-MM-JJ", help="jour de New York (défaut : aujourd'hui)")
    inventaire.add_argument("--donnees-de-test", action="store_true", help=argparse.SUPPRESS)
    inventaire.set_defaults(func=cmd_inventaire)

    audit = sub.add_parser(
        "audit", help="audits de recherche (lecture seule) : ce que vos archives contiennent vraiment"
    ).add_subparsers(dest="audit_command", required=True)
    donnees = audit.add_parser(
        "donnees",
        help="audit des données, source par source : archivé, exploitable, intégré (rapport et tables)",
    )
    donnees.add_argument("--jours", nargs="+", metavar="AAAA-MM-JJ", help="jours de New York (défaut : tous)")
    donnees.add_argument(
        "--tables", nargs="+", metavar="FICHIER", help="tables de fusion (défaut : toutes, reports/resultats)"
    )
    donnees.add_argument(
        "--sans-fusion", action="store_true", help="ne pas lire les tables de fusion (niveau intégré)"
    )
    donnees.add_argument("--donnees-de-test", action="store_true", help=argparse.SUPPRESS)
    donnees.set_defaults(func=cmd_audit_donnees)

    recherche = sub.add_parser(
        "recherche", help="recherche quantitative (lecture seule) : mesures et tests sur vos archives"
    ).add_subparsers(dest="recherche_command", required=True)
    rec_of = recherche.add_parser(
        "orderflow",
        help="les 14 dimensions order flow par barre, leurs statistiques et leur lien avec le futur",
    )
    rec_of.add_argument("--jours", nargs="+", metavar="AAAA-MM-JJ", help="jours de New York (défaut : tous)")
    rec_of.add_argument("--symboles", nargs="+", metavar="SYMBOLE", help="ex. ESZ6 (défaut : tous)")
    rec_of.add_argument("--barre", type=float, default=60.0, help="durée d'une barre en secondes (défaut 60)")
    rec_of.add_argument(
        "--tirages", type=int, default=5000, help="tirages du placebo et des intervalles (défaut 5000)"
    )
    rec_of.add_argument("--graine", type=int, default=20261213, help="graine des tirages (défaut 20261213)")
    rec_of.add_argument(
        "--barres",
        metavar="DOSSIER",
        help="reprendre les barres déjà mesurées d'un rapport précédent (reports/recherche/<dossier>) au "
        "lieu de rejouer l'archive : quelques secondes au lieu du rejeu",
    )
    rec_of.add_argument("--donnees-de-test", action="store_true", help=argparse.SUPPRESS)
    rec_of.set_defaults(func=cmd_recherche_orderflow)
    rec_ev = recherche.add_parser(
        "evenements",
        help="études d'événements sur vos tables de fusion : placebos nombreux et corrections sur la famille",
    )
    rec_ev.add_argument(
        "--tables", nargs="+", metavar="FICHIER", help="tables de fusion (défaut : toutes, reports/resultats)"
    )
    rec_ev.add_argument(
        "--empreinte", help="empreinte des moteurs étudiée, quand les tables en mêlent plusieurs"
    )
    rec_ev.add_argument(
        "--tirages",
        type=int,
        default=None,
        help="tirages du placebo (défaut : 20 par hypothèse, au moins 9999)",
    )
    rec_ev.add_argument("--graine", type=int, default=20261213, help="graine des tirages (défaut 20261213)")
    rec_ev.add_argument(
        "--coeurs",
        type=int,
        default=1,
        help="cœurs du processeur pour le calcul (défaut 1 : charge douce ; mêmes résultats)",
    )
    rec_ev.add_argument("--sans-fichier", action="store_true", help="ne rien écrire dans reports/recherche")
    rec_ev.set_defaults(func=cmd_recherche_evenements)
    rec_h = recherche.add_parser(
        "heure", help="diagnostic du placebo à heure identique : couverture des séances et heures communes"
    )
    rec_h.add_argument(
        "--tables", nargs="+", metavar="FICHIER", help="tables de fusion (défaut : toutes, reports/resultats)"
    )
    rec_h.add_argument(
        "--empreinte", help="empreinte des moteurs étudiée, quand les tables en mêlent plusieurs"
    )
    rec_h.add_argument(
        "--sans-seance",
        action="append",
        metavar="AAAA-MM-JJ",
        help="séance laissée de côté (à répéter pour plusieurs), par exemple une séance partielle",
    )
    rec_h.add_argument("--graine", type=int, default=20261213, help="graine des tirages (défaut 20261213)")
    rec_h.add_argument("--coeurs", type=int, default=1, help="cœurs du processeur (défaut 1 : charge douce)")
    rec_h.add_argument("--sans-fichier", action="store_true", help="ne rien écrire dans reports/recherche")
    rec_h.set_defaults(func=cmd_recherche_heure)
    rec_in = recherche.add_parser(
        "interactions",
        help="conditions seules, par deux et par trois, familles de sources A à H, niveaux 1 à 3 (phase 4)",
    )
    rec_in.add_argument(
        "--tables", nargs="+", metavar="FICHIER", help="tables de fusion (défaut : toutes, reports/resultats)"
    )
    rec_in.add_argument(
        "--empreinte", help="empreinte des moteurs étudiée, quand les tables en mêlent plusieurs"
    )
    rec_in.add_argument(
        "--barres", metavar="DOSSIER", help="dossier d'une « recherche orderflow » : ses mesures par barre"
    )
    rec_in.add_argument(
        "--sans-seance",
        action="append",
        metavar="AAAA-MM-JJ",
        help="séance laissée de côté (à répéter pour plusieurs), par exemple une séance partielle",
    )
    rec_in.add_argument(
        "--tirages", type=int, default=1999, help="tirages du placebo du décalage (défaut 1999)"
    )
    rec_in.add_argument("--graine", type=int, default=20261213, help="graine des tirages (défaut 20261213)")
    rec_in.add_argument(
        "--max-conjonctions", type=int, default=8000, help="paires et triplets testés au plus (défaut 8000)"
    )
    rec_in.add_argument("--sans-triplets", action="store_true", help="paires seulement")
    rec_in.add_argument("--coeurs", type=int, default=1, help="cœurs du processeur (défaut 1 : charge douce)")
    rec_in.add_argument("--sans-fichier", action="store_true", help="ne rien écrire dans reports/recherche")
    rec_in.set_defaults(func=cmd_recherche_interactions)
    rec_rg = recherche.add_parser(
        "regimes",
        help="les confluences gelées par régime de marché (haussier, baissier, latéral), étude séparée",
    )
    rec_rg.add_argument(
        "--tables", nargs="+", metavar="FICHIER", help="tables de fusion (défaut : toutes, reports/resultats)"
    )
    rec_rg.add_argument(
        "--sans-seance",
        action="append",
        metavar="AAAA-MM-JJ",
        help="séance de découverte laissée de côté (à répéter), par exemple une séance partielle ; jamais "
        "une séance après le gel",
    )
    rec_rg.add_argument("--sans-fichier", action="store_true", help="ne rien écrire dans reports/recherche")
    rec_rg.set_defaults(func=cmd_recherche_regimes)
    rec_lv = recherche.add_parser(
        "livrables",
        help="livrables 5, 6 et 7 : configurations A à F chiffrées, régimes, moteur de contradictions",
    )
    rec_lv.add_argument(
        "--tables", nargs="+", metavar="FICHIER", help="tables de fusion (défaut : toutes, reports/resultats)"
    )
    rec_lv.add_argument(
        "--sans-seance",
        action="append",
        metavar="AAAA-MM-JJ",
        help="séance d'archive laissée de côté (à répéter), par exemple une séance partielle ; jamais une "
        "séance après le 2026-12-13",
    )
    rec_lv.add_argument("--sans-fichier", action="store_true", help="ne rien écrire dans reports/recherche")
    rec_lv.set_defaults(func=cmd_recherche_livrables)
    rec_v2 = recherche.add_parser(
        "regimes-v2",
        help="régimes V2 : confluences gelées et fiches A à F par sens et par régime, étude gelée le "
        "2026-12-14 avant sa fenêtre",
    )
    rec_v2.add_argument(
        "--tables", nargs="+", metavar="FICHIER", help="tables de fusion (défaut : toutes, reports/resultats)"
    )
    rec_v2.add_argument(
        "--sans-seance",
        action="append",
        metavar="AAAA-MM-JJ",
        help="séance de découverte laissée de côté (à répéter), par exemple une séance partielle ; jamais "
        "une séance à partir du 2026-12-14",
    )
    rec_v2.add_argument("--sans-fichier", action="store_true", help="ne rien écrire dans reports/recherche")
    rec_v2.set_defaults(func=cmd_recherche_regimes_v2)

    valider = sub.add_parser(
        "valider", help="contrôler les moteurs sur vos données réelles archivées (lecture seule)"
    ).add_subparsers(dest="valider_command", required=True)
    val_options = valider.add_parser(
        "options",
        help="moteurs options v1 sur vos réponses FederGEX : horodatages, fraîcheur, régimes, déterminisme",
    )
    val_options.add_argument(
        "--canaux", nargs="+", metavar="CANAL", help="par défaut : canaux actifs (SPX SPY)"
    )
    val_options.add_argument(
        "--jour", metavar="AAAA-MM-JJ", help="un seul jour d'archive (UTC ; défaut : tous)"
    )
    val_options.add_argument(
        "--sans-fichier", action="store_true", help="ne rien écrire dans reports/validation"
    )
    val_options.add_argument("--donnees-de-test", action="store_true", help=argparse.SUPPRESS)
    val_options.set_defaults(func=cmd_valider_options)
    val_cross = valider.add_parser(
        "intermarche",
        help="moteur inter-marchés v1 sur vos enregistrements ES et réponses FederGEX : paires, basis, "
        "correspondance des niveaux, décalage",
    )
    val_cross.add_argument(
        "--jour", metavar="AAAA-MM-JJ", help="un seul jour d'archive (UTC ; défaut : tous)"
    )
    val_cross.add_argument("--symboles", nargs="+", metavar="SYMBOLE", help="ex. ESZ6 (défaut : tous)")
    val_cross.add_argument(
        "--barre", type=float, default=60.0, help="durée d'une barre en secondes (défaut 60)"
    )
    val_cross.add_argument(
        "--sans-fichier", action="store_true", help="ne rien écrire dans reports/validation"
    )
    val_cross.add_argument("--donnees-de-test", action="store_true", help=argparse.SUPPRESS)
    val_cross.set_defaults(func=cmd_valider_intermarche)

    confluences = sub.add_parser(
        "confluences",
        help="confluences gelées avant d'être jugées sur les séances suivantes (cahier 6, 10, 12)",
    ).add_subparsers(dest="confluences_command", required=True)
    geler = confluences.add_parser(
        "geler", help="geler vos confluences candidates (jamais modifiées ensuite), avec leur hypothèse"
    )
    geler.add_argument(
        "--fichier", help="fichier des candidates (défaut : candidates_file de config/confluences.yaml)"
    )
    geler.add_argument(
        "--barre", type=float, default=60.0, help="durée d'une barre en secondes de vos rejeux (défaut 60)"
    )
    geler.set_defaults(func=cmd_confluences_geler)
    evaluer = confluences.add_parser(
        "evaluer", help="juger les confluences gelées sur les tables de fusion de vos rejeux (lecture seule)"
    )
    evaluer.add_argument(
        "--tables", nargs="+", metavar="FICHIER", help="tables de fusion (défaut : toutes, reports/resultats)"
    )
    evaluer.add_argument(
        "--sans-fichier", action="store_true", help="ne rien écrire dans reports/confluences"
    )
    evaluer.set_defaults(func=cmd_confluences_evaluer)

    decouverte = sub.add_parser(
        "decouverte",
        help="moteur de découverte : nouvelles confluences cherchées dans vos tables de fusion (recherche)",
    ).add_subparsers(dest="decouverte_command", required=True)
    explorer = decouverte.add_parser(
        "explorer",
        help="explorer les séances anciennes, valider sur les récentes, garder les candidates",
    )
    explorer.add_argument(
        "--tables", nargs="+", metavar="FICHIER", help="tables de fusion (défaut : toutes, reports/resultats)"
    )
    explorer.add_argument(
        "--empreinte", help="empreinte des moteurs étudiée, quand les tables en mêlent plusieurs"
    )
    explorer.add_argument(
        "--diagnostic",
        action="store_true",
        help="ce que le moteur voit déjà : rien n'est écrit, rien n'est validé",
    )
    explorer.set_defaults(func=cmd_decouverte_explorer)

    labo = sub.add_parser(
        "laboratoire",
        help="laboratoire de recherche : couverture, event studies, confluences, validation, modèles, "
        "configurations A à F (lecture seule, exploratoire)",
    )
    labo.add_argument(
        "--tables", nargs="+", metavar="FICHIER", help="tables de fusion (défaut : toutes, reports/resultats)"
    )
    labo.add_argument(
        "--empreinte", help="empreinte des moteurs étudiée, quand les tables en mêlent plusieurs"
    )
    labo.add_argument(
        "--sans-fichier",
        action="store_true",
        help="afficher le résumé sans rien écrire dans reports/laboratoire",
    )
    labo.set_defaults(func=cmd_laboratoire)

    contradictions = sub.add_parser(
        "contradictions",
        help="moteur de contradictions (cahier 6) : désaccords, données périmées ou manquantes (lecture)",
    ).add_subparsers(dest="contradictions_command", required=True)
    analyser = contradictions.add_parser(
        "analyser", help="les règles de contradiction sur chaque barre des tables de fusion de vos rejeux"
    )
    analyser.add_argument(
        "--tables", nargs="+", metavar="FICHIER", help="tables de fusion (défaut : toutes, reports/resultats)"
    )
    analyser.add_argument(
        "--sans-fichier", action="store_true", help="ne rien écrire dans reports/contradictions"
    )
    analyser.set_defaults(func=cmd_contradictions_analyser)

    configurations = sub.add_parser(
        "configurations",
        help="configurations A à F (cahier 6, 12) : fiches écrites avant d'être jugées (lecture seule)",
    ).add_subparsers(dest="configurations_command", required=True)
    lister = configurations.add_parser(
        "lister", help="les fiches de research/specs, telles qu'écrites, vérifiées"
    )
    lister.set_defaults(func=cmd_configurations_lister)
    evaluer_conf = configurations.add_parser(
        "evaluer",
        help="occurrences, positions virtuelles et verdicts des fiches sur les tables de fusion (lecture)",
    )
    evaluer_conf.add_argument(
        "--tables", nargs="+", metavar="FICHIER", help="tables de fusion (défaut : toutes, reports/resultats)"
    )
    evaluer_conf.add_argument(
        "--sans-fichier", action="store_true", help="ne rien écrire dans reports/configurations"
    )
    evaluer_conf.set_defaults(func=cmd_configurations_evaluer)

    risque = sub.add_parser(
        "risque",
        help="contrôleur de risque (cahier 11) : vérifier un plan contre votre politique, aucun ordre",
    ).add_subparsers(dest="risque_command", required=True)
    evaluer_risque = risque.add_parser(
        "evaluer", help="RISK ACCEPTABLE / WARNING / REJECTED pour un plan saisi (prix en points)"
    )
    evaluer_risque.add_argument("--instrument", required=True, help="ES ou MES")
    evaluer_risque.add_argument("--sens", required=True, choices=["achat", "vente"])
    evaluer_risque.add_argument("--entree", required=True, help="prix d'entrée en points (ex. 6850,25)")
    evaluer_risque.add_argument("--stop", required=True, help="prix d'invalidation en points")
    evaluer_risque.add_argument("--objectif", help="prix objectif en points (facultatif)")
    evaluer_risque.add_argument("--contrats", type=int, default=1, help="nombre de contrats (défaut 1)")
    evaluer_risque.add_argument(
        "--horizon",
        choices=list(_RISK_HORIZONS),
        default="intraday",
        help="durée de détention envisagée : scalping, intraday (défaut) ou journee (jusqu'à 16:00 New York)",
    )
    evaluer_risque.add_argument(
        "--heure", metavar="HH:MM", help="heure New York du plan (défaut : maintenant)"
    )
    evaluer_risque.add_argument("--solde", help="solde actuel du compte, en dollars")
    evaluer_risque.add_argument("--plus-haut", help="plus haut solde atteint, gains latents compris")
    evaluer_risque.add_argument("--resultat-jour", help="résultat net des positions closes aujourd'hui")
    evaluer_risque.add_argument("--pertes-consecutives", type=int, help="pertes consécutives aujourd'hui")
    evaluer_risque.add_argument(
        "--detenus", nargs="+", metavar="RACINE=N", help="contrats déjà détenus (ex. MES=1)"
    )
    evaluer_risque.add_argument(
        "--sans-journal", action="store_true", help="ne pas journaliser la décision (research/private)"
    )
    evaluer_risque.set_defaults(func=cmd_risque_evaluer)

    conformite = sub.add_parser("conformite", help="état de chaque exigence du cahier des charges")
    conformite.add_argument("--details", action="store_true", help="lister chaque exigence")
    conformite.add_argument(
        "--statut", nargs="+", type=conf.Statut, choices=list(conf.Statut), help="filtrer par état"
    )
    conformite.add_argument(
        "--chapitre", nargs="+", metavar="N", help="filtrer par chapitre (0 à 18, DF, PI)"
    )
    conformite.add_argument("--ecrire", action="store_true", help=f"régénérer {conf.MATRICE_MD}")
    conformite.add_argument(
        "--cahier",
        type=Path,
        metavar="FICHIER",
        help=f"votre exemplaire du cahier en texte UTF-8 (défaut : {conf.CAHIER_REFERENCE})",
    )
    conformite.set_defaults(func=cmd_conformite)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # a redirected Windows console may not encode every character
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(errors="replace")
    args = build_parser().parse_args(argv)
    try:
        code: int = args.func(args)
    except FluxesError as exc:
        print(f"ERREUR ({type(exc).__name__}) : {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Interrompu.", file=sys.stderr)
        return 130
    return code


if __name__ == "__main__":
    raise SystemExit(main())
