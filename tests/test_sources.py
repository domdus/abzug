"""Quelle gegen die Faehigkeiten des Geraets pruefen.

Der ET-4850 bietet nur "--source Flatbed|ADF"; abzug schickte "ADF Duplex"
(Standard der Oberflaeche) und bekam fuenfmal "setting of option --source
failed: Invalid argument". Jetzt: Faehigkeiten per eSCL ScannerCapabilities
bzw. `scanimage -A`, nicht angebotene Quelle -> sofort klare Meldung.
"""

from __future__ import annotations

import pytest
import scanner

from tests.scanfakes import install, source_of

# scanimage -d airscan:e0:EPSON-ET-4850-Series -A (gekuerzt, wie auf CT 106)
ET4850_A = """
All options specific to device `airscan:e0:EPSON-ET-4850-Series':
  Standard:
    --resolution 75|100|150|200|300|600|1200dpi [300]
    --mode Color|Gray [Color]
    --source Flatbed|ADF [Flatbed]
  Geometry:
    -l 0..215.9mm [0]
"""
DUPLEX_A = "    --source Flatbed|ADF|ADF Duplex [Flatbed]\n"
EPSON2_A = "    --source Flatbed|Automatic Document Feeder [Flatbed]\n"

ESCL_ET4850 = """<?xml version="1.0"?>
<scan:ScannerCapabilities xmlns:scan="http://schemas.hp.com/imaging/escl/2011/05/03">
  <scan:Platen><scan:PlatenInputCaps/></scan:Platen>
  <scan:Adf><scan:AdfSimplexInputCaps/></scan:Adf>
</scan:ScannerCapabilities>"""
ESCL_DUPLEX = ESCL_ET4850.replace(
    "<scan:AdfSimplexInputCaps/>", "<scan:AdfSimplexInputCaps/><scan:AdfDuplexInputCaps/>"
)
ESCL_ADF_ONLY = """<scan:ScannerCapabilities xmlns:scan="x">
  <scan:Adf><scan:AdfSimplexInputCaps/><scan:AdfDuplexInputCaps/></scan:Adf>
</scan:ScannerCapabilities>"""


def _no_conf(devices):
    """Nie /etc/sane.d/airscan.conf beschreiben; Zwischenspeicher wie im Original."""
    scanner.forget_devices()


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    # Kein aktives Geraet aus der Umgebung oder einem frueheren Test.
    monkeypatch.setitem(scanner._ACTIVE, "url", "")
    monkeypatch.setattr(scanner, "SCANNER_URL", "")
    scanner.forget_devices()
    yield
    scanner.forget_devices()


# --------------------------------------------------------------------------
# Auswerten
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (ET4850_A, {"flatbed": "Flatbed", "adf": "ADF"}),
        (DUPLEX_A, {"flatbed": "Flatbed", "adf": "ADF", "adf-duplex": "ADF Duplex"}),
        (EPSON2_A, {"flatbed": "Flatbed", "adf": "Automatic Document Feeder"}),
        ("    --mode Color|Gray [Color]\n", None),
        ("", None),
    ],
)
def test_parse_source_option(text, expected):
    assert scanner.parse_source_option(text) == expected


@pytest.mark.parametrize(
    ("xml", "expected"),
    [
        (ESCL_ET4850, ["flatbed", "adf"]),
        (ESCL_DUPLEX, ["flatbed", "adf", "adf-duplex"]),
        (ESCL_ADF_ONLY, ["adf", "adf-duplex"]),
        ("<html>nicht eSCL</html>", None),
    ],
)
def test_parse_escl_capabilities(xml, expected):
    got = scanner.parse_escl_capabilities(xml)
    assert (list(got) if got else None) == expected


# --------------------------------------------------------------------------
# Zwischenspeicher
# --------------------------------------------------------------------------
def test_caps_cached_per_device_and_dropped_on_forget(monkeypatch):
    asked: list = []

    def escl(base, timeout):
        asked.append(base)
        return scanner.parse_escl_capabilities(ESCL_ET4850)

    monkeypatch.setattr(scanner, "_escl_sources", escl)
    a, b = "https://192.168.1.4/eSCL/", "http://192.168.1.77/eSCL/"
    assert list(scanner.source_caps(url=a)) == ["flatbed", "adf"]
    scanner.source_caps(url=a)
    scanner.source_caps(url=b)
    assert asked == [a, b]
    scanner.forget_capabilities()
    scanner.source_caps(url=a)
    assert asked == [a, b, a]


def test_unknown_caps_not_refetched_within_a_minute_but_on_probe(monkeypatch):
    asked: list = []
    monkeypatch.setattr(scanner, "_escl_sources", lambda base, timeout: asked.append(base))
    monkeypatch.setattr(scanner, "_sane_sources", lambda dev, timeout=40: None)
    url = "https://192.168.1.4/eSCL/"
    assert scanner.source_caps(url=url) is None
    assert scanner.source_caps(url=url) is None
    assert len(asked) == 1
    scanner.source_caps("airscan:e0:X", url=url, probe=True)
    assert len(asked) == 2


def test_non_escl_backend_uses_scanimage_A(monkeypatch):
    monkeypatch.setattr(scanner, "_escl_sources", lambda base, timeout: pytest.fail("kein eSCL"))
    calls: list = []

    def run(cmd, **kw):
        calls.append(cmd)
        import subprocess
        return subprocess.CompletedProcess(cmd, 0, stdout=EPSON2_A, stderr="")

    monkeypatch.setattr(scanner, "scanimage", lambda: "scanimage")
    monkeypatch.setattr(scanner.subprocess, "run", run)
    caps = scanner.source_caps("epson2:net:192.168.1.4", url="https://192.168.1.4/eSCL/", probe=True)
    assert caps == {"flatbed": "Flatbed", "adf": "Automatic Document Feeder"}
    assert calls == [["scanimage", "-d", "epson2:net:192.168.1.4", "-A"]]


# --------------------------------------------------------------------------
# Scan
# --------------------------------------------------------------------------
def test_unsupported_source_fails_before_waking(monkeypatch, tmp_path):
    calls = install(monkeypatch, tmp_path, lambda cmd: ([], 0))
    monkeypatch.setattr(scanner, "_escl_sources",
                        lambda base, timeout: scanner.parse_escl_capabilities(ESCL_ET4850))
    woken: list = []
    monkeypatch.setattr(scanner, "ensure_ready", lambda *a, **k: woken.append(1))
    monkeypatch.setitem(scanner._ACTIVE, "url", "https://192.168.1.4/eSCL/")
    with pytest.raises(scanner.UnsupportedSource, match="„Duplex“ .*verfügbar: Flachbett, Einzug"):
        scanner.scan(tmp_path / "run", source="adf-duplex", device="airscan:e0:EPSON-ET-4850-Series")
    assert calls == [] and woken == []


def test_unknown_caps_are_probed_after_waking(monkeypatch, tmp_path):
    """Drucker schlief (eSCL stumm): nach dem Aufwecken per scanimage -A pruefen."""
    calls = install(monkeypatch, tmp_path, lambda cmd: ([], 0))
    monkeypatch.setattr(scanner, "_sane_sources",
                        lambda dev, timeout=40: scanner.parse_source_option(ET4850_A))
    with pytest.raises(scanner.UnsupportedSource):
        scanner.scan(tmp_path / "run", source="adf-duplex", device="airscan:e0:X")
    assert calls == []


def test_backend_source_name_is_used(monkeypatch, tmp_path):
    calls = install(monkeypatch, tmp_path, lambda cmd: ([], 0))
    monkeypatch.setattr(scanner, "_sane_sources",
                        lambda dev, timeout=40: scanner.parse_source_option(EPSON2_A))
    scanner.scan(tmp_path / "run", source="adf", device="epson2:net:10.0.0.9", attempts=1)
    assert source_of(calls[0]) == "Automatic Document Feeder"


def test_source_rejected_despite_unknown_caps_names_offered(monkeypatch, tmp_path):
    """Faehigkeiten erst nach dem Fehlschlag bekannt: Meldung nennt das Angebot."""
    install(monkeypatch, tmp_path, lambda cmd: (
        ["scanimage: setting of option --source failed (Invalid argument)"], 1))
    probes = iter([None, scanner.parse_source_option(ET4850_A)])
    monkeypatch.setattr(scanner, "_sane_sources", lambda dev, timeout=40: next(probes))
    res = scanner.scan(tmp_path / "run", source="adf-duplex", device="airscan:e0:X")
    assert res["deterministic"] is True
    assert "verfügbar: Flachbett, Einzug" in res["error"]


# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------
ET4850 = {"name": "EPSON ET-4850 Series", "url": "https://192.168.1.4/eSCL"}


def test_api_lists_sources_of_active_device(client, monkeypatch):
    seen: list = []

    def escl(base, timeout):
        seen.append(base)
        xml = ESCL_ET4850 if "192.168.1.4" in base else ESCL_DUPLEX
        return scanner.parse_escl_capabilities(xml)

    monkeypatch.setattr(scanner, "_escl_sources", escl)
    monkeypatch.setattr(scanner, "write_airscan_conf", _no_conf)
    client.post("/api/devices", json=ET4850)
    res = client.get("/api/devices/active/sources").json()
    assert res == {"device": "EPSON-ET-4850-Series", "known": True, "sources": ["flatbed", "adf"]}

    client.post("/api/devices", json={"name": "Keller", "url": "http://192.168.1.77/eSCL"})
    client.put("/api/devices/active", json={"id": "Keller"})
    res = client.get("/api/devices/active/sources").json()
    assert res["sources"] == ["flatbed", "adf", "adf-duplex"]
    # Wechsel verwirft den Zwischenspeicher: beide Geraete wurden gefragt.
    assert len(seen) == 2


def test_api_sources_unknown_when_asleep(client, monkeypatch):
    monkeypatch.setattr(scanner, "_escl_sources", lambda base, timeout: None)
    monkeypatch.setattr(scanner, "write_airscan_conf", _no_conf)
    client.post("/api/devices", json=ET4850)
    assert client.get("/api/devices/active/sources").json()["sources"] is None


def test_start_scan_rejects_known_unsupported_source(client, main_mod, monkeypatch):
    monkeypatch.setattr(scanner, "_escl_sources",
                        lambda base, timeout: scanner.parse_escl_capabilities(ESCL_ET4850))
    monkeypatch.setattr(scanner, "write_airscan_conf", _no_conf)
    monkeypatch.setattr(scanner, "state", lambda: {"reachable": True, "state": "Idle"})
    started: list = []
    monkeypatch.setattr(main_mod, "_run_scan", lambda *a, **k: started.append(a))
    client.post("/api/devices", json=ET4850)
    client.get("/api/devices/active/sources")
    before = len(main_mod.store.list_sessions(100))

    res = client.post("/api/scan", json={"source": "adf-duplex"})
    assert res.status_code == 400
    assert "„Duplex“ wird von diesem Scanner nicht unterstützt" in res.json()["detail"]
    assert started == [] and len(main_mod.store.list_sessions(100)) == before
    assert main_mod._scan_state["running"] is False

    assert client.post("/api/scan", json={"source": "adf"}).status_code == 200
    main_mod._scan_state["running"] = False


def test_unsupported_source_shows_as_error_in_session(main_mod, store, monkeypatch):
    def boom(**kw):
        raise scanner.UnsupportedSource("„Duplex“ wird von diesem Scanner nicht unterstützt (verfügbar: Flachbett, Einzug). Andere Quelle wählen.")

    monkeypatch.setattr(scanner, "scan", boom)
    monkeypatch.setattr(main_mod, "_use_active_device", lambda: None)
    monkeypatch.setattr(main_mod, "_device_arg", lambda: "airscan:e0:X")
    sid = store.create_session("adf-duplex", 300, "Color")
    main_mod._run_scan(sid, "adf-duplex", 300, "Color", 200)
    sess = store.get_session(sid)
    assert sess["status"] == "error"
    assert sess["message"].startswith("„Duplex“ wird")


def test_frontend_knows_endpoint_and_disables_sources():
    """Grobe Pruefung der Oberflaeche (kein Browser im Test)."""
    from pathlib import Path

    js = (Path(__file__).parent.parent / "web" / "assets" / "app.js").read_text()
    assert "/api/devices/active/sources" in js
    assert "input.disabled = !ok" in js
    assert "nicht unterstützt – „" in js
