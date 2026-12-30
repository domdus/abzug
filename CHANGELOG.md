# Changelog

Alle nennenswerten Änderungen an abzug. Format nach
[Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen nach
[SemVer](https://semver.org/lang/de/).

## [Unveröffentlicht]

### Neu

- **Nur Quellen, die der Scanner kann.** Die gewählte Quelle wird gegen die
  Fähigkeiten des Scanners geprüft. Quellen, die das Gerät nicht anbietet
  (z. B. Duplex beim Epson ET-4850), sind in der Auswahl gesperrt. Welche
  Quellen das aktive Gerät hat, meldet der neue Endpunkt
  `GET /api/devices/active/sources`.

### Geändert

- **Gescheiterte Versuche klar benannt.** Ein gescheiterter Scanversuch
  erscheint in der Statusanzeige als „Versuch N von M fehlgeschlagen: Grund“
  statt als „Scanner arbeitet noch“.
- **Eingaben werden zuerst geprüft.** Quelle, Auflösung und Farbmodus werden
  kontrolliert, bevor abzug den Scanner anspricht; ungültige Werte führen
  sofort zu einer verständlichen Meldung.

### Behoben

- **Echter Fehler statt „Kein Papier im Einzug“.** Liefert ein Scan keine
  Seiten, zeigt abzug jetzt die tatsächliche Ursache an, statt immer „Kein
  Papier im Einzug“ zu melden.
- **Keine fünf Wiederholungen bei dauerhaften Fehlern.** Fehler, die ein
  weiterer Versuch nicht behebt, werden nicht mehr fünfmal wiederholt.
- **Scanner-Adresse wird neu ermittelt.** Schlägt das Öffnen des Geräts fehl
  („open of device … failed“), ermittelt abzug die SANE-Adresse des Scanners
  neu, statt an der veralteten festzuhalten.
- **Alte Scanaufträge werden wieder gelöscht.** Beim Aufräumen hängender
  Scanaufträge entstand ein doppelter Pfad `/eSCL/eSCL/`, das Löschen schlug
  fehl. Die Adresse wird jetzt richtig gebildet.
- **Richtige Liste der erlaubten Auflösungen.** Die Meldung bei einer
  ungültigen Auflösung nannte veraltet „100/200/300/600“ und nennt jetzt
  150/200/300/600.

## [1.3.0] – 2026-12-30

### Neu

- **Ein Scan-Zustand für alle Fenster.** Der Server führt den Scan jetzt selbst
  und schickt den Zustand live an jedes offene Fenster. Ein auf dem Rechner
  gestarteter Scan läuft auf dem Server weiter, wenn das Fenster geschlossen
  wird; öffnet man abzug auf dem Handy, steht dort derselbe Vorgang mit
  Stopp-Knopf, Platzhalter-Seite und derselben Meldung unten rechts. Ein
  Abbruch in einem Fenster wirkt sofort im anderen. Auch Änderungen an
  Vorgängen und Seiten (löschen, drehen, Trenner, Export, Einstellungen)
  erscheinen ohne Neuladen in allen Fenstern.
- **Ladeanzeige bei der Gerätesuche.** Während „Geräte im Netz suchen" läuft,
  zeigt das Scanner-Fenster einen drehenden Ring mit Text statt einer nüchternen
  Zeile; der Suchknopf ist so lange gesperrt.
- **Scanner-Zustand oben rechts.** Der Punkt zeigt „Nicht erreichbar", wenn der
  Scanner nicht antwortet (etwa ausgeschaltet) — vorher stand dort immer
  „Bereit". Nachgefragt wird höchstens alle fünf Minuten, damit die Abfrage den
  Scanner nicht wach hält. Im Scanner-Fenster gibt es dafür ein Feld für die
  MAC-Adresse zum Aufwecken.

### Behoben

- **Schlafender Scanner wird geweckt.** Statusabfrage und Aufweckpaket gingen
  bisher immer an den in der Konfigurationsdatei hinterlegten Scanner, nicht an
  den gerade ausgewählten. Jetzt fragt abzug den aktiven Scanner direkt, schickt
  ihm ein Aufweckpaket (MAC-Adresse aus der Geräte-ID oder im Scanner-Fenster
  eingetragen) und weckt ihn zusätzlich mit einem kleinen Scanauftrag, wie es
  Brother-Geräte im Standby brauchen.
- **Scan landete auf dem falschen Gerät.** Die Scan-Adresse wurde über den
  Anzeigenamen gesucht; steht der Scanner unter seiner Geräte-ID in der Liste,
  blieb die Suche leer und der Scan lief stillschweigend auf dem in der
  Konfigurationsdatei hinterlegten Gerät. Jetzt zählt die Geräte-ID, und wenn
  nichts passt, kommt eine Meldung statt eines fremden Scans.
- **Seitenlänge im Einzug.** Ohne Seitengröße nahm der Brother seine maximale
  Scanlänge: jede Seite über einen Meter lang, der Großteil leere graue Fläche.
  Für den Einzug wird jetzt A4 vorgegeben.
- **Speicher bei großen Stapeln.** Beim Ausrichten vieler Seiten lief der Dienst
  in die Speichergrenze (512 MB) und wurde neu gestartet; der Vorgang stand
  danach auf „Abgebrochen“. Bilder werden jetzt kleiner dekodiert, die Grenze
  liegt bei 1 GB.
- **Ausrichtung kopfstehender Seiten.** Der graue Scannrand links und rechts
  verfälschte die Messung, sodass kopfstehende Briefe als quer erkannt und
  seitlich gedreht wurden. Der Rand wird jetzt vor der Messung abgeschnitten.
- **Zweiter Scanner ist auswählbar.** Der Klick auf ein anderes Gerät — im
  Scanner-Fenster wie im Dropdown oben rechts — lief in die falsche Route und
  wurde abgelehnt, sodass immer der erste Scanner aktiv blieb.
- **Mauszeiger über Textfeldern.** Eingabefelder zeigten eine Hand statt des
  Schreibzeigers; nur echte Knöpfe und Auswahlfelder zeigen jetzt die Hand.
- **Netzsuche nach Scannern.** Die Suche braucht kalt etwa zehn Sekunden und
  kam gelegentlich leer zurück; dieses leere Ergebnis wurde eine Minute lang
  gemerkt, sodass jeder weitere Klick sofort „Kein Gerät gefunden" meldete,
  ohne noch einmal zu suchen. Jetzt wird nur ein gefundenes Ergebnis
  zwischengespeichert, ein erneuter Klick sucht wirklich neu.

## [1.2.2] – 2026-12-20

### Behoben

- **Innenabstand in allen Fenstern.** In Scanner, Einstellungen, Tastenkürzeln,
  Bestätigung und Begradigen lief der Inhalt bis auf 1 px an den linken und
  rechten Rahmen. Jetzt sitzen Einleitung, Karten, Felder und Listen wie Titel
  und Fußzeile 22 px innen — einheitlich in allen Fenstern.

## [1.2.1] – 2026-12-19

### Neu

- **Scan abbrechen.** Während eines Laufs wird der Scan-Knopf zur roten
  Stopptaste (Stopp-Symbol, Beschriftung „Stoppen", auch am Handy). Ein Druck
  beendet den Vorgang; bereits gescannte Seiten bleiben erhalten. Die
  Stopptaste hat den Ton `#ba4a4c`, einfarbig über den Knopf und den
  Pfeil-Teil rechts daneben.
- **Automatische Ausrichtung.** Ein Blatt, das quer oder auf dem Kopf
  eingezogen wurde, wird nach dem Scan gedreht — einschaltbar in den
  Einstellungen (Standard aus). Die Richtung kommt aus dem Zeilen- und
  Spaltenprofil, oben/unten aus einem Texterkennungs-Vergleich beider Lagen;
  ist der Unterschied nicht deutlich, bleibt die Seite, wie sie ist. Fotos,
  Grafiken und leere Seiten bleiben unangetastet. Im Rechtsklick-Menü gibt es
  zusätzlich „Ausrichten" für eine einzelne Seite.
- **Scaneinstellungen gelten für alle Geräte.** Einzug, Auflösung und Farbe
  lagen im Browser und waren damit auf jedem Gerät anders. Sie werden jetzt
  zusammen mit den übrigen Einstellungen gespeichert — was am Rechner
  eingestellt ist, steht auch am Handy. Sprache und Design bleiben bewusst
  geräteabhängig.
- **Schiefe Seiten begradigen.** Unter jeder Seite gibt es einen Regler-Knopf
  (Lineal-Symbol) und im Rechtsklick-Menü „Begradigen": Vorschau mit
  Führungslinie, Regler von −8° bis +8°, „Automatisch" misst die Schieflage,
  „Übernehmen" speichert. Der Winkel steht als Kennzeichen an der Seite
  (z. B. `+1,8°`) und lässt sich jederzeit nachjustieren.
- **Automatisch begradigen** in den Einstellungen (Standard aus): nach jedem
  Scan wird der Winkel geschätzt und gespeichert. Erkannt werden Schieflagen
  bis 8°; das A4-Format bleibt erhalten, freie Ecken werden weiß gefüllt.
  Die Begradigung wirkt auch in Download, PDF und Export.
- **Adresse merkt sich den Vorgang.** Beim Öffnen steht `?vorgang=<id>` in der
  Adresse, ein Neuladen landet wieder im selben Vorgang. Der Zurück-Knopf
  wechselt zum vorher geöffneten Vorgang, Vorwärts entsprechend zurück.
  Adressen mit unbekanntem Vorgang räumen sich auf („Vorgang nicht gefunden").
- **Löschen ohne Rückfrage.** `Entf` bei geöffnetem Vorgang ohne Seitenauswahl
  entfernt den Vorgang; Seiten und Vorgänge verschwinden ohne Bestätigungsdialog.
  Bestätigt wird unten rechts mit demselben Hinweisfeld wie beim Scan, mit
  Papierkorb-Symbol: „Vorgang gelöscht", „Seite gelöscht", „Seiten gelöscht".
  Rückgängig geht weiterhin über das Rückgängig-Menü.
- **Rechtsklick-Menü.** Auf einer Seite: Drehen, Löschen. Auf einem Vorgang:
  Löschen. Bei Mehrfachauswahl heißen die Einträge „Ausgewählte drehen (n)"
  bzw. „Ausgewählte löschen (n)".

### Behoben

- **Entf löschte markierte Vorgänge nicht.** Die Taste kannte nur markierte
  Seiten und den offenen Vorgang. Jetzt gilt: markierte Vorgänge zuerst,
  danach markierte Seiten, sonst der offene Vorgang — jeweils mit Meldung
  und ohne Rückfrage.
- **Automatische Ausrichtung drehte Seiten falsch.** Die bisherige Schätzung
  („wo sitzt die Grundlinie einer Zeile") lag bei dichten Listen und
  Formularen daneben — fünf Seiten eines Vorgangs wurden ohne Anlass gedreht.
  Neu: die Richtung (längs/quer) kommt aus dem Zeilen- gegen Spaltenprofil,
  „richtig oder kopfstehend" aus einem Texterkennungs-Vergleich beider Lagen
  (Tesseract; aufrecht liest 75–85, kopfstehend 25–30). Ist der Unterschied
  nicht deutlich, bleibt die Seite unverändert. Geprüft an 104 Lagen
  (26 Seiten × 4 Drehungen): 91 richtig, 13 ohne Entscheidung, 0 falsch.
- **Bilder nach einem Scan nicht ladbar.** Die begradigten Fassungen wurden
  erst beim ersten Abruf gerechnet (rund 1 s je Seite, ein Vorgang nach dem
  anderen) — fiel in diese Zeit ein Neustart, blieben die Kacheln leer. Sie
  werden jetzt beim Scan vorbereitet, bei einem Fehler wird das Originalbild
  geliefert, und der Browser versucht es zweimal erneut.
- **Die Auflösung wurde im Scan-Bereich abgeschnitten.** „300 dpi · Standard"
  stand als „300 dpi · Stan…" da, weil sich Auflösung und Farbe die Zeile
  hälftig teilten. Die Auflösung bekommt jetzt die breitere Spalte, „Farbe"
  braucht kaum Platz.
- **Der Platzhalter im Token-Feld blieb deutsch.** „wird nicht angezeigt" stand
  auch in der englischen, italienischen, spanischen und französischen
  Oberfläche im Eingabefeld; jetzt ist er übersetzt.
- **Gedrehte Seiten wurden im PDF gestreckt.** Bei 90° und 270° tauschte der
  PDF-Bauer zusätzlich die Seitengröße, obwohl `/Rotate` das schon übernimmt —
  ein A4-quer-Blatt erschien dadurch in die Hochkant-Seite gequetscht. Jetzt
  bleibt die Seitengröße die des Bildes, gedreht wird nur die Ansicht: das
  Blatt wird gedreht, nicht verzerrt (betrifft Download, Dokument-PDF und
  Export nach Paperless/Papra).
- **Laufender Scan ist nach dem Neuladen sichtbar.** Bisher zeigte die Seite
  nach einem Reload oder auf einem zweiten Gerät wieder „Scannen", obwohl ein
  Lauf aktiv war. Jetzt erscheint sofort die rote Stopptaste mit der laufenden
  Meldung; startet ein Scan auf einem anderen Gerät, während die Seite offen
  ist, wechselt der Knopf innerhalb weniger Sekunden ebenfalls.
- **Flachbett scannte endlos.** Ein Flachbett-Scan lief mit dem Seitenlimit des
  Einzugs (200) und nahm dieselbe Auflage immer wieder auf. Er holt jetzt genau
  eine Seite und endet.
- **Kein hängendes „läuft" nach einem Neustart.** Vorgänge, die beim Beenden
  des Dienstes noch liefen, werden als abgebrochen markiert.
- **Seitenwerkzeuge am Handy sichtbar.** Drehen, Begradigen und Löschen unter
  den Seiten waren bei kleinen Vorschauen ausgeblendet und sonst nur bei
  Mausberührung sichtbar — am Handy also unsichtbar, aber antippbar. Jetzt
  dauerhaft zu sehen (mittlere bis größte Vorschau); bei der kleinsten
  Vorschau stehen sie im Drei-Punkte-Menü.
- **Dialoge halten Abstand zum Bildschirmrand.** Auf schmalen Schirmen liefen
  sie bis an beide Kanten; jetzt bleiben 12 px Rand.
- **Kontextmenü war so breit wie das Fenster.** Es erbte `right: 0` aus der
  Menü-Vorlage; bei fester Position spannt das über die ganze Seite. Jetzt
  190 px breit (höchstens Textbreite) und mit Symbolen vor den Einträgen.
- **Scan-Meldung ist jetzt eindeutig.** „Scanner ist bereit" mit Ladeschleife
  war widersprüchlich; Zustandsmeldungen erscheinen nicht mehr als laufende
  Tätigkeit. Die Meldung steht sofort beim Start, bleibt während des Scans
  sichtbar und endet mit „Scan fertig – n Seiten" bzw. „Kein Papier im Einzug".
- **Erfolgreiche Scans wurden verworfen.** Die Seitenzählung schaute in den
  Lauf-Ordner, aus dem jede Seite sofort in den Vorgang verschoben wird — sie
  fand dort nichts, meldete „0 Seiten", wiederholte den Scan mehrfach und
  löschte den Vorgang am Ende samt Bilddateien. Gezählt wird jetzt, was der
  Scanner tatsächlich gemeldet hat.
- **Ein leerer Lauf löscht nichts mehr hart.** Solche Vorgänge werden nur noch
  ausgeblendet, damit ein Zählfehler keine echten Seiten vernichten kann.

## [1.2.0] – 2026-12-10

### Hinzugefügt

- **Leere Seiten werden erkannt und stillgelegt.** Nach dem Scan prüft abzug
  jede Seite (Tintenanteil, Helligkeit, Streuung) und deaktiviert leere
  Rückseiten automatisch. Nichts wird gelöscht: die Seite bleibt sichtbar,
  trägt ein „leer"-Kennzeichen und lässt sich mit einem Klick zurückholen.
  Stillgelegte Seiten fehlen in Download und Export, bleiben beim Sortieren
  aber an ihrem Platz — zwei Durchgänge (Vorderseiten, Rückseiten) sortieren
  dadurch weiterhin korrekt.
- **`U` auf einer einzelnen Seite** trennt sie als eigenes Dokument ab
  (Trenner davor und danach), ohne Rückfrage.
- **Seiten mit der Maus umsortieren**: Blatt greifen und ziehen; an der
  Stelle, an der es landen würde, leuchtet eine dicke gelbe Linie — auch dann,
  wenn dort schon ein Trenner sitzt (der bleibt blau und dünn).
- **Plus-Knopf in der Vorgangsliste**: legt einen leeren Vorgang an, stellt ihn
  nach oben und öffnet ihn sofort.
- **Platzhalter-Seite beim Scannen**: Solange noch keine Seite da ist, steht an
  ihrer Stelle eine Kachel mit Wellenmuster und wanderndem Scanstreifen; bei
  einem laufenden Scan an einen bestehenden Vorgang erscheint die nächste Seite
  als Platzhalter am Ende. Sobald das Bild da ist, wird daraus die echte Seite.
  Der Platzhalter übernimmt die Höhe einer fertigen Seite und lässt den Abstand
  für den Trenner frei, damit er exakt im Raster der übrigen Seiten sitzt.
- **Nachträgliche Prüfung** über das Drei-Punkte-Menü: „Leere Seiten erkennen"
  untersucht einen bereits gescannten Vorgang und legt leere Blätter still,
  ohne neu zu scannen.
- **Empfindlichkeit einstellbar** (Einstellungen → „Leere Seiten"): Regler von
  1 bis 10, Standard 5 mit Empfehlungshinweis rechts unter dem Regler. Höher =
  mehr Seiten gelten als leer; greift die Erkennung zu hart zu, Stufe senken.
- **Automatik abschaltbar**: Häkchen „Nach jedem Scan automatisch prüfen".
  Ohne Häkchen passiert nur noch, was man im Drei-Punkte-Menü auslöst.
- **Rückmeldung mit Ladeschleife**: während die Prüfung läuft, dreht sich die
  Schleife in der Meldung; danach kommt ein kurzes „n Seiten stillgelegt" bzw.
  „Keine leeren Seiten gefunden". Nach einem Scan steht die Zahl der leeren
  Seiten in der Fertig-Meldung.
- **HTTP-Schnittstelle mit Dokumentation** unter `/docs` (Swagger) und
  `/openapi.json`. Alle Funktionen sind von außen aufrufbar.
- **API-Schlüssel**: in den Einstellungen erzeugen, einmal sichtbar, danach nur
  „hinterlegt". Fremde Clients senden ihn als `X-API-Key` oder
  `Authorization: Bearer`. Die eigene Oberfläche arbeitet über ein
  HttpOnly-Cookie weiter.
- **Technisches Protokoll** unter `/api/log` und als Link in den Einstellungen:
  dort stehen die vollständigen Scanner-Meldungen für die Fehlersuche.

### Geändert

- **Dialoge einheitlich**: Inhalt hat oben und unten 18 px Abstand, und die
  dünnen Trennlinien unter dem Titel bzw. über den Knöpfen erscheinen nur noch,
  wenn der Inhalt tatsächlich scrollt. Passt alles ins Fenster, bleibt es ohne
  Linien und ohne Scrollbalken.
- **Schalter statt Kontrollkästchen** überall dort, wo etwas ein- oder
  ausgeschaltet wird (Automatik-Prüfung, „Vorgang ebenfalls löschen"): runder
  Knopf auf einer Bahn, animiert beim Umschalten. Auswahlkästchen in Listen
  bleiben eckig, weil sie Markieren und nicht Schalten bedeuten.
- **„Token löschen" ist ein Knopf** und löscht sofort — kein Schalter, bei dem
  man erst beim Speichern erfährt, was passiert. Rot umrandet, ausgegraut, wenn
  kein Token hinterlegt ist.
- **Exportziele zeigen einen Schalter** links vom Namen (an/aus) statt eines
  Hakens, der nur die Farbe wechselt.
- **Labels in den Einstellungen sitzen oben** auf Höhe der ersten Bedienreihe
  statt mittig im Block.
- **Zusammenfügen und Leerprüfung liegen im Drei-Punkte-Menü** der
  Werkzeugleiste; es steht direkt links vom Exportieren-Knopf und bleibt bei
  einem Umbruch mit ihm zusammen. Am Desktop zeigt es nur diese beiden
  Einträge, am Handy zusätzlich Drehen und Löschen.
- **Einstellungen aufgeräumt**: „Schnittstelle" ist ein normales Label mit
  Knöpfen rechts, Beschreibung darunter; „Weitere Informationen" ist ein
  eigener Abschnitt mit zwei Knöpfen zu API-Dokumentation und Protokoll.
- **Werkzeugleiste sitzt wieder rechts.** Ein fehlendes `</div>` nach dem
  Umbau hatte die Seitenliste in die Werkzeugleiste geschoben; dadurch wurden
  die Knöpfe zwischen Seitenzahl und unsichtbarem Rest verteilt und wirkten
  mittig.
- **Der leere Willkommensbereich ist weg.** Statt „Stapel einlegen, Scannen
  drücken" mit zwei Blättern steht dort jetzt derselbe Aufbau wie bei einem
  Vorgang mit Seiten: Seitenzahl links, Werkzeuge rechts.
- **Export meldet sich**: während der Übertragung läuft eine Meldung mit
  Ladeschleife, danach das Ergebnis (Erfolg oder Fehler mit Schließen-Knopf).
- **Meldungen sind schlichter.** Statt „Scanner bereit (ADF: ScannerAdfLoaded)"
  oder „Versuch 3 fehlgeschlagen, warte 15 s" steht dort „Scanner ist bereit",
  „Scanner wird vorbereitet", „Seite 7 gescannt" oder „Fertig – 12 Seiten".
  Technische Details wandern ins Protokoll.
- Ein Scan ohne jede Seite hinterlässt keinen leeren Vorgang mehr; die Liste
  meldet stattdessen kurz „Kein Papier im Einzug".

### Behoben

- **Mattglas ist kräftiger** (Helligkeit bis 0,5 statt 0,62, Weichzeichner
  1,55 px statt 1,2 px) — auch der Schleier hinter Dialogen.
- **Kein Aufblitzen mehr beim Loslassen**: Die Stärke läuft von der aktuellen
  Position aus weiter, statt kurz auf null zu springen und neu einzublenden.
- **Mattglas liegt über dem ganzen Inhalt.** Der Weichzeichner saß nur auf der
  Scan-Spalte (`.panel`); Seiten und Werkzeuge (`.workspace`) blieben klar.
  Jetzt werden beide gemeinsam und abhängig vom Öffnungsgrad gedimmt, die
  Kopfzeile bleibt scharf.
- **Tastenkürzel wirken überall.** Bei fokussiertem Radio- oder
  Kontrollkästchen (etwa nach dem Umschalten des Einzugs) wurden `S` und `A`
  verschluckt; jetzt fangen nur noch echte Textfelder die Tasten ab.
- **Exporthinweis zeigt wieder, wann exportiert wurde.** Die Zeitangabe war auf
  schmalen Seitenkacheln abgeschnitten. Jetzt bricht der Seitenfuß bei Bedarf um,
  die Pille steht rechtsbündig und bleibt vollständig innerhalb der Kachel; auf
  kleinen Vorschauen erscheint sie kurz (`1 d`, `3 h`, `5 m`).

## [1.1.0] – 2026-12-09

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
