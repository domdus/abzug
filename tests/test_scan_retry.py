"""Scan-Wiederholungen: frische Geraeteadresse nach "open ... failed".

Die SANE-Zuordnung ist 10 Minuten zwischengespeichert. Scheiterte das
Oeffnen, weil sie auf eine alte Adresse zeigte, liefen alle fuenf Versuche
gegen dieselbe falsche Adresse.
"""

from __future__ import annotations

import pytest

import scanner
from tests.scanfakes import device_of, install

OPEN_FAIL = "scanimage: open of device airscan:e1:Alt failed: Invalid argument"


@pytest.fixture(autouse=True)
def _clean():
    scanner.forget_devices()
    yield
    scanner.forget_devices()


def test_error_core_prefers_scanimage_line():
    lines = [
        "zeroconf: something",
        OPEN_FAIL,
        "zeroconf: MDNS: noise",
    ]
    assert scanner.error_core(lines) == "open of device airscan:e1:Alt failed: Invalid argument"
    assert scanner.error_core(["a " * 200]).endswith("…")
    assert len(scanner.error_core(["a " * 200])) == 160


def test_open_failure_drops_cache_and_retries_with_fresh_id(monkeypatch, tmp_path):
    def script(cmd):
        if device_of(cmd) == "airscan:e1:Alt":
            return [OPEN_FAIL], 1
        return ["Scanned page 1. (scanner status = 5)"], 7

    def write_page(cmd):
        lines, code = script(cmd)
        if code == 7:
            (tmp_path / "run" / "p-0001.jpg").write_bytes(b"x")
        return lines, code

    calls = install(monkeypatch, tmp_path, write_page)
    scanner._SANE_CACHE[("X", "X", "")] = ("airscan:e1:Alt", 1e12)
    fresh = iter(["airscan:e0:X"])
    seen: list = []
    msgs: list = []

    res = scanner.scan(
        tmp_path / "run", source="adf", device="airscan:e1:Alt",
        on_page=lambda p: seen.append(p.name), log=msgs.append,
        resolve=lambda: next(fresh),
    )
    assert [device_of(c) for c in calls] == ["airscan:e1:Alt", "airscan:e0:X"]
    assert scanner._SANE_CACHE == {}
    assert res["pages"] == 1 and seen == ["p-0001.jpg"]
    assert res["attempts"] == 1
    assert any("neu ermittelt: airscan:e0:X" in m for m in msgs)


def test_open_failure_reresolves_only_once(monkeypatch, tmp_path):
    calls = install(monkeypatch, tmp_path, lambda cmd: ([OPEN_FAIL], 1))
    resolved: list = []

    def resolve():
        resolved.append(1)
        return "airscan:e1:Alt"

    scanner.scan(tmp_path / "run", source="adf", device="airscan:e1:Alt", resolve=resolve,
                 attempts=3)
    assert len(resolved) == 1
    assert all(device_of(c) == "airscan:e1:Alt" for c in calls)


def test_flatbed_gets_the_fresh_retry_too(monkeypatch, tmp_path):
    """Flachbett hat nur einen Versuch - der frische Versuch kommt trotzdem."""

    def script(cmd):
        return ([OPEN_FAIL], 1) if device_of(cmd) == "airscan:e1:Alt" else ([], 0)

    calls = install(monkeypatch, tmp_path, script)
    scanner.scan(tmp_path / "run", source="flatbed", device="airscan:e1:Alt",
                 resolve=lambda: "airscan:e0:X")
    assert [device_of(c) for c in calls] == ["airscan:e1:Alt", "airscan:e0:X"]


def test_writing_airscan_conf_drops_cached_ids(monkeypatch, tmp_path):
    """Neue Eintraege verschieben airscan:e<n>:... - alte Zuordnung verwerfen."""
    conf = tmp_path / "airscan.conf"
    monkeypatch.setattr(scanner, "Path", lambda _p: conf)
    scanner._SANE_CACHE["X"] = ("airscan:e1:X", 1e12)
    scanner._DEV_CACHE = (1e12, [{"id": "airscan:e1:X", "model": ""}])
    assert scanner.write_airscan_conf([{"id": "X", "url": "https://192.0.2.1/eSCL/"}]) is None
    assert scanner._SANE_CACHE == {}
    assert scanner._DEV_CACHE == (0.0, [])
    assert '"X" = https://192.0.2.1/eSCL/' in conf.read_text()
