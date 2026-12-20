"""Ergebnis eines Scanlaufs im Vorgang.

Auf CT 106 endete ein Lauf mit 0 Seiten und einem Fehler ("setting of option
--source failed: Invalid argument") so: Vorgang still ausgeblendet
(deleted=1), Status blieb "running" mit "Scanner arbeitet noch". Die
Oberflaeche zeigte "Kein Papier im Einzug" - die echte Ursache nirgends.
"""

from __future__ import annotations

import threading

import pytest

import scanner


def _result(pages=0, error=None, **extra):
    return {"device": "airscan:e0:X", "pages": pages, "returncode": 1 if error else 0,
            "error": error, "empty_feeder": False, "log": "", **extra}


@pytest.fixture
def fake_scan(monkeypatch):
    box: dict = {}

    def run(**kwargs):
        if isinstance(box.get("result"), Exception):
            raise box["result"]
        kwargs["log"]("Versuch 1 von 5 fehlgeschlagen: x – neuer Versuch in 5 s")
        return box["result"]

    monkeypatch.setattr(scanner, "scan", run)
    return box


def _visible(store, sid) -> bool:
    return any(s["id"] == sid for s in store.list_sessions(100))


def test_error_without_pages_stays_visible(main_mod, store, fake_scan):
    err = "Der Scanner kennt die Quelle „ADF Duplex“ nicht (setting of option --source failed (Invalid argument))"
    fake_scan["result"] = _result(error=err, deterministic=True)
    sid = store.create_session("adf-duplex", 300, "Color")
    main_mod._run_scan(sid, "adf-duplex", 300, "Color", 200, threading.Event(), {})
    sess = store.get_session(sid)
    assert sess["status"] == "error"
    assert "Invalid argument" in sess["message"]
    assert _visible(store, sid)
    assert main_mod._scan_state["running"] is False


def test_partial_pages_with_error_names_count(main_mod, store, fake_scan, make_session):
    sid, _ = make_session(2)
    fake_scan["result"] = _result(pages=2, error="sane_read: Error during device I/O")
    main_mod._run_scan(sid, "adf", 300, "Color", 200, None, None, new_session=False)
    sess = store.get_session(sid)
    assert sess["status"] == "error"
    assert sess["message"] == "sane_read: Error during device I/O – 2 Seiten gescannt"


def test_long_error_is_shortened(main_mod, store, fake_scan):
    fake_scan["result"] = _result(error="x" * 1000)
    sid = store.create_session("adf", 300, "Color")
    main_mod._run_scan(sid, "adf", 300, "Color", 200)
    assert len(store.get_session(sid)["message"]) == 300


def test_empty_feeder_new_session_is_hidden_softly(main_mod, store, fake_scan):
    """Urspruengliche Absicht bleibt: leerer Lauf ohne Fehler hinterlaesst nichts."""
    fake_scan["result"] = _result(empty_feeder=True)
    sid = store.create_session("adf", 300, "Color")
    main_mod._run_scan(sid, "adf", 300, "Color", 200)
    sess = store.get_session(sid)
    assert not _visible(store, sid)
    assert sess["status"] == "done"
    assert sess["message"] == "Kein Papier im Einzug"


def test_empty_run_keeps_existing_session(main_mod, store, fake_scan, client):
    """Anhaengen an einen von Hand angelegten (leeren) Vorgang loescht ihn nicht."""
    sid = client.post("/api/sessions", json={}).json()["id"]
    fake_scan["result"] = _result(empty_feeder=True)
    main_mod._run_scan(sid, "adf", 300, "Color", 200, new_session=False)
    assert _visible(store, sid)


def test_abort_keeps_existing_empty_session(main_mod, store, fake_scan, client):
    sid = client.post("/api/sessions", json={}).json()["id"]
    fake_scan["result"] = _result(aborted=True)
    main_mod._run_scan(sid, "adf", 300, "Color", 200, new_session=False)
    assert _visible(store, sid)
    assert store.get_session(sid)["message"] == "Abgebrochen"


def test_runtime_error_message_without_class_name(main_mod, store, fake_scan):
    fake_scan["result"] = RuntimeError("Kein Scanner gefunden (airscan.conf prüfen)")
    sid = store.create_session("adf", 300, "Color")
    main_mod._run_scan(sid, "adf", 300, "Color", 200)
    sess = store.get_session(sid)
    assert (sess["status"], sess["message"]) == ("error", "Kein Scanner gefunden (airscan.conf prüfen)")


def test_start_scan_marks_appended_session(client, main_mod, monkeypatch):
    """Der Endpunkt reicht weiter, ob der Vorgang neu ist."""
    monkeypatch.setattr(scanner, "state", lambda: {"reachable": True, "state": "Idle"})
    seen: list = []
    monkeypatch.setattr(main_mod, "_run_scan", lambda *a, **k: seen.append(k))
    sid = client.post("/api/sessions", json={}).json()["id"]
    client.post("/api/scan", json={"source": "adf", "session_id": sid})
    main_mod._scan_state["running"] = False
    client.post("/api/scan", json={"source": "adf"})
    main_mod._scan_state["running"] = False
    assert seen == [{"new_session": False}, {"new_session": True}]
