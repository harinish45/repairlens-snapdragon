"""Display panel and optical sensor defect diagnostics engine."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum
from typing import Any

log = logging.getLogger(__name__)


class DisplayVerdict(str, Enum):
    """Overall diagnostic judgment for the display subsystem."""
    PASS = "PASS"
    MINOR_BLEED = "MINOR_BLEED"
    SUBPIXEL_ANOMALY = "SUBPIXEL_ANOMALY"
    PANEL_FAULT = "PANEL_FAULT"
    REPLACEMENT_REQUIRED = "REPLACEMENT_REQUIRED"


@dataclass(frozen=True)
class DisplayMetrics:
    """Optical and sensor measurements collected during panel test patterns."""
    resolution_w: int
    resolution_h: int
    dead_pixels: int
    stuck_subpixels: int
    backlight_bleed_pct: float
    uniformity_delta_e: float
    burn_in_detected: bool

    def validate(self) -> None:
        if self.resolution_w <= 0 or self.resolution_h <= 0:
            raise ValueError("Display resolution dimensions must be positive")
        if self.dead_pixels < 0 or self.stuck_subpixels < 0:
            raise ValueError("Defect counts cannot be negative")
        if not (0.0 <= self.backlight_bleed_pct <= 100.0):
            raise ValueError("Backlight bleed must be between 0.0 and 100.0")


@dataclass(frozen=True)
class DisplayDiagnosticResult:
    """Outcome of panel diagnostics."""
    verdict: DisplayVerdict
    score: int  # 0 to 100
    defect_count: int
    failure_description: str
    recommendation: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "verdict": self.verdict.value,
            "score": self.score,
            "defect_count": self.defect_count,
            "failure_description": self.failure_description,
            "recommendation": self.recommendation,
        }


class DisplayDiagnosticEngine:
    """Inspects display sensor array, dead/stuck pixels, and OLED burn-in."""

    def evaluate(self, metrics: DisplayMetrics) -> DisplayDiagnosticResult:
        metrics.validate()
        defect_count = metrics.dead_pixels + metrics.stuck_subpixels
        score = self._compute_display_score(metrics, defect_count)
        verdict = self._determine_verdict(metrics, defect_count)
        desc = self._format_description(metrics, defect_count)
        rec = self._suggest_action(verdict, metrics.burn_in_detected)

        return DisplayDiagnosticResult(
            verdict=verdict,
            score=score,
            defect_count=defect_count,
            failure_description=desc,
            recommendation=rec,
        )

    def _compute_display_score(self, m: DisplayMetrics, total_defects: int) -> int:
        score = 100.0
        score -= min(35.0, total_defects * 6.0)
        score -= min(30.0, m.backlight_bleed_pct * 1.5)
        score -= min(25.0, max(0.0, (m.uniformity_delta_e - 2.0) * 5.0))
        if m.burn_in_detected:
            score -= 30.0
        return max(0, min(100, int(round(score))))

    def _determine_verdict(self, m: DisplayMetrics, defects: int) -> DisplayVerdict:
        if m.burn_in_detected or defects > 5 or m.backlight_bleed_pct > 22.0:
            return DisplayVerdict.REPLACEMENT_REQUIRED
        if defects > 2 or m.backlight_bleed_pct > 12.0:
            return DisplayVerdict.PANEL_FAULT
        if m.stuck_subpixels > 0:
            return DisplayVerdict.SUBPIXEL_ANOMALY
        if m.backlight_bleed_pct > 5.0:
            return DisplayVerdict.MINOR_BLEED
        return DisplayVerdict.PASS

    def _format_description(self, m: DisplayMetrics, defects: int) -> str:
        parts: list[str] = []
        if m.dead_pixels > 0:
            parts.append(f"{m.dead_pixels} dead pixel(s)")
        if m.stuck_subpixels > 0:
            parts.append(f"{m.stuck_subpixels} stuck subpixel(s)")
        if m.backlight_bleed_pct > 5.0:
            parts.append(f"{m.backlight_bleed_pct}% edge backlight bleed")
        if m.burn_in_detected:
            parts.append("static image burn-in ghosting")
        return "; ".join(parts) if parts else "Uniform panel matrix with 0 pixel defects."

    def _suggest_action(self, verdict: DisplayVerdict, burn_in: bool) -> str:
        if verdict is DisplayVerdict.REPLACEMENT_REQUIRED:
            return "Display panel replacement required to restore full visual fidelity."
        if verdict is DisplayVerdict.PANEL_FAULT:
            return "Monitor panel degradation; replace if defects impede daily technician use."
        if verdict is DisplayVerdict.SUBPIXEL_ANOMALY:
            return "Execute high-refresh rate subpixel flashing cycle to revive stuck pixels."
        return "Display panel conforms to factory ISO Class 1 specifications."
