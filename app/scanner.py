"""SANE / eSCL scanner control.

Everything goes through `scanimage`, which is the stable, well-tested path on
Linux. Pages are written straight to disk as JPEG; nothing is buffered in RAM.

Two behaviours are deliberate:

* Only the ``airscan`` backend is used for batches. The ``escl`` backend of the
  same printer returns the first page and then claims the feeder is empty, so a
  multi-page job silently degrades to a single page.
* A sleeping printer is woken and retried. The ET-3950 also misreports an empty
  ADF when it was woken by the network request itself; a minimal flatbed scan
  initialises the scanner and fixes that.
"""

from __future__ import annotations

import os
import re
import shutil
import socket
import ssl
import subprocess
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable

class ScanAborted(Exception):
    """Der Benutzer hat den Scan abgebrochen."""


class UnsupportedSource(RuntimeError):
    """Das Geraet bietet die gewaehlte Quelle nicht an (kein Wiederholen)."""


SOURCES = {
    "flatbed": "Flatbed",
    "adf": "ADF",
    "adf-duplex": "ADF Duplex",
}
# Wie in der Oberflaeche beschriftet - fuer Meldungen an den Nutzer.
SOURCE_LABELS = {"flatbed": "Flachbett", "adf": "Einzug", "adf-duplex": "Duplex"}

# Standardgroesse des Einzugs (A4, in Millimetern fuer scanimage -x/-y).
ADF_WIDTH_MM = 210
ADF_HEIGHT_MM = 297

# Kein Geraet fest verdrahtet: die Oberflaeche legt Scanner an (SQLite).
DEFAULT_DEVICE = os.environ.get("ABZUG_DEVICE") or ""
# eSCL endpoint of the printer, e.g. https://192.168.1.50/eSCL/
SCANNER_URL = os.environ.get("ABZUG_SCANNER_URL", "")
WOL_MAC = os.environ.get("ABZUG_WOL_MAC", "").strip()

# Das gerade aktive Geraet: Adresse und MAC kommen aus der Geraeteliste der
# Oberflaeche. Ohne sie fragte die Statusabfrage immer den fest verdrahteten
# Scanner aus der Umgebungsdatei - ein zweites Geraet (Brother) wurde deshalb
# nie geweckt und nie gefunden.
_ACTIVE = {"url": "", "mac": ""}


def _normalize_url(url: str) -> str:
    url = (url or "").strip()
    if not url:
        return ""
    return url if url.endswith("/") else url + "/"


def set_device(url: str = "", mac: str = "") -> None:
    """Adresse und MAC des aktiven Geraets merken (leer = Umgebungsdatei)."""
    _ACTIVE["url"] = _normalize_url(url)
    _ACTIVE["mac"] = re.sub(r"[^0-9a-fA-F]", "", mac or "")


def device_url() -> str:
    return _ACTIVE["url"] or _normalize_url(SCANNER_URL)


def device_mac() -> str:
    return _ACTIVE["mac"] or re.sub(r"[^0-9a-fA-F]", "", WOL_MAC)

_line_re = re.compile(r"Scanned page (\d+)", re.IGNORECASE)
_dev_re = re.compile(r"device `([^'\n]+)' is a ([^\n]+)$", re.MULTILINE)


def write_airscan_conf(devices: list[dict]) -> str | None:
    """Schreibt die geraeteeigene airscan.conf aus der Geraeteliste.

    Rueckgabe: Fehlertext oder None. Die Datei muss fuer den Dienstbenutzer
    schreibbar sein (install.sh setzt die Rechte).
    """
    lines = ["[devices]"]
    for dev in devices:
        name = str(dev.get("id", "")).strip()
        url = str(dev.get("url", "")).strip()
        if name and url:
            lines.append(f'"{name}" = {url}')
    # Neue oder geaenderte Eintraege verschieben die SANE-Adressen
    # (airscan:e<n>:...): die eigenen Zwischenspeicher muessen weg.
    forget_devices()
    try:
        Path("/etc/sane.d/airscan.conf").write_text("\n".join(lines) + "\n")
        return None
    except OSError as exc:
        return f"{type(exc).__name__}: {exc}"


def scanimage() -> str:
    exe = shutil.which("scanimage")
    if not exe:
        raise RuntimeError("scanimage fehlt (sane-utils nicht installiert)")
    return exe


_DEV_CACHE: tuple[float, list[dict]] = (0.0, [])


def forget_devices() -> None:
    """Zwischengespeicherte Geraeteliste, SANE-Zuordnungen und Faehigkeiten verwerfen."""
    globals()["_DEV_CACHE"] = (0.0, [])
    _SANE_CACHE.clear()
    forget_capabilities()


def list_devices(timeout: int = 25, max_age: float = 60.0) -> list[dict]:
    """Wie unten, aber 60 s zwischengespeichert (Discovery kostet ~12 s)."""
    age, cached = _DEV_CACHE
    if cached and time.time() - age < max_age:
        return cached
    devices = _list_devices(timeout)
    # Leere Ergebnisse nie zwischenspeichern: laeuft `scanimage -L` in den
    # Timeout (oder verliert ein mDNS-Paket), stuende sonst 60 s lang jeder
    # Klick auf "Geraete im Netz suchen" sofort auf "Kein Geraet gefunden",
    # ohne dass ueberhaupt neu gesucht wird.
    if devices:
        globals()["_DEV_CACHE"] = (time.time(), devices)
    return devices


def _list_devices(timeout: int = 25) -> list[dict]:
    """Return the scanners SANE knows about.

    `scanimage -L` is parsed instead of `-f`, because some eSCL printers emit
    HTML chatter on the formatted listing that would corrupt the device id.
    """
    try:
        out = subprocess.run(
            [scanimage(), "-L"], capture_output=True, text=True, timeout=timeout
        ).stdout
    except (subprocess.SubprocessError, OSError):
        return []
    devices = []
    for dev_id, description in _dev_re.findall(out):
        dev_id, description = dev_id.strip(), description.strip()
        if not dev_id or "<" in dev_id:
            continue
        model = description.split(" scanner")[0].strip()
        devices.append(
            {
                "id": dev_id,
                "vendor": "Epson" if "EPSON" in model.upper() else "",
                "model": model,
                "batch_safe": not dev_id.startswith("escl:"),
            }
        )
    return devices


_SANE_CACHE: dict[str, tuple[str, float]] = {}


def resolve_sane_id(name: str) -> str:
    """SANE-Adresse zu einem konfigurierten Geraetenamen ermitteln.

    sane-airscan haengt an jeden konfigurierten Namen einen Index an, aus
    "Brother-ADS-4300N-9C69D3C8BB0E" wird also
    "airscan:e1:Brother-ADS-4300N-9C69D3C8BB0E". Der Index kann sich
    verschieben (mDNS-Funde kommen dazu), deshalb zaehlt nur die Endung.
    Die Zuordnung wird 10 Minuten zwischengespeichert, weil `scanimage -L`
    hier rund 12 s braucht.
    """
    name = (name or "").strip()
    if not name:
        return ""
    if name.count(":") >= 2:
        return name
    hit = _SANE_CACHE.get(name)
    if hit and time.time() - hit[1] < 600:
        return hit[0]
    low = name.lower()
    for dev in list_devices():
        tail = dev["id"].split(":")[-1].lower()
        if tail == low or dev["id"].lower() == low:
            _SANE_CACHE[name] = (dev["id"], time.time())
            return dev["id"]
    return ""


def pick_device(preferred: str | None = None) -> str:
    """Prefer the pinned device, then any airscan device, never a bare escl one.

    A pinned id is used without asking SANE first: `scanimage -L` costs about
    12 s on this device (mDNS timeout) and occasionally returns nothing at all
    while the printer is waking up.
    """
    wanted = (preferred or DEFAULT_DEVICE).strip()
    if wanted:
        return wanted
    raise RuntimeError("Kein Scanner ausgewählt")
    ids = [d["id"] for d in list_devices()]
    for dev in ids:
        if dev.startswith("airscan:"):
            return dev
    if ids:
        return ids[0]
    raise RuntimeError("Kein Scanner gefunden (airscan.conf prüfen)")


# --------------------------------------------------------------------------
# Faehigkeiten: welche Quellen bietet das Geraet an?
# --------------------------------------------------------------------------
# Schluessel ("escl", url) oder ("sane", sane_id) -> (Quellen oder None, Zeit).
# Bekannte Quellen gelten bis zum Geraetewechsel; "unbekannt" (Geraet schlaeft)
# nur 60 s, damit ein schlafender Drucker nicht bei jedem Aufruf 6 s kostet.
_CAPS: dict[tuple[str, str], tuple[dict[str, str] | None, float]] = {}
_CAPS_MISS_TTL = 60.0


def forget_capabilities() -> None:
    """Zwischengespeicherte Faehigkeiten verwerfen (Geraetewechsel, Fehler)."""
    _CAPS.clear()


def source_key(raw: str) -> str | None:
    """Quellname eines Backends ("ADF Duplex", "Automatic Document Feeder") -> Schluessel."""
    low = " ".join(raw.lower().split())
    if not low:
        return None
    if "duplex" in low:
        return "adf-duplex"
    if "flatbed" in low or low in ("platen", "normal"):
        return "flatbed"
    if low.startswith("adf") or "feeder" in low or "document" in low:
        return "adf"
    return None


def parse_source_option(text: str) -> dict[str, str] | None:
    """`scanimage -A`: "--source Flatbed|ADF [Flatbed]" -> {"flatbed": "Flatbed", "adf": "ADF"}.

    Der Wert ist der Name, den genau dieses Backend erwartet (epson2 sagt
    etwa "Automatic Document Feeder"). None: keine --source-Zeile.
    """
    match = re.search(r"^\s*--source\s+(.+?)\s*(?:\[[^\]]*\])?\s*$", text or "", re.MULTILINE)
    if not match:
        return None
    out: dict[str, str] = {}
    for raw in match.group(1).split("|"):
        key = source_key(raw)
        if key and key not in out:
            out[key] = raw.strip()
    return out or None


def parse_escl_capabilities(xml: str) -> dict[str, str] | None:
    """eSCL ScannerCapabilities -> Quellen mit den Namen, die airscan/escl melden.

    Platen = Flachbett, Adf = Einzug, AdfDuplexInputCaps = Duplex. Genau
    daraus leitet sane-airscan seine --source-Liste ab.
    """
    if not xml or "ScannerCapabilities" not in xml:
        return None
    out: dict[str, str] = {}
    if re.search(r"<(?:\w+:)?Platen\b", xml):
        out["flatbed"] = SOURCES["flatbed"]
    if re.search(r"<(?:\w+:)?Adf\b", xml):
        out["adf"] = SOURCES["adf"]
        if re.search(r"<(?:\w+:)?AdfDuplexInputCaps\b", xml):
            out["adf-duplex"] = SOURCES["adf-duplex"]
    return out or None


def _escl_sources(base: str, timeout: float) -> dict[str, str] | None:
    try:
        # LAN-Geraet mit selbstsigniertem Zertifikat.
        ctx = ssl._create_unverified_context()
        with urllib.request.urlopen(
            base + "ScannerCapabilities", timeout=timeout, context=ctx
        ) as resp:
            return parse_escl_capabilities(resp.read().decode("utf8", "replace"))
    except Exception:  # noqa: BLE001 - schlafendes Geraet: unbekannt, kein Fehler
        return None


def _sane_sources(dev: str, timeout: int = 40) -> dict[str, str] | None:
    try:
        out = subprocess.run(
            [scanimage(), "-d", dev, "-A"], capture_output=True, text=True, timeout=timeout,
            check=False,
        ).stdout
    except (subprocess.SubprocessError, OSError, RuntimeError):
        return None
    return parse_source_option(out)


def _caps_lookup(key: tuple[str, str], fetch: Callable[[], dict | None], retry_miss: bool):
    hit = _CAPS.get(key)
    if hit is not None:
        value, when = hit
        if value is not None or (not retry_miss and time.time() - when < _CAPS_MISS_TTL):
            return value
    value = fetch()
    _CAPS[key] = (value, time.time())
    return value


def source_caps(
    dev: str = "",
    url: str | None = None,
    probe: bool = False,
    timeout: float = 6.0,
) -> dict[str, str] | None:
    """Quellen, die das Geraet anbietet: {Schluessel: Name fuer --source}, None = unbekannt.

    Fuer airscan/escl (und ohne SANE-Adresse) zuerst eSCL ScannerCapabilities:
    eine kurze HTTP-Abfrage. Mit `probe` zusaetzlich `scanimage -d <dev> -A`
    (oeffnet das Geraet, nur waehrend eines Scans) - fuer andere Backends die
    einzige Quelle, und nur dort stehen deren eigene Quellnamen. `probe`
    fragt auch nach, wenn vorhin "unbekannt" herauskam.
    """
    url = device_url() if url is None else url
    if dev:
        hit = _CAPS.get(("sane", dev))
        if hit is not None and hit[0] is not None:
            return hit[0]
    if url and (not dev or dev.startswith(("airscan:", "escl:"))):
        caps = _caps_lookup(("escl", url), lambda: _escl_sources(url, timeout), probe)
        if caps is not None:
            return caps
    if dev and probe:
        return _caps_lookup(("sane", dev), lambda: _sane_sources(dev), True)
    return None


def cached_source_caps(url: str | None = None) -> dict[str, str] | None:
    """Nur aus dem Zwischenspeicher, ohne Netz (fuer den Start-Endpunkt)."""
    url = device_url() if url is None else url
    hit = _CAPS.get(("escl", url)) if url else None
    return hit[0] if hit else None


def check_source(source: str, caps: dict[str, str] | None) -> None:
    """Nicht angebotene Quelle -> UnsupportedSource mit klarer Meldung."""
    if caps is None or source in caps:
        return
    label = SOURCE_LABELS.get(source, source)
    offered = ", ".join(SOURCE_LABELS.get(k, k) for k in SOURCES if k in caps)
    raise UnsupportedSource(
        f"„{label}“ wird von diesem Scanner nicht unterstützt (verfügbar: {offered}). "
        "Andere Quelle wählen."
    )


# --------------------------------------------------------------------------
# wake-up handling
# --------------------------------------------------------------------------
def _status_xml(timeout: float = 3.0, url: str | None = None) -> str | None:
    base = _normalize_url(url) if url else device_url()
    if not base:
        return None
    try:
        ctx = ssl._create_unverified_context()  # noqa: S323 - LAN device, self-signed
        with urllib.request.urlopen(
            base + "ScannerStatus", timeout=timeout, context=ctx
        ) as resp:
            return resp.read().decode("utf8", "replace")
    except Exception:  # noqa: BLE001 - unreachable is a normal state here
        return None


def state(url: str | None = None) -> dict:
    xml = _status_xml(url=url)
    if xml is None:
        return {"reachable": False, "state": None, "adf": None, "jobs": 0}
    return {
        "reachable": True,
        "state": (re.search(r"<pwg:State>([^<]*)", xml) or [None, None])[1],
        "adf": (re.search(r"<scan:AdfState>([^<]*)", xml) or [None, None])[1],
        "jobs": len(re.findall(r"<pwg:JobUri>", xml)),
    }


def wake_on_lan() -> bool:
    """Send a magic packet if a MAC address is known."""
    mac = device_mac()
    if len(mac) != 12:
        return False
    packet = bytes.fromhex("ff" * 6 + mac * 16)
    base = device_url()
    host = re.sub(r"^[a-z]+://", "", base).split("/")[0].split(":")[0]
    targets = ["255.255.255.255"]
    if re.fullmatch(r"\d+\.\d+\.\d+\.\d+", host):
        # Gerichtete Broadcast-Adresse des /24-Netzes plus das Geraet selbst:
        # manche Geraete nehmen im Standby nur Unicast-Pakete an.
        targets.append(".".join(host.split(".")[:3] + ["255"]))
        targets.append(host)
    sent = False
    for target in targets:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                sock.sendto(packet, (target, 9))
                sent = True
        except OSError:
            continue
    return sent


def clear_stale_jobs() -> int:
    """Delete job records the device still holds; zombies block the next open."""
    xml = _status_xml()
    if not xml:
        return 0
    removed = 0
    ctx = ssl._create_unverified_context()  # noqa: S323 - LAN device
    for uri in re.findall(r"<pwg:JobUri>([^<]+)", xml):
        try:
            # JobUri ist absolut ("/eSCL/ScanJobs/..."): gegen die Basis
            # aufloesen, sonst entsteht ".../eSCL/eSCL/ScanJobs/..." (404).
            target = urllib.parse.urljoin(device_url(), uri)
            req = urllib.request.Request(target, method="DELETE")
            with urllib.request.urlopen(req, timeout=8, context=ctx):
                removed += 1
        except Exception:  # noqa: BLE001 - 404 means already gone
            continue
    return removed


def _dummy_flatbed_scan(device: str, stop: threading.Event | None = None,
                        timeout: float = 60.0) -> None:
    """One tiny flatbed scan: initialises the scanner so the ADF state is correct."""
    cmd = [
        scanimage(),
        "-d", device,
        "--source", "Flatbed",
        "--resolution", "75",
        "--mode", "Gray",
        "--format=jpeg",
        "-x", "10",
        "-y", "10",
        "-o", "/dev/null",
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            start_new_session=True)
    # Auch dieses Vorab-Bild muss sich abbrechen lassen: es dauert ~15 s.
    for _ in range(int(timeout / 0.1)):
        if proc.poll() is not None:
            return
        if stop is not None and stop.is_set():
            _kill(proc)
            raise ScanAborted
        time.sleep(0.1)
    _kill(proc)


def _wait_reachable(check: Callable[[], None], rounds: int, pause: float) -> dict:
    """Status abfragen, bis das Geraet antwortet oder die Runden aufgebraucht sind."""
    info = state()
    for _ in range(rounds):
        check()
        if info["reachable"]:
            return info
        time.sleep(pause)
        info = state()
    return info


def ensure_ready(
    device: str,
    source: str,
    log: Callable[[str], None] | None = None,
    stop: threading.Event | None = None,
    has_flatbed: bool = True,
) -> None:
    """Block until the device answers, and prime the ADF if needed.

    `has_flatbed=False`: Geraet ohne Flachbett, das Vorab-Bild entfaellt.
    """

    def say(msg: str) -> None:
        if log:
            log(msg)

    def check() -> None:
        if stop is not None and stop.is_set():
            raise ScanAborted

    info = state()
    if not info["reachable"]:
        say("Scanner antwortet nicht – Aufwachversuch läuft")
        if wake_on_lan():
            say("Magic Packet gesendet")
        info = _wait_reachable(check, 15, 3)  # bis ~45 s, alle 3 s fragen
        if not info["reachable"]:
            # Manche Geraete (Brother) halten im Standby nur die Netzwerkbuchse
            # wach und wachen erst bei einem echten Auftrag auf.
            say("Scanner wird aufgeweckt – Weckauftrag")
            try:
                _dummy_flatbed_scan(device, stop, timeout=25)
            except ScanAborted:
                raise
            except Exception:  # noqa: BLE001 - der Auftrag darf scheitern
                pass
            info = _wait_reachable(check, 10, 3)
        if not info["reachable"]:
            raise RuntimeError(
                "Scanner ist nicht erreichbar. Am Gerät die Einschalttaste drücken "
                "(nach langem Standby schaltet es sich aus) oder Netzwerk prüfen."
            )
        say("Scanner ist wieder erreichbar")

    # A printer that just aborted a job stays "Processing" for a while and
    # answers the next open with "Error during device I/O". Wait it out.
    for _ in range(15):
        check()
        info = state()
        if info.get("state") in ("Idle", None):
            break
        say(f"Gerät arbeitet noch ({info.get('state')}) - warte")
        time.sleep(2.0)
    # "Idle" heisst bei diesem Geraet nicht, dass die Engine schon bereit ist:
    # ein direkt folgender Auftrag wird sonst mit "Error during device I/O"
    # abgewiesen. Kurz sacken lassen - in kleinen Schritten, damit ein Abbruch
    # sofort greift.
    for _ in range(30):
        check()
        time.sleep(0.1)
    clear_stale_jobs()
    check()

    if source != "flatbed" and has_flatbed:
        # The ET-3950 keeps a stale ADF sensor state after being woken over the
        # network: it reports "Document feeder out of documents" although paper
        # is loaded, and then hands out a single page. A minimal flatbed pass
        # initialises the scanner and corrects the state.
        for _ in range(3):
            check()
            info = state()
            if info.get("adf") == "ScannerAdfLoaded":
                break
            say("Einzug meldet leer - Scanner wird initialisiert")
            _dummy_flatbed_scan(device, stop)
            time.sleep(2.0)
        info = state()
        if info.get("adf") != "ScannerAdfLoaded":
            say(
                "Einzug meldet weiterhin leer. Am Drucker einmal 'Kopieren' "
                "wählen oder das Gerät kurz aus- und einschalten."
            )
        else:
            say(f"Scanner bereit (ADF: {info['adf']})")


# --------------------------------------------------------------------------
# scan
# --------------------------------------------------------------------------
def error_core(lines: list[str], limit: int = 160) -> str:
    """Kern einer scanimage-Fehlermeldung fuer Anzeige und Auswertung.

    Bevorzugt die letzte Zeile "scanimage: ..." (ohne Praefix), z. B.
    "open of device airscan:e0:X failed: Invalid argument". Ohne sie die
    letzten beiden Zeilen ohne zeroconf-Rauschen. Gekuerzt auf `limit`.
    """
    own = [l.strip() for l in lines if l.strip().lower().startswith("scanimage:")]
    if own:
        text = own[-1].split(":", 1)[1].strip()
    else:
        interesting = [l for l in lines if "zeroconf" not in l.lower()]
        text = " ".join(interesting[-2:]) or " ".join(lines[-2:])
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def open_failed(error: str | None) -> bool:
    """scanimage konnte das Geraet gar nicht oeffnen (falsche oder alte Adresse?)."""
    low = (error or "").lower()
    return "open of device" in low and "failed" in low


def deterministic_error(error: str | None, source: str = "", reopened: bool = False) -> str:
    """Fehler, die ein weiterer Versuch nicht behebt: klarer Text, sonst "".

    "setting of option --source failed: Invalid argument" kommt bei jedem
    Versuch wieder (das Geraet kennt die Quelle nicht); dasselbe gilt fuer
    unbekannte Optionen und fuer ein Geraet, das sich auch unter frisch
    ermittelter Adresse nicht oeffnen laesst ("Invalid argument").
    Uebergangsfehler (Device busy, Error during device I/O) zaehlen nicht.
    """
    low = (error or "").lower()
    if not low:
        return ""
    opt = re.search(r"setting of option --([\w-]+) failed", error or "")
    if opt and opt.group(1) == "source":
        raw = SOURCES.get(source, source)
        return f"Der Scanner kennt die Quelle „{raw}“ nicht ({error})"
    if opt:
        return f"Der Scanner lehnt die Einstellung --{opt.group(1)} ab ({error})"
    if "unrecognized option" in low or "invalid option" in low:
        return f"scanimage kennt eine Option nicht ({error})"
    if reopened and open_failed(error) and "invalid argument" in low:
        return (
            f"Scanner lässt sich nicht öffnen ({error}). Gerät in den Einstellungen "
            "und airscan.conf prüfen."
        )
    return ""


def _kill(proc: subprocess.Popen) -> None:
    """Scanvorgang beenden: erst freundlich, dann bestimmt."""
    try:
        os.killpg(os.getpgid(proc.pid), 15)
    except (ProcessLookupError, PermissionError):
        proc.terminate()
    try:
        proc.wait(timeout=5)
        return
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(os.getpgid(proc.pid), 9)
    except (ProcessLookupError, PermissionError):
        proc.kill()


def _scan_once(
    target_dir: Path,
    source: str,
    resolution: int,
    mode: str,
    max_pages: int,
    dev: str,
    on_page: Callable[[Path], None] | None,
    stop: threading.Event | None,
    handle: dict | None = None,
    source_name: str | None = None,
) -> dict:
    cmd = [
        scanimage(),
        "-d", dev,
        # Name, den das Backend selbst meldet (source_caps), sonst der airscan-Name.
        "--source", source_name or SOURCES.get(source, "Flatbed"),
        "--resolution", str(resolution),
        "--mode", "Gray" if mode.lower().startswith("gray") else "Color",
        "--format=jpeg",
        f"--batch={target_dir}/p-%04d.jpg",
        f"--batch-count={max_pages}",
    ]
    if source in ("adf", "adf-duplex"):
        # Ohne Groessenangabe nimmt der Scanner seine eigene Standardlaenge.
        # Der Brother liefert dann seine maximale Scanlaenge (ueber einen
        # Meter), der Grossteil des Bildes ist leere graue Flaeche - und beim
        # Ausrichten (23 Megapixel pro Seite) laeuft der Dienst in den
        # Speichergrenzer. A4 als Standardgroesse des Einzugs.
        cmd += ["-x", str(ADF_WIDTH_MM), "-y", str(ADF_HEIGHT_MM)]

    log_path = os.environ.get("ABZUG_DEBUG_LOG", "/var/lib/abzug/last-scan.log")
    dbg = open(log_path, "a", buffering=1)  # noqa: SIM115 - closed in finally below
    dbg.write("\n=== " + time.strftime("%Y-%m-%d %H:%M:%S") + " ===\n" + " ".join(cmd) + "\n")

    seen: set[str] = set()
    proc = subprocess.Popen(
        cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, bufsize=1,
        start_new_session=True,
    )
    if handle is not None:
        handle["proc"] = proc
    if stop is not None:
        # Nicht auf die naechste stderr-Zeile warten: beim Flachbett schweigt
        # scanimage minutenlang, ein Abbruch muss sofort greifen.
        def watch() -> None:
            while proc.poll() is None:
                if stop.is_set():
                    _kill(proc)
                    return
                time.sleep(0.25)

        threading.Thread(target=watch, daemon=True).start()

    def report_new() -> None:
        for path in sorted(target_dir.glob("p-*.jpg")):
            if path.name in seen or path.stat().st_size == 0:
                continue
            seen.add(path.name)
            if on_page:
                on_page(path)

    lines: list[str] = []
    assert proc.stderr is not None
    for line in proc.stderr:
        line = line.rstrip()
        if not line:
            continue
        dbg.write(line + "\n")
        lines.append(line)
        if _line_re.search(line):
            report_new()
        if stop is not None and stop.is_set():
            _kill(proc)
            break
    proc.wait(timeout=180)
    report_new()
    dbg.write(f"--- exit={proc.returncode} pages={len(seen)}\n")
    dbg.close()

    # Der letzte stderr-Block ist bei diesem Backend oft nur zeroconf-Rauschen.
    # Für die Auswertung zählt der ganze Verlauf, für die Anzeige die
    # eigentliche scanimage-Zeile.
    full = " ".join(lines)
    tail = error_core(lines)
    # Dateien liegen nach on_page() nicht mehr in target_dir (sie werden in den
    # Vorgangsordner verschoben). Gezaehlt wird deshalb, was tatsaechlich
    # gemeldet wurde - sonst meldet jeder erfolgreiche Scan "0 Seiten".
    pages = len(seen)
    empty = "out of documents" in full.lower() or proc.returncode == 7
    return {
        "device": dev,
        "pages": pages,
        "returncode": proc.returncode,
        "error": None if (proc.returncode == 0 or empty) else (tail or "Scanfehler"),
        "empty_feeder": empty and pages == 0,
        "log": full[-1500:],
    }


def scan(
    target_dir: Path,
    source: str = "flatbed",
    resolution: int = 300,
    mode: str = "Color",
    max_pages: int = 30,
    device: str | None = None,
    on_page: Callable[[Path], None] | None = None,
    stop: threading.Event | None = None,
    log: Callable[[str], None] | None = None,
    attempts: int = 5,
    handle: dict | None = None,
    resolve: Callable[[], str | None] | None = None,
) -> dict:
    """Run one scan job, waking and re-trying when nothing came through.

    Pages land as p-0001.jpg ... in target_dir and are reported as they arrive.
    `resolve` liefert die SANE-Adresse neu (main: _device_arg). Scheitert das
    Oeffnen, werden die Zwischenspeicher verworfen und es gibt genau einen
    sofortigen Versuch mit der frisch ermittelten Adresse.
    """
    target_dir.mkdir(parents=True, exist_ok=True)
    dev = pick_device(device)
    if dev.startswith("escl:") and log:
        log("Warnung: escl-Backend liefert nur eine Seite – airscan wird empfohlen")

    # Flachbett: eine Seite, ein Versuch. Ohne Blattwechsel wuerde scanimage
    # sonst dieselbe Seite immer wieder aufnehmen.
    if source == "flatbed":
        max_pages = 1
        attempts = 1

    # Quelle vor dem Aufwecken pruefen, soweit bekannt: eine Quelle, die das
    # Geraet nicht hat, scheitert bei jedem Versuch ("setting of option
    # --source failed: Invalid argument").
    caps = source_caps(dev)
    check_source(source, caps)

    last: dict = {"pages": 0}
    reresolved = False
    for attempt in range(1, attempts + 1):
        if stop is not None and stop.is_set():
            break
        try:
            if attempt == 1:
                ensure_ready(dev, source, log, stop, has_flatbed=caps is None or "flatbed" in caps)
                if caps is None:
                    # Jetzt ist das Geraet wach: nachfragen, notfalls per scanimage -A.
                    caps = source_caps(dev, probe=True)
                    check_source(source, caps)
            elif log:
                log(f"Versuch {attempt} von {attempts} läuft")
        except ScanAborted:
            return {"device": dev, "pages": 0, "aborted": True, "returncode": None,
                    "error": None, "empty_feeder": False, "log": ""}

        name = caps.get(source) if caps else None
        last = _scan_once(
            target_dir, source, resolution, mode, max_pages, dev, on_page, stop, handle, name
        )
        if open_failed(last.get("error")) and not reresolved and not (stop and stop.is_set()):
            # Die SANE-Zuordnung ist 10 min zwischengespeichert. Zeigt sie auf
            # eine alte Adresse (Index in airscan.conf verschoben, Geraet neu
            # angelegt), scheitert jeder weitere Versuch genauso.
            reresolved = True
            forget_devices()
            try:
                fresh = pick_device(resolve()) if resolve is not None else dev
            except RuntimeError as exc:
                last["error"] = str(exc)
                last["attempts"] = attempt
                return last
            if fresh != dev:
                if log:
                    log(f"Öffnen von {dev} fehlgeschlagen – neu ermittelt: {fresh}")
                dev = fresh
                name = (source_caps(dev) or {}).get(source)
                last = _scan_once(
                    target_dir, source, resolution, mode, max_pages, dev, on_page, stop, handle,
                    name,
                )
            elif log:
                log(f"Öffnen von {dev} fehlgeschlagen – Gerätezuordnung verworfen")
        final = deterministic_error(last.get("error"), source, reresolved)
        if final and "--source" in (last.get("error") or ""):
            # Die bekannten Faehigkeiten stimmten nicht (oder fehlten): neu
            # ermitteln und, wenn moeglich, sagen, was das Geraet anbietet.
            forget_capabilities()
            try:
                check_source(source, source_caps(dev, probe=True))
            except UnsupportedSource as exc:
                final = str(exc)
        if final:
            # Kein Warten, kein zweiter bis fuenfter Versuch: das Ergebnis
            # waere dasselbe, nur eine Minute spaeter.
            last["error"] = final
            last["deterministic"] = True
            last["attempts"] = attempt
            if log:
                log(f"Abbruch ohne Wiederholung: {final}")
            return last
        if last["pages"] > 0:
            last["attempts"] = attempt
            return last
        # Ein leerer Einzug ist kein Fehler: der Stapel ist durch. Kein zweiter
        # Versuch, kein Warten, kein Aufwecken.
        if last.get("empty_feeder"):
            last["attempts"] = attempt
            return last
        if stop is not None and stop.is_set():
            break

        cleared = clear_stale_jobs()
        info = state()
        # Nur ein Geraet, das wirklich nicht mehr Idle wird, ist blockiert.
        # Alte "Canceled"-Eintraege sind harmlos und loesen keinen Abbruch aus.
        if info.get("state") not in (None, "Idle") and attempt >= 2:
            last["error"] = (
                f"Der Drucker haengt im Zustand {info.get('state')} und nimmt keine "
                "neuen Auftraege an. Geraet einmal aus- und wieder einschalten."
            )
            if log:
                log(last["error"])
            return last

        reason = last.get("error") or "keine Seite erhalten"
        if attempt >= attempts:
            # Nach dem letzten Versuch nicht mehr warten: es kommt keiner mehr.
            if log:
                log(f"Versuch {attempt} von {attempts} fehlgeschlagen: {reason}")
            break
        wait = 5 * attempt
        if log:
            log(
                f"Versuch {attempt} von {attempts} fehlgeschlagen: {reason} – neuer "
                f"Versuch in {wait} s ({cleared} Job(s) aufgeräumt)"
            )
        time.sleep(wait)

    last["attempts"] = attempts
    return last
