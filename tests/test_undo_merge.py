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
