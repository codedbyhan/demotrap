"""Report renderers: text, JSON, Markdown, HTML."""
from __future__ import annotations

import html
import json

from .scanner import Finding, summarize


def _enabled_label(f: Finding) -> str:
    return {True: "enabled", False: "DISABLED", None: "n/a"}[f.enabled]


def render_text(findings: list[Finding], target: str) -> str:
    s = summarize(findings)
    lines = [f"DemoTrap scan: {target}",
             f"Findings: {s['total']} (high {s['high']}, medium {s['medium']}, "
             f"low {s['low']}; enabled {s['enabled']}, disabled {s['disabled']})", ""]
    if not findings:
        lines.append("No demo/fake content found. Nice and clean.")
    for f in findings:
        lines.append(f"[{f.severity.upper()}] {f.rule} — {f.file}"
                     + (f" block={f.block}" if f.block else "")
                     + (f" type={f.block_type}" if f.block_type else "")
                     + f" ({_enabled_label(f)})")
        lines.append(f"  text: {f.text}")
        lines.append(f"  at:   {f.path}")
        lines.append(f"  fix:  {f.fix}")
    return "\n".join(lines) + "\n"


def render_json(findings: list[Finding], target: str) -> str:
    return json.dumps({"target": target, "summary": summarize(findings),
                       "findings": [f.to_dict() for f in findings]},
                      indent=2, ensure_ascii=False) + "\n"


def render_markdown(findings: list[Finding], target: str) -> str:
    s = summarize(findings)
    lines = [f"# DemoTrap report — `{target}`", "",
             f"**{s['total']} findings** (high {s['high']}, medium {s['medium']}, "
             f"low {s['low']}; enabled {s['enabled']}, disabled {s['disabled']})", ""]
    if not findings:
        lines.append("No demo/fake content found. Nice and clean.")
    for f in findings:
        text = f.text.replace("|", "\\|")
        lines += [f"## [{f.severity.upper()}] {f.rule}",
                  f"- **File:** `{f.file}`"
                  + (f" · **Block:** `{f.block}`" if f.block else "")
                  + (f" · **Type:** `{f.block_type}`" if f.block_type else "")
                  + f" · **State:** {_enabled_label(f)}",
                  f"- **Text:** {text}",
                  f"- **At:** `{f.path}`",
                  f"- **Fix:** {f.fix}", ""]
    return "\n".join(lines)


def render_html(findings: list[Finding], target: str) -> str:
    s = summarize(findings)
    rows = []
    for f in findings:
        rows.append(
            "<tr>"
            f"<td class='{f.severity}'>{html.escape(f.severity.upper())}</td>"
            f"<td>{html.escape(f.rule)}</td>"
            f"<td>{html.escape(f.file)}"
            + (f"<br>block: {html.escape(f.block)}" if f.block else "")
            + (f"<br>type: {html.escape(f.block_type)}" if f.block_type else "")
            + f"<br>{_enabled_label(f)}</td>"
            f"<td>{html.escape(f.text)}<br><small>{html.escape(f.path)}</small></td>"
            f"<td>{html.escape(f.fix)}</td></tr>")
    body = ("<p>No demo/fake content found. Nice and clean.</p>" if not findings
            else "<table><thead><tr><th>Severity</th><th>Rule</th><th>Where</th>"
                 "<th>Text</th><th>Fix</th></tr></thead><tbody>"
                 + "".join(rows) + "</tbody></table>")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>DemoTrap report — {html.escape(target)}</title>
<style>body{{font-family:system-ui,sans-serif;margin:2rem;color:#14213d}}
table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid #ccd;padding:.5rem;text-align:left;vertical-align:top}}
.high{{color:#b00020;font-weight:700}}.medium{{color:#b26a00;font-weight:700}}.low{{color:#555}}</style>
</head><body><h1>DemoTrap report</h1>
<p>Target: <code>{html.escape(target)}</code> — {s['total']} findings
(high {s['high']}, medium {s['medium']}, low {s['low']};
enabled {s['enabled']}, disabled {s['disabled']})</p>
{body}</body></html>
"""


RENDERERS = {"text": render_text, "json": render_json,
             "markdown": render_markdown, "html": render_html}
