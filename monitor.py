from __future__ import annotations

from collections import Counter
from datetime import datetime
import os
import shutil


def human_size(num_bytes: int) -> str:
    """Convert a byte count into a readable B, KB, MB, GB, or TB string."""
    units = ("B", "KB", "MB", "GB", "TB")
    size = float(max(0, num_bytes))
    for unit in units:
        if size < 1024.0 or unit == units[-1]:
            if unit == "B":
                return f"{int(size)} {unit}"
            return f"{size:.1f} {unit}"
        size /= 1024.0
    return f"{size:.1f} TB"


def disk_usage(path: str) -> tuple[float, float, float, float]:
    """Return (total_gb, used_gb, free_gb, free_percent) for the given path."""
    usage = shutil.disk_usage(path)
    gib = 1024**3
    total_gb = usage.total / gib
    used_gb = usage.used / gib
    free_gb = usage.free / gib
    free_pct = (usage.free / usage.total * 100.0) if usage.total else 0.0
    return total_gb, used_gb, free_gb, free_pct


def folder_size(path: str) -> tuple[int, Counter[str], list[tuple[int, str]]]:
    """Walk a folder and return (total_bytes, extension_counts, all_files)."""
    total_bytes = 0
    ext_counts: Counter[str] = Counter()
    files: list[tuple[int, str]] = []

    for root, _, filenames in os.walk(path):
        for name in filenames:
            filepath = os.path.join(root, name)
            try:
                size = os.path.getsize(filepath)
            except (OSError, PermissionError):
                continue

            total_bytes += size
            files.append((size, filepath))

            ext = os.path.splitext(name)[1].lower()
            ext_counts[ext if ext else "<no ext>"] += 1

    return total_bytes, ext_counts, files


def largest_files(path: str, n: int = 5) -> list[tuple[int, str]]:
    """Return the n largest files as (size, filepath) tuples, largest first."""
    _, _, files = folder_size(path)
    files.sort(key=lambda item: item[0], reverse=True)
    return files[:n]


def append_log(
    log_path: str,
    timestamp: str,
    free_pct: float,
    total_folder_bytes: int,
    target_path: str,
) -> None:
    """Append exactly one summary line to the log file."""
    line = (
        f"{timestamp} | path={target_path} | free_disk={free_pct:.1f}% | "
        f"folder_size={human_size(total_folder_bytes)}\n"
    )
    with open(log_path, "a", encoding="utf-8") as log_file:
        log_file.write(line)


def main() -> None:
    raw_input = input("Enter folder path to scan (press Enter for current folder): ").strip()
    target_path = raw_input if raw_input else "."

    if not os.path.exists(target_path) or not os.path.isdir(target_path):
        print(f"Could not scan '{target_path}': folder does not exist or is not a directory.")
        return

    abs_target = os.path.abspath(target_path)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    try:
        total_gb, used_gb, free_gb, free_pct = disk_usage(abs_target)
    except (OSError, PermissionError) as exc:
        print(f"Unable to read disk usage for '{abs_target}': {exc}")
        return

    total_bytes, ext_counts, files = folder_size(abs_target)
    top_files = sorted(files, key=lambda item: item[0], reverse=True)[:5]

    print("\n=== System Health Snapshot ===")
    print(f"Timestamp  : {timestamp}")
    print(f"Target     : {abs_target}")
    print(
        f"Disk Space : {used_gb:.1f} GB used / {total_gb:.1f} GB total "
        f"({free_gb:.1f} GB free, {free_pct:.1f}% free)"
    )
    print(f"Folder Size: {human_size(total_bytes)}")

    print("\nTop 5 Largest Files:")
    if not top_files:
        print("  (No readable files found)")
    else:
        for idx, (size, filepath) in enumerate(top_files, start=1):
            print(f"  {idx}. {human_size(size):>8}  {filepath}")

    print("\nFiles by Extension (Top 10):")
    if not ext_counts:
        print("  (No files found)")
    else:
        for ext, count in ext_counts.most_common(10):
            print(f"  {ext:<10} {count}")

    log_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "health_log.txt")
    append_log(log_file, timestamp, free_pct, total_bytes, abs_target)
    print(f"\nAppended summary to {log_file}")


if __name__ == "__main__":
    main()