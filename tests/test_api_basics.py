"""Rauchtest der HTTP-Schnittstelle: laeuft die App ohne Scanner und Archiv?"""

from __future__ import annotations


def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert "version" in res.json()


def test_session_roundtrip(client, make_session):
    sid, ids = make_session(3)
    res = client.get(f"/api/sessions/{sid}")
    assert res.status_code == 200
    assert [p["id"] for p in res.json()["pages"]] == ids


def test_split_and_undo(client, make_session):
    sid, ids = make_session(3)
    res = client.post(f"/api/sessions/{sid}/splits", json={"page_id": ids[1]})
    assert res.json()["splits"] == [ids[1]]
    hid = client.get("/api/history").json()["items"][0]["id"]
    res = client.post(f"/api/history/{hid}/undo", json={})
    assert res.status_code == 200
    assert client.get(f"/api/sessions/{sid}").json()["splits"] == []
