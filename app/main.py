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

from fastapi import FastAPI, File, HTTPException, Query, Response, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from ai.npu.bridge import NPUModelSpec, SnapdragonNPUBridge, get_npu_bridge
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


def _ensure_state() -> dict[str, Any]:
    """Lazily initialize runtime singletons (supports both ASGI lifespan and serverless cold starts)."""
    if "kb" in _state and "mgr" in _state:
        return _state
    kb = KnowledgeBase()
    _state["kb"] = kb
    _state["mgr"] = SessionManager(kb=kb)
    _state["asr"] = Transcriber()
    _state["profile"] = get_profile()
    _state["npu_bridge"] = get_npu_bridge()
    _state["damage_pipeline"] = DamageDetectionPipeline()
    _state["hardware_engine"] = HardwareDiagnosticsEngine()
    _state["cost_estimator"] = RepairCostEstimator()
    _state.setdefault("audit_reports", {})
    _state["reasoner"] = None
    try:
        from ai.reasoning.llm import Reasoner

        _state["reasoner"] = Reasoner()
    except Exception as exc:  # noqa: BLE001
        log.warning("reasoner unavailable: %s", exc)
    _state.setdefault("started", time.time())
    log.info("RepairLens initialized — knowledge devices: %s", sorted(kb.devices))
    if kb.load_errors:
        log.error("knowledge load errors: %s", kb.load_errors)
    return _state


@asynccontextmanager
async def lifespan(app: FastAPI):
    _ensure_state()
    yield
    _state.clear()


app = FastAPI(title="RepairLens", version="0.2.0", lifespan=lifespan)


def _offline() -> bool:
    """Cached connectivity probe (never in the core loop's critical path)."""
    if os.environ.get("VERCEL"):
        return False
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
    st = _ensure_state()
    profile = st["profile"]
    reasoner = st.get("reasoner")
    asr: Transcriber = st["asr"]
    npu: SnapdragonNPUBridge = st["npu_bridge"]
    is_vercel = bool(os.environ.get("VERCEL"))
    is_off = _offline()
    return {
        "offline": is_off,
        "vercel_serverless": is_vercel,
        "mode": (
            "CLOUD SERVERLESS — Simulated Snapdragon NPU & BYOK Ready"
            if is_vercel
            else (
                "OFFLINE MODE — local models and knowledge"
                if is_off
                else "LOCAL (network available)"
            )
        ),
        "hardware": profile.to_dict(),
        "npu": {
            "active_provider": npu.active_provider.value,
            "accelerated": npu.is_hardware_accelerated,
            "simulated": "Simulated" in npu.active_provider.value,
            "soc": npu.soc_model.value,
            "power_profile": npu.power_profile.value,
        },
        "models": {
            "asr": {"name": asr.model_name, "ready": asr._model is not None,
                    "error": asr.load_error},
            "llm": {"enabled": bool(reasoner and reasoner.enabled),
                    "available": bool(reasoner and reasoner.available),
                    "byok_supported": True,
                    "mode": "llama-server" if (reasoner and reasoner.available)
                            else "template / BYOK"},
            "vision": {"name": "led-classical-cv", "ready": True},
            "damage_yolo": {"name": DamageDetectionPipeline.MODEL_ID, "ready": True},
            "retrieval": {"name": "bm25-local", "ready": True},
        },
        "knowledge_devices": sorted(st["kb"].devices),
        "knowledge_errors": st["kb"].load_errors,
        "uptime_s": round(time.time() - st["started"], 1),
    }


@app.get("/api/devices")
def devices() -> dict[str, list[dict[str, Any]]]:
    st = _ensure_state()
    return {
        "devices": [
            {"id": d.device_id, "name": d.name, "category": d.category,
             "summary": d.summary}
            for d in st["kb"].all_devices()
        ]
    }


@app.get("/api/session")
def get_session() -> dict[str, Any]:
    return _ensure_state()["mgr"].session.to_dict()


@app.post("/api/session/reset")
def reset_session() -> dict[str, Any]:
    mgr = _ensure_state()["mgr"]
    mgr.reset()
    return mgr.session.to_dict()


@app.post("/api/session/device")
def select_device(payload: dict[str, Any]) -> dict[str, Any]:
    device_id = str(payload.get("device_id", "")).strip()
    if not device_id:
        raise HTTPException(400, "device_id required")
    return _ensure_state()["mgr"].select_device(device_id).to_dict()


@app.post("/api/session/symptom")
def submit_symptom(payload: dict[str, Any]) -> dict[str, Any]:
    st = _ensure_state()
    mgr: SessionManager = st["mgr"]
    # Support stateless serverless continuity if device_id is passed with request
    device_id = str(payload.get("device_id", "")).strip()
    if device_id and not mgr.session.device_id:
        mgr.select_device(device_id)
    text = str(payload.get("text", ""))
    reasoner = st.get("reasoner")
    session = mgr.submit_symptom(text, reasoner=reasoner)
    api_key = str(payload.get("api_key", "")).strip()
    provider = str(payload.get("ai_provider", "gemini")).strip()
    if api_key and reasoner and session.hypotheses and session.device:
        action_text = (session.current_action or {}).get("text", "Follow safety verification steps.")
        ev_line = f"{session.latest_before.indicator}={session.latest_before.value}" if session.latest_before else text
        byok_res = reasoner.explain_with_byok(
            device_name=session.device.name,
            symptom=text,
            evidence_line=ev_line,
            hypotheses=session.hypotheses,
            next_action=action_text,
            api_key=api_key,
            provider=provider,
        )
        session.explanation = byok_res.text
        session.explanation_source = byok_res.source
    return session.to_dict()


@app.post("/api/session/action_done")
def action_done(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    st = _ensure_state()
    mgr: SessionManager = st["mgr"]
    if payload and payload.get("device_id") and not mgr.session.device_id:
        mgr.select_device(str(payload["device_id"]))
    return mgr.mark_action_done().to_dict()


@app.post("/api/ai/byok-explain")
def byok_explain(payload: dict[str, Any]) -> dict[str, Any]:
    """Run BYOK Gemini/OpenAI or simulated NPU template explanation on demand."""
    st = _ensure_state()
    reasoner = st.get("reasoner")
    device_id = str(payload.get("device_id", "smartphone")).strip() or "smartphone"
    dev = st["kb"].get(device_id)
    device_name = dev.name if dev else device_id
    symptom = str(payload.get("symptom", "")).strip() or "General hardware check"
    api_key = str(payload.get("api_key", "")).strip()
    provider = str(payload.get("provider", "gemini")).strip()
    hypotheses = payload.get("hypotheses") or [{"title": f"{device_name} subsystem fault", "confidence": 0.78}]
    next_action = str(payload.get("next_action", "Inspect telemetry and verify thermal/battery baseline."))
    if not reasoner:
        return {"text": f"Diagnostic template active for {device_name}: {next_action}", "source": "template", "latency_ms": 0.1}
    res = reasoner.explain_with_byok(
        device_name=device_name,
        symptom=symptom,
        evidence_line=str(payload.get("evidence", "")),
        hypotheses=hypotheses,
        next_action=next_action,
        api_key=api_key,
        provider=provider,
    )
    return {"text": res.text, "source": res.source, "latency_ms": res.latency_ms}


@app.post("/api/observe")
async def observe(file: UploadFile = File(...), device_id: str | None = Query(default=None)) -> dict[str, Any]:
    """Camera frame in -> LED evidence -> state machine."""
    st = _ensure_state()
    if device_id and not st["mgr"].session.device_id:
        st["mgr"].select_device(device_id)
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "frame too large")
    try:
        frame = load_frame(data)
        obs = analyze_indicator(frame)
    except FrameError as exc:
        raise HTTPException(400, f"unreadable frame: {exc}") from exc
    value = observations_to_evidence_value(obs)
    session = st["mgr"].observe(value=value, confidence=obs.confidence,
                                indicator="status_led",
                                reasoner=st.get("reasoner"))
    out = session.to_dict()
    out["vision"] = obs.to_dict()
    return out


@app.post("/api/transcribe")
async def transcribe(file: UploadFile = File(...)) -> dict[str, Any]:
    st = _ensure_state()
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "audio too large")
    suffix = Path(file.filename or "audio.webm").suffix or ".webm"
    asr: Transcriber = st["asr"]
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
    st = _ensure_state()
    npu: SnapdragonNPUBridge = st["npu_bridge"]
    model_id = str((payload or {}).get("model_id", DamageDetectionPipeline.MODEL_ID))
    runs = max(1, min(50, int((payload or {}).get("runs", 15))))
    if npu.get_model(model_id) is None:
        npu.register_model(NPUModelSpec(
            model_id=model_id,
            name=f"EdgeModel-{model_id}",
            task="hardware_diagnostics",
            input_shape=(1, 3, 224, 224),
        ))
    return npu.benchmark_model(model_id=model_id, runs=runs)


# ---- Visual Damage Detection Pipeline Endpoint ---------------------------
@app.post("/api/diagnostics/vision/damage")
async def detect_damage(file: UploadFile = File(...)) -> dict[str, Any]:
    st = _ensure_state()
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "image frame too large")
    pipeline: DamageDetectionPipeline = st["damage_pipeline"]
    try:
        result = pipeline.detect_from_bytes(data)
    except Exception as exc:
        raise HTTPException(400, f"Damage detection failure: {exc}") from exc
    return result.to_dict()


# ---- Hardware Diagnostics Engine Endpoint --------------------------------
@app.post("/api/diagnostics/hardware/run")
def run_hardware_diagnostics() -> dict[str, Any]:
    st = _ensure_state()
    engine: HardwareDiagnosticsEngine = st["hardware_engine"]
    report = engine.run_full_suite()
    return report.to_dict()


# ---- Cost Estimation & Decision Matrix Endpoint --------------------------
@app.post("/api/diagnostics/cost/estimate")
def estimate_cost(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    st = _ensure_state()
    estimator: RepairCostEstimator = st["cost_estimator"]
    payload = payload or {}
    device_id = str(payload.get("device_id", "smartphone"))
    curr_str = str(payload.get("currency", "USD")).upper()
    curr = getattr(Currency, curr_str, Currency.USD)
    estimate = estimator.estimate(device_id=device_id, target_currency=curr)
    return estimate.to_dict()


# ---- Audit Report Generation & Export Endpoints --------------------------
def _build_audit_report(dev_id: str, report_id: str | None = None) -> DiagnosticAuditReport:
    st = _ensure_state()
    dev = st["kb"].get(dev_id)
    dev_name = dev.name if dev else dev_id
    dev_cat = dev.category if dev else "electronics"

    hw_engine: HardwareDiagnosticsEngine = st["hardware_engine"]
    cost_estimator: RepairCostEstimator = st["cost_estimator"]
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
    if report_id:
        report = DiagnosticAuditReport(
            report_id=report_id,
            generated_at=report.generated_at,
            device_id=report.device_id,
            device_name=report.device_name,
            device_category=report.device_category,
            offline_verified=report.offline_verified,
            technician_id=report.technician_id,
            npu_telemetry=report.npu_telemetry,
            damage_detection=report.damage_detection,
            hardware_audit=report.hardware_audit,
            cost_estimate=report.cost_estimate,
            safety_verdict=report.safety_verdict,
            integrity_hash=report.integrity_hash,
        )
    st["audit_reports"][report.report_id] = report
    return report


def _get_or_rebuild_audit(report_id: str, device_id: str | None = None) -> DiagnosticAuditReport:
    st = _ensure_state()
    report = st["audit_reports"].get(report_id)
    if report is not None:
        return report
    # On Vercel serverless, a subsequent GET may hit a cold Lambda instance.
    if os.environ.get("VERCEL") or device_id:
        return _build_audit_report(device_id or "smartphone", report_id=report_id)
    raise HTTPException(404, f"Audit report {report_id} not found")


@app.post("/api/diagnostics/audit/generate")
def generate_audit_report(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = payload or {}
    dev_id = str(payload.get("device_id", "smartphone"))
    return _build_audit_report(dev_id).to_dict()


@app.get("/api/diagnostics/audit/{report_id}/json")
def get_audit_json(report_id: str, device_id: str | None = Query(default=None)) -> dict[str, Any]:
    return _get_or_rebuild_audit(report_id, device_id=device_id).to_dict()


@app.get("/api/diagnostics/audit/{report_id}/html", response_class=HTMLResponse)
def get_audit_html(report_id: str, device_id: str | None = Query(default=None)) -> str:
    return HTMLReportExporter.export(_get_or_rebuild_audit(report_id, device_id=device_id))


@app.get("/api/diagnostics/audit/{report_id}/pdf")
def get_audit_pdf(report_id: str, device_id: str | None = Query(default=None)) -> Response:
    report = _get_or_rebuild_audit(report_id, device_id=device_id)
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
