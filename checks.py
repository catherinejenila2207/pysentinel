from __future__ import annotations

from abc import ABC, abstractmethod
import os
import shutil
import time
from typing import Any

import requests


class Check(ABC):
    """Base class for all PySentinel health checks."""

    def __init__(self, name: str) -> None:
        self.name = name

    @abstractmethod
    def run(self) -> dict[str, Any]:
        """Return {'name': ..., 'status': 'OK' | 'WARN' | 'FAIL', 'detail': ...}."""


class DiskSpaceCheck(Check):
    """Checks free disk space percentage on the target drive."""

    def __init__(
        self,
        path: str = ".",
        min_free_percent: float = 15.0,
        warn_free_percent: float = 25.0,
    ) -> None:
        target = os.path.abspath(os.path.expanduser(path))
        super().__init__(f"DiskSpaceCheck ({target})")
        self.path = target
        self.min_free_percent = float(min_free_percent)
        self.warn_free_percent = float(warn_free_percent)

    def run(self) -> dict[str, Any]:
        try:
            usage = shutil.disk_usage(self.path)
        except OSError as exc:
            return {"name": self.name, "status": "FAIL", "detail": f"Disk read error: {exc}"}

        free_pct = (usage.free / usage.total * 100.0) if usage.total else 0.0
        free_gb = usage.free / (1024 ** 3)
        detail = f"{free_pct:.1f}% free ({free_gb:.1f} GB left)"

        if free_pct < self.min_free_percent:
            status = "FAIL"
        elif free_pct < self.warn_free_percent:
            status = "WARN"
        else:
            status = "OK"

        return {"name": self.name, "status": status, "detail": detail}


class FolderSizeCheck(Check):
    """Checks total folder size in MB against configured thresholds."""

    def __init__(
        self,
        path: str,
        max_folder_mb: float = 2048.0,
        warn_folder_mb: float = 1024.0,
    ) -> None:
        target = os.path.abspath(os.path.expanduser(path))
        super().__init__(f"FolderSizeCheck ({target})")
        self.path = target
        self.max_folder_mb = float(max_folder_mb)
        self.warn_folder_mb = float(warn_folder_mb)

    def run(self) -> dict[str, Any]:
        if not os.path.isdir(self.path):
            return {"name": self.name, "status": "FAIL", "detail": "Folder not found"}

        total_bytes = 0
        for root, _, files in os.walk(self.path):
            for name in files:
                try:
                    total_bytes += os.path.getsize(os.path.join(root, name))
                except OSError:
                    continue

        size_mb = total_bytes / (1024 ** 2)
        detail = f"{size_mb:.1f} MB (limit {self.max_folder_mb:.1f} MB)"

        if size_mb > self.max_folder_mb:
            status = "FAIL"
        elif size_mb > self.warn_folder_mb:
            status = "WARN"
        else:
            status = "OK"

        return {"name": self.name, "status": status, "detail": detail}


class LargeFileCheck(Check):
    """Checks the largest file inside a folder against MB thresholds."""

    def __init__(
        self,
        path: str,
        max_file_mb: float = 500.0,
        warn_file_mb: float = 200.0,
    ) -> None:
        target = os.path.abspath(os.path.expanduser(path))
        super().__init__(f"LargeFileCheck ({target})")
        self.path = target
        self.max_file_mb = float(max_file_mb)
        self.warn_file_mb = float(warn_file_mb)

    def run(self) -> dict[str, Any]:
        if not os.path.isdir(self.path):
            return {"name": self.name, "status": "FAIL", "detail": "Folder not found"}

        largest_bytes = 0
        largest_file: str | None = None

        for root, _, files in os.walk(self.path):
            for name in files:
                filepath = os.path.join(root, name)
                try:
                    size = os.path.getsize(filepath)
                except OSError:
                    continue
                if size > largest_bytes:
                    largest_bytes = size
                    largest_file = filepath

        if largest_file is None:
            return {"name": self.name, "status": "OK", "detail": "No readable files found"}

        size_mb = largest_bytes / (1024 ** 2)
        detail = f"{os.path.basename(largest_file)} is {size_mb:.1f} MB (limit {self.max_file_mb:.1f} MB)"

        if size_mb > self.max_file_mb:
            status = "FAIL"
        elif size_mb > self.warn_file_mb:
            status = "WARN"
        else:
            status = "OK"

        return {"name": self.name, "status": status, "detail": detail}


class FileAgeCheck(Check):
    """Warns if a backup folder has no files newer than max_age_days."""

    def __init__(self, path: str, max_age_days: int = 7) -> None:
        target = os.path.abspath(os.path.expanduser(path))
        super().__init__(f"FileAgeCheck ({target})")
        self.path = target
        self.max_age_days = int(max_age_days)

    def run(self) -> dict[str, Any]:
        if not os.path.isdir(self.path):
            return {"name": self.name, "status": "FAIL", "detail": "Backup folder not found"}

        cutoff = time.time() - (self.max_age_days * 86400)
        newest_mtime: float | None = None
        has_recent = False

        for root, _, files in os.walk(self.path):
            for name in files:
                filepath = os.path.join(root, name)
                try:
                    mtime = os.path.getmtime(filepath)
                except OSError:
                    continue
                if newest_mtime is None or mtime > newest_mtime:
                    newest_mtime = mtime
                if mtime >= cutoff:
                    has_recent = True

        if newest_mtime is None:
            return {
                "name": self.name,
                "status": "WARN",
                "detail": f"No readable files found (threshold {self.max_age_days}d)",
            }

        age_days = (time.time() - newest_mtime) / 86400.0
        if has_recent:
            return {
                "name": self.name,
                "status": "OK",
                "detail": f"Newest file is {age_days:.1f}d old (within {self.max_age_days}d)",
            }

        return {
            "name": self.name,
            "status": "WARN",
            "detail": f"No files newer than {self.max_age_days}d (newest {age_days:.1f}d old)",
        }


class WebsiteCheck(Check):
    """Checks HTTP GET availability, response time, and optional body text."""

    def __init__(
        self,
        url: str,
        timeout_sec: float = 5.0,
        warn_response_ms: float = 1500.0,
        expected_text: str = "",
    ) -> None:
        super().__init__(f"WebsiteCheck ({url})")
        self.url = url.strip()
        self.timeout_sec = float(timeout_sec)
        self.warn_response_ms = float(warn_response_ms)
        self.expected_text = expected_text.strip()

    def run(self) -> dict[str, Any]:
        start = time.perf_counter()
        try:
            response = requests.get(
                self.url,
                timeout=self.timeout_sec,
                headers={"User-Agent": "PySentinel/3.0 (+https://github.com)"},
            )
        except requests.exceptions.Timeout:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            return {
                "name": self.name,
                "status": "FAIL",
                "detail": f"Timeout after {self.timeout_sec:.1f}s",
                "uptime": {
                    "url": self.url,
                    "status_code": "",
                    "response_ms": elapsed_ms,
                    "status": "FAIL",
                },
            }
        except requests.exceptions.ConnectionError:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            return {
                "name": self.name,
                "status": "FAIL",
                "detail": "Connection error (DNS/network unreachable)",
                "uptime": {
                    "url": self.url,
                    "status_code": "",
                    "response_ms": elapsed_ms,
                    "status": "FAIL",
                },
            }
        except requests.exceptions.RequestException as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            reason = exc.__class__.__name__
            return {
                "name": self.name,
                "status": "FAIL",
                "detail": f"Request error ({reason})",
                "uptime": {
                    "url": self.url,
                    "status_code": "",
                    "response_ms": elapsed_ms,
                    "status": "FAIL",
                },
            }

        elapsed_ms = response.elapsed.total_seconds() * 1000.0
        code = response.status_code

        if not (200 <= code < 300):
            return {
                "name": self.name,
                "status": "FAIL",
                "detail": f"HTTP {code} in {elapsed_ms:.0f} ms",
                "uptime": {
                    "url": self.url,
                    "status_code": code,
                    "response_ms": elapsed_ms,
                    "status": "FAIL",
                },
            }

        if self.expected_text and self.expected_text.lower() not in response.text.lower():
            return {
                "name": self.name,
                "status": "WARN",
                "detail": f"HTTP {code} in {elapsed_ms:.0f} ms — missing '{self.expected_text}'",
                "uptime": {
                    "url": self.url,
                    "status_code": code,
                    "response_ms": elapsed_ms,
                    "status": "WARN",
                },
            }

        if elapsed_ms > self.warn_response_ms:
            return {
                "name": self.name,
                "status": "WARN",
                "detail": f"HTTP {code} in {elapsed_ms:.0f} ms (slow > {self.warn_response_ms:.0f} ms)",
                "uptime": {
                    "url": self.url,
                    "status_code": code,
                    "response_ms": elapsed_ms,
                    "status": "WARN",
                },
            }

        return {
            "name": self.name,
            "status": "OK",
            "detail": f"HTTP {code} in {elapsed_ms:.0f} ms",
            "uptime": {
                "url": self.url,
                "status_code": code,
                "response_ms": elapsed_ms,
                "status": "OK",
            },
        }


def build_checks(cfg: dict[str, Any]) -> list[Check]:
    """Instantiate system and website checks from configuration."""
    folders = cfg.get("watched_folders") or ["."]
    checks: list[Check] = []

    min_free = cfg.get("min_free_percent", 15.0)
    warn_free = cfg.get("warn_free_percent", 25.0)
    max_folder = cfg.get("max_folder_mb", 2048.0)
    warn_folder = cfg.get("warn_folder_mb", 1024.0)
    max_file = cfg.get("max_file_mb", 500.0)
    warn_file = cfg.get("warn_file_mb", 200.0)

    seen_drives: set[str] = set()
    for folder in folders:
        abs_folder = os.path.abspath(os.path.expanduser(folder))
        drive = os.path.splitdrive(abs_folder)[0].lower() or abs_folder
        if drive not in seen_drives:
            seen_drives.add(drive)
            checks.append(DiskSpaceCheck(abs_folder, min_free, warn_free))

        checks.append(FolderSizeCheck(abs_folder, max_folder, warn_folder))
        checks.append(LargeFileCheck(abs_folder, max_file, warn_file))

    backup_folder = cfg.get("backup_folder")
    if backup_folder:
        checks.append(FileAgeCheck(backup_folder, int(cfg.get("max_age_days", 7))))

    timeout_sec = float(cfg.get("request_timeout_sec", 5.0))
    warn_ms = float(cfg.get("warn_response_ms", 1500.0))
    for site in cfg.get("sites") or []:
        if isinstance(site, str):
            url, expected = site, ""
        elif isinstance(site, dict):
            url = str(site.get("url", "")).strip()
            expected = str(site.get("expected_text", "")).strip()
        else:
            continue
        if url:
            checks.append(
                WebsiteCheck(
                    url=url,
                    timeout_sec=timeout_sec,
                    warn_response_ms=warn_ms,
                    expected_text=expected,
                )
            )

    return checks