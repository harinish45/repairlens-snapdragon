"""Repair cost estimation engine combining parts, labor, and regional pricing."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum
from typing import Any, Sequence

from ai.vision.damage_detector import DamageFinding, DamageType
from diagnostics.cost.catalog import PartCategory, PartItem, PartQuality, PartsCatalog
from diagnostics.cost.currency import Currency, CurrencyConverter
from diagnostics.cost.decision_matrix import (
    DecisionMatrixEvaluator,
    DecisionMatrixResult,
    DeviceValuation,
    RepairDecision,
)
from diagnostics.hardware.engine import HardwareAuditReport

log = logging.getLogger(__name__)


class LaborTier(str, Enum):
    """Technician skill tier and bench rate."""
    TIER_1_QUICK = "TIER_1_QUICK"          # Battery, modular swap ($45/hr)
    TIER_2_STANDARD = "TIER_2_STANDARD"    # Display, chassis assembly ($65/hr)
    TIER_3_ADVANCED = "TIER_3_ADVANCED"    # Camera module, complex tear-down ($90/hr)
    TIER_4_MICRO_SOLDERING = "TIER_4_MICRO_SOLDERING"  # Port soldering, chip-level ($135/hr)


@dataclass(frozen=True)
class LaborEstimate:
    """Labor duration and rate calculations."""
    tier: LaborTier
    estimated_hours: float
    hourly_rate_usd: float
    total_labor_usd: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "tier": self.tier.value,
            "estimated_hours": self.estimated_hours,
            "hourly_rate_usd": self.hourly_rate_usd,
            "total_labor_usd": round(self.total_labor_usd, 2),
        }


@dataclass(frozen=True)
class CostEstimate:
    """Comprehensive repair cost invoice and economic decision."""
    device_id: str
    target_currency: Currency
    parts: tuple[PartItem, ...]
    parts_subtotal_usd: float
    labor: LaborEstimate
    diagnostic_fee_usd: float
    recycling_fee_usd: float
    tax_usd: float
    total_cost_usd: float
    formatted_total: str
    formatted_totals: dict[str, str]
    decision: DecisionMatrixResult

    def to_dict(self) -> dict[str, Any]:
        return {
            "device_id": self.device_id,
            "target_currency": self.target_currency.value,
            "parts": [p.to_dict() for p in self.parts],
            "parts_subtotal_usd": round(self.parts_subtotal_usd, 2),
            "labor": self.labor.to_dict(),
            "diagnostic_fee_usd": round(self.diagnostic_fee_usd, 2),
            "recycling_fee_usd": round(self.recycling_fee_usd, 2),
            "tax_usd": round(self.tax_usd, 2),
            "total_cost_usd": round(self.total_cost_usd, 2),
            "formatted_total": self.formatted_total,
            "formatted_totals": self.formatted_totals,
            "decision": self.decision.to_dict(),
        }


class RepairCostEstimator:
    """Computes transparent repair costs for damaged hardware components."""

    RATES: dict[LaborTier, float] = {
        LaborTier.TIER_1_QUICK: 45.0,
        LaborTier.TIER_2_STANDARD: 65.0,
        LaborTier.TIER_3_ADVANCED: 90.0,
        LaborTier.TIER_4_MICRO_SOLDERING: 135.0,
    }

    def __init__(self, catalog: PartsCatalog | None = None) -> None:
        self.catalog = catalog or PartsCatalog()
        self.decision_evaluator = DecisionMatrixEvaluator()

    def estimate(
        self,
        device_id: str,
        findings: Sequence[DamageFinding] = (),
        hardware_report: HardwareAuditReport | None = None,
        target_currency: Currency = Currency.USD,
        preferred_quality: PartQuality = PartQuality.OEM,
        valuation: DeviceValuation | None = None,
    ) -> CostEstimate:
        needed_parts = self._resolve_needed_parts(device_id, findings, hardware_report, preferred_quality)
        parts_subtotal = sum(p.unit_cost_usd for p in needed_parts)
        labor = self._calculate_labor(findings, needed_parts)
        diag_fee = 15.0
        recycling_fee = 5.0
        subtotal = parts_subtotal + labor.total_labor_usd + diag_fee + recycling_fee
        tax = round(subtotal * 0.08, 2)  # 8% benchmark tax
        total_usd = round(subtotal + tax, 2)

        device_val = valuation or DeviceValuation(original_msrp_usd=799.0, age_months=18)
        is_hazard = hardware_report.safety_hazard if hardware_report else False
        is_diy = len(needed_parts) == 1 and needed_parts[0].category == PartCategory.BATTERY
        decision = self.decision_evaluator.evaluate(device_val, total_usd, is_hazard, is_diy)

        formatted_totals = {
            c.value: CurrencyConverter.format_amount(total_usd, c) for c in Currency
        }

        return CostEstimate(
            device_id=device_id,
            target_currency=target_currency,
            parts=tuple(needed_parts),
            parts_subtotal_usd=parts_subtotal,
            labor=labor,
            diagnostic_fee_usd=diag_fee,
            recycling_fee_usd=recycling_fee,
            tax_usd=tax,
            total_cost_usd=total_usd,
            formatted_total=formatted_totals[target_currency.value],
            formatted_totals=formatted_totals,
            decision=decision,
        )

    def _resolve_needed_parts(
        self,
        device_id: str,
        findings: Sequence[DamageFinding],
        hw: HardwareAuditReport | None,
        quality: PartQuality,
    ) -> list[PartItem]:
        categories: set[PartCategory] = set()
        for f in findings:
            if "screen" in f.damage_type.value:
                categories.add(PartCategory.DISPLAY)
            elif "lens" in f.damage_type.value or "camera" in f.damage_type.value:
                categories.add(PartCategory.CAMERA)
            elif "chassis" in f.damage_type.value or "frame" in f.damage_type.value:
                categories.add(PartCategory.CHASSIS)

        if hw and hw.battery.state_of_health_pct < 80.0:
            categories.add(PartCategory.BATTERY)

        parts: list[PartItem] = []
        for cat in categories:
            matches = self.catalog.find_compatible_parts(device_id, category=cat, quality=quality)
            if not matches:
                matches = self.catalog.find_compatible_parts(device_id, category=cat)
            if matches:
                parts.append(matches[0])
        return parts

    def _calculate_labor(
        self, findings: Sequence[DamageFinding], parts: Sequence[PartItem]
    ) -> LaborEstimate:
        if any(p.category == PartCategory.CHARGING_PORT for p in parts):
            tier = LaborTier.TIER_4_MICRO_SOLDERING
            hours = 1.5
        elif any(p.category == PartCategory.DISPLAY for p in parts):
            tier = LaborTier.TIER_2_STANDARD
            hours = 1.0
        elif any(p.category == PartCategory.CAMERA for p in parts):
            tier = LaborTier.TIER_3_ADVANCED
            hours = 0.8
        elif any(p.category == PartCategory.BATTERY for p in parts):
            tier = LaborTier.TIER_1_QUICK
            hours = 0.5
        else:
            tier = LaborTier.TIER_1_QUICK
            hours = 0.4

        rate = self.RATES[tier]
        return LaborEstimate(
            tier=tier,
            estimated_hours=hours,
            hourly_rate_usd=rate,
            total_labor_usd=round(hours * rate, 2),
        )
