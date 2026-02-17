"""Generate comparison reports in plain-text and HTML formats."""

import os
from datetime import datetime
from string import Template
from typing import Optional

from .comparator import ComparisonResult, Severity, Change
from .models import InsuranceCertificate


# ---------------------------------------------------------------------------
# Plain-text report
# ---------------------------------------------------------------------------

_SEVERITY_ICON = {
    Severity.CRITICAL: "[CRITICAL]",
    Severity.WARNING: "[WARNING] ",
    Severity.INFO: "[INFO]    ",
    Severity.OK: "[OK]      ",
}


def generate_text_report(result: ComparisonResult,
                         old_cert: Optional[InsuranceCertificate] = None,
                         new_cert: Optional[InsuranceCertificate] = None) -> str:
    """Return a human-readable plain-text comparison report."""
    lines: list[str] = []
    sep = "=" * 80

    lines.append(sep)
    lines.append("  INSURANCE CERTIFICATE COMPARISON REPORT")
    lines.append(sep)
    lines.append(f"  Generated : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"  Old cert  : {result.old_source or 'N/A'}")
    lines.append(f"  New cert  : {result.new_source or 'N/A'}")
    lines.append(sep)
    lines.append("")

    # Summary
    counts = result.summary_counts()
    lines.append("  SUMMARY")
    lines.append("  " + "-" * 40)
    lines.append(f"  Total changes detected : {counts['total']}")
    lines.append(f"  Critical               : {counts['critical']}")
    lines.append(f"  Warnings               : {counts['warning']}")
    lines.append(f"  Informational          : {counts['info']}")
    lines.append(f"  OK (improved/same)     : {counts['ok']}")
    lines.append("")

    if result.has_critical:
        lines.append("  *** ACTION REQUIRED: Critical changes detected! ***")
        lines.append("")

    # Group by category
    categories: dict[str, list[Change]] = {}
    for ch in result.changes:
        categories.setdefault(ch.category, []).append(ch)

    for cat, changes in categories.items():
        lines.append(f"  {cat}")
        lines.append("  " + "-" * 60)
        for ch in changes:
            icon = _SEVERITY_ICON[ch.severity]
            lines.append(f"    {icon} {ch.field}")
            if ch.old_value or ch.new_value:
                lines.append(f"               Old: {ch.old_value or '(none)'}")
                lines.append(f"               New: {ch.new_value or '(none)'}")
            lines.append(f"               {ch.message}")
            lines.append("")
        lines.append("")

    if not result.changes:
        lines.append("  No differences detected between the two certificates.")
        lines.append("")

    # Certificate details snapshot
    if old_cert or new_cert:
        lines.append(sep)
        lines.append("  CERTIFICATE DETAILS SNAPSHOT")
        lines.append(sep)
        for label, cert in [("OLD", old_cert), ("NEW", new_cert)]:
            if not cert:
                continue
            lines.append(f"\n  [{label} CERTIFICATE]")
            lines.append(f"    Certificate # : {cert.certificate_number or 'N/A'}")
            lines.append(f"    Issue Date    : {cert.issue_date or 'N/A'}")
            lines.append(f"    Producer      : {cert.producer or 'N/A'}")
            if cert.insured:
                lines.append(f"    Insured       : {cert.insured.name or 'N/A'}")
            lines.append(f"    Holder        : {cert.certificate_holder or 'N/A'}")
            for p in cert.policies:
                lines.append(f"    Policy        : {p.policy_type} | # {p.policy_number or 'N/A'}"
                             f" | {p.effective_date or '?'} - {p.expiration_date or '?'}")
                for c in p.coverages:
                    lines.append(f"      - {c.coverage_type}: {c.limit or 'N/A'}")
            lines.append("")

    lines.append(sep)
    lines.append("  END OF REPORT")
    lines.append(sep)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# HTML report
# ---------------------------------------------------------------------------

_HTML_TEMPLATE = Template("""\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Insurance Certificate Comparison Report</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
         background: #f4f6f9; color: #333; padding: 20px; }
  .container { max-width: 960px; margin: 0 auto; }
  h1 { background: #1a3a5c; color: #fff; padding: 20px; border-radius: 8px 8px 0 0;
       font-size: 1.4em; }
  .meta { background: #fff; padding: 15px 20px; border-bottom: 1px solid #e0e0e0;
          font-size: 0.9em; color: #666; }
  .summary { background: #fff; padding: 20px; display: flex; gap: 15px;
             flex-wrap: wrap; border-bottom: 2px solid #e0e0e0; }
  .stat { flex: 1; min-width: 120px; text-align: center; padding: 12px;
          border-radius: 6px; }
  .stat .num { font-size: 2em; font-weight: bold; }
  .stat .label { font-size: 0.8em; text-transform: uppercase; letter-spacing: 1px; }
  .stat.critical { background: #fdecea; color: #b71c1c; }
  .stat.warning  { background: #fff3e0; color: #e65100; }
  .stat.info     { background: #e3f2fd; color: #0d47a1; }
  .stat.ok       { background: #e8f5e9; color: #1b5e20; }
  .action-banner { background: #b71c1c; color: #fff; padding: 12px 20px;
                   font-weight: bold; text-align: center; }
  .section { background: #fff; margin-top: 16px; border-radius: 8px;
             overflow: hidden; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }
  .section h2 { background: #e8eaf6; padding: 12px 20px; font-size: 1.1em;
                color: #283593; }
  table { width: 100%; border-collapse: collapse; }
  th { background: #f5f5f5; padding: 10px 15px; text-align: left;
       font-size: 0.85em; text-transform: uppercase; color: #666; }
  td { padding: 10px 15px; border-top: 1px solid #eee; font-size: 0.9em; }
  tr.CRITICAL td { background: #fdecea; }
  tr.WARNING td  { background: #fff8e1; }
  tr.INFO td     { background: #f5f5f5; }
  tr.OK td       { background: #e8f5e9; }
  .badge { display: inline-block; padding: 2px 8px; border-radius: 4px;
           font-size: 0.75em; font-weight: bold; color: #fff; }
  .badge.CRITICAL { background: #c62828; }
  .badge.WARNING  { background: #ef6c00; }
  .badge.INFO     { background: #1565c0; }
  .badge.OK       { background: #2e7d32; }
  .details { background: #fff; padding: 20px; margin-top: 16px;
             border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }
  .details h2 { margin-bottom: 12px; color: #1a3a5c; }
  .cert-block { margin-bottom: 20px; }
  .cert-block h3 { color: #283593; margin-bottom: 8px; }
  .cert-block p { margin: 2px 0; font-size: 0.9em; }
  .footer { text-align: center; padding: 20px; font-size: 0.8em; color: #999; }
  .no-changes { padding: 40px; text-align: center; color: #2e7d32; font-size: 1.1em; }
</style>
</head>
<body>
<div class="container">
  <h1>Insurance Certificate Comparison Report</h1>
  <div class="meta">
    <strong>Generated:</strong> $generated_date &nbsp;|&nbsp;
    <strong>Old:</strong> $old_source &nbsp;|&nbsp;
    <strong>New:</strong> $new_source
  </div>

  <div class="summary">
    <div class="stat critical"><div class="num">$critical_count</div><div class="label">Critical</div></div>
    <div class="stat warning"><div class="num">$warning_count</div><div class="label">Warnings</div></div>
    <div class="stat info"><div class="num">$info_count</div><div class="label">Info</div></div>
    <div class="stat ok"><div class="num">$ok_count</div><div class="label">OK</div></div>
  </div>

  $action_banner

  $change_sections

  $no_changes

  $certificate_details

  <div class="footer">
    Insurance Certificate Analyser &mdash; Automated Comparison Report
  </div>
</div>
</body>
</html>
""")


def _html_escape(text: Optional[str]) -> str:
    if not text:
        return ""
    return (text.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _build_change_table(changes: list[Change]) -> str:
    rows = []
    for ch in changes:
        rows.append(
            f'<tr class="{ch.severity.value}">'
            f'<td><span class="badge {ch.severity.value}">{ch.severity.value}</span></td>'
            f"<td>{_html_escape(ch.field)}</td>"
            f"<td>{_html_escape(ch.old_value) or '<em>none</em>'}</td>"
            f"<td>{_html_escape(ch.new_value) or '<em>none</em>'}</td>"
            f"<td>{_html_escape(ch.message)}</td>"
            f"</tr>"
        )
    return "\n".join(rows)


def generate_html_report(result: ComparisonResult,
                         old_cert: Optional[InsuranceCertificate] = None,
                         new_cert: Optional[InsuranceCertificate] = None) -> str:
    """Return a styled HTML comparison report."""
    counts = result.summary_counts()

    # Group changes by category
    categories: dict[str, list[Change]] = {}
    for ch in result.changes:
        categories.setdefault(ch.category, []).append(ch)

    sections_html = ""
    for cat, changes in categories.items():
        table = _build_change_table(changes)
        sections_html += f"""
  <div class="section">
    <h2>{_html_escape(cat)}</h2>
    <table>
      <tr><th>Severity</th><th>Field</th><th>Old Value</th><th>New Value</th><th>Details</th></tr>
      {table}
    </table>
  </div>
"""

    action_banner = ""
    if result.has_critical:
        action_banner = '<div class="action-banner">ACTION REQUIRED: Critical changes detected — review immediately</div>'

    no_changes = ""
    if not result.changes:
        no_changes = '<div class="no-changes">No differences detected between the two certificates.</div>'

    # Certificate details
    details_html = ""
    if old_cert or new_cert:
        details_html = '<div class="details"><h2>Certificate Details Snapshot</h2>'
        for label, cert in [("Old Certificate", old_cert), ("New Certificate", new_cert)]:
            if not cert:
                continue
            details_html += f'<div class="cert-block"><h3>{label}</h3>'
            details_html += f"<p><strong>Certificate #:</strong> {_html_escape(cert.certificate_number) or 'N/A'}</p>"
            details_html += f"<p><strong>Issue Date:</strong> {_html_escape(cert.issue_date) or 'N/A'}</p>"
            details_html += f"<p><strong>Producer:</strong> {_html_escape(cert.producer) or 'N/A'}</p>"
            if cert.insured:
                details_html += f"<p><strong>Insured:</strong> {_html_escape(cert.insured.name) or 'N/A'}</p>"
            details_html += f"<p><strong>Certificate Holder:</strong> {_html_escape(cert.certificate_holder) or 'N/A'}</p>"
            for p in cert.policies:
                details_html += (
                    f"<p><strong>{_html_escape(p.policy_type)}:</strong> "
                    f"# {_html_escape(p.policy_number) or 'N/A'} | "
                    f"{_html_escape(p.effective_date) or '?'} - {_html_escape(p.expiration_date) or '?'}</p>"
                )
                for c in p.coverages:
                    details_html += f"<p>&nbsp;&nbsp;- {_html_escape(c.coverage_type)}: {_html_escape(c.limit) or 'N/A'}</p>"
            details_html += "</div>"
        details_html += "</div>"

    return _HTML_TEMPLATE.substitute(
        generated_date=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        old_source=_html_escape(result.old_source) or "N/A",
        new_source=_html_escape(result.new_source) or "N/A",
        critical_count=counts["critical"],
        warning_count=counts["warning"],
        info_count=counts["info"],
        ok_count=counts["ok"],
        action_banner=action_banner,
        change_sections=sections_html,
        no_changes=no_changes,
        certificate_details=details_html,
    )


# ---------------------------------------------------------------------------
# File writers
# ---------------------------------------------------------------------------

def save_text_report(result: ComparisonResult, output_path: str,
                     old_cert: Optional[InsuranceCertificate] = None,
                     new_cert: Optional[InsuranceCertificate] = None) -> str:
    """Generate and save a plain-text report. Returns the file path."""
    report = generate_text_report(result, old_cert, new_cert)
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w") as f:
        f.write(report)
    return output_path


def save_html_report(result: ComparisonResult, output_path: str,
                     old_cert: Optional[InsuranceCertificate] = None,
                     new_cert: Optional[InsuranceCertificate] = None) -> str:
    """Generate and save an HTML report. Returns the file path."""
    report = generate_html_report(result, old_cert, new_cert)
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w") as f:
        f.write(report)
    return output_path
