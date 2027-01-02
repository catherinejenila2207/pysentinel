from __future__ import annotations

import html
import os
from typing import Any

STATUS_STYLES = {
    "OK": ("#166534", "#dcfce7"),
    "WARN": ("#92400e", "#fef3c7"),
    "FAIL": ("#991b1b", "#fee2e2"),
}


def status_html_path() -> str:
    base_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_dir, "status.html")


def write_status_html(
    results: list[dict[str, Any]],
    timestamp: str,
    refresh_seconds: int = 60,
    output_path: str | None = None,
) -> str:
    target = output_path or status_html_path()
    refresh = max(5, int(refresh_seconds))

    rows_html: list[str] = []
    for item in results:
        name = html.escape(str(item.get("name", "UnknownCheck")))
        status = str(item.get("status", "OK")).upper()
        detail = html.escape(str(item.get("detail", "")))
        fg, bg = STATUS_STYLES.get(status, ("#1f2937", "#e5e7eb"))
        rows_html.append(
            f"        <tr>\n"
            f"          <td>{name}</td>\n"
            f"          <td><span class=\"badge\" style=\"color:{fg};background:{bg};\">{html.escape(status)}</span></td>\n"
            f"          <td>{detail}</td>\n"
            f"          <td>{html.escape(timestamp)}</td>\n"
            f"        </tr>"
        )

    body_rows = "\n".join(rows_html) if rows_html else (
        '        <tr><td colspan="4">No check results recorded.</td></tr>'
    )

    page = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta http-equiv="refresh" content="{refresh}">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>PySentinel Status</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; margin: 2rem; background: #0f172a; color: #e2e8f0; }}
    h1 {{ margin: 0 0 0.25rem; font-size: 1.5rem; }}
    .meta {{ color: #94a3b8; margin-bottom: 1.25rem; font-size: 0.9rem; }}
    table {{ width: 100%; border-collapse: collapse; background: #1e293b; border-radius: 8px; overflow: hidden; }}
    th, td {{ padding: 0.75rem 1rem; text-align: left; border-bottom: 1px solid #334155; }}
    th {{ background: #0b1220; font-size: 0.85rem; text-transform: uppercase; letter-spacing: 0.04em; color: #cbd5e1; }}
    .badge {{ padding: 0.2rem 0.6rem; border-radius: 999px; font-weight: 700; font-size: 0.8rem; }}
  </style>
</head>
<body>
  <h1>PySentinel Status Dashboard</h1>
  <div class="meta">Last updated: {html.escape(timestamp)} · Auto-refresh: {refresh}s</div>
  <table>
    <thead>
      <tr>
        <th>Check</th>
        <th>Status</th>
        <th>Detail</th>
        <th>Last Checked</th>
      </tr>
    </thead>
    <tbody>
{body_rows}
    </tbody>
  </table>
</body>
</html>
"""

    out_dir = os.path.dirname(target)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(target, "w", encoding="utf-8") as handle:
        handle.write(page)

    return target