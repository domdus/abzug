# abzug

Web-Oberfläche für netzwerkfähige Scanner (eSCL/AirScan über SANE). Gebaut für einen
Ablauf, der in bestehenden Web-Scannern fehlt: **Stapel einlegen → scannen → Seiten trennen
→ mehrere PDFs → ins Archiv**.

Läuft als ein systemd-Dienst in einem Debian-LXC. Kein Docker, keine Datenbankinstallation,
kein JavaScript-Build, keine Python-Pakete außer dem, was Debian mitbringt.

![Abzug Oberfläche](docs/screenshot.png)

## Warum

Ein Stapel Papier ist selten ein Dokument. Wer zehn Rechnungen einlegt, will am Ende zehn
PDFs – nicht eine 20-seitige Datei. Abzug zeigt die gescannten Seiten als Vorschau, du setzt
Trennstriche, und jedes Segment wird ein eigenes Dokument mit eigenem Namen und eigenem
Status beim Export.

## Funktionsumfang

- Scan aus **Flachbett, Einzug oder Einzug beidseitig**; 150–600 dpi, Farbe oder Graustufen
- Seiten erscheinen **während** des Scans in der Oberfläche
- Seiten drehen (verlustfrei als PDF-`/Rotate`), löschen (weich – die Datei bleibt liegen)
- **Trenner** zwischen Seiten: jedes Segment wird ein Dokument
- Dokumente umbenennen, als PDF ansehen oder herunterladen
- **Ausgewählte Seiten direkt exportieren** (Taste `E`) nach **Paperless-ngx** oder **Papra**
- Archiv-Zugang wird **in der Oberfläche** eingerichtet (Adresse, Token, Organisation),
  inklusive „Verbindung testen"; Tokens liegen in SQLite, nicht in der Konfigurationsdatei
- Vorschaugröße S/M/L/XL, gemerkt im Browser
- Rückseiten aus dem Zwei-Pass-Einzug werden automatisch um 180° gedreht (abschaltbar)

## Architektur

```
Browser (Vanilla JS, kein Build-Schritt)
  │  JSON, JPEG, PDF
FastAPI / uvicorn (1 Worker)
  ├─ scanner.py    scanimage --batch  → ein JPEG je Seite
  ├─ store.py      SQLite (WAL) + Dateien
  ├─ pdf.py        JPEG → PDF (DCTDecode, Originalbytes, /Rotate)
  └─ exporters.py  Paperless-ngx / Papra
        │
      SANE + sane-airscan → eSCL → Drucker
```

Bewusste Entscheidungen:

| Entscheidung | Grund |
|---|---|
| `scanimage --batch` statt eigenem eSCL-Client | stabil, ADF/Duplex kommt vom Backend, ein Prozess je Scan |
| JPEG unverändert als PDF-Objekt (`DCTDecode`) | kein Re-Encoding, PDF in Millisekunden, verlustfrei |
| Drehung als PDF-`/Rotate` | Bilddaten bleiben unangetastet, kein Pillow/ImageMagick |
| SQLite + Dateien | ein Prozess, kein Server, Backup ist ein `tar` |
| Frontend ohne Framework | ~20 KB JS, keine Build-Kette, im Browser nachvollziehbar |
| Weiches Löschen | ein Fehlklick zerstört keinen Scan |

## Voraussetzungen

- Debian 12/13 (oder vergleichbar) mit `python3`, `python3-fastapi`, `python3-uvicorn`,
  `python3-pydantic`, `sane-utils`, `sane-airscan`
- Netzwerkfähiger Scanner mit eSCL/AirScan (getestet mit Epson EcoTank ET-3950)

## Installation

```bash
apt-get install -y python3-fastapi python3-uvicorn python3-pydantic sane-utils sane-airscan
install -d /opt/abzug /var/lib/abzug/sessions
cp -a app/*.py /opt/abzug/app/
cp -a web/. /opt/abzug/web/
install -m 0600 deploy/abzug.env.example /etc/abzug/abzug.env
install -m 0644 deploy/abzug.service /etc/systemd/system/
systemctl enable --now abzug
```

Danach `http://<host>:8080/` öffnen und im Zahnrad oben rechts das Archiv eintragen.

## Deployment

Der Weg ist **Repo → LXC**. Ausgeliefert wird immer der letzte Commit, nie das
Arbeitsverzeichnis:

```bash
git commit -am "…"
./deploy/deploy.sh
```

Das Skript packt per `git archive` den Stand von `HEAD`, schiebt ihn über den
Proxmox-Host in den Container, ruft dort `deploy/install.sh` auf und prüft
anschließend `/api/health`. Anpassbar über Umgebungsvariablen:

| Variable | Standard | Bedeutung |
|---|---|---|
| `CTID` | `127` | Container-ID |
| `PVE` | – (Pflicht) | SSH-Ziel des Proxmox-Hosts, z. B. `root@pve.local` |
| `KEY` | `~/.ssh/id_ed25519` | SSH-Schlüssel |
| `URL` | – | Adresse für die Abschlussprüfung, leer = keine Prüfung |

`deploy/install.sh` ist eigenständig und idempotent: es installiert die
Debian-Pakete, kopiert `app/` und `web/` nach `/opt/abzug`, legt die
Konfiguration nur an, wenn sie fehlt, und startet den Dienst neu.

## Scanner einrichten

Gerät suchen und die **stabile** Kennung notieren:

```bash
scanimage -L
```

Bei Epson-Geräten liefert `scanimage -L` je nach Netzwerk wechselnde Namen. Deshalb den
eSCL-Endpunkt fest eintragen:

```ini
# /etc/sane.d/airscan.conf
[devices]
"ET-3950" = https://192.168.1.50/eSCL/
```

Daraus wird die feste Kennung `airscan:e0:ET-3950`.

> **Wichtig:** Das `escl:`-Backend desselben Geräts liefert nach der ersten Seite
> „Document feeder out of documents" und bei Duplex nur die Vorderseite. Für Stapel
> ausschließlich `airscan:` verwenden.

## Konfiguration

`/etc/abzug/abzug.env` (root, `0600`):

| Variable | Bedeutung |
|---|---|
| `ABZUG_DEVICE` | fester SANE-Gerätename, z. B. `airscan:e0:ET-3950` |
| `ABZUG_DATA` | Datenverzeichnis, Standard `/var/lib/abzug` |
| `ABZUG_SCANNER_URL` | eSCL-Endpunkt für Statusabfrage und Aufwecken, z. B. `https://192.168.1.50/eSCL/` |
| `ABZUG_WOL_MAC` | MAC-Adresse für Wake-on-LAN (optional) |
| `ABZUG_DUPLEX_ROTATE_BACK` | `1` dreht jede zweite Seite bei Duplex um 180° (Standard) |
| `ABZUG_TLS_INSECURE` | `1` erlaubt selbstsignierte Zertifikate am Archiv (nur eigenes Netz) |
| `PAPERLESS_URL`, `PAPERLESS_TOKEN` | Rückfall, wenn nichts in der Oberfläche eingetragen ist |
| `PAPRA_URL`, `PAPRA_TOKEN`, `PAPRA_ORG_ID` | Rückfall für Papra |

## API

| Methode | Pfad | Zweck |
|---|---|---|
| `POST` | `/api/scan` | Scan starten (`source`, `resolution`, `mode`, `max_pages`) |
| `GET` | `/api/status` | Gerätezustand (`pwg:State`, ADF, offene Aufträge) |
| `GET` | `/api/sessions/{id}` | Sitzung mit Seiten und Dokumenten |
| `POST` | `/api/pages/{id}/rotate` | 90° drehen |
| `DELETE` | `/api/pages/{id}` | Seite ausblenden |
| `POST` | `/api/sessions/{id}/split` | Gruppen → Dokumente |
| `GET` | `/api/documents/{id}/pdf` | PDF (`?download=1` als Download) |
| `POST` | `/api/export/pages` | ausgewählte Seiten als ein PDF ins Archiv |
| `GET`/`PUT` | `/api/settings` | Archiv-Ziele (Tokens werden nur als „hinterlegt" gemeldet) |
| `POST` | `/api/settings/test` | Verbindung zum Archiv prüfen |

## Export-Status

Ein HTTP-Erfolg ist noch kein Dokument. Abzug unterscheidet:

- `accepted` – Ziel hat übernommen (Paperless: Task-UUID, Papra: Dokument-ID)
- `error` – Ziel hat abgelehnt
- `unknown` – Antwort unklar (Timeout, unerwartetes Format) → **nicht** blind erneut senden

## Grenzen

- Ein Scan gleichzeitig (die Hardware kann nicht mehr)
- Keine Benutzerverwaltung, keine Anmeldung – für ein vertrauenswürdiges LAN gedacht
- Kein automatisches Zuschneiden oder Entzerren, keine Texterkennung (macht das Archiv)
- Barcode-Trennblätter und eigene Mehrfach-Uploads stehen noch auf der Liste

## Lizenz

MIT – siehe [LICENSE](LICENSE).
