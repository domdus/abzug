"""Alle PDF-Wege bauen gleich: ohne stillgelegte Seiten, begradigt, gedreht.

``_document_pdf`` (Dokument-PDF und Dokument-Export) uebernahm stillgelegte
Seiten und ignorierte die Begradigung, waehrend Auswahl-Download und
Seiten-Export beides beachteten. Ausserdem lieferte es nach Drehen oder
Stilllegen ein altes, zwischengespeichertes PDF.
"""

from __future__ import annotations

import re

import pytest
from PIL import Image


@pytest.fixture
def jpeg_session(store):
    """Vorgang mit drei echten (kleinen) JPEG-Seiten."""
    sid = store.create_session("adf", 300, "Color")
    ids = []
    for idx in range(3):
        path = store.session_dir(sid) / f"p-{idx:03d}.jpg"
        Image.new("RGB", (120, 160), (255, 255, 255)).save(path, "JPEG", dpi=(100, 100))
        ids.append(store.add_page(sid, path))
    store.set_session(sid, "done", "3 Seiten")
    return sid, ids


def _page_count(pdf: bytes) -> int:
    return int(re.search(rb"/Type /Pages /Count (\d+)", pdf).group(1))


def _make_doc(client, sid, ids) -> int:
    res = client.post(f"/api/sessions/{sid}/split", json={"groups": [{"pages": ids, "name": "D"}]})
    return res.json()["documents"][0]["id"]


def test_document_pdf_skips_disabled_page(client, jpeg_session):
    sid, ids = jpeg_session
    did = _make_doc(client, sid, ids)
    client.post(f"/api/pages/{ids[1]}/disabled", json={"disabled": True})
    pdf = client.get(f"/api/documents/{did}/pdf").content
    assert _page_count(pdf) == 2


def test_document_pdf_uses_deskewed_image(client, main_mod, jpeg_session, monkeypatch):
    sid, ids = jpeg_session
    did = _make_doc(client, sid, ids)
    main_mod.store.update_page(ids[0], skew=1.5)
    used: list = []
    real = main_mod.build_pdf
    monkeypatch.setattr(main_mod, "build_pdf", lambda pages: used.extend(pages) or real(pages))
    client.get(f"/api/documents/{did}/pdf")
    assert used[0][0].name.endswith("-s150.jpg")
    assert used[1][0].name == "p-001.jpg"


def test_document_pdf_not_stale_after_rotate(client, jpeg_session):
    sid, ids = jpeg_session
    did = _make_doc(client, sid, ids)
    first = client.get(f"/api/documents/{did}/pdf").content
    assert b"/Rotate" not in first
    client.post(f"/api/pages/{ids[2]}/rotate", json={"delta": 90})
    second = client.get(f"/api/documents/{did}/pdf").content
    assert b"/Rotate 90" in second


def test_selection_pdf_matches_document_pdf(client, jpeg_session):
    """Auswahl-Download und Dokument-PDF liefern dieselben Seiten."""
    sid, ids = jpeg_session
    did = _make_doc(client, sid, ids)
    client.post(f"/api/pages/{ids[0]}/disabled", json={"disabled": True})
    sel = client.get("/api/pages/pdf", params={"ids": ",".join(map(str, ids))}).content
    doc = client.get(f"/api/documents/{did}/pdf").content
    assert _page_count(sel) == _page_count(doc) == 2


def test_selection_pdf_all_disabled_is_rejected(client, jpeg_session):
    """Nur stillgelegte Seiten: klare 400 statt eines PDF ohne Seiten."""
    _sid, ids = jpeg_session
    for pid in ids:
        client.post(f"/api/pages/{pid}/disabled", json={"disabled": True})
    res = client.get("/api/pages/pdf", params={"ids": ",".join(map(str, ids))})
    assert res.status_code == 400


def test_selection_zip_skips_group_without_active_pages(client, jpeg_session):
    """Zwei Dokumente, eines komplett stillgelegt: ein einzelnes PDF statt ZIP."""
    sid, ids = jpeg_session
    client.post(f"/api/sessions/{sid}/splits", json={"page_id": ids[2]})
    client.post(f"/api/pages/{ids[2]}/disabled", json={"disabled": True})
    res = client.get("/api/pages/pdf", params={"ids": ",".join(map(str, ids))})
    assert res.headers["content-type"] == "application/pdf"
    assert _page_count(res.content) == 2


def test_merge_with_deleted_first_page_is_404(client, jpeg_session):
    _sid, ids = jpeg_session
    client.delete(f"/api/pages/{ids[0]}")
    res = client.post("/api/pages/merge", json={"ids": [ids[0]]})
    assert res.status_code == 404
