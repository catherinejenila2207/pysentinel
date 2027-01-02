from __future__ import annotations

import os
from typing import Any


def alerts_log_path() -> str:
    base_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_dir, "alerts.log")


class AlertTracker:
    """Tracks consecutive FAIL counts and emits ALERT / RECOVERED events."""

    def __init__(self, fail_threshold: int = 2, log_path: str | None = None) -> None:
        self.fail_threshold = max(1, int(fail_threshold))
        self.log_path = log_path or alerts_log_path()
        self.fail_counts: dict[str, int] = {}
        self.alerted: set[str] = set()

    def process_results(self, results: list[dict[str, Any]], timestamp: str) -> list[str]:
        events: list[str] = []

        for item in results:
            name = str(item.get("name", "UnknownCheck"))
            status = str(item.get("status", "OK")).upper()
            detail = str(item.get("detail", ""))

            if status == "FAIL":
                count = self.fail_counts.get(name, 0) + 1
                self.fail_counts[name] = count
                if count >= self.fail_threshold and name not in self.alerted:
                    self.alerted.add(name)
                    msg = f"[{timestamp}] ALERT: {name} failed {count} times in a row — {detail}"
                    events.append(msg)
            else:
                was_alerted = name in self.alerted
                self.fail_counts[name] = 0
                if was_alerted:
                    self.alerted.remove(name)
                    msg = f"[{timestamp}] RECOVERED: {name} is {status} — {detail}"
                    events.append(msg)

        if events:
            log_dir = os.path.dirname(self.log_path)
            if log_dir:
                os.makedirs(log_dir, exist_ok=True)
            with open(self.log_path, "a", encoding="utf-8") as handle:
                for line in events:
                    handle.write(line + "\n")

        return events