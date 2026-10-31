"""Snapdragon NPU / Qualcomm AI Engine inference bridge package."""
from __future__ import annotations

from ai.npu.bridge import (
    InferenceTelemetry,
    NPUExecutionProvider,
    NPUModelSpec,
    PowerProfile,
    PrecisionMode,
    SnapdragonNPUBridge,
    SnapdragonSoCModel,
    get_npu_bridge,
)

__all__ = [
    "InferenceTelemetry",
    "NPUExecutionProvider",
    "NPUModelSpec",
    "PowerProfile",
    "PrecisionMode",
    "SnapdragonNPUBridge",
    "SnapdragonSoCModel",
    "get_npu_bridge",
]
