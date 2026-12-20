"""Volltext einer Seite per Tesseract - Grundlage fuer die KI-Trennung.

Die KI-Trennung (``splitai``) vergleicht Seiten anhand ihres Textes:
Briefkopf, Datum, Betreff, "Seite 2 von 3". Diesen Text liefert hier
Tesseract, und zwar nur, wenn die KI-Trennung eingeschaltet ist - fuer das
normale Scannen kostet das Modul nichts.

Drei Entscheidungen:

* **Gelesen wird die Seite, wie sie angezeigt wird.** Drehung (``rotation``,
  im Uhrzeigersinn wie PDF ``/Rotate``) und Schieflage (``skew``, Grad gegen
  den Uhrzeigersinn wie in ``deskew``) werden vorher angewendet. Eine
  Duplex-Rueckseite liegt als Rohbild auf dem Kopf; ungedreht laese
  Tesseract dort nur Zeichensalat.
* **Verkleinert auf etwa 2000 Pixel lange Kante.** Das entspricht bei A4 rund
  170 dpi: fuer Briefkopf und Betreff reicht das sicher, und Tesseract ist
  drei- bis viermal schneller als auf dem 300-dpi-Original.
* **Sprachen nach Verfuegbarkeit.** Gewuenscht ist ``deu+eng``. Fehlt das
  deutsche Sprachpaket (``tesseract-ocr-deu``), wird mit dem gelesen, was da
  ist, statt gar nicht - Umlaute leiden dann, Datum und Seitenzahl nicht.

Das Ergebnis landet in ``pages.ocr_text``; ``ocr_done`` merkt sich, dass eine
Seite schon gelesen wurde, auch wenn nichts darauf stand.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import threading
from collections.abc import Callable
from pathlib import Path

try:  # Pillow ist im Dienst vorhanden; ohne sie gibt es eben keinen Volltext.
    from PIL import Image
except Exception:  # noqa: BLE001  # pragma: no cover - nur wenn das Paket fehlt
    Image = None  # type: ignore[assignment]

DEFAULT_LANG = "deu+eng"
MAX_SIDE = 2000
TIMEOUT = 120

# Austauschbar fuer Tests: gleiche Signatur wie subprocess.run.
Runner = Callable[..., "subprocess.CompletedProcess[str]"]

_langs_lock = threading.Lock()
_langs_cache: dict[str, list[str]] = {}


def executable() -> str | None:
    return shutil.which("tesseract")


def available() -> bool:
    return executable() is not None


def languages(runner: Runner | None = None, exe: str | None = None) -> list[str]:
    """Installierte Sprachpakete laut ``tesseract --list-langs``.

    Das Ergebnis aendert sich nur durch apt und wird deshalb je Programm
    zwischengespeichert. ``osd`` ist kein Sprachpaket, sondern die
    Lageerkennung, und faellt heraus.
    """
    exe = exe or executable()
    if not exe:
        return []
    with _langs_lock:
        if exe in _langs_cache and runner is None:
            return list(_langs_cache[exe])
    try:
        res = (runner or subprocess.run)(
            [exe, "--list-langs"], capture_output=True, text=True, timeout=20
        )
    except (OSError, subprocess.SubprocessError):
        return []
    # Je nach Version steht die Liste auf stdout oder stderr; die erste Zeile
    # ist eine Ueberschrift ("List of available languages in ...").
    out = f"{res.stdout or ''}\n{res.stderr or ''}"
    found = []
    for line in out.splitlines():
        name = line.strip()
        if not name or " " in name or name.endswith(":") or name == "osd":
            continue
        if name not in found:
            found.append(name)
    if runner is None:
        with _langs_lock:
            _langs_cache[exe] = list(found)
    return found


def pick_lang(wanted: str | None, installed: list[str]) -> str | None:
    """Gewuenschte Sprachen auf die installierten eingrenzen.

    ``deu+eng`` mit nur ``eng`` installiert ergibt ``eng``. Ist keine der
    gewuenschten Sprachen da, dann ``eng``, sonst die erste vorhandene. Ohne
    jedes Sprachpaket ``None`` - dann gibt es keinen Volltext.
    """
    if not installed:
        return None
    parts = [p.strip() for p in (wanted or DEFAULT_LANG).split("+") if p.strip()]
    keep = [p for p in parts if p in installed]
    if keep:
        return "+".join(keep)
    if "eng" in installed:
        return "eng"
    return installed[0]


def prepare_image(path: Path, rotation: int = 0, skew: float = 0.0, max_side: int = MAX_SIDE):
    """Graustufenbild der Seite so, wie die Oberflaeche sie zeigt.

    Reihenfolge wie in der Anzeige: erst die Schieflage auf dem Rohbild
    (``deskew.apply`` arbeitet ebenfalls auf dem Rohbild), dann die
    Drehung in 90-Grad-Schritten. Verkleinert wird zuerst, damit die
    Drehungen auf dem kleinen Bild laufen.
    """
    if Image is None:
        raise RuntimeError("Pillow fehlt")
    resampling = getattr(Image, "Resampling", Image)
    with Image.open(path) as raw:
        img = raw.convert("L")
    factor = max_side / max(img.size)
    if factor < 1:
        img = img.resize(
            (max(1, int(img.width * factor)), max(1, int(img.height * factor))),
            resampling.BILINEAR,
        )
    if abs(float(skew or 0)) >= 0.05:
        img = img.rotate(float(skew), resample=resampling.BILINEAR, expand=False, fillcolor=255)
    turn = int(rotation or 0) % 360
    if turn:
        # PIL dreht gegen den Uhrzeigersinn, abzug speichert im Uhrzeigersinn.
        img = img.rotate(-turn, expand=True, fillcolor=255)
    return img


def recognize(
    path: Path,
    rotation: int = 0,
    skew: float = 0.0,
    lang: str | None = None,
    runner: Runner | None = None,
    exe: str | None = None,
    max_side: int = MAX_SIDE,
) -> str | None:
    """Volltext einer Bilddatei. ``None`` heisst: nicht lesbar (kein Tesseract,
    keine Sprache, Fehler) - nicht zu verwechseln mit ``""`` (leere Seite)."""
    exe = exe or executable()
    if not exe:
        return None
    use = pick_lang(lang or DEFAULT_LANG, languages(runner, exe))
    if not use:
        return None
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    try:
        prepare_image(path, rotation, skew, max_side).save(tmp_path, "PNG")
        # psm 3: vollautomatische Seitenaufteilung - Briefe haben Spalten
        # (Absender rechts, Empfaenger links), die psm 6 zusammenwuerfeln wuerde.
        res = (runner or subprocess.run)(
            [exe, str(tmp_path), "-", "-l", use, "--psm", "3"],
            capture_output=True, text=True, timeout=TIMEOUT,
        )
    except (OSError, subprocess.SubprocessError, RuntimeError, ValueError):
        return None
    finally:
        tmp_path.unlink(missing_ok=True)
    if res.returncode != 0:
        return None
    return clean(res.stdout or "")


def clean(text: str) -> str:
    """Leerzeilenhaufen und Seitenvorschub entfernen, Zeilen bleiben erhalten."""
    lines = [line.rstrip() for line in text.replace("\f", "\n").splitlines()]
    out: list[str] = []
    for line in lines:
        if not line.strip():
            if out and out[-1] != "":
                out.append("")
            continue
        out.append(line)
    while out and out[-1] == "":
        out.pop()
    return "\n".join(out)


def page_text(store, page: dict, lang: str | None = None, runner: Runner | None = None) -> str | None:
    """Volltext einer Seite aus dem Zwischenspeicher oder frisch erkannt.

    Als leer erkannte Seiten (``blank``) werden nicht gelesen: dort steht
    nichts, und Tesseract erfindet auf Papierstruktur gern ein paar Zeichen.
    Ein Lesefehler wird nicht gespeichert, damit ein spaeterer Versuch
    (z. B. nach Installation des Sprachpakets) wieder liest.
    """
    if page.get("ocr_done"):
        return page.get("ocr_text") or ""
    if page.get("blank"):
        store.set_page_ocr(page["id"], "")
        return ""
    path = store.session_dir(page["session_id"]) / page["file"]
    if not path.exists():
        return None
    text = recognize(
        path,
        rotation=int(page.get("rotation") or 0),
        skew=float(page.get("skew") or 0),
        lang=lang,
        runner=runner,
    )
    if text is not None:
        store.set_page_ocr(page["id"], text)
    return text
