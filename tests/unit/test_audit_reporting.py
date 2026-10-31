"""Unit tests for Diagnostic Audit Report generation, HTML and PDF exporters."""
import json
import pytest

from diagnostics.cost.estimator import RepairCostEstimator
from diagnostics.hardware.engine import HardwareDiagnosticsEngine
from diagnostics.reporting.audit_report import DiagnosticAuditReport
from diagnostics.reporting.html_exporter import HTMLReportExporter
from diagnostics.reporting.pdf_exporter import PDFReportExporter


def test_audit_report_creation():
    hw_engine = HardwareDiagnosticsEngine()
    cost_estimator = RepairCostEstimator()
    hw_report = hw_engine.run_full_suite()
    cost = cost_estimator.estimate("smartphone", hardware_report=hw_report)

    report = DiagnosticAuditReport.create(
        device_id="smartphone",
        device_name="Snapdragon Mobile Reference",
        device_category="mobile",
        offline_verified=True,
        hardware_audit=hw_report,
        cost_estimate=cost,
    )

    assert report.report_id.startswith("RL-")
    assert report.offline_verified is True
    assert len(report.integrity_hash) == 64  # SHA-256
    d = report.to_dict()
    assert d["device_id"] == "smartphone"
    assert "hardware_audit" in d
    assert "cost_estimate" in d

    json_str = report.to_json()
    parsed = json.loads(json_str)
    assert parsed["report_id"] == report.report_id


def test_html_exporter():
    hw_engine = HardwareDiagnosticsEngine()
    cost_estimator = RepairCostEstimator()
    hw_report = hw_engine.run_full_suite()
    cost = cost_estimator.estimate("smartphone", hardware_report=hw_report)

    report = DiagnosticAuditReport.create(
        device_id="smartphone",
        device_name="Snapdragon Mobile Reference",
        device_category="mobile",
        offline_verified=True,
        hardware_audit=hw_report,
        cost_estimate=cost,
    )

    html_out = HTMLReportExporter.export(report)
    assert "<!DOCTYPE html>" in html_out
    assert report.report_id in html_out
    assert "VERIFIED OFFLINE MODE" in html_out
    assert report.integrity_hash in html_out
    assert "@media print" in html_out


def test_pdf_exporter(tmp_path):
    hw_engine = HardwareDiagnosticsEngine()
    cost_estimator = RepairCostEstimator()
    hw_report = hw_engine.run_full_suite()
    cost = cost_estimator.estimate("smartphone", hardware_report=hw_report)

    report = DiagnosticAuditReport.create(
        device_id="smartphone",
        device_name="Snapdragon Mobile Reference",
        device_category="mobile",
        offline_verified=True,
        hardware_audit=hw_report,
        cost_estimate=cost,
    )

    pdf_bytes = PDFReportExporter.export_bytes(report)
    assert len(pdf_bytes) > 500
    assert pdf_bytes.startswith(b"%PDF")

    out_file = tmp_path / "test_report.pdf"
    written = PDFReportExporter.export_to_file(report, out_file)
    assert written.is_file()
    assert written.stat().st_size > 500
