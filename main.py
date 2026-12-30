from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import json
import os
import sys
from typing import Any

from checks import Check, build_checks
from config import load_config
from uptime_log import append_uptime_records, print_uptime_report

MAX_HISTORY_RUNS = 50

ANSI_COLORS = {
    "OK": "\033[92m",
    "WARN": "\033[93m",
    "FAIL": "\033[91m",
}
RESET = "\033[0m"


def history_file_path() -> str:
    base_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_dir, "history.json")


def load_history(path: str) -> list[dict[str, Any]]:
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as file:
            data = json.load(file)
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def save_history(path: str, runs: list[dict[str, Any]]) -> None:
    trimmed = runs[-MAX_HISTORY_RUNS:]
    with open(path, "w", encoding="utf-8") as file:
        json.dump(trimmed, file, indent=2)


def print_summary(path: str) -> None:
    runs = load_history(path)
    if not runs:
        print("No run history found.")
        return

    failures: Counter[str] = Counter()
    for run in runs:
        for item in run.get("results", []):
            if item.get("status") == "FAIL":
                failures[item.get("name", "UnknownCheck")] += 1

    print(f"Failure Summary (last {len(runs)} runs):")
    if not failures:
        print("  No FAIL entries recorded.")
        return

    for check_name, count in failures.most_common():
        print(f"  {check_name}: {count} FAIL(s)")


def format_line(result: dict[str, Any]) -> str:
    status = result["status"]
    color = ANSI_COLORS.get(status, "")
    return f"{color}[{status:<4}]{RESET} {result['name']} - {result['detail']}"


def main() -> None:
    if os.name == "nt":
        os.system("")

    parser = argparse.ArgumentParser(description="PySentinel system & website monitor.")
    parser.add_argument(
        "--summary",
        action="store_true",
        help="Show failure counts from history.json",
    )
    parser.add_argument(
        "--report",
        action="store_true",
        help="Show per-site uptime % and average response time from uptime.csv",
    )
    parser.add_argument(
        "--config",
        default=None,
        help="Path to a custom JSON config file",
    )
    args = parser.parse_args()

    hist_path = history_file_path()
    if args.summary:
        print_summary(hist_path)
        return

    if args.report:
        print_uptime_report()
        return

    cfg = load_config(args.config)
    checks: list[Check] = build_checks(cfg)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    results: list[dict[str, Any]] = []
    uptime_records: list[dict[str, Any]] = []

    for chk in checks:
        res = chk.run()
        print(format_line(res))

        uptime_info = res.get("uptime")
        if isinstance(uptime_info, dict):
            record = dict(uptime_info)
            record["timestamp"] = timestamp
            uptime_records.append(record)

        results.append({k: v for k, v in res.items() if k != "uptime"})

    append_uptime_records(uptime_records)

    history = load_history(hist_path)
    history.append({"timestamp": timestamp, "results": results})
    save_history(hist_path, history)

    if any(r["status"] == "FAIL" for r in results):
        sys.exit(1)


if __name__ == "__main__":
    main()