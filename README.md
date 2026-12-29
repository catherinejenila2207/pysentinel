# PySentinel — System Health Monitor

Standard-library Python monitoring tool built for the SkillMe remote Python internship.

- **Week 1 (`monitor.py`):** Folder size, disk usage, top 5 largest files, extension counts, and `health_log.txt`.
- **Week 2 (`config.py`, `checks.py`, `main.py`):** OOP checks (`DiskSpaceCheck`, `FolderSizeCheck`, `LargeFileCheck`, `FileAgeCheck`), `config.json` thresholds, ANSI output, `history.json` (last 50 runs), and `--summary`.

## Usage

```bash
python main.py
python main.py --summary