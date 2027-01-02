from __future__ import annotations

import shutil
from unittest.mock import Mock, patch

import requests

from alerts import AlertTracker
from checks import DiskSpaceCheck, WebsiteCheck
from uptime_log import append_uptime_records, print_uptime_report


def test_disk_space_threshold_fail(tmp_path) -> None:
    fake_usage = shutil.disk_usage(tmp_path)
    # Force free space to 5% so a 15% min threshold triggers FAIL
    mocked_usage = type(fake_usage)(
        total=1000 * (1024 ** 3),
        used=950 * (1024 ** 3),
        free=50 * (1024 ** 3),
    )

    with patch("checks.shutil.disk_usage", return_value=mocked_usage):
        check = DiskSpaceCheck(str(tmp_path), min_free_percent=15.0, warn_free_percent=25.0)
        result = check.run()

    assert result["status"] == "FAIL"
    assert set(result.keys()) >= {"name", "status", "detail"}


def test_alert_tracker_two_strikes_and_recovery(tmp_path) -> None:
    log_file = tmp_path / "alerts.log"
    tracker = AlertTracker(fail_threshold=2, log_path=str(log_file))

    fail_result = [{"name": "WebsiteCheck (https://down.test)", "status": "FAIL", "detail": "HTTP 503"}]
    ok_result = [{"name": "WebsiteCheck (https://down.test)", "status": "OK", "detail": "HTTP 200"}]

    first_events = tracker.process_results(fail_result, "2027-01-02 12:00:00")
    second_events = tracker.process_results(fail_result, "2027-01-02 12:01:00")
    recovered_events = tracker.process_results(ok_result, "2027-01-02 12:02:00")

    assert first_events == []
    assert len(second_events) == 1
    assert "ALERT:" in second_events[0]
    assert len(recovered_events) == 1
    assert "RECOVERED:" in recovered_events[0]
    assert "ALERT:" in log_file.read_text(encoding="utf-8")


def test_uptime_report_math(tmp_path, capsys) -> None:
    csv_file = tmp_path / "uptime.csv"
    append_uptime_records(
        [
            {"timestamp": "t1", "url": "https://a.test", "status_code": 200, "response_ms": 100.0, "status": "OK"},
            {"timestamp": "t2", "url": "https://a.test", "status_code": 500, "response_ms": 300.0, "status": "FAIL"},
        ],
        path=str(csv_file),
    )

    print_uptime_report(path=str(csv_file))
    captured = capsys.readouterr().out

    assert "https://a.test" in captured
    assert "50.0% uptime (1/2)" in captured
    assert "avg 200.0 ms" in captured


def test_website_check_timeout_mocked() -> None:
    with patch("checks.requests.get", side_effect=requests.exceptions.Timeout("timed out")) as mock_get:
        check = WebsiteCheck("https://slow.example", timeout_sec=2.0)
        result = check.run()

    mock_get.assert_called_once()
    assert result["status"] == "FAIL"
    assert "Timeout" in result["detail"]