# abzug

**Stapel rein, Dokumente raus.** Ein Web-Interface für Dokumentenscanner, das große
Papierstapel in wenigen Minuten zu sauber getrennten PDFs macht — und sie direkt in
Paperless-ngx oder Papra ablegt.

[English](README.md) · **Deutsch**

![abzug Teaser](docs/teaser.gif)

## Das Problem

Wer Unterlagen digitalisiert, kennt die Kette: scannen, Datei suchen, Blätter einzeln
sortieren, PDFs zuschneiden, umbenennen, ins Archiv schieben. Bei einem Stapel von
50 Blättern ist das kein Scan mehr, sondern eine halbe Stunde Dateiverwaltung. Die
mitgelieferten Werkzeuge der Hersteller liefern meist ein PDF pro Scanvorgang — ohne
Bezug zu den Dokumenten, die eigentlich darin stecken.

## Die Lösung

abzug scannt den ganzen Stapel in einem Zug und lässt dich die Dokumente danach im
Browser **aufteilen, statt sie neu zu scannen**:

1. **Scannen** — Einzug, Flachbett oder beidseitig, mit gespeicherten Einstellungen.
2. **Trennen** — zwischen zwei Seiten klicken, schon beginnt ein neues Dokument.
3. **Ansehen** — alle Seiten als Vorschau, drehen, löschen, sortieren.
4. **Exportieren** — an ein oder mehrere Archive, jedes Dokument einzeln.
   Oder alles als PDF bzw. ZIP herunterladen.

Der Unterschied zu klassischen Scan-Tools: der Scanner läuft genau einmal, die
Sortierung passiert danach am Bildschirm — auf dem Desktop und auf dem Handy.

![abzug am Desktop](docs/screenshot-desktop.png)

| Handy | Menü |
|---|---|
| ![abzug auf dem Handy](docs/screenshot-mobile.png) | ![Menü](docs/screenshot-mobile-menu.png) |

## Funktionen

- **Stapelverarbeitung**: scannt, bis der Einzug leer ist — ohne Seitenlimit und ohne
  Wiederholungsversuche auf leeren Einzug.
- **Beidseitig**: Rückseiten aus dem Zwei-Pass-Einzug werden automatisch gedreht.
- **Anhängen**: weitere Seiten an einen offenen Vorgang scannen, wenn der Stapel für
  einen Durchgang zu dick war.
- **Sortieren**: erst alle Vorderseiten, Stapel umdrehen, dann alle Rückseiten —
  abzug verschränkt beide zu 1 vorne, 1 hinten, 2 vorne …
- **Trenner**: beliebig viele Dokumente pro Vorgang, jederzeit änderbar.
- **Mehrere Archive**: Paperless-ngx und/oder Papra, parallel, pro Export wählbar.
- **Rückgängig**: die letzten zehn Änderungen, auch nach einem Neustart.
- **Mehrere Scanner**: Geräte werden in der Oberfläche angelegt, nicht im Code.
- **Mobil bedienbar**: eigenes Layout mit Schubladenmenü, ohne Tastatur.
- **Fünf Sprachen**: Deutsch, English, Italiano, Español, Français — beim ersten
  Start automatisch die Sprache des Browsers, jederzeit in den Einstellungen
  umschaltbar. Die Oberfläche wechselt sofort, ohne Neuladen.
- **Leere Seiten erkennt abzug selbst**: Rückseiten ohne Inhalt werden
  automatisch stillgelegt, bleiben aber sichtbar und lassen sich mit einem
  Klick zurückholen. Sie fehlen in Download und Export, zählen beim Sortieren
  aber weiter mit. Für bereits gescannte Stapel gibt es dieselbe Prüfung
  manuell im Drei-Punkte-Menü; die Empfindlichkeit (1–10, Standard 5) steht in
  den Einstellungen.
- **Abbrechbar**: während des Scans wird der Knopf zur roten Stopptaste —
  ein Druck beendet den Lauf, gescannte Seiten bleiben.
- **Richtige Lage**: quer oder kopfüber eingezogene Blätter dreht abzug auf
  Wunsch selbst (Einstellung „Ausrichtung") — erkannt an den Textzeilen, bei
  Fotos und leeren Seiten passiert nichts. Dieselbe Prüfung gibt es pro Seite
  im Rechtsklick-Menü.
- **Gerade Seiten**: leicht schief eingezogene Blätter werden per Regler
  begradigt (−8° bis +8°, Vorschau mit Führungslinie). Auf Wunsch schätzt abzug
  den Winkel nach jedem Scan selbst — einschaltbar in den Einstellungen. Das
  A4-Format bleibt erhalten, freie Ecken werden weiß gefüllt.
- **Ohne Build-Kette**: Vanilla JS, eine SQLite-Datei, ein systemd-Dienst.

## Installation

Voraussetzungen: ein Rechner oder Container im selben Netz wie der Scanner, Python 3.11+,
`sane-utils`, `sane-airscan`. Der Scanner muss eSCL/AirScan sprechen — die meisten
Epson-, Brother-, Canon- und HP-Geräte mit WLAN tun das.

```bash
git clone https://github.com/momentum24111/abzug.git
cd abzug
sudo bash deploy/install.sh
```

Der Installer legt den Dienst `abzug.service` an, kopiert die Anwendung nach `/opt/abzug`,
die Daten nach `/var/lib/abzug` und startet das Web-Interface auf Port **8080**. Ein
Reverse Proxy (Caddy, nginx) davor ist empfohlen.

Danach im Browser öffnen, oben rechts auf **Einstellungen**:

- **Scanner**: Adresse `https://<IP-des-Druckers>/eSCL/` eintragen, Verbindung testen.
- **Paperless-ngx**: Adresse und API-Token.
- **Papra**: Adresse, Organisations-ID und Token.

Beide Archive sind optional; mindestens eines für den Export.

### Wichtig für den Betrieb

`deploy/abzug.service` enthält `RestrictAddressFamilies=… AF_NETLINK`. Ohne diese
Adressfamilie findet sane-airscan den Scanner nicht, und jeder Scan endet mit
„Error during device I/O" — nur im Dienst, nie auf der Kommandozeile.

Für Stapel ausschließlich das `airscan:`-Backend verwenden: das `escl:`-Backend
desselben Geräts liefert nach der ersten Seite „out of documents".

## Bedienung

| Taste | Wirkung |
|---|---|
| `S` | Neuen Vorgang scannen |
| `A` | Am offenen Vorgang anhängen und scannen (schaltet den Modus um) |
| `Strg`+`A` | alle Seiten markieren |
| `R` | Auswahl drehen |
| `Entf` | Auswahl löschen |
| `E` | Auswahl exportieren |
| `D` | Auswahl herunterladen |
| `U` | markierte Seiten zu einem Dokument zusammenfügen |
| `Esc` | Auswahl aufheben |
| `Strg`+Mausrad | Vorschaugröße ändern |

Markieren funktioniert wie im Datei-Explorer: Klick, `Strg`+Klick, `Shift`+Klick.
Auf dem Handy löst langes Drücken den Markiermodus aus, ein zweites langes Drücken
zieht den Bereich auf.

## Architektur

```
Browser ──HTTP──► FastAPI (uvicorn) ──scanimage──► sane-airscan ──eSCL──► Scanner
                        │
                        ├── SQLite (/var/lib/abzug/abzug.db)
                        ├── JPEG-Seiten (/var/lib/abzug/sessions/<id>/)
                        └── HTTP ──► Paperless-ngx / Papra
```

Bewusste Entscheidungen:

| Entscheidung | Grund |
|---|---|
| `scanimage --batch` statt eigenem eSCL-Client | stabil, ADF/Duplex kommt vom Backend |
| JPEG unverändert als PDF-Objekt (`DCTDecode`) | kein Re-Encoding, PDF in Millisekunden |
| Drehung als PDF-`/Rotate` | Bilddaten bleiben unangetastet, kein Pillow |
| SQLite + Dateien | ein Prozess, kein Server, Backup ist ein `tar` |
| Frontend ohne Framework | ~30 KB JS, keine Build-Kette, im Browser nachvollziehbar |
| Weiches Löschen | ein Fehlklick zerstört keinen Scan, Undo bleibt möglich |

## Konfiguration

`/etc/abzug/abzug.env` (root, `0600`) ist optional — die Oberfläche speichert alles in
SQLite. Umgebungsvariablen sind nur Rückfall bzw. für Sonderfälle:

| Variable | Bedeutung |
|---|---|
| `ABZUG_DATA` | Datenverzeichnis, Standard `/var/lib/abzug` |
| `ABZUG_DUPLEX_ROTATE_BACK` | `1` dreht jede zweite Seite bei Duplex (Standard) |
| `ABZUG_TLS_INSECURE` | `1` erlaubt selbstsignierte Zertifikate am Archiv |
| `PAPERLESS_URL`, `PAPERLESS_TOKEN` | Rückfall, wenn nichts in der Oberfläche steht |
| `PAPRA_URL`, `PAPRA_TOKEN`, `PAPRA_ORG_ID` | Rückfall für Papra |

## API

Die vollständige, immer aktuelle Beschreibung steht unter **`/docs`** (auch
`/api/docs`), maschinenlesbar unter `/openapi.json`. Dort lässt sich jeder
Aufruf direkt ausprobieren.

**Zugriff von außen:** In den Einstellungen unter „Schnittstelle" einen
API-Schlüssel erzeugen. Er wird genau einmal angezeigt und danach nur noch als
„hinterlegt" geführt. Fremde Clients schicken ihn als Header:

```bash
curl -H "X-API-Key: abz_…" https://abzug.example/api/sessions
curl -H "Authorization: Bearer abz_…" -X POST https://abzug.example/api/scan \
     -H "Content-Type: application/json" \
     -d '{"source":"adf-duplex","resolution":300,"mode":"Color"}'
```

Ohne Schlüssel ist die Schnittstelle offen — gedacht für den Betrieb hinter
einem Reverse Proxy, der den Zugriff schon begrenzt. Die eigene Oberfläche
braucht keinen Schlüssel: sie bekommt beim Laden ein HttpOnly-Cookie und
arbeitet damit weiter, auch wenn ein Schlüssel gesetzt ist.

| Methode | Pfad | Zweck |
|---|---|---|
| `POST` | `/api/scan` | Scan starten (`source`, `resolution`, `mode`, `session_id`) |
| `GET` | `/api/status` | Gerätezustand (`pwg:State`, offene Aufträge) |
| `GET` | `/api/devices/active/sources` | Quellen, die der aktive Scanner anbietet (`flatbed`, `adf`, `adf-duplex`; `null` = unbekannt) |
| `GET` | `/api/sessions/{id}` | Vorgang mit Seiten, Trennern und Splits |
| `POST` | `/api/pages/{id}/rotate` | 90° drehen |
| `DELETE` | `/api/pages/{id}` | Seite ausblenden (`?drop_session=1` löscht leeren Vorgang) |
| `POST` | `/api/pages/{id}/disabled` | leere Seite stilllegen oder wieder verwenden |
| `POST` | `/api/pages/merge` | markierte Seiten zusammenfügen |
| `POST` | `/api/sessions/{id}/sort` | Zwei Durchgänge verschränken |
| `POST` | `/api/sessions/{id}/splits` | Trenner setzen/entfernen |
| `GET` | `/api/pages/pdf?ids=…` | PDF oder ZIP je nach Trennern |
| `POST` | `/api/export/pages` | Seiten/Dokumente ins Archiv |
| `GET` | `/api/history` | letzte zehn Änderungen |
| `POST` | `/api/history/{id}/undo` | Änderung rückgängig machen |
| `GET`/`PUT` | `/api/settings` | Archiv-Ziele (Tokens werden nie zurückgegeben) |
| `POST`/`DELETE` | `/api/settings/api-key` | Schlüssel erzeugen bzw. entfernen |
| `GET` | `/api/log` | technisches Protokoll der letzten Scans (Klartext) |

## Export-Status

Ein HTTP-Erfolg ist noch kein Dokument. abzug unterscheidet:

- `accepted` — Ziel hat übernommen (Paperless: Task-UUID, Papra: Dokument-ID)
- `error` — Ziel hat abgelehnt
- `unknown` — Antwort unklar → **nicht** blind erneut senden

## Sprachen

Die Oberfläche ist vollständig übersetzt — Beschriftungen, Menüs, Dialoge,
Fehlermeldungen und Statusmeldungen. Maßgeblich ist `web/assets/i18n.js`:

- Schlüssel ist der deutsche Originaltext, fehlt eine Übersetzung bleibt Deutsch stehen.
- Neue Sprache: Block in `S.<code>` ergänzen, Code in `SUPPORTED` eintragen.
- Zahlen und Namen werden über Muster eingesetzt (`web/assets/i18n.js`, Abschnitt „Muster").

## Tests

Die Tests brauchen weder Scanner noch Archiv noch Netz:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest -q
```

Tests, die das echte `tesseract` aufrufen, werden übersprungen, wenn es fehlt.

## Changelog

Was sich zwischen den Versionen geändert hat, steht in [CHANGELOG.md](CHANGELOG.md) —
je Version nach „Hinzugefügt / Geändert / Behoben".

## Status

Version 1.2.2 — im täglichen Einsatz mit einem Epson ET-3950 (Einzug, Flachbett,
Duplex). Andere eSCL-Geräte sollten ebenso laufen; Rückmeldungen sind willkommen.

Bekannte Grenzen:

- Nur SANE. Geräte ohne eSCL (reine Windows-Treiber) laufen nicht.
- Sortieren setzt zwei vollständige Durchgänge mit gerader Seitenzahl voraus.
- Löschungen bleiben zehn Schritte lang wiederherstellbar; danach werden die Dateien
  derzeit nicht automatisch entfernt.
- Kein automatisches Zuschneiden, keine OCR — das übernimmt das Archiv.
- Die Erkennung leerer Seiten ist eine Heuristik (Tintenanteil, Helligkeit,
  Streuung). Bei sehr schwachen Vorlagen oder starkem Durchscheinen kann sie
  danebenliegen; deshalb wird nichts gelöscht, nur stillgelegt.

## Lizenz

MIT — siehe [LICENSE](LICENSE).
