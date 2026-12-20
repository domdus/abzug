"""Eingaben von POST /api/scan: Fehler sind 400 mit richtiger Meldung, kein 500."""

from __future__ import annotations

import pytest

import scanner


@pytest.fixture
def idle(monkeypatch, main_mod):
    monkeypatch.setattr(scanner, "state", lambda: {"reachable": True, "state": "Idle"})
    monkeypatch.setattr(main_mod, "_run_scan", lambda *a, **k: None)
    yield
    main_mod._scan_state["running"] = False


@pytest.mark.parametrize("value", ["abc", None, [300], 100])
def test_bad_resolution_is_400(client, idle, value):
    res = client.post("/api/scan", json={"source": "adf", "resolution": value})
    assert res.status_code == 400
    assert res.json()["detail"] == "Auflösung muss 150/200/300/600 sein"


def test_valid_resolution_starts(client, idle):
    assert client.post("/api/scan", json={"source": "adf", "resolution": "150"}).status_code == 200
