"""Texterkennung: Sprachwahl, Bildvorbereitung, Zwischenspeicher.

Tesseract wird bis auf einen Test durch eine Attrappe ersetzt, die die
Aufrufe mitschreibt. Der echte Test laeuft nur, wenn ``tesseract`` mit
Englisch installiert ist.
"""

from __future__ import annotations

import shutil
import subprocess

import ocr
import pytest
from PIL import Image, ImageDraw


class FakeTesseract:
    def __init__(self, langs=("eng", "deu", "osd"), text="Hallo Welt\n\n\n\fSeite 1 von 2\n", rc=0):
        self.langs = langs
        self.text = text
        self.rc = rc
        self.calls: list[list[str]] = []
        self.images: list[tuple[int, int]] = []

    def __call__(self, cmd, **kwargs):
        self.calls.append(list(cmd))
        if "--list-langs" in cmd:
            out = 'List of available languages in "/usr/share/tesseract-ocr/5/tessdata/" (3):\n'
            out += "\n".join(self.langs) + "\n"
            return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")
        with Image.open(cmd[1]) as img:
            self.images.append(img.size)
        return subprocess.CompletedProcess(cmd, self.rc, stdout=self.text, stderr="")


@pytest.fixture
def page_file(tmp_path):
    path = tmp_path / "p.jpg"
    Image.new("RGB", (2480, 3508), "white").save(path, "JPEG")
    return path


def test_languages_parses_list_and_drops_osd():
    fake = FakeTesseract()
    assert ocr.languages(fake, exe="tesseract") == ["eng", "deu"]


def test_pick_lang():
    assert ocr.pick_lang("deu+eng", ["eng", "deu"]) == "deu+eng"
    assert ocr.pick_lang("deu+eng", ["eng"]) == "eng"
    assert ocr.pick_lang("fra", ["eng", "deu"]) == "eng"
    assert ocr.pick_lang("deu", ["ita"]) == "ita"
    assert ocr.pick_lang(None, ["deu"]) == "deu"
    assert ocr.pick_lang("deu+eng", []) is None


def test_recognize_uses_available_lang_and_cleans(page_file):
    fake = FakeTesseract(langs=("eng",))
    text = ocr.recognize(page_file, lang="deu+eng", runner=fake, exe="tesseract")
    assert text == "Hallo Welt\n\nSeite 1 von 2"
    cmd = fake.calls[-1]
    assert cmd[cmd.index("-l") + 1] == "eng"
    # verkleinert auf hoechstens 2000 px lange Kante
    assert max(fake.images[-1]) == 2000


def test_recognize_applies_rotation(page_file):
    fake = FakeTesseract()
    ocr.recognize(page_file, rotation=90, runner=fake, exe="tesseract")
    width, height = fake.images[-1]
    assert width > height  # Hochformat um 90 Grad gedreht = quer


def test_recognize_failure_returns_none(page_file):
    assert ocr.recognize(page_file, runner=FakeTesseract(rc=1), exe="tesseract") is None
    assert ocr.recognize(page_file, runner=FakeTesseract(langs=()), exe="tesseract") is None


def test_prepare_image_rotation_direction(tmp_path):
    """Drehung im Uhrzeigersinn wie PDF /Rotate: oben links landet oben rechts."""
    path = tmp_path / "mark.png"
    img = Image.new("L", (200, 100), 255)
    ImageDraw.Draw(img).rectangle((0, 0, 19, 19), fill=0)
    img.save(path)
    out = ocr.prepare_image(path, rotation=90)
    assert out.size == (100, 200)
    assert out.getpixel((95, 5)) == 0
    assert out.getpixel((5, 5)) == 255


def test_page_text_caches_and_invalidates(store, make_session, monkeypatch):
    sid, ids = make_session(2)
    page = store.get_page(ids[0])
    Image.new("RGB", (300, 400), "white").save(store.session_dir(sid) / page["file"], "JPEG")
    fake = FakeTesseract(text="Rechnung 4711")
    monkeypatch.setattr(ocr, "executable", lambda: "tesseract")

    assert ocr.page_text(store, page, runner=fake) == "Rechnung 4711"
    runs = len(fake.images)
    page = store.get_page(ids[0])
    assert page["ocr_done"] == 1
    assert ocr.page_text(store, page, runner=fake) == "Rechnung 4711"
    assert len(fake.images) == runs  # aus dem Zwischenspeicher

    store.update_page(ids[0], rotation=180)
    assert store.get_page(ids[0])["ocr_done"] == 0


def test_page_text_skips_blank_pages(store, make_session):
    _sid, ids = make_session(1)
    store.update_page(ids[0], blank=1)

    def boom(*args, **kwargs):  # pragma: no cover - darf nicht laufen
        raise AssertionError("Tesseract fuer leere Seite aufgerufen")

    assert ocr.page_text(store, store.get_page(ids[0]), runner=boom) == ""
    assert store.get_page(ids[0])["ocr_done"] == 1


def test_migration_adds_columns(tmp_path):
    """Eine Datenbank von 1.2.2 (ohne OCR-Spalten) wird beim Start ergaenzt."""
    import sqlite3

    from store import Store

    db = tmp_path / "old.db"
    con = sqlite3.connect(db)
    con.execute(
        "CREATE TABLE pages (id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL,"
        " position INTEGER NOT NULL, file TEXT NOT NULL, rotation INTEGER NOT NULL DEFAULT 0,"
        " deleted INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL)"
    )
    con.commit()
    con.close()
    Store(db, tmp_path / "sessions")
    con = sqlite3.connect(db)
    cols = {row[1] for row in con.execute("PRAGMA table_info(pages)")}
    assert {"ocr_text", "ocr_done", "skew", "blank", "disabled"} <= cols


def _has_real_tesseract() -> bool:
    return bool(shutil.which("tesseract")) and "eng" in ocr.languages()


@pytest.mark.skipif(not _has_real_tesseract(), reason="tesseract mit eng fehlt")
def test_real_tesseract_reads_text(tmp_path):
    from PIL import ImageFont

    path = tmp_path / "text.png"
    img = Image.new("L", (1600, 400), 255)
    try:
        font = ImageFont.load_default(size=72)
    except TypeError:  # aeltere Pillow ohne Groesse
        font = ImageFont.load_default()
    ImageDraw.Draw(img).text((40, 150), "INVOICE 2024", fill=0, font=font)
    img.save(path)
    text = ocr.recognize(path, lang="eng") or ""
    assert "INVOICE" in text.upper()
