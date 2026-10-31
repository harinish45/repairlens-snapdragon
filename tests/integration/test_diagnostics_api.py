"""Integration tests for RepairLens diagnostic REST API endpoints."""
import io
import pytest
from fastapi.testclient import TestClient
from PIL import Image

import app.main as main


@pytest.fixture
def client():
    with TestClient(main.app) as c:
        yield c


def test_api_health_and_status(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}

    r_status = client.get("/api/status")
    assert r_status.status_code == 200
    data = r_status.json()
    assert "npu" in data
    assert "damage_yolo" in data["models"]
    assert "smartphone" in data["knowledge_devices"]


def test_npu_benchmark_api(client):
    r = client.post("/api/diagnostics/npu/benchmark", json={"runs": 3})
    assert r.status_code == 200
    data = r.json()
    assert data["runs"] == 3
    assert data["p50_ms"] > 0
    assert "telemetry" in data


def test_visual_damage_api(client):
    img = Image.new("RGB", (256, 256), color=(40, 40, 40))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)

    files = {"file": ("test_frame.jpg", buf.getvalue(), "image/jpeg")}
    r = client.post("/api/diagnostics/vision/damage", files=files)
    assert r.status_code == 200
    data = r.json()
    assert "findings" in data
    assert "overall_severity" in data
    assert "telemetry" in data


def test_hardware_diagnostics_api(client):
    r = client.post("/api/diagnostics/hardware/run")
    assert r.status_code == 200
    data = r.json()
    assert "overall_score" in data
    assert "battery" in data
    assert "display" in data
    assert "touch" in data
    assert "thermal" in data


def test_cost_estimation_api(client):
    payload = {"device_id": "smartphone", "currency": "EUR"}
    r = client.post("/api/diagnostics/cost/estimate", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["target_currency"] == "EUR"
    assert data["total_cost_usd"] > 0
    assert "decision" in data


def test_audit_report_full_lifecycle_api(client):
    # 1. Generate report
    gen_resp = client.post("/api/diagnostics/audit/generate", json={"device_id": "smartphone"})
    assert gen_resp.status_code == 200
    report_data = gen_resp.json()
    report_id = report_data["report_id"]
    assert report_id.startswith("RL-")

    # 2. Get JSON
    json_resp = client.get(f"/api/diagnostics/audit/{report_id}/json")
    assert json_resp.status_code == 200
    assert json_resp.json()["report_id"] == report_id

    # 3. Get HTML
    html_resp = client.get(f"/api/diagnostics/audit/{report_id}/html")
    assert html_resp.status_code == 200
    assert "<!DOCTYPE html>" in html_resp.text
    assert report_id in html_resp.text

    # 4. Get PDF
    pdf_resp = client.get(f"/api/diagnostics/audit/{report_id}/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF")
