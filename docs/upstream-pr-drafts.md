# Upstream-PRs: `domdus/abzug` → `momentum24111/abzug`

Stand: Branch `fix/active-device` @ `ecf0d94`, 15 Commits gegenüber `upstream/master`.
Lokale Tests: **111 passed** (`python -m pytest -q`, nach `pip install -r requirements-dev.txt`).

Die drei Upstream-Zweige liegen auf `origin` und sind **gestapelt** (PR 2 baut auf PR 1, PR 3 auf PR 2).
PRs nacheinander mergen; der nächste PR zeigt danach nur noch seine eigenen Commits gegen `master`.

| PR | Branch auf `domdus/abzug` | Basis für Merge | Tests auf Branch |
|----|---------------------------|-----------------|------------------|
| 1 | `upstream/pr-1-active-device` | `momentum24111/abzug:master` | 47 passed |
| 2 | `upstream/pr-2-scan-reliability` | nach Merge PR 1 | 93 passed |
| 3 | `upstream/pr-3-pdf-undo` | nach Merge PR 2 | 111 passed (≈ `fix/active-device`) |

---

## Aufteilungsvorschlag (3 PRs)

### PR 1 — Aktives Gerät, Testgerüst, SANE-Zuordnung

**Commits (4):** Testgerüst; aktives Gerät aus Einstellungen; `airscan.conf`-ID und `ABZUG_DEVICE`; Cache-Verwerfung bei „open of device … failed“.

**Dateien:** `.github/workflows/tests.yml`, `pytest.ini`, `requirements-dev.txt`, `tests/*` (Gerät + Retry), `app/main.py`, `app/scanner.py`, `deploy/abzug.env.example`, `README*.md`, `CHANGELOG.md` (nur Gerät-Einträge).

### PR 2 — Scan-Läufe: Fehler, Quellen, Status

**Commits (5):** deterministische Fehler; ehrliche Statusanzeige; fehlgeschlagene Läufe sichtbar; Quellen passend zum Gerät; ungültige Auflösung → 400.

**Dateien:** `app/scanner.py`, `app/main.py`, `web/assets/app.js`, `web/assets/i18n.js`, `web/assets/style.css`, weitere Tests (`test_scan_*`, `test_run_scan`, `test_sources`).

### PR 3 — PDF, Trenner, Rückgängig

**Commits (6):** Undo nach Zusammenführen; Trenner im Vorgang; Dokument-PDF; Auswahl-PDF/ZIP; Ruff-Nachziehen.

**Dateien:** `app/main.py`, `app/store.py`, `tests/test_undo_merge.py`, `tests/test_splits.py`, `tests/test_pdf_pages.py`, `CHANGELOG.md` (vollständig wie `fix/active-device`).

---

## PR 1 — Titel & Body

**Titel:** Scanner aus Einstellungen + pytest-Testgerüst

### Beschreibung (für GitHub)

**Zusammenfassung (EN):** Use the scanner chosen in the UI (not only env vars), resolve SANE via `airscan.conf` ID, retry once after stale device open failures; add pytest/CI without a real scanner.

**Problem → Fix**

- **Nur `ABZUG_SCANNER_URL` / Umgebung:** Status und Scan nutzten oft keine in der Oberfläche gewählte Adresse → aktives Gerät aus den Einstellungen, ohne Neustart.
- **Falscher SANE-Eintrag (Name vs. `airscan.conf`-ID):** „Kein Scanner“ trotz konfiguriertem Gerät → Lookup-Reihenfolge ID, Name, IP; `airscan:e0:<id>` auch wenn der Drucker schläft.
- **`ABZUG_DEVICE` am falschen Drucker:** alter Env-Eintrag → nur wenn kein UI-Gerät aktiv oder dasselbe Gerät (ID/Name/IP).
- **10-Minuten-SANE-Cache nach Adresswechsel:** „open of device … failed“ in Schleife → Cache verwerfen, ein sofortiger Retry mit frischer Adresse.
- **Keine automatisierten Tests:** → pytest + GitHub Action, Scanner durch Fakes ersetzt.

**Testplan**

- [ ] `pip install -r requirements-dev.txt && pytest -q` (47 Tests)
- [ ] Scanner in der UI anlegen/umschalten, Scan ohne Neustart
- [ ] Optional: `ABZUG_DEVICE` nur als Fallback

---

## PR 2 — Titel & Body

**Titel:** Scan-Läufe: klare Fehler, Quellen, Status

**Stack:** Nach Merge von PR 1 gegen `master` öffnen (Branch `upstream/pr-2-scan-reliability`).

### Beschreibung (für GitHub)

**Zusammenfassung (EN):** Stop retrying permanent scan errors, show honest retry status, keep failed runs visible, match scan source to device capabilities, validate DPI at scan start.

**Problem → Fix**

- **Fünf Wiederholungen bei dauerhaften Fehlern** (ungültige Quelle, unbekannte Option, Gerät öffnet nicht) → sofort abbrechen mit klarer Meldung; transient weiter retry.
- **„Scanner arbeitet noch“ nach Fehlversuch** → „Versuch X von Y fehlgeschlagen/läuft“; kein sinnloses Warten nach dem letzten Versuch.
- **Fehlerlauf ohne Seiten verschwindet** → Status „Fehler“ mit Meldung; kein falsches „Kein Papier“.
- **„ADF Duplex“ an Geräten ohne Duplex** → Quellen aus eSCL/`scanimage -A`; UI sperrt nicht unterstützte Quellen; `GET /api/devices/active/sources`.
- **Ungültige Auflösung → HTTP 500** → 400 mit korrekten Werten (150/200/300/600).

**Testplan**

- [ ] `pytest -q` (93 Tests)
- [ ] Scan mit ungültiger Quelle / Duplex am ET-4850
- [ ] Fehlerfall in der UI: Meldung bleibt sichtbar

---

## PR 3 — Titel & Body

**Titel:** PDF-Export, Trenner, Rückgängig nach Zusammenführen

**Stack:** Nach Merge von PR 2.

### Beschreibung (für GitHub)

**Zusammenfassung (EN):** Fix undo after page merge, session-scoped splits, consistent document/selection PDFs (active pages, deskew), safer merge when pages were deleted.

**Problem → Fix**

- **Rückgängig nach Zusammenführen → HTTP 500** → Verlaufsformat angepasst; Trenner korrekt zurücknehmen/wiederherstellen.
- **Trenner aus anderem Vorgang** → setzen/entfernen nur im eigenen Vorgang (404 sonst).
- **Dokument-PDF ignoriert Stilllegung/Begradigung** → gleiche Logik wie Auswahl/Export; Cache invalidiert.
- **PDF/ZIP nur mit stillgelegten Seiten** → klare Meldung; leere Dokumente aus ZIP; Merge mit gelöschter Seite → 404.

**Testplan**

- [ ] `pytest -q` (111 Tests)
- [ ] Zusammenführen + Rückgängig (einzeln/mehrere Seiten)
- [ ] Dokument-PDF nach Drehen/Stilllegen

---

## PRs anlegen (GitHub CLI)

`gh` war in der Worker-Umgebung nicht installiert; mit lokalem Token:

```bash
# PR 1
gh pr create \
  --repo momentum24111/abzug \
  --base master \
  --head domdus:upstream/pr-1-active-device \
  --title "Scanner aus Einstellungen + pytest-Testgerüst" \
  --body-file - <<'EOF'
… Body aus Abschnitt PR 1 oben …
EOF

# PR 2 — erst nach Merge von PR 1
gh pr create \
  --repo momentum24111/abzug \
  --base master \
  --head domdus:upstream/pr-2-scan-reliability \
  --title "Scan-Läufe: klare Fehler, Quellen, Status" \
  --body-file …

# PR 3 — erst nach Merge von PR 2
gh pr create \
  --repo momentum24111/abzug \
  --base master \
  --head domdus:upstream/pr-3-pdf-undo \
  --title "PDF-Export, Trenner, Rückgängig nach Zusammenführen" \
  --body-file …
```

Fork-PRs benötigen ein Token mit `repo`-Scope und Berechtigung, Pull Requests in `momentum24111/abzug` zu eröffnen (Collaborator oder erlaubte Fork-PRs).

## PRs anlegen (curl)

```bash
export GITHUB_TOKEN=…   # klassisches PAT oder fine-grained mit PR-Recht auf upstream

create_pr() {
  local title="$1" head="$2" body="$3"
  jq -n --arg t "$title" --arg h "$head" --arg b "$body" \
    '{title:$t, head:$h, base:"master", body:$b}' |
  curl -sS -X POST \
    -H "Authorization: Bearer $GITHUB_TOKEN" \
    -H "Accept: application/vnd.github+json" \
    https://api.github.com/repos/momentum24111/abzug/pulls \
    -d @-
}

# Beispiel PR 1 (Body als Datei)
create_pr "Scanner aus Einstellungen + pytest-Testgerüst" \
  "domdus:upstream/pr-1-active-device" \
  "$(sed -n '/^## PR 1 — Titel/,/^---$/p' docs/upstream-pr-drafts.md)"
```

Alternativ: Compare-URLs im Browser:

- https://github.com/momentum24111/abzug/compare/master...domdus:abzug:upstream/pr-1-active-device
- https://github.com/momentum24111/abzug/compare/master...domdus:abzug:upstream/pr-2-scan-reliability
- https://github.com/momentum24111/abzug/compare/master...domdus:abzug:upstream/pr-3-pdf-undo

---

## Referenz: alle Commits auf `fix/active-device`

```
ecf0d94 ruff: keine neuen Befunde aus den Fixes dieses Zweigs
a102655 Scanstart: ungueltige Aufloesung als 400, Meldung korrigiert
6fa4778 Auswahl-PDF ohne aktive Seiten und Zusammenfuehren geloeschter Seiten
8120030 Quelle gegen die Faehigkeiten des Geraets pruefen
c73abab Scanlauf mit Fehler und ohne Seiten nicht still ausblenden
0d064a2 Statusanzeige: gescheiterte Versuche nicht als "arbeitet noch" zeigen
93cd248 Deterministische Scanfehler nicht fuenfmal wiederholen
6dd84a9 Nach "open of device ... failed" Zuordnung verwerfen und frisch versuchen
20e7b66 Scan-Geraet ueber die airscan.conf-ID, ABZUG_DEVICE nur fuer dasselbe Geraet
435716d Dokument-PDF: stillgelegte Seiten weglassen, Begradigung anwenden
81fa90c Trenner nur im eigenen Vorgang setzen und entfernen
2f8802b Rueckgaengig nach Zusammenfuehren mehrerer Seiten: Trenner wiederherstellen
1460ae5 Undo nach Zusammenführen einer Einzelseite: kein HTTP 500 mehr
b5c2941 Aktives Geraet aus den Einstellungen statt nur aus der Umgebung
8c5e71c Testgerüst: pytest, TestClient, GitHub-Action
```