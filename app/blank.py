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

# Anteil dunkler Pixel, ab dem eine Seite als bedruckt gilt.
INK_LIMIT = 0.0025        # 0,25 % der Fläche
# Mittlere Helligkeit unter diesem Wert: gleichmässig dunkler Untergrund.
DARK_LIMIT = 150
# Streuung, ab der Struktur (Text, Grafik) angenommen wird.
SPREAD_LIMIT = 12.0


def analyse(path: Path) -> dict:
    """Liefert {"blank": bool, "ink": float, "spread": float}.

    Ohne Pillow oder bei einem Lesefehler gilt die Seite als bedruckt, damit
    nichts versehentlich aus dem Export fällt.
    """
    if Image is None:
        return {"blank": False, "ink": 1.0, "spread": 99.0}

    try:
        with Image.open(path) as img:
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

    blank = ink < INK_LIMIT and mean > DARK_LIMIT and spread < SPREAD_LIMIT
    return {"blank": blank, "ink": round(ink, 5), "spread": round(spread, 2)}


def is_blank(path: Path) -> bool:
    return analyse(path)["blank"]
