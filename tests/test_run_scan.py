"""Ergebnis eines Scanlaufs im Vorgang und in der Endmeldung.

Ein Lauf mit 0 Seiten und einem Fehler ("setting of option --source failed:
Invalid argument") wurde still ausgeblendet; die Oberflaeche meldete immer
"Kein Papier im Einzug" - die echte Ursache stand nirgends.
"""

from __future__ import annotations

import threading

import live
import pytest
import scanner


def _result(pages=0, error=None, **extra):
    return {"device": "airscan:e0:X", "pages": pages, "returncode": 1 if error else 0,
            "error": error, "empty_feeder": False, "log": "", **extra}


@pytest.fixture
def fake_scan(main_mod, monkeypatch):
    box: dict = {"toasts": [], "finished": []}

    def run(**kwargs):
        if isinstance(box.get("result"), Exception):
            raise box["result"]
        kwargs["log"]("Versuch 1 von 5 fehlgeschlagen: x – neuer Versuch in 5 s")
        return box["result"]

    monkeypatch.setattr(scanner, "scan", run)
    monkeypatch.setattr(main_mod, "_use_active_device", lambda: None)
    monkeypatch.setattr(main_mod, "_device_arg", lambda: "airscan:e0:X")
    monkeypatch.setattr(live, "toast", lambda kind, text, *a, **k: box["toasts"].append((kind, text)))
    monkeypatch.setattr(live, "scan_finished", lambda kind="idle": box["finished"].append(kind))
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
    # Endmeldung: der echte Fehler, nicht "Kein Papier im Einzug".
    assert fake_scan["toasts"][-1] == ("error", sess["message"])
    assert fake_scan["finished"] == ["error"]


def test_zero_pages_without_text_names_exit_code(main_mod, store, fake_scan):
    """Kein Fehlertext, aber auch kein leerer Einzug: nicht "Kein Papier" raten."""
    fake_scan["result"] = _result(returncode=9)
    sid = store.create_session("adf", 300, "Color")
    main_mod._run_scan(sid, "adf", 300, "Color", 200)
    sess = store.get_session(sid)
    assert (sess["status"], sess["message"]) == ("error", "Keine Seite erhalten (scanimage Exit 9)")
    assert all("Kein Papier" not in text for _, text in fake_scan["toasts"])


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
    """Echter leerer Einzug: weiterhin "Kein Papier im Einzug", nichts bleibt liegen."""
    fake_scan["result"] = _result(empty_feeder=True, returncode=7)
    sid = store.create_session("adf", 300, "Color")
    main_mod._run_scan(sid, "adf", 300, "Color", 200)
    sess = store.get_session(sid)
    assert not _visible(store, sid)
    assert (sess["status"], sess["message"]) == ("done", "Kein Papier im Einzug")
    assert fake_scan["toasts"][-1] == ("info", "Kein Papier im Einzug")
    assert fake_scan["finished"] == ["idle"]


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
    monkeypatch.setattr(main_mod, "_use_active_device", lambda: None)
    seen: list = []
    monkeypatch.setattr(main_mod, "_run_scan", lambda *a, **k: seen.append(k))
    sid = client.post("/api/sessions", json={}).json()["id"]
    client.post("/api/scan", json={"source": "adf", "session_id": sid})
    main_mod._scan_state["running"] = False
    client.post("/api/scan", json={"source": "adf"})
    main_mod._scan_state["running"] = False
    assert seen == [{"new_session": False}, {"new_session": True}]
