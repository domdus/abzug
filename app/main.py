"""Abzug - fast web scanning for eSCL/AirScan devices.

Single process, no JavaScript build step, no external queue. One scan job runs
at a time (the hardware cannot do more anyway); everything else is plain HTTP.
"""

from __future__ import annotations

import hashlib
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
from typing import Annotated

from fastapi import Body, FastAPI, HTTPException
from fastapi.responses import (
    FileResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    Response,
)
from starlette.background import BackgroundTask
from fastapi.staticfiles import StaticFiles

import blank as blankcheck
import deskew
import exporters
import ocr
import orient
import scanner
import splitai
from pdf import build_pdf
from store import Store

DATA_DIR = Path(os.environ.get("ABZUG_DATA", "/var/lib/abzug"))
WEB_DIR = Path(__file__).parent.parent / "web"

store = Store(DATA_DIR / "abzug.db", DATA_DIR / "sessions")
exporters.configure(store.all_settings())
# Der Scanner liest das aktive Geraet bei jedem Zugriff frisch aus der Datenbank.
scanner.settings_source = lambda: store.all_settings()
# Ein Neustart beendet jeden Lauf: alte "running"-Vorgaenge sind Geschichte.
store.fail_running_sessions("Abgebrochen (Neustart)")
store.fail_running_ai_runs("Abgebrochen (Neustart)")
app = FastAPI(
    title="abzug",
    version="1.2.2",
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


# --------------------------------------------------------------------------
# KI-Trennung: Einstellungen
# --------------------------------------------------------------------------
def ai_config() -> splitai.SplitConfig:
    """Bei jedem Aufruf frisch gelesen: Aenderungen wirken ohne Neustart."""
    return splitai.SplitConfig.from_settings(store.all_settings())


def _setting_or_env(key: str, var: str) -> str:
    raw = store.all_settings().get(key)
    if raw is None or str(raw).strip() == "":
        raw = os.environ.get(var, "")
    return str(raw or "").strip()


def ai_auto_export() -> bool:
    """Im Automatikmodus nach sicherem Ergebnis gleich exportieren (Standard an)."""
    raw = _setting_or_env("ai_auto_export", "ABZUG_AI_AUTO_EXPORT").lower()
    if not raw:
        return True
    return raw in ("1", "true", "yes", "on", "ja")


def ai_export_target() -> str | None:
    """Archiv fuer den automatischen Export.

    Welche Ziele die Oberflaeche ankreuzt, liegt im Browser - der Server
    weiss davon nichts. Deshalb eine eigene Einstellung; leer heisst "das
    erste eingerichtete Archiv" (Paperless vor Papra, wie in der Liste).
    """
    available = list(exporters.targets())
    wanted = _setting_or_env("ai_export_target", "ABZUG_AI_EXPORT_TARGET")
    if wanted in available:
        return wanted
    return available[0] if available else None


_AI_NAME_RE = re.compile(r"^[A-Za-z0-9._:/@+-]{1,200}$")
_OCR_LANG_RE = re.compile(r"^[A-Za-z_]{3,20}(\+[A-Za-z_]{3,20}){0,5}$")
AI_EXPORT_TARGETS = ("paperless", "papra")


def _ai_setting_values(payload: dict) -> dict[str, str]:
    """KI-Felder aus PUT /api/settings pruefen. Ungueltiges gibt HTTP 400.

    Ein leerer Wert loescht die gespeicherte Einstellung; dann gilt wieder
    die Umgebungsvariable bzw. der Standard.
    """
    values: dict[str, str] = {}

    def text(key: str) -> str:
        return str(payload.get(key) if payload.get(key) is not None else "").strip()

    if "ai_split_mode" in payload:
        mode = text("ai_split_mode").lower()
        if mode not in splitai.MODES:
            raise HTTPException(400, "KI-Trennung: Modus muss off, semi oder auto sein")
        values["ai_split_mode"] = mode
    if "ai_url" in payload:
        url = text("ai_url").rstrip("/")
        if url and not re.match(r"^https?://[^\s/]+(:\d+)?(/\S*)?$", url):
            raise HTTPException(400, "KI-Trennung: Adresse muss mit http:// oder https:// beginnen")
        values["ai_url"] = url
    for key, label in (("ai_model", "Modell"), ("ai_vision_model", "Bildmodell")):
        if key in payload:
            name = text(key)
            if name and not _AI_NAME_RE.match(name):
                raise HTTPException(400, f"KI-Trennung: ungültiger Name für {label}")
            values[key] = name
    if "ai_threshold" in payload:
        raw = text("ai_threshold").replace(",", ".")
        if raw:
            try:
                value = float(raw)
            except ValueError:
                raise HTTPException(400, "KI-Trennung: Schwelle ist keine Zahl") from None
            if not 0.5 <= value <= 1.0:
                raise HTTPException(400, "KI-Trennung: Schwelle muss zwischen 0.5 und 1.0 liegen")
            raw = f"{value:.2f}"
        values["ai_threshold"] = raw
    if "ai_num_ctx" in payload:
        raw = text("ai_num_ctx")
        if raw:
            if not raw.isdigit() or not 1024 <= int(raw) <= 131072:
                raise HTTPException(400, "KI-Trennung: Kontext muss 1024 bis 131072 sein")
            raw = str(int(raw))
        values["ai_num_ctx"] = raw
    if "ai_timeout" in payload:
        raw = text("ai_timeout").replace(",", ".")
        if raw:
            try:
                value = float(raw)
            except ValueError:
                raise HTTPException(400, "KI-Trennung: Zeitlimit ist keine Zahl") from None
            if not 5 <= value <= 900:
                raise HTTPException(400, "KI-Trennung: Zeitlimit muss 5 bis 900 Sekunden sein")
            raw = str(int(value)) if value == int(value) else str(value)
        values["ai_timeout"] = raw
    if "ocr_lang" in payload:
        lang = text("ocr_lang")
        if lang and not _OCR_LANG_RE.match(lang):
            raise HTTPException(400, "Texterkennung: Sprache wie deu+eng angeben")
        values["ocr_lang"] = lang
    if "ai_auto_export" in payload:
        values["ai_auto_export"] = "1" if payload.get("ai_auto_export") else "0"
    if "ai_export_target" in payload:
        target = text("ai_export_target")
        if target and target not in AI_EXPORT_TARGETS:
            raise HTTPException(400, "KI-Trennung: Exportziel muss paperless oder papra sein")
        values["ai_export_target"] = target
    return values


def ai_settings_view() -> dict:
    """Wirksame Werte (gespeichert, sonst Umgebung, sonst Standard)."""
    cfg = ai_config()
    return {
        "ai_split_mode": cfg.mode,
        "ai_url": cfg.url,
        "ai_model": cfg.model,
        "ai_threshold": cfg.threshold,
        "ai_vision_model": cfg.vision_model or "",
        "ai_num_ctx": cfg.num_ctx,
        "ai_timeout": cfg.timeout,
        "ocr_lang": cfg.ocr_lang,
        "ai_auto_export": ai_auto_export(),
        "ai_export_target": _setting_or_env("ai_export_target", "ABZUG_AI_EXPORT_TARGET"),
        "ocr_available": ocr.available(),
    }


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


def pdf_pages(page_ids: list[int]) -> list[tuple[Path, int]]:
    """Seiten fuer ein PDF: (Datei, Drehung) in der gegebenen Reihenfolge.

    Einziger Bauweg fuer Auswahl-Download, Archiv-Export und Dokument-PDF:
    geloeschte und stillgelegte Seiten fehlen, schiefe Seiten kommen
    begradigt. Jede Seite liegt im Ordner ihres eigenen Vorgangs.
    """
    out: list[tuple[Path, int]] = []
    for pid in page_ids:
        page = store.get_page(int(pid))
        if not page or page["deleted"] or page.get("disabled"):
            continue
        raw = page_path(page)
        try:
            shown = deskew.apply(raw, float(page.get("skew") or 0))
        except Exception as exc:  # noqa: BLE001 - lieber gerade nicht als gar nicht
            tech_log(f"Begradigung Seite {pid} fuer PDF fehlgeschlagen: {exc}")
            shown = raw
        out.append((shown, int(page["rotation"] or 0)))
    return out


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
    return await call_next(request)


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
    """Vollstaendige SANE-Adresse des aktiven Geraets (z. B. airscan:e0:ET-3950).

    Massgeblich ist die ID aus airscan.conf, nicht der Anzeigename; siehe
    scanner.sane_device() und resolve_sane_id() zur Rolle von ABZUG_DEVICE.
    """
    return scanner.sane_device()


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

    analyse = False
    try:
        result = scanner.scan(
            target_dir=run_dir,
            source=source,
            resolution=resolution,
            mode=mode,
            max_pages=max_pages,
            device=_device_arg(),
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
        store.set_session(sid, "error", _short(text))
        shutil.rmtree(run_dir, ignore_errors=True)
    else:
        total = before + result["pages"]
        if (stop is not None and stop.is_set()) or result.get("aborted"):
            tech_log(f"Scan abgebrochen: {total} Seite(n) behalten")
            has = len((store.get_session(sid) or {}).get("pages") or [])
            if has:
                store.set_session(sid, "done", f"Abgebrochen – {has} Seite" + ("n" if has != 1 else ""))
            else:
                store.set_session(sid, "done", "Abgebrochen")
                if new_session:
                    store.delete_session_soft(sid)
            shutil.rmtree(run_dir, ignore_errors=True)
            with _scan_lock:
                _scan_state.update({"running": False, "session": None, "handle": None, "stop": None})
            return
        tech_log(f"Scan beendet: {result['pages']} Seite(n) in diesem Lauf, {total} gesamt")
        if total and orient_auto():
            store.set_session(sid, "running", "Ausrichtung wird geprüft")
            gedreht = detect_session_orient(sid)
            tech_log(f"Ausrichtung nach dem Scan: {len(gedreht)} Seite(n)")
        if total and deskew_auto():
            store.set_session(sid, "running", "Seiten werden begradigt")
            gerade = detect_session_skew(sid)
            tech_log(f"Begradigung nach dem Scan: {len(gerade)} Seite(n)")
        if total and blank_auto():
            store.set_session(sid, "running", "Leere Seiten werden geprüft")
            found = detect_session_blank(sid)
            tech_log(f"Leerpruefung nach dem Scan: {len(found)} leere Seite(n)")
        has_pages = len((store.get_session(sid) or {}).get("pages") or [])
        error = result.get("error")
        if error:
            # Ein Fehler bleibt sichtbar - auch ohne Seiten. Vorher wurde ein
            # leerer Vorgang ausgeblendet und blieb mit der letzten
            # Zwischenmeldung ("Scanner arbeitet noch") auf "running" stehen.
            tech_log(f"Scan fehlgeschlagen: {error}")
            if result["pages"]:
                n = result["pages"]
                error = f"{error} – {n} Seite{'n' if n != 1 else ''} gescannt"
            store.set_session(sid, "error", _short(error))
        elif has_pages == 0:
            # Nichts gescannt und kein Fehler (Einzug leer): einen eigens
            # angelegten Vorgang nur ausblenden, nie hart loeschen - so
            # sammeln sich keine leeren Eintraege. Ein bestehender Vorgang,
            # an den angehaengt werden sollte, bleibt.
            store.set_session(sid, "done", "Kein Papier im Einzug")
            if new_session:
                store.delete_session_soft(sid)
                tech_log("Vorgang ohne Seiten ausgeblendet (weich)")
        elif total == 0:
            # Seiten sind da, nur die Zaehlung meldet nichts: Vorgang behalten.
            store.set_session(sid, "done", f"{has_pages} Seiten")
            tech_log(f"Zaehlung unplausibel, {has_pages} Seite(n) im Vorgang")
        else:
            store.set_session(sid, "done", "1 Seite" if total == 1 else f"{total} Seiten")
        shutil.rmtree(run_dir, ignore_errors=True)
        # KI-Trennung erst nach der Leerpruefung (sie braucht "blank") und
        # nur, wenn es Seiten und keinen Scanfehler gibt.
        analyse = bool(has_pages) and not result["error"] and ai_config().enabled
    finally:
        with _scan_lock:
            _scan_state.update({"running": False, "session": None, "handle": None, "stop": None})
    # Erst jetzt, mit freigegebenem Scanner: die Analyse dauert Minuten, der
    # naechste Stapel soll nicht darauf warten.
    if analyse:
        start_ai_split(sid, apply=True, restart=True)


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
    if not name or not url:
        raise HTTPException(400, "Name und Adresse sind erforderlich")
    dev_id = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-") or "scanner"
    items = [d for d in _devices() if d["id"] != dev_id]
    items.append({"id": dev_id, "name": name, "url": url})
    err = _save_devices(items)
    if not _active_id():
        store.set_settings({"active_device": dev_id})
    return {"devices": _devices(), "active": _active_id(), "warn": err}


# Muss vor PUT /api/devices/{dev_id} stehen: sonst landet "active" dort als
# Geraete-ID und der Wechsel scheitert mit "Name und Adresse sind erforderlich".
@app.put("/api/devices/active")
def set_active(payload: dict = Body(...)) -> dict:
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
    dev = scanner.active_device()
    caps = scanner.source_caps(url=dev["url"], timeout=4.0) if dev["url"] else None
    return {
        "device": dev["id"],
        "known": caps is not None,
        "sources": [key for key in scanner.SOURCES if caps and key in caps] if caps else None,
    }


@app.put("/api/devices/{dev_id}")
def update_device(dev_id: str, payload: dict = Body(...)) -> dict:
    name = str(payload.get("name") or "").strip()
    url = str(payload.get("url") or "").strip().rstrip("/")
    if not name or not url:
        raise HTTPException(400, "Name und Adresse sind erforderlich")
    items = _devices()
    if not any(d["id"] == dev_id for d in items):
        raise HTTPException(404, "Gerät nicht gefunden")
    for dev in items:
        if dev["id"] == dev_id:
            dev["name"], dev["url"] = name, url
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
    dev = scanner.active_device()
    state = scanner.state()
    state["device"] = dev["name"] or dev["sane"]
    return {"scanner": state, "busy": _scan_state["running"], "session": _scan_state["session"]}


@app.get("/api/targets")
def targets() -> dict:
    out = []
    for key, cfg in exporters.targets().items():
        out.append({"id": key, "label": cfg["label"], "url": cfg["url"]})
    return {"targets": out}


@app.post("/api/scan")
def start_scan(payload: dict = Body(...)) -> dict:
    global _scan_state
    with _scan_lock:
        if _scan_state["running"]:
            raise HTTPException(409, "Es läuft bereits ein Scanvorgang")
        # Sperrt das Gerät: nicht drauflosscannen, sonst entsteht ein weiterer
        # haengender Auftrag, der nur per Aus/Ein verschwindet.
        info = scanner.state()
        if info.get("state") and info["state"] != "Idle":
            raise HTTPException(
                409,
                f"Der Drucker arbeitet noch oder blockiert (Status: {info['state']}, "
                f"{info.get('jobs', 0)} Auftrag/Aufträge). Gerät einmal aus- und "
                "einschalten, dann erneut versuchen.",
            )
        source = str(payload.get("source", "flatbed"))
        if source not in scanner.SOURCES:
            raise HTTPException(400, f"Unbekannte Quelle: {source}")
        # Schon bekannt, dass das Geraet die Quelle nicht hat: gar nicht erst
        # anlegen. Unbekannt -> der Scan prueft nach dem Aufwecken selbst.
        try:
            scanner.check_source(source, scanner.cached_source_caps())
        except scanner.UnsupportedSource as exc:
            raise HTTPException(400, str(exc)) from None
        try:
            resolution = int(payload.get("resolution", 300))
        except (TypeError, ValueError):
            resolution = 0
        if resolution not in (150, 200, 300, 600):
            raise HTTPException(400, "Auflösung muss 150/200/300/600 sein")
        mode = str(payload.get("mode", "Color"))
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
    page = store.get_page(pid)
    # Eine Seite aus einem anderen Vorgang wuerde einen Trenner anlegen, den
    # keine Ansicht zeigt und kein Export beachtet.
    if not page or page["session_id"] != sid:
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
    elif kind in ("split_add", "split_remove"):
        # Aeltere Eintraege (Zusammenfuehren einer Einzelseite bis 1.2.2) tragen
        # "page_id" statt "page_ids" - beide Formen muessen sich zuruecknehmen
        # lassen, sonst endet das Rueckgaengig in einem KeyError (HTTP 500).
        ids = data.get("page_ids")
        if ids is None:
            ids = [data["page_id"]] if data.get("page_id") is not None else []
        for pid in ids:
            store.set_split(sid, int(pid), kind == "split_remove")
    elif kind == "reorder":
        store.reorder(sid, data["before"])
        # Zusammenfuehren mehrerer Seiten aendert auch Trenner; die betroffenen
        # stehen im Eintrag. Aeltere Eintraege kennen nur die Reihenfolge.
        for pid in data.get("splits_added") or []:
            store.set_split(sid, int(pid), False)
        for pid in data.get("splits_removed") or []:
            store.set_split(sid, int(pid), True)
    elif kind in ("ai_accept", "ai_reject", "ai_move"):
        _undo_ai(data)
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
    if not chosen:
        # Nur geloeschte Seiten gewaehlt: vorher IndexError (HTTP 500).
        raise HTTPException(404, "Seite nicht gefunden")

    # Eine einzelne Seite: eigenes Dokument, also Trenner davor und danach.
    if len(chosen) == 1:
        pid = chosen[0]
        idx = order.index(pid)
        wanted = []
        if idx > 0:
            wanted.append(pid)
        if idx + 1 < len(order):
            wanted.append(order[idx + 1])
        # Nur die wirklich neuen Trenner merken: ein schon vorhandener darf beim
        # Rueckgaengig nicht mit verschwinden.
        existing = set(store.get_splits(sid))
        added = [p for p in wanted if p not in existing]
        with store._lock, store._conn() as con:  # noqa: SLF001 - single process
            for split_pid in added:
                con.execute(
                    "INSERT OR IGNORE INTO splits (session_id, page_id) VALUES (?,?)",
                    (sid, split_pid),
                )
        if added:
            store.push_history("split_add", "Trenner gesetzt", {"sid": sid, "page_ids": added})
        return {
            "pages": order,
            "splits": store.get_splits(sid),
            "reordered": False,
        }

    rest = [p for p in order if p not in ids]
    at = order.index(chosen[0])
    new_order = rest[:at] + chosen + rest[at:]

    # Zielzustand der Trenner: innerhalb der Auswahl keiner, davor und danach je
    # einer. Gemerkt wird, was sich wirklich aendert - nur so stellt Rueckgaengig
    # die alten Trenner wieder her, ohne spaetere Aenderungen zu ueberschreiben.
    before = set(store.get_splits(sid))
    after = before - set(chosen)
    if chosen[0] != new_order[0]:
        after.add(chosen[0])
    idx = new_order.index(chosen[-1])
    if idx + 1 < len(new_order):
        after.add(new_order[idx + 1])
    added = sorted(after - before)
    removed = sorted(before - after)

    store.push_history(
        "reorder",
        "Seiten zusammengefügt",
        {"sid": sid, "before": order, "splits_added": added, "splits_removed": removed},
    )
    store.reorder_pages(sid, new_order)
    with store._lock, store._conn() as con:  # noqa: SLF001 - single process
        for pid in removed:
            con.execute("DELETE FROM splits WHERE session_id=? AND page_id=?", (sid, pid))
        for pid in added:
            con.execute(
                "INSERT OR IGNORE INTO splits (session_id, page_id) VALUES (?,?)", (sid, pid)
            )
    fresh = store.get_session(sid) or {"pages": []}
    return {
        "pages": [p["id"] for p in fresh["pages"]],
        "splits": store.get_splits(sid),
        # Vorher verglich das die Auswahl mit sich selbst und war immer False.
        "reordered": new_order != order,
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

    groups = [g for g in _split_groups(sid, page_ids) if g] or [page_ids]
    name = time.strftime("Scan %Y-%m-%d %H.%M")
    disp = "attachment" if download else "inline"

    # Gruppen ohne aktive Seite (alles stillgelegt) fallen weg; bleibt nichts,
    # gab es vorher ein PDF ohne Seiten, das kein Betrachter oeffnet.
    built = [files for files in (pdf_pages(g) for g in groups) if files]
    if not built:
        raise HTTPException(400, "Alle ausgewählten Seiten sind stillgelegt")

    if len(built) == 1:
        target = DATA_DIR / f"auswahl-{uuid.uuid4().hex[:8]}.pdf"
        target.write_bytes(build_pdf(built[0]))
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
        for index, files in enumerate(built, start=1):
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
    # Derselbe Bauweg wie Auswahl und Export: stillgelegte Seiten fehlen,
    # schiefe kommen begradigt (vorher beides ignoriert).
    pages = pdf_pages(doc["page_ids"])
    if not pages:
        raise HTTPException(400, "Dokument hat keine Seiten")
    # Zwischengespeichert wird nach Inhalt, nicht nach Dateialter: Drehen,
    # Begradigen oder Stilllegen aendert keine Bilddatei, wohl aber das PDF.
    sig = hashlib.sha1(
        json.dumps(
            [[str(p), rot, p.stat().st_mtime if p.exists() else 0] for p, rot in pages]
        ).encode()
    ).hexdigest()[:12]
    folder = store.session_dir(doc["session_id"])
    target = folder / f"doc-{did}-{sig}.pdf"
    if not target.exists():
        for old in [folder / f"doc-{did}.pdf", *folder.glob(f"doc-{did}-*.pdf")]:
            old.unlink(missing_ok=True)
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
# KI-Trennung: Analyse, Vorschlaege, Anwenden
# --------------------------------------------------------------------------
# Austauschbar fuer Tests (kein Netz, kein Tesseract): Transport fuer den
# Ollama-Client und die Funktion, die den Volltext einer Seite liefert.
ai_transport: splitai.Transport | None = None
ai_page_text = ocr.page_text

_ai_lock = threading.Lock()
# sid -> {"stop": Event, "thread": Thread, "again": bool|None}
_ai_jobs: dict[str, dict] = {}


def ai_running(sid: str) -> bool:
    with _ai_lock:
        job = _ai_jobs.get(sid)
        return bool(job and job["thread"].is_alive())


def start_ai_split(sid: str, apply: bool = False, restart: bool = False) -> bool:
    """Analyse eines Vorgangs im Hintergrund starten.

    ``apply``: im Automatikmodus bei sicherem Ergebnis selbst trennen (und
    ggf. exportieren) - nur nach einem Scan, nie auf Knopfdruck. Laeuft
    schon eine Analyse, wird sie mit ``restart`` abgebrochen und danach neu
    gestartet (neue Seiten angehaengt), sonst gibt es ``False``.
    """
    with _ai_lock:
        job = _ai_jobs.get(sid)
        if job and job["thread"].is_alive():
            if not restart:
                return False
            job["again"] = bool(apply or job.get("again"))
            job["stop"].set()
            return True
        stop = threading.Event()
        store.start_ai_run(sid, ai_config().mode)
        thread = threading.Thread(
            target=_ai_worker, args=(sid, stop, apply), daemon=True, name=f"ai-split-{sid}"
        )
        _ai_jobs[sid] = {"stop": stop, "thread": thread, "again": None}
        thread.start()
    return True


def _page_signature(sess: dict | None) -> list[tuple]:
    """Was die Vorschlaege voraussetzen: Reihenfolge und Lage der Seiten."""
    return [
        (p["id"], int(p.get("rotation") or 0), float(p.get("skew") or 0))
        for p in (sess or {}).get("pages") or []
    ]


def _ai_worker(sid: str, stop: threading.Event, apply: bool) -> None:
    try:
        _ai_analyse(sid, stop, apply)
    except Exception as exc:  # noqa: BLE001 - Analyse darf nie den Dienst stoeren
        tech_log(f"KI-Trennung {sid}: {type(exc).__name__}: {exc}")
        store.update_ai_run(
            sid, state="error", message=f"Analyse fehlgeschlagen: {type(exc).__name__}",
            finished=time.time(),
        )
    finally:
        with _ai_lock:
            job = _ai_jobs.get(sid)
            again = job.get("again") if job and job["stop"] is stop else None
            if job and job["stop"] is stop:
                _ai_jobs.pop(sid, None)
        if again is not None:
            start_ai_split(sid, apply=again)


def _ai_texts(sid: str, pages: list[dict], cfg: splitai.SplitConfig,
              stop: threading.Event) -> dict[int, str | None] | None:
    """Volltext aller Seiten, drei gleichzeitig (wie die Ausrichtung).

    ``None`` als Ergebnis heisst: abgebrochen.
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed

    texts: dict[int, str | None] = {}
    store.update_ai_run(sid, phase="ocr", progress=0, total=len(pages), message="Texterkennung")

    def read(page: dict) -> str | None:
        if stop.is_set():
            return None
        try:
            return ai_page_text(store, page, cfg.ocr_lang)
        except Exception as exc:  # noqa: BLE001 - eine Seite ohne Text ist kein Abbruch
            tech_log(f"KI-Trennung Seite {page['id']}: Texterkennung {type(exc).__name__}: {exc}")
            return None

    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {pool.submit(read, page): page["id"] for page in pages}
        for done, fut in enumerate(as_completed(futures), start=1):
            texts[futures[fut]] = fut.result()
            store.update_ai_run(sid, progress=done)
            if stop.is_set():
                for rest in futures:
                    rest.cancel()
                break
    return None if stop.is_set() else texts


def _ai_ask(cfg: splitai.SplitConfig, hints: list[str]) -> splitai.Ask:
    """Ollama fragen - oder, wenn es nicht antwortet, sofort ablehnen.

    Ein kurzer Ping vorab spart bei einem abgeschalteten Rechner das volle
    Zeitlimit; die Vorschlaege kommen dann nur aus den Regeln.
    """
    client = splitai.OllamaClient.from_config(cfg, transport=ai_transport)
    ok, info = client.ping([cfg.model])
    if not ok:
        hints.append(f"KI nicht erreichbar – nur Regeln ({info})")
        tech_log(f"KI-Trennung: Ollama {cfg.url}: {info}")

        def unavailable(_prompt: dict, _images: list[str] | None = None) -> str:
            raise splitai.OllamaError(info)

        return unavailable
    if cfg.vision_model:
        vok, vinfo = client.ping([cfg.vision_model])
        if not vok:
            hints.append(f"Bildmodell nicht verfügbar ({vinfo})")
            cfg.vision_model = None
    return splitai.default_ask(cfg, client)


def _ai_analyse(sid: str, stop: threading.Event, apply: bool) -> None:
    cfg = ai_config()
    sess = store.get_session(sid)
    if not sess:
        store.update_ai_run(sid, state="error", message="Vorgang nicht gefunden", finished=time.time())
        return
    pages = sess["pages"]
    signature = _page_signature(sess)
    hints: list[str] = []
    tech_log(f"KI-Trennung {sid}: {len(pages)} Seite(n), Modus {cfg.mode}")

    texts = _ai_texts(sid, pages, cfg, stop)
    if texts is None:
        store.update_ai_run(sid, state="cancelled", message="Abgebrochen", finished=time.time())
        return
    readable = [p for p in pages if not p.get("blank")]
    if readable and all(texts.get(p["id"]) is None for p in readable):
        hints.append("Keine Texterkennung (tesseract-ocr, tesseract-ocr-deu installiert?)")

    total = max(0, len(pages) - 1)
    store.update_ai_run(sid, phase="suggest", progress=0, total=total,
                        message="Trennstellen werden gesucht")
    ask = _ai_ask(cfg, hints) if total else (lambda _p, _i=None: None)
    inputs = [
        {
            "id": p["id"],
            "text": texts.get(p["id"]),
            "blank": bool(p.get("blank")),
            "image": str(page_path(p)),
            "rotation": int(p.get("rotation") or 0),
            "skew": float(p.get("skew") or 0),
        }
        for p in pages
    ]
    result = splitai.suggest(
        inputs, cfg, ask=ask, duplex=splitai.session_duplex(sess),
        progress=lambda step, _total: store.update_ai_run(sid, progress=step),
        cancel=stop, log=tech_log,
    )
    if result.error and not any(h.startswith("KI nicht erreichbar") for h in hints):
        hints.append(f"KI nicht erreichbar – nur Regeln ({result.error})")

    fresh = store.get_session(sid)
    changed = _page_signature(fresh) != signature
    store.save_suggestions(sid, result.suggestions, state="stale" if changed else "pending")
    # Was schon als Trenner gesetzt ist, ist schon entschieden.
    present = set(store.get_splits(sid))
    store.set_suggestion_states(sid, {
        s["page_id"]: "accepted"
        for s in result.suggestions
        if not changed and s["boundary"] is True and s["page_id"] in present
    })
    boundaries = len(result.boundaries)
    review = sum(1 for s in result.suggestions if s.get("check") or s.get("conflict"))
    fields: dict = {
        "state": "cancelled" if result.cancelled else "done",
        "auto_ok": result.auto_ok and not changed,
        "llm_calls": result.llm_calls,
        "separators": result.separators,
        "stale": changed,
        "hint": " · ".join(hints) or None,
        "progress": total,
    }
    if result.cancelled:
        fields["message"] = "Abgebrochen"
    elif changed:
        fields["message"] = "Seiten wurden während der Analyse geändert – bitte neu berechnen"
    elif review:
        fields["message"] = f"{boundaries} Trennstelle(n) vorgeschlagen, {review} zu prüfen"
    else:
        fields["message"] = f"{boundaries} Trennstelle(n) vorgeschlagen"
    tech_log(
        f"KI-Trennung {sid}: {boundaries} Grenze(n), {review} pruefen, "
        f"{result.llm_calls} Modellanfrage(n), auto_ok={result.auto_ok}, geaendert={changed}"
    )

    if apply and cfg.mode == "auto" and fields["auto_ok"] and not result.cancelled:
        applied = _ai_apply(
            sid, [s for s in store.get_suggestions(sid) if s["state"] == "pending"],
            result.separators, "KI-Trenner automatisch gesetzt",
        )
        fields["auto_applied"] = len(applied["page_ids"])
        fields["message"] = (
            f"{len(applied['page_ids'])} Trenner automatisch gesetzt"
            + (f", {len(applied['disabled'])} Trennblatt/-blätter stillgelegt" if applied["disabled"] else "")
        )
        if ai_auto_export():
            fields.update(_ai_export(sid))
    fields["finished"] = time.time()
    store.update_ai_run(sid, **fields)


def _ai_export(sid: str) -> dict:
    """Nach sicherer Trennung an das eingestellte Archiv senden."""
    target = ai_export_target()
    if not target:
        return {"hint": "Kein Archiv eingerichtet – nicht exportiert"}
    sess = store.get_session(sid) or {"pages": []}
    ids = [p["id"] for p in sess["pages"] if not p.get("exported")]
    if not ids:
        return {}
    res = _export_ids(sid, ids, target)
    label = (exporters.targets().get(target) or {}).get("label", target)
    tech_log(f"KI-Trennung {sid}: Export nach {target}: {res['status']} {res['message']}")
    out: dict = {"exported": res["accepted"]}
    if res["status"] == "accepted":
        out["message"] = f"{res['documents']} Dokument(e) nach {label} exportiert"
    else:
        out["hint"] = f"Export nach {label} unsicher: {res['message']}"
    return out


def _certain(item: dict, threshold: float) -> bool:
    """Wie ``splitai._certain``, aber fuer gespeicherte Vorschlaege."""
    if item["boundary"] is None or item["needs_review"] or item["conflict"]:
        return False
    return item["source"] == "rule" or float(item["confidence"]) >= threshold


def _ai_apply(sid: str, items: list[dict], separators: list[int], label: str,
              kind: str = "ai_accept") -> dict:
    """Vorschlaege uebernehmen: Trenner setzen, Trennblaetter stilllegen.

    Alles landet in *einem* Verlaufseintrag, damit ein Rueckgaengig genau
    diesen Schritt zuruecknimmt - auch die stillgelegten Trennblaetter.
    Ein schon vorhandener Trenner oder eine schon stillgelegte Seite wird
    nicht mitgemerkt und bleibt beim Rueckgaengig, wie sie war.
    """
    existing = set(store.get_splits(sid))
    pages = {p["id"]: p for p in (store.get_session(sid) or {}).get("pages") or []}
    added: list[int] = []
    disabled: list[int] = []
    states: dict[int, str] = {}
    for item in items:
        pid = int(item["page_id"])
        states[pid] = item["state"]
        if item["boundary"] is not False and pid not in existing and pid not in added:
            added.append(pid)
    for pid in separators:
        page = pages.get(int(pid))
        if page and not page.get("disabled") and int(pid) not in disabled:
            disabled.append(int(pid))
    for pid in added:
        store.set_split(sid, pid, True)
    for pid in disabled:
        store.set_page_disabled(pid, True)
    store.set_suggestion_states(sid, {pid: "accepted" for pid in states})
    # Nochmals bestaetigt, ohne dass sich etwas aendert: kein leerer Verlaufseintrag.
    if added or disabled or any(v != "accepted" for v in states.values()):
        store.push_history(kind, label, {
            "sid": sid, "page_ids": added, "removed": [], "disabled": disabled,
            "states": {str(k): v for k, v in states.items()},
        })
    return {"page_ids": added, "disabled": disabled}


def _separators_before(sid: str, pid: int) -> list[int]:
    """Trennblatt-Seiten unmittelbar vor ``pid`` (gehoeren zu dieser Grenze)."""
    run = store.get_ai_run(sid) or {}
    seps = set(run.get("separators") or [])
    order = [p["id"] for p in (store.get_session(sid) or {}).get("pages") or []]
    if pid not in order:
        return []
    out = []
    for other in reversed(order[: order.index(pid)]):
        if other not in seps:
            break
        out.append(other)
    return out


def _undo_ai(data: dict) -> None:
    sid = data.get("sid")
    for pid in data.get("page_ids") or []:
        store.set_split(sid, int(pid), False)
    for pid in data.get("removed") or []:
        store.set_split(sid, int(pid), True)
    for pid in data.get("disabled") or []:
        store.set_page_disabled(int(pid), False)
    store.set_suggestion_states(sid, {int(k): v for k, v in (data.get("states") or {}).items()})


def _session_or_404(sid: str) -> dict:
    sess = store.get_session(sid)
    if not sess:
        raise HTTPException(404, "Vorgang nicht gefunden")
    return sess


@app.post("/api/sessions/{sid}/ai-split")
def ai_split(sid: str) -> dict:
    """Trennstellen vorschlagen lassen (Texterkennung, Regeln, Sprachmodell).

    Laeuft im Hintergrund; den Fortschritt liefert ``GET /api/sessions/{sid}``
    unter ``ai``. Auf Knopfdruck wird nie automatisch getrennt oder
    exportiert - das tut nur der Automatikmodus direkt nach einem Scan.
    """
    _session_or_404(sid)
    if not ai_config().enabled:
        raise HTTPException(409, "KI-Trennung ist ausgeschaltet (Einstellungen)")
    if _scan_state["running"] and _scan_state["session"] == sid:
        raise HTTPException(409, "In diesen Vorgang wird gerade gescannt")
    if not start_ai_split(sid, apply=False):
        raise HTTPException(409, "Die Analyse läuft bereits")
    return {"started": True, "ai": store.get_ai_run(sid)}


@app.post("/api/sessions/{sid}/ai-split/cancel")
def ai_split_cancel(sid: str) -> dict:
    with _ai_lock:
        job = _ai_jobs.get(sid)
        if not job or not job["thread"].is_alive():
            return {"cancelled": False, "ai": store.get_ai_run(sid)}
        job["again"] = None
        job["stop"].set()
    tech_log(f"KI-Trennung {sid}: vom Benutzer abgebrochen")
    return {"cancelled": True, "ai": store.get_ai_run(sid)}


def _suggestion_response(sid: str) -> dict:
    sess = store.get_session(sid) or {}
    return {
        "splits": sess.get("splits", []),
        "suggestions": sess.get("suggestions", []),
        "pages": sess.get("pages", []),
        "ai": sess.get("ai"),
    }


@app.post("/api/sessions/{sid}/suggestions/accept-all")
def accept_all_suggestions(sid: str) -> dict:
    """Alle sicheren Vorschlaege uebernehmen (Regeln und Modell ab Schwelle)."""
    _session_or_404(sid)
    if ai_running(sid):
        raise HTTPException(409, "Die Analyse läuft noch")
    run = store.get_ai_run(sid)
    if not run:
        raise HTTPException(404, "Keine Vorschläge vorhanden")
    if run["stale"]:
        raise HTTPException(409, "Vorschläge sind veraltet – bitte neu berechnen")
    threshold = ai_config().threshold
    items = [s for s in store.get_suggestions(sid) if s["state"] == "pending"]
    sure = [s for s in items if _certain(s, threshold)]
    sure_ids = {s["page_id"] for s in sure}
    rows = {s["page_id"]: s for s in store.get_suggestions(sid)}
    # Trennblaetter nur, wenn ihr eigener Vorschlag sicher ist; das Blatt am
    # Stapelanfang hat keinen Vorschlag (davor gibt es keinen Uebergang).
    seps = [
        pid for pid in run["separators"]
        if pid in sure_ids or (pid not in rows)
    ]
    applied = _ai_apply(sid, sure, seps, "KI-Trenner übernommen")
    return {"applied": len(applied["page_ids"]), "disabled": applied["disabled"],
            **_suggestion_response(sid)}


@app.post("/api/sessions/{sid}/suggestions/{page_id}")
def decide_suggestion(sid: str, page_id: int, payload: Annotated[dict, Body()]) -> dict:
    """Einen Vorschlag bestaetigen, verwerfen oder um eine Seite verschieben."""
    sess = _session_or_404(sid)
    if ai_running(sid):
        raise HTTPException(409, "Die Analyse läuft noch")
    item = store.get_suggestion(sid, page_id)
    if not item:
        raise HTTPException(404, "Kein Vorschlag für diese Seite")
    if item["state"] == "stale":
        raise HTTPException(409, "Vorschlag ist veraltet – bitte neu berechnen")
    action = str(payload.get("action") or "")
    if action == "accept":
        _ai_apply(sid, [item], _separators_before(sid, page_id) if item["boundary"] is not False else [],
                  "KI-Trenner übernommen")
    elif action == "reject":
        store.set_suggestion_states(sid, {page_id: "rejected"})
        store.push_history("ai_reject", "KI-Vorschlag verworfen", {
            "sid": sid, "page_ids": [], "removed": [], "disabled": [],
            "states": {str(page_id): item["state"]},
        })
    elif action == "move":
        try:
            delta = int(payload.get("delta"))
        except (TypeError, ValueError):
            delta = 0
        if delta not in (-1, 1):
            raise HTTPException(400, "delta muss -1 oder +1 sein")
        order = [p["id"] for p in sess["pages"]]
        if page_id not in order:
            raise HTTPException(404, "Seite nicht gefunden")
        idx = order.index(page_id) + delta
        if idx < 1 or idx >= len(order):
            raise HTTPException(400, "Weiter lässt sich der Trenner nicht verschieben")
        target = order[idx]
        existing = set(store.get_splits(sid))
        added = [target] if target not in existing else []
        removed = [page_id] if page_id in existing else []
        states = {page_id: item["state"]}
        other = store.get_suggestion(sid, target)
        if other:
            states[target] = other["state"]
        for pid in added:
            store.set_split(sid, pid, True)
        for pid in removed:
            store.set_split(sid, pid, False)
        store.set_suggestion_states(
            sid, {page_id: "rejected", **({target: "accepted"} if other else {})}
        )
        store.push_history("ai_move", "KI-Trenner verschoben", {
            "sid": sid, "page_ids": added, "removed": removed, "disabled": [],
            "states": {str(k): v for k, v in states.items()},
        })
    else:
        raise HTTPException(400, "action muss accept, reject oder move sein")
    return _suggestion_response(sid)


@app.post("/api/ai/test")
def ai_test(payload: Annotated[dict | None, Body()] = None) -> dict:
    """Ollama erreichbar und Modell(e) vorhanden? Liest nur ``/api/tags``.

    Wie beim Archivtest gelten die Formularwerte, auch wenn sie noch nicht
    gespeichert sind; ungueltige Eingaben ergeben 400.
    """
    payload = payload or {}
    override = {
        key: payload[key] for key in ("ai_url", "ai_model", "ai_vision_model")
        if key in payload and str(payload[key] or "").strip()
    }
    checked = _ai_setting_values(override)
    cfg = splitai.SplitConfig.from_settings({**store.all_settings(), **checked})
    client = splitai.OllamaClient.from_config(cfg, transport=ai_transport)
    models = [cfg.model] + ([cfg.vision_model] if cfg.vision_model else [])
    ok, info = client.ping(models)
    return {"ok": ok, "info": info, "url": cfg.url, "models": models}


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
        **ai_settings_view(),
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
    # KI-Felder zuerst pruefen: ein ungueltiger Wert speichert gar nichts.
    values: dict[str, str] = _ai_setting_values(payload)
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


def _export_ids(sid: str, ids: list[int], target: str, name: str | None = None) -> dict:
    """Seiten eines Vorgangs ins Archiv schicken: ein PDF je Dokument.

    Gemeinsamer Weg fuer den Export-Knopf und den automatischen Export
    nach der KI-Trennung. Die Trenner (``_split_groups``) bestimmen die
    Dokumente, stillgelegte Seiten fallen heraus.
    """

    groups = [g for g in _split_groups(sid, ids) if g] or [ids]
    sess_row = store.get_session(sid) or {}
    base = str(name or "").strip() or time.strftime(
        "Scan %Y-%m-%d %H.%M", time.localtime(sess_row.get("created") or time.time())
    )
    statuses = []
    for index, group in enumerate(groups, start=1):
        files = pdf_pages(group)
        if not files:
            continue
        doc_name = base if len(groups) == 1 else f"{base} {index}"
        tmp = DATA_DIR / f"export-{uuid.uuid4().hex[:10]}.pdf"
        tmp.write_bytes(build_pdf(files))
        try:
            status, message = exporters.upload(target, tmp, doc_name)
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
        "accepted": sum(1 for s, _ in statuses if s in ("accepted", "ok", "success")),
        "target": target,
    }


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
    result = _export_ids(first["session_id"], ids, target, payload.get("name"))
    result.pop("accepted", None)
    return result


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
