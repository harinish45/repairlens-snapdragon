"""Thermal sensor telemetry and thermal dissipation diagnostics engine."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum
from typing import Any

log = logging.getLogger(__name__)


class ThermalThrottlingState(str, Enum):
    """DVFS thermal mitigation throttling status."""
    NORMAL = "NORMAL"
    MODERATE_THROTTLE = "MODERATE_THROTTLE"
    HEAVY_THROTTLE = "HEAVY_THROTTLE"
    CRITICAL_SHUTDOWN = "CRITICAL_SHUTDOWN"


@dataclass(frozen=True)
class ThermalSensors:
    """Readings from SoC thermal zones and chassis thermistors."""
    cpu_temp_c: float
    gpu_temp_c: float
    npu_temp_c: float
    battery_temp_c: float
    ambient_temp_c: float

    def validate(self) -> None:
        temps = [self.cpu_temp_c, self.gpu_temp_c, self.npu_temp_c, self.battery_temp_c]
        if any(t < -40.0 or t > 135.0 for t in temps):
            raise ValueError("Thermal sensor temperatures out of physical sensor bounds")

    @property
    def max_temperature(self) -> float:
        return max(self.cpu_temp_c, self.gpu_temp_c, self.npu_temp_c, self.battery_temp_c)


@dataclass(frozen=True)
class ThermalDiagnosticResult:
    """Evaluated thermal telemetry report."""
    throttling_state: ThermalThrottlingState
    max_temperature_c: float
    cooling_efficiency_pct: float
    runaway_hazard: bool
    ambient_delta_c: float
    recommendation: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "throttling_state": self.throttling_state.value,
            "max_temperature_c": round(self.max_temperature_c, 1),
            "cooling_efficiency_pct": round(self.cooling_efficiency_pct, 1),
            "runaway_hazard": self.runaway_hazard,
            "ambient_delta_c": round(self.ambient_delta_c, 1),
            "recommendation": self.recommendation,
        }


class ThermalDiagnosticEngine:
    """Monitors Hexagon NPU, CPU, and battery thermal equilibrium."""

    def evaluate(self, sensors: ThermalSensors) -> ThermalDiagnosticResult:
        sensors.validate()
        max_temp = sensors.max_temperature
        ambient_delta = max(0.0, max_temp - sensors.ambient_temp_c)
        cooling_eff = self._compute_cooling_efficiency(max_temp, ambient_delta)
        state = self._determine_throttling_state(max_temp, sensors.battery_temp_c)
        hazard = max_temp >= 95.0 or sensors.battery_temp_c >= 55.0
        rec = self._suggest_action(state, hazard, cooling_eff)

        return ThermalDiagnosticResult(
            throttling_state=state,
            max_temperature_c=max_temp,
            cooling_efficiency_pct=cooling_eff,
            runaway_hazard=hazard,
            ambient_delta_c=ambient_delta,
            recommendation=rec,
        )

    def _compute_cooling_efficiency(self, max_temp: float, delta: float) -> float:
        # Ideal delta under load: ~35-40C above ambient; >60C indicates degraded paste/fan
        efficiency = 100.0 - max(0.0, (delta - 35.0) * 1.8)
        if max_temp > 85.0:
            efficiency -= (max_temp - 85.0) * 2.0
        return max(0.0, min(100.0, efficiency))

    def _determine_throttling_state(self, max_temp: float, batt_temp: float) -> ThermalThrottlingState:
        if max_temp >= 98.0 or batt_temp >= 58.0:
            return ThermalThrottlingState.CRITICAL_SHUTDOWN
        if max_temp >= 85.0 or batt_temp >= 48.0:
            return ThermalThrottlingState.HEAVY_THROTTLE
        if max_temp >= 74.0 or batt_temp >= 42.0:
            return ThermalThrottlingState.MODERATE_THROTTLE
        return ThermalThrottlingState.NORMAL

    def _suggest_action(
        self, state: ThermalThrottlingState, hazard: bool, cooling_eff: float
    ) -> str:
        if hazard:
            return "THERMAL EMERGENCY: Immediate power down required to prevent silicon degradation."
        if state is ThermalThrottlingState.HEAVY_THROTTLE or cooling_eff < 50.0:
            return "Thermal paste dried or vapor chamber blocked. Clean heatsink fins and re-paste."
        if state is ThermalThrottlingState.MODERATE_THROTTLE:
            return "Mild thermal throttling under load. Verify airflow and remove dust obstruction."
        return "Thermals operating within normal Qualcomm Snapdragon thermal envelope."
