"""Abzug - fast web scanning for eSCL/AirScan devices.

Single process, no JavaScript build step, no external queue. One scan job runs
at a time (the hardware cannot do more anyway); everything else is plain HTTP.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import threading
import time
import uuid
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

import exporters
import scanner
from pdf import build_pdf
from store import Store

DATA_DIR = Path(os.environ.get("ABZUG_DATA", "/var/lib/abzug"))
WEB_DIR = Path(__file__).parent.parent / "web"

store = Store(DATA_DIR / "abzug.db", DATA_DIR / "sessions")
exporters.configure(store.all_settings())
app = FastAPI(title="Abzug", version="0.1.0")

_scan_lock = threading.Lock()
_scan_state = {"running": False, "session": None}


# --------------------------------------------------------------------------
# scan job
# --------------------------------------------------------------------------
def _run_scan(sid: str, source: str, resolution: int, mode: str, max_pages: int) -> None:
    def progress(msg: str) -> None:
        store.set_session(sid, "running", msg)

    # Two-pass duplex turns every back side by 180 degrees. Rotating in the PDF
    # (not in the pixels) keeps the scan lossless.
    rotate_back = os.environ.get("ABZUG_DUPLEX_ROTATE_BACK", "1") == "1"
    counter = {"n": 0}

    def on_page(path: Path) -> None:
        pid = store.add_page(sid, path)
        counter["n"] += 1
        if rotate_back and source == "adf-duplex" and counter["n"] % 2 == 0:
            store.update_page(pid, rotation=180)

    try:
        result = scanner.scan(
            target_dir=store.session_dir(sid),
            source=source,
            resolution=resolution,
            mode=mode,
            max_pages=max_pages,
            device=os.environ.get("ABZUG_DEVICE") or None,
            on_page=on_page,
            log=progress,
        )
    except Exception as exc:  # noqa: BLE001 - surfaced to the UI
        store.set_session(sid, "error", f"{type(exc).__name__}: {exc}")
    else:
        if result["error"]:
            store.set_session(sid, "error", result["error"])
        elif result["pages"] == 0:
            store.set_session(
                sid,
                "error",
                "Keine Seite gescannt: Der Einzug hat kein Blatt gegriffen. Papier "
                "einlegen, am Drucker einmal 'Kopieren' wählen und dann 'Erneut "
                "versuchen'.",
            )
        else:
            store.set_session(sid, "done", f"{result['pages']} Seite(n)")
    finally:
        with _scan_lock:
            _scan_state["running"] = False
            _scan_state["session"] = None


# --------------------------------------------------------------------------
# API
# --------------------------------------------------------------------------
@app.get("/api/health")
def health() -> dict:
    ok = bool(shutil.which("scanimage"))
    return {"ok": ok, "scanimage": ok, "data": str(DATA_DIR), "version": app.version}


@app.get("/api/devices")
def devices() -> dict:
    return {"devices": scanner.list_devices()}


@app.get("/api/status")
def scanner_status() -> dict:
    """Live device state, so the UI can show 'schläft' before a scan.

    The device id comes from the configuration, not from `scanimage -L`: a full
    discovery takes about twelve seconds and would leave the header empty.
    """
    state = scanner.state()
    state["device"] = os.environ.get("ABZUG_DEVICE") or scanner.DEFAULT_DEVICE
    return {"scanner": state, "busy": _scan_state["running"]}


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
        resolution = int(payload.get("resolution", 300))
        if resolution not in (150, 200, 300, 600):
            raise HTTPException(400, "Auflösung muss 100/200/300/600 sein")
        mode = str(payload.get("mode", "Color"))
        max_pages = max(1, min(int(payload.get("max_pages", 30)), 100))
        sid = store.create_session(source, resolution, mode)
        _scan_state = {"running": True, "session": sid}
    threading.Thread(
        target=_run_scan, args=(sid, source, resolution, mode, max_pages), daemon=True
    ).start()
    return {"session": sid}


@app.get("/api/sessions")
def sessions(limit: int = 20) -> dict:
    return {"sessions": store.list_sessions(limit)}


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
    return FileResponse(
        path,
        media_type="image/jpeg",
        headers={"Cache-Control": "private, max-age=3600"},
    )


@app.post("/api/pages/{pid}/rotate")
def rotate_page(pid: int, payload: dict = Body(...)) -> dict:
    page = store.get_page(pid)
    if not page:
        raise HTTPException(404, "Seite nicht gefunden")
    delta = int(payload.get("delta", 90))
    store.update_page(pid, rotation=(page["rotation"] + delta) % 360)
    return {"ok": True}


@app.delete("/api/pages/{pid}")
def delete_page(pid: int) -> dict:
    if not store.get_page(pid):
        raise HTTPException(404, "Seite nicht gefunden")
    store.delete_page(pid)
    return {"ok": True}


@app.post("/api/sessions/{sid}/order")
def reorder(sid: str, payload: dict = Body(...)) -> dict:
    ids = [int(x) for x in payload.get("page_ids", [])]
    store.reorder(sid, ids)
    return {"ok": True}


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
        "has_paperless_token": bool(s.get("paperless_token") or os.environ.get("PAPERLESS_TOKEN")),
        "has_papra_token": bool(s.get("papra_token") or os.environ.get("PAPRA_TOKEN")),
        "targets": [
            {"id": key, "label": cfg["label"], "url": cfg["url"]}
            for key, cfg in exporters.targets().items()
        ],
    }


@app.put("/api/settings")
def put_settings(payload: dict = Body(...)) -> dict:
    values: dict[str, str] = {}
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
    pages = []
    for pid in ids:
        page = store.get_page(pid)
        if page and not page["deleted"]:
            session_id = page["session_id"]
            pages.append(
                (store.session_dir(session_id) / page["file"], page["rotation"])
            )
    if not pages:
        raise HTTPException(400, "Keine gültigen Seiten ausgewählt")
    name = str(payload.get("name") or "").strip() or time.strftime("Scan %Y-%m-%d %H.%M")
    tmp = DATA_DIR / f"export-{uuid.uuid4().hex[:10]}.pdf"
    tmp.write_bytes(build_pdf(pages))
    try:
        status, message = exporters.upload(target, tmp, name)
    except Exception as exc:  # noqa: BLE001
        status, message = "unknown", f"{type(exc).__name__}: {exc}"
    finally:
        tmp.unlink(missing_ok=True)
    return {"status": status, "message": message, "pages": len(pages), "target": target}


# --------------------------------------------------------------------------
# static frontend
# --------------------------------------------------------------------------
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
    return Response(
        html,
        media_type="text/html",
        headers={"Cache-Control": "no-cache, must-revalidate"},
    )


@app.exception_handler(404)
def not_found(request, exc) -> JSONResponse:  # noqa: ANN001
    return JSONResponse({"detail": "Nicht gefunden"}, status_code=404)
