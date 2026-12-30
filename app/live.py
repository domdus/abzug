"""Ein gemeinsamer Live-Zustand fuer alle Fenster.

Der Server ist die einzige Quelle: Scan-Zustand (Knopf, Skelett), die eine
Statusmeldung unten rechts und der Datenstand. Jedes Fenster liest ihn ueber
GET /api/events (Server-Sent Events) und zeichnet nur nach. Damit zeigen ein
Desktop-Fenster und ein Handy immer dasselbe, egal in welchem Fenster geklickt
wurde - auch ein Abbruch wirkt sofort in allen.
"""

from __future__ import annotations

import asyncio
import itertools
import threading
import time

_lock = threading.RLock()
_subs: list[tuple[asyncio.AbstractEventLoop, asyncio.Queue]] = []
_rev = itertools.count(1)
_toast_id = itertools.count(1)

# Wie lange eine Meldung unten rechts stehen bleibt (Sekunden).
# None = bis sie ersetzt wird (laufender Scan, Fehler mit Schliessen-Knopf).
TTL = {"done": 3.5, "removed": 3.5, "info": 8.0, "error": None, "running": None}

_state: dict = {
    "rev": 0,
    "scan": {"busy": False, "session": None, "message": "", "kind": "idle"},
    "toast": None,
    "data_rev": 0,
    "settings_rev": 0,
}


# --------------------------------------------------------------------------
# Verteiler
# --------------------------------------------------------------------------
def _copy() -> dict:
    out = dict(_state)
    out["scan"] = dict(_state["scan"])
    out["toast"] = dict(_state["toast"]) if _state["toast"] else None
    return out


def _offer(queue: asyncio.Queue, snap: dict | None) -> None:
    """Immer den neuesten Stand ablegen: ein langsames Fenster holt ihn beim
    naechsten Lesen, aeltere Zustaende sind wertlos (jeder ist absolut)."""
    while not queue.empty():
        try:
            queue.get_nowait()
        except asyncio.QueueEmpty:
            break
    queue.put_nowait(snap)


def _push_locked() -> None:
    _state["rev"] = next(_rev)
    snap = _copy()
    dead = []
    for loop, queue in _subs:
        try:
            loop.call_soon_threadsafe(_offer, queue, snap)
        except RuntimeError:  # Loop ist zu (Fenster/Tab geschlossen)
            dead.append((loop, queue))
    for item in dead:
        if item in _subs:
            _subs.remove(item)


def snapshot() -> dict:
    with _lock:
        return _copy()


def subscribe() -> asyncio.Queue:
    queue: asyncio.Queue = asyncio.Queue(maxsize=4)
    loop = asyncio.get_running_loop()
    with _lock:
        _subs.append((loop, queue))
    return queue


def unsubscribe(queue: asyncio.Queue) -> None:
    with _lock:
        _subs[:] = [s for s in _subs if s[1] is not queue]


def close_all() -> None:
    """Dienst faehrt herunter: offene Leitungen beenden, sonst wartet uvicorn
    beim Neustart auf Fenster, die nie auflegen."""
    with _lock:
        _state["rev"] = next(_rev)
        for loop, queue in _subs:
            try:
                loop.call_soon_threadsafe(_offer, queue, None)
            except RuntimeError:
                pass
        _subs.clear()


def subscribers() -> int:
    with _lock:
        return len(_subs)


# --------------------------------------------------------------------------
# Scan-Zustand
# --------------------------------------------------------------------------
def scan_started(sid: str, message: str = "Scan wird gestartet …") -> None:
    with _lock:
        _state["scan"] = {"busy": True, "session": sid, "message": message, "kind": "running"}
        _set_toast_locked("running", message)
        _push_locked()


def scan_update(**fields) -> None:
    with _lock:
        _state["scan"].update(fields)
        _push_locked()


def scan_finished(kind: str = "idle") -> None:
    with _lock:
        _state["scan"] = {"busy": False, "session": None, "message": "", "kind": kind}
        _push_locked()


# --------------------------------------------------------------------------
# Die eine Statusmeldung
# --------------------------------------------------------------------------
def _set_toast_locked(kind: str, text: str, sticky: bool | None = None, ttl: float | None = None) -> None:
    if sticky is None:
        sticky = kind == "error"
    if ttl is None:
        ttl = TTL.get(kind, 8.0)
    now = time.time()
    _state["toast"] = {
        "id": next(_toast_id),
        "kind": kind,
        "text": text,
        "sticky": bool(sticky),
        "ts": now,
        "expires": (now + ttl) if ttl else None,
    }


def toast(kind: str, text: str, sticky: bool | None = None, ttl: float | None = None) -> None:
    with _lock:
        _set_toast_locked(kind, text, sticky=sticky, ttl=ttl)
        _push_locked()


def clear_toast() -> None:
    with _lock:
        if _state["toast"] is None:
            return
        _state["toast"] = None
        _push_locked()


# --------------------------------------------------------------------------
# Datenstand
# --------------------------------------------------------------------------
def data_changed() -> None:
    """Vorgaenge/Seiten haben sich geaendert: alle Fenster laden neu."""
    with _lock:
        _state["data_rev"] += 1
        _push_locked()


def settings_changed() -> None:
    with _lock:
        _state["settings_rev"] += 1
        _push_locked()
