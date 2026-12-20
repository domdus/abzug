"""Trenner gehoeren zu genau einem Vorgang.

``Store.set_split(active=False)`` loeschte ohne ``session_id``-Filter; der
Endpunkt nahm ausserdem Seiten aus fremden Vorgaengen an.
"""

from __future__ import annotations


def test_set_split_off_only_touches_own_session(store, make_session):
    sid_a, ids_a = make_session(2)
    sid_b, _ = make_session(2)
    # Derselbe Seiteneintrag unter zwei Vorgaengen (so entstanden ueber den
    # Endpunkt ohne Pruefung, siehe unten).
    store.set_split(sid_a, ids_a[1], True)
    store.set_split(sid_b, ids_a[1], True)

    store.set_split(sid_b, ids_a[1], False)

    assert store.get_splits(sid_a) == [ids_a[1]]
    assert store.get_splits(sid_b) == []


def test_split_endpoint_rejects_page_of_other_session(client, make_session):
    sid_a, _ = make_session(2)
    _, ids_b = make_session(2)
    res = client.post(f"/api/sessions/{sid_a}/splits", json={"page_id": ids_b[1]})
    assert res.status_code == 404
    assert client.get(f"/api/sessions/{sid_a}").json()["splits"] == []


def test_split_endpoint_toggles_own_page(client, make_session):
    sid, ids = make_session(3)
    assert client.post(f"/api/sessions/{sid}/splits", json={"page_id": ids[1]}).json()["splits"] == [ids[1]]
    res = client.post(f"/api/sessions/{sid}/splits", json={"page_id": ids[1], "active": False})
    assert res.json()["splits"] == []
