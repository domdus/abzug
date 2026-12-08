# Changelog

Alle nennenswerten Änderungen an abzug. Format nach
[Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen nach
[SemVer](https://semver.org/lang/de/).

## [Unveröffentlicht] – 1.1.0

### Hinzugefügt

- **Fünf Sprachen**: Deutsch, Englisch, Italienisch, Spanisch, Französisch.
  Die Oberfläche übersetzt sich sofort, inklusive Dialoge, Menüs, Fehler- und
  Statusmeldungen; Standard ist die Browsersprache, umschaltbar in den
  Einstellungen (`web/assets/i18n.js`).
- **Sprachauswahl mit Flaggen**: gezeichnete SVG-Flaggen statt Emoji, weil
  Windows Emoji-Flaggen nur als Buchstaben zeigt.
- **Taste A**: wechselt zwischen „neuer Vorgang" und „anhängen" und startet
  sofort den Scan. `Strg+A` markiert alle Seiten.
- **Tastenkürzel im Scan-Knopf** zeigt den passenden Buchstaben: `S` beim
  Scannen, `A` beim Anhängen.
- **Rückgängig** als beschrifteter Knopf mit Pfeil (vorher nur ein Symbol).
- **Sortieren** mit Auf/Ab-Symbol und erklärendem Text für zwei Durchläufe.

### Geändert

- **Scan-Ziel-Menü** erscheint in voller Knopfbreite direkt darunter statt am
  Bildschirmrand; Auswahlfelder (Auflösung, Farbe, Sprache) öffnen ebenfalls in
  Knopfbreite, das Menü wird nur so breit wie der längste Eintrag.
- **Auflösung und Farbe** sind eigene Menüs im Stil der übrigen Aufklappmenüs
  statt nativer Browser-Auswahlfelder; der Text bleibt einzeilig, notfalls mit
  Auslassungspunkten.
- **Scan-Einstellungen** (Einzug, Auflösung, Farbe) werden gespeichert und beim
  nächsten Aufruf wiederhergestellt.
- **Statusmeldungen** haben eine feste Breite und springen nicht mehr; die
  Ladeschleife ist ein schlichter Ring statt eines Blumen-Symbols.
- **Fußzeile**: `S` = „Scannen neuer Vorgang", `A` = „Anhängen", `Strg+A` =
  „Alle auswählen".
- **Einstellungen**: nur Paperless-ngx und Papra sind Blocktitel mit Trennlinie;
  Sprache und Design sind normale Feldlabels. Mehr Luft zwischen „Einzug" und
  „Auflösung/Farbe".

### Behoben

- **Anhängen überschrieb vorhandene Seiten**: jeder Scan-Lauf schrieb wieder
  `p-0001.jpg` in denselben Ordner. Jetzt bekommt jeder Lauf einen eigenen
  Unterordner und eindeutige Dateinamen.
- **Falsche Seitenreihenfolge im PDF** nach dem Anhängen (Folge des
  Überschreibens).
- **Endlos-Wiederholungen bei leerem Einzug**: nach dem letzten Blatt startet
  kein zweiter, dritter, vierter Versuch mehr; der Scan endet sofort.
- **Meldung „bereit/gerätfrei" beim Öffnen** erscheint nicht mehr; Meldungen
  gibt es erst ab dem ersten Scan.
- **Ladeschleife** ersetzt das Symbol im Scan-Knopf (vorher daneben), ist weiß
  auf dunkelblau und dreht sich auch bei reduzierter Bewegung.
- **Klick auf einen Vorgang** markiert ihn nicht mehr; Markiermodus und
  Checkboxen kommen erst mit Strg/Shift oder langem Drücken.
- **Mattglas-Effekt** beim offenen Menü folgt der Position des Menüs, statt im
  Bereich des Scan-Knopfs dauerhaft maximal zu bleiben.

## [1.0.0] – 2026-12-08

Erste Veröffentlichung: Stapelscan über Einzug, Flachbett und Duplex, Trenner
je Seite, mehrere Dokumente pro Vorgang, Export nach Paperless-ngx und Papra,
ZIP- und PDF-Download, Rückgängig, Handy-Layout, mehrere Scanner.