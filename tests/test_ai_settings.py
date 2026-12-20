"""Einstellungen der KI-Trennung: GET/PUT /api/settings mit Pruefung."""

from __future__ import annotations

import pytest


def test_defaults(client):
    data = client.get("/api/settings").json()
    assert data["ai_split_mode"] == "off"
    assert data["ai_url"] == "http://localhost:11434"
    assert data["ai_model"] == "qwen2.5:14b"
    assert data["ai_threshold"] == pytest.approx(0.9)
    assert data["ai_vision_model"] == ""
    assert data["ai_num_ctx"] == 8192
    assert data["ai_timeout"] == pytest.approx(120.0)
    assert data["ocr_lang"] == "deu+eng"
    assert data["ai_auto_export"] is True
    assert data["ai_export_target"] == ""
    assert isinstance(data["ocr_available"], bool)


def test_put_roundtrip(client):
    res = client.put("/api/settings", json={
        "ai_split_mode": "AUTO",
        "ai_url": "http://ollama.lan:11434/",
        "ai_model": "qwen2.5:7b",
        "ai_threshold": "0,85",
        "ai_vision_model": "qwen2.5vl:7b",
        "ai_num_ctx": 16384,
        "ai_timeout": 60,
        "ocr_lang": "deu",
        "ai_auto_export": False,
        "ai_export_target": "papra",
    })
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["ai_split_mode"] == "auto"
    assert data["ai_url"] == "http://ollama.lan:11434"
    assert data["ai_model"] == "qwen2.5:7b"
    assert data["ai_threshold"] == pytest.approx(0.85)
    assert data["ai_vision_model"] == "qwen2.5vl:7b"
    assert data["ai_num_ctx"] == 16384
    assert data["ai_timeout"] == pytest.approx(60)
    assert data["ocr_lang"] == "deu"
    assert data["ai_auto_export"] is False
    assert data["ai_export_target"] == "papra"


def test_effective_immediately(client, main_mod):
    """Ohne Neustart: die naechste Analyse liest die neuen Werte."""
    assert main_mod.ai_config().mode == "off"
    client.put("/api/settings", json={"ai_split_mode": "semi", "ai_threshold": 0.95})
    cfg = main_mod.ai_config()
    assert cfg.mode == "semi"
    assert cfg.threshold == pytest.approx(0.95)


@pytest.mark.parametrize("payload", [
    {"ai_split_mode": "immer"},
    {"ai_url": "ollama:11434"},
    {"ai_url": "ftp://ollama"},
    {"ai_model": "qwen 2.5"},
    {"ai_vision_model": "a;rm -rf"},
    {"ai_threshold": "hoch"},
    {"ai_threshold": 0.3},
    {"ai_threshold": 90},
    {"ai_num_ctx": 512},
    {"ai_num_ctx": "viel"},
    {"ai_timeout": 1},
    {"ai_timeout": "x"},
    {"ocr_lang": "deu eng"},
    {"ai_export_target": "dropbox"},
])
def test_invalid_values_rejected(client, payload):
    res = client.put("/api/settings", json=payload)
    assert res.status_code == 400, payload
    assert client.get("/api/settings").json()["ai_split_mode"] == "off"


def test_invalid_value_saves_nothing(client):
    res = client.put("/api/settings", json={"ai_split_mode": "semi", "ai_threshold": 7})
    assert res.status_code == 400
    assert client.get("/api/settings").json()["ai_split_mode"] == "off"


def test_empty_value_falls_back_to_env(client, monkeypatch):
    monkeypatch.setenv("ABZUG_AI_MODEL", "llama3.1:8b")
    monkeypatch.setenv("ABZUG_AI_AUTO_EXPORT", "0")
    assert client.get("/api/settings").json()["ai_model"] == "llama3.1:8b"
    assert client.get("/api/settings").json()["ai_auto_export"] is False
    client.put("/api/settings", json={"ai_model": "qwen2.5:14b"})
    assert client.get("/api/settings").json()["ai_model"] == "qwen2.5:14b"
    client.put("/api/settings", json={"ai_model": ""})
    assert client.get("/api/settings").json()["ai_model"] == "llama3.1:8b"


def test_export_target_choice(main_mod, monkeypatch):
    monkeypatch.setattr(main_mod.exporters, "targets", lambda: {"paperless": {}, "papra": {}})
    assert main_mod.ai_export_target() == "paperless"
    main_mod.store.set_settings({"ai_export_target": "papra"})
    assert main_mod.ai_export_target() == "papra"
    monkeypatch.setattr(main_mod.exporters, "targets", lambda: {"paperless": {}})
    assert main_mod.ai_export_target() == "paperless"
    monkeypatch.setattr(main_mod.exporters, "targets", dict)
    assert main_mod.ai_export_target() is None


def test_existing_settings_still_work(client):
    res = client.put("/api/settings", json={"blank_level": 7, "orient_auto": True})
    assert res.status_code == 200
    assert res.json()["blank_level"] == 7
    assert res.json()["orient_auto"] is True


def test_frontend_ships_ai_controls(client):
    """Die Oberflaeche bringt Einstellungsblock, Menue und Fortschrittsleiste mit."""
    html = client.get("/").text
    for needle in ('class="field archive-block design-block ai-block"', 'id="ai-bar"',
                   'data-more="ai-split"', 'data-more="ai-accept-all"', 'name="ai-mode"'):
        assert needle in html
    js = client.get("/assets/app.js").text
    for needle in ("/ai-split", "/suggestions/accept-all", "/api/ai/test", "decorateAiMarker"):
        assert needle in js
    assert 'id="i-sparkles"' in client.get("/assets/icons.svg").text
