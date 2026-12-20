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
- **AI splitting (optional)**: a local language model (Ollama) suggests where a new
  document starts in a stack of mail — or, in automatic mode, sets the dividers and
  exports on its own when every boundary is certain. Off by default; see below.
- **No build chain**: vanilla JS, one SQLite file, one systemd service.

## Installation

Prerequisites: a machine or container on the same network as the scanner, Python
3.11+, `sane-utils`, `sane-airscan`, `python3-pil`, `tesseract-ocr` with
`tesseract-ocr-deu` (to tell upright pages from upside-down ones and, if switched
on, for AI splitting; the installer pulls everything in). The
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

## AI splitting (optional)

A stack of mail is many documents in a row. abzug can suggest where each one
starts. Three stages, cheapest first:

1. **Text recognition** (Tesseract, `deu+eng`) reads every page as it is shown
   (rotation and straightening applied). The text is cached per page.
2. **Rules** decide what is a fact: separator sheets (a fully blank sheet in duplex,
   a blank page in simplex), blank backs, page numbering ("Page 2 of 3"), the back
   of a duplex sheet. Rules always win over the model.
3. **Language model** (Ollama) is asked only for the open transitions: previous
   page against current page, plus the header data of the current document. The
   answer is JSON with a confidence.

Rule of thumb: **when in doubt, keep together.** A wrongly merged document is split
with one click; a wrongly cut one first has to be found.

**Modes** (Settings → "AI splitting"):

| Mode | After every scan |
|---|---|
| Off (default) | nothing — no text recognition, no network |
| Suggest | dividers are marked as suggestions; you confirm |
| Automatic | if *every* transition is certain: set dividers, disable separator sheets and — with "export right after" — send the batch to the archive (one upload per document). Otherwise the batch stays marked "check". |

The scanner is free again as soon as the scan ends; the analysis runs in the
background with a progress bar and can be cancelled. Suggestions appear on the
dividers with their confidence (tooltip: reason and source). Click = confirm;
right-click or long press: confirm, dismiss, one page earlier, one page later.
"Apply all confident ones" in the three-dot menu takes everything at or above the
threshold. Every decision can be undone. Reordering, rotating, deleting or merging
pages marks suggestions as outdated; "Recalculate" refreshes them.

**Requirements**

- `tesseract-ocr` and `tesseract-ocr-deu` on the abzug machine (the installer adds
  them).
- An [Ollama](https://ollama.com) instance reachable from abzug, ideally with a GPU.
  Recommended model: **`qwen2.5:14b`** (about 9 GB VRAM in Q4; `qwen2.5:7b` for
  smaller cards). Optional vision model for pages with hardly any text, e.g.
  `qwen2.5vl:7b`.
- Ollama listens on `127.0.0.1` by default. On the Ollama machine set
  `OLLAMA_HOST=0.0.0.0:11434` and **allow port 11434 only from the abzug host** in
  the firewall — Ollama itself has no authentication.
- "Test connection" in the settings checks reachability and that the model is
  pulled (`ollama pull qwen2.5:14b`).

Without Ollama (or when it does not answer) nothing breaks: suggestions then come
from the rules only, and the progress bar says so.

**Privacy**: page text — and, only with a vision model, a downscaled page image —
goes exclusively to the Ollama instance you entered. Nothing is sent anywhere else.
The recognised text is stored in the local SQLite database next to the scans. Page
text is passed to the model strictly as data; instructions inside a letter are not
followed, and the answer is only read as yes/no plus confidence.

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
| `ABZUG_AI_SPLIT_MODE` | AI splitting: `off` (default), `semi`, `auto` |
| `ABZUG_AI_URL` | Ollama address, default `http://localhost:11434` |
| `ABZUG_AI_MODEL` | Language model, default `qwen2.5:14b` |
| `ABZUG_AI_THRESHOLD` | Minimum confidence for "certain", `0.5`–`1.0`, default `0.9` |
| `ABZUG_AI_VISION_MODEL` | Optional vision model for pages with hardly any text |
| `ABZUG_AI_NUM_CTX` | Context window, default `8192` |
| `ABZUG_AI_TIMEOUT` | Seconds per model request, default `120` |
| `ABZUG_AI_AUTO_EXPORT` | `1` (default) exports after a certain automatic split |
| `ABZUG_AI_EXPORT_TARGET` | `paperless` or `papra`; empty = first configured archive |
| `ABZUG_OCR_LANG` | Tesseract languages, default `deu+eng` |

Values set in the interface win; changes apply to the next analysis without a
restart.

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
| `GET`/`PUT` | `/api/settings` | Archive targets (tokens are never returned), AI splitting |
| `POST` | `/api/sessions/{id}/ai-split` | Start the AI analysis (status under `ai` in the batch) |
| `POST` | `/api/sessions/{id}/ai-split/cancel` | Cancel the analysis |
| `POST` | `/api/sessions/{id}/suggestions/{page_id}` | `accept`, `reject` or `move` (`delta` ±1) a suggestion |
| `POST` | `/api/sessions/{id}/suggestions/accept-all` | Apply all suggestions at or above the threshold |
| `POST` | `/api/ai/test` | Ollama reachable and model present? |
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

The tests need neither a scanner nor an archive nor network access (Ollama is
replaced by a fake transport):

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

Version 1.2.2 — in daily use with an Epson ET-3950 (feeder, flatbed, duplex). Other
eSCL devices should work the same way; feedback is welcome.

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
