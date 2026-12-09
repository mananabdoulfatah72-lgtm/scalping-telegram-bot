"""French lines of a risk assessment (spec 11): the verdict, what spec 11 asks to show, the checks."""

from __future__ import annotations

from decimal import Decimal

from fluxes.core.instruments import InstrumentSpec
from fluxes.risk.controller import CENT, SIDE_LABELS, RiskAssessment, verdict_text


def usd(value: Decimal | None) -> str:
    if value is None:
        return "inconnu"
    return f"{value.quantize(CENT):,.2f} $".replace(",", " ").replace(".", ",")


def price(ticks: int | None, spec: InstrumentSpec) -> str:
    if ticks is None or spec.tick_size is None:
        return "aucun"
    return f"{Decimal(ticks) * spec.tick_size:.2f}".replace(".", ",")


def assessment_lines(a: RiskAssessment, spec: InstrumentSpec) -> list[str]:
    plan = a.plan
    ratio = "sans objectif" if a.reward_risk is None else f"1:{a.reward_risk}".replace(".", ",")
    lines = [
        f"{verdict_text(a.verdict)} - {SIDE_LABELS[plan.direction]} {plan.contracts} {plan.instrument}, "
        f"horizon {plan.horizon}",
        f"  Entrée {price(plan.entry_ticks, spec)} ; invalidation (stop) {price(plan.stop_ticks, spec)} "
        f"[{plan.stop_method}] ; objectif {price(plan.target_ticks, spec)} [{plan.target_method}]",
        f"  Risque : {a.risk_ticks} tick(s) = {usd(a.risk_usd)} (commissions {usd(a.commission_usd)}, "
        f"glissement estimé {usd(a.slippage_usd)}) ; risque maximal configuré {usd(a.max_risk_usd)}",
        f"  Gain visé net : {usd(a.reward_usd)} ; rendement/risque {ratio}",
        f"  Limite de perte journalière configurée : {usd(a.daily_loss_limit_usd)} ; résultat du jour "
        f"{usd(a.account.day_pnl_usd)} ; pertes consécutives : "
        f"{'inconnues' if a.account.consecutive_losses is None else a.account.consecutive_losses}",
        f"  Seuil de liquidation : {usd(a.threshold_usd)} ; distance : {usd(a.distance_usd)} ; "
        f"pire cas : {usd(a.worst_distance_usd)}",
        "  Contrôles :",
        *(f"    [{c.status.value}] {c.name} : {c.detail}" for c in a.checks),
    ]
    if a.alerts:
        lines.append("  Alertes d'exposition :")
        lines.extend(f"    - {alert}" for alert in a.alerts)
    lines.append(
        f"  Politique {a.policy_id} (empreinte {a.policy_hash[:12]}), coûts {a.costs.model_id}. "
        "FLUXES ne passe aucun ordre : la décision et l'exécution restent manuelles."
    )
    return lines
