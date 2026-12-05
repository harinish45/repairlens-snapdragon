"""Integration tests for Vercel serverless entrypoint, stateless fallbacks, and UI assets."""
from __future__ import annotations

from fastapi.testclient import TestClient

import api.index as vercel_entry
import app.main as main


def test_vercel_entrypoint_serves_ui_and_static():
    main._state.clear()
    client = TestClient(vercel_entry.app, raise_server_exceptions=True)

    root = client.get("/")
    assert root.status_code == 200
    assert "3D Exploded Hardware Wireframe HUD" in root.text
    assert "/static/hud3d.js" in root.text

    for asset in ("/static/hud3d.js", "/static/app.js", "/static/styles.css"):
        res = client.get(asset)
        assert res.status_code == 200, f"failed to serve {asset}"


def test_serverless_status_and_stateless_workflow(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    main._state.clear()
    client = TestClient(vercel_entry.app)

    st = client.get("/api/status")
    assert st.status_code == 200
    body = st.json()
    assert body["vercel_serverless"] is True
    assert body["offline"] is False
    assert body["models"]["llm"]["byok_supported"] is True

    # Stateless symptom call passing device_id directly
    sym = client.post("/api/session/symptom", json={"device_id": "smartphone", "text": "battery drains fast"})
    assert sym.status_code == 200
    assert sym.json()["device"]["id"] == "smartphone"

    # Cold audit report retrieval via device_id fallback
    main._state["audit_reports"].clear()
    pdf = client.get("/api/diagnostics/audit/RL-COLD1234/pdf?device_id=smartphone")
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")


def test_byok_explain_template_fallback():
    client = TestClient(vercel_entry.app)
    res = client.post(
        "/api/ai/byok-explain",
        json={"device_id": "smartphone", "symptom": "screen flickers", "api_key": ""},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["source"] == "template"
    assert data["text"]
