"""Eingaben von POST /api/scan: Fehler sind 400 mit klarer Meldung, kein 500.

Geprueft wird vor Geraetesperre und Statusabfrage: eine falsche Eingabe weckt
keinen Drucker und legt keinen Vorgang an.
"""

from __future__ import annotations

import pytest
import scanner


@pytest.fixture
def idle(monkeypatch, main_mod):
    asked: list = []

    def state():
        asked.append(1)
        return {"reachable": True, "state": "Idle"}

    monkeypatch.setattr(scanner, "state", state)
    monkeypatch.setattr(main_mod, "_use_active_device", lambda: None)
    started: list = []
    monkeypatch.setattr(main_mod, "_run_scan", lambda *a, **k: started.append(a))
    yield {"asked": asked, "started": started}
    main_mod._scan_state["running"] = False


@pytest.mark.parametrize("value", ["abc", None, [300], 100, True, 300.5])
def test_bad_resolution_is_400(client, idle, main_mod, value):
    before = len(main_mod.store.list_sessions(100))
    res = client.post("/api/scan", json={"source": "adf", "resolution": value})
    assert res.status_code == 400
    assert res.json()["detail"] == "Auflösung muss 150/200/300/600 sein"
    assert idle["asked"] == [] and idle["started"] == []
    assert len(main_mod.store.list_sessions(100)) == before


@pytest.mark.parametrize("value", ["Lineart", "Farbe", 1])
def test_bad_mode_is_400(client, idle, value):
    res = client.post("/api/scan", json={"source": "adf", "mode": value})
    assert res.status_code == 400
    assert res.json()["detail"] == "Farbmodus muss Color oder Gray sein"
    assert idle["asked"] == []


def test_unknown_source_is_400_without_device(client, idle):
    res = client.post("/api/scan", json={"source": "adf-triplex"})
    assert res.status_code == 400
    assert res.json()["detail"] == "Unbekannte Quelle: adf-triplex"
    assert idle["asked"] == []


def test_valid_input_starts_with_normalised_values(client, idle):
    res = client.post("/api/scan", json={"source": "adf", "resolution": "150", "mode": "gray"})
    assert res.status_code == 200
    assert idle["started"][0][1:4] == ("adf", 150, "Gray")


def test_defaults_start(client, idle):
    assert client.post("/api/scan", json={}).status_code == 200
    assert idle["started"][0][1:4] == ("flatbed", 300, "Color")


def test_known_unsupported_source_rejected_before_status(client, idle, monkeypatch):
    """Bekannte Faehigkeiten (ET-4850: kein Duplex): 400, Drucker wird nicht gefragt."""
    monkeypatch.setattr(scanner, "cached_source_caps",
                        lambda url=None: {"flatbed": "Flatbed", "adf": "ADF"})
    res = client.post("/api/scan", json={"source": "adf-duplex"})
    assert res.status_code == 400
    assert "verfügbar: Flachbett, Einzug" in res.json()["detail"]
    assert idle["asked"] == [] and idle["started"] == []
