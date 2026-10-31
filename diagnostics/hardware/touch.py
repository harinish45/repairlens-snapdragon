"""Touchscreen digitizer grid matrix diagnostic test engine."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum
from typing import Any

log = logging.getLogger(__name__)


class TouchVerdict(str, Enum):
    """Categorized status of the capacitive digitizer."""
    PASS = "PASS"
    PARTIAL_DEAD_ZONE = "PARTIAL_DEAD_ZONE"
    GHOST_TOUCHING = "GHOST_TOUCHING"
    DIGITIZER_FAILURE = "DIGITIZER_FAILURE"


@dataclass(frozen=True)
class TouchGridMatrix:
    """Digitizer sensor grid status after interactive touch sweep."""
    rows: int
    cols: int
    active_matrix: tuple[tuple[bool, ...], ...]
    latency_jitter_ms: float
    ghost_touch_count: int

    def validate(self) -> None:
        if self.rows <= 0 or self.cols <= 0:
            raise ValueError("Touch grid rows and cols must be positive")
        if len(self.active_matrix) != self.rows:
            raise ValueError(f"Matrix row count {len(self.active_matrix)} != expected {self.rows}")
        if any(len(row) != self.cols for row in self.active_matrix):
            raise ValueError(f"Each row must contain exactly {self.cols} columns")
        if self.latency_jitter_ms < 0:
            raise ValueError("latency_jitter_ms cannot be negative")
        if self.ghost_touch_count < 0:
            raise ValueError("ghost_touch_count cannot be negative")


@dataclass(frozen=True)
class TouchDiagnosticResult:
    """Result of touch digitizer grid test."""
    verdict: TouchVerdict
    coverage_pct: float
    dead_cell_count: int
    dead_cells: tuple[tuple[int, int], ...]
    jitter_ms: float
    digitizer_health_score: int
    recommendation: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "verdict": self.verdict.value,
            "coverage_pct": round(self.coverage_pct, 1),
            "dead_cell_count": self.dead_cell_count,
            "dead_cells": [list(cell) for cell in self.dead_cells[:20]],
            "jitter_ms": round(self.jitter_ms, 2),
            "digitizer_health_score": self.digitizer_health_score,
            "recommendation": self.recommendation,
        }


class TouchGridDiagnosticEngine:
    """Inspects digitizer capacitance response across coordinate matrix."""

    def evaluate(self, grid: TouchGridMatrix) -> TouchDiagnosticResult:
        grid.validate()
        total_cells = grid.rows * grid.cols
        dead_cells: list[tuple[int, int]] = []
        for r in range(grid.rows):
            for c in range(grid.cols):
                if not grid.active_matrix[r][c]:
                    dead_cells.append((r, c))

        dead_count = len(dead_cells)
        coverage = ((total_cells - dead_count) / total_cells) * 100.0
        score = self._compute_touch_score(coverage, grid.latency_jitter_ms, grid.ghost_touch_count)
        verdict = self._determine_verdict(coverage, grid.ghost_touch_count)
        rec = self._generate_recommendation(verdict, dead_count)

        return TouchDiagnosticResult(
            verdict=verdict,
            coverage_pct=coverage,
            dead_cell_count=dead_count,
            dead_cells=tuple(dead_cells),
            jitter_ms=grid.latency_jitter_ms,
            digitizer_health_score=score,
            recommendation=rec,
        )

    def _compute_touch_score(self, coverage: float, jitter: float, ghost: int) -> int:
        score = coverage
        score -= min(25.0, max(0.0, (jitter - 8.0) * 1.5))
        score -= min(30.0, ghost * 5.0)
        return max(0, min(100, int(round(score))))

    def _determine_verdict(self, coverage: float, ghost_count: int) -> TouchVerdict:
        if ghost_count > 4 or coverage < 75.0:
            return TouchVerdict.DIGITIZER_FAILURE
        if ghost_count > 0:
            return TouchVerdict.GHOST_TOUCHING
        if coverage < 98.0:
            return TouchVerdict.PARTIAL_DEAD_ZONE
        return TouchVerdict.PASS

    def _generate_recommendation(self, verdict: TouchVerdict, dead_cells: int) -> str:
        if verdict is TouchVerdict.DIGITIZER_FAILURE:
            return "Severe digitizer controller failure. Replace front digitizer assembly."
        if verdict is TouchVerdict.GHOST_TOUCHING:
            return "Ghost inputs detected. Check ground shielding, flex cable seating, or charger noise."
        if verdict is TouchVerdict.PARTIAL_DEAD_ZONE:
            return f"Digitizer has {dead_cells} unresponsive grid cell(s). Recalibrate or replace glass."
        return "Touch controller matrix fully responsive with uniform capacitive response."
