"""Hardware diagnostics engine package."""
from __future__ import annotations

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
from diagnostics.hardware.engine import (
    HardwareAuditReport,
    HardwareDiagnosticsEngine,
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

__all__ = [
    "BatteryDiagnosticEngine",
    "BatteryDiagnosticResult",
    "BatteryHealthState",
    "BatteryTelemetry",
    "DisplayDiagnosticEngine",
    "DisplayDiagnosticResult",
    "DisplayMetrics",
    "DisplayVerdict",
    "HardwareAuditReport",
    "HardwareDiagnosticsEngine",
    "SwellingRisk",
    "ThermalDiagnosticEngine",
    "ThermalDiagnosticResult",
    "ThermalSensors",
    "ThermalThrottlingState",
    "TouchDiagnosticResult",
    "TouchGridDiagnosticEngine",
    "TouchGridMatrix",
    "TouchVerdict",
]
