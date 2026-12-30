"""Erkennung leerer Seiten.

Eine Rückseite ohne Inhalt ist nach dem Duplex-Scan meist nicht ganz weiss:
Papier schimmert durch, es gibt Farbstiche oder Druckränder. Deshalb wird nicht
auf "alle Pixel weiss" geprüft, sondern auf den Anteil dunkler Pixel und die
Streuung der Helligkeit. Beides zusammen trennt eine leere Seite von einer
schwachen, aber echten Vorlage.

Die Schwellen sind bewusst konservativ: lieber eine leere Seite stehen lassen
als eine echte Seite ausblenden. Die Entscheidung lässt sich in der Oberfläche
mit einem Klick umkehren.
"""

from __future__ import annotations

from pathlib import Path

try:  # Pillow ist optional; ohne sie bleibt jede Seite aktiv.
    from PIL import Image
except Exception:  # pragma: no cover - nur wenn das Paket fehlt
    Image = None  # type: ignore[assignment]

# Grundwerte für Stufe 5 (Standard). Stufe 1 ist halb so empfindlich,
# Stufe 10 doppelt so empfindlich.
BASE_INK = 0.0025         # Anteil dunkler Pixel, ab dem eine Seite bedruckt wirkt
BASE_SPREAD = 12.0        # Streuung, ab der Struktur (Text, Grafik) angenommen wird
DARK_LIMIT = 150          # mittlere Helligkeit eines leeren Blattes
DEFAULT_LEVEL = 5


def thresholds(level: int = DEFAULT_LEVEL) -> tuple[float, float]:
    """Schwellen für eine Empfindlichkeitsstufe 1..10.

    Höhere Stufe = mehr Seiten gelten als leer. Faktor 0,5 bei Stufe 1,
    1,0 bei Stufe 5, 2,0 bei Stufe 10.
    """
    try:
        step = int(level)
    except (TypeError, ValueError):
        step = DEFAULT_LEVEL
    step = max(1, min(10, step))
    factor = 2 ** ((step - 5) / 5)
    return BASE_INK * factor, BASE_SPREAD * factor


def analyse(path: Path, level: int = DEFAULT_LEVEL) -> dict:
    """Liefert {"blank": bool, "ink": float, "spread": float}.

    Ohne Pillow oder bei einem Lesefehler gilt die Seite als bedruckt, damit
    nichts versehentlich aus dem Export fällt.
    """
    ink_limit, spread_limit = thresholds(level)
    if Image is None:
        return {"blank": False, "ink": 1.0, "spread": 99.0}

    try:
        with Image.open(path) as img:
            img.draft("L", (600, 600))
            grey = img.convert("L")
            grey.thumbnail((400, 400))
            hist = grey.histogram()
    except Exception:
        return {"blank": False, "ink": 1.0, "spread": 99.0}

    total = sum(hist) or 1
    dark = sum(hist[:200])
    ink = dark / total

    mean = sum(i * n for i, n in enumerate(hist)) / total
    var = sum(((i - mean) ** 2) * n for i, n in enumerate(hist)) / total
    spread = var ** 0.5

    blank = ink < ink_limit and mean > DARK_LIMIT and spread < spread_limit
    return {"blank": blank, "ink": round(ink, 5), "spread": round(spread, 2)}


def is_blank(path: Path, level: int = DEFAULT_LEVEL) -> bool:
    return analyse(path, level)["blank"]
