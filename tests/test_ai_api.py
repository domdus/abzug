"""KI-Trennung ueber die HTTP-Schnittstelle - ohne Netz, ohne Tesseract.

Ollama wird durch einen Transport ersetzt, der wie ``/api/tags`` und
``/api/chat`` antwortet; die Texterkennung durch eine Tabelle Datei -> Text.
Ein neues Dokument erkennt der Fake am Wort ``BRIEFKOPF`` auf der aktuellen
Seite.
"""

from __future__ import annotations

import json
import threading
import time

import pytest
import splitai
from PIL import Image

A1 = "BRIEFKOPF Stadtwerke Musterstadt\nJahresabrechnung Strom 2023\nSehr geehrter Herr"
A2 = "Fortsetzung der Abrechnung\nZaehlerstand alt und neu\nMit freundlichen Gruessen"
B1 = "BRIEFKOPF Finanzamt Musterstadt\nBescheid ueber Einkommensteuer"
C1 = "BRIEFKOPF Krankenkasse\nBeitragsrechnung Januar"


class FakeOllama:
    """Transport mit der Signatur von ``splitai.urllib_transport``."""

    def __init__(self, confidence=0.95, models=("qwen2.5:14b",), down=False, gate=None):
        self.confidence = confidence
        self.models = list(models)
        self.down = down
        self.gate = gate
        self.chats = 0
        self.tags = 0

    def __call__(self, method, url, body, timeout):
        if self.down:
            raise splitai.OllamaError("URLError: Connection refused")
        if url.endswith("/api/tags"):
            self.tags += 1
            return json.dumps({"models": [{"name": m} for m in self.models]}).encode()
        assert url.endswith("/api/chat")
        self.chats += 1
        if self.gate is not None:
            self.gate.wait(5)
        user = json.loads(body)["messages"][1]["content"]
        current = user.split("<<<AKTUELL", 1)[1]
        answer = {"boundary": "BRIEFKOPF" in current, "confidence": self.confidence, "reason": "Test"}
        return json.dumps({"message": {"content": json.dumps(answer)}}).encode()


@pytest.fixture
def ai(main_mod, monkeypatch):
    """KI-Umgebung: Fake-Ollama, Fake-OCR, Export-Attrappe."""
    texts: dict[str, str | None] = {}
    fake = FakeOllama()
    uploads: list[tuple[str, str]] = []

    def page_text(_store, page, _lang):
        return texts.get(page["file"], "")

    def upload(target, path, name):
        assert path.exists()
        uploads.append((target, name))
        return "accepted", f"Dokument {len(uploads)}"

    monkeypatch.setattr(main_mod, "ai_transport", fake)
    monkeypatch.setattr(main_mod, "ai_page_text", page_text)
    monkeypatch.setattr(main_mod.exporters, "targets", lambda: {"papra": {"label": "Papra", "url": "http://papra"}})
    monkeypatch.setattr(main_mod.exporters, "upload", upload)

    class Env:
        pass

    env = Env()
    env.texts, env.fake, env.uploads, env.main = texts, fake, uploads, main_mod

    def mode(value, **extra):
        main_mod.store.set_settings({"ai_split_mode": value, **extra})

    def session(contents, source="adf"):
        st = main_mod.store
        sid = st.create_session(source, 300, "Color")
        ids = []
        for idx, text in enumerate(contents):
            path = st.session_dir(sid) / f"p-{idx:03d}.jpg"
            Image.new("L", (40, 56), 255).save(path, "JPEG")
            pid = st.add_page(sid, path, blank=text is None)
            texts[path.name] = text or ""
            ids.append(pid)
        st.set_session(sid, "done", f"{len(ids)} Seiten")
        return sid, ids

    def wait(sid, timeout=10.0):
        end = time.time() + timeout
        while time.time() < end:
            if not main_mod.ai_running(sid):
                run = main_mod.store.get_ai_run(sid)
                if run and run["state"] != "running":
                    return run
            time.sleep(0.02)
        raise AssertionError("Analyse endet nicht")

    env.mode, env.session, env.wait = mode, session, wait
    return env


def _undo_latest(client):
    item = client.get("/api/history").json()["items"][0]
    return item, client.post(f"/api/history/{item['id']}/undo", json={})


def _by_pid(sess):
    return {s["page_id"]: s for s in sess["suggestions"]}


# --------------------------------------------------------------------------
# Modi
# --------------------------------------------------------------------------
def test_semi_only_stores_suggestions(client, ai):
    ai.mode("semi")
    sid, ids = ai.session([A1, A2, B1, C1])
    res = client.post(f"/api/sessions/{sid}/ai-split")
    assert res.status_code == 200, res.text
    run = ai.wait(sid)
    assert run["state"] == "done"
    sess = client.get(f"/api/sessions/{sid}").json()
    assert sess["splits"] == []
    sugg = _by_pid(sess)
    assert sugg[ids[2]]["boundary"] is True and sugg[ids[2]]["source"] == "llm"
    assert sugg[ids[3]]["boundary"] is True
    assert sugg[ids[1]]["boundary"] is False
    assert all(s["state"] == "pending" for s in sess["suggestions"])
    assert sess["ai"]["review"] is True
    assert sess["ai"]["auto_applied"] == 0
    assert ai.uploads == []
    listed = {s["id"]: s for s in client.get("/api/sessions").json()["sessions"]}
    assert listed[sid]["ai_review"] == 2


def test_manual_run_never_applies_even_in_auto(client, ai):
    ai.mode("auto")
    sid, _ = ai.session([A1, B1])
    client.post(f"/api/sessions/{sid}/ai-split")
    ai.wait(sid)
    assert client.get(f"/api/sessions/{sid}").json()["splits"] == []
    assert ai.uploads == []


def test_auto_ok_sets_splits_and_exports_once_per_document(client, ai):
    ai.mode("auto")
    sid, ids = ai.session([A1, A2, B1, C1])
    assert ai.main.start_ai_split(sid, apply=True)
    run = ai.wait(sid)
    assert run["state"] == "done"
    assert run["auto_ok"] is True
    assert run["auto_applied"] == 2
    assert run["exported"] == 3
    assert run["review"] is False
    sess = client.get(f"/api/sessions/{sid}").json()
    assert sorted(sess["splits"]) == sorted([ids[2], ids[3]])
    assert len(ai.uploads) == 3
    assert [t for t, _ in ai.uploads] == ["papra"] * 3
    assert len({name for _, name in ai.uploads}) == 3
    assert all(p["exported"] for p in sess["pages"])
    # Ein zweiter Lauf schickt nichts doppelt.
    ai.main.start_ai_split(sid, apply=True)
    ai.wait(sid)
    assert len(ai.uploads) == 3


def test_auto_without_auto_export(client, ai):
    ai.mode("auto", ai_auto_export="0")
    sid, ids = ai.session([A1, B1])
    ai.main.start_ai_split(sid, apply=True)
    run = ai.wait(sid)
    assert run["auto_applied"] == 1
    assert ai.uploads == []
    assert client.get(f"/api/sessions/{sid}").json()["splits"] == [ids[1]]


def test_auto_without_target_gives_hint(client, ai, monkeypatch):
    monkeypatch.setattr(ai.main.exporters, "targets", dict)
    ai.mode("auto")
    sid, _ = ai.session([A1, B1])
    ai.main.start_ai_split(sid, apply=True)
    run = ai.wait(sid)
    assert run["auto_applied"] == 1
    assert "Kein Archiv" in run["hint"]
    assert ai.uploads == []


def test_auto_unsure_needs_review(client, ai):
    ai.fake.confidence = 0.6
    ai.mode("auto")
    sid, _ = ai.session([A1, A2, B1])
    ai.main.start_ai_split(sid, apply=True)
    run = ai.wait(sid)
    assert run["auto_ok"] is False
    assert run["review"] is True
    assert run["auto_applied"] == 0
    assert ai.uploads == []
    assert client.get(f"/api/sessions/{sid}").json()["splits"] == []


def test_threshold_read_fresh(client, ai):
    """0.6 ist unsicher bei 0.9, aber sicher bei 0.5 - ohne Neustart."""
    ai.fake.confidence = 0.6
    ai.mode("auto", ai_threshold="0.5")
    sid, _ = ai.session([A1, B1])
    ai.main.start_ai_split(sid, apply=True)
    assert ai.wait(sid)["auto_applied"] == 1


def test_ollama_down_rules_only(client, ai):
    ai.fake.down = True
    ai.mode("auto")
    sid, ids = ai.session([A1, None, A2, B1], source="adf")
    ai.main.start_ai_split(sid, apply=True)
    run = ai.wait(sid)
    assert run["state"] == "done"
    assert "KI nicht erreichbar" in (run["hint"] or "")
    assert run["auto_ok"] is False
    assert ai.uploads == []
    sugg = _by_pid(client.get(f"/api/sessions/{sid}").json())
    # Regel: leere Seite im Einzelblatt-Einzug = Trennblatt, danach neue Grenze.
    assert sugg[ids[2]]["boundary"] is True and sugg[ids[2]]["source"] == "rule"
    assert sugg[ids[3]]["needs_review"] is True
    assert ai.fake.chats == 0


def test_mode_off_rejects_manual_run(client, ai):
    sid, _ = ai.session([A1, B1])
    res = client.post(f"/api/sessions/{sid}/ai-split")
    assert res.status_code == 409
    assert client.get(f"/api/sessions/{sid}").json()["ai"] is None


def test_missing_ocr_gives_hint(client, ai):
    ai.mode("semi")
    sid, _ = ai.session([A1, B1])
    ai.main.ai_page_text = lambda *_a: None
    client.post(f"/api/sessions/{sid}/ai-split")
    run = ai.wait(sid)
    assert "Texterkennung" in run["hint"]


def test_second_start_while_running_is_409(client, ai):
    gate = threading.Event()
    ai.fake.gate = gate
    ai.mode("semi")
    sid, _ = ai.session([A1, B1, C1])
    assert client.post(f"/api/sessions/{sid}/ai-split").status_code == 200
    assert client.post(f"/api/sessions/{sid}/ai-split").status_code == 409
    gate.set()
    ai.wait(sid)


def test_cancel(client, ai):
    gate = threading.Event()
    ai.fake.gate = gate
    ai.mode("semi")
    sid, _ = ai.session([A1, A2, B1, C1])
    client.post(f"/api/sessions/{sid}/ai-split")
    end = time.time() + 5
    while ai.fake.chats == 0 and time.time() < end:
        time.sleep(0.01)
    res = client.post(f"/api/sessions/{sid}/ai-split/cancel")
    assert res.json()["cancelled"] is True
    gate.set()
    run = ai.wait(sid)
    assert run["state"] == "cancelled"
    assert ai.fake.chats == 1
    assert client.post(f"/api/sessions/{sid}/ai-split/cancel").json()["cancelled"] is False


# --------------------------------------------------------------------------
# Entscheiden und Rueckgaengig
# --------------------------------------------------------------------------
def _semi(client, ai, contents, **kw):
    ai.mode("semi")
    sid, ids = ai.session(contents, **kw)
    client.post(f"/api/sessions/{sid}/ai-split")
    ai.wait(sid)
    return sid, ids


def test_accept_and_undo(client, ai):
    sid, ids = _semi(client, ai, [A1, A2, B1])
    res = client.post(f"/api/sessions/{sid}/suggestions/{ids[2]}", json={"action": "accept"})
    assert res.status_code == 200, res.text
    assert res.json()["splits"] == [ids[2]]
    assert _by_pid(res.json())[ids[2]]["state"] == "accepted"
    assert res.json()["ai"]["review"] is False
    item, res = _undo_latest(client)
    assert item["kind"] == "ai_accept"
    assert res.status_code == 200
    sess = client.get(f"/api/sessions/{sid}").json()
    assert sess["splits"] == []
    assert _by_pid(sess)[ids[2]]["state"] == "pending"


def test_reject_and_undo(client, ai):
    sid, ids = _semi(client, ai, [A1, B1])
    res = client.post(f"/api/sessions/{sid}/suggestions/{ids[1]}", json={"action": "reject"})
    assert _by_pid(res.json())[ids[1]]["state"] == "rejected"
    assert res.json()["splits"] == []
    item, _ = _undo_latest(client)
    assert item["kind"] == "ai_reject"
    assert _by_pid(client.get(f"/api/sessions/{sid}").json())[ids[1]]["state"] == "pending"


def test_move_and_undo(client, ai):
    sid, ids = _semi(client, ai, [A1, A2, B1, C1])
    res = client.post(f"/api/sessions/{sid}/suggestions/{ids[2]}", json={"action": "move", "delta": -1})
    assert res.status_code == 200, res.text
    assert res.json()["splits"] == [ids[1]]
    sugg = _by_pid(res.json())
    assert sugg[ids[2]]["state"] == "rejected"
    assert sugg[ids[1]]["state"] == "accepted"
    item, res = _undo_latest(client)
    assert item["kind"] == "ai_move"
    sess = client.get(f"/api/sessions/{sid}").json()
    assert sess["splits"] == []
    assert _by_pid(sess)[ids[2]]["state"] == "pending"
    assert _by_pid(sess)[ids[1]]["state"] == "pending"


def test_move_accepted_split_removes_old_one(client, ai):
    sid, ids = _semi(client, ai, [A1, A2, B1, C1])
    client.post(f"/api/sessions/{sid}/suggestions/{ids[2]}", json={"action": "accept"})
    res = client.post(f"/api/sessions/{sid}/suggestions/{ids[2]}", json={"action": "move", "delta": 1})
    assert sorted(res.json()["splits"]) == [ids[3]]
    _undo_latest(client)
    assert client.get(f"/api/sessions/{sid}").json()["splits"] == [ids[2]]


def test_move_later_and_bounds(client, ai):
    sid, ids = _semi(client, ai, [A1, B1, A2])
    res = client.post(f"/api/sessions/{sid}/suggestions/{ids[1]}", json={"action": "move", "delta": 1})
    assert res.json()["splits"] == [ids[2]]
    _undo_latest(client)
    # Vor die erste Seite geht nicht, hinter die letzte auch nicht.
    assert client.post(f"/api/sessions/{sid}/suggestions/{ids[1]}",
                       json={"action": "move", "delta": -1}).status_code == 400
    assert client.post(f"/api/sessions/{sid}/suggestions/{ids[2]}",
                       json={"action": "move", "delta": 1}).status_code == 400
    assert client.post(f"/api/sessions/{sid}/suggestions/{ids[1]}",
                       json={"action": "move", "delta": 2}).status_code == 400


def test_bad_action_and_unknown_page(client, ai):
    sid, ids = _semi(client, ai, [A1, B1])
    assert client.post(f"/api/sessions/{sid}/suggestions/{ids[1]}", json={"action": "x"}).status_code == 400
    assert client.post(f"/api/sessions/{sid}/suggestions/{ids[0]}", json={"action": "accept"}).status_code == 404
    assert client.post("/api/sessions/nope/suggestions/1", json={"action": "accept"}).status_code == 404


def test_accept_all_only_certain_with_separator_and_undo(client, ai):
    ai.fake.confidence = 0.95
    # A1 | leer (Trennblatt) | A2 (Regel: neue Grenze) | B1 (Modell sicher)
    sid, ids = _semi(client, ai, [A1, None, A2, B1])
    client.post(f"/api/sessions/{sid}/order", json={"page_ids": ids})  # unveraendert: kein Veralten
    ai.main.store.set_page_disabled(ids[1], False)  # sonst schon von der Leerpruefung stillgelegt
    # Unsicheren Vorschlag kuenstlich einfuegen: B1 unter die Schwelle druecken.
    with ai.main.store._conn() as con:
        con.execute("UPDATE split_suggestions SET confidence=0.5 WHERE page_id=?", (ids[3],))
    res = client.post(f"/api/sessions/{sid}/suggestions/accept-all")
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["splits"] == [ids[2]]
    assert data["disabled"] == [ids[1]]
    pages = {p["id"]: p for p in data["pages"]}
    assert pages[ids[1]]["disabled"] == 1
    assert _by_pid(data)[ids[3]]["state"] == "pending"
    assert data["ai"]["review"] is True
    item, res = _undo_latest(client)
    assert item["kind"] == "ai_accept"
    sess = client.get(f"/api/sessions/{sid}").json()
    assert sess["splits"] == []
    assert {p["id"]: p for p in sess["pages"]}[ids[1]]["disabled"] == 0


def test_already_disabled_separator_stays_disabled_after_undo(client, ai):
    """Die Leerpruefung hatte das Trennblatt schon stillgelegt: Undo laesst es so."""
    sid, ids = _semi(client, ai, [A1, None, A2])
    res = client.post(f"/api/sessions/{sid}/suggestions/accept-all")
    assert res.json()["disabled"] == []
    _undo_latest(client)
    pages = {p["id"]: p for p in client.get(f"/api/sessions/{sid}").json()["pages"]}
    assert pages[ids[1]]["disabled"] == 1


def test_accept_disables_separator_and_undo_restores(client, ai):
    sid, ids = _semi(client, ai, [A1, None, A2])
    ai.main.store.set_page_disabled(ids[1], False)  # Leerpruefung hatte sie stillgelegt
    res = client.post(f"/api/sessions/{sid}/suggestions/{ids[2]}", json={"action": "accept"})
    pages = {p["id"]: p for p in res.json()["pages"]}
    assert pages[ids[1]]["disabled"] == 1
    _undo_latest(client)
    pages = {p["id"]: p for p in client.get(f"/api/sessions/{sid}").json()["pages"]}
    assert pages[ids[1]]["disabled"] == 0


def test_reorder_invalidates(client, ai):
    sid, ids = _semi(client, ai, [A1, A2, B1])
    res = client.post(f"/api/sessions/{sid}/order", json={"page_ids": [ids[2], ids[0], ids[1]]})
    assert res.status_code == 200
    sess = client.get(f"/api/sessions/{sid}").json()
    assert {s["state"] for s in sess["suggestions"]} == {"stale"}
    assert sess["ai"]["stale"] is True
    assert sess["ai"]["review"] is False
    assert client.post(f"/api/sessions/{sid}/suggestions/{ids[2]}",
                       json={"action": "accept"}).status_code == 409
    assert client.post(f"/api/sessions/{sid}/suggestions/accept-all").status_code == 409
    # Neu berechnen geht.
    client.post(f"/api/sessions/{sid}/ai-split")
    run = ai.wait(sid)
    assert run["stale"] is False


@pytest.mark.parametrize("change", ["sort", "rotate", "delete", "merge"])
def test_other_edits_invalidate(client, ai, change):
    sid, ids = _semi(client, ai, [A1, A2, B1, C1])
    if change == "sort":
        client.post(f"/api/sessions/{sid}/sort", json={})
    elif change == "rotate":
        client.post(f"/api/pages/{ids[0]}/rotate", json={"delta": 90})
    elif change == "delete":
        client.delete(f"/api/pages/{ids[0]}")
    else:
        client.post("/api/pages/merge", json={"ids": [ids[0], ids[2]]})
    states = {s["state"] for s in client.get(f"/api/sessions/{sid}").json()["suggestions"]}
    assert states == {"stale"}, change


def test_undo_reorder_also_invalidates(client, ai):
    sid, ids = _semi(client, ai, [A1, A2, B1])
    client.post(f"/api/sessions/{sid}/order", json={"page_ids": [ids[1], ids[0], ids[2]]})
    client.post(f"/api/sessions/{sid}/ai-split")
    ai.wait(sid)
    _undo_latest(client)
    states = {s["state"] for s in client.get(f"/api/sessions/{sid}").json()["suggestions"]}
    assert states == {"stale"}


def test_change_during_run_marks_stale(client, ai):
    gate = threading.Event()
    ai.fake.gate = gate
    ai.mode("auto")
    sid, ids = ai.session([A1, A2, B1])
    ai.main.start_ai_split(sid, apply=True)
    end = time.time() + 5
    while ai.fake.chats == 0 and time.time() < end:
        time.sleep(0.01)
    ai.main.store.reorder(sid, [ids[1], ids[0], ids[2]])
    gate.set()
    run = ai.wait(sid)
    assert run["stale"] is True
    assert run["auto_applied"] == 0
    assert ai.uploads == []


def test_existing_split_counts_as_accepted(client, ai):
    ai.mode("semi")
    sid, ids = ai.session([A1, B1])
    ai.main.store.set_split(sid, ids[1], True)
    client.post(f"/api/sessions/{sid}/ai-split")
    ai.wait(sid)
    sess = client.get(f"/api/sessions/{sid}").json()
    assert _by_pid(sess)[ids[1]]["state"] == "accepted"
    assert sess["ai"]["review"] is False


# --------------------------------------------------------------------------
# Verbindungstest
# --------------------------------------------------------------------------
def test_ai_test_ok_and_missing_model(client, ai):
    res = client.post("/api/ai/test", json={})
    assert res.json()["ok"] is True
    res = client.post("/api/ai/test", json={"ai_model": "llama3:70b"})
    assert res.json()["ok"] is False
    assert "Modell fehlt" in res.json()["info"]
    res = client.post("/api/ai/test", json={"ai_vision_model": "qwen2.5vl:7b"})
    assert res.json()["ok"] is False
    assert client.post("/api/ai/test", json={"ai_url": "kein-url"}).status_code == 400
    # Formularwerte gelten nur fuer den Test, gespeichert wird nichts.
    assert client.get("/api/settings").json()["ai_model"] == "qwen2.5:14b"


def test_ai_test_unreachable(client, ai):
    ai.fake.down = True
    res = client.post("/api/ai/test")
    assert res.json()["ok"] is False
    assert "Connection refused" in res.json()["info"]


def test_missing_vision_model_falls_back_to_text(client, ai):
    ai.mode("semi", ai_vision_model="qwen2.5vl:7b")
    sid, ids = ai.session([A1, B1])
    client.post(f"/api/sessions/{sid}/ai-split")
    run = ai.wait(sid)
    assert "Bildmodell" in run["hint"]
    assert _by_pid(client.get(f"/api/sessions/{sid}").json())[ids[1]]["boundary"] is True


# --------------------------------------------------------------------------
# Export-Knopf nach dem Umbau
# --------------------------------------------------------------------------
def test_export_pages_unchanged(client, ai):
    sid, ids = ai.session([A1, A2, B1])
    ai.main.store.set_split(sid, ids[2], True)
    res = client.post("/api/export/pages", json={"target": "papra", "page_ids": ids, "name": "Post"})
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["status"] == "accepted"
    assert data["documents"] == 2
    assert "accepted" not in {k for k in data if k != "status"}
    assert [name for _, name in ai.uploads] == ["Post 1", "Post 2"]


def test_accept_twice_adds_no_empty_history(client, ai):
    sid, ids = _semi(client, ai, [A1, B1])
    client.post(f"/api/sessions/{sid}/suggestions/{ids[1]}", json={"action": "accept"})
    before = len(client.get("/api/history").json()["items"])
    res = client.post(f"/api/sessions/{sid}/suggestions/{ids[1]}", json={"action": "accept"})
    assert res.status_code == 200
    assert len(client.get("/api/history").json()["items"]) == before
