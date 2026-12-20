"""Aktives Geraet: Einstellungen vor Umgebung, Wechsel ohne Neustart.

Kein Test spricht mit einem echten Scanner: `scanimage -L` und die
eSCL-Abfragen werden ersetzt.
"""

from __future__ import annotations

import json
import subprocess

import pytest

import scanner

# Reale Ausgabe von CT 106 (ET-4850): airscan.conf-Eintrag (e0), derselbe
# Drucker per mDNS (e1), dazu escl- und epson2-Backend.
REAL_L = (
    "device `escl:https://192.168.1.4:443' is a ESCL EPSON ET-4850 Series SSL flatbed scanner\n"
    "device `epson2:net:192.168.1.4' is a Epson PID 1188 flatbed scanner\n"
    "device `airscan:e0:EPSON-ET-4850-Series' is a eSCL EPSON-ET-4850-Series ip=192.168.1.4 scanner\n"
    "device `airscan:e1:EPSON ET-4850 Series' is a eSCL EPSON ET-4850 Series ip=192.168.1.4 scanner\n"
)
EPSON_NOISE = (
    "<!DOCTYPE html>\n<html><head><title>EPSON ET-4850 Series</title></head>\n"
    "<body><p>device `<b>' is a <i>html</i></p></body></html>\n"
)
STATUS_XML = (
    "<scan:ScannerStatus><pwg:State>Idle</pwg:State>"
    "<scan:AdfState>ScannerAdfLoaded</scan:AdfState></scan:ScannerStatus>"
)
ET4850 = {"id": "EPSON-ET-4850-Series", "name": "EPSON ET-4850 Series", "url": "https://192.168.1.4/eSCL"}


@pytest.fixture(autouse=True)
def clean(monkeypatch, tmp_path):
    """Keine Umgebung, keine Zwischenspeicher, airscan.conf im Testordner."""
    monkeypatch.delenv("ABZUG_DEVICE", raising=False)
    monkeypatch.delenv("ABZUG_SCANNER_URL", raising=False)
    monkeypatch.setattr(scanner, "AIRSCAN_CONF", tmp_path / "airscan.conf")
    monkeypatch.setattr(scanner, "scanimage", lambda: "/usr/bin/scanimage")
    scanner.forget_devices()
    yield
    scanner.forget_devices()


def fake_list(monkeypatch, stdout: str, stderr: str = EPSON_NOISE) -> list:
    """`scanimage -L` ersetzen; liefert die Liste der Aufrufe zurueck."""
    calls: list = []

    def run(cmd, **kwargs):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout=stdout, stderr=stderr)

    monkeypatch.setattr(scanner.subprocess, "run", run)
    return calls


def fake_http(monkeypatch, body: str = STATUS_XML) -> list:
    """eSCL-Abfragen ersetzen; liefert die abgefragten Adressen zurueck."""
    seen: list = []

    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self, *args):
            return body.encode()

    def urlopen(req, timeout=None, context=None):
        seen.append(req if isinstance(req, str) else (req.get_method(), req.full_url))
        return Resp()

    monkeypatch.setattr(scanner.urllib.request, "urlopen", urlopen)
    return seen


def settings(active: str = "", devices: list | None = None) -> dict:
    return {"active_device": active, "devices": json.dumps(devices or [])}


# --------------------------------------------------------------------------
# aktives Geraet
# --------------------------------------------------------------------------
def test_active_device_from_settings_beats_env(monkeypatch):
    monkeypatch.setenv("ABZUG_SCANNER_URL", "https://10.0.0.9/eSCL/")
    monkeypatch.setenv("ABZUG_DEVICE", "airscan:e0:Alt")
    monkeypatch.setattr(scanner, "settings_source", lambda: settings(ET4850["id"], [ET4850]))
    dev = scanner.active_device()
    assert dev == {
        "id": "EPSON-ET-4850-Series",
        "name": "EPSON ET-4850 Series",
        "url": "https://192.168.1.4/eSCL/",
        "sane": "",
    }


@pytest.mark.parametrize(
    "stored",
    [
        settings(),  # nichts angelegt
        settings("weg", [ET4850]),  # aktives Geraet geloescht
        {"active_device": "x", "devices": "kein json"},
    ],
)
def test_active_device_falls_back_to_env(monkeypatch, stored):
    monkeypatch.setenv("ABZUG_SCANNER_URL", "https://10.0.0.9/eSCL")
    monkeypatch.setenv("ABZUG_DEVICE", "airscan:e0:Alt")
    monkeypatch.setattr(scanner, "settings_source", lambda: stored)
    dev = scanner.active_device()
    assert dev["id"] == ""
    assert dev["url"] == "https://10.0.0.9/eSCL/"
    assert dev["sane"] == "airscan:e0:Alt"


def test_active_device_is_read_fresh(monkeypatch):
    current = {"s": settings()}
    monkeypatch.setattr(scanner, "settings_source", lambda: current["s"])
    assert scanner.active_device()["url"] == ""
    current["s"] = settings(ET4850["id"], [ET4850])
    assert scanner.active_device()["url"] == "https://192.168.1.4/eSCL/"


def test_active_device_without_source_or_broken_source(monkeypatch):
    monkeypatch.setenv("ABZUG_SCANNER_URL", "http://10.0.0.9/eSCL/")
    monkeypatch.setattr(scanner, "settings_source", None)
    assert scanner.active_device()["url"] == "http://10.0.0.9/eSCL/"

    def broken():
        raise RuntimeError("Datenbank gesperrt")

    monkeypatch.setattr(scanner, "settings_source", broken)
    assert scanner.active_device()["url"] == "http://10.0.0.9/eSCL/"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("https://192.168.1.4/eSCL", "https://192.168.1.4/eSCL/"),
        ("https://192.168.1.4/eSCL/", "https://192.168.1.4/eSCL/"),
        ("  http://192.168.1.50/eSCL//  ", "http://192.168.1.50/eSCL/"),
        ("http://192.168.1.50:8080/escl", "http://192.168.1.50:8080/escl/"),
        ("https://192.168.1.4", "https://192.168.1.4/eSCL/"),
        ("https://192.168.1.4/", "https://192.168.1.4/eSCL/"),
        ("192.168.1.4/eSCL", "https://192.168.1.4/eSCL/"),
        ("", ""),
    ],
)
def test_normalize_url(raw, expected):
    assert scanner.normalize_url(raw) == expected


def test_state_uses_active_url(monkeypatch):
    monkeypatch.setattr(scanner, "settings_source", lambda: settings(ET4850["id"], [ET4850]))
    seen = fake_http(monkeypatch)
    info = scanner.state()
    assert seen == ["https://192.168.1.4/eSCL/ScannerStatus"]
    assert info == {"reachable": True, "state": "Idle", "adf": "ScannerAdfLoaded", "jobs": 0}


def test_state_without_any_url_is_unreachable(monkeypatch):
    monkeypatch.setattr(scanner, "settings_source", lambda: settings())
    seen = fake_http(monkeypatch)
    assert scanner.state()["reachable"] is False
    assert seen == []


def test_clear_stale_jobs_uses_active_url(monkeypatch):
    monkeypatch.setattr(scanner, "settings_source", lambda: settings(ET4850["id"], [ET4850]))
    xml = STATUS_XML + "<pwg:JobUri>/eSCL/ScanJobs/abc</pwg:JobUri>"
    seen = fake_http(monkeypatch, xml)
    assert scanner.clear_stale_jobs() == 1
    assert seen[-1] == ("DELETE", "https://192.168.1.4/eSCL/ScanJobs/abc")


# --------------------------------------------------------------------------
# SANE-Adresse
# --------------------------------------------------------------------------
def test_list_devices_ignores_epson_noise(monkeypatch):
    fake_list(monkeypatch, REAL_L + EPSON_NOISE, EPSON_NOISE)
    ids = [d["id"] for d in scanner.list_devices()]
    assert ids == [
        "escl:https://192.168.1.4:443",
        "epson2:net:192.168.1.4",
        "airscan:e0:EPSON-ET-4850-Series",
        "airscan:e1:EPSON ET-4850 Series",
    ]


def test_resolve_prefers_airscan_conf_id(monkeypatch):
    fake_list(monkeypatch, REAL_L)
    got = scanner.resolve_sane_id(ET4850["name"], ET4850["id"], ET4850["url"])
    assert got == "airscan:e0:EPSON-ET-4850-Series"


def test_resolve_by_name_when_conf_entry_missing(monkeypatch):
    # Ohne airscan.conf-Eintrag: nur der mDNS-Name ist da.
    out = "\n".join(l for l in REAL_L.splitlines() if ":e0:" not in l)
    fake_list(monkeypatch, out)
    got = scanner.resolve_sane_id(ET4850["name"], ET4850["id"], ET4850["url"])
    assert got == "airscan:e1:EPSON ET-4850 Series"


def test_resolve_by_ip_prefers_airscan(monkeypatch):
    fake_list(monkeypatch, REAL_L)
    got = scanner.resolve_sane_id("Buero", "Buero", "https://192.168.1.4/eSCL")
    assert got == "airscan:e0:EPSON-ET-4850-Series"


def test_resolve_by_ip_escl_before_epson2(monkeypatch):
    out = "\n".join(l for l in REAL_L.splitlines() if "airscan:" not in l)
    fake_list(monkeypatch, out)
    assert scanner.resolve_sane_id("Buero", "Buero", "https://192.168.1.4/eSCL") == (
        "escl:https://192.168.1.4:443"
    )


def test_resolve_ip_needs_exact_host(monkeypatch):
    fake_list(monkeypatch, REAL_L)
    assert scanner.resolve_sane_id("Buero", "Buero", "https://192.168.1.40/eSCL") == ""


def test_resolve_env_only_for_same_device(monkeypatch):
    """ABZUG_DEVICE gilt ohne Geraet; mit Geraet nur, wenn es dasselbe meint."""
    monkeypatch.setenv("ABZUG_DEVICE", "airscan:e0:Alt")
    fake_list(monkeypatch, "")
    assert scanner.resolve_sane_id("") == "airscan:e0:Alt"
    # Anderes Geraet: nicht still am alten Drucker scannen.
    assert scanner.resolve_sane_id("Buero", "Buero", "https://10.0.0.9/eSCL") == ""
    # Dasselbe Geraet ueber ID, Name oder IP: der Pin gilt.
    assert scanner.resolve_sane_id("Alt", "Alt-1", "https://10.0.0.9/eSCL") == "airscan:e0:Alt"
    monkeypatch.setenv("ABZUG_DEVICE", "escl:https://10.0.0.9:443")
    assert scanner.resolve_sane_id("Buero", "Buero", "https://10.0.0.9/eSCL") == (
        "escl:https://10.0.0.9:443"
    )
    assert scanner.resolve_sane_id("Buero", "Buero", "https://10.0.0.90/eSCL") == ""


def test_resolve_uses_conf_position_when_sane_lists_nothing(monkeypatch):
    """Drucker schlaeft, `scanimage -L` ist leer: ID aus airscan.conf, nicht der Name."""
    keller = {"id": "Keller", "name": "Keller", "url": "http://192.168.1.77/eSCL"}
    scanner.write_airscan_conf([keller, ET4850])
    calls = fake_list(monkeypatch, "")
    args = (ET4850["name"], ET4850["id"], ET4850["url"])
    assert scanner.resolve_sane_id(*args) == "airscan:e1:EPSON-ET-4850-Series"
    # Nicht zwischengespeichert: beim naechsten Mal wird SANE wieder gefragt.
    fake_list(monkeypatch, REAL_L)
    assert scanner.resolve_sane_id(*args) == "airscan:e0:EPSON-ET-4850-Series"
    assert len(calls) == 1


def test_resolve_name_with_colons_is_not_a_sane_id(monkeypatch):
    fake_list(monkeypatch, REAL_L)
    got = scanner.resolve_sane_id("Buero: Epson: oben", "Buero-Epson-oben", "https://192.168.1.4/eSCL")
    assert got == "airscan:e0:EPSON-ET-4850-Series"


def test_resolve_keeps_full_sane_ids(monkeypatch):
    calls = fake_list(monkeypatch, REAL_L)
    assert scanner.resolve_sane_id("airscan:e3:X") == "airscan:e3:X"
    assert calls == []


def test_resolve_cache_dropped_when_conf_written(monkeypatch):
    # Erst ist das Geraet nur per IP (escl) zu finden; nach dem Schreiben von
    # airscan.conf muss die airscan-Adresse greifen - ohne Neustart.
    out = "\n".join(l for l in REAL_L.splitlines() if "airscan:" not in l)
    calls = fake_list(monkeypatch, out)
    args = (ET4850["name"], ET4850["id"], ET4850["url"])
    assert scanner.resolve_sane_id(*args).startswith("escl:")
    assert scanner.resolve_sane_id(*args).startswith("escl:")
    assert len(calls) == 1  # zwischengespeichert

    assert scanner.write_airscan_conf([ET4850]) is None
    assert scanner.AIRSCAN_CONF.read_text() == (
        '[devices]\n"EPSON-ET-4850-Series" = https://192.168.1.4/eSCL\n'
    )
    fake_list(monkeypatch, REAL_L)
    assert scanner.resolve_sane_id(*args) == "airscan:e0:EPSON-ET-4850-Series"


# --------------------------------------------------------------------------
# pick_device
# --------------------------------------------------------------------------
def test_pick_device_pinned_and_env(monkeypatch):
    monkeypatch.setattr(scanner, "settings_source", lambda: settings())
    calls = fake_list(monkeypatch, REAL_L)
    assert scanner.pick_device("airscan:e0:X") == "airscan:e0:X"
    monkeypatch.setenv("ABZUG_DEVICE", "airscan:e0:Env")
    assert scanner.pick_device(None) == "airscan:e0:Env"
    assert calls == []


def test_pick_device_single_airscan(monkeypatch):
    monkeypatch.setattr(scanner, "settings_source", lambda: settings())
    fake_list(
        monkeypatch,
        "device `escl:https://10.0.0.9:443' is a ESCL X SSL flatbed scanner\n"
        "device `airscan:e0:X' is a eSCL X ip=10.0.0.9 scanner\n",
    )
    assert scanner.pick_device(None) == "airscan:e0:X"


def test_pick_device_single_other(monkeypatch):
    monkeypatch.setattr(scanner, "settings_source", lambda: settings())
    fake_list(monkeypatch, "device `escl:https://10.0.0.9:443' is a ESCL X SSL flatbed scanner\n")
    assert scanner.pick_device(None) == "escl:https://10.0.0.9:443"


def test_pick_device_refuses_to_guess(monkeypatch):
    monkeypatch.setattr(scanner, "settings_source", lambda: settings())
    fake_list(monkeypatch, REAL_L)
    with pytest.raises(RuntimeError, match="mehrere gefunden"):
        scanner.pick_device(None)


def test_pick_device_names_active_device(monkeypatch):
    monkeypatch.setattr(scanner, "settings_source", lambda: settings(ET4850["id"], [ET4850]))
    fake_list(monkeypatch, REAL_L)
    with pytest.raises(RuntimeError, match="EPSON ET-4850 Series"):
        scanner.pick_device(None)


def test_pick_device_nothing_found(monkeypatch):
    monkeypatch.setattr(scanner, "settings_source", lambda: settings())
    fake_list(monkeypatch, "", EPSON_NOISE)
    with pytest.raises(RuntimeError, match="Kein Scanner gefunden"):
        scanner.pick_device(None)


# --------------------------------------------------------------------------
# HTTP: Geraetewechsel ohne Neustart
# --------------------------------------------------------------------------
def test_status_follows_device_change(client, main_mod, monkeypatch):
    monkeypatch.setenv("ABZUG_SCANNER_URL", "https://10.0.0.9/eSCL/")
    seen = fake_http(monkeypatch)

    # Nur Umgebung: die alte Adresse wird gefragt.
    res = client.get("/api/status").json()["scanner"]
    assert res["reachable"] is True
    assert seen[-1] == "https://10.0.0.9/eSCL/ScannerStatus"

    # Geraet anlegen (ohne Slash, wie die Oberflaeche speichert): sofort aktiv.
    res = client.post("/api/devices", json={"name": ET4850["name"], "url": ET4850["url"]})
    assert res.status_code == 200
    assert res.json()["active"] == "EPSON-ET-4850-Series"
    status = client.get("/api/status").json()["scanner"]
    assert status["device"] == "EPSON ET-4850 Series"
    assert seen[-1] == "https://192.168.1.4/eSCL/ScannerStatus"

    # Zweites Geraet anlegen und in der Oberflaeche umschalten.
    client.post("/api/devices", json={"name": "Keller", "url": "http://192.168.1.77/eSCL/"})
    res = client.put("/api/devices/active", json={"id": "Keller"})
    assert res.status_code == 200, res.text
    assert res.json() == {"active": "Keller"}
    assert client.get("/api/status").json()["scanner"]["device"] == "Keller"
    assert seen[-1] == "http://192.168.1.77/eSCL/ScannerStatus"

    # Adresse aendern wirkt ebenfalls sofort.
    client.put("/api/devices/Keller", json={"name": "Keller", "url": "http://192.168.1.78/eSCL"})
    client.get("/api/status")
    assert seen[-1] == "http://192.168.1.78/eSCL/ScannerStatus"


def test_set_active_unknown_device(client):
    res = client.put("/api/devices/active", json={"id": "gibtsnicht"})
    assert res.status_code == 404


def test_device_arg_uses_active_device(client, main_mod, monkeypatch):
    fake_list(monkeypatch, REAL_L)
    assert main_mod._device_arg() is None
    monkeypatch.setenv("ABZUG_DEVICE", "airscan:e0:Env")
    assert main_mod._device_arg() == "airscan:e0:Env"
    client.post("/api/devices", json={"name": ET4850["name"], "url": ET4850["url"]})
    assert main_mod._device_arg() == "airscan:e0:EPSON-ET-4850-Series"


def test_pick_device_ignores_env_for_other_active_device(monkeypatch):
    """Aktives Geraet nicht aufloesbar: kein Rueckfall auf einen fremden Pin."""
    monkeypatch.setattr(scanner, "settings_source", lambda: settings(ET4850["id"], [ET4850]))
    monkeypatch.setenv("ABZUG_DEVICE", "airscan:e0:Alt")
    fake_list(monkeypatch, REAL_L)
    with pytest.raises(RuntimeError, match="EPSON ET-4850 Series"):
        scanner.pick_device(None)


def test_device_arg_uses_conf_id_not_name(client, main_mod, monkeypatch):
    """Wie auf CT 106: mDNS kennt nur den Namen, airscan.conf die ID (e0)."""
    calls = fake_list(monkeypatch, REAL_L)
    client.post("/api/devices", json={"name": ET4850["name"], "url": ET4850["url"]})
    assert main_mod._device_arg() == "airscan:e0:EPSON-ET-4850-Series"
    assert calls and calls[0][-1] == "-L"


def test_device_arg_env_without_ui_device_and_with_other(client, main_mod, monkeypatch):
    monkeypatch.setenv("ABZUG_DEVICE", "airscan:e0:Alt")
    fake_list(monkeypatch, REAL_L)
    assert main_mod._device_arg() == "airscan:e0:Alt"
    client.post("/api/devices", json={"name": ET4850["name"], "url": ET4850["url"]})
    assert main_mod._device_arg() == "airscan:e0:EPSON-ET-4850-Series"
