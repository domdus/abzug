"""Statusanzeige waehrend der Wiederholungen.

"Versuch 1 fehlgeschlagen (0 Job(s) aufgeraeumt) - warte 5 s" enthielt
"warte" und erschien als "Scanner arbeitet noch" - obwohl der Scan
gescheitert war. Ausserdem wartete scan() nach dem letzten Versuch noch
einmal 25 s.
"""

from __future__ import annotations

import pytest

import scanner
from tests.scanfakes import install

IO_ERR = "scanimage: sane_start: Error during device I/O"


@pytest.fixture(autouse=True)
def _clean():
    scanner.forget_devices()
    yield
    scanner.forget_devices()


def test_retry_messages_are_honest(main_mod, monkeypatch, tmp_path):
    install(monkeypatch, tmp_path, lambda cmd: ([IO_ERR], 1))
    msgs: list = []
    scanner.scan(tmp_path / "run", source="adf", device="airscan:e0:X", attempts=3,
                 log=msgs.append)
    shown = [main_mod.plain_status(m) for m in msgs]
    assert shown == [
        "Versuch 1 von 3 fehlgeschlagen: sane_start: Error during device I/O",
        "Versuch 2 von 3 läuft",
        "Versuch 2 von 3 fehlgeschlagen: sane_start: Error during device I/O",
        "Versuch 3 von 3 läuft",
        "Versuch 3 von 3 fehlgeschlagen: sane_start: Error during device I/O",
    ]
    assert "Scanner arbeitet noch" not in shown


def test_no_wait_after_last_attempt(monkeypatch, tmp_path):
    install(monkeypatch, tmp_path, lambda cmd: ([IO_ERR], 1))
    waited: list = []
    monkeypatch.setattr(scanner.time, "sleep", waited.append)
    scanner.scan(tmp_path / "run", source="adf", device="airscan:e0:X", attempts=3)
    assert waited == [5, 10]


@pytest.mark.parametrize(
    ("msg", "shown"),
    [
        ("Gerät arbeitet noch (Processing) - warte", "Scanner arbeitet noch"),
        ("Scanner antwortet nicht – Aufwachversuch läuft", "Scanner wird aufgeweckt"),
        ("Öffnen von airscan:e1:X fehlgeschlagen – neu ermittelt: airscan:e0:X",
         "Scanner-Adresse wird neu ermittelt"),
    ],
)
def test_other_messages_unchanged(main_mod, msg, shown):
    assert main_mod.plain_status(msg) == shown


def test_long_reason_is_shortened(main_mod):
    msg = "Versuch 1 von 5 fehlgeschlagen: " + "x" * 300 + " – neuer Versuch in 5 s"
    assert len(main_mod.plain_status(msg)) == 120
