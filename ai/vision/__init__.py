"""Vision modules: indicator LED analysis and visual damage detection."""
from __future__ import annotations

from ai.vision.damage_detector import (
    BoundingBox,
    DamageDetectionPipeline,
    DamageDetectionResult,
    DamageFinding,
    DamageType,
    SeverityLevel,
)
from ai.vision.led import FrameError, LEDObservation, analyze_indicator, load_frame, observations_to_evidence_value

__all__ = [
    "BoundingBox",
    "DamageDetectionPipeline",
    "DamageDetectionResult",
    "DamageFinding",
    "DamageType",
    "FrameError",
    "LEDObservation",
    "SeverityLevel",
    "analyze_indicator",
    "load_frame",
    "observations_to_evidence_value",
]
