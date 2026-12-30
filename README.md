# abzug

**Stack in, documents out.** A web interface for document scanners that turns a
thick pile of paper into cleanly separated PDFs — and files them in Paperless-ngx
or Papra directly.

**English** · [Deutsch](README.de.md)

![abzug teaser](docs/teaser.gif)

## The problem

Anyone who digitizes paperwork knows the chain: scan, find the file, sort the
sheets one by one, split the PDFs, rename them, move them into the archive. For a
stack of 50 pages that is no longer a scan, it is half an hour of file management.
The tools that come with the scanner usually produce one PDF per scan run, with no
idea which documents are actually inside.

## The solution

abzug scans the whole stack in one go and lets you **split the documents
afterwards in the browser instead of scanning again**:

1. **Scan** — feeder, flatbed or duplex, with saved settings.
2. **Split** — click between two pages and a new document starts there.
3. **Review** — every page as a preview; rotate, delete, reorder.
4. **Export** — to one or more archives, each document on its own.
   Or download everything as PDF or ZIP.

The difference to classic scan tools: the scanner runs exactly once, and the
sorting happens afterwards on screen, on the desktop and on the phone.

![abzug on the desktop](docs/screenshot-desktop.png)

| Phone | Menu |
|---|---|
| ![abzug on the phone](docs/screenshot-mobile.png) | ![Menu](docs/screenshot-mobile-menu.png) |

## Features

- **Batch scanning**: keeps scanning until the feeder is empty — no page limit, no
  retry loops on an empty feeder.
- **Both sides**: back pages from a two-pass feeder are rotated automatically.
- **Append**: add more pages to an open batch when the stack was too thick for one run.
- **Sort**: scan all fronts, flip the stack, scan all backs — abzug interleaves them
  into 1 front, 1 back, 2 front …
- **Dividers**: any number of documents per batch, changeable at any time.
- **Several archives**: Paperless-ngx and/or Papra, in parallel, selectable per export.
- **Undo**: the last ten changes, even after a restart.
- **Several scanners**: devices are created in the interface, not in the code.
- **Works on a phone**: its own layout with a drawer menu, no keyboard needed.
- **Five languages**: German, English, Italian, Spanish, French — the browser
  language on first start, switchable in the settings at any time. The interface
  changes immediately, without a reload.
- **abzug finds blank pages itself**: empty backs are disabled automatically, stay
  visible and can be brought back with one click. They are missing from download
  and export but still count when sorting. The same check is available manually for
  existing batches in the three-dot menu; the sensitivity (1–10, default 5) lives in
  the settings.
- **Cancelable**: while scanning, the button turns into a red stop button — one press
  ends the run and the pages already scanned stay.
- **Right way up**: pages fed sideways or upside down are rotated on request
  (setting "Orientation"). Sideways comes from the line-versus-column profile,
  upside down from comparing two text-recognition passes; when the result is not
  clear the page is left alone. Photos and blank pages are never touched. The same
  check exists per page in the context menu.
- **Delete without asking**: `Del` removes the marked batches, otherwise marked
  pages, otherwise the open batch — confirmed by the toast at the bottom right
  and recoverable through undo.
- **Straight pages**: slightly crooked sheets are straightened with a slider
  (−8° to +8°, preview with a guide line). On request abzug estimates the angle
  after every scan — switchable in the settings. The A4 format is kept, free
  corners are filled white.
- **No build chain**: vanilla JS, one SQLite file, one systemd service.

## Installation

Prerequisites: a machine or container on the same network as the scanner, Python
3.11+, `sane-utils`, `sane-airscan`, `python3-pil`, `tesseract-ocr` (used only to
tell upright pages from upside-down ones; the installer pulls everything in). The
scanner has to speak eSCL/AirScan — most Epson, Brother, Canon and HP devices with
WiFi do.

```bash
git clone https://github.com/momentum24111/abzug.git
cd abzug
sudo bash deploy/install.sh
```

The installer creates the `abzug.service` unit, copies the application to
`/opt/abzug` and the data to `/var/lib/abzug`, and starts the web interface on port
**8080**. A reverse proxy (Caddy, nginx) in front is recommended.

Then open it in the browser and go to **Settings**:

- **Scanner**: enter the address `https://<printer-ip>/eSCL/`, test the connection.
- **Paperless-ngx**: address and API token.
- **Papra**: address, organisation ID and token.

Both archives are optional; at least one for exporting.

### Important for operation

`deploy/abzug.service` contains `RestrictAddressFamilies=… AF_NETLINK`. Without that
address family sane-airscan does not find the scanner and every scan ends with
"Error during device I/O" — only inside the service, never on the command line.

For batches use the `airscan:` backend only: the `escl:` backend of the same device
answers "out of documents" after the first page.

## Usage

| Key | Effect |
|---|---|
| `S` | Scan a new batch |
| `A` | Append to the open batch and scan (switches the mode) |
| `Ctrl`+`A` | Select all pages |
| `R` | Rotate the selection |
| `Del` | Delete the selection |
| `E` | Export the selection |
| `D` | Download the selection |
| `U` | Merge the selected pages into one document |
| `Esc` | Clear the selection |
| `Ctrl`+wheel | Change the preview size |

Selecting works like a file explorer: click, `Ctrl`+click, `Shift`+click. On a phone
a long press starts mark mode, a second long press extends the range.

## Architecture

```
Browser ──HTTP──► FastAPI (uvicorn) ──scanimage──► sane-airscan ──eSCL──► scanner
                        │
                        ├── SQLite (/var/lib/abzug/abzug.db)
                        ├── JPEG pages (/var/lib/abzug/sessions/<id>/)
                        └── HTTP ──► Paperless-ngx / Papra
```

Deliberate decisions:

| Decision | Reason |
|---|---|
| `scanimage --batch` instead of an own eSCL client | stable, ADF/duplex comes from the backend |
| JPEG embedded unchanged as a PDF object (`DCTDecode`) | no re-encoding, PDF in milliseconds |
| Rotation as PDF `/Rotate` | image data untouched, no Pillow |
| SQLite plus files | one process, no server, backup is a `tar` |
| Frontend without a framework | ~30 KB JS, no build chain, readable in the browser |
| Soft delete | a misclick destroys no scan, undo stays possible |

## Configuration

`/etc/abzug/abzug.env` (root, `0600`) is optional — the interface stores everything
in SQLite. Environment variables are a fallback and for special cases:

| Variable | Meaning |
|---|---|
| `ABZUG_DATA` | Data directory, default `/var/lib/abzug` |
| `ABZUG_DUPLEX_ROTATE_BACK` | `1` rotates every second page on duplex (default) |
| `ABZUG_TLS_INSECURE` | `1` allows self-signed certificates at the archive |
| `PAPERLESS_URL`, `PAPERLESS_TOKEN` | Fallback when nothing is set in the interface |
| `PAPRA_URL`, `PAPRA_TOKEN`, `PAPRA_ORG_ID` | Fallback for Papra |

## API

The complete, always current description is at **`/docs`** (also `/api/docs`),
machine readable at `/openapi.json`. Every call can be tried there directly.

**Access from outside:** create an API key in the settings under "Interface". It is
shown exactly once and afterwards only reported as "stored". Foreign clients send it
as a header:

```bash
curl -H "X-API-Key: ***" https://abzug.example/api/sessions
curl -H "Authorization: Bearer ***" -X POST https://abzug.example/api/scan \
     -H "Content-Type: application/json" \
     -d '{"source":"adf-duplex","resolution":300,"mode":"Color"}'
```

Without a key the interface is open — meant for running behind a reverse proxy that
already limits access. The own frontend does not need a key: it receives an HttpOnly
cookie when loading and works with that, even when a key is set.

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/scan` | Start a scan (`source`, `resolution`, `mode`, `session_id`) |
| `GET` | `/api/status` | Device state (`pwg:State`, open jobs) |
| `GET` | `/api/devices/active/sources` | Sources the active scanner offers (`flatbed`, `adf`, `adf-duplex`; `null` = unknown) |
| `GET` | `/api/sessions/{id}` | Batch with pages, dividers and splits |
| `POST` | `/api/pages/{id}/rotate` | Rotate 90° |
| `DELETE` | `/api/pages/{id}` | Hide a page (`?drop_session=1` removes an empty batch) |
| `POST` | `/api/pages/{id}/disabled` | Disable a blank page or use it again |
| `POST` | `/api/pages/merge` | Merge the selected pages |
| `POST` | `/api/sessions/{id}/sort` | Interleave two passes |
| `POST` | `/api/sessions/{id}/splits` | Set or remove a divider |
| `GET` | `/api/pages/pdf?ids=…` | PDF or ZIP, depending on the dividers |
| `POST` | `/api/export/pages` | Send pages/documents to the archive |
| `GET` | `/api/history` | The last ten changes |
| `POST` | `/api/history/{id}/undo` | Undo a change |
| `GET`/`PUT` | `/api/settings` | Archive targets (tokens are never returned) |
| `POST`/`DELETE` | `/api/settings/api-key` | Create or remove the key |
| `GET` | `/api/log` | Technical log of the last scans (plain text) |

## Export status

An HTTP success is not yet a document. abzug distinguishes:

- `accepted` — the target took it (Paperless: task UUID, Papra: document ID)
- `error` — the target refused it
- `unknown` — unclear answer → do **not** send it again blindly

## Languages

The interface is fully translated — labels, menus, dialogs, error messages and
status messages. The source of truth is `web/assets/i18n.js`:

- The key is the German original text; a missing translation leaves German in place.
- New language: add a block in `S.<code>`, add the code to `SUPPORTED`.
- Numbers and names are inserted through patterns (`web/assets/i18n.js`, section "Muster").

## Tests

The tests need neither a scanner nor an archive nor network access:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest -q
```

Tests that call the real `tesseract` are skipped when it is not installed.

## Changelog

What changed between versions is in [CHANGELOG.md](CHANGELOG.md) — per version under
"Added / Changed / Fixed".

## Status

Version 1.3.0 — in daily use with an Epson ET-3950 (feeder, flatbed, duplex) and a
Brother ADS-4300N (feeder). Other eSCL devices should work the same way; feedback is
welcome.

Known limits:

- SANE only. Devices without eSCL (pure Windows drivers) do not work.
- Sorting needs two complete passes with an even page count.
- Deletions stay recoverable for ten steps; after that the files are currently not
  removed automatically.
- No automatic cropping, and no text layer: recognition only compares orientations
  during the scan, the archive does the real OCR.
- Blank page detection is a heuristic (ink share, brightness, spread). With very
  faint originals or heavy show-through it can be wrong; that is why nothing is
  deleted, only disabled.

## License

MIT — see [LICENSE](LICENSE).
