"""Load and validate the whole configuration; load secrets from the environment.

``load_config`` reads only YAML files (which never contain secrets) and returns a frozen
object with a ``config_hash`` recorded in run manifests for reproducibility.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

from fluxes.config.models import (
    ConfigurationSettings,
    ConfluenceSettings,
    ContradictionSettings,
    CostSettings,
    CrossMarketSettings,
    DiscoverySettings,
    FederGexSettings,
    GeneralSettings,
    HorizonSettings,
    MarketStructureSettings,
    OptionsSettings,
    OrderFlowAnalysisSettings,
    QualitySettings,
    QuantowerSettings,
    RithmicSettings,
    SessionsSettings,
    VolatilitySettings,
)
from fluxes.config.risk_policy import RiskPolicy
from fluxes.config.secrets import Secrets
from fluxes.config.yaml_strict import load_yaml_file
from fluxes.core.canonical import canonical_hash
from fluxes.core.errors import ConfigurationError
from fluxes.core.instruments import InstrumentSpec, load_instruments
from fluxes.observability.redaction import register_secret

CONFIG_FILES: Final = {
    "general": "fluxes.yaml",
    "instruments": "instruments.yaml",
    "sessions": "sessions.yaml",
    "federgex": "sources/federgex.yaml",
    "rithmic": "sources/rithmic.yaml",
    "quantower": "sources/quantower.yaml",
    "quality": "quality.yaml",
    "orderflow": "orderflow.yaml",
    "market_structure": "market_structure.yaml",
    "horizons": "horizons.yaml",
    "volatility": "volatility.yaml",
    "options": "options.yaml",
    "cross_market": "cross_market.yaml",
    "confluences": "confluences.yaml",
    "discovery": "decouverte.yaml",
    "contradictions": "contradictions.yaml",
    "configurations": "configurations.yaml",
    "costs": "costs.yaml",
    "risk": "risk/apex_50k.yaml",
}


@dataclass(frozen=True, slots=True)
class ResolvedPaths:
    project_root: Path
    config_dir: Path
    data_dir: Path
    log_dir: Path
    report_dir: Path


@dataclass(frozen=True, slots=True)
class FluxesConfig:
    paths: ResolvedPaths
    general: GeneralSettings
    instruments: dict[str, InstrumentSpec]
    sessions: SessionsSettings
    federgex: FederGexSettings
    rithmic: RithmicSettings
    quantower: QuantowerSettings
    quality: QualitySettings
    orderflow: OrderFlowAnalysisSettings
    market_structure: MarketStructureSettings
    horizons: HorizonSettings
    volatility: VolatilitySettings
    options: OptionsSettings
    cross_market: CrossMarketSettings
    confluences: ConfluenceSettings
    discovery: DiscoverySettings
    contradictions: ContradictionSettings
    configurations: ConfigurationSettings
    costs: CostSettings
    risk_policy: RiskPolicy
    config_hash: str


def find_project_root(start: Path | None = None, environ: Mapping[str, str] | None = None) -> Path:
    """FLUXES_HOME if set, else the first parent of ``start`` holding config/fluxes.yaml + pyproject.toml."""
    env = os.environ if environ is None else environ
    home = env.get("FLUXES_HOME", "").strip()
    if home:
        root = Path(home).expanduser().resolve()
        if not (root / "config" / "fluxes.yaml").is_file():
            raise ConfigurationError(f"FLUXES_HOME={root} does not contain config/fluxes.yaml")
        return root
    current = (start or Path.cwd()).resolve()
    for candidate in (current, *current.parents):
        if (candidate / "config" / "fluxes.yaml").is_file() and (candidate / "pyproject.toml").is_file():
            return candidate
    raise ConfigurationError(
        "FLUXES project root not found: run commands from the project folder or set FLUXES_HOME"
    )


def _validate[M: BaseModel](model: type[M], data: Any, origin: str) -> M:
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        raise ConfigurationError(f"{origin}: {exc}") from exc


def _resolve(root: Path, configured: str, env_value: str | None) -> Path:
    path = Path(env_value) if env_value else Path(configured)
    return (path if path.is_absolute() else root / path).resolve()


def load_config(project_root: Path | None = None, environ: Mapping[str, str] | None = None) -> FluxesConfig:
    env = os.environ if environ is None else environ
    root = find_project_root(environ=env) if project_root is None else project_root.resolve()
    config_dir = root / "config"
    raw = {key: load_yaml_file(config_dir / rel) for key, rel in CONFIG_FILES.items()}

    general = _validate(GeneralSettings, raw["general"], CONFIG_FILES["general"])
    paths = ResolvedPaths(
        project_root=root,
        config_dir=config_dir,
        data_dir=_resolve(root, general.paths.data_dir, env.get("FLUXES_DATA_DIR")),
        log_dir=_resolve(root, general.paths.log_dir, env.get("FLUXES_LOG_DIR")),
        report_dir=_resolve(root, general.paths.report_dir, env.get("FLUXES_REPORT_DIR")),
    )
    return FluxesConfig(
        paths=paths,
        general=general,
        instruments=load_instruments(raw["instruments"]),
        sessions=_validate(SessionsSettings, raw["sessions"], CONFIG_FILES["sessions"]),
        federgex=_validate(FederGexSettings, raw["federgex"], CONFIG_FILES["federgex"]),
        rithmic=_validate(RithmicSettings, raw["rithmic"], CONFIG_FILES["rithmic"]),
        quantower=_validate(QuantowerSettings, raw["quantower"], CONFIG_FILES["quantower"]),
        quality=_validate(QualitySettings, raw["quality"], CONFIG_FILES["quality"]),
        orderflow=_validate(OrderFlowAnalysisSettings, raw["orderflow"], CONFIG_FILES["orderflow"]),
        market_structure=_validate(
            MarketStructureSettings, raw["market_structure"], CONFIG_FILES["market_structure"]
        ),
        horizons=_validate(HorizonSettings, raw["horizons"], CONFIG_FILES["horizons"]),
        volatility=_validate(VolatilitySettings, raw["volatility"], CONFIG_FILES["volatility"]),
        options=_validate(OptionsSettings, raw["options"], CONFIG_FILES["options"]),
        cross_market=_validate(CrossMarketSettings, raw["cross_market"], CONFIG_FILES["cross_market"]),
        confluences=_validate(ConfluenceSettings, raw["confluences"], CONFIG_FILES["confluences"]),
        discovery=_validate(DiscoverySettings, raw["discovery"], CONFIG_FILES["discovery"]),
        contradictions=_validate(
            ContradictionSettings, raw["contradictions"], CONFIG_FILES["contradictions"]
        ),
        configurations=_validate(
            ConfigurationSettings, raw["configurations"], CONFIG_FILES["configurations"]
        ),
        costs=_validate(CostSettings, raw["costs"], CONFIG_FILES["costs"]),
        risk_policy=_validate(RiskPolicy, raw["risk"], CONFIG_FILES["risk"]),
        config_hash=canonical_hash(raw),
    )


def load_secrets(project_root: Path, environ: Mapping[str, str] | None = None) -> Secrets:
    """Read secrets. Without ``environ``, ``<project_root>/.env`` is loaded first WITHOUT
    overriding variables already set in the real environment."""
    if environ is None:
        load_dotenv(project_root / ".env", override=False)
        environ = os.environ
    secrets = Secrets.from_environment(environ)
    for value in secrets.values():
        register_secret(value)
    return secrets
