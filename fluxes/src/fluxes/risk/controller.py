"""Risk controller v1 (spec 11): checks a trade PLAN against the account's risk policy and says
RISK ACCEPTABLE, RISK WARNING or RISK REJECTED, with every check and its reason.

Independent from detection: it receives a plan (instrument, direction, contracts, entry, stop, target,
latest exit implied by the horizon, data quality) and the account state, never the merits of a signal.
A REFUS on any check gives RISK REJECTED, whatever the scenario says (spec 11: a rejection always
prevails); an ALERTE or an INCONNU (a value nobody gave) gives RISK WARNING; otherwise RISK ACCEPTABLE.

Every number comes from config/risk/<policy>.yaml (``RiskPolicy``), config/costs.yaml and
config/instruments.yaml: no provider rule is written here. The plan's risk is what the account loses if
the stop is hit: stop distance x contracts x tick value, plus the round-turn commissions and the assumed
slippage of the entry (market) and of the stop, when the policy counts losses with their costs. The
worst case for the trailing threshold is the price going to the target without filling it, then back
to the stop: the threshold may have risen by the unrealized gain in between.

FLUXES passes no order: this only frames recommendations, you execute by hand. Pure: time is an input.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Final, Literal

from fluxes.config.models import CostSettings
from fluxes.config.risk_policy import NO_CUTOFF, RiskPolicy
from fluxes.contracts import risk as contract
from fluxes.core.enums import Direction, RiskVerdict
from fluxes.core.errors import ContractViolationError
from fluxes.core.instruments import InstrumentSpec
from fluxes.core.time import format_ns_iso, ns_to_zone
from fluxes.risk.account import AccountSnapshot, liquidation_threshold

FORMULA_ID: Final = "risque_v1"
CENT: Final = Decimal("0.01")
ZERO: Final = Decimal(0)


SIDE_LABELS: Final = {Direction.LONG: "ACHAT", Direction.SHORT: "VENTE", Direction.NONE: "AUCUN SENS"}


def verdict_text(verdict: RiskVerdict) -> str:
    """``RISK ACCEPTABLE``, ``RISK WARNING`` or ``RISK REJECTED``, as spec 11 writes them."""
    return verdict.value.replace("_", " ")


class CheckStatus(StrEnum):
    OK = "OK"
    INFO = "INFO"
    """Shown, never changes the verdict (e.g. the 1:2 reward/risk ideal, a reference, not a filter)."""
    ALERTE = "ALERTE"
    INCONNU = "INCONNU"
    """A value nobody gave: the check cannot be made (never guessed)."""
    REFUS = "REFUS"


@dataclass(frozen=True, slots=True)
class PlanCosts:
    """What one round trip costs, from the reference cost model (the same for every horizon)."""

    instrument: str
    model_id: str
    tick_value_usd: Decimal | None
    commission_round_turn_usd: Decimal | None
    """Per contract."""
    entry_slippage_ticks: Decimal
    stop_slippage_ticks: Decimal
    target_slippage_ticks: Decimal


OrderType = Literal["market", "stop", "limit"]


def plan_costs(costs: CostSettings, spec: InstrumentSpec, *, entry_order: OrderType = "market") -> PlanCosts:
    model = costs.models[costs.reference_model]
    slip = model.slippage_ticks_per_side
    return PlanCosts(
        instrument=spec.root,
        model_id=costs.reference_model,
        tick_value_usd=spec.tick_value_usd,
        commission_round_turn_usd=model.commission_round_turn_usd.get(spec.root),
        entry_slippage_ticks=slip[entry_order],
        stop_slippage_ticks=slip["stop"],
        target_slippage_ticks=slip["limit"],
    )


@dataclass(frozen=True, slots=True)
class TradePlan:
    instrument: str
    """Root of the contract (ES, MES)."""
    direction: Direction
    contracts: int
    entry_ticks: int
    stop_ticks: int
    target_ticks: int | None
    planned_ns: int
    """When the plan would be acted upon (source time)."""
    exit_by_ns: int | None
    """Latest exit the horizon implies (entry + holding time, or the end of the session); None: unknown."""
    horizon: str
    stop_method: str
    target_method: str
    data_ok: bool = True
    data_reasons: tuple[str, ...] = ()
    """Why the data behind the plan are not usable (stale, incomplete...): any gives a REFUS."""


@dataclass(frozen=True, slots=True)
class RiskCheck:
    name: str
    status: CheckStatus
    detail: str


@dataclass(frozen=True, slots=True)
class RiskAssessment:
    """Everything spec 11 asks to show for a plan, with the checks behind the verdict."""

    verdict: RiskVerdict
    checks: tuple[RiskCheck, ...]
    plan: TradePlan
    account: AccountSnapshot
    costs: PlanCosts
    risk_ticks: int
    risk_usd: Decimal | None
    """Loss if the stop is hit, costs included when the policy counts them."""
    commission_usd: Decimal | None
    slippage_usd: Decimal | None
    reward_usd: Decimal | None
    """Net gain if the target is reached (None without a target)."""
    reward_risk: Decimal | None
    max_risk_usd: Decimal | None
    daily_loss_limit_usd: Decimal | None
    threshold_usd: Decimal | None
    distance_usd: Decimal | None
    """Balance minus the liquidation threshold, now."""
    worst_distance_usd: Decimal | None
    """The same distance after the worst case (unrealized gain up to the target, then the stop)."""
    policy_id: str
    policy_hash: str

    @property
    def alerts(self) -> tuple[str, ...]:
        """Exposure alerts: every check that is not OK nor INFO."""
        return tuple(
            f"{c.name} : {c.detail}"
            for c in self.checks
            if c.status in (CheckStatus.ALERTE, CheckStatus.INCONNU, CheckStatus.REFUS)
        )

    def to_dict(self) -> dict[str, object]:
        """The audit record of this decision (spec 11, trade audit)."""

        def money(value: Decimal | None) -> str | None:
            return None if value is None else str(value)

        return {
            "formule": FORMULA_ID,
            "verdict": verdict_text(self.verdict),
            "politique": self.policy_id,
            "empreinte_politique": self.policy_hash,
            "instrument": self.plan.instrument,
            "sens": SIDE_LABELS[self.plan.direction],
            "contrats": self.plan.contracts,
            "entree_ticks": self.plan.entry_ticks,
            "stop_ticks": self.plan.stop_ticks,
            "objectif_ticks": self.plan.target_ticks,
            "prevu_utc": format_ns_iso(self.plan.planned_ns),
            "sortie_au_plus_tard_utc": None
            if self.plan.exit_by_ns is None
            else format_ns_iso(self.plan.exit_by_ns),
            "horizon": self.plan.horizon,
            "methode_stop": self.plan.stop_method,
            "methode_objectif": self.plan.target_method,
            "risque_ticks": self.risk_ticks,
            "risque_usd": money(self.risk_usd),
            "commissions_usd": money(self.commission_usd),
            "glissement_usd": money(self.slippage_usd),
            "gain_vise_usd": money(self.reward_usd),
            "rendement_risque": money(self.reward_risk),
            "risque_max_usd": money(self.max_risk_usd),
            "limite_journaliere_usd": money(self.daily_loss_limit_usd),
            "seuil_liquidation_usd": money(self.threshold_usd),
            "distance_seuil_usd": money(self.distance_usd),
            "distance_seuil_pire_cas_usd": money(self.worst_distance_usd),
            "compte": {
                "source": self.account.source,
                "solde_usd": money(self.account.balance_usd),
                "plus_haut_usd": money(self.account.effective_peak_usd),
                "resultat_jour_usd": money(self.account.day_pnl_usd),
                "pertes_consecutives": self.account.consecutive_losses,
                "contrats_detenus": dict(self.account.open_contracts),
            },
            "controles": [{"nom": c.name, "statut": c.status.value, "detail": c.detail} for c in self.checks],
            "couts": {
                "modele": self.costs.model_id,
                "commission_aller_retour_usd": money(self.costs.commission_round_turn_usd),
                "glissement_entree_ticks": str(self.costs.entry_slippage_ticks),
                "glissement_stop_ticks": str(self.costs.stop_slippage_ticks),
            },
        }


_TO_CONTRACT: Final[Mapping[str, contract.RiskCheckName]] = {
    "politique": contract.RiskCheckName.POLICY_COMPLETENESS,
    "plan": contract.RiskCheckName.DATA_INTEGRITY,
    "donnees": contract.RiskCheckName.DATA_INTEGRITY,
    "couts": contract.RiskCheckName.DATA_INTEGRITY,
    "risque_position": contract.RiskCheckName.MAX_RISK_PER_TRADE,
    "limite_journaliere": contract.RiskCheckName.DAILY_LOSS,
    "pertes_consecutives": contract.RiskCheckName.CONSECUTIVE_LOSSES,
    "taille": contract.RiskCheckName.CONTRACT_SIZE,
    "heure_limite": contract.RiskCheckName.SESSION,
    "fermeture": contract.RiskCheckName.SESSION,
    "seuil_liquidation": contract.RiskCheckName.TRAILING_DRAWDOWN,
}
_STATUS_VERDICT: Final = {
    "OK": RiskVerdict.RISK_ACCEPTABLE,
    "INFO": RiskVerdict.RISK_ACCEPTABLE,
    "ALERTE": RiskVerdict.RISK_WARNING,
    "INCONNU": RiskVerdict.RISK_WARNING,
    "REFUS": RiskVerdict.RISK_REJECTED,
}


def to_contract(assessment: RiskAssessment, assessment_id: str, scenario_id: str) -> contract.RiskAssessment:
    """The assessment in the risk contract of the scenarios (contracts/risk.py): its mandatory checks,
    each the worst of the checks above it; the policy's verification and the emergency margin apart."""
    grouped: dict[contract.RiskCheckName, list[RiskCheck]] = {}
    for check in assessment.checks:
        name = _TO_CONTRACT.get(check.name)
        if name is not None:
            grouped.setdefault(name, []).append(check)
    policy = next(c for c in assessment.checks if c.name == "politique")
    verification = RiskCheck(
        "verification",
        CheckStatus.ALERTE if policy.status is CheckStatus.ALERTE else CheckStatus.OK,
        policy.detail,
    )
    grouped[contract.RiskCheckName.POLICY_VERIFICATION] = [verification]
    if policy.status is CheckStatus.ALERTE:
        grouped[contract.RiskCheckName.POLICY_COMPLETENESS] = [
            RiskCheck("politique", CheckStatus.OK, "politique complète")
        ]
    trailing = grouped.get(contract.RiskCheckName.TRAILING_DRAWDOWN, [])
    if any(c.status is CheckStatus.ALERTE for c in trailing):
        grouped[contract.RiskCheckName.EMERGENCY_MARGIN] = [
            c for c in trailing if c.status is CheckStatus.ALERTE
        ]
        grouped[contract.RiskCheckName.TRAILING_DRAWDOWN] = [
            RiskCheck(c.name, CheckStatus.OK, c.detail) if c.status is CheckStatus.ALERTE else c
            for c in trailing
        ]
    checks = tuple(
        contract.RiskCheck(
            name,
            contract.combine_verdicts(_STATUS_VERDICT[c.status.value] for c in group),
            " ; ".join(f"[{c.status.value}] {c.detail}" for c in group),
        )
        for name, group in grouped.items()
    )
    return contract.RiskAssessment(
        assessment_id=assessment_id,
        scenario_id=scenario_id,
        ts_ns=assessment.plan.planned_ns,
        policy_id=assessment.policy_id,
        policy_hash=assessment.policy_hash,
        checks=checks,
        risk_ticks=assessment.risk_ticks,
        risk_usd=assessment.risk_usd,
        costs_usd=None
        if assessment.commission_usd is None or assessment.slippage_usd is None
        else assessment.commission_usd + assessment.slippage_usd,
        reward_risk_net=assessment.reward_risk,
    )


def verdict_of(checks: Sequence[RiskCheck]) -> RiskVerdict:
    statuses = {c.status for c in checks}
    if CheckStatus.REFUS in statuses:
        return RiskVerdict.RISK_REJECTED
    if statuses & {CheckStatus.ALERTE, CheckStatus.INCONNU}:
        return RiskVerdict.RISK_WARNING
    return RiskVerdict.RISK_ACCEPTABLE


def _usd(value: Decimal) -> str:
    return f"{value.quantize(CENT):,.2f} $".replace(",", " ").replace(".", ",")


class RiskController:
    """Applies one risk policy. ``instruments``: the specifications (tick value); ``costs``: the cost
    settings, whose reference model gives commissions and slippage."""

    def __init__(
        self, policy: RiskPolicy, costs: CostSettings, instruments: Mapping[str, InstrumentSpec]
    ) -> None:
        self.policy = policy
        self.costs = costs
        self.instruments = dict(instruments)
        self.policy_hash = policy.policy_hash()

    def assess(self, plan: TradePlan, account: AccountSnapshot) -> RiskAssessment:
        spec = self.instruments.get(plan.instrument)
        if spec is None:
            raise ContractViolationError(f"instrument inconnu de config/instruments.yaml : {plan.instrument}")
        costs = plan_costs(self.costs, spec, entry_order="market")
        limits = self.policy.internal_limits
        checks: list[RiskCheck] = [self._policy_check(), *self._plan_checks(plan), self._data_check(plan)]
        risk_ticks = abs(plan.entry_ticks - plan.stop_ticks)
        amounts = self._amounts(plan, costs, risk_ticks)
        checks.append(amounts.check)
        risk_usd = amounts.risk_usd
        checks.append(self._risk_per_trade(risk_usd))
        checks.append(self._daily(account, risk_usd))
        checks.append(self._consecutive(account))
        checks.append(self._size(plan, account))
        checks.extend(self._session(plan))
        trailing, threshold, distance, worst = self._trailing(
            plan, account, risk_usd, amounts.target_gain_usd
        )
        checks.append(trailing)
        checks.extend(self._references(account, amounts.reward_risk))
        return RiskAssessment(
            verdict=verdict_of(checks),
            checks=tuple(checks),
            plan=plan,
            account=account,
            costs=costs,
            risk_ticks=risk_ticks,
            risk_usd=risk_usd,
            commission_usd=amounts.commission_usd,
            slippage_usd=amounts.slippage_usd,
            reward_usd=amounts.reward_usd,
            reward_risk=amounts.reward_risk,
            max_risk_usd=limits.max_risk_per_trade_usd,
            daily_loss_limit_usd=limits.daily_loss_limit_usd,
            threshold_usd=threshold,
            distance_usd=distance,
            worst_distance_usd=worst,
            policy_id=self.policy.policy_id,
            policy_hash=self.policy_hash,
        )

    # ------------------------------------------------------------------ checks
    def _policy_check(self) -> RiskCheck:
        policy = self.policy
        missing = policy.missing_fields()
        if missing:
            return RiskCheck(
                "politique",
                CheckStatus.REFUS,
                f"politique incomplète, champ(s) non décidé(s) : {', '.join(missing)}",
            )
        if not policy.verified:
            return RiskCheck(
                "politique",
                CheckStatus.ALERTE,
                "politique complète mais non vérifiée contre le texte exact du produit",
            )
        return RiskCheck(
            "politique",
            CheckStatus.OK,
            f"{policy.policy_id}, vérifiée le {policy.verified_on} ({policy.verified_source})",
        )

    @staticmethod
    def _plan_checks(plan: TradePlan) -> list[RiskCheck]:
        problems: list[str] = []
        if plan.contracts <= 0:
            problems.append("nombre de contrats nul ou négatif")
        if plan.direction is Direction.NONE:
            problems.append("plan sans sens (ni achat ni vente)")
        long = plan.direction is Direction.LONG
        if plan.stop_ticks == plan.entry_ticks:
            problems.append("stop au prix d'entrée")
        elif (plan.stop_ticks > plan.entry_ticks) == long:
            problems.append("stop du mauvais côté de l'entrée")
        if plan.target_ticks is not None and (
            plan.target_ticks == plan.entry_ticks or (plan.target_ticks > plan.entry_ticks) != long
        ):
            problems.append("objectif du mauvais côté de l'entrée")
        if problems:
            return [RiskCheck("plan", CheckStatus.REFUS, " ; ".join(problems))]
        return [RiskCheck("plan", CheckStatus.OK, "entrée, stop et objectif cohérents avec le sens")]

    @staticmethod
    def _data_check(plan: TradePlan) -> RiskCheck:
        if not plan.data_ok:
            why = " ; ".join(plan.data_reasons) or "données non utilisables"
            return RiskCheck("donnees", CheckStatus.REFUS, f"données invalides ou périmées : {why}")
        return RiskCheck("donnees", CheckStatus.OK, "données du plan utilisables")

    @dataclass(frozen=True, slots=True)
    class _Amounts:
        check: RiskCheck
        risk_usd: Decimal | None
        commission_usd: Decimal | None
        slippage_usd: Decimal | None
        reward_usd: Decimal | None
        reward_risk: Decimal | None
        target_gain_usd: Decimal | None
        """Unrealized gain at the target, before costs: how far the threshold may rise meanwhile."""

    def _amounts(self, plan: TradePlan, costs: PlanCosts, risk_ticks: int) -> RiskController._Amounts:
        tick, commission = costs.tick_value_usd, costs.commission_round_turn_usd
        if tick is None or commission is None:
            missing = "valeur du tick" if tick is None else "commission aller-retour"
            check = RiskCheck(
                "couts",
                CheckStatus.REFUS,
                f"{missing} inconnue pour {plan.instrument} : risque non calculable",
            )
            return self._Amounts(check, None, None, None, None, None, None)
        n = Decimal(max(plan.contracts, 0))
        commission_usd = (commission * n).quantize(CENT)
        slippage_usd = ((costs.entry_slippage_ticks + costs.stop_slippage_ticks) * tick * n).quantize(CENT)
        gross = Decimal(risk_ticks) * tick * n
        with_costs = self.policy.internal_limits.losses_include_costs is not False
        risk_usd = (gross + commission_usd + slippage_usd if with_costs else gross).quantize(CENT)
        reward_usd = reward_risk = target_gain = None
        if plan.target_ticks is not None:
            reward_ticks = Decimal(abs(plan.target_ticks - plan.entry_ticks))
            target_gain = (reward_ticks * tick * n).quantize(CENT)
            exit_slip = (costs.entry_slippage_ticks + costs.target_slippage_ticks) * tick * n
            reward_usd = (target_gain - exit_slip - commission_usd).quantize(CENT)
            if risk_usd > 0:
                reward_risk = (reward_usd / risk_usd).quantize(CENT)
        basis = "commissions et glissement compris" if with_costs else "hors coûts (choix de la politique)"
        detail = (
            f"{risk_ticks} tick(s) x {plan.contracts} contrat(s) x {_usd(tick)} + commissions "
            f"{_usd(commission_usd)} + glissement {_usd(slippage_usd)} ({basis})"
        )
        return self._Amounts(
            RiskCheck("couts", CheckStatus.OK, detail),
            risk_usd,
            commission_usd,
            slippage_usd,
            reward_usd,
            reward_risk,
            target_gain,
        )

    def _risk_per_trade(self, risk_usd: Decimal | None) -> RiskCheck:
        limit = self.policy.internal_limits.max_risk_per_trade_usd
        if risk_usd is None:
            return RiskCheck("risque_position", CheckStatus.REFUS, "risque non calculable")
        if limit is None:
            return RiskCheck("risque_position", CheckStatus.INCONNU, "risque maximal par position non décidé")
        if risk_usd > limit:
            return RiskCheck(
                "risque_position",
                CheckStatus.REFUS,
                f"risque {_usd(risk_usd)} > maximum {_usd(limit)} par position",
            )
        return RiskCheck("risque_position", CheckStatus.OK, f"risque {_usd(risk_usd)} <= {_usd(limit)}")

    def _daily(self, account: AccountSnapshot, risk_usd: Decimal | None) -> RiskCheck:
        limit = self.policy.internal_limits.daily_loss_limit_usd
        if limit is None:
            return RiskCheck(
                "limite_journaliere", CheckStatus.INCONNU, "limite de perte journalière non décidée"
            )
        day = account.day_pnl_usd
        if day is None:
            return RiskCheck(
                "limite_journaliere",
                CheckStatus.INCONNU,
                f"résultat du jour non donné : limite de {_usd(limit)} non vérifiable",
            )
        if day <= -limit:
            return RiskCheck(
                "limite_journaliere",
                CheckStatus.REFUS,
                f"limite atteinte : résultat du jour {_usd(day)} pour une limite de {_usd(limit)}",
            )
        if risk_usd is not None and day - risk_usd < -limit:
            return RiskCheck(
                "limite_journaliere",
                CheckStatus.REFUS,
                f"le stop porterait le jour à {_usd(day - risk_usd)}, au-delà de la limite de {_usd(limit)}",
            )
        room = limit + day
        return RiskCheck(
            "limite_journaliere",
            CheckStatus.OK,
            f"résultat du jour {_usd(day)} ; perte encore possible avant la limite : {_usd(room)}",
        )

    def _consecutive(self, account: AccountSnapshot) -> RiskCheck:
        limit = self.policy.internal_limits.max_consecutive_losses
        if limit is None:
            return RiskCheck("pertes_consecutives", CheckStatus.INCONNU, "nombre maximal non décidé")
        losses = account.consecutive_losses
        if losses is None:
            return RiskCheck(
                "pertes_consecutives", CheckStatus.INCONNU, "pertes consécutives du jour non données"
            )
        if losses >= limit:
            return RiskCheck(
                "pertes_consecutives",
                CheckStatus.REFUS,
                f"{losses} perte(s) consécutive(s) aujourd'hui : plus de nouvelle position (maximum {limit})",
            )
        return RiskCheck("pertes_consecutives", CheckStatus.OK, f"{losses} sur {limit} au plus")

    def _size(self, plan: TradePlan, account: AccountSnapshot) -> RiskCheck:
        caps = self.policy.account.max_contracts
        held = dict(account.open_contracts)
        held[plan.instrument] = held.get(plan.instrument, 0) + max(plan.contracts, 0)
        uncovered = [root for root, n in held.items() if n > 0 and caps.get(root) is None]
        if uncovered:
            return RiskCheck(
                "taille",
                CheckStatus.REFUS,
                f"instrument(s) sans taille maximale dans la politique : {', '.join(sorted(uncovered))}",
            )
        used = sum((Decimal(n) / Decimal(caps[root] or 1) for root, n in held.items() if n > 0), start=ZERO)
        parts = ", ".join(f"{n} {root} sur {caps[root]}" for root, n in sorted(held.items()) if n > 0)
        note = " (somme des parts de chaque maximum : 1 ES compté comme 10 MES, déduit de la politique)"
        if used > 1:
            return RiskCheck("taille", CheckStatus.REFUS, f"taille totale dépassée : {parts}{note}")
        return RiskCheck("taille", CheckStatus.OK, f"{parts}{note if len(held) > 1 else ''}")

    def _session(self, plan: TradePlan) -> list[RiskCheck]:
        session = self.policy.session
        tz = session.timezone
        planned = ns_to_zone(plan.planned_ns, tz)
        out: list[RiskCheck] = []
        cutoff = session.no_new_trades_after
        if cutoff is None:
            out.append(RiskCheck("heure_limite", CheckStatus.INCONNU, "heure limite interne non décidée"))
        elif cutoff == NO_CUTOFF:
            out.append(RiskCheck("heure_limite", CheckStatus.OK, "aucune heure limite interne (votre choix)"))
        elif planned.strftime("%H:%M") >= cutoff:
            out.append(
                RiskCheck(
                    "heure_limite",
                    CheckStatus.REFUS,
                    f"{planned:%H:%M} : après l'heure limite interne {cutoff}",
                )
            )
        else:
            out.append(RiskCheck("heure_limite", CheckStatus.OK, f"avant l'heure limite interne {cutoff}"))
        flat = session.flat_by
        if flat is None:
            out.append(
                RiskCheck("fermeture", CheckStatus.INCONNU, "heure de fermeture obligatoire non décidée")
            )
            return out
        flat_at = _at(planned, flat)
        if planned >= flat_at:
            out.append(
                RiskCheck(
                    "fermeture",
                    CheckStatus.REFUS,
                    f"{planned:%H:%M} : après {flat} ({tz}), heure où tout doit être fermé",
                )
            )
        elif plan.exit_by_ns is None:
            out.append(
                RiskCheck(
                    "fermeture",
                    CheckStatus.INCONNU,
                    "sortie au plus tard inconnue : fermeture non vérifiable",
                )
            )
        else:
            exit_by = ns_to_zone(plan.exit_by_ns, tz)
            if exit_by > flat_at:
                out.append(
                    RiskCheck(
                        "fermeture",
                        CheckStatus.REFUS,
                        f"l'horizon {plan.horizon} porterait la position jusqu'à {exit_by:%H:%M}, "
                        f"après {flat}",
                    )
                )
            else:
                out.append(
                    RiskCheck(
                        "fermeture",
                        CheckStatus.OK,
                        f"sortie au plus tard {exit_by:%H:%M}, avant {flat} ({tz})",
                    )
                )
        return out

    def _trailing(
        self,
        plan: TradePlan,
        account: AccountSnapshot,
        risk_usd: Decimal | None,
        target_gain_usd: Decimal | None,
    ) -> tuple[RiskCheck, Decimal | None, Decimal | None, Decimal | None]:
        rules = self.policy.account
        margin = self.policy.internal_limits.emergency_margin_usd
        balance, peak = account.balance_usd, account.effective_peak_usd
        if balance is None or peak is None:
            return (
                RiskCheck(
                    "seuil_liquidation", CheckStatus.INCONNU, "solde non donné : distance au seuil inconnue"
                ),
                None,
                None,
                None,
            )
        threshold = liquidation_threshold(rules, peak)
        if threshold is None:
            return (
                RiskCheck("seuil_liquidation", CheckStatus.INCONNU, "seuil de liquidation non calculable"),
                None,
                None,
                None,
            )
        distance = balance - threshold
        if distance <= 0:
            check = RiskCheck(
                "seuil_liquidation",
                CheckStatus.REFUS,
                f"solde {_usd(balance)} au seuil de liquidation {_usd(threshold)}",
            )
            return check, threshold, distance, None
        if risk_usd is None:
            return (
                RiskCheck("seuil_liquidation", CheckStatus.INCONNU, "risque du plan non calculable"),
                threshold,
                distance,
                None,
            )
        gain = target_gain_usd if target_gain_usd is not None else ZERO
        worst_threshold = liquidation_threshold(rules, max(peak, balance + gain)) or threshold
        worst = balance - risk_usd - worst_threshold
        scenario = (
            f"pire cas : gain latent de {_usd(gain)} jusqu'à l'objectif puis stop"
            if target_gain_usd is not None
            else "pire cas : stop (sans objectif, une hausse du seuil pendant la position n'est pas bornée)"
        )
        text = f"seuil {_usd(threshold)}, distance {_usd(distance)} ; {scenario} : distance {_usd(worst)}"
        if worst <= 0:
            return RiskCheck("seuil_liquidation", CheckStatus.REFUS, text), threshold, distance, worst
        if margin is not None and (worst < margin or distance < margin):
            return (
                RiskCheck("seuil_liquidation", CheckStatus.ALERTE, f"{text} < marge d'alerte {_usd(margin)}"),
                threshold,
                distance,
                worst,
            )
        return RiskCheck("seuil_liquidation", CheckStatus.OK, text), threshold, distance, worst

    def _references(self, account: AccountSnapshot, reward_risk: Decimal | None) -> list[RiskCheck]:
        limits = self.policy.internal_limits
        out: list[RiskCheck] = []
        if limits.reward_risk_target is not None:
            ratio = "sans objectif" if reward_risk is None else f"1:{reward_risk}".replace(".", ",")
            out.append(
                RiskCheck(
                    "rendement_risque",
                    CheckStatus.INFO,
                    f"{ratio} net de coûts (repère 1:{limits.reward_risk_target}, jamais un filtre)",
                )
            )
        target = limits.daily_profit_target_usd
        if target is not None and account.day_pnl_usd is not None and account.day_pnl_usd >= target:
            out.append(
                RiskCheck(
                    "objectif_jour",
                    CheckStatus.INFO,
                    f"repère journalier de {_usd(target)} atteint (n'arrête jamais les nouvelles positions)",
                )
            )
        return out


def _at(moment: datetime, hhmm: str) -> datetime:
    hour, minute = (int(x) for x in hhmm.split(":"))
    return moment.replace(hour=hour, minute=minute, second=0, microsecond=0)
