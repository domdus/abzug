"""Archive adapters: Paperless-ngx and Papra.

Both upload a finished PDF and report back a *transport* result. A successful
HTTP call is not yet a document: Paperless returns a task UUID that has to be
polled, Papra returns the created document but runs OCR afterwards. Anything we
cannot confirm is reported as `unknown`, never as success.
"""

from __future__ import annotations

import json
import mimetypes
import os
import ssl
import urllib.error
import urllib.request
import uuid
from pathlib import Path


_cfg: dict[str, str] = {}


def configure(cfg: dict | None) -> None:
    """Set the archive configuration that was stored in the web UI."""
    global _cfg
    _cfg = {k: str(v) for k, v in (cfg or {}).items() if v}


def _get(name: str, env: str) -> str:
    return _cfg.get(name) or os.environ.get(env, "")


def _multipart(
    field: str, path: Path, extra: dict[str, str], filename: str | None = None
) -> tuple[bytes, str]:
    boundary = "----abzug" + uuid.uuid4().hex
    mime = mimetypes.guess_type(path.name)[0] or "application/pdf"
    parts: list[bytes] = []
    for key, value in extra.items():
        parts.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{key}\"\r\n\r\n"
            f"{value}\r\n".encode()
        )
    parts.append(
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"{field}\"; "
        f"filename=\"{filename or path.name}\"\r\nContent-Type: {mime}\r\n\r\n".encode()
    )
    parts.append(path.read_bytes())
    parts.append(f"\r\n--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def _post(url: str, data: bytes, ctype: str, headers: dict[str, str], timeout: int):
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", ctype)
    for key, value in headers.items():
        req.add_header(key, value)
    ctx = None
    if url.startswith("https://") and os.environ.get("ABZUG_TLS_INSECURE") == "1":
        ctx = ssl._create_unverified_context()  # noqa: S323 - opt-in, homelab only
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        return resp.status, resp.read().decode("utf8", "replace")


def targets() -> dict[str, dict]:
    """Configured export targets, read from the environment at call time."""
    out: dict[str, dict] = {}
    if _get("paperless_url", "PAPERLESS_URL") and _get("paperless_token", "PAPERLESS_TOKEN"):
        out["paperless"] = {
            "label": "Paperless-ngx",
            "url": _get("paperless_url", "PAPERLESS_URL").rstrip("/"),
        }
    if (
        _get("papra_url", "PAPRA_URL")
        and _get("papra_token", "PAPRA_TOKEN")
        and _get("papra_org_id", "PAPRA_ORG_ID")
    ):
        out["papra"] = {
            "label": "Papra",
            "url": _get("papra_url", "PAPRA_URL").rstrip("/"),
        }
    return out


def upload_paperless(pdf: Path, title: str) -> tuple[str, str]:
    base = _get("paperless_url", "PAPERLESS_URL").rstrip("/")
    body, ctype = _multipart("document", pdf, {"title": title}, filename=f"{title}.pdf")
    status, text = _post(
        f"{base}/api/documents/post_document/",
        body,
        ctype,
        {
            "Authorization": f"Token {_get('paperless_token', 'PAPERLESS_TOKEN')}",
            # Keine Versionsnummer im Accept-Header: Paperless 2.17 kennt
            # "version=10" nicht und antwortet mit 406 Not Acceptable.
            "Accept": "application/json",
        },
        timeout=120,
    )
    if status not in (200, 201, 202):
        return "error", f"HTTP {status}: {text[:300]}"
    try:
        task_id = json.loads(text)
    except json.JSONDecodeError:
        task_id = text.strip().strip('"')
    if isinstance(task_id, str) and len(task_id) >= 8:
        return "accepted", f"Paperless-Task {task_id}"
    return "unknown", f"Antwort ohne Task-ID: {text[:200]}"


def upload_papra(pdf: Path, title: str) -> tuple[str, str]:
    base = _get("papra_url", "PAPRA_URL").rstrip("/")
    org = _get("papra_org_id", "PAPRA_ORG_ID")
    body, ctype = _multipart("file", pdf, {"name": title}, filename=f"{title}.pdf")
    status, text = _post(
        f"{base}/api/organizations/{org}/documents",
        body,
        ctype,
        {"Authorization": f"Bearer {_get('papra_token', 'PAPRA_TOKEN')}"},
        timeout=120,
    )
    if status not in (200, 201):
        return "error", f"HTTP {status}: {text[:300]}"
    try:
        doc = json.loads(text).get("document", {})
    except json.JSONDecodeError:
        return "unknown", f"Antwort nicht lesbar: {text[:200]}"
    if doc.get("id"):
        return "accepted", f"Papra-Dokument {doc['id']}"
    return "unknown", "Antwort ohne Dokument-ID"


def upload(target: str, pdf: Path, title: str) -> tuple[str, str]:
    if target == "paperless":
        return upload_paperless(pdf, title)
    if target == "papra":
        return upload_papra(pdf, title)
    return "error", f"Unbekanntes Ziel: {target}"


def check(target: str) -> tuple[bool, str]:
    """Read-only reachability probe for a target."""
    if target == "paperless":
        missing = [
            name
            for name, value in (
                ("Adresse", _get("paperless_url", "PAPERLESS_URL")),
                ("Token", _get("paperless_token", "PAPERLESS_TOKEN")),
            )
            if not value
        ]
    elif target == "papra":
        missing = [
            name
            for name, value in (
                ("Adresse", _get("papra_url", "PAPRA_URL")),
                ("Organisation", _get("papra_org_id", "PAPRA_ORG_ID")),
                ("Token", _get("papra_token", "PAPRA_TOKEN")),
            )
            if not value
        ]
    else:
        return False, f"unbekanntes Ziel: {target or 'leer'}"
    if missing:
        return False, "es fehlt: " + ", ".join(missing)

    cfg = targets().get(target)
    if not cfg:
        return False, "Konfiguration unvollständig"
    try:
        if target == "paperless":
            # /api/ leitet auf die Login-Seite um; /api/status/ antwortet
            # direkt mit JSON und prueft dabei den Token.
            req = urllib.request.Request(f"{cfg['url']}/api/status/", method="GET")
            req.add_header("Authorization", f"Token {_get('paperless_token', 'PAPERLESS_TOKEN')}")
        else:
            org = _get("papra_org_id", "PAPRA_ORG_ID")
            req = urllib.request.Request(
                f"{cfg['url']}/api/organizations/{org}/documents?pageSize=1",
                method="GET",
            )
            req.add_header("Authorization", f"Bearer {_get('papra_token', 'PAPRA_TOKEN')}")
        with urllib.request.urlopen(req, timeout=15) as resp:
            return True, f"HTTP {resp.status}"
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            return False, f"HTTP {exc.code} – Token wird abgelehnt"
        if exc.code == 404:
            return False, "HTTP 404 – Adresse oder Organisation falsch"
        return False, f"HTTP {exc.code}"
    except Exception as exc:  # noqa: BLE001 - shown to the user verbatim
        return False, type(exc).__name__
