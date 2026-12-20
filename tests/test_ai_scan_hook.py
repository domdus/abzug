"""Anschluss der KI-Trennung an den Scanlauf (``_run_scan``).

Der Scanner wird durch eine Attrappe ersetzt, die zwei kleine JPEGs
"scannt". Geprueft wird, wann die Analyse startet und dass der Scanner dann
schon wieder frei ist.
"""

from __future__ import annotations

import threading

import pytest
from PIL import Image


@pytest.fixture
def fake_scan(main_mod, monkeypatch, tmp_path):
    def scan(target_dir, on_page, **_kw):
        for idx in range(2):
            path = target_dir / f"raw-{idx}.jpg"
            img = Image.new("L", (200, 280), 255)
            # etwas "Tinte", damit die Leerpruefung die Seite nicht stilllegt
            for x in range(20, 180):
                for y in range(40, 60):
                    img.putpixel((x, y), 0)
            img.save(path, "JPEG")
            on_page(path)
        return {"pages": 2, "error": None, "aborted": False}

    monkeypatch.setattr(main_mod.scanner, "scan", scan)
    calls: list[dict] = []

    def start(sid, apply=False, restart=False):
        calls.append({
            "sid": sid, "apply": apply, "restart": restart,
            "scanner_busy": main_mod._scan_state["running"],
            "status": main_mod.store.get_session(sid)["status"],
        })
        return True

    monkeypatch.setattr(main_mod, "start_ai_split", start)

    def run():
        sid = main_mod.store.create_session("adf", 300, "Color")
        main_mod._scan_state.update({"running": True, "session": sid, "handle": {}, "stop": None})
        main_mod._run_scan(sid, "adf", 300, "Color", 10, threading.Event(), {})
        return sid

    return run, calls


def test_mode_off_starts_nothing(main_mod, fake_scan):
    run, calls = fake_scan
    threads = threading.active_count()
    sid = run()
    assert calls == []
    assert threading.active_count() <= threads
    sess = main_mod.store.get_session(sid)
    assert sess["status"] == "done"
    assert sess["ai"] is None
    assert len(sess["pages"]) == 2
    assert main_mod._scan_state["running"] is False


@pytest.mark.parametrize("mode", ["semi", "auto"])
def test_hook_starts_after_scanner_is_free(main_mod, fake_scan, mode):
    run, calls = fake_scan
    main_mod.store.set_settings({"ai_split_mode": mode})
    sid = run()
    assert len(calls) == 1
    call = calls[0]
    assert call["sid"] == sid
    assert call["apply"] is True
    assert call["restart"] is True
    # Scanner frei, Vorgang fertig - erst dann beginnt die Analyse.
    assert call["scanner_busy"] is False
    assert call["status"] == "done"


def test_no_hook_on_scan_error(main_mod, fake_scan, monkeypatch):
    run, calls = fake_scan
    main_mod.store.set_settings({"ai_split_mode": "semi"})
    original = main_mod.scanner.scan

    def failing(**kw):
        res = original(**kw)
        return {**res, "error": "Papierstau"}

    monkeypatch.setattr(main_mod.scanner, "scan", failing)
    run()
    assert calls == []


def test_no_hook_when_scanner_raises(main_mod, fake_scan, monkeypatch):
    run, calls = fake_scan
    main_mod.store.set_settings({"ai_split_mode": "auto"})

    def boom(**_kw):
        raise RuntimeError("weg")

    monkeypatch.setattr(main_mod.scanner, "scan", boom)
    run()
    assert calls == []
    assert main_mod._scan_state["running"] is False


def test_restart_when_analysis_running(main_mod, monkeypatch):
    """Neue Seiten waehrend einer Analyse: abbrechen und neu anfangen."""
    gate = threading.Event()
    seen: list[bool] = []

    def worker(sid, stop, apply):
        seen.append(apply)
        if len(seen) == 1:
            gate.wait(5)
        main_mod.store.update_ai_run(sid, state="done")

    monkeypatch.setattr(main_mod, "_ai_analyse", lambda sid, stop, apply: worker(sid, stop, apply))
    sid = main_mod.store.create_session("adf", 300, "Color")
    assert main_mod.start_ai_split(sid, apply=False)
    assert main_mod.start_ai_split(sid, apply=False) is False
    assert main_mod.start_ai_split(sid, apply=True, restart=True) is True
    gate.set()
    for _ in range(200):
        if len(seen) == 2 and not main_mod.ai_running(sid):
            break
        threading.Event().wait(0.02)
    assert seen == [False, True]
