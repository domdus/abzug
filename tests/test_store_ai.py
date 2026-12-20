"""Store: Trennvorschlaege, Laufstatus und ihr Veralten."""

from __future__ import annotations

import sqlite3

from store import Store


def _items(ids, boundary_at=None, review_at=None):
    out = []
    for pid in ids[1:]:
        out.append({
            "page_id": pid,
            "boundary": True if pid == boundary_at else (None if pid == review_at else False),
            "confidence": 0.93 if pid == boundary_at else 0.0,
            "reason": "Neuer Briefkopf" if pid == boundary_at else "",
            "source": "llm" if pid == boundary_at else "rule",
            "check": pid == review_at,
            "conflict": False,
            "disable": False,
        })
    return out


def test_save_and_read(store, make_session):
    sid, ids = make_session(4)
    store.start_ai_run(sid, "semi")
    store.save_suggestions(sid, _items(ids, boundary_at=ids[2]))
    store.update_ai_run(sid, state="done", separators=[ids[3]], auto_ok=True)
    sess = store.get_session(sid)
    by_pid = {s["page_id"]: s for s in sess["suggestions"]}
    assert set(by_pid) == set(ids[1:])
    assert by_pid[ids[2]]["boundary"] is True
    assert by_pid[ids[2]]["source"] == "llm"
    assert by_pid[ids[1]]["boundary"] is False
    assert sess["ai"]["state"] == "done"
    assert sess["ai"]["separators"] == [ids[3]]
    assert sess["ai"]["auto_ok"] is True
    assert sess["ai"]["review"] is True
    assert sess["ai"]["pending"] == 1


def test_review_flag_in_list(store, make_session):
    sid, ids = make_session(3)
    other, _ = make_session(2)
    store.start_ai_run(sid, "semi")
    store.save_suggestions(sid, _items(ids, review_at=ids[1]))
    store.update_ai_run(sid, state="done")
    rows = {r["id"]: r for r in store.list_sessions()}
    assert rows[sid]["ai_review"] == 1
    assert rows[sid]["ai_state"] == "done"
    assert rows[other]["ai_review"] == 0
    assert rows[other]["ai_state"] is None
    store.set_suggestion_states(sid, {ids[1]: "rejected"})
    assert {r["id"]: r for r in store.list_sessions()}[sid]["ai_review"] == 0
    assert store.get_ai_run(sid)["review"] is False


def test_running_run_has_no_review(store, make_session):
    sid, ids = make_session(3)
    store.start_ai_run(sid, "semi")
    store.save_suggestions(sid, _items(ids, boundary_at=ids[1]))
    assert store.get_ai_run(sid)["review"] is False


def _states(store, sid):
    return {s["page_id"]: s["state"] for s in store.get_suggestions(sid)}


def test_reorder_makes_pending_stale(store, make_session):
    sid, ids = make_session(3)
    store.start_ai_run(sid, "semi")
    store.save_suggestions(sid, _items(ids, boundary_at=ids[1]))
    store.set_suggestion_states(sid, {ids[2]: "accepted"})
    store.reorder(sid, [ids[2], ids[0], ids[1]])
    states = _states(store, sid)
    assert states[ids[1]] == "stale"
    assert states[ids[2]] == "accepted"  # Entscheidungen bleiben Geschichte
    assert store.get_ai_run(sid)["stale"] is True
    assert store.get_ai_run(sid)["review"] is False


def test_other_changes_make_stale(store, make_session):
    for change in ("rotate", "skew", "delete", "restore", "reorder_pages", "add"):
        sid, ids = make_session(3)
        store.start_ai_run(sid, "semi")
        store.save_suggestions(sid, _items(ids, boundary_at=ids[1]))
        if change == "rotate":
            store.update_page(ids[0], rotation=90)
        elif change == "skew":
            store.update_page(ids[0], skew=1.5)
        elif change == "delete":
            store.delete_page(ids[0])
        elif change == "restore":
            store.restore_pages([ids[0]])
        elif change == "reorder_pages":
            store.reorder_pages(sid, list(reversed(ids)))
        else:
            path = store.session_dir(sid) / "neu.jpg"
            path.write_bytes(b"")
            store.add_page(sid, path)
        assert _states(store, sid)[ids[1]] == "stale", change


def test_blank_and_ocr_do_not_invalidate(store, make_session):
    sid, ids = make_session(3)
    store.start_ai_run(sid, "semi")
    store.save_suggestions(sid, _items(ids, boundary_at=ids[1]))
    store.update_page(ids[0], blank=1)
    store.set_page_ocr(ids[0], "Text")
    store.set_page_disabled(ids[0], True)
    store.set_split(sid, ids[1], True)
    assert _states(store, sid)[ids[1]] == "pending"


def test_other_session_untouched(store, make_session):
    sid, ids = make_session(3)
    other, oids = make_session(3)
    store.save_suggestions(sid, _items(ids, boundary_at=ids[1]))
    store.reorder(other, list(reversed(oids)))
    assert _states(store, sid)[ids[1]] == "pending"


def test_restart_fails_running_runs(store, make_session):
    sid, _ = make_session(2)
    store.start_ai_run(sid, "auto")
    assert store.fail_running_ai_runs("Abgebrochen (Neustart)") == 1
    run = store.get_ai_run(sid)
    assert run["state"] == "error"
    assert run["finished"]


def test_restart_run_resets_counters(store, make_session):
    sid, _ = make_session(2)
    store.start_ai_run(sid, "auto")
    store.update_ai_run(sid, state="done", auto_applied=3, exported=2, stale=True)
    store.start_ai_run(sid, "semi")
    run = store.get_ai_run(sid)
    assert (run["state"], run["auto_applied"], run["exported"], run["stale"]) == ("running", 0, 0, False)
    assert run["mode"] == "semi"


def test_hard_delete_removes_ai_rows(store, make_session):
    sid, ids = make_session(2)
    store.start_ai_run(sid, "semi")
    store.save_suggestions(sid, _items(ids))
    store.delete_sessions([sid])
    assert store.get_ai_run(sid) is None
    assert store.get_suggestions(sid) == []


def test_migration_on_old_database(tmp_path):
    """Eine Datenbank von 1.2.2 (ohne die neuen Tabellen) wird ergaenzt."""
    db = tmp_path / "old.db"
    con = sqlite3.connect(db)
    con.executescript(
        "CREATE TABLE sessions (id TEXT PRIMARY KEY, created REAL NOT NULL, source TEXT NOT NULL,"
        " resolution INTEGER NOT NULL, mode TEXT NOT NULL, device TEXT, status TEXT NOT NULL,"
        " message TEXT);"
        "CREATE TABLE pages (id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL,"
        " position INTEGER NOT NULL, file TEXT NOT NULL, rotation INTEGER NOT NULL DEFAULT 0,"
        " deleted INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL);"
        "INSERT INTO sessions VALUES ('abc', 1, 'adf', 300, 'Color', NULL, 'done', NULL);"
    )
    con.commit()
    con.close()
    st = Store(db, tmp_path / "sessions")
    sess = st.get_session("abc")
    assert sess["suggestions"] == []
    assert sess["ai"] is None
    assert st.list_sessions()[0]["ai_review"] == 0
