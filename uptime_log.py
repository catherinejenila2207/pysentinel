from __future__ import annotations

from collections import defaultdict
import csv
import os
from typing import Any

CSV_HEADERS = ["timestamp", "url", "status_code", "response_ms", "status"]


def uptime_csv_path() -> str:
    base_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_dir, "uptime.csv")


def append_uptime_records(records: list[dict[str, Any]], path: str | None = None) -> None:
    """Append website check records to uptime.csv."""
    if not records:
        return

    target = path or uptime_csv_path()
    file_exists = os.path.exists(target) and os.path.getsize(target) > 0

    with open(target, "a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_HEADERS)
        if not file_exists:
            writer.writeheader()
        for rec in records:
            writer.writerow(
                {
                    "timestamp": rec["timestamp"],
                    "url": rec["url"],
                    "status_code": rec.get("status_code", ""),
                    "response_ms": f"{float(rec.get('response_ms', 0.0)):.1f}",
                    "status": rec["status"],
                }
            )


def print_uptime_report(path: str | None = None) -> None:
    """Read uptime.csv and print per-site uptime % and average response time."""
    target = path or uptime_csv_path()
    if not os.path.exists(target):
        print("No uptime.csv found yet. Run `python main.py` first.")
        return

    stats: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"total": 0, "up": 0, "latency_sum": 0.0, "latency_count": 0}
    )

    with open(target, "r", newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            url = (row.get("url") or "").strip()
            if not url:
                continue
            status = (row.get("status") or "").strip().upper()
            entry = stats[url]
            entry["total"] += 1
            if status in {"OK", "WARN"}:
                entry["up"] += 1

            raw_ms = (row.get("response_ms") or "").strip()
            try:
                ms = float(raw_ms)
                if ms >= 0:
                    entry["latency_sum"] += ms
                    entry["latency_count"] += 1
            except ValueError:
                continue

    if not stats:
        print("uptime.csv has no rows to report.")
        return

    print("Website Uptime Report:")
    for url, entry in sorted(stats.items()):
        total = entry["total"]
        uptime_pct = (entry["up"] / total * 100.0) if total else 0.0
        avg_ms = (
            entry["latency_sum"] / entry["latency_count"]
            if entry["latency_count"]
            else 0.0
        )
        print(
            f"  {url} — {uptime_pct:.1f}% uptime ({entry['up']}/{total}), "
            f"avg {avg_ms:.1f} ms"
        )