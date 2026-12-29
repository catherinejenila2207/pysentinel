from __future__ import annotations

from abc import ABC, abstractmethod
import os
import shutil
import time
from typing import Any


class Check(ABC):
    """Base class for all PySentinel health checks."""

    def __init__(self, name: str) -> None:
        self.name = name

    @abstractmethod
    def run(self) -> dict[str, str]:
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

    def run(self) -> dict[str, str]:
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

    def run(self) -> dict[str, str]:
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

    def run(self) -> dict[str, str]:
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
    """Stretch goal: warns if a backup folder has no files newer than max_age_days."""

    def __init__(self, path: str, max_age_days: int = 7) -> None:
        target = os.path.abspath(os.path.expanduser(path))
        super().__init__(f"FileAgeCheck ({target})")
        self.path = target
        self.max_age_days = int(max_age_days)

    def run(self) -> dict[str, str]:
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


def build_checks(cfg: dict[str, Any]) -> list[Check]:
    """Instantiate checks from configuration."""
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

    return checks