"""Minimal, dependency-free JPEG -> PDF writer.

Pages are embedded as the original JPEG bytes (DCTDecode), so nothing is
re-encoded and the PDF is produced in milliseconds. Rotation is stored as the
PDF page /Rotate entry, which keeps the image data untouched as well.
"""

from __future__ import annotations

import struct
from pathlib import Path

# SOF markers that carry the frame dimensions.
_SOF = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}


def jpeg_info(data: bytes) -> tuple[int, int, int, int, int]:
    """Return (width, height, xdpi, ydpi, components) of a JPEG.

    `components` (1 = grau, 3 = RGB, 4 = CMYK) muss zum /ColorSpace des
    eingebetteten Bildes passen. Ein Farbscan, der als DeviceGray deklariert
    wird, erscheint im Betrachter beschnitten und verzerrt.
    """
    if data[:2] != b"\xff\xd8":
        raise ValueError("not a JPEG")
    width = height = 0
    xdpi = ydpi = 200
    i = 2
    n = len(data)
    while i + 3 < n:
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        seg_len = struct.unpack(">H", data[i + 2 : i + 4])[0]
        if marker == 0xE0 and data[i + 4 : i + 9] == b"JFIF\x00":
            units = data[i + 11]
            xd, yd = struct.unpack(">HH", data[i + 12 : i + 16])
            if units == 1:  # dots per inch
                xdpi, ydpi = xd, yd
            elif units == 2:  # dots per cm
                xdpi, ydpi = int(xd * 2.54), int(yd * 2.54)
        elif marker in _SOF:
            height, width = struct.unpack(">HH", data[i + 5 : i + 9])
            comps = data[i + 9] if i + 9 < n else 3
            if width and height:
                return width, height, xdpi or 200, ydpi or 200, comps or 3
        i += 2 + seg_len
    raise ValueError("no SOF marker found")


def build_pdf(pages: list[tuple[Path, int]]) -> bytes:
    """Build a PDF from [(jpeg_path, rotation_degrees), ...]."""
    objects: list[bytes] = []

    def add(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    # Reserve 1 = Catalog, 2 = Pages; filled in at the end.
    objects.append(b"")
    objects.append(b"")
    page_ids: list[int] = []

    for path, rotation in pages:
        data = path.read_bytes()
        width, height, xdpi, ydpi, comps = jpeg_info(data)
        space = {1: b"/DeviceGray", 3: b"/DeviceRGB", 4: b"/DeviceCMYK"}.get(comps, b"/DeviceRGB")
        w_pt = width * 72.0 / xdpi
        h_pt = height * 72.0 / ydpi
        rot = rotation % 360
        # MediaBox bleibt die Groesse des Bildes: /Rotate dreht die Seite fuer
        # die Anzeige. Wer hier zusaetzlich tauscht, zeichnet das Bild in einen
        # verkehrten Kasten und der Betrachter streckt es (A4 quer -> A4 hoch).
        head = (
            b"<< /Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace "
            + space
            + b" /BitsPerComponent 8 /Filter /DCTDecode /Length %d >>\nstream\n"
        )
        img_id = add(head % (width, height, len(data)) + data + b"\nendstream")
        content = b"q %.4f 0 0 %.4f 0 0 cm /Im0 Do Q" % (w_pt, h_pt)
        content_id = add(
            b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream"
        )
        extra = b" /Rotate %d" % rot if rot else b""
        page_ids.append(
            add(
                b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.4f %.4f] "
                b"/Resources << /XObject << /Im0 %d 0 R >> >> /Contents %d 0 R%s >>"
                % (w_pt, h_pt, img_id, content_id, extra)
            )
        )

    kids = b" ".join(b"%d 0 R" % pid for pid in page_ids)
    objects[1] = b"<< /Type /Pages /Count %d /Kids [%s] >>" % (len(page_ids), kids)
    objects[0] = b"<< /Type /Catalog /Pages 2 0 R >>"

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for num, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % num + body + b"\nendobj\n"

    xref_at = len(out)
    out += b"xref\n0 %d\n" % (len(objects) + 1)
    out += b"0000000000 65535 f \n"
    for off in offsets[1:]:
        out += b"%010d 00000 n \n" % off
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1,
        xref_at,
    )
    return bytes(out)
