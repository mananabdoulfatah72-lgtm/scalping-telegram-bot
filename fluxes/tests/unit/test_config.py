from __future__ import annotations

import shutil
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from fluxes.config.loader import find_project_root, load_config, load_secrets
from fluxes.config.models import FederGexSettings, RithmicSettings
from fluxes.config.risk_policy import NO_CUTOFF, RiskPolicy
from fluxes.config.secrets import ENV_NAMES, Secrets
from fluxes.config.yaml_strict import load_yaml_text
from fluxes.core.errors import ConfigurationError, SecretMissingError
from fluxes.observability.redaction import clear_registered_secrets, redact

pytestmark = pytest.mark.unit


@pytest.fixture
def project_copy(tmp_path: Path, project_root: Path) -> Path:
    """Copy of the real config tree so tests can mutate it without touching the repository."""
    shutil.copytree(project_root / "config", tmp_path / "config")
    shutil.copy(project_root / "pyproject.toml", tmp_path / "pyproject.toml")
    return tmp_path


def _edit(root: Path, rel: str, mutate: Any) -> None:
    path = root / "config" / rel
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    mutate(data)
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


# ------------------------------------------------------------------ real project configuration
def test_repository_configuration_loads(project_root: Path) -> None:
    cfg = load_config(project_root, environ={})
    assert cfg.general.runtime.data_mode.value == "LIVE"
    assert set(cfg.instruments) >= {"ES", "MES", "SPX", "SPY"}
    assert cfg.paths.data_dir == project_root / "data"
    assert len(cfg.config_hash) == 64


def test_provider_facts_come_from_documentation(project_root: Path) -> None:
    cfg = load_config(project_root, environ={})
    api = cfg.federgex.api
    # Values copied from the user's FederGEX documentation (personal area), with their source.
    assert cfg.federgex.api_configured
    assert api.base_url == "https://app.federgex.com"
    assert api.snapshot_path_template == "/api/v1/snapshot?channel={ticker}"
    assert (api.auth.method, api.auth.name, api.auth.scheme) == ("header", "x-api-key", None)
    limits = api.documented_rate_limit
    assert (limits.max_requests_per_minute, limits.max_requests_per_minute_per_ip) == (30, 60)
    assert (limits.burst_max_requests, limits.burst_window_seconds) == (3, 5.0)
    assert limits.source
    assert cfg.federgex.effective_max_requests_per_minute == 24  # local cap below the key limit
    # Rithmic stays blocked until the connection method is authorised in writing.
    assert "integration.status is BLOCKED_PENDING_AUTHORIZATION" in cfg.rithmic.connection_blockers()


def test_documented_limits_need_a_source(project_root: Path) -> None:
    data = yaml.safe_load((project_root / "config/sources/federgex.yaml").read_text(encoding="utf-8"))
    data["api"]["documented_rate_limit"]["source"] = None
    with pytest.raises(ValidationError, match="must state its source"):
        FederGexSettings.model_validate(data)
    data["api"]["documented_rate_limit"].update(source="doc", burst_window_seconds=None)
    with pytest.raises(ValidationError, match="go together"):
        FederGexSettings.model_validate(data)


def test_apex_policy_holds_the_legacy_50k_rules_and_your_limits(project_root: Path) -> None:
    policy = load_config(project_root, environ={}).risk_policy
    account = policy.account
    assert "Legacy 50K" in (policy.product_reference or "")
    assert (account.starting_balance_usd, account.profit_target_usd) == (50000, 3000)
    assert (account.trailing_drawdown_usd, account.trailing_mode) == (2500, "INTRADAY_UNREALIZED")
    assert account.trailing_threshold_cap_usd == 53000  # the THRESHOLD stops at 53,000, not the balance
    assert account.provider_daily_loss_limit_usd is None and account.min_trading_days == 7
    assert account.max_contracts == {"ES": 10, "MES": 100}
    assert policy.session.flat_by == "16:59"
    # Apex rules confirmed by the official text the user provided, internal limits all declared by
    # the user (2026-12-04): the policy is complete, hence it can be and is verified
    assert policy.verified and policy.is_complete and policy.missing_fields() == []
    source = policy.verified_source or ""
    assert "fournis par vous" in source and "limites internes declarees par vous" in source
    limits = policy.internal_limits
    assert (limits.max_risk_per_trade_usd, limits.daily_loss_limit_usd) == (Decimal(250), Decimal(500))
    assert (limits.reward_risk_target, limits.daily_profit_target_usd) == (Decimal(2), Decimal(500))
    assert (limits.max_consecutive_losses, limits.emergency_margin_usd) == (2, Decimal(750))
    assert limits.losses_include_costs is True  # 250 $ and 500 $ include commissions and slippage
    # no internal cut-off: an explicit decision, not a missing value; only Apex's flat_by applies
    assert policy.session.no_new_trades_after == NO_CUTOFF


def test_no_cutoff_is_a_decision_and_null_is_not(project_root: Path) -> None:
    data = yaml.safe_load((project_root / "config/risk/apex_50k.yaml").read_text(encoding="utf-8"))
    data["session"].update(no_new_trades_after=NO_CUTOFF, flat_by="16:55")
    assert RiskPolicy.model_validate(data).is_complete  # NONE never compared with flat_by
    data.update(verified=False)
    data["session"].update(no_new_trades_after=None)
    assert RiskPolicy.model_validate(data).missing_fields() == ["session.no_new_trades_after"]


def test_reference_cost_model_uses_the_apex_rithmic_commissions(project_root: Path) -> None:
    costs = load_config(project_root, environ={}).costs
    model = costs.models[costs.reference_model]
    assert model.status == "COMPLETE" and model.missing() == []
    assert model.commission_round_turn_usd == {"ES": Decimal("3.98"), "MES": Decimal("1.02")}


def test_quantower_bridge_is_loopback_only_and_records_under_a_cited_rights_decision(
    project_root: Path,
) -> None:
    qt = load_config(project_root, environ={}).quantower
    assert (qt.bridge.host, qt.bridge.port) == ("127.0.0.1", 47011)
    assert qt.instruments == ["ES", "MES"] and qt.depth.requested_levels == 10
    assert qt.recording.default_enabled is True
    assert "2026-12-04" in (qt.recording.rights_reference or "")


def test_config_hash_is_stable(project_root: Path) -> None:
    assert (
        load_config(project_root, environ={}).config_hash == load_config(project_root, environ={}).config_hash
    )


def test_path_overrides_from_environment(project_copy: Path, tmp_path: Path) -> None:
    target = tmp_path / "elsewhere" / "data"
    cfg = load_config(project_copy, environ={"FLUXES_DATA_DIR": str(target)})
    assert cfg.paths.data_dir == target.resolve()


def test_find_project_root(project_copy: Path) -> None:
    nested = project_copy / "a" / "b"
    nested.mkdir(parents=True)
    assert find_project_root(nested, environ={}) == project_copy
    assert find_project_root(environ={"FLUXES_HOME": str(project_copy)}) == project_copy
    with pytest.raises(ConfigurationError):
        find_project_root(environ={"FLUXES_HOME": str(project_copy / "a")})


# ------------------------------------------------------------------ validation failures
@pytest.mark.parametrize(
    ("rel", "mutation", "message"),
    [
        (
            "sources/rithmic.yaml",
            lambda d: d.update(allowed_plants=["TICKER_PLANT", "ORDER_PLANT"]),
            "ORDER_PLANT",
        ),
        ("sources/rithmic.yaml", lambda d: d["storage"].update(store_raw_events=True), "storage_rights"),
        ("sources/federgex.yaml", lambda d: d["api"].update(base_url="http://insecure.example"), "https"),
        ("sources/federgex.yaml", lambda d: d["api"].update(snapshot_path_template="/snap"), "ticker"),
        ("sources/federgex.yaml", lambda d: d["channels"].update(enabled=["SPX", "XYZ"]), "XYZ"),
        ("sources/federgex.yaml", lambda d: d["polling"].update(interval_seconds=1.0), "min_interval"),
        ("sources/federgex.yaml", lambda d: d["retry"].update(retry_on_status=[401]), "401"),
        ("sources/federgex.yaml", lambda d: d["polling"].update(intervall_seconds=4), "intervall"),
        ("fluxes.yaml", lambda d: d["runtime"].update(display_timezone="Mars/Olympus"), "time zone"),
        ("risk/apex_50k.yaml", lambda d: d["internal_limits"].update(emergency_margin_usd=None), "verified"),
        ("risk/apex_50k.yaml", lambda d: d["internal_limits"].update(losses_include_costs=None), "verified"),
        ("risk/apex_50k.yaml", lambda d: d["session"].update(no_new_trades_after="25:00"), "HH:MM"),
        ("risk/apex_50k.yaml", lambda d: d["session"].update(no_new_trades_after="none"), "HH:MM"),
        ("risk/apex_50k.yaml", lambda d: d["session"].update(flat_by=NO_CUTOFF), "HH:MM"),
        ("risk/apex_50k.yaml", lambda d: d["account"].update(trailing_threshold_cap_usd=47000), "cap"),
        ("costs.yaml", lambda d: d.update(reference_model="missing"), "reference_model"),
        ("sources/quantower.yaml", lambda d: d["bridge"].update(host="0.0.0.0"), "127.0.0.1"),  # noqa: S104 - must be refused
        ("sources/quantower.yaml", lambda d: d.update(instruments=["ES", "NQ"]), "instruments"),
        ("sources/quantower.yaml", lambda d: d["depth"].update(requested_levels=0), "requested_levels"),
        ("sources/quantower.yaml", lambda d: d["recording"].update(rights_reference=" "), "rights_reference"),
        (
            "costs.yaml",
            lambda d: d["models"]["reference_v1"]["commission_round_turn_usd"].update(ES=None),
            "COMPLETE",
        ),
        ("orderflow.yaml", lambda d: d["imbalance"].update(ratio=1.0), "imbalance.ratio"),
        ("orderflow.yaml", lambda d: d.update(status="CALIBRATED"), "status"),  # no calibration documented
        ("orderflow.yaml", lambda d: d["imbalance"]["min_volume"].pop("MES"), "min_volume.MES"),
        ("orderflow.yaml", lambda d: d["absorption"].update(zone_ticks=0), "zone_ticks"),
        (
            "orderflow.yaml",
            lambda d: d["liquidity"].update(reconstitution_reference_multiple=1.0),
            "reconstitution_reference_multiple",
        ),
        (
            "risk/apex_50k.yaml",
            lambda d: d["internal_limits"].update(max_risk_per_trade_usd=600),
            "cannot exceed daily_loss_limit_usd",
        ),
    ],
)
def test_invalid_configuration_is_refused(project_copy: Path, rel: str, mutation: Any, message: str) -> None:
    _edit(project_copy, rel, mutation)
    with pytest.raises(ConfigurationError, match=message):
        load_config(project_copy, environ={})


def test_duplicate_yaml_keys_are_refused() -> None:
    with pytest.raises(ConfigurationError, match="duplicate YAML key 'trailing_drawdown_usd' at line 2"):
        load_yaml_text("trailing_drawdown_usd: 2500\ntrailing_drawdown_usd: 3000\n")


def test_federgex_channels_follow_the_specification(project_root: Path) -> None:
    # Spec 3.1: SPX and SPY first, NDX/QQQ/GLD/USO as context, polling every 3 to 5 s within the
    # documented limits. The enabled channels at the configured interval must fit the local cap.
    fgx = load_config(project_root, environ={}).federgex
    assert fgx.channels.priority == ["SPX", "SPY"]
    assert fgx.channels.context == ["NDX", "QQQ", "GLD", "USO"]
    assert fgx.channels.enabled == ["SPX", "SPY"]
    assert 3.0 <= fgx.polling.interval_seconds <= 5.0
    per_minute = len(fgx.channels.enabled) * 60.0 / fgx.polling.interval_seconds
    assert per_minute <= fgx.effective_max_requests_per_minute == 24


def test_configured_federgex_api(project_root: Path) -> None:
    data = yaml.safe_load((project_root / "config/sources/federgex.yaml").read_text(encoding="utf-8"))
    data["api"].update(base_url="https://api.example.test/", snapshot_path_template="/v1/{ticker}")
    data["api"]["auth"].update(method="header", name="X-Example-Key")
    data["api"]["documented_rate_limit"]["max_requests_per_minute"] = 20
    settings = FederGexSettings.model_validate(data)
    assert settings.api_configured and settings.api.base_url == "https://api.example.test"
    assert settings.effective_max_requests_per_minute == 20


def test_rithmic_blockers_clear_only_when_everything_is_documented(project_root: Path) -> None:
    data = yaml.safe_load((project_root / "config/sources/rithmic.yaml").read_text(encoding="utf-8"))
    data["integration"].update(
        status="AUTHORIZED", method="R_PROTOCOL_API", authorization_reference="ticket-1"
    )
    data["connection"].update(system_name="s", gateway="g", uri="wss://x", app_name="a", app_version="1")
    assert RithmicSettings.model_validate(data).connection_blockers() == []


def test_complete_verified_policy(project_root: Path) -> None:
    data = yaml.safe_load((project_root / "config/risk/apex_50k.yaml").read_text(encoding="utf-8"))
    data.update(
        product_reference="synthetic test product",
        verified=True,
        verified_on="2026-12-01",
        verified_source="synthetic test",
    )
    data["account"].update(
        starting_balance_usd=50000,
        trailing_drawdown_usd=2000,
        trailing_mode="END_OF_DAY",
        max_contracts={"ES": 2, "MES": 20},
    )
    data["internal_limits"].update(
        daily_loss_limit_usd=500, max_risk_per_trade_usd=200, emergency_margin_usd=500
    )
    data["session"].update(no_new_trades_after="15:30", flat_by="16:55")
    policy = RiskPolicy.model_validate(data)
    assert policy.is_complete and policy.verified
    assert policy.policy_hash() == RiskPolicy.model_validate(data).policy_hash()


# ------------------------------------------------------------------ secrets
def test_secrets_are_never_displayed() -> None:
    secrets = Secrets.from_environment({"FLUXES_FEDERGEX_API_KEY": "sk-test-123456"})
    assert "sk-test-123456" not in repr(secrets)
    assert secrets.presence() == {"FLUXES_FEDERGEX_API_KEY": True}
    assert secrets.require("federgex_api_key") == "sk-test-123456"
    with pytest.raises(SecretMissingError, match=r"\.env"):
        Secrets.from_environment({"FLUXES_FEDERGEX_API_KEY": " "}).require("federgex_api_key")


def test_fluxes_has_no_slot_for_trading_credentials(project_root: Path) -> None:
    """Directive of 2026-12-04: no trading credential in the project files, logs or Git."""
    assert set(ENV_NAMES.values()) == {"FLUXES_FEDERGEX_API_KEY"}
    template = (project_root / ".env.example").read_text(encoding="utf-8")
    variables = [
        line.split("=", 1)[0].strip()
        for line in template.splitlines()
        if "=" in line and not line.startswith("#")
    ]
    assert variables == ["FLUXES_FEDERGEX_API_KEY"]
    # a trading account credential put in the environment is not even read
    secrets = Secrets.from_environment({"FLUXES_RITHMIC_USER": "u", "FLUXES_RITHMIC_PASSWORD": "p"})
    assert list(secrets.values()) == []


def test_loaded_secrets_are_registered_for_redaction(tmp_path: Path) -> None:
    clear_registered_secrets()
    load_secrets(tmp_path, environ={"FLUXES_FEDERGEX_API_KEY": "zz-unique-secret-value"})
    assert redact("calling with zz-unique-secret-value") == "calling with ***REDACTED***"
    clear_registered_secrets()
