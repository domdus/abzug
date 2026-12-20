"""Gemeinsame Vorbereitung fuer alle Tests.

Die Module unter ``app/`` importieren sich gegenseitig flach (``import store``),
weil der Dienst mit ``WorkingDirectory=/opt/abzug/app`` startet. Die Tests
legen deshalb ``app/`` vorne in ``sys.path``.

``main`` legt beim Import sofort die Datenbank unter ``ABZUG_DATA`` an. Damit
ein Testlauf nie ``/var/lib/abzug`` beruehrt, zeigt die Variable schon vor dem
ersten Import auf ein Wegwerfverzeichnis. Jeder API-Test bekommt zusaetzlich
eine eigene, frische Datenbank (Fixture ``client``).
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

# Vor jedem Import von main: niemals in das echte Datenverzeichnis schreiben.
os.environ["ABZUG_DATA"] = tempfile.mkdtemp(prefix="abzug-test-")
# Die KI-Einstellungen der Entwicklermaschine duerfen keinen Test beeinflussen.
for _name in list(os.environ):
    if _name.startswith("ABZUG_AI_") or _name == "ABZUG_OCR_LANG":
        del os.environ[_name]


@pytest.fixture
def store(tmp_path):
    """Frische Datenbank samt Sitzungsordner im Testverzeichnis."""
    from store import Store

    return Store(tmp_path / "abzug.db", tmp_path / "sessions")


@pytest.fixture
def main_mod(store, tmp_path, monkeypatch):
    """``main`` mit eigener Datenbank: die Endpunkte greifen auf ``main.store`` zu."""
    import main

    monkeypatch.setattr(main, "store", store)
    monkeypatch.setattr(main, "DATA_DIR", tmp_path)
    monkeypatch.setattr(main, "LOG_FILE", tmp_path / "scan.log")
    return main


@pytest.fixture
def client(main_mod):
    from fastapi.testclient import TestClient

    with TestClient(main_mod.app) as test_client:
        yield test_client


@pytest.fixture
def make_session(store):
    """Vorgang mit ``n`` Seiten anlegen (Dateien sind kleine Platzhalter)."""

    def _make(n: int = 3, source: str = "adf") -> tuple[str, list[int]]:
        sid = store.create_session(source, 300, "Color")
        ids = []
        for idx in range(n):
            path = store.session_dir(sid) / f"p-{idx:03d}.jpg"
            path.write_bytes(b"")
            ids.append(store.add_page(sid, path))
        store.set_session(sid, "done", f"{n} Seiten")
        return sid, ids

    return _make
