"""Abzug - fast web scanning for eSCL/AirScan devices.

Single process, no JavaScript build step, no external queue. One scan job runs
at a time (the hardware cannot do more anyway); everything else is plain HTTP.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import ssl
import urllib.request
import shutil
import threading
import time
import uuid
import zipfile
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import (
    FileResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    Response,
    StreamingResponse,
)
from starlette.background import BackgroundTask
from fastapi.staticfiles import StaticFiles

import blank as blankcheck
import deskew
import exporters
import live
import orient
import scanner
from pdf import build_pdf
from store import Store

DATA_DIR = Path(os.environ.get("ABZUG_DATA", "/var/lib/abzug"))
WEB_DIR = Path(__file__).parent.parent / "web"

store = Store(DATA_DIR / "abzug.db", DATA_DIR / "sessions")
exporters.configure(store.all_settings())
# Ein Neustart beendet jeden Lauf: alte "running"-Vorgaenge sind Geschichte.
store.fail_running_sessions("Abgebrochen (Neustart)")
app = FastAPI(
    title="abzug",
    version="1.3.0",
    description=(
        "HTTP-Schnittstelle für abzug: scannen, Seiten verwalten, Dokumente "
        "trennen und in Paperless-ngx oder Papra exportieren.\n\n"
        "Authentifizierung: in den Einstellungen einen API-Schlüssel erzeugen "
        "und ihn als `X-API-Key`-Header mitschicken."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)


@app.on_event("shutdown")
def _shutdown() -> None:
    """Offene Live-Leitungen schliessen, damit ein Neustart nicht haengt."""
    live.close_all()


LOG_FILE = DATA_DIR / "scan.log"


def tech_log(line: str) -> None:
    """Technische Meldungen mitschreiben, damit man im Fehlerfall nachsehen kann."""
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        if LOG_FILE.exists() and LOG_FILE.stat().st_size > 2_000_000:
            LOG_FILE.replace(LOG_FILE.with_suffix(".1"))
        with LOG_FILE.open("a", encoding="utf-8") as fh:
            fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {str(line).rstrip()}\n")
    except OSError:
        pass


# Was der Nutzer sehen soll: kurz, ohne Geraetestatus. Alles andere landet im Log.
_PLAIN = (
    (("neu ermittelt", "zuordnung verworfen"), "Scanner-Adresse wird neu ermittelt"),
    (("magic packet", "aufwecken", "aufwach"), "Scanner wird aufgeweckt"),
    (("nicht erreichbar",), "Scanner antwortet nicht"),
    (("wieder erreichbar",), "Scanner wird vorbereitet"),
    (("arbeitet noch", "warte"), "Scanner arbeitet noch"),
    (("haengt", "blockiert", "keine neuen auftraege"), "Scanner ist blockiert"),
    (("leer", "initialisier"), "Scanner wird vorbereitet"),
    # "Scanner bereit" ist ein Zustand, keine Taetigkeit: nicht als Meldung
    # mit Ladeschleife zeigen.
    (("bereit",), ""),
)


def blank_level() -> int:
    """Empfindlichkeit der Leerenerkennung (1..10, Standard 5)."""
    raw = store.all_settings().get("blank_level")
    try:
        return max(1, min(10, int(raw))) if raw else blankcheck.DEFAULT_LEVEL
    except (TypeError, ValueError):
        return blankcheck.DEFAULT_LEVEL


def blank_auto() -> bool:
    """Leere Seiten nach jedem Scan automatisch pruefen?"""
    raw = store.all_settings().get("blank_auto")
    return True if raw is None else raw == "1"


SCAN_SOURCES = ("adf-duplex", "adf", "flatbed")


def scan_settings() -> dict:
    s = store.all_settings()
    source = s.get("scan_source") or "adf-duplex"
    if source not in SCAN_SOURCES:
        source = "adf-duplex"
    try:
        resolution = int(s.get("scan_resolution") or 300)
    except (TypeError, ValueError):
        resolution = 300
    if resolution not in (150, 200, 300, 600):
        resolution = 300
    mode = s.get("scan_mode") or "Color"
    if mode.lower() not in ("color", "gray"):
        mode = "Color"
    return {"source": source, "resolution": resolution, "mode": mode}


def deskew_auto() -> bool:
    """Schiefe Seiten nach jedem Scan automatisch begradigen?"""
    raw = store.all_settings().get("deskew_auto")
    return False if raw is None else raw == "1"


def orient_auto() -> bool:
    """Querformat und Kopfstand nach jedem Scan automatisch drehen?"""
    raw = store.all_settings().get("orient_auto")
    return False if raw is None else raw == "1"


def auto_orient_page(pid: int) -> int:
    page = store.get_page(pid)
    if not page:
        return 0
    path = page_path(page)
    if not path.exists():
        return 0
    delta = orient.detect(path)
    if delta is None:
        # Keine sichere Aussage (Foto, Grafik, wenig Text): nicht anfassen.
        tech_log(f"Ausrichtung Seite {pid}: keine sichere Lage erkannt")
        return 0
    current = int(page.get("rotation") or 0) % 360
    if delta == current:
        return 0
    # Der Winkel gilt fuer die Rohdatei, nicht fuer die schon gedrehte Anzeige:
    # eine Rueckseite mit rotation=180 wird erkannt und bleibt bei 180.
    store.update_page(pid, rotation=delta)
    tech_log(f"Ausrichtung Seite {pid}: {delta}° (vorher {current}°)")
    return delta if delta else 0


def detect_session_orient(sid: str) -> list[tuple[int, int]]:
    """Alle Seiten eines Vorgangs ausrichten.

    Die Texterkennung braucht rund fuenf Sekunden je Seite - deshalb laufen
    drei Seiten gleichzeitig; die Reihenfolge der Ergebnisse bleibt egal.
    """
    from concurrent.futures import ThreadPoolExecutor

    sess = store.get_session(sid)
    if not sess:
        return []
    ids = [page["id"] for page in sess["pages"]]
    out: list[tuple[int, int]] = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for pid, delta in zip(ids, pool.map(auto_orient_page, ids)):
            if delta:
                out.append((pid, delta))
    return out


def page_path(page: dict) -> Path:
    return store.session_dir(page["session_id"]) / page["file"]


def set_page_skew(pid: int, angle: float) -> dict:
    page = store.get_page(pid)
    if not page:
        raise HTTPException(404, "Seite nicht gefunden")
    angle = max(-deskew.MAX_ANGLE, min(deskew.MAX_ANGLE, round(float(angle), 2)))
    if abs(angle) < 0.05:
        angle = 0.0
    deskew.clear_cache(page_path(page))
    store.update_page(pid, skew=angle)
    # Sofort vorrechnen, damit die Seite beim naechsten Aufruf ohne Wartezeit kommt.
    if abs(angle) >= 0.05:
        try:
            deskew.apply(page_path(page), angle)
        except Exception as exc:  # noqa: BLE001 - Anzeige rechnet sonst selbst nach
            tech_log(f"Begradigung Seite {pid} nicht vorberechnet: {exc}")
    return {"id": pid, "skew": angle}


def auto_skew_page(pid: int) -> float:
    page = store.get_page(pid)
    if not page:
        return 0.0
    path = page_path(page)
    if not path.exists():
        return 0.0
    angle = deskew.estimate(path)
    set_page_skew(pid, angle)
    tech_log(f"Begradigung Seite {pid}: {angle:+.2f} Grad")
    return angle


def detect_session_skew(sid: str) -> list[tuple[int, float]]:
    """Alle Seiten eines Vorgangs begradigen. Gibt (Seiten-ID, Winkel) zurueck."""
    sess = store.get_session(sid)
    if not sess:
        return []
    out = []
    for page in sess["pages"]:
        angle = auto_skew_page(page["id"])
        if abs(angle) >= 0.05:
            out.append((page["id"], angle))
    return out


def detect_session_blank(sid: str) -> list[int]:
    """Alle Seiten eines Vorgangs pruefen, leere stilllegen. Gibt die IDs zurueck."""
    sess = store.get_session(sid)
    if not sess:
        return []
    level = blank_level()
    blank_ids: list[int] = []
    for page in sess["pages"]:
        path = store.session_dir(sid) / page["file"]
        if not path.exists():
            continue
        info = blankcheck.analyse(path, level)
        now = info["blank"]
        if now or page.get("blank") or page.get("disabled"):
            store.update_page(page["id"], blank=1 if now else 0)
            store.set_page_disabled(page["id"], now)
        if now:
            blank_ids.append(page["id"])
        tech_log(
            f"Leerpruefung Seite {page['id']}: ink={info['ink']} spread={info['spread']} "
            f"leer={now} (Stufe {level})"
        )
    return blank_ids


_RETRY = re.compile(r"^(Versuch \d+ von \d+ (?:läuft|fehlgeschlagen: .+?))(?: – neuer Versuch.*)?$")


def plain_status(msg: str) -> str:
    """Technische Scanner-Meldung auf einen kurzen Satz reduzieren."""
    # Ein gescheiterter Versuch ist keine "Arbeit" des Scanners: ehrlich
    # sagen, welcher Versuch woran gescheitert ist.
    retry = _RETRY.match((msg or "").strip())
    if retry:
        text = retry.group(1)
        return text if len(text) <= 120 else text[:119].rstrip() + "…"
    low = (msg or "").lower()
    for needles, text in _PLAIN:
        if any(n in low for n in needles):
            return text
    return "Scan läuft"


UI_COOKIE = "abzug_ui"


def api_key() -> str:
    """Schluessel fuer fremde Clients (leer = Schnittstelle offen im LAN)."""
    stored = (store.all_settings().get("api_key") or "").strip()
    return stored or os.environ.get("ABZUG_API_KEY", "").strip()


def ui_secret() -> str:
    """Kennung der eigenen Oberflaeche; bleibt ueber Neustarts gleich."""
    secret = (store.all_settings().get("ui_secret") or "").strip()
    if not secret:
        secret = uuid.uuid4().hex
        store.set_settings({"ui_secret": secret})
    return secret


@app.middleware("http")
async def static_revalidate(request, call_next):
    """Assets immer nachfragen: sonst zeigt der Browser nach einem Update altes CSS."""
    response = await call_next(request)
    if request.url.path.startswith("/assets/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.middleware("http")
async def api_guard(request, call_next):
    key = api_key()
    path = request.url.path
    if key and path.startswith("/api"):
        given = request.headers.get("x-api-key", "").strip()
        auth = request.headers.get("authorization", "")
        if not given and auth.lower().startswith("bearer "):
            given = auth[7:].strip()
        # Die eigene Oberflaeche schickt ein Cookie, fremde Clients den Schluessel.
        if given != key and request.cookies.get(UI_COOKIE) != ui_secret():
            return JSONResponse(
                {"detail": "API-Schlüssel fehlt oder ist falsch"}, status_code=401
            )
    response = await call_next(request)
    # Jede erfolgreiche Aenderung weckt alle anderen Fenster: sie laden neu,
    # damit zwei Geraete nie auseinanderlaufen.
    if (
        request.method not in ("GET", "HEAD", "OPTIONS")
        and path.startswith("/api/")
        and response.status_code < 400
    ):
        if path.startswith("/api/settings") or path.startswith("/api/devices"):
            live.settings_changed()
        elif not path.startswith("/api/scan") and not path.startswith("/api/events"):
            live.data_changed()
    return response


_scan_lock = threading.Lock()
_scan_state = {"running": False, "session": None, "handle": None, "stop": None}


# --------------------------------------------------------------------------
# scan job
# --------------------------------------------------------------------------
def _short(text: str, limit: int = 300) -> str:
    """Meldung fuer die Oberflaeche: eine Zeile, hoechstens `limit` Zeichen."""
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _device_arg() -> str | None:
    """Vollstaendige SANE-Adresse des aktiven Geraets (z. B. airscan:e1:...).

    Zuerst ueber die Geraete-ID (so steht der Scanner auch in airscan.conf),
    dann ueber den Anzeigenamen. Vorher wurde nur der Name gesucht - beim
    Brother (ID mit MAC, Name ohne) kam nichts heraus und der Scan landete
    stillschweigend auf dem in der Konfigurationsdatei hinterlegten Epson.
    """
    dev = _active_device()
    if not dev:
        return None
    return (
        scanner.resolve_sane_id(str(dev.get("id") or ""))
        or scanner.resolve_sane_id(str(dev.get("name") or ""))
        or None
    )


def _run_scan(
    sid: str,
    source: str,
    resolution: int,
    mode: str,
    max_pages: int,
    stop: threading.Event | None = None,
    handle: dict | None = None,
    new_session: bool = True,
) -> None:
    """Scan im Hintergrund; schreibt Ergebnis und Meldung in den Vorgang.

    `new_session` ist False beim Anhaengen an einen bestehenden Vorgang: der
    wird nie ausgeblendet, auch wenn er (noch) keine Seiten hat.
    """

    def progress(msg: str) -> None:
        tech_log(msg)
        plain = plain_status(msg)
        if plain:
            store.set_session(sid, "running", plain)
            live.scan_update(message=plain)
            live.toast("running", plain)

    def step(text: str) -> None:
        """Arbeitsschritt nach dem Einzug: alle Fenster zeigen ihn."""
        store.set_session(sid, "running", text)
        live.scan_update(message=text)
        live.toast("running", text)

    before = len((store.get_session(sid) or {}).get("pages") or [])

    # Two-pass duplex turns every back side by 180 degrees. Rotating in the PDF
    # (not in the pixels) keeps the scan lossless.
    rotate_back = os.environ.get("ABZUG_DUPLEX_ROTATE_BACK", "1") == "1"
    counter = {"n": 0}
    # Eigener Unterordner je Lauf: sonst ueberschreibt ein zweiter Durchlauf
    # (Anhaengen) die p-0001.jpg usw. der vorhandenen Seiten.
    run_dir = store.session_dir(sid) / f"run-{uuid.uuid4().hex[:8]}"
    run_dir.mkdir(parents=True, exist_ok=True)

    def on_page(path: Path) -> None:
        counter["n"] += 1
        stamp = time.strftime("%H%M%S")
        target = store.session_dir(sid) / f"p-{stamp}-{counter['n']:03d}.jpg"
        try:
            path.rename(target)
        except OSError:
            shutil.copyfile(path, target)
        info = blankcheck.analyse(target, blank_level())
        pid = store.add_page(sid, target, blank=info["blank"])
        tech_log(
            f"Seite {counter['n']}: ink={info['ink']} spread={info['spread']} "
            f"leer={info['blank']}"
        )
        if rotate_back and source == "adf-duplex" and counter["n"] % 2 == 0:
            store.update_page(pid, rotation=180)
        store.set_session(sid, "running", f"Seite {counter['n']} gescannt")
        live.scan_update(message=f"Seite {counter['n']} gescannt")
        live.toast("running", f"Seite {counter['n']} gescannt")
        live.data_changed()

    final = {"kind": "idle", "toast": None}
    try:
        # Aufwecken und Statusabfrage beziehen sich auf das aktive Geraet.
        _use_active_device()
        sane_dev = _device_arg()
        if not sane_dev:
            # Nie stillschweigend ein anderes Geraet scannen.
            raise RuntimeError(
                "Scanner nicht gefunden. Im Scanner-Fenster „Geräte im Netz suchen“ "
                "und den Scanner auswählen."
            )
        result = scanner.scan(
            target_dir=run_dir,
            source=source,
            resolution=resolution,
            mode=mode,
            max_pages=max_pages,
            device=sane_dev,
            on_page=on_page,
            log=progress,
            stop=stop,
            handle=handle,
            resolve=_device_arg,
        )
    except Exception as exc:  # noqa: BLE001 - surfaced to the UI
        # RuntimeError traegt bei scanner.* einen fertigen Satz fuer den Nutzer.
        text = str(exc) if isinstance(exc, RuntimeError) else f"{type(exc).__name__}: {exc}"
        tech_log(f"Scan fehlgeschlagen: {text}")
        message = _short(text)
        store.set_session(sid, "error", message)
        final = {"kind": "error", "toast": ("error", message)}
        shutil.rmtree(run_dir, ignore_errors=True)
    else:
        total = before + result["pages"]
        if (stop is not None and stop.is_set()) or result.get("aborted"):
            tech_log(f"Scan abgebrochen: {total} Seite(n) behalten")
            has = len((store.get_session(sid) or {}).get("pages") or [])
            if has:
                message = f"Abgebrochen – {has} Seite" + ("n" if has != 1 else "")
                store.set_session(sid, "done", message)
                final = {"kind": "idle", "toast": ("info", message)}
            else:
                store.set_session(sid, "done", "Abgebrochen")
                if new_session:
                    store.delete_session_soft(sid)
                final = {"kind": "idle", "toast": ("info", "Scan abgebrochen")}
            shutil.rmtree(run_dir, ignore_errors=True)
            with _scan_lock:
                _scan_state.update({"running": False, "session": None, "handle": None, "stop": None})
            return
        tech_log(f"Scan beendet: {result['pages']} Seite(n) in diesem Lauf, {total} gesamt")
        if total and orient_auto():
            step("Ausrichtung wird geprüft")
            gedreht = detect_session_orient(sid)
            tech_log(f"Ausrichtung nach dem Scan: {len(gedreht)} Seite(n)")
        if total and deskew_auto():
            step("Seiten werden begradigt")
            gerade = detect_session_skew(sid)
            tech_log(f"Begradigung nach dem Scan: {len(gerade)} Seite(n)")
        if total and blank_auto():
            step("Leere Seiten werden geprüft")
            found = detect_session_blank(sid)
            tech_log(f"Leerpruefung nach dem Scan: {len(found)} leere Seite(n)")
        pages = (store.get_session(sid) or {}).get("pages") or []
        has_pages = len(pages)
        error = result.get("error")
        if not error and has_pages == 0 and not result.get("empty_feeder"):
            # Weder Seiten noch Fehlertext noch "Einzug leer": dann ist es
            # auch kein leerer Einzug. Den Exit-Code nennen statt zu raten.
            code = result.get("returncode")
            error = "Keine Seite erhalten" + (f" (scanimage Exit {code})" if code else "")
        if error:
            # Ein Fehler bleibt sichtbar - auch ohne Seiten. Vorher wurde ein
            # leerer Vorgang ausgeblendet und die Oberflaeche meldete immer
            # "Kein Papier im Einzug", die echte Ursache stand nirgends.
            tech_log(f"Scan fehlgeschlagen: {error}")
            if result["pages"]:
                n = result["pages"]
                error = f"{error} – {n} Seite{'n' if n != 1 else ''} gescannt"
            message = _short(error)
            store.set_session(sid, "error", message)
            final = {"kind": "error", "toast": ("error", message)}
        elif has_pages == 0:
            # Einzug leer und kein Fehler: einen eigens angelegten Vorgang nur
            # ausblenden, nie hart loeschen. Ein bestehender Vorgang, an den
            # angehaengt werden sollte, bleibt.
            store.set_session(sid, "done", "Kein Papier im Einzug")
            if new_session:
                store.delete_session_soft(sid)
                tech_log("Vorgang ohne Seiten ausgeblendet (weich)")
            final = {"kind": "idle", "toast": ("info", "Kein Papier im Einzug")}
        elif total == 0:
            # Seiten sind da, nur die Zaehlung meldet nichts: Vorgang behalten.
            store.set_session(sid, "done", f"{has_pages} Seiten")
            tech_log(f"Zaehlung unplausibel, {has_pages} Seite(n) im Vorgang")
            final = {"kind": "idle", "toast": ("done", _done_text(has_pages, pages))}
        else:
            store.set_session(sid, "done", "1 Seite" if total == 1 else f"{total} Seiten")
            final = {"kind": "idle", "toast": ("done", _done_text(total, pages))}
        shutil.rmtree(run_dir, ignore_errors=True)
    finally:
        with _scan_lock:
            _scan_state.update({"running": False, "session": None, "handle": None, "stop": None})
        # Erst der Datenstand, dann der Endzustand: so sind Seiten und Meldung
        # in allen Fenstern im selben Moment da.
        live.data_changed()
        if final["toast"]:
            kind, text = final["toast"]
            live.toast(kind, text)
        live.scan_finished(final["kind"])


def _done_text(count: int, pages: list[dict]) -> str:
    """Abschlusstext des Scans - derselbe in jedem Fenster."""
    text = f"Scan fertig – {count} Seite" + ("" if count == 1 else "n")
    blanks = sum(1 for p in pages if p.get("blank"))
    return f"{text}, {blanks} leer" if blanks else text


# --------------------------------------------------------------------------
# API
# --------------------------------------------------------------------------
@app.get("/api/health")
def health() -> dict:
    ok = bool(shutil.which("scanimage"))
    return {"ok": ok, "scanimage": ok, "data": str(DATA_DIR), "version": app.version}


def _devices() -> list[dict]:
    try:
        return json.loads(store.all_settings().get("devices") or "[]")
    except json.JSONDecodeError:
        return []


def _save_devices(items: list[dict]) -> str | None:
    store.set_settings({"devices": json.dumps(items, ensure_ascii=False)})
    return scanner.write_airscan_conf(items)


def _active_id() -> str:
    return store.all_settings().get("active_device") or ""


def _active_device() -> dict | None:
    act = _active_id()
    return next((d for d in _devices() if d["id"] == act), None)


def _device_mac(dev: dict | None) -> str:
    """MAC fuer das Aufweckpaket: eingetragen oder aus der Geraete-ID.

    Die eSCL-IDs der Brother-Scanner enden auf die MAC ohne Doppelpunkte
    (z. B. ``Brother-ADS-4300N-9C69D3C8BB0E``), die der Epson nicht.
    """
    if not dev:
        return ""
    mac = re.sub(r"[^0-9a-fA-F]", "", str(dev.get("mac") or ""))
    if len(mac) == 12:
        return mac
    tail = re.search(r"([0-9A-Fa-f]{12})$", str(dev.get("id") or ""))
    return tail.group(1) if tail else ""


def _use_active_device() -> dict | None:
    """Statusabfrage und Aufwecken auf den aktiven Scanner richten."""
    dev = _active_device()
    scanner.set_device(url=(dev or {}).get("url") or "", mac=_device_mac(dev))
    return dev


@app.get("/api/devices")
def devices(discover: int = 0) -> dict:
    """Konfigurierte Geraete plus, was SANE gerade zusaetzlich sieht."""
    return {
        "devices": _devices(),
        "active": _active_id(),
        "discovered": scanner.list_devices() if discover else [],
    }


@app.post("/api/devices")
def add_device(payload: dict = Body(...)) -> dict:
    name = str(payload.get("name") or "").strip()
    url = str(payload.get("url") or "").strip().rstrip("/")
    mac = str(payload.get("mac") or "").strip()
    if not name or not url:
        raise HTTPException(400, "Name und Adresse sind erforderlich")
    dev_id = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-") or "scanner"
    items = [d for d in _devices() if d["id"] != dev_id]
    entry = {"id": dev_id, "name": name, "url": url}
    if mac:
        entry["mac"] = mac
    items.append(entry)
    err = _save_devices(items)
    if not _active_id():
        store.set_settings({"active_device": dev_id})
    return {"devices": _devices(), "active": _active_id(), "warn": err}


@app.put("/api/devices/active")
def set_active(payload: dict = Body(...)) -> dict:
    """Muss VOR /api/devices/{dev_id} stehen, sonst faengt die generische Route
    den Pfad 'active' ab und verlangt Name und Adresse."""
    dev_id = str(payload.get("id") or "")
    if dev_id and not any(d["id"] == dev_id for d in _devices()):
        raise HTTPException(404, "Geraet nicht gefunden")
    store.set_settings({"active_device": dev_id})
    # Faehigkeiten gehoeren zum Geraet: nach dem Wechsel neu ermitteln.
    scanner.forget_capabilities()
    return {"active": dev_id}


@app.get("/api/devices/active/sources")
def active_sources() -> dict:
    """Quellen, die das aktive Geraet anbietet (eSCL ScannerCapabilities).

    `sources` ist None, solange das unbekannt ist (Geraet schlaeft, kein
    eSCL): dann bietet die Oberflaeche alles an und der Scan prueft selbst.
    """
    dev = _use_active_device() or {}
    url = scanner.device_url()
    caps = scanner.source_caps(url=url, timeout=4.0) if url else None
    return {
        "device": dev.get("id") or "",
        "known": caps is not None,
        "sources": [key for key in scanner.SOURCES if caps and key in caps] if caps else None,
    }


@app.put("/api/devices/{dev_id}")
def update_device(dev_id: str, payload: dict = Body(...)) -> dict:
    name = str(payload.get("name") or "").strip()
    url = str(payload.get("url") or "").strip().rstrip("/")
    mac = str(payload.get("mac") or "").strip()
    if not name or not url:
        raise HTTPException(400, "Name und Adresse sind erforderlich")
    items = _devices()
    if not any(d["id"] == dev_id for d in items):
        raise HTTPException(404, "Gerät nicht gefunden")
    for dev in items:
        if dev["id"] == dev_id:
            dev["name"], dev["url"] = name, url
            if mac:
                dev["mac"] = mac
            else:
                dev.pop("mac", None)
    err = _save_devices(items)
    return {"devices": _devices(), "active": _active_id(), "warn": err}


@app.delete("/api/devices/{dev_id}")
def remove_device(dev_id: str) -> dict:
    items = [d for d in _devices() if d["id"] != dev_id]
    err = _save_devices(items)
    if _active_id() == dev_id:
        store.set_settings({"active_device": items[0]["id"] if items else ""})
    return {"devices": _devices(), "active": _active_id(), "warn": err}


@app.post("/api/devices/test")
def test_device(payload: dict = Body(...)) -> dict:
    """Read-only: antwortet der eSCL-Dienst an dieser Adresse?"""
    url = str(payload.get("url") or "").strip().rstrip("/")
    if not url:
        return {"ok": False, "info": "keine Adresse"}
    ctx = ssl._create_unverified_context()  # noqa: S323 - LAN-Geraet, selbstsigniert
    base = url.rstrip("/")
    # Epson antwortet nur auf https; manche anderen Geraete nur auf http.
    candidates = [base] if base.startswith("https://") else [base.replace("http://", "https://", 1), base]
    body, last = "", ""
    try:
        for cand in candidates:
            try:
                req = urllib.request.Request(cand + "/ScannerStatus", headers={"User-Agent": "abzug"})
                with urllib.request.urlopen(req, timeout=8, context=ctx) as resp:
                    body = resp.read(600).decode("utf8", "replace")
                break
            except Exception as exc:  # noqa: BLE001 - naechste Variante
                last = f"{type(exc).__name__}: {exc}"
        if not body:
            raise RuntimeError(last or "keine Antwort")
        model = re.search(r"<pwg:MakeAndModel>([^<]+)", body)
        state = re.search(r"<pwg:State>([^<]+)", body)
        return {
            "ok": True,
            "info": " · ".join(x for x in [model.group(1) if model else "", state.group(1) if state else ""] if x) or "erreichbar",
        }
    except Exception as exc:  # noqa: BLE001 - direkt an die Oberflaeche
        return {"ok": False, "info": f"{type(exc).__name__}: {exc}"}


@app.get("/api/status")
def scanner_status() -> dict:
    """Live device state, so the UI can show 'schläft' before a scan.

    The device id comes from the configuration, not from `scanimage -L`: a full
    discovery takes about twelve seconds and would leave the header empty.
    """
    dev = _use_active_device()
    state = scanner.state()
    state["device"] = dev["name"] if dev else ""
    scan = live.snapshot()["scan"]
    return {
        "scanner": state,
        "busy": _scan_state["running"],
        "session": _scan_state["session"],
        "message": scan["message"],
        "kind": scan["kind"],
    }


def _sse(snap: dict) -> str:
    return f"data: {json.dumps(snap, ensure_ascii=False)}\n\n"


@app.get("/api/events")
async def events(request: Request) -> StreamingResponse:
    """Server-Sent Events: der Live-Zustand fuer jedes offene Fenster.

    Erst der aktuelle Stand, danach jede Aenderung. Ein Ping alle 15 Sekunden
    haelt die Verbindung offen (Proxys schliessen stille Leitungen).
    """
    queue = live.subscribe()

    async def stream():
        try:
            yield "retry: 2000\n\n"
            yield _sse(live.snapshot())
            while True:
                if await request.is_disconnected():
                    break
                try:
                    snap = await asyncio.wait_for(queue.get(), timeout=15)
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
                    continue
                if snap is None:  # Dienst faehrt herunter
                    break
                yield _sse(snap)
        finally:
            live.unsubscribe(queue)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/targets")
def targets() -> dict:
    out = []
    for key, cfg in exporters.targets().items():
        out.append({"id": key, "label": cfg["label"], "url": cfg["url"]})
    return {"targets": out}


def _scan_params(payload: dict) -> tuple[str, int, str]:
    """Quelle, Aufloesung und Farbmodus aus POST /api/scan; Fehler -> 400."""
    source = str(payload.get("source") or "flatbed")
    if source not in scanner.SOURCES:
        raise HTTPException(400, f"Unbekannte Quelle: {source}")
    raw = payload.get("resolution", 300)
    try:
        if isinstance(raw, bool) or isinstance(raw, float) and not raw.is_integer():
            raise ValueError(raw)
        resolution = int(raw)
    except (TypeError, ValueError):
        resolution = 0
    if resolution not in (150, 200, 300, 600):
        raise HTTPException(400, "Auflösung muss 150/200/300/600 sein")
    mode = str(payload.get("mode") or "Color")
    if mode.lower() not in ("color", "gray"):
        raise HTTPException(400, "Farbmodus muss Color oder Gray sein")
    return source, resolution, "Gray" if mode.lower() == "gray" else "Color"


@app.post("/api/scan")
def start_scan(payload: dict = Body(...)) -> dict:
    global _scan_state
    # Eingaben zuerst pruefen - vor Geraetesperre, Statusabfrage und Aufwecken.
    # Vorher warf eine Aufloesung wie "abc" oder null HTTP 500, ein unbekannter
    # Farbmodus ging bis zu scanimage durch.
    source, resolution, mode = _scan_params(payload)
    with _scan_lock:
        if _scan_state["running"]:
            raise HTTPException(409, "Es läuft bereits ein Scanvorgang")
        # Sperrt das Gerät: nicht drauflosscannen, sonst entsteht ein weiterer
        # haengender Auftrag, der nur per Aus/Ein verschwindet.
        _use_active_device()
        # Schon bekannt, dass das Geraet die Quelle nicht hat: nichts anlegen
        # und das Geraet nicht erst abfragen. Unbekannt -> der Scan prueft
        # nach dem Aufwecken selbst.
        try:
            scanner.check_source(source, scanner.cached_source_caps())
        except scanner.UnsupportedSource as exc:
            raise HTTPException(400, str(exc)) from None
        info = scanner.state()
        if info.get("state") and info["state"] != "Idle":
            raise HTTPException(
                409,
                f"Der Drucker arbeitet noch oder blockiert (Status: {info['state']}, "
                f"{info.get('jobs', 0)} Auftrag/Aufträge). Gerät einmal aus- und "
                "einschalten, dann erneut versuchen.",
            )
        # Kein Seitenlimit mehr in der Oberflaeche: gescannt wird, bis der
        # Einzug leer meldet. Die Obergrenze ist nur ein Schutz.
        max_pages = 200
        target_sid = str(payload.get("session_id") or "").strip()
        appended = bool(target_sid and store.get_session(target_sid))
        if appended:
            sid = target_sid
            store.set_session(sid, "running", None)
        else:
            sid = store.create_session(source, resolution, mode)
        stop_event = threading.Event()
        handle: dict = {}
        _scan_state = {"running": True, "session": sid, "handle": handle, "stop": stop_event}
    # Vor dem Thread: so sehen auch andere Fenster den Lauf ab der ersten
    # Millisekunde (Knopf wird Stopptaste, Skelett erscheint).
    live.scan_started(sid)
    live.data_changed()
    threading.Thread(
        target=_run_scan,
        args=(sid, source, resolution, mode, max_pages, stop_event, handle),
        kwargs={"new_session": not appended},
        daemon=True,
    ).start()
    return {"session": sid}


@app.post("/api/scan/stop")
def stop_scan() -> dict:
    """Laufenden Scanvorgang abbrechen; gescannte Seiten bleiben erhalten."""
    with _scan_lock:
        if not _scan_state["running"]:
            return {"stopped": False, "reason": "kein Lauf aktiv"}
        stop = _scan_state.get("stop")
        handle = _scan_state.get("handle") or {}
    if stop is not None:
        stop.set()
    proc = handle.get("proc")
    if proc is not None and proc.poll() is None:
        scanner._kill(proc)
    tech_log("Scan vom Benutzer abgebrochen")
    # In jedem Fenster sichtbar, nicht nur dort, wo geklickt wurde.
    live.scan_update(message="Scan wird abgebrochen …")
    live.toast("info", "Scan wird abgebrochen …")
    return {"stopped": True}


@app.get("/api/sessions")
def sessions(limit: int = 20) -> dict:
    return {"sessions": store.list_sessions(limit)}


@app.delete("/api/sessions")
def delete_sessions(payload: dict = Body(...)) -> dict:
    ids = [str(x) for x in payload.get("ids", [])]
    if not ids:
        raise HTTPException(400, "Keine Vorgänge ausgewählt")
    busy = _scan_state["session"]
    if busy in ids:
        raise HTTPException(409, "Ein laufender Scan kann nicht gelöscht werden")
    for sid in ids:
        store.delete_session_soft(sid)
        store.push_history("session_delete", "Vorgang gelöscht", {"sid": sid, "page_ids": []})
    return {"deleted": len(ids)}


def _split_groups(sid: str, page_ids: list[int]) -> list[list[int]]:
    """Auswahl in Dokumente zerlegen: jede Trenner-Seite beginnt ein neues."""
    sess = store.get_session(sid)
    if not sess:
        return []
    marks = set(store.get_splits(sid))
    wanted = set(page_ids)
    groups: list[list[int]] = []
    current: list[int] = []
    for page in sess["pages"]:
        if page["id"] not in wanted:
            continue
        if page["id"] in marks and current:
            groups.append(current)
            current = []
        current.append(page["id"])
    if current:
        groups.append(current)
    return groups


@app.post("/api/sessions/{sid}/splits")
def set_split(sid: str, payload: dict = Body(...)) -> dict:
    pid = int(payload.get("page_id", 0))
    if not store.get_page(pid):
        raise HTTPException(404, "Seite nicht gefunden")
    active = bool(payload.get("active", True))
    store.set_split(sid, pid, active)
    store.push_history(
        "split_add" if active else "split_remove",
        "Trenner gesetzt" if active else "Trenner entfernt",
        {"sid": sid, "page_ids": [pid]},
    )
    return {"splits": store.get_splits(sid)}


@app.get("/api/history")
def history() -> dict:
    return {"items": store.list_history(10)}


@app.post("/api/history/{hid}/undo")
def undo(hid: int) -> dict:
    item = store.pop_history(hid)
    if not item:
        raise HTTPException(404, "Änderung nicht mehr vorhanden")
    kind = item["kind"]
    data = item["payload"]
    sid = data.get("sid")
    if kind == "page_delete":
        store.restore_pages(data.get("page_ids", []))
        if sid:
            store.restore_session(sid)
    elif kind == "session_delete":
        if sid:
            store.restore_session(sid)
    elif kind == "split_add":
        store.set_split(sid, data["page_ids"][0], False)
    elif kind == "split_remove":
        store.set_split(sid, data["page_ids"][0], True)
    elif kind == "reorder":
        store.reorder(sid, data["before"])
    return {"ok": True, "kind": kind, "items": store.list_history(10)}


@app.post("/api/sessions/{sid}/sort")
def sort_session(sid: str, payload: dict = Body(...)) -> dict:
    """Zwei Durchlaeufe (Vorderseiten, dann Rueckseiten) verschraenken."""
    sess = store.get_session(sid)
    if not sess:
        raise HTTPException(404, "Vorgang nicht gefunden")
    ids = [p["id"] for p in sess["pages"]]
    if len(ids) < 2 or len(ids) % 2:
        raise HTTPException(400, "Sortieren braucht eine gerade Anzahl Seiten")
    half = len(ids) // 2
    fronts, backs = ids[:half], list(reversed(ids[half:]))
    new_order = [pid for pair in zip(fronts, backs) for pid in pair]
    store.push_history(
        "reorder", "Seiten sortiert", {"sid": sid, "before": ids},
    )
    store.reorder(sid, new_order)
    return {"pages": new_order}


@app.post("/api/pages/merge")
def merge_pages(payload: dict = Body(...)) -> dict:
    """Markierte Seiten zu einem Dokument zusammenfuehren."""
    ids = [int(x) for x in payload.get("ids", [])]
    if not ids:
        raise HTTPException(400, "Keine Seiten ausgewählt")
    page = store.get_page(ids[0])
    if not page:
        raise HTTPException(404, "Seite nicht gefunden")
    sid = page["session_id"]
    sess = store.get_session(sid)
    if not sess:
        raise HTTPException(404, "Vorgang nicht gefunden")
    order = [p["id"] for p in sess["pages"]]
    chosen = [p for p in order if p in ids]

    # Eine einzelne Seite: eigenes Dokument, also Trenner davor und danach.
    if len(chosen) == 1:
        pid = chosen[0]
        idx = order.index(pid)
        with store._lock, store._conn() as con:  # noqa: SLF001 - single process
            if idx > 0:
                con.execute(
                    "INSERT OR IGNORE INTO splits (session_id, page_id) VALUES (?,?)", (sid, pid)
                )
            if idx + 1 < len(order):
                con.execute(
                    "INSERT OR IGNORE INTO splits (session_id, page_id) VALUES (?,?)",
                    (sid, order[idx + 1]),
                )
        store.push_history("split_add", "Trenner gesetzt", {"sid": sid, "page_id": pid})
        return {
            "pages": order,
            "splits": store.get_splits(sid),
            "reordered": False,
        }

    rest = [p for p in order if p not in ids]
    at = order.index(chosen[0])
    new_order = rest[:at] + chosen + rest[at:]
    store.push_history("reorder", "Seiten zusammengefügt", {"sid": sid, "before": order})
    store.reorder_pages(sid, new_order)

    with store._lock, store._conn() as con:  # noqa: SLF001 - single process
        for pid in chosen:
            con.execute("DELETE FROM splits WHERE page_id=?", (pid,))
        if chosen[0] != new_order[0]:
            con.execute(
                "INSERT OR IGNORE INTO splits (session_id, page_id) VALUES (?,?)", (sid, chosen[0])
            )
        idx = new_order.index(chosen[-1])
        if idx + 1 < len(new_order):
            con.execute(
                "INSERT OR IGNORE INTO splits (session_id, page_id) VALUES (?,?)",
                (sid, new_order[idx + 1]),
            )
    fresh = store.get_session(sid) or {"pages": []}
    return {
        "pages": [p["id"] for p in fresh["pages"]],
        "splits": store.get_splits(sid),
        "reordered": chosen != [p for p in order if p in ids],
    }


@app.get("/api/pages/pdf")
def pages_pdf(ids: str, download: int = 1) -> FileResponse:
    """Ausgewaehlte Seiten als ein PDF - derselbe Bauweg wie der Export."""
    try:
        page_ids = [int(x) for x in ids.split(",") if x.strip()]
    except ValueError:
        raise HTTPException(400, "Ungültige Seitenliste") from None
    if not page_ids:
        raise HTTPException(400, "Keine Seiten ausgewählt")
    first = store.get_page(page_ids[0])
    if not first:
        raise HTTPException(400, "Keine gültigen Seiten")
    sid = first["session_id"]

    def files_of(group: list[int]) -> list[tuple[Path, int]]:
        out = []
        for pid in group:
            page = store.get_page(pid)
            if page and not page["deleted"] and not page.get("disabled"):
                raw = store.session_dir(sid) / page["file"]
                out.append((deskew.apply(raw, float(page.get("skew") or 0)), page["rotation"]))
        return out

    groups = [g for g in _split_groups(sid, page_ids) if g] or [page_ids]
    name = time.strftime("Scan %Y-%m-%d %H.%M")
    disp = "attachment" if download else "inline"

    if len(groups) == 1:
        target = DATA_DIR / f"auswahl-{uuid.uuid4().hex[:8]}.pdf"
        target.write_bytes(build_pdf(files_of(groups[0])))
        return FileResponse(
            target,
            media_type="application/pdf",
            headers={"Content-Disposition": f'{disp}; filename="{name}.pdf"'},
            background=BackgroundTask(target.unlink, missing_ok=True),
        )

    target = DATA_DIR / f"auswahl-{uuid.uuid4().hex[:8]}.zip"
    sess = store.get_session(sid) or {}
    stamp = time.strftime(
        "Scan %Y-%m-%d %H.%M", time.localtime(sess.get("created") or time.time())
    )
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
        for index, group in enumerate(groups, start=1):
            files = files_of(group)
            if files:
                suffix = "" if index == 1 else f"_{index}"
                zf.writestr(f"{stamp}{suffix}.pdf", build_pdf(files))
    return FileResponse(
        target,
        media_type="application/zip",
        headers={"Content-Disposition": f'{disp}; filename="{name}.zip"'},
        background=BackgroundTask(target.unlink, missing_ok=True),
    )


@app.get("/api/sessions/{sid}")
def session(sid: str) -> dict:
    data = store.get_session(sid)
    if not data:
        raise HTTPException(404, "Sitzung nicht gefunden")
    data["busy"] = _scan_state["running"] and _scan_state["session"] == sid
    return data


@app.get("/api/sessions/{sid}/pages/{pid}/image")
def page_image(sid: str, pid: int) -> FileResponse:
    page = store.get_page(pid)
    if not page or page["session_id"] != sid:
        raise HTTPException(404, "Seite nicht gefunden")
    path = store.session_dir(sid) / page["file"]
    if not path.exists():
        raise HTTPException(404, "Datei fehlt")
    try:
        shown = deskew.apply(path, float(page.get("skew") or 0))
    except Exception as exc:  # noqa: BLE001 - lieber das Original als gar kein Bild
        tech_log(f"Begradigung Seite {pid} fehlgeschlagen: {exc}")
        shown = path
    return FileResponse(
        shown,
        media_type="image/jpeg",
        headers={"Cache-Control": "private, max-age=3600"},
    )


@app.post("/api/sessions")
def create_session(payload: dict = Body(default={})) -> dict:
    """Leeren Vorgang anlegen (fuer "Neuer Vorgang" in der Oberflaeche)."""
    source = str(payload.get("source") or "adf-duplex")
    try:
        resolution = int(payload.get("resolution") or 300)
    except (TypeError, ValueError):
        resolution = 300
    mode = str(payload.get("mode") or "Color")
    sid = store.create_session(source, resolution, mode)
    store.set_session(sid, "done", "0 Seiten")
    tech_log(f"Vorgang {sid} von Hand angelegt")
    return {"id": sid}


@app.post("/api/sessions/{sid}/detect-blank")
def detect_blank(sid: str) -> dict:
    """Leere Seiten in einem bestehenden Vorgang suchen und stilllegen."""
    sess = store.get_session(sid)
    if not sess:
        raise HTTPException(404, "Sitzung nicht gefunden")
    blank_ids = detect_session_blank(sid)
    return {"checked": len(sess["pages"]), "blank": blank_ids, "level": blank_level()}


@app.post("/api/pages/{pid}/disabled")
def set_page_disabled(pid: int, payload: dict = Body(...)) -> dict:
    """Seite stilllegen (leere Rueckseite) - sie bleibt erhalten."""
    page = store.get_page(pid)
    if not page:
        raise HTTPException(404, "Seite nicht gefunden")
    disabled = bool(payload.get("disabled"))
    store.set_page_disabled(pid, disabled)
    return {"id": pid, "disabled": disabled}


@app.post("/api/sessions/{sid}/detect-orient")
def detect_orient(sid: str) -> dict:
    """Querformat und Kopfstand in einem bestehenden Vorgang korrigieren."""
    sess = store.get_session(sid)
    if not sess:
        raise HTTPException(404, "Sitzung nicht gefunden")
    turned = detect_session_orient(sid)
    return {
        "checked": len(sess["pages"]),
        "turned": [{"id": pid, "delta": delta} for pid, delta in turned],
    }


@app.post("/api/pages/{pid}/orient")
def orient_page(pid: int) -> dict:
    """Eine Seite automatisch ausrichten (Querformat/Kopfstand)."""
    delta = auto_orient_page(pid)
    page = store.get_page(pid) or {}
    return {"id": pid, "delta": delta, "rotation": int(page.get("rotation") or 0)}


@app.post("/api/pages/{pid}/skew")
def set_skew(pid: int, payload: dict = Body(...)) -> dict:
    """Seite begradigen (Grad, positiv = gegen den Uhrzeigersinn)."""
    try:
        angle = float(payload.get("angle", 0))
    except (TypeError, ValueError):
        raise HTTPException(400, "Ungültiger Winkel") from None
    return set_page_skew(pid, angle)


@app.post("/api/pages/{pid}/skew-estimate")
def estimate_skew(pid: int) -> dict:
    """Schieflage nur messen, nichts speichern (fuer den Regler)."""
    page = store.get_page(pid)
    if not page:
        raise HTTPException(404, "Seite nicht gefunden")
    path = page_path(page)
    if not path.exists():
        raise HTTPException(404, "Datei fehlt")
    return {"id": pid, "skew": deskew.estimate(path)}


@app.post("/api/pages/{pid}/skew-auto")
def set_skew_auto(pid: int) -> dict:
    """Schieflage schaetzen und uebernehmen."""
    return {"id": pid, "skew": auto_skew_page(pid)}


@app.post("/api/sessions/{sid}/detect-skew")
def detect_skew(sid: str) -> dict:
    """Alle Seiten eines bestehenden Vorgangs begradigen."""
    sess = store.get_session(sid)
    if not sess:
        raise HTTPException(404, "Sitzung nicht gefunden")
    found = detect_session_skew(sid)
    return {
        "checked": len(sess["pages"]),
        "straight": [{"id": pid, "skew": angle} for pid, angle in found],
    }


@app.post("/api/pages/{pid}/rotate")
def rotate_page(pid: int, payload: dict = Body(...)) -> dict:
    page = store.get_page(pid)
    if not page:
        raise HTTPException(404, "Seite nicht gefunden")
    delta = int(payload.get("delta", 90))
    store.update_page(pid, rotation=(page["rotation"] + delta) % 360)
    return {"ok": True}


@app.delete("/api/pages/{pid}")
def delete_page(pid: int, drop_session: int = 0) -> dict:
    page = store.get_page(pid)
    if not page:
        raise HTTPException(404, "Seite nicht gefunden")
    sid = page["session_id"]
    store.delete_page(pid)
    store.push_history(
        "page_delete", "Seite gelöscht", {"sid": sid, "page_ids": [pid]},
    )
    removed = False
    if drop_session:
        sess = store.get_session(sid)
        if sess and not any(p["id"] for p in sess["pages"]):
            store.delete_session_soft(sid)
            store.push_history(
                "session_delete", "Vorgang gelöscht", {"sid": sid, "page_ids": []},
            )
            removed = True
    return {"ok": True, "session_deleted": removed}


@app.post("/api/sessions/{sid}/order")
def reorder(sid: str, payload: dict = Body(...)) -> dict:
    ids = [int(x) for x in payload.get("page_ids", [])]
    sess = store.get_session(sid)
    if not sess:
        raise HTTPException(404, "Vorgang nicht gefunden")
    before = [p["id"] for p in sess["pages"]]
    known = set(before)
    clean = [pid for pid in ids if pid in known]
    clean += [pid for pid in before if pid not in clean]
    if clean == before:
        return {"ok": True, "pages": before}
    store.push_history("reorder", "Reihenfolge geändert", {"sid": sid, "before": before})
    store.reorder(sid, clean)
    return {"ok": True, "pages": clean}


@app.post("/api/sessions/{sid}/split")
def split(sid: str, payload: dict = Body(...)) -> dict:
    groups = payload.get("groups") or []
    clean: list[list[int]] = []
    names: list[str] = []
    for group in groups:
        ids = [int(x) for x in (group.get("pages") or [])]
        if ids:
            clean.append(ids)
            names.append(str(group.get("name", "")))
    if not clean:
        raise HTTPException(400, "Keine Dokumente angegeben")
    docs = store.create_documents(sid, clean, names)
    return {"documents": docs}


def _document_pdf(did: int) -> tuple[Path, dict]:
    doc = store.get_document(did)
    if not doc:
        raise HTTPException(404, "Dokument nicht gefunden")
    pages = []
    for pid in doc["page_ids"]:
        page = store.get_page(pid)
        if page and not page["deleted"]:
            pages.append((store.session_dir(doc["session_id"]) / page["file"], page["rotation"]))
    if not pages:
        raise HTTPException(400, "Dokument hat keine Seiten")
    target = store.session_dir(doc["session_id"]) / f"doc-{did}.pdf"
    if not target.exists() or target.stat().st_mtime < max(
        p.stat().st_mtime for p, _ in pages if p.exists()
    ):
        target.write_bytes(build_pdf(pages))
    return target, doc


@app.patch("/api/documents/{did}")
def rename_document(did: int, payload: dict = Body(...)) -> dict:
    name = str(payload.get("name", "")).strip()
    if not name:
        raise HTTPException(400, "Name darf nicht leer sein")
    with store._lock, store._conn() as con:  # noqa: SLF001 - single-process app
        con.execute("UPDATE documents SET name=? WHERE id=?", (name[:120], did))
    return {"ok": True, "name": name[:120]}


@app.get("/api/documents/{did}/pdf")
def document_pdf(did: int, download: int = 0) -> FileResponse:
    path, doc = _document_pdf(did)
    safe = "".join(c if c.isalnum() or c in " -_" else "_" for c in doc["name"]).strip()
    headers = {"Content-Disposition": f'inline; filename="{safe or "dokument"}.pdf"'}
    if download:
        headers["Content-Disposition"] = f'attachment; filename="{safe or "dokument"}.pdf"'
    return FileResponse(path, media_type="application/pdf", headers=headers)


@app.post("/api/documents/{did}/export")
def export_document(did: int, payload: dict = Body(...)) -> dict:
    target = str(payload.get("target", ""))
    if target not in exporters.targets():
        raise HTTPException(400, "Ziel nicht konfiguriert")
    path, doc = _document_pdf(did)
    eid = store.add_export(did, target, "running")
    try:
        status, message = exporters.upload(target, path, doc["name"])
    except Exception as exc:  # noqa: BLE001
        status, message = "unknown", f"{type(exc).__name__}: {exc}"
    store.update_export(eid, status, message)
    return {"id": eid, "status": status, "message": message}


@app.get("/api/export-targets/check")
def check_targets() -> dict:
    return {
        "results": [
            {"id": key, "ok": exporters.check(key)[0], "info": exporters.check(key)[1]}
            for key in exporters.targets()
        ]
    }



# --------------------------------------------------------------------------
# Archiv-Einstellungen
# --------------------------------------------------------------------------
@app.get("/api/settings")
def get_settings() -> dict:
    s = store.all_settings()
    return {
        "paperless_url": s.get("paperless_url") or os.environ.get("PAPERLESS_URL", ""),
        "papra_url": s.get("papra_url") or os.environ.get("PAPRA_URL", ""),
        "papra_org_id": s.get("papra_org_id") or os.environ.get("PAPRA_ORG_ID", ""),
        # Tokens werden nie zurueckgegeben, nur ob einer hinterlegt ist.
        "has_api_key": bool(api_key()),
        "blank_level": blank_level(),
        "blank_auto": blank_auto(),
        "deskew_auto": deskew_auto(),
        "orient_auto": orient_auto(),
        # Scaneinstellungen gehoeren zum Geraet, nicht zum Browser:
        # auf dem Handy sollen dieselben Werte stehen wie am Rechner.
        "scan": scan_settings(),
        "has_paperless_token": bool(s.get("paperless_token") or os.environ.get("PAPERLESS_TOKEN")),
        "has_papra_token": bool(s.get("papra_token") or os.environ.get("PAPRA_TOKEN")),
        "targets": [
            {"id": key, "label": cfg["label"], "url": cfg["url"]}
            for key, cfg in exporters.targets().items()
        ],
    }


@app.post("/api/settings/api-key")
def create_api_key() -> dict:
    """Neuen Schluessel erzeugen - der alte wird sofort ungueltig."""
    key = "abz_" + uuid.uuid4().hex
    store.set_settings({"api_key": key})
    return {"api_key": key}


@app.delete("/api/settings/api-key")
def delete_api_key() -> dict:
    store.set_settings({"api_key": ""})
    return {"ok": True}


@app.put("/api/settings")
def put_settings(payload: dict = Body(...)) -> dict:
    values: dict[str, str] = {}
    if "blank_auto" in payload:
        values["blank_auto"] = "1" if payload.get("blank_auto") else "0"
    if "deskew_auto" in payload:
        values["deskew_auto"] = "1" if payload.get("deskew_auto") else "0"
    if "orient_auto" in payload:
        values["orient_auto"] = "1" if payload.get("orient_auto") else "0"
    scan = payload.get("scan")
    if isinstance(scan, dict):
        if scan.get("source") in SCAN_SOURCES:
            values["scan_source"] = scan["source"]
        if str(scan.get("resolution", "")).isdigit():
            values["scan_resolution"] = str(int(scan["resolution"]))
        if str(scan.get("mode") or "").lower() in ("color", "gray"):
            values["scan_mode"] = "Gray" if str(scan["mode"]).lower() == "gray" else "Color"
    if "blank_level" in payload:
        try:
            values["blank_level"] = str(max(1, min(10, int(payload["blank_level"]))))
        except (TypeError, ValueError):
            pass
    for key in ("paperless_url", "papra_url", "papra_org_id"):
        if key in payload:
            values[key] = str(payload.get(key) or "").strip()
    # Ein leeres Token-Feld bedeutet "unveraendert lassen", nicht "loeschen".
    for key in ("paperless_token", "papra_token"):
        if key in payload:
            token = str(payload.get(key) or "").strip()
            if token:
                values[key] = token
    if payload.get("clear_paperless_token"):
        values["paperless_token"] = ""
    if payload.get("clear_papra_token"):
        values["papra_token"] = ""
    store.set_settings(values)
    exporters.configure(store.all_settings())
    return get_settings()


@app.post("/api/settings/test")
def test_settings(payload: dict = Body(...)) -> dict:
    """Test a target with the values currently typed into the form.

    Wer Adresse und Token eingibt und sofort "testen" drueckt, hat noch nicht
    gespeichert. Deshalb ueberschreiben die Formularwerte die gespeicherten nur
    fuer diesen einen Aufruf.
    """
    target = str(payload.get("target", ""))
    saved = store.all_settings()
    override = {
        key: str(payload.get(key) or "").strip()
        for key in ("paperless_url", "paperless_token", "papra_url", "papra_token", "papra_org_id")
        if payload.get(key)
    }
    exporters.configure({**saved, **override})
    try:
        ok, info = exporters.check(target)
    finally:
        exporters.configure(saved)
    return {"target": target, "ok": ok, "info": info}


@app.post("/api/export/pages")
def export_pages(payload: dict = Body(...)) -> dict:
    """Ausgewaehlte Seiten als ein PDF direkt ins Archiv schicken."""
    target = str(payload.get("target", ""))
    if target not in exporters.targets():
        raise HTTPException(400, "Ziel nicht konfiguriert")
    ids = [int(x) for x in payload.get("page_ids", [])]
    if not ids:
        raise HTTPException(400, "Keine Seiten ausgewählt")
    first = store.get_page(ids[0])
    if not first:
        raise HTTPException(400, "Keine gültigen Seiten ausgewählt")
    sid = first["session_id"]

    def files_of(group: list[int]) -> list[tuple[Path, int]]:
        out = []
        for pid in group:
            page = store.get_page(pid)
            if page and not page["deleted"] and not page.get("disabled"):
                raw = store.session_dir(sid) / page["file"]
                out.append((deskew.apply(raw, float(page.get("skew") or 0)), page["rotation"]))
        return out

    groups = [g for g in _split_groups(sid, ids) if g] or [ids]
    sess_row = store.get_session(sid) or {}
    base = str(payload.get("name") or "").strip() or time.strftime(
        "Scan %Y-%m-%d %H.%M", time.localtime(sess_row.get("created") or time.time())
    )
    statuses = []
    for index, group in enumerate(groups, start=1):
        files = files_of(group)
        if not files:
            continue
        name = base if len(groups) == 1 else f"{base} {index}"
        tmp = DATA_DIR / f"export-{uuid.uuid4().hex[:10]}.pdf"
        tmp.write_bytes(build_pdf(files))
        try:
            status, message = exporters.upload(target, tmp, name)
        except Exception as exc:  # noqa: BLE001
            status, message = "unknown", f"{type(exc).__name__}: {exc}"
        finally:
            tmp.unlink(missing_ok=True)
        statuses.append((status, message))

    ok = bool(statuses) and all(s in ("accepted", "ok", "success") for s, _ in statuses)
    if ok:
        store.mark_pages_exported(ids)
    first_status = statuses[0][0] if statuses else "error"
    first_message = statuses[0][1] if statuses else "keine Seiten"
    summary = (
        f"{len(statuses)} Dokument(e) übertragen" if len(statuses) > 1 else first_message
    )
    return {
        "status": "accepted" if ok else first_status,
        "message": summary,
        "pages": len(ids),
        "documents": len(statuses),
        "target": target,
    }


# --------------------------------------------------------------------------
# static frontend
# --------------------------------------------------------------------------
@app.get("/api/log", include_in_schema=False)
def api_log(lines: int = 200) -> PlainTextResponse:
    """Technisches Protokoll der letzten Scans (nur fuer die Fehlersuche)."""
    if not LOG_FILE.exists():
        return PlainTextResponse("")
    text = LOG_FILE.read_text(errors="replace").splitlines()
    return PlainTextResponse("\n".join(text[-max(1, min(lines, 2000)):]) + "\n")


@app.get("/api/docs", include_in_schema=False)
def api_docs() -> RedirectResponse:
    return RedirectResponse("/docs")


app.mount("/assets", StaticFiles(directory=WEB_DIR / "assets"), name="assets")


def _build_stamp() -> str:
    """Aenderungszeit der Oberflaeche als Cache-Buster fuer die Assets."""
    newest = 0.0
    for path in [WEB_DIR / "index.html", *WEB_DIR.glob("assets/*")]:
        try:
            newest = max(newest, path.stat().st_mtime)
        except OSError:
            continue
    return str(int(newest))


@app.get("/")
def index() -> Response:
    stamp = _build_stamp()
    html = (WEB_DIR / "index.html").read_text()
    # Ohne Versionsparameter liefern Browser nach einem Update die alte
    # app.js aus dem Cache - genau daran ist die neue Oberflaeche gescheitert.
    html = re.sub(r'"/assets/([^"?]+)"', lambda mo: f'"/assets/{mo.group(1)}?v={stamp}"', html)
    response = Response(
        html,
        media_type="text/html",
        headers={"Cache-Control": "no-cache, must-revalidate"},
    )
    # Kennung der Oberflaeche: damit die Seite auch mit gesetztem API-Schluessel
    # weiterarbeiten kann, ohne den Schluessel im HTML zu offenbaren.
    response.set_cookie(
        UI_COOKIE, ui_secret(), httponly=True, samesite="lax", max_age=60 * 60 * 24 * 30
    )
    return response


@app.exception_handler(404)
def not_found(request, exc) -> JSONResponse:  # noqa: ANN001
    return JSONResponse({"detail": "Nicht gefunden"}, status_code=404)
