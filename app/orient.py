"""Erkennt, ob ein Scan quer oder auf dem Kopf liegt.

Die Schieflage (wenige Grad) macht ``deskew``; hier geht es nur um die vier
Hauptrichtungen 0/90/180/270.

Zwei Schritte, weil kein Verfahren allein sicher ist:

1. **Laengs oder quer** - verglichen werden die Helligkeitsschwankungen
   zeilenweise und spaltenweise. Waagerechte Textzeilen ergeben ein starkes
   Zeilenprofil, senkrechte ein starkes Spaltenprofil. Das bleibt auch bei
   Tabellen und Formularen stabil, wo die fruehrere Grundlinien-Heuristik
   falsch lag.
2. **Richtig oder kopfstehend** - dafuer entscheidet Tesseract-OSD (rein
   geometrisch, ohne Text zu erkennen). Es liefert eine Drehung und eine
   Vertrauenszahl; nur bei klarer Ansage wird gedreht.

Ist keine sichere Aussage moeglich (Foto, Grafik, fast leere Seite), bleibt
die Seite, wie sie ist: ``detect`` gibt dann ``None`` zurueck.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

RESAMPLING = getattr(Image, "Resampling", Image)

MIN_INK = 0.002        # darunter ist nichts zu erkennen
MIN_RATIO = 1.5        # so eindeutig muss eine Richtung vorne liegen
GOOD_CONF = 55.0       # so sicher liest aufrechter Text
FLIP_RATIO = 1.5       # so viel besser muss die kopfstehende Lage lesen


def _small(path: Path) -> Image.Image:
    with Image.open(path) as raw:
        # JPEG im kleineren Massstab dekodieren (1/2, 1/4, 1/8): bei 600 dpi
        # sonst 35 Megapixel im Speicher, obwohl nur 900 px gebraucht werden.
        raw.draft("L", (1400, 1400))
        img = raw.convert("L")
    factor = 900 / max(img.size)
    if factor < 1:
        img = img.resize((max(1, int(img.width * factor)), max(1, int(img.height * factor))), RESAMPLING.BILINEAR)
    return img


def _profile_variance(img: Image.Image) -> float:
    """Streuung der Zeilenmittel: hoch, wenn Textzeilen waagerecht liegen."""
    w, h = img.size
    data = img.tobytes()
    prof = []
    for y in range(h):
        row = data[y * w:(y + 1) * w]
        prof.append(sum(row) / w)
    mean = sum(prof) / len(prof)
    return sum((v - mean) ** 2 for v in prof) / len(prof)


def _axis(img: Image.Image) -> int | None:
    """0 = Text laeuft waagerecht, 90 = muss um 90 Grad (im Uhrzeigersinn) gedreht werden."""
    # Randstreifen abschneiden: der graue Scannrand links und rechts erzeugt
    # ein starkes Spaltenprofil. Gemessen ueber das ganze Bild kippte dadurch
    # eine kopfstehende Briefseite auf "quer" (Verhaeltnis 1,52 statt 11).
    w, h = img.size
    inner = img.crop((int(w * 0.08), int(h * 0.03), max(2, int(w * 0.92)), max(2, int(h * 0.97))))
    rows = _profile_variance(inner)
    cols = _profile_variance(inner.transpose(Image.Transpose.ROTATE_90))
    if rows >= cols * MIN_RATIO:
        return 0
    if cols >= rows * MIN_RATIO:
        return 90
    return None


def _ocr_confidence(source: Path, axis: int, flip: bool) -> float | None:
    """Mittlere Wort-Sicherheit von Tesseract fuer diese Lage (0..100).

    Texterkennung ist ein weit stabileres Mass fuer "richtig oder kopfstehend"
    als die reine Lagemessung: aufrechter Text erreicht 70-90, kopfstehender
    etwa 30. Sie wird nur zum Vergleichen benutzt, nicht gespeichert.
    """
    exe = shutil.which("tesseract")
    if not exe:
        return None
    with tempfile.NamedTemporaryFile(suffix=".jpg", dir="/tmp", delete=False) as tmp:
        path = Path(tmp.name)
    try:
        with Image.open(source) as raw:
            # Erst verkleinern, dann drehen: ein 600-dpi-Bild braucht im
            # Speicher sonst ein Vielfaches dessen, was Tesseract bekommt.
            raw.draft("RGB", (1400, 1400))
            factor = 1200 / max(raw.size)
            copy = raw.convert("RGB")
            if factor < 1:
                copy = copy.resize((max(1, int(copy.width * factor)), max(1, int(copy.height * factor))),
                                   RESAMPLING.BILINEAR)
        turn = axis + (180 if flip else 0)
        if turn:
            copy = copy.rotate(-turn, expand=True, fillcolor=(255, 255, 255))
        copy.save(path, "JPEG", quality=85)
        res = subprocess.run(
            [exe, str(path), "-", "-l", "eng", "--psm", "3", "tsv"],
            capture_output=True, text=True, timeout=120,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    finally:
        path.unlink(missing_ok=True)
    values = []
    for line in (res.stdout or "").splitlines()[1:]:
        parts = line.split("\t")
        if len(parts) < 12:
            continue
        try:
            conf = float(parts[10])
        except ValueError:
            continue
        if conf >= 0 and parts[11].strip():
            values.append(conf)
    if not values:
        return 0.0
    return sum(values) / len(values)


def detect(path: Path) -> int | None:
    """Gradzahl (0/90/180/270), um die die Seite im Uhrzeigersinn gedreht wird.

    ``None`` heisst: keine sichere Aussage, Seite unveraendert lassen.
    """
    img = _small(path)
    ink = img.point(lambda v: 255 if v < 190 else 0).histogram()[255] / max(1, img.width * img.height)
    if ink < MIN_INK:
        return None

    axis = _axis(img)
    if axis is None:
        return None

    upright = _ocr_confidence(path, axis, False)
    if upright is None:
        return None
    if upright >= GOOD_CONF:
        return axis
    flipped = _ocr_confidence(path, axis, True)
    if flipped is None:
        return None
    # Nur kippen, wenn die andere Lage deutlich besser liest.
    if flipped >= GOOD_CONF and flipped >= upright * FLIP_RATIO:
        return (axis + 180) % 360
    return None
