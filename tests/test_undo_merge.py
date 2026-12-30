"""Regression: Zusammenfuehren einer Einzelseite liess sich nicht rueckgaengig machen.

``merge_pages`` schrieb ``{"page_id": pid}`` in den Verlauf, ``undo`` las aber
``data["page_ids"][0]`` - das Ergebnis war ein KeyError und damit HTTP 500.
"""

from __future__ import annotations


def _undo_latest(client):
    hid = client.get("/api/history").json()["items"][0]["id"]
    return client.post(f"/api/history/{hid}/undo", json={})


def test_merge_single_page_undo_removes_both_splits(client, make_session):
    sid, ids = make_session(4)
    res = client.post("/api/pages/merge", json={"ids": [ids[1]]})
    assert res.status_code == 200
    assert sorted(res.json()["splits"]) == sorted([ids[1], ids[2]])

    res = _undo_latest(client)
    assert res.status_code == 200, res.text
    assert client.get(f"/api/sessions/{sid}").json()["splits"] == []


def test_merge_single_page_undo_keeps_existing_split(client, make_session):
    """Ein Trenner, der schon vorher da war, bleibt nach dem Rueckgaengig stehen."""
    sid, ids = make_session(4)
    client.post(f"/api/sessions/{sid}/splits", json={"page_id": ids[2]})
    client.post("/api/pages/merge", json={"ids": [ids[1]]})
    assert _undo_latest(client).status_code == 200
    assert client.get(f"/api/sessions/{sid}").json()["splits"] == [ids[2]]


def test_undo_legacy_entry_with_page_id(client, main_mod, make_session):
    """Alte Verlaufseintraege (vor dem Fix gespeichert) duerfen keinen 500 ausloesen."""
    sid, ids = make_session(3)
    main_mod.store.set_split(sid, ids[1], True)
    main_mod.store.push_history("split_add", "Trenner gesetzt", {"sid": sid, "page_id": ids[1]})
    assert _undo_latest(client).status_code == 200
    assert client.get(f"/api/sessions/{sid}").json()["splits"] == []


# --------------------------------------------------------------------------
# Mehrere Seiten: Rueckgaengig stellt Reihenfolge UND Trenner wieder her.
# --------------------------------------------------------------------------
def _state(client, sid):
    data = client.get(f"/api/sessions/{sid}").json()
    return [p["id"] for p in data["pages"]], sorted(data["splits"])


def test_merge_pages_undo_restores_splits(client, make_session):
    """Trenner zwischen den gewaehlten Seiten kommen beim Rueckgaengig zurueck."""
    sid, ids = make_session(5)
    for pid in (ids[1], ids[3]):
        client.post(f"/api/sessions/{sid}/splits", json={"page_id": pid})
    before = _state(client, sid)

    res = client.post("/api/pages/merge", json={"ids": [ids[2], ids[3]]})
    assert res.status_code == 200
    # ids[3] liegt jetzt innerhalb des Dokuments, davor/danach je ein Trenner.
    assert sorted(res.json()["splits"]) == sorted([ids[1], ids[2], ids[4]])

    assert _undo_latest(client).status_code == 200
    assert _state(client, sid) == before


def test_merge_noncontiguous_undo_restores_order_and_splits(client, make_session):
    sid, ids = make_session(5)
    client.post(f"/api/sessions/{sid}/splits", json={"page_id": ids[2]})
    before = _state(client, sid)

    res = client.post("/api/pages/merge", json={"ids": [ids[0], ids[3]]})
    assert res.status_code == 200
    body = res.json()
    assert body["pages"][:2] == [ids[0], ids[3]]
    assert body["reordered"] is True

    assert _undo_latest(client).status_code == 200
    assert _state(client, sid) == before


def test_merge_contiguous_reports_not_reordered(client, make_session):
    _sid, ids = make_session(4)
    res = client.post("/api/pages/merge", json={"ids": [ids[1], ids[2]]})
    assert res.json()["reordered"] is False


def test_merge_undo_keeps_later_unrelated_split(client, make_session):
    """Rueckgaengig nimmt nur die eigenen Trenner zurueck, nicht spaetere."""
    sid, ids = make_session(6)
    client.post("/api/pages/merge", json={"ids": [ids[1], ids[2]]})
    merge_hid = client.get("/api/history").json()["items"][0]["id"]
    client.post(f"/api/sessions/{sid}/splits", json={"page_id": ids[5]})

    assert client.post(f"/api/history/{merge_hid}/undo", json={}).status_code == 200
    assert _state(client, sid)[1] == [ids[5]]


def test_undo_legacy_reorder_entry(client, main_mod, make_session):
    """Alte reorder-Eintraege ohne Trennerangaben stellen weiter die Reihenfolge her."""
    sid, ids = make_session(3)
    main_mod.store.push_history("reorder", "Seiten zusammengefügt", {"sid": sid, "before": ids})
    main_mod.store.reorder(sid, list(reversed(ids)))
    assert _undo_latest(client).status_code == 200
    assert _state(client, sid)[0] == ids
