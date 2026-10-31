"""Battery health and electrochemical safety diagnostics engine."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum
from typing import Any

log = logging.getLogger(__name__)


class BatteryHealthState(str, Enum):
    """Categorized health condition of the battery cell."""
    EXCELLENT = "EXCELLENT"
    GOOD = "GOOD"
    DEGRADED = "DEGRADED"
    SERVICE_REQUIRED = "SERVICE_REQUIRED"
    SAFETY_HAZARD = "SAFETY_HAZARD"


class SwellingRisk(str, Enum):
    """Physical cell pouch swelling and expansion risk tier."""
    NONE = "NONE"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


@dataclass(frozen=True)
class BatteryTelemetry:
    """Raw electrochemical and thermal telemetry from battery management IC."""
    design_capacity_mah: float
    current_capacity_mah: float
    cycle_count: int
    voltage_v: float
    temperature_c: float
    internal_resistance_mohm: float

    def validate(self) -> None:
        if self.design_capacity_mah <= 0:
            raise ValueError("design_capacity_mah must be positive")
        if self.current_capacity_mah < 0:
            raise ValueError("current_capacity_mah cannot be negative")
        if self.cycle_count < 0:
            raise ValueError("cycle_count cannot be negative")


@dataclass(frozen=True)
class BatteryDiagnosticResult:
    """Evaluated battery health diagnostic status."""
    state_of_health_pct: float
    wear_level_pct: float
    health_state: BatteryHealthState
    swelling_risk: SwellingRisk
    estimated_remaining_cycles: int
    thermal_runaway_hazard: bool
    recommendation: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "state_of_health_pct": round(self.state_of_health_pct, 1),
            "wear_level_pct": round(self.wear_level_pct, 1),
            "health_state": self.health_state.value,
            "swelling_risk": self.swelling_risk.value,
            "estimated_remaining_cycles": self.estimated_remaining_cycles,
            "thermal_runaway_hazard": self.thermal_runaway_hazard,
            "recommendation": self.recommendation,
        }


class BatteryDiagnosticEngine:
    """Evaluates battery wear, impedance rise, and thermal safety hazards."""

    def evaluate(self, telemetry: BatteryTelemetry) -> BatteryDiagnosticResult:
        """Main diagnostic entry validating electrochemical bounds."""
        telemetry.validate()
        soh = self._compute_soh(telemetry)
        wear = max(0.0, 100.0 - soh)
        swelling = self._assess_swelling_risk(telemetry)
        runaway = self._check_thermal_runaway(telemetry)
        health = self._determine_health_state(soh, swelling, runaway)
        cycles_left = self._estimate_remaining_cycles(telemetry.cycle_count, soh)
        rec = self._generate_recommendation(health, swelling, runaway)

        return BatteryDiagnosticResult(
            state_of_health_pct=soh,
            wear_level_pct=wear,
            health_state=health,
            swelling_risk=swelling,
            estimated_remaining_cycles=cycles_left,
            thermal_runaway_hazard=runaway,
            recommendation=rec,
        )

    def _compute_soh(self, t: BatteryTelemetry) -> float:
        ratio = (t.current_capacity_mah / t.design_capacity_mah) * 100.0
        return round(min(100.0, max(0.0, ratio)), 1)

    def _assess_swelling_risk(self, t: BatteryTelemetry) -> SwellingRisk:
        if t.temperature_c >= 55.0 or t.internal_resistance_mohm > 160.0:
            return SwellingRisk.CRITICAL
        if t.temperature_c >= 48.0 or t.internal_resistance_mohm > 110.0:
            return SwellingRisk.HIGH
        if t.cycle_count > 800 or t.internal_resistance_mohm > 80.0:
            return SwellingRisk.MEDIUM
        if t.cycle_count > 450:
            return SwellingRisk.LOW
        return SwellingRisk.NONE

    def _check_thermal_runaway(self, t: BatteryTelemetry) -> bool:
        return t.temperature_c >= 60.0 or (t.temperature_c >= 52.0 and t.voltage_v > 4.45)

    def _determine_health_state(
        self, soh: float, swelling: SwellingRisk, runaway: bool
    ) -> BatteryHealthState:
        if runaway or swelling in (SwellingRisk.HIGH, SwellingRisk.CRITICAL):
            return BatteryHealthState.SAFETY_HAZARD
        if soh < 70.0:
            return BatteryHealthState.SERVICE_REQUIRED
        if soh < 80.0:
            return BatteryHealthState.DEGRADED
        if soh < 90.0:
            return BatteryHealthState.GOOD
        return BatteryHealthState.EXCELLENT

    def _estimate_remaining_cycles(self, cycles: int, soh: float) -> int:
        if soh <= 70.0:
            return 0
        rate = max(0.02, (100.0 - soh) / max(1, cycles))
        return max(0, int((soh - 70.0) / rate))

    def _generate_recommendation(
        self, health: BatteryHealthState, swelling: SwellingRisk, runaway: bool
    ) -> str:
        if runaway:
            return "CRITICAL HAZARD: Imminent thermal runaway risk. Disconnect immediately."
        if swelling in (SwellingRisk.HIGH, SwellingRisk.CRITICAL):
            return "SAFETY STOP: Physical pouch expansion detected. Replace battery pack."
        if health is BatteryHealthState.SERVICE_REQUIRED:
            return "Battery capacity degraded below 70%. Factory replacement recommended."
        if health is BatteryHealthState.DEGRADED:
            return "Battery exhibiting normal wear (70-80%). Plan replacement within 3-6 months."
        return "Battery health is optimal. No maintenance required."
