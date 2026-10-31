"""RepairLens FastAPI application (localhost only — ADR-001).

Serves the technician UI and local diagnostic AI engines:
- Snapdragon NPU / Qualcomm AI Engine inference bridge
- Visual damage detection pipeline
- Hardware component diagnostics (battery, display, touch grid, thermals)
- Repair cost estimation & decision matrix
- Offline audit report export (JSON, HTML, PDF)
"""
from __future__ import annotations

import logging
import os
import socket
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from ai.npu.bridge import SnapdragonNPUBridge, get_npu_bridge
from ai.runtime.profile import get_profile
from ai.speech.transcriber import ASRError, Transcriber
from ai.vision.damage_detector import DamageDetectionPipeline
from ai.vision.led import FrameError, analyze_indicator, load_frame, observations_to_evidence_value
from app.orchestration.session import SessionManager
from diagnostics.cost.currency import Currency
from diagnostics.cost.estimator import RepairCostEstimator
from diagnostics.hardware.engine import HardwareDiagnosticsEngine
from diagnostics.reporting.audit_report import DiagnosticAuditReport
from diagnostics.reporting.html_exporter import HTMLReportExporter
from diagnostics.reporting.pdf_exporter import PDFReportExporter
from knowledge.loader import KnowledgeBase

logging.basicConfig(
    level=os.environ.get("RL_LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("repairlens")

UI_DIR = Path(__file__).resolve().parent / "ui"
MAX_UPLOAD_BYTES = 8 * 1024 * 1024  # 8 MB hard cap

_state: dict[str, Any] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    kb = KnowledgeBase()
    _state["kb"] = kb
    _state["mgr"] = SessionManager(kb=kb)
    _state["asr"] = Transcriber()
    _state["profile"] = get_profile()
    _state["npu_bridge"] = get_npu_bridge()
    _state["damage_pipeline"] = DamageDetectionPipeline()
    _state["hardware_engine"] = HardwareDiagnosticsEngine()
    _state["cost_estimator"] = RepairCostEstimator()
    _state["audit_reports"] = {}
    _state["reasoner"] = None
    try:
        from ai.reasoning.llm import Reasoner

        _state["reasoner"] = Reasoner()
    except Exception as exc:  # noqa: BLE001
        log.warning("reasoner unavailable: %s", exc)
    _state["started"] = time.time()
    log.info("RepairLens started — knowledge devices: %s", sorted(kb.devices))
    if kb.load_errors:
        log.error("knowledge load errors: %s", kb.load_errors)
    yield
    _state.clear()


app = FastAPI(title="RepairLens", version="0.2.0", lifespan=lifespan)


def _offline() -> bool:
    """Cached connectivity probe (never in the core loop's critical path)."""
    cached = _state.get("offline_cache")
    now = time.time()
    if cached and now - cached[1] < 30:
        return cached[0]
    offline = True
    for host, port in (("1.1.1.1", 443), ("8.8.8.8", 53)):
        try:
            with socket.create_connection((host, port), timeout=1.2):
                offline = False
                break
        except OSError:
            continue
    _state["offline_cache"] = (offline, now)
    return offline


# ---- endpoints -----------------------------------------------------------
@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/status")
def status() -> dict[str, Any]:
    profile = _state["profile"]
    reasoner = _state.get("reasoner")
    asr: Transcriber = _state["asr"]
    npu: SnapdragonNPUBridge = _state["npu_bridge"]
    return {
        "offline": _offline(),
        "mode": ("OFFLINE MODE — local models and knowledge" if _offline()
                 else "LOCAL (network available)"),
        "hardware": profile.to_dict(),
        "npu": {
            "active_provider": npu.active_provider.value,
            "accelerated": npu.is_hardware_accelerated,
            "soc": npu.soc_model.value,
            "power_profile": npu.power_profile.value,
        },
        "models": {
            "asr": {"name": asr.model_name, "ready": asr._model is not None,
                    "error": asr.load_error},
            "llm": {"enabled": bool(reasoner and reasoner.enabled),
                    "available": bool(reasoner and reasoner.available),
                    "mode": "llama-server" if (reasoner and reasoner.available)
                            else "template fallback"},
            "vision": {"name": "led-classical-cv", "ready": True},
            "damage_yolo": {"name": DamageDetectionPipeline.MODEL_ID, "ready": True},
            "retrieval": {"name": "bm25-local", "ready": True},
        },
        "knowledge_devices": sorted(_state["kb"].devices),
        "knowledge_errors": _state["kb"].load_errors,
        "uptime_s": round(time.time() - _state["started"], 1),
    }


@app.get("/api/devices")
def devices() -> dict[str, list[dict[str, Any]]]:
    return {
        "devices": [
            {"id": d.device_id, "name": d.name, "category": d.category,
             "summary": d.summary}
            for d in _state["kb"].all_devices()
        ]
    }


@app.get("/api/session")
def get_session() -> dict[str, Any]:
    return _state["mgr"].session.to_dict()


@app.post("/api/session/reset")
def reset_session() -> dict[str, Any]:
    _state["mgr"].reset()
    return _state["mgr"].session.to_dict()


@app.post("/api/session/device")
def select_device(payload: dict[str, Any]) -> dict[str, Any]:
    device_id = str(payload.get("device_id", "")).strip()
    if not device_id:
        raise HTTPException(400, "device_id required")
    return _state["mgr"].select_device(device_id).to_dict()


@app.post("/api/session/symptom")
def submit_symptom(payload: dict[str, Any]) -> dict[str, Any]:
    text = str(payload.get("text", ""))
    return _state["mgr"].submit_symptom(text, reasoner=_state.get("reasoner")).to_dict()


@app.post("/api/session/action_done")
def action_done() -> dict[str, Any]:
    return _state["mgr"].mark_action_done().to_dict()


@app.post("/api/observe")
async def observe(file: UploadFile = File(...)) -> dict[str, Any]:
    """Camera frame in -> LED evidence -> state machine."""
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "frame too large")
    try:
        frame = load_frame(data)
        obs = analyze_indicator(frame)
    except FrameError as exc:
        raise HTTPException(400, f"unreadable frame: {exc}") from exc
    value = observations_to_evidence_value(obs)
    session = _state["mgr"].observe(value=value, confidence=obs.confidence,
                                    indicator="status_led",
                                    reasoner=_state.get("reasoner"))
    out = session.to_dict()
    out["vision"] = obs.to_dict()
    return out


@app.post("/api/transcribe")
async def transcribe(file: UploadFile = File(...)) -> dict[str, Any]:
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "audio too large")
    suffix = Path(file.filename or "audio.webm").suffix or ".webm"
    asr: Transcriber = _state["asr"]
    try:
        t = asr.transcribe_bytes(data, suffix=suffix)
    except ASRError as exc:
        return JSONResponse(status_code=503, content={
            "error": "asr_unavailable",
            "message": str(exc),
            "user_message": ("Speech recognition is unavailable. "
                             "Please type the problem instead."),
        })
    return {"text": t.text, "language": t.language, "latency_ms": t.latency_ms,
            "model": t.model, "duration_s": t.duration_s}


# ---- Snapdragon NPU Endpoints --------------------------------------------
@app.post("/api/diagnostics/npu/benchmark")
def npu_benchmark(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    npu: SnapdragonNPUBridge = _state["npu_bridge"]
    model_id = str((payload or {}).get("model_id", DamageDetectionPipeline.MODEL_ID))
    runs = int((payload or {}).get("runs", 15))
    return npu.benchmark_model(model_id=model_id, runs=runs)


# ---- Visual Damage Detection Pipeline Endpoint ---------------------------
@app.post("/api/diagnostics/vision/damage")
async def detect_damage(file: UploadFile = File(...)) -> dict[str, Any]:
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "image frame too large")
    pipeline: DamageDetectionPipeline = _state["damage_pipeline"]
    try:
        result = pipeline.detect_from_bytes(data)
    except Exception as exc:
        raise HTTPException(400, f"Damage detection failure: {exc}") from exc
    return result.to_dict()


# ---- Hardware Diagnostics Engine Endpoint --------------------------------
@app.post("/api/diagnostics/hardware/run")
def run_hardware_diagnostics() -> dict[str, Any]:
    engine: HardwareDiagnosticsEngine = _state["hardware_engine"]
    report = engine.run_full_suite()
    return report.to_dict()


# ---- Cost Estimation & Decision Matrix Endpoint --------------------------
@app.post("/api/diagnostics/cost/estimate")
def estimate_cost(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    estimator: RepairCostEstimator = _state["cost_estimator"]
    payload = payload or {}
    device_id = str(payload.get("device_id", "smartphone"))
    curr_str = str(payload.get("currency", "USD")).upper()
    curr = getattr(Currency, curr_str, Currency.USD)
    estimate = estimator.estimate(device_id=device_id, target_currency=curr)
    return estimate.to_dict()


# ---- Audit Report Generation & Export Endpoints --------------------------
@app.post("/api/diagnostics/audit/generate")
def generate_audit_report(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = payload or {}
    dev_id = str(payload.get("device_id", "smartphone"))
    dev = _state["kb"].get(dev_id)
    dev_name = dev.name if dev else dev_id
    dev_cat = dev.category if dev else "electronics"

    hw_engine: HardwareDiagnosticsEngine = _state["hardware_engine"]
    cost_estimator: RepairCostEstimator = _state["cost_estimator"]
    hw_report = hw_engine.run_full_suite()
    cost = cost_estimator.estimate(device_id=dev_id, hardware_report=hw_report)

    report = DiagnosticAuditReport.create(
        device_id=dev_id,
        device_name=dev_name,
        device_category=dev_cat,
        offline_verified=_offline(),
        hardware_audit=hw_report,
        cost_estimate=cost,
    )
    _state["audit_reports"][report.report_id] = report
    return report.to_dict()


@app.get("/api/diagnostics/audit/{report_id}/json")
def get_audit_json(report_id: str) -> dict[str, Any]:
    report = _state["audit_reports"].get(report_id)
    if not report:
        raise HTTPException(404, f"Audit report {report_id} not found")
    return report.to_dict()


@app.get("/api/diagnostics/audit/{report_id}/html", response_class=HTMLResponse)
def get_audit_html(report_id: str) -> str:
    report = _state["audit_reports"].get(report_id)
    if not report:
        raise HTTPException(404, f"Audit report {report_id} not found")
    return HTMLReportExporter.export(report)


@app.get("/api/diagnostics/audit/{report_id}/pdf")
def get_audit_pdf(report_id: str) -> Response:
    report = _state["audit_reports"].get(report_id)
    if not report:
        raise HTTPException(404, f"Audit report {report_id} not found")
    pdf_bytes = PDFReportExporter.export_bytes(report)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="audit_{report_id}.pdf"'},
    )


@app.get("/api/benchmarks")
def benchmarks() -> dict[str, Any]:
    path = Path(__file__).resolve().parent.parent / "benchmarks" / "results" / "latest.json"
    if not path.is_file():
        return {"available": False, "note": "NOT EXECUTED — run scripts/run_benchmarks.ps1"}
    import json

    return {"available": True, "data": json.loads(path.read_text(encoding="utf-8"))}


# ---- UI ------------------------------------------------------------------
@app.get("/")
def index() -> FileResponse:
    return FileResponse(UI_DIR / "index.html")


app.mount("/static", StaticFiles(directory=str(UI_DIR)), name="static")
