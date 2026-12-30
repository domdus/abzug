# Entwürfe für Upstream-PRs (Basis: v1.3.0)

Alle Zweige beruhen auf **v1.3.0** und sind getestet (`pytest`, `ruff` ohne neue Befunde).
Fixes, die v1.3.0 schon selbst löst (aktives Gerät für Status/Wecken/Scan, Suche über
Geräte-ID, Reihenfolge der Route `PUT /api/devices/active`, kein stiller Scan am falschen
Gerät), sind nicht mehr enthalten.

Abhängigkeiten: PR 1 und PR 3 sind unabhängig. PR 2 baut auf PR 1 auf.
Alle enthalten dasselbe Testgerüst (identischer Commit-Inhalt, mischt sich ohne Konflikt).

---

## PR 1: Scanner-Adresse nach "open failed" neu ermitteln, alte Aufträge richtig löschen

Zweig: `upstream-v130/pr-1-device`

- Testgerüst: pytest, FastAPI-TestClient, GitHub-Action. Tests laufen ohne Scanner und ohne Netz.
- Problem: Die SANE-Adresse bleibt 10 Minuten im Zwischenspeicher. Zeigt sie auf eine alte Adresse, scheitern alle 5 Versuche mit "open of device … failed".
  → jetzt: Zwischenspeicher verwerfen, Adresse neu ermitteln, sofort ein neuer Versuch (einmal je Scan).
- Problem: Nach dem Speichern der Geräteliste galt die alte Zuordnung weiter.
  → jetzt: `write_airscan_conf()` leert die Zwischenspeicher.
- Problem: Alte Scanaufträge wurden unter `…/eSCL/eSCL/ScanJobs/…` gelöscht (404), sie blockierten weiter.
  → jetzt: richtige Adresse über `urljoin`.
- Fehlertext zeigt die eigentliche `scanimage`-Zeile, gekürzt.

**English:** Adds a pytest scaffold + CI. Re-resolves the SANE device once after "open of device … failed"
instead of retrying a stale cached id five times; clears caches when airscan.conf is written; fixes the
doubled `/eSCL/eSCL/` path when deleting stale jobs. Based on v1.3.0, 9 tests.

---

## PR 2: Ehrliche Meldungen bei Scanfehlern

Zweig: `upstream-v130/pr-2-scan-errors` (baut auf PR 1 auf)

- Problem: Feste Fehler (z. B. ungültige Quelle oder Auflösung) wurden fünfmal wiederholt, mit Wartezeit.
  → jetzt: Abbruch nach dem ersten Versuch, klare Meldung.
- Problem: "Versuch N fehlgeschlagen – warte …" erschien als "Scanner arbeitet noch".
  → jetzt: "Versuch N von M fehlgeschlagen: <Grund>"; nach dem letzten Versuch keine Wartezeit mehr.

**English:** Deterministic scanimage errors are no longer retried five times; failed attempts are shown as
failed (not as "scanner busy"); no pointless wait after the last attempt. Based on v1.3.0, 21 tests (incl. PR 1).

---

## PR 3: Rückgängig nach Zusammenführen, Trenner, Dokument-PDF

Zweig: `upstream-v130/pr-3-pdf-undo` (unabhängig)

- Problem: Rückgängig nach dem Zusammenführen einer Einzelseite gab HTTP 500.
  → jetzt: funktioniert.
- Problem: Rückgängig nach dem Zusammenführen mehrerer Seiten stellte die Trenner nicht wieder her.
  → jetzt: Trenner kommen zurück.
- Problem: Trenner konnten über die Seiten-ID in einem fremden Vorgang gesetzt/entfernt werden.
  → jetzt: nur im eigenen Vorgang.
- Problem: Das Dokument-PDF enthielt stillgelegte Seiten und ignorierte die Begradigung.
  → jetzt: nur aktive Seiten, begradigt.
- Problem: Auswahl-PDF ohne aktive Seiten / Zusammenführen gelöschter Seiten lief ins Leere.
  → jetzt: klare Fehlermeldung.

**English:** Fixes undo after merge (single page: HTTP 500; multiple pages: splits restored), scopes split
removal to the session, document PDF skips disabled pages and applies deskew, clean errors for empty
selections. Based on v1.3.0, 21 tests.
