"""Schieflagen erkennen und begradigen.

Eine Seite wird nie um 90 Grad schief eingescannt (dafuer gibt es das Drehen),
sondern um wenige Grad, weil das Blatt nicht gerade im Einzug lag. Die
Korrektur dreht das Bild um die Bildmitte und behaelt die Leinwand bei -
dadurch bleibt das Format (A4) erhalten und die Ecken werden weiss gefuellt.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

# Pillow >= 9.1: Konstanten liegen in Image.Resampling.
RESAMPLING = getattr(Image, "Resampling", Image)

# Mehr als das ist keine Schieflage mehr, sondern eine falsche Ausrichtung.
MAX_ANGLE = 8.0


def _profile_score(img: Image.Image, angle: float) -> float:
    """Streuung der Zeilen-Helligkeit - bei geraden Zeilen maximal."""
    turned = img.rotate(angle, resample=RESAMPLING.BILINEAR, fillcolor=255)
    column = turned.resize((1, turned.height), RESAMPLING.BOX)
    values = list(column.getdata())
    if not values:
        return 0.0
    mean = sum(values) / len(values)
    return sum((v - mean) ** 2 for v in values)


def estimate(path: Path, limit: float = MAX_ANGLE) -> float:
    """Winkel in Grad (positiv = gegen den Uhrzeigersinn), der die Seite gerade zieht."""
    with Image.open(path) as raw:
        raw.draft("L", (900, 900))  # JPEG kleiner dekodieren, spart Speicher
        img = raw.convert("L")
    # Kleine Arbeitskopie: reicht fuer die Zeilenlage und ist um ein Vielfaches schneller.
    factor = 700 / max(img.size)
    if factor < 1:
        img = img.resize((max(1, int(img.width * factor)), max(1, int(img.height * factor))), Image.BILINEAR)
    # Nur Tinte zaehlt: alles helle wird Papier.
    img = img.point(lambda v: 0 if v < 190 else 255)
    hist = img.histogram()
    ink = (hist[0] / max(1, img.width * img.height)) if hist else 0.0
    # Fast leere Seiten haben keine Zeilenlage - da wuerde jeder Winkel "passen".
    if ink < 0.002:
        return 0.0

    best, best_score = 0.0, -1.0
    coarse = int(limit * 4)
    for step in range(-coarse, coarse + 1):
        angle = step / 4
        score = _profile_score(img, angle)
        if score > best_score:
            best, best_score = angle, score
    for step in range(-4, 5):
        angle = best + step / 20
        if abs(angle) > limit + 0.5:
            continue
        score = _profile_score(img, angle)
        if score > best_score:
            best, best_score = angle, score
    # Ohne echte Zeilenstruktur (Foto, Grafik) gewinnt ein beliebiger Winkel.
    # Nur eingreifen, wenn das Geradeziehen messbar besser ist.
    if best_score < _profile_score(img, 0.0) * 1.05:
        return 0.0
    return round(best, 2)


def cache_path(path: Path, angle: float) -> Path:
    return path.with_name(f"{path.stem}-s{int(round(angle * 100))}.jpg")


def apply(path: Path, angle: float) -> Path:
    """Begradigte Datei (zwischengespeichert). Format und Auflösung bleiben."""
    if abs(angle) < 0.05:
        return path
    dest = cache_path(path, angle)
    try:
        if dest.exists() and dest.stat().st_mtime >= path.stat().st_mtime:
            return dest
    except OSError:
        pass
    with Image.open(path) as raw:
        dpi = raw.info.get("dpi", (300, 300))
        img = raw.convert("RGB")
        out = img.rotate(angle, resample=RESAMPLING.BICUBIC, expand=False, fillcolor=(255, 255, 255))
        out.save(dest, "JPEG", quality=88, dpi=dpi)
    return dest


def clear_cache(path: Path) -> None:
    """Zwischenstaende zu einer Seite löschen (nach Aenderung des Winkels)."""
    for old in path.parent.glob(f"{path.stem}-s*.jpg"):
        try:
            old.unlink()
        except OSError:
            pass
