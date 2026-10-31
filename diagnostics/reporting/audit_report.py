"""Comprehensive hardware diagnostic audit report with cryptographic integrity."""
from __future__ import annotations

import hashlib
import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from ai.npu.bridge import InferenceTelemetry
from ai.vision.damage_detector import DamageDetectionResult
from diagnostics.cost.estimator import CostEstimate
from diagnostics.hardware.engine import HardwareAuditReport

log = logging.getLogger(__name__)


def _current_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class DiagnosticAuditReport:
    """Immutable audit record certifying full physical & hardware diagnostics."""
    report_id: str
    generated_at: str
    device_id: str
    device_name: str
    device_category: str
    offline_verified: bool
    technician_id: str
    npu_telemetry: InferenceTelemetry | None
    damage_detection: DamageDetectionResult | None
    hardware_audit: HardwareAuditReport | None
    cost_estimate: CostEstimate | None
    safety_verdict: str
    integrity_hash: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "report_id": self.report_id,
            "generated_at": self.generated_at,
            "device_id": self.device_id,
            "device_name": self.device_name,
            "device_category": self.device_category,
            "offline_verified": self.offline_verified,
            "technician_id": self.technician_id,
            "npu_telemetry": self.npu_telemetry.to_dict() if self.npu_telemetry else None,
            "damage_detection": self.damage_detection.to_dict() if self.damage_detection else None,
            "hardware_audit": self.hardware_audit.to_dict() if self.hardware_audit else None,
            "cost_estimate": self.cost_estimate.to_dict() if self.cost_estimate else None,
            "safety_verdict": self.safety_verdict,
            "integrity_hash": self.integrity_hash,
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)

    @classmethod
    def create(
        cls,
        device_id: str,
        device_name: str,
        device_category: str,
        offline_verified: bool = True,
        technician_id: str = "TECH-SNAPDRAGON-01",
        npu_telemetry: InferenceTelemetry | None = None,
        damage_detection: DamageDetectionResult | None = None,
        hardware_audit: HardwareAuditReport | None = None,
        cost_estimate: CostEstimate | None = None,
        safety_verdict: str = "PASSED_SAFE",
    ) -> DiagnosticAuditReport:
        rep_id = f"RL-{uuid.uuid4().hex[:10].upper()}"
        ts = _current_timestamp()

        # Compute SHA-256 over report identity and payload
        hash_payload = f"{rep_id}|{ts}|{device_id}|{offline_verified}|{safety_verdict}"
        if cost_estimate:
            hash_payload += f"|{cost_estimate.total_cost_usd}|{cost_estimate.decision.decision.value}"
        if hardware_audit:
            hash_payload += f"|{hardware_audit.overall_score}"
        integrity_hash = hashlib.sha256(hash_payload.encode("utf-8")).hexdigest()

        return cls(
            report_id=rep_id,
            generated_at=ts,
            device_id=device_id,
            device_name=device_name,
            device_category=device_category,
            offline_verified=offline_verified,
            technician_id=technician_id,
            npu_telemetry=npu_telemetry,
            damage_detection=damage_detection,
            hardware_audit=hardware_audit,
            cost_estimate=cost_estimate,
            safety_verdict=safety_verdict,
            integrity_hash=integrity_hash,
        )
