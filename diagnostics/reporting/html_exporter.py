"""HTML format diagnostic audit report exporter."""
from __future__ import annotations

import html
from typing import Sequence

from diagnostics.reporting.audit_report import DiagnosticAuditReport


class HTMLReportExporter:
    """Renders standalone, responsive HTML diagnostic audit summaries."""

    @classmethod
    def export(cls, report: DiagnosticAuditReport) -> str:
        """Transforms structured report into styled HTML."""
        dev_name = html.escape(report.device_name)
        dev_id = html.escape(report.device_id)
        rep_id = html.escape(report.report_id)
        hash_str = html.escape(report.integrity_hash)

        hw_section = cls._render_hardware_section(report)
        dmg_section = cls._render_damage_section(report)
        cost_section = cls._render_cost_section(report)
        telemetry_section = cls._render_npu_section(report)

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>RepairLens Audit Report — {rep_id}</title>
<style>
  :root {{
    --bg: #0f141c; --card: #18202c; --border: #283548; --text: #e2e8f0;
    --text-dim: #94a3b8; --accent: #38bdf8; --green: #34d399; --red: #f87171;
    --orange: #fb923c;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }}
  body {{ background: var(--bg); color: var(--text); padding: 24px; line-height: 1.5; }}
  .container {{ max-width: 960px; margin: 0 auto; }}
  header {{ display: flex; justify-content: space-between; align-items: center; border-bottom: 2px solid var(--border); padding-bottom: 16px; margin-bottom: 24px; }}
  .brand {{ font-size: 24px; font-weight: 700; color: var(--accent); }}
  .badge {{ display: inline-block; padding: 4px 10px; border-radius: 9999px; font-size: 12px; font-weight: 600; text-transform: uppercase; }}
  .badge-offline {{ background: rgba(52, 211, 153, 0.15); color: var(--green); border: 1px solid var(--green); }}
  .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 20px; margin-bottom: 20px; }}
  h2 {{ font-size: 18px; color: var(--accent); margin-bottom: 14px; border-bottom: 1px solid var(--border); padding-bottom: 6px; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 10px; }}
  th, td {{ padding: 10px 12px; text-align: left; border-bottom: 1px solid var(--border); font-size: 14px; }}
  th {{ color: var(--text-dim); font-weight: 600; background: rgba(255,255,255,0.02); }}
  .rec-banner {{ padding: 16px; border-radius: 8px; font-weight: 600; margin-top: 12px; }}
  .rec-green {{ background: rgba(52, 211, 153, 0.15); border: 1px solid var(--green); color: var(--green); }}
  .rec-orange {{ background: rgba(251, 146, 60, 0.15); border: 1px solid var(--orange); color: var(--orange); }}
  .hash-box {{ font-family: monospace; font-size: 11px; color: var(--text-dim); word-break: break-all; margin-top: 8px; }}
  @media print {{
    body {{ background: #fff; color: #000; padding: 10px; }}
    .card {{ background: #fff; border: 1px solid #ccc; }}
    th, td {{ border-color: #ddd; color: #000; }}
  }}
</style>
</head>
<body>
<div class="container">
  <header>
    <div>
      <div class="brand">🔧 RepairLens Diagnostic Audit</div>
      <div style="font-size: 13px; color: var(--text-dim);">Device: <strong>{dev_name}</strong> ({dev_id}) · Timestamp: {report.generated_at}</div>
    </div>
    <div>
      <span class="badge badge-offline">{'⚡ VERIFIED OFFLINE MODE' if report.offline_verified else 'LOCAL PROBE'}</span>
    </div>
  </header>

  {telemetry_section}
  {hw_section}
  {dmg_section}
  {cost_section}

  <div class="card">
    <h2>Audit Security & Integrity Verification</h2>
    <div style="font-size: 13px;">Technician Inspector: <strong>{html.escape(report.technician_id)}</strong></div>
    <div style="font-size: 13px; margin-top: 4px;">Safety Verdict: <strong>{html.escape(report.safety_verdict)}</strong></div>
    <div class="hash-box">SHA-256 Digital Fingerprint: {hash_str}</div>
  </div>
</div>
</body>
</html>"""

    @classmethod
    def _render_npu_section(cls, report: DiagnosticAuditReport) -> str:
        if not report.npu_telemetry:
            return ""
        tel = report.npu_telemetry
        return f"""<div class="card">
  <h2>Snapdragon NPU Acceleration Telemetry</h2>
  <table>
    <thead><tr><th>Provider</th><th>Latency</th><th>Throughput</th><th>Power</th><th>Memory</th></tr></thead>
    <tbody><tr>
      <td>{html.escape(tel.provider.value)}</td>
      <td>{tel.latency_ms:.2f} ms</td>
      <td>{tel.tops_achieved:.1f} TOPS</td>
      <td>{tel.power_mw:.0f} mW</td>
      <td>{tel.memory_mb:.1f} MB</td>
    </tr></tbody>
  </table>
</div>"""

    @classmethod
    def _render_hardware_section(cls, report: DiagnosticAuditReport) -> str:
        if not report.hardware_audit:
            return ""
        hw = report.hardware_audit
        return f"""<div class="card">
  <h2>Hardware Diagnostics Health ({hw.overall_score}/100)</h2>
  <table>
    <thead><tr><th>Subsystem</th><th>Verdict</th><th>Key Telemetry</th><th>Recommendation</th></tr></thead>
    <tbody>
      <tr><td>Battery</td><td>{hw.battery.health_state.value}</td><td>{hw.battery.state_of_health_pct}% SoH</td><td>{html.escape(hw.battery.recommendation)}</td></tr>
      <tr><td>Display Panel</td><td>{hw.display.verdict.value}</td><td>{hw.display.score}/100 score</td><td>{html.escape(hw.display.recommendation)}</td></tr>
      <tr><td>Touch Matrix</td><td>{hw.touch.verdict.value}</td><td>{hw.touch.coverage_pct}% coverage</td><td>{html.escape(hw.touch.recommendation)}</td></tr>
      <tr><td>Thermals</td><td>{hw.thermal.throttling_state.value}</td><td>{hw.thermal.max_temperature_c}°C max</td><td>{html.escape(hw.thermal.recommendation)}</td></tr>
    </tbody>
  </table>
</div>"""

    @classmethod
    def _render_damage_section(cls, report: DiagnosticAuditReport) -> str:
        if not report.damage_detection:
            return ""
        dmg = report.damage_detection
        rows: list[str] = []
        for f in dmg.findings:
            rows.append(f"""<tr>
              <td>{html.escape(f.damage_type.value)}</td>
              <td>{html.escape(f.severity.value)}</td>
              <td>{f.confidence * 100:.1f}%</td>
              <td>{html.escape(f.affected_component)}</td>
              <td>{html.escape(f.suggested_repair_action)}</td>
            </tr>""")
        rows_html = "".join(rows) if rows else "<tr><td colspan='5'>No physical defects detected.</td></tr>"
        return f"""<div class="card">
  <h2>Visual Damage Inspection ({dmg.overall_severity.value})</h2>
  <table>
    <thead><tr><th>Defect</th><th>Severity</th><th>Confidence</th><th>Affected Component</th><th>Repair Action</th></tr></thead>
    <tbody>{rows_html}</tbody>
  </table>
</div>"""

    @classmethod
    def _render_cost_section(cls, report: DiagnosticAuditReport) -> str:
        if not report.cost_estimate:
            return ""
        c = report.cost_estimate
        dec = c.decision
        banner_class = "rec-green" if "REPAIR" in dec.decision.value else "rec-orange"
        return f"""<div class="card">
  <h2>Repair Cost Estimate & Decision Matrix</h2>
  <div class="rec-banner {banner_class}">
    Decision: <strong>{dec.decision.value}</strong> · Repairability Score: {dec.repairability_score}/10
    <div style="font-size: 13px; font-weight: normal; margin-top: 4px;">{html.escape(dec.rationale)}</div>
  </div>
  <table>
    <thead><tr><th>Item</th><th>Category / Details</th><th>Amount</th></tr></thead>
    <tbody>
      <tr><td>Parts Subtotal</td><td>{len(c.parts)} part(s) selected</td><td>${c.parts_subtotal_usd:.2f}</td></tr>
      <tr><td>Technician Labor</td><td>{c.labor.tier.value} ({c.labor.estimated_hours} hrs @ ${c.labor.hourly_rate_usd}/hr)</td><td>${c.labor.total_labor_usd:.2f}</td></tr>
      <tr><td>Diagnostic & Recycling</td><td>Standard bench service</td><td>${c.diagnostic_fee_usd + c.recycling_fee_usd:.2f}</td></tr>
      <tr><td>Taxes</td><td>Applicable regional tax</td><td>${c.tax_usd:.2f}</td></tr>
      <tr style="font-weight: 700;"><td>Total ({c.target_currency.value})</td><td>Local formatted estimate</td><td>{c.formatted_total}</td></tr>
    </tbody>
  </table>
</div>"""
