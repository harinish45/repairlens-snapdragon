"""PDF format diagnostic audit report exporter using ReportLab."""
from __future__ import annotations

import io
import logging
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from diagnostics.reporting.audit_report import DiagnosticAuditReport

log = logging.getLogger(__name__)


class PDFReportExporter:
    """Exports structured DiagnosticAuditReport instances into binary PDF files."""

    @classmethod
    def export_bytes(cls, report: DiagnosticAuditReport) -> bytes:
        """Renders report directly to in-memory PDF byte stream."""
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=letter,
            rightMargin=36,
            leftMargin=36,
            topMargin=36,
            bottomMargin=36,
        )
        elements: list[Any] = []
        styles = getSampleStyleSheet()

        cls._add_header(elements, report, styles)
        cls._add_npu_section(elements, report, styles)
        cls._add_hardware_section(elements, report, styles)
        cls._add_damage_section(elements, report, styles)
        cls._add_cost_section(elements, report, styles)
        cls._add_footer_verification(elements, report, styles)

        doc.build(elements)
        return buffer.getvalue()

    @classmethod
    def export_to_file(cls, report: DiagnosticAuditReport, output_path: str | Path) -> Path:
        """Writes PDF bytes to specified file system path."""
        data = cls.export_bytes(report)
        dest = Path(output_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return dest

    @classmethod
    def _add_header(cls, elements: list[Any], report: DiagnosticAuditReport, styles: Any) -> None:
        title_style = ParagraphStyle("TitleStyle", parent=styles["Heading1"], fontSize=18, textColor=colors.HexColor("#0284c7"))
        meta_style = ParagraphStyle("MetaStyle", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#475569"))
        elements.append(Paragraph(f"RepairLens Diagnostic Audit — {report.report_id}", title_style))
        elements.append(Paragraph(f"Device: {report.device_name} ({report.device_id}) | Generated: {report.generated_at} | Offline: {report.offline_verified}", meta_style))
        elements.append(Spacer(1, 14))

    @classmethod
    def _add_npu_section(cls, elements: list[Any], report: DiagnosticAuditReport, styles: Any) -> None:
        if not report.npu_telemetry:
            return
        tel = report.npu_telemetry
        elements.append(Paragraph("Snapdragon NPU Acceleration", styles["Heading3"]))
        data = [
            ["Provider", "Latency", "TOPS", "Power", "Memory"],
            [tel.provider.value, f"{tel.latency_ms:.1f} ms", f"{tel.tops_achieved:.1f} TOPS", f"{tel.power_mw:.0f} mW", f"{tel.memory_mb:.1f} MB"],
        ]
        t = Table(data, colWidths=[180, 80, 80, 80, 80])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.black),
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ]))
        elements.append(t)
        elements.append(Spacer(1, 12))

    @classmethod
    def _add_hardware_section(cls, elements: list[Any], report: DiagnosticAuditReport, styles: Any) -> None:
        if not report.hardware_audit:
            return
        hw = report.hardware_audit
        elements.append(Paragraph(f"Hardware Diagnostics Health (Score: {hw.overall_score}/100)", styles["Heading3"]))
        data = [
            ["Subsystem", "Verdict", "Telemetry", "Action"],
            ["Battery", hw.battery.health_state.value, f"{hw.battery.state_of_health_pct}% SoH", hw.battery.recommendation[:40]],
            ["Display Panel", hw.display.verdict.value, f"{hw.display.score}/100", hw.display.recommendation[:40]],
            ["Touch Matrix", hw.touch.verdict.value, f"{hw.touch.coverage_pct}%", hw.touch.recommendation[:40]],
            ["Thermals", hw.thermal.throttling_state.value, f"{hw.thermal.max_temperature_c} C", hw.thermal.recommendation[:40]],
        ]
        t = Table(data, colWidths=[100, 100, 90, 210])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ]))
        elements.append(t)
        elements.append(Spacer(1, 12))

    @classmethod
    def _add_damage_section(cls, elements: list[Any], report: DiagnosticAuditReport, styles: Any) -> None:
        if not report.damage_detection:
            return
        dmg = report.damage_detection
        elements.append(Paragraph(f"Visual Damage Inspection ({dmg.overall_severity.value})", styles["Heading3"]))
        data = [["Defect Type", "Severity", "Confidence", "Component", "Suggested Action"]]
        for f in dmg.findings[:5]:
            data.append([f.damage_type.value, f.severity.value, f"{f.confidence*100:.0f}%", f.affected_component[:20], f.suggested_repair_action[:30]])
        if len(data) == 1:
            data.append(["No defects detected", "COSMETIC", "100%", "Chassis", "No action needed"])
        t = Table(data, colWidths=[110, 70, 60, 110, 150])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ]))
        elements.append(t)
        elements.append(Spacer(1, 12))

    @classmethod
    def _add_cost_section(cls, elements: list[Any], report: DiagnosticAuditReport, styles: Any) -> None:
        if not report.cost_estimate:
            return
        c = report.cost_estimate
        elements.append(Paragraph("Repair Cost & Decision Matrix", styles["Heading3"]))
        rec_text = f"Recommendation: <b>{c.decision.decision.value}</b> (Score: {c.decision.repairability_score}/10)"
        elements.append(Paragraph(rec_text, styles["Normal"]))
        elements.append(Spacer(1, 6))
        data = [
            ["Cost Item", "Description", "Total (USD)"],
            ["Parts Subtotal", f"{len(c.parts)} part(s)", f"${c.parts_subtotal_usd:.2f}"],
            ["Labor", f"{c.labor.tier.value} ({c.labor.estimated_hours}h)", f"${c.labor.total_labor_usd:.2f}"],
            ["Taxes & Fees", "Diagnostic + Bench + Tax", f"${c.diagnostic_fee_usd + c.recycling_fee_usd + c.tax_usd:.2f}"],
            ["Estimated Total", f"Formatted: {c.formatted_total}", f"${c.total_cost_usd:.2f}"],
        ]
        t = Table(data, colWidths=[150, 200, 150])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ]))
        elements.append(t)
        elements.append(Spacer(1, 12))

    @classmethod
    def _add_footer_verification(cls, elements: list[Any], report: DiagnosticAuditReport, styles: Any) -> None:
        meta_style = ParagraphStyle("FooterMeta", parent=styles["Normal"], fontSize=8, textColor=colors.HexColor("#64748b"))
        elements.append(Paragraph(f"Technician Sign-off: {report.technician_id} | Safety Verdict: {report.safety_verdict}", meta_style))
        elements.append(Paragraph(f"Cryptographic SHA-256 Hash: {report.integrity_hash}", meta_style))
