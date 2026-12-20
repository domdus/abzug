# Changelog

Alle nennenswerten Änderungen an abzug. Format nach
[Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen nach
[SemVer](https://semver.org/lang/de/).

## [Unreleased]

### Neu

- **KI-Trennung (optional, Standard aus).** abzug schlägt vor, wo im Poststapel
  ein neues Dokument beginnt: Texterkennung (Tesseract) je Seite, dann feste
  Regeln (Trennblatt, leere Rückseite, „Seite x von y“, Rückseite eines
  Duplex-Blatts), dann für die offenen Übergänge ein lokales Sprachmodell über
  Ollama (empfohlen `qwen2.5:14b`). Im Zweifel bleibt zusammen, was
  zusammenliegt.
  - Modus „Vorschlagen“: Vorschläge erscheinen an den Trennern mit Sicherheit in
    Prozent, „prüfen“, „Widerspruch“ oder „veraltet“; Klick bestätigt,
    Rechtsklick bzw. langer Druck bietet Verwerfen und Verschieben um eine Seite.
  - Modus „Automatisch“: ist jeder Übergang sicher, setzt abzug die Trenner,
    legt Trennblätter still und schickt den Vorgang auf Wunsch sofort ans Archiv
    (ein Upload je Dokument). Sonst bleibt der Vorgang mit „prüfen“ markiert.
  - Der Scanner ist sofort wieder frei; die Analyse läuft im Hintergrund mit
    Fortschritt und Abbrechen. Im Drei-Punkte-Menü: „Trennstellen
    vorschlagen“ und „Alle sicheren übernehmen“.
  - Jede Übernahme lässt sich rückgängig machen, auch das Stilllegen der
    Trennblätter. Umsortieren, Drehen, Löschen oder Zusammenfügen machen
    offene Vorschläge veraltet.
  - Ohne erreichbares Ollama: nur Regeln, mit Hinweis. Der Seitentext geht
    ausschließlich an die eingetragene Ollama-Instanz.
  - Einstellungen in der Oberfläche oder per `ABZUG_AI_*`; Änderungen wirken
    ohne Neustart. Neue Endpunkte unter `/api/sessions/{id}/ai-split`,
    `/api/sessions/{id}/suggestions/…` und `/api/ai/test`.

### Behoben

- **Scanner aus der Oberfläche gilt sofort.** Status, Aufwachen und das
  Aufräumen alter Aufträge lasen die eSCL-Adresse nur aus
  `ABZUG_SCANNER_URL`. War sie leer, galt der Scanner immer als „nicht
  erreichbar", obwohl er in der Oberfläche mit Adresse angelegt war; nach
  60 s Warten brach der Scan ab. Jetzt zählt das aktive Gerät aus den
  Einstellungen, bei jedem Zugriff frisch gelesen — Anlegen, Ändern und
  Umschalten wirken ohne Neustart. `ABZUG_DEVICE` und `ABZUG_SCANNER_URL`
  sind nur noch Rückfall. Die Adresse darf mit oder ohne abschließenden `/`
  eingetragen sein.
- **Umschalten des aktiven Scanners.** Der Wechsel in der Geräteliste
  scheiterte mit „Name und Adresse sind erforderlich", weil die Anfrage beim
  Bearbeiten-Endpunkt landete.
- **SANE-Adresse des Geräts.** Gesucht wurde nur nach dem Anzeigenamen
  („EPSON ET-4850 Series"), abzug trägt in `airscan.conf` aber die ID ein
  („EPSON-ET-4850-Series"). Ohne passenden mDNS-Eintrag hieß es „Kein Scanner
  ausgewählt". Reihenfolge jetzt: ID aus `airscan.conf`, Name, IP der
  eSCL-Adresse (airscan vor escl), `ABZUG_DEVICE`. Nach dem Schreiben von
  `airscan.conf` wird die zwischengespeicherte Geräteliste verworfen.
- **Kein Scanner gewählt.** Die automatische Auswahl war nicht erreichbar.
  Sie nimmt jetzt das einzige gefundene Gerät; bei mehreren rät sie nicht,
  sondern nennt die gefundenen Geräte.
- **Hängende Aufträge löschen.** Die Adresse alter Scanaufträge wurde doppelt
  zusammengesetzt (`/eSCL/eSCL/ScanJobs/…`), das Löschen ging ins Leere.
- **Rückgängig nach „Zusammenführen“ einer einzelnen Seite.** Der
  Verlaufseintrag hatte ein anderes Format, als Rückgängig erwartete; das
  endete in HTTP 500. Jetzt werden beide neu gesetzten Trenner (davor und
  danach) zurückgenommen, ein schon vorhandener bleibt stehen.
- **Rückgängig nach „Zusammenführen“ mehrerer Seiten.** Bisher kam nur die
  Reihenfolge zurück; die dabei entfernten Trenner fehlten danach, die neu
  gesetzten blieben stehen. Der Verlauf merkt sich jetzt die betroffenen
  Trenner und stellt sie wieder her, ohne spätere Änderungen anzufassen. Die
  Antwort meldet `reordered` wieder richtig (war immer `false`).
- **Trenner nur im eigenen Vorgang.** Das Entfernen eines Trenners löschte
  ohne Vorgangsfilter; ein Trenner für eine Seite aus einem anderen Vorgang
  wurde angenommen. Beides ist jetzt auf den Vorgang beschränkt (fremde Seite:
  404).
- **Dokument-PDF wie Auswahl und Export.** Das PDF eines Dokuments (Ansicht
  und Export eines Dokuments) übernahm stillgelegte Seiten und ignorierte die
  Begradigung; nach Drehen oder Stilllegen kam außerdem ein altes,
  zwischengespeichertes PDF. Alle drei Wege nutzen jetzt dieselbe
  Seitenauswahl, der Zwischenspeicher richtet sich nach dem Inhalt.
- **Scan-Gerät über die ID aus `airscan.conf`.** `scanimage -d` bekommt die
  ID des aktiven Geräts (`airscan:e0:<id>`), auch wenn `scanimage -L` gerade
  nichts liefert (Drucker schläft); dann gilt die Position in
  `airscan.conf`. Ein Anzeigename mit Doppelpunkten gilt nicht mehr als
  SANE-Adresse. `ABZUG_DEVICE` gilt, wenn kein Gerät in der Oberfläche
  aktiv ist; bei aktivem Gerät nur, wenn es dasselbe Gerät meint (ID, Name
  oder IP) — sonst würde ein alter Eintrag still am falschen Drucker scannen.
- **Veraltete Geräteadresse nach „open of device … failed“.** Die
  SANE-Zuordnung bleibt 10 Minuten im Zwischenspeicher; zeigte sie auf eine
  alte Adresse, liefen alle Versuche ins Leere. Jetzt wird sie beim
  gescheiterten Öffnen verworfen und genau einmal sofort mit der frisch
  ermittelten Adresse wiederholt (auch beim Flachbett).
- **Keine fünf Versuche bei Fehlern, die bleiben.** Lehnt der Scanner eine
  Einstellung ab („setting of option --source failed: Invalid argument“),
  kennt scanimage eine Option nicht oder lässt sich das Gerät auch unter
  frisch ermittelter Adresse nicht öffnen, bricht der Scan sofort mit einer
  klaren Meldung ab, statt rund eine Minute lang dasselbe zu wiederholen.
  Vorübergehende Fehler (Gerät beschäftigt, E/A-Fehler) werden weiter
  wiederholt.
- **Ehrliche Anzeige bei Wiederholungen.** Ein gescheiterter Versuch
  erschien als „Scanner arbeitet noch“. Jetzt steht dort „Versuch 2 von 5
  fehlgeschlagen: …“ mit dem Kern der Fehlermeldung, beim nächsten Anlauf
  „Versuch 3 von 5 läuft“. Nach dem letzten Versuch wartet abzug nicht mehr
  sinnlos 25 s.
- **Scanfehler bleiben sichtbar.** Ein Lauf ohne Seiten, aber mit Fehler,
  wurde still ausgeblendet und blieb mit „Scanner arbeitet noch“ hängen; die
  Oberfläche meldete „Kein Papier im Einzug“. Jetzt steht der Vorgang auf
  „Fehler“ mit dem Kern der Meldung (z. B. „… Invalid argument“), bei
  teilweise gescannten Stapeln mit der Seitenzahl. Ausgeblendet wird nur
  noch ein eigens angelegter Vorgang, dessen Lauf ohne Fehler nichts
  geliefert hat (Einzug leer, Abbruch) — nie ein bestehender Vorgang, an den
  angehängt werden sollte. Fehlermeldungen tragen kein „RuntimeError:“ mehr.
- **Quelle passend zum Scanner.** abzug schickte „ADF Duplex“ auch an Geräte
  ohne Duplex-Einzug (Epson ET-4850: nur Flachbett und Einzug); der Scan
  scheiterte fünfmal mit „setting of option --source failed“. Jetzt fragt
  abzug die Quellen des aktiven Geräts ab (eSCL `ScannerCapabilities`, sonst
  `scanimage -A`; zwischengespeichert, beim Gerätewechsel verworfen). Eine
  nicht angebotene Quelle bricht sofort mit klarer Meldung ab und nennt die
  verfügbaren. In der Oberfläche sind nicht angebotene Quellen gesperrt;
  steht die gespeicherte Einstellung darauf, wechselt sie auf „Einzug“ und
  sagt das. Neuer Endpunkt `GET /api/devices/active/sources`. Bei Backends
  mit eigenen Quellnamen (z. B. epson2: „Automatic Document Feeder“) wird
  deren Name verwendet.
- **Download nur stillgelegter Seiten.** Ergab ein PDF ohne Seiten (bei
  mehreren Dokumenten ein leeres ZIP); jetzt eine klare Meldung.
  Dokumente ohne aktive Seite fallen aus dem ZIP heraus, bleibt nur eines,
  kommt ein einzelnes PDF.
- **Zusammenführen mit gelöschter Seite** endete in HTTP 500; jetzt 404.
- **Ungültige Auflösung beim Scanstart** (z. B. `"abc"` über die API) ergab
  HTTP 500; jetzt 400. Die Meldung nennt die erlaubten Werte richtig
  (150/200/300/600 statt 100/…).

### Intern

- Testgerüst mit pytest und FastAPI-TestClient, GitHub-Action. Die Tests
  laufen ohne Scanner, Archiv, Netz und Ollama.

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
