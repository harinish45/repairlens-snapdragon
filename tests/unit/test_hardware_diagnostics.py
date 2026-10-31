"""Unit tests for Hardware Component Diagnostics Engine."""
import pytest

from diagnostics.hardware.battery import (
    BatteryDiagnosticEngine,
    BatteryHealthState,
    BatteryTelemetry,
    SwellingRisk,
)
from diagnostics.hardware.display import (
    DisplayDiagnosticEngine,
    DisplayMetrics,
    DisplayVerdict,
)
from diagnostics.hardware.engine import HardwareDiagnosticsEngine
from diagnostics.hardware.thermal import (
    ThermalDiagnosticEngine,
    ThermalSensors,
    ThermalThrottlingState,
)
from diagnostics.hardware.touch import (
    TouchGridDiagnosticEngine,
    TouchGridMatrix,
    TouchVerdict,
)


def test_battery_optimal():
    engine = BatteryDiagnosticEngine()
    tel = BatteryTelemetry(
        design_capacity_mah=5000.0,
        current_capacity_mah=4800.0,
        cycle_count=120,
        voltage_v=3.85,
        temperature_c=28.0,
        internal_resistance_mohm=35.0,
    )
    res = engine.evaluate(tel)
    assert res.state_of_health_pct == 96.0
    assert res.health_state is BatteryHealthState.EXCELLENT
    assert res.swelling_risk is SwellingRisk.NONE
    assert not res.thermal_runaway_hazard


def test_battery_swelling_and_hazard():
    engine = BatteryDiagnosticEngine()
    tel = BatteryTelemetry(
        design_capacity_mah=5000.0,
        current_capacity_mah=3100.0,
        cycle_count=950,
        voltage_v=4.50,
        temperature_c=58.0,
        internal_resistance_mohm=175.0,
    )
    res = engine.evaluate(tel)
    assert res.health_state is BatteryHealthState.SAFETY_HAZARD
    assert res.swelling_risk is SwellingRisk.CRITICAL
    assert res.thermal_runaway_hazard


def test_battery_invalid_bounds():
    engine = BatteryDiagnosticEngine()
    with pytest.raises(ValueError):
        engine.evaluate(
            BatteryTelemetry(
                design_capacity_mah=-100.0,
                current_capacity_mah=100.0,
                cycle_count=10,
                voltage_v=3.8,
                temperature_c=25.0,
                internal_resistance_mohm=30.0,
            )
        )


def test_display_diagnostics():
    engine = DisplayDiagnosticEngine()
    healthy = DisplayMetrics(
        resolution_w=1920,
        resolution_h=1080,
        dead_pixels=0,
        stuck_subpixels=0,
        backlight_bleed_pct=1.0,
        uniformity_delta_e=1.1,
        burn_in_detected=False,
    )
    res = engine.evaluate(healthy)
    assert res.verdict is DisplayVerdict.PASS
    assert res.score >= 95

    faulty = DisplayMetrics(
        resolution_w=1920,
        resolution_h=1080,
        dead_pixels=8,
        stuck_subpixels=4,
        backlight_bleed_pct=25.0,
        uniformity_delta_e=5.5,
        burn_in_detected=True,
    )
    res_fault = engine.evaluate(faulty)
    assert res_fault.verdict is DisplayVerdict.REPLACEMENT_REQUIRED
    assert res_fault.score < 50


def test_touch_grid_matrix():
    engine = TouchGridDiagnosticEngine()
    # 4x4 all active
    all_active = tuple(tuple(True for _ in range(4)) for _ in range(4))
    grid = TouchGridMatrix(
        rows=4,
        cols=4,
        active_matrix=all_active,
        latency_jitter_ms=3.5,
        ghost_touch_count=0,
    )
    res = engine.evaluate(grid)
    assert res.verdict is TouchVerdict.PASS
    assert res.coverage_pct == 100.0
    assert res.dead_cell_count == 0

    # Dead corner
    dead_grid = [list(row) for row in all_active]
    dead_grid[0][0] = False
    grid_dead = TouchGridMatrix(
        rows=4,
        cols=4,
        active_matrix=tuple(tuple(r) for r in dead_grid),
        latency_jitter_ms=6.0,
        ghost_touch_count=0,
    )
    res_dead = engine.evaluate(grid_dead)
    assert res_dead.verdict is TouchVerdict.PARTIAL_DEAD_ZONE
    assert res_dead.dead_cell_count == 1
    assert (0, 0) in res_dead.dead_cells


def test_thermal_telemetry():
    engine = ThermalDiagnosticEngine()
    sensors = ThermalSensors(
        cpu_temp_c=42.0,
        gpu_temp_c=40.0,
        npu_temp_c=38.0,
        battery_temp_c=31.0,
        ambient_temp_c=23.0,
    )
    res = engine.evaluate(sensors)
    assert res.throttling_state is ThermalThrottlingState.NORMAL
    assert not res.runaway_hazard

    hot_sensors = ThermalSensors(
        cpu_temp_c=99.0,
        gpu_temp_c=95.0,
        npu_temp_c=91.0,
        battery_temp_c=59.0,
        ambient_temp_c=25.0,
    )
    res_hot = engine.evaluate(hot_sensors)
    assert res_hot.throttling_state is ThermalThrottlingState.CRITICAL_SHUTDOWN
    assert res_hot.runaway_hazard


def test_unified_hardware_engine():
    engine = HardwareDiagnosticsEngine()
    report = engine.run_full_suite()
    assert 0 <= report.overall_score <= 100
    assert not report.safety_hazard
    assert "Hardware Score" in report.summary or "All hardware modules" in report.summary
