"""SQLite state for sessions, pages, documents and export attempts."""

from __future__ import annotations

import json
import shutil
import sqlite3
import threading
import time
import uuid
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id          TEXT PRIMARY KEY,
    created     REAL NOT NULL,
    source      TEXT NOT NULL,
    resolution  INTEGER NOT NULL,
    mode        TEXT NOT NULL,
    device      TEXT,
    status      TEXT NOT NULL,
    message     TEXT
);
CREATE TABLE IF NOT EXISTS pages (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    position    INTEGER NOT NULL,
    file        TEXT NOT NULL,
    rotation    INTEGER NOT NULL DEFAULT 0,
    deleted     INTEGER NOT NULL DEFAULT 0,
    exported    INTEGER NOT NULL DEFAULT 0,
    exported_at REAL,
    blank       INTEGER NOT NULL DEFAULT 0,
    disabled    INTEGER NOT NULL DEFAULT 0,
    skew        REAL NOT NULL DEFAULT 0,
    ocr_text    TEXT,
    ocr_done    INTEGER NOT NULL DEFAULT 0,
    created     REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS documents (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    page_ids    TEXT NOT NULL,
    created     REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS history (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    ts       REAL NOT NULL,
    kind     TEXT NOT NULL,
    label    TEXT NOT NULL,
    payload  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS splits (
    session_id  TEXT NOT NULL,
    page_id     INTEGER NOT NULL,
    PRIMARY KEY (session_id, page_id)
);
CREATE TABLE IF NOT EXISTS settings (
    key         TEXT PRIMARY KEY,
    value       TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS split_suggestions (
    session_id   TEXT NOT NULL,
    page_id      INTEGER NOT NULL,
    boundary     INTEGER,
    confidence   REAL NOT NULL DEFAULT 0,
    reason       TEXT,
    source       TEXT NOT NULL,
    needs_review INTEGER NOT NULL DEFAULT 0,
    conflict     INTEGER NOT NULL DEFAULT 0,
    separator    INTEGER NOT NULL DEFAULT 0,
    state        TEXT NOT NULL DEFAULT 'pending',
    created      REAL NOT NULL,
    PRIMARY KEY (session_id, page_id)
);
CREATE TABLE IF NOT EXISTS ai_runs (
    session_id   TEXT PRIMARY KEY,
    state        TEXT NOT NULL,
    phase        TEXT,
    progress     INTEGER NOT NULL DEFAULT 0,
    total        INTEGER NOT NULL DEFAULT 0,
    message      TEXT,
    hint         TEXT,
    mode         TEXT,
    auto_ok      INTEGER NOT NULL DEFAULT 0,
    auto_applied INTEGER NOT NULL DEFAULT 0,
    exported     INTEGER NOT NULL DEFAULT 0,
    llm_calls    INTEGER NOT NULL DEFAULT 0,
    separators   TEXT NOT NULL DEFAULT '[]',
    stale        INTEGER NOT NULL DEFAULT 0,
    started      REAL NOT NULL,
    finished     REAL
);
CREATE TABLE IF NOT EXISTS exports (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id  INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    target       TEXT NOT NULL,
    status       TEXT NOT NULL,
    message      TEXT,
    created      REAL NOT NULL
);
"""


# Ein Vorschlag braucht eine Entscheidung, wenn er offen ist und entweder
# eine Grenze vorschlaegt oder ausdruecklich geprueft werden muss. "Gehoert
# zusammen" mit hoher Sicherheit ist dagegen nichts, worum man sich kuemmern
# muesste.
REVIEW_SQL = "state='pending' AND (boundary=1 OR needs_review=1 OR conflict=1)"


def _stale(con: sqlite3.Connection, sid: str) -> None:
    """Reihenfolge oder Inhalt hat sich geaendert: offene Vorschlaege veralten."""
    cur = con.execute(
        "UPDATE split_suggestions SET state='stale' WHERE session_id=? AND state='pending'",
        (sid,),
    )
    if cur.rowcount:
        con.execute("UPDATE ai_runs SET stale=1 WHERE session_id=?", (sid,))


def _stale_page(con: sqlite3.Connection, pid: int) -> None:
    row = con.execute("SELECT session_id FROM pages WHERE id=?", (pid,)).fetchone()
    if row:
        _stale(con, row[0])


def _suggestion_row(row: sqlite3.Row) -> dict:
    item = dict(row)
    item["boundary"] = None if item["boundary"] is None else bool(item["boundary"])
    for key in ("needs_review", "conflict", "separator"):
        item[key] = bool(item[key])
    return item


def _run_row(row: sqlite3.Row | None, suggestions: list[dict]) -> dict | None:
    """Laufstatus samt abgeleitetem Pruefbedarf.

    ``review`` wird nicht gespeichert, sondern aus den offenen Vorschlaegen
    abgeleitet: sobald der letzte bestaetigt oder verworfen ist, verschwindet
    der Hinweis von selbst.
    """
    if not row:
        return None
    run = dict(row)
    run["separators"] = json.loads(run.get("separators") or "[]")
    for key in ("auto_ok", "stale"):
        run[key] = bool(run[key])
    pending = [
        s for s in suggestions
        if s["state"] == "pending" and (s["boundary"] or s["needs_review"] or s["conflict"])
    ]
    run["pending"] = len(pending)
    run["review"] = run["state"] != "running" and bool(pending)
    return run


class Store:
    def __init__(self, db_path: Path, data_dir: Path):
        self.db_path = db_path
        self.data_dir = data_dir
        db_path.parent.mkdir(parents=True, exist_ok=True)
        data_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        with self._conn() as con:
            con.executescript(SCHEMA)
            cols = {r["name"] for r in con.execute("PRAGMA table_info(pages)")}
            if "exported" not in cols:
                con.execute("ALTER TABLE pages ADD COLUMN exported INTEGER NOT NULL DEFAULT 0")
            if "exported_at" not in cols:
                con.execute("ALTER TABLE pages ADD COLUMN exported_at REAL")
            if "blank" not in cols:
                con.execute("ALTER TABLE pages ADD COLUMN blank INTEGER NOT NULL DEFAULT 0")
            if "disabled" not in cols:
                con.execute("ALTER TABLE pages ADD COLUMN disabled INTEGER NOT NULL DEFAULT 0")
            if "skew" not in cols:
                con.execute("ALTER TABLE pages ADD COLUMN skew REAL NOT NULL DEFAULT 0")
            # Volltext fuer die KI-Trennung. ocr_done unterscheidet "noch nicht
            # gelesen" von "gelesen, aber leer" - sonst liefe Tesseract fuer jede
            # leere Rueckseite bei jedem Vorschlag erneut.
            if "ocr_text" not in cols:
                con.execute("ALTER TABLE pages ADD COLUMN ocr_text TEXT")
            if "ocr_done" not in cols:
                con.execute("ALTER TABLE pages ADD COLUMN ocr_done INTEGER NOT NULL DEFAULT 0")
            scols = {r["name"] for r in con.execute("PRAGMA table_info(sessions)")}
            if "deleted" not in scols:
                con.execute("ALTER TABLE sessions ADD COLUMN deleted INTEGER NOT NULL DEFAULT 0")
            # split_suggestions und ai_runs sind neu (KI-Trennung) und entstehen
            # ueber CREATE TABLE IF NOT EXISTS; spaetere Spalten hier nachziehen.

    def _conn(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.db_path, timeout=15)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA foreign_keys=ON")
        return con

    # -- sessions ---------------------------------------------------------
    def create_session(self, source: str, resolution: int, mode: str) -> str:
        sid = uuid.uuid4().hex[:12]
        with self._lock, self._conn() as con:
            con.execute(
                "INSERT INTO sessions (id, created, source, resolution, mode, status, message)"
                " VALUES (?,?,?,?,?,?,?)",
                (sid, time.time(), source, resolution, mode, "running", None),
            )
        (self.data_dir / sid).mkdir(parents=True, exist_ok=True)
        return sid

    def session_dir(self, sid: str) -> Path:
        return self.data_dir / sid

    def set_session(self, sid: str, status: str, message: str | None = None) -> None:
        with self._lock, self._conn() as con:
            con.execute(
                "UPDATE sessions SET status=?, message=? WHERE id=?",
                (status, message, sid),
            )

    def get_session(self, sid: str) -> dict | None:
        with self._conn() as con:
            row = con.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
            if not row:
                return None
            sess = dict(row)
            sess["pages"] = [
                dict(p)
                for p in con.execute(
                    "SELECT * FROM pages WHERE session_id=? AND deleted=0"
                    " ORDER BY position",
                    (sid,),
                )
            ]
            sess["splits"] = [
                r["page_id"] for r in con.execute(
                    "SELECT page_id FROM splits WHERE session_id=? ORDER BY page_id", (sid,)
                )
            ]
            docs = []
            for d in con.execute(
                "SELECT * FROM documents WHERE session_id=? ORDER BY id", (sid,)
            ):
                item = dict(d)
                item["page_ids"] = json.loads(item["page_ids"])
                item["exports"] = [
                    dict(e)
                    for e in con.execute(
                        "SELECT * FROM exports WHERE document_id=? ORDER BY id",
                        (d["id"],),
                    )
                ]
                docs.append(item)
            sess["documents"] = docs
            sess["suggestions"] = [
                _suggestion_row(r) for r in con.execute(
                    "SELECT * FROM split_suggestions WHERE session_id=?", (sid,)
                )
            ]
            sess["ai"] = _run_row(
                con.execute("SELECT * FROM ai_runs WHERE session_id=?", (sid,)).fetchone(),
                sess["suggestions"],
            )
            return sess

    def delete_sessions(self, ids: list[str]) -> int:
        """Sitzungen samt Bilddateien entfernen (nur auf ausdrückliche Auswahl)."""
        removed = 0
        for sid in ids:
            with self._conn() as con:
                if not con.execute("SELECT 1 FROM sessions WHERE id=?", (sid,)).fetchone():
                    continue
            with self._lock, self._conn() as con:
                con.execute("DELETE FROM sessions WHERE id=?", (sid,))
                con.execute("DELETE FROM split_suggestions WHERE session_id=?", (sid,))
                con.execute("DELETE FROM ai_runs WHERE session_id=?", (sid,))
            shutil.rmtree(self.data_dir / sid, ignore_errors=True)
            removed += 1
        return removed

    def list_sessions(self, limit: int = 200) -> list[dict]:
        with self._conn() as con:
            return [
                dict(r)
                for r in con.execute(
                    "SELECT s.*,"
                    " (SELECT COUNT(*) FROM pages p WHERE p.session_id=s.id"
                    "  AND p.deleted=0) AS page_count,"
                    " (SELECT COUNT(*) FROM pages p WHERE p.session_id=s.id"
                    "  AND p.deleted=0 AND p.exported=1) AS exported_count,"
                    " (SELECT r.state FROM ai_runs r WHERE r.session_id=s.id) AS ai_state,"
                    " (SELECT COUNT(*) FROM split_suggestions x WHERE x.session_id=s.id"
                    f"  AND {REVIEW_SQL}) AS ai_review"
                    " FROM sessions s WHERE COALESCE(s.deleted,0)=0"
                    " ORDER BY s.created DESC LIMIT ?",
                    (limit,),
                )
            ]

    # -- pages ------------------------------------------------------------
    def add_page(self, sid: str, path: Path, blank: bool = False) -> int:
        """Seite eintragen. Leere Seiten werden sofort stillgelegt."""
        with self._lock, self._conn() as con:
            nxt = con.execute(
                "SELECT COALESCE(MAX(position),0)+1 FROM pages WHERE session_id=?",
                (sid,),
            ).fetchone()[0]
            cur = con.execute(
                "INSERT INTO pages (session_id, position, file, created, blank, disabled)"
                " VALUES (?,?,?,?,?,?)",
                (sid, nxt, path.name, time.time(), 1 if blank else 0, 1 if blank else 0),
            )
            # Neue Seite am Ende: der letzte Uebergang fehlt in den Vorschlaegen.
            _stale(con, sid)
            return int(cur.lastrowid)

    def set_page_disabled(self, pid: int, disabled: bool) -> None:
        with self._lock, self._conn() as con:
            con.execute(
                "UPDATE pages SET disabled=? WHERE id=?", (1 if disabled else 0, pid)
            )

    def set_split(self, sid: str, pid: int, active: bool) -> None:
        with self._lock, self._conn() as con:
            if active:
                con.execute(
                    "INSERT OR IGNORE INTO splits (session_id, page_id) VALUES (?,?)", (sid, pid)
                )
            else:
                # Nur der Trenner dieses Vorgangs: ohne Filter traf das Loeschen
                # jeden Eintrag mit dieser Seiten-ID, egal in welchem Vorgang.
                con.execute(
                    "DELETE FROM splits WHERE session_id=? AND page_id=?", (sid, pid)
                )

    def get_splits(self, sid: str) -> list[int]:
        with self._conn() as con:
            return [
                r["page_id"] for r in con.execute(
                    "SELECT page_id FROM splits WHERE session_id=?", (sid,)
                )
            ]

    def reorder_pages(self, sid: str, ordered: list[int]) -> None:
        """Seiten in eine neue Reihenfolge bringen (Position 1..n)."""
        with self._lock, self._conn() as con:
            for pos, pid in enumerate(ordered, start=1):
                con.execute(
                    "UPDATE pages SET position=? WHERE id=? AND session_id=?", (pos, pid, sid)
                )
            _stale(con, sid)

    def mark_pages_exported(self, ids: list[int]) -> None:
        """Merken, welche Seiten bereits in ein Archiv gegangen sind."""
        if not ids:
            return
        marks = ",".join("?" * len(ids))
        now = time.time()
        with self._lock, self._conn() as con:
            con.execute(
                f"UPDATE pages SET exported=1, exported_at=? WHERE id IN ({marks})",
                [now, *ids],
            )

    def get_page(self, pid: int) -> dict | None:
        with self._conn() as con:
            row = con.execute("SELECT * FROM pages WHERE id=?", (pid,)).fetchone()
            return dict(row) if row else None

    def update_page(
        self,
        pid: int,
        rotation: int | None = None,
        position: int | None = None,
        blank: int | None = None,
        skew: float | None = None,
    ) -> None:
        sets, args = [], []
        if rotation is not None:
            sets.append("rotation=?")
            args.append(rotation % 360)
        if position is not None:
            sets.append("position=?")
            args.append(position)
        if blank is not None:
            sets.append("blank=?")
            args.append(1 if blank else 0)
        if skew is not None:
            sets.append("skew=?")
            args.append(round(float(skew), 2))
        if not sets:
            return
        if rotation is not None or skew is not None:
            # Gedreht oder begradigt liest die Texterkennung etwas anderes:
            # den zwischengespeicherten Volltext verwerfen.
            sets.append("ocr_done=0")
        args.append(pid)
        with self._lock, self._conn() as con:
            con.execute(f"UPDATE pages SET {', '.join(sets)} WHERE id=?", args)
            if rotation is not None or skew is not None or position is not None:
                _stale_page(con, pid)

    def set_page_ocr(self, pid: int, text: str | None) -> None:
        """Volltext einer Seite merken. ``None`` verwirft den Zwischenstand."""
        with self._lock, self._conn() as con:
            if text is None:
                con.execute("UPDATE pages SET ocr_text=NULL, ocr_done=0 WHERE id=?", (pid,))
            else:
                con.execute(
                    "UPDATE pages SET ocr_text=?, ocr_done=1 WHERE id=?", (text, pid)
                )

    def delete_page(self, pid: int) -> None:
        """Soft delete: the file stays on disk until the session is purged."""
        with self._lock, self._conn() as con:
            con.execute("UPDATE pages SET deleted=1 WHERE id=?", (pid,))
            _stale_page(con, pid)

    def restore_pages(self, ids: list[int]) -> None:
        if not ids:
            return
        marks = ",".join("?" * len(ids))
        with self._lock, self._conn() as con:
            con.execute(f"UPDATE pages SET deleted=0 WHERE id IN ({marks})", ids)
            for sid in {r[0] for r in con.execute(
                f"SELECT session_id FROM pages WHERE id IN ({marks})", ids
            )}:
                _stale(con, sid)

    def fail_running_sessions(self, message: str) -> int:
        """Nach einem Neustart haengt kein Vorgang mehr im Zustand "running"."""
        with self._lock, self._conn() as con:
            cur = con.execute(
                "UPDATE sessions SET status='error', message=? WHERE status='running'",
                (message,),
            )
            return cur.rowcount

    def delete_session_soft(self, sid: str) -> None:
        with self._lock, self._conn() as con:
            con.execute("UPDATE sessions SET deleted=1 WHERE id=?", (sid,))

    def restore_session(self, sid: str) -> None:
        with self._lock, self._conn() as con:
            con.execute("UPDATE sessions SET deleted=0 WHERE id=?", (sid,))

    # -- undo -----------------------------------------------------------------
    def push_history(self, kind: str, label: str, payload: dict, keep: int = 10) -> int:
        with self._lock, self._conn() as con:
            cur = con.execute(
                "INSERT INTO history (ts, kind, label, payload) VALUES (?,?,?,?)",
                (time.time(), kind, label, json.dumps(payload)),
            )
            hid = int(cur.lastrowid or 0)
            con.execute(
                "DELETE FROM history WHERE id NOT IN"
                " (SELECT id FROM history ORDER BY id DESC LIMIT ?)",
                (keep,),
            )
            return hid

    def list_history(self, limit: int = 10) -> list[dict]:
        with self._conn() as con:
            rows = [dict(r) for r in con.execute(
                "SELECT * FROM history ORDER BY id DESC LIMIT ?", (limit,))]
        for row in rows:
            row["payload"] = json.loads(row["payload"])
        return rows

    def pop_history(self, hid: int) -> dict | None:
        with self._lock, self._conn() as con:
            row = con.execute("SELECT * FROM history WHERE id=?", (hid,)).fetchone()
            if not row:
                return None
            con.execute("DELETE FROM history WHERE id=?", (hid,))
        item = dict(row)
        item["payload"] = json.loads(item["payload"])
        return item

    def reorder(self, sid: str, ordered_ids: list[int]) -> None:
        with self._lock, self._conn() as con:
            for idx, pid in enumerate(ordered_ids, start=1):
                con.execute(
                    "UPDATE pages SET position=? WHERE id=? AND session_id=?",
                    (idx, pid, sid),
                )
            _stale(con, sid)

    # -- KI-Trennung ----------------------------------------------------------
    def save_suggestions(self, sid: str, items: list[dict], state: str = "pending") -> None:
        """Vorschlaege eines Laufs speichern; die des vorigen Laufs ersetzen.

        ``items`` im Format von ``splitai.suggest`` (``check`` wird zu
        ``needs_review``, ``disable`` zu ``separator``).
        """
        now = time.time()
        with self._lock, self._conn() as con:
            con.execute("DELETE FROM split_suggestions WHERE session_id=?", (sid,))
            for item in items:
                boundary = item.get("boundary")
                con.execute(
                    "INSERT OR REPLACE INTO split_suggestions (session_id, page_id, boundary,"
                    " confidence, reason, source, needs_review, conflict, separator, state, created)"
                    " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        sid,
                        int(item["page_id"]),
                        None if boundary is None else (1 if boundary else 0),
                        float(item.get("confidence") or 0),
                        str(item.get("reason") or "")[:300],
                        str(item.get("source") or "none"),
                        1 if item.get("check") else 0,
                        1 if item.get("conflict") else 0,
                        1 if item.get("disable") else 0,
                        state,
                        now,
                    ),
                )

    def get_suggestion(self, sid: str, pid: int) -> dict | None:
        with self._conn() as con:
            row = con.execute(
                "SELECT * FROM split_suggestions WHERE session_id=? AND page_id=?", (sid, pid)
            ).fetchone()
            return _suggestion_row(row) if row else None

    def get_suggestions(self, sid: str) -> list[dict]:
        with self._conn() as con:
            return [
                _suggestion_row(r) for r in con.execute(
                    "SELECT * FROM split_suggestions WHERE session_id=?", (sid,)
                )
            ]

    def set_suggestion_states(self, sid: str, states: dict[int, str]) -> None:
        """Zustand je Seite setzen (pending|accepted|rejected|stale)."""
        with self._lock, self._conn() as con:
            for pid, value in states.items():
                con.execute(
                    "UPDATE split_suggestions SET state=? WHERE session_id=? AND page_id=?",
                    (value, sid, int(pid)),
                )

    def invalidate_suggestions(self, sid: str) -> None:
        """Offene Vorschlaege als veraltet markieren (neu berechenbar)."""
        with self._lock, self._conn() as con:
            _stale(con, sid)

    def start_ai_run(self, sid: str, mode: str) -> None:
        with self._lock, self._conn() as con:
            con.execute(
                "INSERT INTO ai_runs (session_id, state, phase, progress, total, message, hint,"
                " mode, auto_ok, auto_applied, exported, llm_calls, separators, stale, started,"
                " finished) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)"
                " ON CONFLICT(session_id) DO UPDATE SET state=excluded.state,"
                " phase=excluded.phase, progress=0, total=0, message=excluded.message,"
                " hint=NULL, mode=excluded.mode, auto_ok=0, auto_applied=0, exported=0,"
                " llm_calls=0, separators='[]', stale=0, started=excluded.started, finished=NULL",
                (sid, "running", "ocr", 0, 0, "Analyse startet", None, mode,
                 0, 0, 0, 0, "[]", 0, time.time(), None),
            )

    def update_ai_run(self, sid: str, **fields) -> None:
        allowed = {
            "state", "phase", "progress", "total", "message", "hint", "auto_ok",
            "auto_applied", "exported", "llm_calls", "separators", "stale", "finished",
        }
        sets, args = [], []
        for key, value in fields.items():
            if key not in allowed:
                raise ValueError(f"unbekanntes Feld: {key}")
            if key == "separators":
                value = json.dumps([int(x) for x in value])
            elif isinstance(value, bool):
                value = 1 if value else 0
            sets.append(f"{key}=?")
            args.append(value)
        if not sets:
            return
        args.append(sid)
        with self._lock, self._conn() as con:
            con.execute(f"UPDATE ai_runs SET {', '.join(sets)} WHERE session_id=?", args)

    def get_ai_run(self, sid: str) -> dict | None:
        with self._conn() as con:
            row = con.execute("SELECT * FROM ai_runs WHERE session_id=?", (sid,)).fetchone()
            if not row:
                return None
            sugg = [
                _suggestion_row(r) for r in con.execute(
                    "SELECT * FROM split_suggestions WHERE session_id=?", (sid,)
                )
            ]
            return _run_row(row, sugg)

    def fail_running_ai_runs(self, message: str) -> int:
        """Nach einem Neustart laeuft keine Analyse mehr."""
        with self._lock, self._conn() as con:
            cur = con.execute(
                "UPDATE ai_runs SET state='error', message=?, finished=? WHERE state='running'",
                (message, time.time()),
            )
            return cur.rowcount

    # -- documents --------------------------------------------------------
    def create_documents(self, sid: str, groups: list[list[int]], names: list[str]) -> list[dict]:
        created = []
        now = time.time()
        with self._lock, self._conn() as con:
            con.execute("DELETE FROM documents WHERE session_id=?", (sid,))
            for idx, group in enumerate(groups):
                name = names[idx] if idx < len(names) and names[idx].strip() else (
                    f"Dokument {idx + 1}"
                )
                cur = con.execute(
                    "INSERT INTO documents (session_id, name, page_ids, created)"
                    " VALUES (?,?,?,?)",
                    (sid, name.strip(), json.dumps(group), now),
                )
                created.append({"id": int(cur.lastrowid), "name": name, "page_ids": group})
        return created

    def get_document(self, did: int) -> dict | None:
        with self._conn() as con:
            row = con.execute("SELECT * FROM documents WHERE id=?", (did,)).fetchone()
            if not row:
                return None
            doc = dict(row)
            doc["page_ids"] = json.loads(doc["page_ids"])
            return doc

    # -- settings ---------------------------------------------------------
    def all_settings(self) -> dict[str, str]:
        with self._conn() as con:
            return {r["key"]: r["value"] for r in con.execute("SELECT key, value FROM settings")}

    def set_settings(self, values: dict[str, str]) -> None:
        with self._lock, self._conn() as con:
            for key, value in values.items():
                if value is None or value == "":
                    con.execute("DELETE FROM settings WHERE key=?", (key,))
                else:
                    con.execute(
                        "INSERT INTO settings (key, value) VALUES (?,?) "
                        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                        (key, str(value)),
                    )

    # -- exports ----------------------------------------------------------
    def add_export(self, did: int, target: str, status: str, message: str | None = None) -> int:
        with self._lock, self._conn() as con:
            cur = con.execute(
                "INSERT INTO exports (document_id, target, status, message, created)"
                " VALUES (?,?,?,?,?)",
                (did, target, status, message, time.time()),
            )
            return int(cur.lastrowid)

    def update_export(self, eid: int, status: str, message: str | None) -> None:
        with self._lock, self._conn() as con:
            con.execute(
                "UPDATE exports SET status=?, message=? WHERE id=?",
                (status, message, eid),
            )
