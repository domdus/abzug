"""Fehler, die sich nicht von selbst geben, werden nicht fuenfmal wiederholt.

Auf CT 106 (ET-4850, nur Flatbed|ADF) lehnte scanimage "--source ADF Duplex"
mit "Invalid argument" ab; abzug wartete trotzdem 5+10+15+20 s und
versuchte es fuenfmal.
"""

from __future__ import annotations

import pytest

import scanner
from tests.scanfakes import install

SOURCE_FAIL = "scanimage: setting of option --source failed (Invalid argument)"


@pytest.fixture(autouse=True)
def _clean():
    scanner.forget_devices()
    yield
    scanner.forget_devices()


def _sleeps(monkeypatch):
    waited: list = []
    monkeypatch.setattr(scanner.time, "sleep", waited.append)
    return waited


def test_source_rejected_is_not_retried(monkeypatch, tmp_path):
    calls = install(monkeypatch, tmp_path, lambda cmd: ([SOURCE_FAIL], 1))
    waited = _sleeps(monkeypatch)
    res = scanner.scan(tmp_path / "run", source="adf-duplex", device="airscan:e0:X")
    assert len(calls) == 1
    assert waited == []
    assert res["deterministic"] is True
    assert res["attempts"] == 1
    assert "„ADF Duplex“" in res["error"] and "Invalid argument" in res["error"]


@pytest.mark.parametrize(
    "line",
    [
        "scanimage: setting of option --resolution failed (Invalid argument)",
        "scanimage: unrecognized option '--batch-start'",
    ],
)
def test_other_option_errors_are_not_retried(monkeypatch, tmp_path, line):
    calls = install(monkeypatch, tmp_path, lambda cmd: ([line], 1))
    res = scanner.scan(tmp_path / "run", source="adf", device="airscan:e0:X")
    assert len(calls) == 1
    assert res["deterministic"] is True


def test_open_invalid_argument_stops_after_fresh_attempt(monkeypatch, tmp_path):
    line = "scanimage: open of device airscan:e9:X failed: Invalid argument"
    calls = install(monkeypatch, tmp_path, lambda cmd: ([line], 1))
    res = scanner.scan(tmp_path / "run", source="adf", device="airscan:e9:X",
                       resolve=lambda: "airscan:e9:X")
    assert len(calls) == 1
    assert "airscan.conf" in res["error"]


@pytest.mark.parametrize(
    "line",
    [
        "scanimage: sane_start: Error during device I/O",
        "scanimage: open of device airscan:e0:X failed: Device busy",
    ],
)
def test_transient_errors_are_still_retried(monkeypatch, tmp_path, line):
    calls = install(monkeypatch, tmp_path, lambda cmd: ([line], 1))
    res = scanner.scan(tmp_path / "run", source="adf", device="airscan:e0:X", attempts=3)
    assert len(calls) == 3
    assert not res.get("deterministic")
