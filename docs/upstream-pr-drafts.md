# Entwürfe für Upstream-PRs (Basis: v1.3.0)

Ziel: `momentum24111/abzug`, Branch `master`. Alle Zweige beruhen auf **v1.3.0**,
`pytest` läuft grün, `ruff` meldet keine neuen Befunde. Tests brauchen weder Scanner noch Netz.

| PR | Zweig | Tests | Abhängigkeit |
|----|-------|-------|--------------|
| 1 | `upstream-v130/pr-1-device` | 9 | keine |
| 2 | `upstream-v130/pr-2-scan-errors` | 64 (davon 9 aus PR 1) | **baut auf PR 1 auf** |
| 3 | `upstream-v130/pr-3-pdf-undo` | 21 | keine |

Reihenfolge: PR 1 und PR 3 sofort einreichen. PR 2 erst nach dem Merge von PR 1
(oder jetzt als gestapelten PR mit Hinweis, dass die ersten Commits zu PR 1 gehören).
Alle drei enthalten dasselbe Testgerüst (gleicher Inhalt, mischt sich ohne Konflikt);
PR 2 und PR 3 lassen sich konfliktfrei zusammenführen.

Vergleich:
- PR 1: https://github.com/momentum24111/abzug/compare/master...domdus:abzug:upstream-v130/pr-1-device
- PR 2: https://github.com/momentum24111/abzug/compare/master...domdus:abzug:upstream-v130/pr-2-scan-errors
- PR 3: https://github.com/momentum24111/abzug/compare/master...domdus:abzug:upstream-v130/pr-3-pdf-undo

---

## PR 1

**Titel:** Scanner-Adresse nach „open failed“ neu ermitteln, alte Scanaufträge richtig löschen

```markdown
Basiert auf v1.3.0, getestet (9 Tests). Unabhängig von den anderen PRs.

## Was ändert sich

- **Testgerüst:** pytest, FastAPI-TestClient und eine GitHub-Action. Die Tests laufen ohne Scanner und ohne Netz.
- **Problem:** Die SANE-Adresse des Scanners bleibt 10 Minuten im Zwischenspeicher. Zeigt sie auf eine alte Adresse (Gerät neu angelegt, Reihenfolge in airscan.conf geändert), scheitern alle 5 Versuche mit „open of device … failed“.
  → **jetzt:** Zwischenspeicher verwerfen, Adresse neu ermitteln und sofort noch einmal versuchen (einmal pro Scan).
- **Problem:** Nach dem Speichern der Geräteliste galt die alte Zuordnung weiter.
  → **jetzt:** `write_airscan_conf()` leert die Zwischenspeicher.
- **Problem:** Hängende Scanaufträge wurden unter `…/eSCL/eSCL/ScanJobs/…` gelöscht (404) und blockierten den Scanner weiter.
  → **jetzt:** Die Adresse wird mit `urljoin` richtig gebildet.
- **Problem:** Die Fehlermeldung zeigte oft nur zeroconf-Rauschen.
  → **jetzt:** Sie zeigt die eigentliche `scanimage`-Zeile, gekürzt.

## English summary

Adds a pytest scaffold and CI (no scanner or network needed). After "open of device … failed" the SANE device is
re-resolved once instead of retrying a stale cached id five times; caches are cleared when airscan.conf is
written; the doubled `/eSCL/eSCL/` path when deleting stale scan jobs is fixed; error messages show the actual
scanimage line. Based on v1.3.0, 9 tests.
```

---

## PR 2

**Titel:** Ehrliche Meldungen bei Scanfehlern, Quelle und Eingaben vor dem Scan prüfen

```markdown
Basiert auf v1.3.0, getestet (64 Tests, davon 9 aus PR 1).
**Hängt von PR 1 ab:** Die ersten Commits (Testgerüst, „open failed“, eSCL-Adresse) gehören zu PR 1.
Nach dessen Merge bleiben hier nur die eigenen Commits übrig.

## Was ändert sich

- **Problem:** Feste Fehler (z. B. „setting of option --source failed: Invalid argument“) wurden fünfmal wiederholt, mit Wartezeit.
  → **jetzt:** Abbruch nach dem ersten Versuch mit klarer Meldung.
- **Problem:** Ein gescheiterter Versuch erschien als „Scanner arbeitet noch“, nach dem letzten Versuch wartete abzug noch 25 s.
  → **jetzt:** „Versuch N von M fehlgeschlagen: <Grund>“, nach dem letzten Versuch keine Wartezeit.
- **Problem:** Ein Scan ohne Seiten meldete immer „Kein Papier im Einzug“, auch wenn scanimage mit einem Fehler abbrach. Der Vorgang wurde still ausgeblendet, die echte Ursache stand nirgends.
  → **jetzt:** Der Vorgang steht auf „Fehler“, die Endmeldung zeigt den echten Grund (scanimage-Fehlerzeile bzw. „Keine Seite erhalten (scanimage Exit N)“). Bei teilweise gescannten Stapeln steht die Seitenzahl dabei. „Kein Papier im Einzug“ kommt nur noch, wenn der Einzug wirklich leer war. Ein bestehender Vorgang, an den angehängt werden sollte, wird nie ausgeblendet.
- **Problem:** abzug bot jede Quelle an. Der Epson ET-4850 hat Flachbett und Einzug, aber kein Duplex – der Standard „Duplex“ scheiterte immer.
  → **jetzt:** Die Quellen des aktiven Scanners werden ermittelt (eSCL ScannerCapabilities, sonst `scanimage -A`). Die Oberfläche sperrt nicht angebotene Quellen (durchgestrichen, mit Tooltip). Ist die gespeicherte Quelle nicht verfügbar, wechselt sie mit sichtbarer Meldung auf „Einzug“. Der Scan lehnt eine nicht angebotene Quelle mit klarer Meldung ab („„Duplex“ wird von diesem Scanner nicht unterstützt (verfügbar: Flachbett, Einzug)“). Neuer Endpunkt `GET /api/devices/active/sources`.
- **Problem:** `POST /api/scan` mit Auflösung „abc“ oder `null` gab HTTP 500; die Meldung nannte „100/200/300/600“ (richtig: 150/200/300/600); ein unbekannter Farbmodus ging bis zu scanimage durch.
  → **jetzt:** Quelle, Auflösung und Farbmodus werden geprüft, bevor das Gerät gefragt oder geweckt wird. Fehler sind HTTP 400 mit klarer Meldung, es entsteht kein leerer Vorgang.
- Neue Meldungen sind in Englisch, Italienisch, Spanisch und Französisch übersetzt.

## English summary

Deterministic scanimage errors are no longer retried five times; failed attempts are shown as failed, not as
"scanner busy". A scan with zero pages now shows the real error instead of always "No paper in the feeder"
(that message is only used when the feeder really was empty). Sources are checked against the active scanner's
capabilities (eSCL / `scanimage -A`): unsupported ones (e.g. duplex on an ET-4850) are disabled in the UI and
rejected with a clear message; new endpoint `GET /api/devices/active/sources`. `POST /api/scan` validates
source, resolution and mode before touching the device (400 instead of 500). New strings translated
(en/it/es/fr). Based on v1.3.0, 64 tests. Depends on PR 1.
```

---

## PR 3

**Titel:** Rückgängig nach Zusammenführen, Trenner pro Vorgang, PDF nur mit aktiven und begradigten Seiten

```markdown
Basiert auf v1.3.0, getestet (21 Tests). Unabhängig von den anderen PRs.

## Was ändert sich

- **Problem:** Rückgängig nach dem Zusammenführen einer einzelnen Seite gab HTTP 500 (der Verlaufseintrag hatte `page_id`, Undo erwartete `page_ids`).
  → **jetzt:** Undo nimmt beide Formen an (auch alte Einträge). Zurückgenommen werden nur die Trenner, die das Zusammenführen neu gesetzt hat – vorher vorhandene bleiben.
- **Problem:** Rückgängig nach dem Zusammenführen mehrerer Seiten stellte nur die Reihenfolge wieder her, nicht die Trenner.
  → **jetzt:** Der Verlauf merkt sich gesetzte und entfernte Trenner, Undo stellt sie wieder her.
- **Problem:** Die Antwort des Zusammenführens meldete `reordered` immer als `false`.
  → **jetzt:** `reordered` stimmt.
- **Problem:** Zusammenführen mit nur gelöschten Seiten gab HTTP 500.
  → **jetzt:** HTTP 404 „Seite nicht gefunden“.
- **Problem:** Ein Trenner ließ sich mit einer Seite aus einem anderen Vorgang setzen, und das Entfernen eines Trenners war nicht auf den Vorgang beschränkt.
  → **jetzt:** Setzen nur mit Seiten des eigenen Vorgangs (sonst 404), Entfernen nur im eigenen Vorgang.
- **Problem:** Das Dokument-PDF enthielt stillgelegte Seiten, ignorierte die Begradigung und wurde nach Drehen/Begradigen/Stilllegen nicht neu gebaut (Zwischenspeicher nach Dateialter).
  → **jetzt:** Nur aktive Seiten, begradigt; der Zwischenspeicher hängt am Inhalt und wird bei jeder solchen Änderung neu gebaut.
- **Problem:** Waren alle gewählten Seiten stillgelegt, kam ein PDF ohne Seiten heraus.
  → **jetzt:** HTTP 400 „Alle ausgewählten Seiten sind stillgelegt“. Dokumente ohne aktive Seite fallen aus dem ZIP; bleibt nur eines, kommt ein einzelnes PDF.
- Auswahl-Download, Archiv-Export und Dokument-PDF nutzen jetzt denselben Bauweg (`pdf_pages()`); schlägt die Begradigung einer Seite fehl, kommt sie unbegradigt statt gar nicht.

## English summary

Fixes undo after merging pages: a single page no longer returns HTTP 500 (and only removes the splits it added),
multiple pages now restore the previous splits. `reordered` in the merge response is correct; merging only
deleted pages returns 404 instead of 500. Splits can only be set/removed within their own session. Document PDF,
selection PDF and archive export share one builder: disabled pages are left out, deskew is applied, the document
PDF cache is keyed by content. A selection with only disabled pages returns 400 instead of an empty PDF.
Based on v1.3.0, 21 tests.
```
