"""Repair vs Replace decision matrix and economic evaluation engine."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum
from typing import Any

log = logging.getLogger(__name__)


class RepairDecision(str, Enum):
    """Actionable economic recommendation for the customer/technician."""
    RECOMMEND_REPAIR = "RECOMMEND_REPAIR"
    REPAIR_WITH_CAUTION = "REPAIR_WITH_CAUTION"
    ECONOMIC_WRITE_OFF_RECOMMEND_REPLACE = "ECONOMIC_WRITE_OFF_RECOMMEND_REPLACE"
    DIY_VIABLE = "DIY_VIABLE"
    AUTHORIZED_SERVICE_ONLY = "AUTHORIZED_SERVICE_ONLY"


@dataclass(frozen=True)
class DeviceValuation:
    """Valuation parameters for residual asset calculation."""
    original_msrp_usd: float
    age_months: int
    salvage_value_usd: float = 40.0

    @property
    def estimated_current_value_usd(self) -> float:
        """Applies nonlinear electronics depreciation curve (1.5% per month floor)."""
        depreciation_factor = (0.985 ** self.age_months)
        val = self.original_msrp_usd * depreciation_factor
        return max(self.salvage_value_usd, round(val, 2))


@dataclass(frozen=True)
class DecisionMatrixResult:
    """Outcome of repair viability assessment."""
    decision: RepairDecision
    repair_to_value_ratio: float
    repairability_score: float  # 0.0 to 10.0
    device_residual_value_usd: float
    estimated_repair_cost_usd: float
    carbon_avoided_kg_co2e: float
    rationale: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "decision": self.decision.value,
            "repair_to_value_ratio": round(self.repair_to_value_ratio, 3),
            "repairability_score": round(self.repairability_score, 1),
            "device_residual_value_usd": round(self.device_residual_value_usd, 2),
            "estimated_repair_cost_usd": round(self.estimated_repair_cost_usd, 2),
            "carbon_avoided_kg_co2e": round(self.carbon_avoided_kg_co2e, 1),
            "rationale": self.rationale,
        }


class DecisionMatrixEvaluator:
    """Computes repair ROI, cost thresholds, and carbon lifecycle savings."""

    def evaluate(
        self,
        valuation: DeviceValuation,
        total_repair_cost_usd: float,
        is_safety_hazard: bool = False,
        is_modular_diy: bool = False,
    ) -> DecisionMatrixResult:
        current_val = valuation.estimated_current_value_usd
        ratio = total_repair_cost_usd / max(1.0, current_val)
        score = self._compute_repairability_score(ratio, is_safety_hazard, is_modular_diy)
        carbon_saved = self._estimate_carbon_avoidance(valuation.original_msrp_usd)
        decision = self._classify_decision(ratio, is_safety_hazard, is_modular_diy)
        rationale = self._synthesize_rationale(decision, ratio, current_val, total_repair_cost_usd)

        return DecisionMatrixResult(
            decision=decision,
            repair_to_value_ratio=ratio,
            repairability_score=score,
            device_residual_value_usd=current_val,
            estimated_repair_cost_usd=total_repair_cost_usd,
            carbon_avoided_kg_co2e=carbon_saved,
            rationale=rationale,
        )

    def _classify_decision(
        self, ratio: float, is_hazard: bool, is_diy: bool
    ) -> RepairDecision:
        if is_hazard:
            return RepairDecision.AUTHORIZED_SERVICE_ONLY
        if ratio > 0.65:
            return RepairDecision.ECONOMIC_WRITE_OFF_RECOMMEND_REPLACE
        if is_diy and ratio < 0.28:
            return RepairDecision.DIY_VIABLE
        if ratio <= 0.40:
            return RepairDecision.RECOMMEND_REPAIR
        return RepairDecision.REPAIR_WITH_CAUTION

    def _compute_repairability_score(
        self, ratio: float, is_hazard: bool, is_diy: bool
    ) -> float:
        if is_hazard:
            return 2.5
        base = max(1.0, 10.0 - (ratio * 10.0))
        if is_diy:
            base = min(10.0, base + 1.2)
        return round(min(10.0, max(1.0, base)), 1)

    def _estimate_carbon_avoidance(self, msrp_usd: float) -> float:
        # Standard OEM embodied lifecycle emissions: ~45 kg CO2e per $500 device
        return round(max(15.0, (msrp_usd / 500.0) * 45.0), 1)

    def _synthesize_rationale(
        self, decision: RepairDecision, ratio: float, residual: float, repair: float
    ) -> str:
        pct = int(round(ratio * 100.0))
        if decision is RepairDecision.AUTHORIZED_SERVICE_ONLY:
            return "Safety risk detected (battery/electrical hazard). Requires certified technician bench."
        if decision is RepairDecision.ECONOMIC_WRITE_OFF_RECOMMEND_REPLACE:
            return f"Repair cost (${repair:.2f}) represents {pct}% of device value (${residual:.2f}). Replacing is recommended."
        if decision is RepairDecision.DIY_VIABLE:
            return f"Low cost modular repair ({pct}% of value). Technician or DIY repair strongly recommended."
        if decision is RepairDecision.RECOMMEND_REPAIR:
            return f"Economically sound repair: parts and labor represent only {pct}% of residual market value."
        return f"Marginal repair case ({pct}% of residual value). Proceed if data retention is critical."
