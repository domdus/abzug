"""Erkennt, ob ein Scan quer oder auf dem Kopf liegt.

Die Schieflage (wenige Grad) macht ``deskew``; hier geht es nur um die vier
Hauptrichtungen. Grundlage sind die Textzeilen: bei aufrechtem Text liegen sie
waagerecht, dicht beieinander und unten abgeschlossen (Grundlinie). Für jede
der vier moeglichen Lagen wird geprueft, wie gut das passt - passt keine
eindeutig, bleibt die Seite wie sie ist (Foto, Grafik, leere Seite).
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

RESAMPLING = getattr(Image, "Resampling", Image)

MIN_INK = 0.002      # darunter ist nichts zu erkennen
MIN_BANDS = 5        # weniger Zeilen ist kein Text
MIN_MARGIN = 0.04    # so deutlich muss die Grundlinie sitzen
MIN_LEAD = 0.02      # so weit muss die beste Lage vor der zweitbesten liegen


def _small(path: Path) -> Image.Image:
    with Image.open(path) as raw:
        img = raw.convert("L")
    factor = 700 / max(img.size)
    if factor < 1:
        img = img.resize((max(1, int(img.width * factor)), max(1, int(img.height * factor))), RESAMPLING.BILINEAR)
    return img.point(lambda v: 255 if v < 190 else 0)  # Tinte = weiss


def _row_profile(img: Image.Image) -> list[int]:
    w, h = img.size
    data = img.tobytes()
    return [data[y * w:(y + 1) * w].count(255) for y in range(h)]


def _bands(profile: list[int], share: float = 0.12) -> list[tuple[int, int]]:
    peak = max(profile) or 1
    th = peak * share
    out: list[tuple[int, int]] = []
    start = None
    for y, v in enumerate(profile):
        if v > th and start is None:
            start = y
        elif v <= th and start is not None:
            if y - start >= 5:
                out.append((start, y))
            start = None
    if start is not None and len(profile) - start >= 5:
        out.append((start, len(profile)))
    return out


def _line_score(profile: list[int]) -> tuple[float, int]:
    """Wie stark ist die Unterkante jeder Zeile gegenueber der Oberkante?

    Aufrechter Text endet unten hart an der Grundlinie, oben laufen die
    Buchstaben unterschiedlich hoch aus. Der Wert ist deshalb negativ
    (oben schwaecher als unten), bei kopfstehendem Text positiv.
    """
    bands = _bands(profile)
    if not bands:
        return 0.0, 0
    total = 0.0
    used = 0
    for a, b in bands:
        seg = profile[a:b]
        n = len(seg)
        if n < 6:
            continue
        k = max(2, n // 5)
        top = sum(seg[:k]) / k
        bottom = sum(seg[-k:]) / k
        middle = sum(seg[k:n - k]) / max(1, n - 2 * k)
        if middle < 1:
            continue
        total += (top - bottom) / middle
        used += 1
    if not used:
        return 0.0, len(bands)
    return total / used, len(bands)


def detect(path: Path) -> int:
    """Gradzahl (0, 90, 180, 270), um die die Seite im Uhrzeigersinn gedreht wird."""
    img = _small(path)
    hist = img.histogram()
    ink = hist[255] / max(1, img.width * img.height)
    if ink < MIN_INK:
        return 0

    results: list[tuple[float, int, int]] = []
    for angle in (0, 90, 180, 270):
        # So sähe die Seite aus, wenn sie um `angle` im Uhrzeigersinn gedreht würde.
        upright = img.rotate(-angle, expand=True, fillcolor=0)
        score, bands = _line_score(_row_profile(upright))
        results.append((score, bands, angle))

    # Quer liegende Kandidaten haben kaum Zeilenbaender und liefern deshalb
    # absurde Werte - sie dürfen nicht gewinnen.
    usable = sorted(r for r in results if r[1] >= MIN_BANDS)
    if not usable:
        return 0
    best_score, _bands, best_angle = usable[0]
    if best_score > -MIN_MARGIN:
        return 0
    if len(usable) > 1 and usable[1][0] - best_score < MIN_LEAD:
        return 0
    return best_angle
