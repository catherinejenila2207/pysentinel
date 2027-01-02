# PySentinel — System Health & Website Monitor

Python monitoring tool built for the SkillMe remote Python internship (`catherinejenila2207/pysentinel`).

- **Week 1 (`monitor.py`):** Folder size, disk usage, top 5 largest files, extension counts, and `health_log.txt`.
- **Week 2 (`config.py`, `checks.py`, `main.py`):** OOP checks (`DiskSpaceCheck`, `FolderSizeCheck`, `LargeFileCheck`, `FileAgeCheck`), `config.json` thresholds, ANSI output, `history.json` (last 50 runs), and `--summary`.
- **Week 3 (`WebsiteCheck`, `uptime_log.py`, `requirements.txt`):** HTTP GET checks with `requests`, explicit timeouts, separate `Timeout` / `ConnectionError` / `RequestException` handling, optional `expected_text` checks, `uptime.csv` logging, and `--report`.

## Setup

```bash
pip install -r requirements.txt