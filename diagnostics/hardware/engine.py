"""Unified Hardware Component Diagnostics Engine.

Coordinates hardware diagnostics across:
1. Battery electrochemical wear and swelling
2. Display panel pixel defects and uniformity
3. Touchscreen digitizer coordinate matrix
4. Thermal sensor telemetry and heat dissipation
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from diagnostics.hardware.battery import (
    BatteryDiagnosticEngine,
    BatteryDiagnosticResult,
    BatteryHealthState,
    BatteryTelemetry,
    SwellingRisk,
)
from diagnostics.hardware.display import (
    DisplayDiagnosticEngine,
    DisplayDiagnosticResult,
    DisplayMetrics,
    DisplayVerdict,
)
from diagnostics.hardware.thermal import (
    ThermalDiagnosticEngine,
    ThermalDiagnosticResult,
    ThermalSensors,
    ThermalThrottlingState,
)
from diagnostics.hardware.touch import (
    TouchDiagnosticResult,
    TouchGridDiagnosticEngine,
    TouchGridMatrix,
    TouchVerdict,
)

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class HardwareAuditReport:
    """Comprehensive multi-subsystem hardware diagnostic audit."""
    overall_score: int  # 0 to 100
    battery: BatteryDiagnosticResult
    display: DisplayDiagnosticResult
    touch: TouchDiagnosticResult
    thermal: ThermalDiagnosticResult
    safety_hazard: bool
    summary: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "overall_score": self.overall_score,
            "battery": self.battery.to_dict(),
            "display": self.display.to_dict(),
            "touch": self.touch.to_dict(),
            "thermal": self.thermal.to_dict(),
            "safety_hazard": self.safety_hazard,
            "summary": self.summary,
        }


class HardwareDiagnosticsEngine:
    """Facade orchestrating all low-level hardware diagnostics."""

    def __init__(self) -> None:
        self.battery_engine = BatteryDiagnosticEngine()
        self.display_engine = DisplayDiagnosticEngine()
        self.touch_engine = TouchGridDiagnosticEngine()
        self.thermal_engine = ThermalDiagnosticEngine()

    def run_full_suite(
        self,
        battery_data: BatteryTelemetry | None = None,
        display_data: DisplayMetrics | None = None,
        touch_data: TouchGridMatrix | None = None,
        thermal_data: ThermalSensors | None = None,
    ) -> HardwareAuditReport:
        """Executes full diagnostic suite with provided or default baseline metrics."""
        b_res = self.battery_engine.evaluate(battery_data or self._default_battery())
        d_res = self.display_engine.evaluate(display_data or self._default_display())
        t_res = self.touch_engine.evaluate(touch_data or self._default_touch())
        th_res = self.thermal_engine.evaluate(thermal_data or self._default_thermal())

        overall_score = self._calculate_overall_score(b_res, d_res, t_res, th_res)
        hazard = b_res.thermal_runaway_hazard or th_res.runaway_hazard or (
            b_res.swelling_risk in (SwellingRisk.HIGH, SwellingRisk.CRITICAL)
        )
        summary = self._generate_summary(overall_score, b_res, d_res, t_res, th_res, hazard)

        return HardwareAuditReport(
            overall_score=overall_score,
            battery=b_res,
            display=d_res,
            touch=t_res,
            thermal=th_res,
            safety_hazard=hazard,
            summary=summary,
        )

    def _calculate_overall_score(
        self,
        b: BatteryDiagnosticResult,
        d: DisplayDiagnosticResult,
        t: TouchDiagnosticResult,
        th: ThermalDiagnosticResult,
    ) -> int:
        # Weighted score: Battery 25%, Display 25%, Touch 25%, Thermal 25%
        b_score = b.state_of_health_pct if not b.thermal_runaway_hazard else 0.0
        th_score = th.cooling_efficiency_pct if not th.runaway_hazard else 0.0
        composite = (0.25 * b_score) + (0.25 * d.score) + (0.25 * t.digitizer_health_score) + (0.25 * th_score)
        return max(0, min(100, int(round(composite))))

    def _generate_summary(
        self,
        score: int,
        b: BatteryDiagnosticResult,
        d: DisplayDiagnosticResult,
        t: TouchDiagnosticResult,
        th: ThermalDiagnosticResult,
        hazard: bool,
    ) -> str:
        if hazard:
            return "CRITICAL HARDWARE HAZARD: Physical battery swelling or thermal runaway detected."
        issues: list[str] = []
        if b.health_state in (BatteryHealthState.DEGRADED, BatteryHealthState.SERVICE_REQUIRED):
            issues.append(f"Battery wear at {b.wear_level_pct}%")
        if d.verdict not in (DisplayVerdict.PASS, DisplayVerdict.MINOR_BLEED):
            issues.append(f"Display panel defect ({d.defect_count} pixel flaws)")
        if t.verdict is not TouchVerdict.PASS:
            issues.append(f"Touch matrix dead zone ({t.coverage_pct}% coverage)")
        if th.throttling_state is not ThermalThrottlingState.NORMAL:
            issues.append(f"Thermal throttling ({th.max_temperature_c}°C)")

        if not issues:
            return f"All hardware modules verified functional (Overall Score: {score}/100)."
        return f"Overall Hardware Score: {score}/100. Issues detected: {'; '.join(issues)}."

    def _default_battery(self) -> BatteryTelemetry:
        return BatteryTelemetry(
            design_capacity_mah=4500.0,
            current_capacity_mah=3980.0,
            cycle_count=215,
            voltage_v=3.85,
            temperature_c=29.4,
            internal_resistance_mohm=42.0,
        )

    def _default_display(self) -> DisplayMetrics:
        return DisplayMetrics(
            resolution_w=1080,
            resolution_h=2400,
            dead_pixels=0,
            stuck_subpixels=0,
            backlight_bleed_pct=1.8,
            uniformity_delta_e=1.4,
            burn_in_detected=False,
        )

    def _default_touch(self) -> TouchGridMatrix:
        rows, cols = 8, 12
        grid = tuple(tuple(True for _ in range(cols)) for _ in range(rows))
        return TouchGridMatrix(
            rows=rows,
            cols=cols,
            active_matrix=grid,
            latency_jitter_ms=4.2,
            ghost_touch_count=0,
        )

    def _default_thermal(self) -> ThermalSensors:
        return ThermalSensors(
            cpu_temp_c=36.5,
            gpu_temp_c=35.8,
            npu_temp_c=34.2,
            battery_temp_c=28.9,
            ambient_temp_c=24.0,
        )
