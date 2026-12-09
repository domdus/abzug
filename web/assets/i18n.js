/* abzug – Übersetzungen.
 *
 * Aufbau: Schlüssel ist immer der deutsche Originaltext. Fehlt eine
 * Übersetzung, bleibt Deutsch stehen – die Oberfläche zeigt also nie einen
 * leeren Platz. Platzhalter ({n}, {name}) werden beim Einsetzen gefüllt.
 */
(function () {
  "use strict";

  const STORAGE_KEY = "abzug-lang";
  const SUPPORTED = ["de", "en", "it", "es", "fr"];

  const S = {};
  const P = {};

  /* ------------------------------------------------------------------ Englisch */
  S.en = {
    // Kopfzeile, Navigation
    "Leere Seite stilllegen": "Disable blank page",
    "Leere Seite wieder verwenden": "Use blank page again",
    "Seite stillgelegt": "Page disabled",
    "Seite wieder aktiv": "Page enabled again",
    "Nicht gespeichert: {msg}": "Not saved: {msg}",
    "Kein Papier im Einzug": "No paper in the feeder",
    "Schnittstelle": "Interface",
    "API-Schlüssel erzeugen": "Create API key",
    "API-Schlüssel erzeugt": "API key created",
    "API-Schlüssel gelöscht": "API key deleted",
    "Kopieren": "Copy",
    "Kopiert": "Copied",
    "Kopieren nicht erlaubt – bitte von Hand markieren": "Copying is blocked – select the key by hand",
    "Nicht erzeugt: {msg}": "Not created: {msg}",
    "Nicht gelöscht: {msg}": "Not deleted: {msg}",
    "Schlüssel hinterlegt": "Key stored",
    "kein Schlüssel": "no key",
    "API-Dokumentation": "API documentation",
    "Technisches Protokoll": "Technical log",
    "Der Schlüssel wird nur dieses eine Mal angezeigt.": "The key is shown only this once.",
    "Andere Programme können scannen, Seiten verwalten und exportieren. Dafür ist ein API-Schlüssel nötig.":
      "Other programs can scan, manage pages and export. An API key is required for that.",

    "Leere Seiten erkennen": "Detect blank pages",
    "Leere Seiten": "Blank pages",
    "Empfindlichkeit": "Sensitivity",
    "Empfohlen: 5 (Standard). Höher = mehr Seiten gelten als leer. Niedriger, wenn echte Seiten fälschlich stillgelegt werden.":
      "Recommended: 5 (default). Higher = more pages count as blank. Lower if real pages are wrongly disabled.",
    "Prüfe Seiten auf leere Blätter …": "Checking pages for blank sheets …",
    "Keine leeren Seiten gefunden": "No blank pages found",
    "{n} leere Seiten stillgelegt": "$1 blank pages disabled",
    "1 leere Seite stillgelegt": "1 blank page disabled",
    "Prüfung fehlgeschlagen: {msg}": "Check failed: $1",
    "Bereit": "Ready",
    "Bereit – Gerät frei": "Ready – device idle",
    "Scan läuft": "Scanning",
    "Scan läuft …": "Scanning …",
    "Scan wird gestartet …": "Starting scan …",
    "Scan fehlgeschlagen": "Scan failed",
    "Gerät blockiert": "Device busy",
    "Verbindung verloren": "Connection lost",
    "Einstellungen": "Settings",
    "Tastenkürzel": "Shortcuts",
    "Menü": "Menu",
    "Menü öffnen": "Open menu",
    "Weitere Werkzeuge": "More tools",
    "Schließen": "Close",
    "Abbrechen": "Cancel",
    "Speichern": "Save",
    "Löschen": "Delete",
    "Hinzufügen": "Add",
    "Zurücksetzen": "Reset",

    // Scanbereich
    "Scannen": "Scan",
    "Anhängen": "Append",
    "Scan starten": "Start scan",
    "Scan-Ziel wählen": "Choose scan target",
    "Neuer Vorgang": "New batch",
    "An offenen Vorgang anhängen": "Append to open batch",
    "Einzug": "Feeder",
    "Flachbett": "Flatbed",
    "Duplex": "Duplex",
    "Auflösung": "Resolution",
    "Farbe": "Colour",
    "Graustufen": "Grayscale",
    "150 dpi · Entwurf": "150 dpi · draft",
    "200 dpi · schnell": "200 dpi · fast",
    "300 dpi · Standard": "300 dpi · standard",
    "600 dpi · fein": "600 dpi · fine",
    "Stapel einlegen, Scannen drücken": "Load the stack, press Scan",
    "Einstellungen für den Scan einblenden": "Show scan settings",
    "Automatischer Einzug, Vorder- und Rückseite": "Automatic feeder, front and back",
    "Automatischer Einzug, nur Vorderseite": "Automatic feeder, front only",
    "Beidseitiger Einzug ist voreingestellt. Zwischen zwei Seiten klickst du auf den Strich, um ein neues Dokument zu beginnen.":
      "Duplex feeding is the default. Click the line between two pages to start a new document.",
    "Erneut versuchen": "Try again",

    // Werkzeugleiste
    "Vorgänge": "Batches",
    "Alle anzeigen": "Show all",
    "Markieren": "Select",
    "Markiermodus": "Selection mode",
    "Markiermodus umschalten": "Toggle selection mode",
    "Alle markieren": "Select all",
    "Keine markieren": "Select none",
    "Alle auswählen": "Select all",
    "Alle Seiten auswählen": "Select all pages",
    "Auswahl aufheben": "Clear selection",
    "Bereich ab der letzten Auswahl": "Range from the last selection",
    "Rückgängig": "Undo",
    "Letzte Änderungen rückgängig machen": "Undo the last changes",
    "Drehen": "Rotate",
    "Auswahl um 90° drehen": "Rotate selection by 90°",
    "Seite drehen": "Rotate page",
    "90° drehen": "Rotate 90°",
    "Auswahl löschen": "Delete selection",
    "Markierte Vorgänge löschen": "Delete selected batches",
    "Sortieren": "Sort",
    "Zusammenfügen": "Merge",
    "Exportieren": "Export",
    "Ausgewählte Seiten ins Archiv exportieren": "Send selected pages to the archive",
    "Exportziele wählen": "Choose export targets",
    "Download": "Download",
    "Ausgewählte Seiten als PDF herunterladen": "Download selected pages as PDF",
    "Vorschaugröße": "Preview size",
    "Größe der Seitenvorschau": "Page preview size",
    "Standardgröße": "Default size",
    "Kleine Vorschau": "Small preview",
    "Große Vorschau": "Large preview",
    "Sehr große Vorschau": "Extra large preview",
    "Eine Seite je Zeile (mobil)": "One page per row (mobile)",
    "Zwei Seiten je Zeile (mobil)": "Two pages per row (mobile)",
    "Drei Seiten je Zeile (mobil)": "Three pages per row (mobile)",
    "Vier Seiten je Zeile (mobil)": "Four pages per row (mobile)",

    // Seiten und Vorgänge
    "Seiten und Dokumente": "Pages and documents",
    "Keine Seiten": "No pages",
    "Keine Seiten im Vorgang": "No pages in this batch",
    "Seite gelöscht": "Page deleted",
    "Seiten sortiert": "Pages sorted",
    "Vorgang gelöscht": "Batch deleted",
    "Vorgänge löschen?": "Delete batches?",
    "Seiten löschen?": "Delete pages?",
    "Seiten sortieren?": "Sort pages?",
    "Scanner entfernen?": "Remove scanner?",
    "Reihenfolge ändern?": "Change the order?",
    "Wirklich löschen?": "Really delete?",
    "Trenner": "Divider",
    "Hier neues Dokument beginnen": "Start a new document here",
    "Trenner entfernen": "Remove divider",
    "Erst Seiten auswählen": "Select pages first",
    "Keine Seiten ausgewählt": "No pages selected",
    "Mindestens zwei Seiten zum Zusammenfügen": "At least two pages are needed to merge",
    "Sortieren braucht eine gerade Anzahl Seiten": "Sorting needs an even number of pages",
    "Die markierten Seiten liegen nicht direkt hintereinander. Sie werden zusammengeschoben; die übrigen Seiten behalten ihre Reihenfolge.":
      "The selected pages are not adjacent. They will be moved together; the other pages keep their order.",
    "Für Stapel mit zwei Durchläufen: erst alle Vorderseiten scannen, Stapel umdrehen, dann alle Rückseiten scannen. Diese Funktion ordnet die Seiten dann abwechselnd: 1 vorne, 1 hinten, 2 vorne, 2 hinten.":
      "For stacks scanned in two passes: scan all front sides first, flip the stack, then scan all back sides. This function then interleaves them: 1 front, 1 back, 2 front, 2 back.",
    "Vorgang ebenfalls löschen – er hätte danach keine Seiten mehr": "Delete the batch too – it would have no pages left",

    // Einstellungen
    "Design": "Theme",
    "Automatisch": "Automatic",
    "Hell": "Light",
    "Dunkel": "Dark",
    "Sprache": "Language",
    "Scanner": "Scanner",
    "Scanner verwalten": "Manage scanners",
    "Scanner bearbeiten": "Edit scanner",
    "Scanner entfernen": "Remove scanner",
    "Name": "Name",
    "Adresse": "Address",
    "Token": "Token",
    "Token löschen": "Delete token",
    "Token hinterlegt – leer lassen zum Behalten": "Token stored – leave empty to keep it",
    "Organisation": "Organisation",
    "Organisations-ID": "Organisation ID",
    "Verbindung testen": "Test connection",
    "Geräte im Netz suchen": "Search the network",
    "Einzeln hinzufügen oder entfernen": "Add or remove individually",
    "Ein Scanner wird über seine eSCL-Adresse angesprochen, meist": "A scanner is addressed by its eSCL address, usually",
    ". Die Adresse steht in der Netzwerkübersicht des Druckers.": ". The address is shown in the printer's network overview.",
    "oder": "or",
    "Kein Gerät gefunden. Adresse von Hand eintragen.": "No device found. Enter the address manually.",
    "Noch kein Scanner hinterlegt.": "No scanner added yet.",
    "Noch kein Scanner eingerichtet": "No scanner configured yet",
    "Suche läuft … das dauert ein paar Sekunden.": "Searching … this takes a few seconds.",
    "Suche fehlgeschlagen: {msg}": "Search failed: {msg}",
    "bereits hinzugefügt": "already added",
    "Keine Änderungen": "No changes",
    "z. B. Drucker Büro": "e.g. office printer",

    // Meldungen
    "Einstellungen gespeichert": "Settings saved",
    "Einstellungen nicht ladbar: {msg}": "Settings could not be loaded: {msg}",
    "Scan fertig – {n} Seiten": "Scan finished – {n} pages",
    "Scan fertig – 1 Seite": "Scan finished – 1 page",
    "Rückgängig gemacht": "Undone",
    "Rückgängig fehlgeschlagen: {msg}": "Undo failed: {msg}",
    "Löschen fehlgeschlagen: {msg}": "Delete failed: {msg}",
    "Drehen fehlgeschlagen: {msg}": "Rotate failed: {msg}",
    "Sortieren fehlgeschlagen: {msg}": "Sorting failed: {msg}",
    "Zusammenfügen fehlgeschlagen: {msg}": "Merge failed: {msg}",
    "Auswahl fehlgeschlagen: {msg}": "Selection failed: {msg}",
    "Aufteilen fehlgeschlagen: {msg}": "Splitting failed: {msg}",
    "Übertragung fehlgeschlagen: {msg}": "Transfer failed: {msg}",
    "Übertragung nach {target} läuft …": "Transferring to {target} …",
    "Speichern fehlgeschlagen: {msg}": "Saving failed: {msg}",
    "Trenner nicht gespeichert: {msg}": "Divider not saved: {msg}",
    "Vorgang nicht ladbar: {msg}": "Batch could not be loaded: {msg}",
    "Name nicht gespeichert: {msg}": "Name not saved: {msg}",
    "Name und Adresse eintragen": "Enter name and address",
    "Token eintragen": "Enter a token",
    "Kein Gerät gewählt": "No device selected",
    "Zuerst einen Scanner auswählen": "Select a scanner first",
    "Kein Archiv eingerichtet": "No archive configured",
    "Kein Archiv eingerichtet – Einstellungen": "No archive configured – settings",
    "Nochmal zurück, um abzug zu verlassen": "Press back again to leave abzug",
    "{n} ausgewählt": "{n} selected",
    "{n} Seiten": "{n} pages",
    "1 Seite": "1 page",
    "{n} S.": "{n} p.",
    "1 S.": "1 p.",
    "Seite {n}": "Page {n}",
    "Seite {n} von {m}": "Page {n} of {m}",
    "Dokument {n}": "Document {n}",
    "{n} Dokumente vorbereitet": "{n} documents prepared",
    "1 Dokument vorbereitet": "1 document prepared",
    "{n} Seiten nach {target} übertragen": "{n} pages transferred to {target}",
    "1 Seite nach {target} übertragen": "1 page transferred to {target}",
    "{n} Seiten zu einem Dokument verbunden": "{n} pages merged into one document",
    "{n} Vorgänge gelöscht": "{n} batches deleted",
    "1 Vorgang gelöscht": "1 batch deleted",
    "{n} Vorgänge und alle zugehörigen Scans werden dauerhaft entfernt.":
      "{n} batches and all their scans will be removed permanently.",
    "{n} Seiten werden aus diesem Vorgang entfernt.": "{n} pages will be removed from this batch.",
    "Bereits exportiert – {time}": "Already exported – {time}",
    "{n} von {m} Seiten exportiert": "{n} of {m} pages exported",
    "vor {n} Min.": "{n} min ago",
    "vor {n} Std.": "{n} h ago",
    "vor {n} Tagen": "{n} days ago",
    "vor 1 Tag": "1 day ago",
    "gerade eben": "just now",
    "Anhängen": "Append",
    "Scanner „{name}“ gespeichert": "Scanner “{name}” saved",
    "Scanner „{name}“ gespeichert": "Scanner “{name}” saved",
    "„{name}“ wird bearbeitet": "Editing “{name}”",
    "„{name}“ wird aus der Liste entfernt. Gescannte Seiten bleiben erhalten.":
      "“{name}” will be removed from the list. Scanned pages are kept.",

    // Tastaturleiste
    "Strg": "Ctrl",
    "Shift": "Shift",
    "Entf": "Del",
    "Esc": "Esc",
    "+ Mausrad: Vorschaugröße": "+ wheel: preview size",
    "+Klick": "+click",
    "+Rad": "+wheel",
    "Vorschaugröße statt Browser-Zoom": "preview size instead of browser zoom",
    "Anhängen / neuer Vorgang": "append / new batch",
    "Scannen neuer Vorgang": "scan new batch",
    "Neuen Vorgang scannen": "Scan a new batch",
    "Am offenen Vorgang anhängen und scannen": "Append to the open batch and scan",
    "Scan-Modus wechseln und scannen": "switch scan mode and scan",
    "alle Seiten": "all pages",

    // Fußzeile / Status
    "Gerät": "Device",
    "Drucker": "Printer",
    "XL": "XL",

    // Servermeldungen
    "Scanner ist nicht erreichbar. Am Gerät einschalten oder Netzwerk prüfen.":
      "The scanner is not reachable. Switch it on or check the network.",
    "Scanner ist wieder erreichbar": "Scanner is reachable again",
    "Scanner antwortet nicht – Aufwachversuch läuft": "Scanner not responding – waking it up",
    "Einzug meldet leer - Scanner wird initialisiert": "Feeder is empty – initialising the scanner",
    "Keine Seite gescannt: Der Einzug war leer. Papier einlegen und erneut scannen.":
      "No page scanned: the feeder was empty. Load paper and scan again.",
    "Der Drucker arbeitet noch oder blockiert": "The printer is still working or blocked",
    "Es läuft bereits ein Scanvorgang": "A scan is already running",
    "Scanner bereit": "Scanner ready",
    "Sitzung nicht gefunden": "Batch not found",
    "Vorgang nicht gefunden": "Batch not found",
    "Seite nicht gefunden": "Page not found",
    "Dokument nicht gefunden": "Document not found",
    "Keine gültigen Seiten": "No valid pages",
    "Keine gültigen Seiten ausgewählt": "No valid pages selected",
    "Keine Vorgänge ausgewählt": "No batches selected",
    "Keine Dokumente angegeben": "No documents given",
    "Konfiguration unvollständig": "Configuration incomplete",
    "Ziel nicht konfiguriert": "Target not configured",
    "Ein laufender Scan kann nicht gelöscht werden": "A running scan cannot be deleted",
    "Name darf nicht leer sein": "Name must not be empty",
    "Name und Adresse sind erforderlich": "Name and address are required",
    "Scanner ist nicht erreichbar": "Scanner is not reachable",
    "Gerät nicht gefunden": "Device not found",
    "Datei fehlt": "File missing",
    "Nicht gefunden": "Not found",
    "Änderung nicht mehr vorhanden": "Change is no longer available",
    "Unbekannte Quelle": "Unknown source",
    "Unbekanntes Ziel": "Unknown target",
    "Auflösung muss 100/200/300/600 sein": "Resolution must be 100/200/300/600",
    "HTTP 404 – Adresse oder Organisation falsch": "HTTP 404 – address or organisation is wrong",
    "Token wird abgelehnt": "token is rejected",
    "Antwort ohne Task-ID": "Response without task ID",
    "Antwort ohne Dokument-ID": "Response without document ID",
  };

  /* ------------------------------------------------------------------ Italienisch */
  S.it = {
    "Leere Seite stilllegen": "Disattiva la pagina vuota",
    "Leere Seite wieder verwenden": "Riattiva la pagina vuota",
    "Seite stillgelegt": "Pagina disattivata",
    "Seite wieder aktiv": "Pagina di nuovo attiva",
    "Nicht gespeichert: {msg}": "Non salvato: {msg}",
    "Kein Papier im Einzug": "Nessuna carta nell'alimentatore",
    "Schnittstelle": "Interfaccia",
    "API-Schlüssel erzeugen": "Crea chiave API",
    "API-Schlüssel erzeugt": "Chiave API creata",
    "API-Schlüssel gelöscht": "Chiave API eliminata",
    "Kopieren": "Copia",
    "Kopiert": "Copiato",
    "Kopieren nicht erlaubt – bitte von Hand markieren": "Copia bloccata – seleziona la chiave a mano",
    "Nicht erzeugt: {msg}": "Non creata: {msg}",
    "Nicht gelöscht: {msg}": "Non eliminata: {msg}",
    "Schlüssel hinterlegt": "Chiave salvata",
    "kein Schlüssel": "nessuna chiave",
    "API-Dokumentation": "Documentazione API",
    "Technisches Protokoll": "Registro tecnico",
    "Der Schlüssel wird nur dieses eine Mal angezeigt.": "La chiave viene mostrata solo questa volta.",
    "Andere Programme können scannen, Seiten verwalten und exportieren. Dafür ist ein API-Schlüssel nötig.":
      "Altri programmi possono scansionare, gestire pagine ed esportare. Serve una chiave API.",

    "Leere Seiten erkennen": "Rileva pagine vuote",
    "Leere Seiten": "Pagine vuote",
    "Empfindlichkeit": "Sensibilità",
    "Empfohlen: 5 (Standard). Höher = mehr Seiten gelten als leer. Niedriger, wenn echte Seiten fälschlich stillgelegt werden.":
      "Consigliato: 5 (predefinito). Più alto = più pagine risultano vuote. Più basso se pagine vere vengono disattivate per errore.",
    "Prüfe Seiten auf leere Blätter …": "Controllo delle pagine vuote …",
    "Keine leeren Seiten gefunden": "Nessuna pagina vuota trovata",
    "{n} leere Seiten stillgelegt": "$1 pagine vuote disattivate",
    "1 leere Seite stillgelegt": "1 pagina vuota disattivata",
    "Prüfung fehlgeschlagen: {msg}": "Controllo non riuscito: $1",
    "Bereit": "Pronto",
    "Bereit – Gerät frei": "Pronto – dispositivo libero",
    "Scan läuft": "Scansione in corso",
    "Scan läuft …": "Scansione in corso …",
    "Scan wird gestartet …": "Avvio della scansione …",
    "Scan fehlgeschlagen": "Scansione non riuscita",
    "Gerät blockiert": "Dispositivo occupato",
    "Verbindung verloren": "Connessione persa",
    "Einstellungen": "Impostazioni",
    "Tastenkürzel": "Scorciatoie",
    "Menü": "Menu",
    "Menü öffnen": "Apri il menu",
    "Weitere Werkzeuge": "Altri strumenti",
    "Schließen": "Chiudi",
    "Abbrechen": "Annulla",
    "Speichern": "Salva",
    "Löschen": "Elimina",
    "Hinzufügen": "Aggiungi",
    "Scannen": "Scansiona",
    "Anhängen": "Aggiungi al lotto",
    "Scan starten": "Avvia scansione",
    "Scan-Ziel wählen": "Scegli la destinazione",
    "Neuer Vorgang": "Nuovo lotto",
    "An offenen Vorgang anhängen": "Aggiungi a un lotto aperto",
    "Einzug": "Alimentatore",
    "Flachbett": "Piano fisso",
    "Duplex": "Fronte-retro",
    "Auflösung": "Risoluzione",
    "Farbe": "Colore",
    "Graustufen": "Scala di grigi",
    "150 dpi · Entwurf": "150 dpi · bozza",
    "200 dpi · schnell": "200 dpi · veloce",
    "300 dpi · Standard": "300 dpi · standard",
    "600 dpi · fein": "600 dpi · fine",
    "Stapel einlegen, Scannen drücken": "Carica il fascio e premi Scansiona",
    "Einstellungen für den Scan einblenden": "Mostra le impostazioni di scansione",
    "Automatischer Einzug, Vorder- und Rückseite": "Alimentatore automatico, fronte e retro",
    "Automatischer Einzug, nur Vorderseite": "Alimentatore automatico, solo fronte",
    "Beidseitiger Einzug ist voreingestellt. Zwischen zwei Seiten klickst du auf den Strich, um ein neues Dokument zu beginnen.":
      "Il fronte-retro è preimpostato. Clicca la linea tra due pagine per iniziare un nuovo documento.",
    "Erneut versuchen": "Riprova",
    "Vorgänge": "Lotti",
    "Alle anzeigen": "Mostra tutto",
    "Markieren": "Seleziona",
    "Markiermodus": "Modalità selezione",
    "Markiermodus umschalten": "Attiva/disattiva la selezione",
    "Alle markieren": "Seleziona tutto",
    "Keine markieren": "Deseleziona tutto",
    "Alle auswählen": "Seleziona tutto",
    "Alle Seiten auswählen": "Seleziona tutte le pagine",
    "Auswahl aufheben": "Annulla selezione",
    "Bereich ab der letzten Auswahl": "Intervallo dall'ultima selezione",
    "Rückgängig": "Annulla",
    "Letzte Änderungen rückgängig machen": "Annulla le ultime modifiche",
    "Drehen": "Ruota",
    "Auswahl um 90° drehen": "Ruota la selezione di 90°",
    "Seite drehen": "Ruota la pagina",
    "90° drehen": "Ruota di 90°",
    "Auswahl löschen": "Elimina la selezione",
    "Markierte Vorgänge löschen": "Elimina i lotti selezionati",
    "Sortieren": "Ordina",
    "Zusammenfügen": "Unisci",
    "Exportieren": "Esporta",
    "Ausgewählte Seiten ins Archiv exportieren": "Invia le pagine selezionate all'archivio",
    "Exportziele wählen": "Scegli le destinazioni",
    "Download": "Scarica",
    "Ausgewählte Seiten als PDF herunterladen": "Scarica le pagine selezionate in PDF",
    "Vorschaugröße": "Dimensione anteprima",
    "Größe der Seitenvorschau": "Dimensione dell'anteprima",
    "Standardgröße": "Dimensione predefinita",
    "Kleine Vorschau": "Anteprima piccola",
    "Große Vorschau": "Anteprima grande",
    "Sehr große Vorschau": "Anteprima molto grande",
    "Eine Seite je Zeile (mobil)": "Una pagina per riga (mobile)",
    "Zwei Seiten je Zeile (mobil)": "Due pagine per riga (mobile)",
    "Drei Seiten je Zeile (mobil)": "Tre pagine per riga (mobile)",
    "Vier Seiten je Zeile (mobil)": "Quattro pagine per riga (mobile)",
    "Seiten und Dokumente": "Pagine e documenti",
    "Keine Seiten": "Nessuna pagina",
    "Keine Seiten im Vorgang": "Nessuna pagina nel lotto",
    "Seite gelöscht": "Pagina eliminata",
    "Seiten sortiert": "Pagine ordinate",
    "Vorgang gelöscht": "Lotto eliminato",
    "Vorgänge löschen?": "Eliminare i lotti?",
    "Seiten löschen?": "Eliminare le pagine?",
    "Seiten sortieren?": "Ordinare le pagine?",
    "Scanner entfernen?": "Rimuovere lo scanner?",
    "Reihenfolge ändern?": "Cambiare l'ordine?",
    "Wirklich löschen?": "Eliminare davvero?",
    "Trenner": "Separatore",
    "Hier neues Dokument beginnen": "Inizia qui un nuovo documento",
    "Trenner entfernen": "Rimuovi il separatore",
    "Erst Seiten auswählen": "Seleziona prima le pagine",
    "Keine Seiten ausgewählt": "Nessuna pagina selezionata",
    "Mindestens zwei Seiten zum Zusammenfügen": "Servono almeno due pagine per unire",
    "Sortieren braucht eine gerade Anzahl Seiten": "L'ordinamento richiede un numero pari di pagine",
    "Die markierten Seiten liegen nicht direkt hintereinander. Sie werden zusammengeschoben; die übrigen Seiten behalten ihre Reihenfolge.":
      "Le pagine selezionate non sono consecutive. Verranno accorpate; le altre mantengono l'ordine.",
    "Für Stapel mit zwei Durchläufen: erst alle Vorderseiten scannen, Stapel umdrehen, dann alle Rückseiten scannen. Diese Funktion ordnet die Seiten dann abwechselnd: 1 vorne, 1 hinten, 2 vorne, 2 hinten.":
      "Per fasci scansionati in due passaggi: prima tutti i fronti, gira il fascio, poi tutti i retri. Questa funzione li alterna: 1 fronte, 1 retro, 2 fronte, 2 retro.",
    "Vorgang ebenfalls löschen – er hätte danach keine Seiten mehr": "Elimina anche il lotto – non avrebbe più pagine",
    "Design": "Tema",
    "Automatisch": "Automatico",
    "Hell": "Chiaro",
    "Dunkel": "Scuro",
    "Sprache": "Lingua",
    "Scanner": "Scanner",
    "Scanner verwalten": "Gestisci scanner",
    "Scanner bearbeiten": "Modifica scanner",
    "Scanner entfernen": "Rimuovi scanner",
    "Name": "Nome",
    "Adresse": "Indirizzo",
    "Token": "Token",
    "Token löschen": "Elimina token",
    "Token hinterlegt – leer lassen zum Behalten": "Token salvato – lascia vuoto per mantenerlo",
    "Organisation": "Organizzazione",
    "Organisations-ID": "ID organizzazione",
    "Verbindung testen": "Prova la connessione",
    "Geräte im Netz suchen": "Cerca nella rete",
    "Einzeln hinzufügen oder entfernen": "Aggiungi o rimuovi singolarmente",
    "Ein Scanner wird über seine eSCL-Adresse angesprochen, meist": "Lo scanner si raggiunge tramite il suo indirizzo eSCL, di solito",
    ". Die Adresse steht in der Netzwerkübersicht des Druckers.": ". L'indirizzo si trova nella panoramica di rete della stampante.",
    "oder": "oppure",
    "Kein Gerät gefunden. Adresse von Hand eintragen.": "Nessun dispositivo trovato. Inserisci l'indirizzo manualmente.",
    "Noch kein Scanner hinterlegt.": "Nessuno scanner configurato.",
    "Noch kein Scanner eingerichtet": "Nessuno scanner configurato",
    "Suche läuft … das dauert ein paar Sekunden.": "Ricerca in corso … richiede qualche secondo.",
    "Suche fehlgeschlagen: {msg}": "Ricerca non riuscita: {msg}",
    "bereits hinzugefügt": "già aggiunto",
    "Keine Änderungen": "Nessuna modifica",
    "z. B. Drucker Büro": "es. stampante ufficio",
    "Einstellungen gespeichert": "Impostazioni salvate",
    "Einstellungen nicht ladbar: {msg}": "Impostazioni non caricabili: {msg}",
    "Scan fertig – {n} Seiten": "Scansione completata – {n} pagine",
    "Scan fertig – 1 Seite": "Scansione completata – 1 pagina",
    "Rückgängig gemacht": "Annullato",
    "Rückgängig fehlgeschlagen: {msg}": "Annullamento non riuscito: {msg}",
    "Löschen fehlgeschlagen: {msg}": "Eliminazione non riuscita: {msg}",
    "Drehen fehlgeschlagen: {msg}": "Rotazione non riuscita: {msg}",
    "Sortieren fehlgeschlagen: {msg}": "Ordinamento non riuscito: {msg}",
    "Zusammenfügen fehlgeschlagen: {msg}": "Unione non riuscita: {msg}",
    "Auswahl fehlgeschlagen: {msg}": "Selezione non riuscita: {msg}",
    "Aufteilen fehlgeschlagen: {msg}": "Divisione non riuscita: {msg}",
    "Übertragung fehlgeschlagen: {msg}": "Trasferimento non riuscito: {msg}",
    "Übertragung nach {target} läuft …": "Trasferimento verso {target} …",
    "Speichern fehlgeschlagen: {msg}": "Salvataggio non riuscito: {msg}",
    "Trenner nicht gespeichert: {msg}": "Separatore non salvato: {msg}",
    "Vorgang nicht ladbar: {msg}": "Lotto non caricabile: {msg}",
    "Name nicht gespeichert: {msg}": "Nome non salvato: {msg}",
    "Name und Adresse eintragen": "Inserisci nome e indirizzo",
    "Token eintragen": "Inserisci il token",
    "Kein Gerät gewählt": "Nessun dispositivo scelto",
    "Zuerst einen Scanner auswählen": "Scegli prima uno scanner",
    "Kein Archiv eingerichtet": "Nessun archivio configurato",
    "Kein Archiv eingerichtet – Einstellungen": "Nessun archivio configurato – impostazioni",
    "Nochmal zurück, um abzug zu verlassen": "Premi di nuovo indietro per uscire da abzug",
    "{n} ausgewählt": "{n} selezionati",
    "{n} Seiten": "{n} pagine",
    "1 Seite": "1 pagina",
    "{n} S.": "{n} p.",
    "1 S.": "1 p.",
    "Seite {n}": "Pagina {n}",
    "Seite {n} von {m}": "Pagina {n} di {m}",
    "Dokument {n}": "Documento {n}",
    "{n} Dokumente vorbereitet": "{n} documenti preparati",
    "1 Dokument vorbereitet": "1 documento preparato",
    "{n} Seiten nach {target} übertragen": "{n} pagine inviate a {target}",
    "1 Seite nach {target} übertragen": "1 pagina inviata a {target}",
    "{n} Seiten zu einem Dokument verbunden": "{n} pagine unite in un documento",
    "{n} Vorgänge gelöscht": "{n} lotti eliminati",
    "1 Vorgang gelöscht": "1 lotto eliminato",
    "{n} Vorgänge und alle zugehörigen Scans werden dauerhaft entfernt.":
      "{n} lotti e tutte le scansioni verranno rimossi definitivamente.",
    "{n} Seiten werden aus diesem Vorgang entfernt.": "{n} pagine verranno rimosse da questo lotto.",
    "Bereits exportiert – {time}": "Già esportato – {time}",
    "{n} von {m} Seiten exportiert": "{n} di {m} pagine esportate",
    "vor {n} Min.": "{n} min fa",
    "vor {n} Std.": "{n} h fa",
    "vor {n} Tagen": "{n} giorni fa",
    "vor 1 Tag": "1 giorno fa",
    "gerade eben": "adesso",
    "Scanner „{name}“ gespeichert": "Scanner “{name}” salvato",
    "„{name}“ wird bearbeitet": "Modifica di “{name}”",
    "„{name}“ wird aus der Liste entfernt. Gescannte Seiten bleiben erhalten.":
      "“{name}” verrà rimosso dall'elenco. Le pagine scansionate restano.",
    "Strg": "Ctrl",
    "Shift": "Maiusc",
    "Entf": "Canc",
    "Esc": "Esc",
    "+ Mausrad: Vorschaugröße": "+ rotellina: dimensione anteprima",
    "+Klick": "+clic",
    "+Rad": "+rotellina",
    "Vorschaugröße statt Browser-Zoom": "dimensione anteprima invece dello zoom",
    "Anhängen / neuer Vorgang": "aggiungi / nuovo lotto",
    "Scannen neuer Vorgang": "scansiona nuovo lotto",
    "Neuen Vorgang scannen": "Scansiona un nuovo lotto",
    "Am offenen Vorgang anhängen und scannen": "Aggiungi al lotto aperto e scansiona",
    "Scan-Modus wechseln und scannen": "cambia modalità e scansiona",
    "alle Seiten": "tutte le pagine",
    "Gerät": "Dispositivo",
    "Drucker": "Stampante",
    "Scanner ist nicht erreichbar. Am Gerät einschalten oder Netzwerk prüfen.":
      "Lo scanner non è raggiungibile. Accendilo o controlla la rete.",
    "Scanner ist wieder erreichbar": "Lo scanner è di nuovo raggiungibile",
    "Scanner antwortet nicht – Aufwachversuch läuft": "Lo scanner non risponde – tentativo di risveglio",
    "Einzug meldet leer - Scanner wird initialisiert": "Alimentatore vuoto – inizializzazione dello scanner",
    "Keine Seite gescannt: Der Einzug war leer. Papier einlegen und erneut scannen.":
      "Nessuna pagina scansionata: l'alimentatore era vuoto. Inserisci la carta e riprova.",
    "Der Drucker arbeitet noch oder blockiert": "La stampante sta lavorando o è bloccata",
    "Es läuft bereits ein Scanvorgang": "È già in corso una scansione",
    "Scanner bereit": "Scanner pronto",
    "Sitzung nicht gefunden": "Lotto non trovato",
    "Vorgang nicht gefunden": "Lotto non trovato",
    "Seite nicht gefunden": "Pagina non trovata",
    "Dokument nicht gefunden": "Documento non trovato",
    "Keine gültigen Seiten": "Nessuna pagina valida",
    "Keine gültigen Seiten ausgewählt": "Nessuna pagina valida selezionata",
    "Keine Vorgänge ausgewählt": "Nessun lotto selezionato",
    "Keine Dokumente angegeben": "Nessun documento indicato",
    "Konfiguration unvollständig": "Configurazione incompleta",
    "Ziel nicht konfiguriert": "Destinazione non configurata",
    "Ein laufender Scan kann nicht gelöscht werden": "Una scansione in corso non può essere eliminata",
    "Name darf nicht leer sein": "Il nome non può essere vuoto",
    "Name und Adresse sind erforderlich": "Nome e indirizzo sono obbligatori",
    "Scanner ist nicht erreichbar": "Lo scanner non è raggiungibile",
    "Gerät nicht gefunden": "Dispositivo non trovato",
    "Datei fehlt": "File mancante",
    "Nicht gefunden": "Non trovato",
    "Änderung nicht mehr vorhanden": "La modifica non è più disponibile",
    "Unbekannte Quelle": "Sorgente sconosciuta",
    "Unbekanntes Ziel": "Destinazione sconosciuta",
    "Auflösung muss 100/200/300/600 sein": "La risoluzione deve essere 100/200/300/600",
    "HTTP 404 – Adresse oder Organisation falsch": "HTTP 404 – indirizzo o organizzazione errati",
    "Token wird abgelehnt": "il token è stato rifiutato",
    "Antwort ohne Task-ID": "Risposta senza ID attività",
    "Antwort ohne Dokument-ID": "Risposta senza ID documento",
  };

  /* ------------------------------------------------------------------ Spanisch */
  S.es = {
    "Leere Seite stilllegen": "Desactivar la página vacía",
    "Leere Seite wieder verwenden": "Volver a usar la página vacía",
    "Seite stillgelegt": "Página desactivada",
    "Seite wieder aktiv": "Página activa de nuevo",
    "Nicht gespeichert: {msg}": "No guardado: {msg}",
    "Kein Papier im Einzug": "No hay papel en el alimentador",
    "Schnittstelle": "Interfaz",
    "API-Schlüssel erzeugen": "Crear clave de API",
    "API-Schlüssel erzeugt": "Clave de API creada",
    "API-Schlüssel gelöscht": "Clave de API eliminada",
    "Kopieren": "Copiar",
    "Kopiert": "Copiado",
    "Kopieren nicht erlaubt – bitte von Hand markieren": "Copia bloqueada – selecciona la clave a mano",
    "Nicht erzeugt: {msg}": "No creada: {msg}",
    "Nicht gelöscht: {msg}": "No eliminada: {msg}",
    "Schlüssel hinterlegt": "Clave guardada",
    "kein Schlüssel": "sin clave",
    "API-Dokumentation": "Documentación de la API",
    "Technisches Protokoll": "Registro técnico",
    "Der Schlüssel wird nur dieses eine Mal angezeigt.": "La clave se muestra solo esta vez.",
    "Andere Programme können scannen, Seiten verwalten und exportieren. Dafür ist ein API-Schlüssel nötig.":
      "Otros programas pueden escanear, gestionar páginas y exportar. Hace falta una clave de API.",

    "Leere Seiten erkennen": "Detectar páginas vacías",
    "Leere Seiten": "Páginas vacías",
    "Empfindlichkeit": "Sensibilidad",
    "Empfohlen: 5 (Standard). Höher = mehr Seiten gelten als leer. Niedriger, wenn echte Seiten fälschlich stillgelegt werden.":
      "Recomendado: 5 (estándar). Más alto = más páginas cuentan como vacías. Más bajo si se desactivan páginas reales por error.",
    "Prüfe Seiten auf leere Blätter …": "Comprobando páginas vacías …",
    "Keine leeren Seiten gefunden": "No se encontraron páginas vacías",
    "{n} leere Seiten stillgelegt": "$1 páginas vacías desactivadas",
    "1 leere Seite stillgelegt": "1 página vacía desactivada",
    "Prüfung fehlgeschlagen: {msg}": "Comprobación fallida: $1",
    "Bereit": "Listo",
    "Bereit – Gerät frei": "Listo – dispositivo libre",
    "Scan läuft": "Escaneando",
    "Scan läuft …": "Escaneando …",
    "Scan wird gestartet …": "Iniciando el escaneo …",
    "Scan fehlgeschlagen": "Escaneo fallido",
    "Gerät blockiert": "Dispositivo ocupado",
    "Verbindung verloren": "Conexión perdida",
    "Einstellungen": "Ajustes",
    "Tastenkürzel": "Atajos",
    "Menü": "Menú",
    "Menü öffnen": "Abrir el menú",
    "Weitere Werkzeuge": "Más herramientas",
    "Schließen": "Cerrar",
    "Abbrechen": "Cancelar",
    "Speichern": "Guardar",
    "Löschen": "Eliminar",
    "Hinzufügen": "Añadir",
    "Scannen": "Escanear",
    "Anhängen": "Añadir al lote",
    "Scan starten": "Iniciar escaneo",
    "Scan-Ziel wählen": "Elegir destino",
    "Neuer Vorgang": "Lote nuevo",
    "An offenen Vorgang anhängen": "Añadir a un lote abierto",
    "Einzug": "Alimentador",
    "Flachbett": "Cristal",
    "Duplex": "Dúplex",
    "Auflösung": "Resolución",
    "Farbe": "Color",
    "Graustufen": "Escala de grises",
    "150 dpi · Entwurf": "150 dpi · borrador",
    "200 dpi · schnell": "200 dpi · rápido",
    "300 dpi · Standard": "300 dpi · estándar",
    "600 dpi · fein": "600 dpi · fino",
    "Stapel einlegen, Scannen drücken": "Coloca el taco y pulsa Escanear",
    "Einstellungen für den Scan einblenden": "Mostrar ajustes de escaneo",
    "Automatischer Einzug, Vorder- und Rückseite": "Alimentador automático, anverso y reverso",
    "Automatischer Einzug, nur Vorderseite": "Alimentador automático, solo anverso",
    "Beidseitiger Einzug ist voreingestellt. Zwischen zwei Seiten klickst du auf den Strich, um ein neues Dokument zu beginnen.":
      "El dúplex está preseleccionado. Haz clic en la línea entre dos páginas para empezar un documento nuevo.",
    "Erneut versuchen": "Reintentar",
    "Vorgänge": "Lotes",
    "Alle anzeigen": "Mostrar todo",
    "Markieren": "Seleccionar",
    "Markiermodus": "Modo selección",
    "Markiermodus umschalten": "Activar la selección",
    "Alle markieren": "Seleccionar todo",
    "Keine markieren": "No seleccionar nada",
    "Alle auswählen": "Seleccionar todo",
    "Alle Seiten auswählen": "Seleccionar todas las páginas",
    "Auswahl aufheben": "Anular selección",
    "Bereich ab der letzten Auswahl": "Rango desde la última selección",
    "Rückgängig": "Deshacer",
    "Letzte Änderungen rückgängig machen": "Deshacer los últimos cambios",
    "Drehen": "Girar",
    "Auswahl um 90° drehen": "Girar la selección 90°",
    "Seite drehen": "Girar la página",
    "90° drehen": "Girar 90°",
    "Auswahl löschen": "Eliminar la selección",
    "Markierte Vorgänge löschen": "Eliminar los lotes marcados",
    "Sortieren": "Ordenar",
    "Zusammenfügen": "Unir",
    "Exportieren": "Exportar",
    "Ausgewählte Seiten ins Archiv exportieren": "Enviar las páginas al archivo",
    "Exportziele wählen": "Elegir destinos",
    "Download": "Descargar",
    "Ausgewählte Seiten als PDF herunterladen": "Descargar las páginas en PDF",
    "Vorschaugröße": "Tamaño de vista previa",
    "Größe der Seitenvorschau": "Tamaño de la vista previa",
    "Standardgröße": "Tamaño estándar",
    "Kleine Vorschau": "Vista previa pequeña",
    "Große Vorschau": "Vista previa grande",
    "Sehr große Vorschau": "Vista previa muy grande",
    "Eine Seite je Zeile (mobil)": "Una página por fila (móvil)",
    "Zwei Seiten je Zeile (mobil)": "Dos páginas por fila (móvil)",
    "Drei Seiten je Zeile (mobil)": "Tres páginas por fila (móvil)",
    "Vier Seiten je Zeile (mobil)": "Cuatro páginas por fila (móvil)",
    "Seiten und Dokumente": "Páginas y documentos",
    "Keine Seiten": "Sin páginas",
    "Keine Seiten im Vorgang": "El lote no tiene páginas",
    "Seite gelöscht": "Página eliminada",
    "Seiten sortiert": "Páginas ordenadas",
    "Vorgang gelöscht": "Lote eliminado",
    "Vorgänge löschen?": "¿Eliminar los lotes?",
    "Seiten löschen?": "¿Eliminar las páginas?",
    "Seiten sortieren?": "¿Ordenar las páginas?",
    "Scanner entfernen?": "¿Quitar el escáner?",
    "Reihenfolge ändern?": "¿Cambiar el orden?",
    "Wirklich löschen?": "¿Eliminar de verdad?",
    "Trenner": "Separador",
    "Hier neues Dokument beginnen": "Empezar aquí un documento nuevo",
    "Trenner entfernen": "Quitar el separador",
    "Erst Seiten auswählen": "Selecciona páginas primero",
    "Keine Seiten ausgewählt": "Ninguna página seleccionada",
    "Mindestens zwei Seiten zum Zusammenfügen": "Hacen falta al menos dos páginas para unir",
    "Sortieren braucht eine gerade Anzahl Seiten": "Ordenar necesita un número par de páginas",
    "Die markierten Seiten liegen nicht direkt hintereinander. Sie werden zusammengeschoben; die übrigen Seiten behalten ihre Reihenfolge.":
      "Las páginas marcadas no están seguidas. Se agruparán; el resto mantiene su orden.",
    "Für Stapel mit zwei Durchläufen: erst alle Vorderseiten scannen, Stapel umdrehen, dann alle Rückseiten scannen. Diese Funktion ordnet die Seiten dann abwechselnd: 1 vorne, 1 hinten, 2 vorne, 2 hinten.":
      "Para tacos escaneados en dos pasadas: primero todos los anversos, gira el taco, luego todos los reversos. Esta función los alterna: 1 anverso, 1 reverso, 2 anverso, 2 reverso.",
    "Vorgang ebenfalls löschen – er hätte danach keine Seiten mehr": "Eliminar también el lote: se quedaría sin páginas",
    "Design": "Tema",
    "Automatisch": "Automático",
    "Hell": "Claro",
    "Dunkel": "Oscuro",
    "Sprache": "Idioma",
    "Scanner": "Escáner",
    "Scanner verwalten": "Gestionar escáneres",
    "Scanner bearbeiten": "Editar escáner",
    "Scanner entfernen": "Quitar escáner",
    "Name": "Nombre",
    "Adresse": "Dirección",
    "Token": "Token",
    "Token löschen": "Eliminar el token",
    "Token hinterlegt – leer lassen zum Behalten": "Token guardado – deja vacío para conservarlo",
    "Organisation": "Organización",
    "Organisations-ID": "ID de organización",
    "Verbindung testen": "Probar conexión",
    "Geräte im Netz suchen": "Buscar en la red",
    "Einzeln hinzufügen oder entfernen": "Añadir o quitar de uno en uno",
    "Ein Scanner wird über seine eSCL-Adresse angesprochen, meist": "El escáner se usa por su dirección eSCL, normalmente",
    ". Die Adresse steht in der Netzwerkübersicht des Druckers.": ". La dirección aparece en la vista de red de la impresora.",
    "oder": "o",
    "Kein Gerät gefunden. Adresse von Hand eintragen.": "No se encontró ningún dispositivo. Escribe la dirección a mano.",
    "Noch kein Scanner hinterlegt.": "Todavía no hay ningún escáner.",
    "Noch kein Scanner eingerichtet": "Ningún escáner configurado",
    "Suche läuft … das dauert ein paar Sekunden.": "Buscando … tarda unos segundos.",
    "Suche fehlgeschlagen: {msg}": "Búsqueda fallida: {msg}",
    "bereits hinzugefügt": "ya añadido",
    "Keine Änderungen": "Sin cambios",
    "z. B. Drucker Büro": "p. ej. impresora oficina",
    "Einstellungen gespeichert": "Ajustes guardados",
    "Einstellungen nicht ladbar: {msg}": "No se pudieron cargar los ajustes: {msg}",
    "Scan fertig – {n} Seiten": "Escaneo terminado – {n} páginas",
    "Scan fertig – 1 Seite": "Escaneo terminado – 1 página",
    "Rückgängig gemacht": "Deshecho",
    "Rückgängig fehlgeschlagen: {msg}": "No se pudo deshacer: {msg}",
    "Löschen fehlgeschlagen: {msg}": "No se pudo eliminar: {msg}",
    "Drehen fehlgeschlagen: {msg}": "No se pudo girar: {msg}",
    "Sortieren fehlgeschlagen: {msg}": "No se pudo ordenar: {msg}",
    "Zusammenfügen fehlgeschlagen: {msg}": "No se pudo unir: {msg}",
    "Auswahl fehlgeschlagen: {msg}": "Selección fallida: {msg}",
    "Aufteilen fehlgeschlagen: {msg}": "No se pudo dividir: {msg}",
    "Übertragung fehlgeschlagen: {msg}": "Transferencia fallida: {msg}",
    "Übertragung nach {target} läuft …": "Transfiriendo a {target} …",
    "Speichern fehlgeschlagen: {msg}": "No se pudo guardar: {msg}",
    "Trenner nicht gespeichert: {msg}": "Separador no guardado: {msg}",
    "Vorgang nicht ladbar: {msg}": "No se pudo cargar el lote: {msg}",
    "Name nicht gespeichert: {msg}": "Nombre no guardado: {msg}",
    "Name und Adresse eintragen": "Escribe nombre y dirección",
    "Token eintragen": "Escribe el token",
    "Kein Gerät gewählt": "Ningún dispositivo elegido",
    "Zuerst einen Scanner auswählen": "Elige primero un escáner",
    "Kein Archiv eingerichtet": "Ningún archivo configurado",
    "Kein Archiv eingerichtet – Einstellungen": "Ningún archivo configurado – ajustes",
    "Nochmal zurück, um abzug zu verlassen": "Pulsa atrás otra vez para salir de abzug",
    "{n} ausgewählt": "{n} seleccionados",
    "{n} Seiten": "{n} páginas",
    "1 Seite": "1 página",
    "{n} S.": "{n} pág.",
    "1 S.": "1 pág.",
    "Seite {n}": "Página {n}",
    "Seite {n} von {m}": "Página {n} de {m}",
    "Dokument {n}": "Documento {n}",
    "{n} Dokumente vorbereitet": "{n} documentos preparados",
    "1 Dokument vorbereitet": "1 documento preparado",
    "{n} Seiten nach {target} übertragen": "{n} páginas enviadas a {target}",
    "1 Seite nach {target} übertragen": "1 página enviada a {target}",
    "{n} Seiten zu einem Dokument verbunden": "{n} páginas unidas en un documento",
    "{n} Vorgänge gelöscht": "{n} lotes eliminados",
    "1 Vorgang gelöscht": "1 lote eliminado",
    "{n} Vorgänge und alle zugehörigen Scans werden dauerhaft entfernt.":
      "{n} lotes y todos sus escaneos se eliminarán definitivamente.",
    "{n} Seiten werden aus diesem Vorgang entfernt.": "{n} páginas se quitarán de este lote.",
    "Bereits exportiert – {time}": "Ya exportado – {time}",
    "{n} von {m} Seiten exportiert": "{n} de {m} páginas exportadas",
    "vor {n} Min.": "hace {n} min",
    "vor {n} Std.": "hace {n} h",
    "vor {n} Tagen": "hace {n} días",
    "vor 1 Tag": "hace 1 día",
    "gerade eben": "ahora mismo",
    "Scanner „{name}“ gespeichert": "Escáner “{name}” guardado",
    "„{name}“ wird bearbeitet": "Editando “{name}”",
    "„{name}“ wird aus der Liste entfernt. Gescannte Seiten bleiben erhalten.":
      "“{name}” se quitará de la lista. Las páginas escaneadas se conservan.",
    "Strg": "Ctrl",
    "Shift": "Mayús",
    "Entf": "Supr",
    "Esc": "Esc",
    "+ Mausrad: Vorschaugröße": "+ rueda: tamaño de vista previa",
    "+Klick": "+clic",
    "+Rad": "+rueda",
    "Vorschaugröße statt Browser-Zoom": "tamaño de vista previa en vez de zoom",
    "Anhängen / neuer Vorgang": "añadir / lote nuevo",
    "Scannen neuer Vorgang": "escanear lote nuevo",
    "Neuen Vorgang scannen": "Escanear un lote nuevo",
    "Am offenen Vorgang anhängen und scannen": "Añadir al lote abierto y escanear",
    "Scan-Modus wechseln und scannen": "cambiar el modo y escanear",
    "alle Seiten": "todas las páginas",
    "Gerät": "Dispositivo",
    "Drucker": "Impresora",
    "Scanner ist nicht erreichbar. Am Gerät einschalten oder Netzwerk prüfen.":
      "El escáner no está disponible. Enciéndelo o revisa la red.",
    "Scanner ist wieder erreichbar": "El escáner vuelve a estar disponible",
    "Scanner antwortet nicht – Aufwachversuch läuft": "El escáner no responde – intentando despertarlo",
    "Einzug meldet leer - Scanner wird initialisiert": "Alimentador vacío – inicializando el escáner",
    "Keine Seite gescannt: Der Einzug war leer. Papier einlegen und erneut scannen.":
      "Ninguna página escaneada: el alimentador estaba vacío. Coloca papel y vuelve a escanear.",
    "Der Drucker arbeitet noch oder blockiert": "La impresora sigue trabajando o está bloqueada",
    "Es läuft bereits ein Scanvorgang": "Ya hay un escaneo en curso",
    "Scanner bereit": "Escáner listo",
    "Sitzung nicht gefunden": "Lote no encontrado",
    "Vorgang nicht gefunden": "Lote no encontrado",
    "Seite nicht gefunden": "Página no encontrada",
    "Dokument nicht gefunden": "Documento no encontrado",
    "Keine gültigen Seiten": "Ninguna página válida",
    "Keine gültigen Seiten ausgewählt": "Ninguna página válida seleccionada",
    "Keine Vorgänge ausgewählt": "Ningún lote seleccionado",
    "Keine Dokumente angegeben": "No se indicaron documentos",
    "Konfiguration unvollständig": "Configuración incompleta",
    "Ziel nicht konfiguriert": "Destino no configurado",
    "Ein laufender Scan kann nicht gelöscht werden": "Un escaneo en curso no se puede eliminar",
    "Name darf nicht leer sein": "El nombre no puede estar vacío",
    "Name und Adresse sind erforderlich": "Nombre y dirección son obligatorios",
    "Scanner ist nicht erreichbar": "El escáner no está disponible",
    "Gerät nicht gefunden": "Dispositivo no encontrado",
    "Datei fehlt": "Falta el archivo",
    "Nicht gefunden": "No encontrado",
    "Änderung nicht mehr vorhanden": "El cambio ya no está disponible",
    "Unbekannte Quelle": "Origen desconocido",
    "Unbekanntes Ziel": "Destino desconocido",
    "Auflösung muss 100/200/300/600 sein": "La resolución debe ser 100/200/300/600",
    "HTTP 404 – Adresse oder Organisation falsch": "HTTP 404 – dirección u organización incorrectas",
    "Token wird abgelehnt": "el token fue rechazado",
    "Antwort ohne Task-ID": "Respuesta sin ID de tarea",
    "Antwort ohne Dokument-ID": "Respuesta sin ID de documento",
  };

  /* ------------------------------------------------------------------ Französisch */
  S.fr = {
    "Leere Seite stilllegen": "Désactiver la page vide",
    "Leere Seite wieder verwenden": "Réutiliser la page vide",
    "Seite stillgelegt": "Page désactivée",
    "Seite wieder aktiv": "Page de nouveau active",
    "Nicht gespeichert: {msg}": "Non enregistré : {msg}",
    "Kein Papier im Einzug": "Pas de papier dans le chargeur",
    "Schnittstelle": "Interface",
    "API-Schlüssel erzeugen": "Créer une clé d'API",
    "API-Schlüssel erzeugt": "Clé d'API créée",
    "API-Schlüssel gelöscht": "Clé d'API supprimée",
    "Kopieren": "Copier",
    "Kopiert": "Copié",
    "Kopieren nicht erlaubt – bitte von Hand markieren": "Copie bloquée – sélectionnez la clé à la main",
    "Nicht erzeugt: {msg}": "Non créée : {msg}",
    "Nicht gelöscht: {msg}": "Non supprimée : {msg}",
    "Schlüssel hinterlegt": "Clé enregistrée",
    "kein Schlüssel": "aucune clé",
    "API-Dokumentation": "Documentation de l'API",
    "Technisches Protokoll": "Journal technique",
    "Der Schlüssel wird nur dieses eine Mal angezeigt.": "La clé n'est affichée qu'une seule fois.",
    "Andere Programme können scannen, Seiten verwalten und exportieren. Dafür ist ein API-Schlüssel nötig.":
      "D'autres programmes peuvent numériser, gérer des pages et exporter. Une clé d'API est nécessaire.",

    "Leere Seiten erkennen": "Détecter les pages vides",
    "Leere Seiten": "Pages vides",
    "Empfindlichkeit": "Sensibilité",
    "Empfohlen: 5 (Standard). Höher = mehr Seiten gelten als leer. Niedriger, wenn echte Seiten fälschlich stillgelegt werden.":
      "Recommandé : 5 (par défaut). Plus haut = plus de pages comptent comme vides. Plus bas si de vraies pages sont désactivées à tort.",
    "Prüfe Seiten auf leere Blätter …": "Vérification des pages vides …",
    "Keine leeren Seiten gefunden": "Aucune page vide trouvée",
    "{n} leere Seiten stillgelegt": "$1 pages vides désactivées",
    "1 leere Seite stillgelegt": "1 page vide désactivée",
    "Prüfung fehlgeschlagen: {msg}": "Vérification échouée : $1",
    "Bereit": "Prêt",
    "Bereit – Gerät frei": "Prêt – appareil libre",
    "Scan läuft": "Numérisation en cours",
    "Scan läuft …": "Numérisation …",
    "Scan wird gestartet …": "Démarrage de la numérisation …",
    "Scan fehlgeschlagen": "Numérisation échouée",
    "Gerät blockiert": "Appareil occupé",
    "Verbindung verloren": "Connexion perdue",
    "Einstellungen": "Réglages",
    "Tastenkürzel": "Raccourcis",
    "Menü": "Menu",
    "Menü öffnen": "Ouvrir le menu",
    "Weitere Werkzeuge": "Autres outils",
    "Schließen": "Fermer",
    "Abbrechen": "Annuler",
    "Speichern": "Enregistrer",
    "Löschen": "Supprimer",
    "Hinzufügen": "Ajouter",
    "Scannen": "Numériser",
    "Anhängen": "Ajouter au lot",
    "Scan starten": "Lancer la numérisation",
    "Scan-Ziel wählen": "Choisir la destination",
    "Neuer Vorgang": "Nouveau lot",
    "An offenen Vorgang anhängen": "Ajouter à un lot ouvert",
    "Einzug": "Chargeur",
    "Flachbett": "Vitre",
    "Duplex": "Recto verso",
    "Auflösung": "Résolution",
    "Farbe": "Couleur",
    "Graustufen": "Niveaux de gris",
    "150 dpi · Entwurf": "150 dpi · brouillon",
    "200 dpi · schnell": "200 dpi · rapide",
    "300 dpi · Standard": "300 dpi · standard",
    "600 dpi · fein": "600 dpi · fin",
    "Stapel einlegen, Scannen drücken": "Chargez la pile et appuyez sur Numériser",
    "Einstellungen für den Scan einblenden": "Afficher les réglages de numérisation",
    "Automatischer Einzug, Vorder- und Rückseite": "Chargeur automatique, recto et verso",
    "Automatischer Einzug, nur Vorderseite": "Chargeur automatique, recto seul",
    "Beidseitiger Einzug ist voreingestellt. Zwischen zwei Seiten klickst du auf den Strich, um ein neues Dokument zu beginnen.":
      "Le recto verso est préréglé. Cliquez sur le trait entre deux pages pour commencer un nouveau document.",
    "Erneut versuchen": "Réessayer",
    "Vorgänge": "Lots",
    "Alle anzeigen": "Tout afficher",
    "Markieren": "Sélectionner",
    "Markiermodus": "Mode sélection",
    "Markiermodus umschalten": "Activer/désactiver la sélection",
    "Alle markieren": "Tout sélectionner",
    "Keine markieren": "Tout désélectionner",
    "Alle auswählen": "Tout sélectionner",
    "Alle Seiten auswählen": "Sélectionner toutes les pages",
    "Auswahl aufheben": "Annuler la sélection",
    "Bereich ab der letzten Auswahl": "Plage depuis la dernière sélection",
    "Rückgängig": "Annuler",
    "Letzte Änderungen rückgängig machen": "Annuler les dernières modifications",
    "Drehen": "Pivoter",
    "Auswahl um 90° drehen": "Pivoter la sélection de 90°",
    "Seite drehen": "Pivoter la page",
    "90° drehen": "Pivoter de 90°",
    "Auswahl löschen": "Supprimer la sélection",
    "Markierte Vorgänge löschen": "Supprimer les lots sélectionnés",
    "Sortieren": "Trier",
    "Zusammenfügen": "Fusionner",
    "Exportieren": "Exporter",
    "Ausgewählte Seiten ins Archiv exportieren": "Envoyer les pages aux archives",
    "Exportziele wählen": "Choisir les destinations",
    "Download": "Télécharger",
    "Ausgewählte Seiten als PDF herunterladen": "Télécharger les pages en PDF",
    "Vorschaugröße": "Taille de l'aperçu",
    "Größe der Seitenvorschau": "Taille de l'aperçu des pages",
    "Standardgröße": "Taille standard",
    "Kleine Vorschau": "Petit aperçu",
    "Große Vorschau": "Grand aperçu",
    "Sehr große Vorschau": "Très grand aperçu",
    "Eine Seite je Zeile (mobil)": "Une page par ligne (mobile)",
    "Zwei Seiten je Zeile (mobil)": "Deux pages par ligne (mobile)",
    "Drei Seiten je Zeile (mobil)": "Trois pages par ligne (mobile)",
    "Vier Seiten je Zeile (mobil)": "Quatre pages par ligne (mobile)",
    "Seiten und Dokumente": "Pages et documents",
    "Keine Seiten": "Aucune page",
    "Keine Seiten im Vorgang": "Aucune page dans ce lot",
    "Seite gelöscht": "Page supprimée",
    "Seiten sortiert": "Pages triées",
    "Vorgang gelöscht": "Lot supprimé",
    "Vorgänge löschen?": "Supprimer les lots ?",
    "Seiten löschen?": "Supprimer les pages ?",
    "Seiten sortieren?": "Trier les pages ?",
    "Scanner entfernen?": "Retirer le scanner ?",
    "Reihenfolge ändern?": "Changer l'ordre ?",
    "Wirklich löschen?": "Vraiment supprimer ?",
    "Trenner": "Séparateur",
    "Hier neues Dokument beginnen": "Commencer un nouveau document ici",
    "Trenner entfernen": "Retirer le séparateur",
    "Erst Seiten auswählen": "Sélectionnez d'abord des pages",
    "Keine Seiten ausgewählt": "Aucune page sélectionnée",
    "Mindestens zwei Seiten zum Zusammenfügen": "Au moins deux pages pour fusionner",
    "Sortieren braucht eine gerade Anzahl Seiten": "Le tri nécessite un nombre pair de pages",
    "Die markierten Seiten liegen nicht direkt hintereinander. Sie werden zusammengeschoben; die übrigen Seiten behalten ihre Reihenfolge.":
      "Les pages sélectionnées ne se suivent pas. Elles seront regroupées ; les autres gardent leur ordre.",
    "Für Stapel mit zwei Durchläufen: erst alle Vorderseiten scannen, Stapel umdrehen, dann alle Rückseiten scannen. Diese Funktion ordnet die Seiten dann abwechselnd: 1 vorne, 1 hinten, 2 vorne, 2 hinten.":
      "Pour les piles numérisées en deux passes : d'abord tous les rectos, retournez la pile, puis tous les versos. Cette fonction les alterne : 1 recto, 1 verso, 2 recto, 2 verso.",
    "Vorgang ebenfalls löschen – er hätte danach keine Seiten mehr": "Supprimer aussi le lot – il n'aurait plus de pages",
    "Design": "Thème",
    "Automatisch": "Automatique",
    "Hell": "Clair",
    "Dunkel": "Sombre",
    "Sprache": "Langue",
    "Scanner": "Scanner",
    "Scanner verwalten": "Gérer les scanners",
    "Scanner bearbeiten": "Modifier le scanner",
    "Scanner entfernen": "Retirer le scanner",
    "Name": "Nom",
    "Adresse": "Adresse",
    "Token": "Jeton",
    "Token löschen": "Supprimer le jeton",
    "Token hinterlegt – leer lassen zum Behalten": "Jeton enregistré – laisser vide pour le garder",
    "Organisation": "Organisation",
    "Organisations-ID": "ID d'organisation",
    "Verbindung testen": "Tester la connexion",
    "Geräte im Netz suchen": "Chercher sur le réseau",
    "Einzeln hinzufügen oder entfernen": "Ajouter ou retirer un par un",
    "Ein Scanner wird über seine eSCL-Adresse angesprochen, meist": "Le scanner s'adresse via son adresse eSCL, généralement",
    ". Die Adresse steht in der Netzwerkübersicht des Druckers.": ". L'adresse figure dans la vue réseau de l'imprimante.",
    "oder": "ou",
    "Kein Gerät gefunden. Adresse von Hand eintragen.": "Aucun appareil trouvé. Saisissez l'adresse à la main.",
    "Noch kein Scanner hinterlegt.": "Aucun scanner enregistré.",
    "Noch kein Scanner eingerichtet": "Aucun scanner configuré",
    "Suche läuft … das dauert ein paar Sekunden.": "Recherche … cela prend quelques secondes.",
    "Suche fehlgeschlagen: {msg}": "Recherche échouée : {msg}",
    "bereits hinzugefügt": "déjà ajouté",
    "Keine Änderungen": "Aucune modification",
    "z. B. Drucker Büro": "p. ex. imprimante bureau",
    "Einstellungen gespeichert": "Réglages enregistrés",
    "Einstellungen nicht ladbar: {msg}": "Réglages illisibles : {msg}",
    "Scan fertig – {n} Seiten": "Numérisation terminée – {n} pages",
    "Scan fertig – 1 Seite": "Numérisation terminée – 1 page",
    "Rückgängig gemacht": "Annulé",
    "Rückgängig fehlgeschlagen: {msg}": "Annulation échouée : {msg}",
    "Löschen fehlgeschlagen: {msg}": "Suppression échouée : {msg}",
    "Drehen fehlgeschlagen: {msg}": "Rotation échouée : {msg}",
    "Sortieren fehlgeschlagen: {msg}": "Tri échoué : {msg}",
    "Zusammenfügen fehlgeschlagen: {msg}": "Fusion échouée : {msg}",
    "Auswahl fehlgeschlagen: {msg}": "Sélection échouée : {msg}",
    "Aufteilen fehlgeschlagen: {msg}": "Division échouée : {msg}",
    "Übertragung fehlgeschlagen: {msg}": "Transfert échoué : {msg}",
    "Übertragung nach {target} läuft …": "Transfert vers {target} …",
    "Speichern fehlgeschlagen: {msg}": "Enregistrement échoué : {msg}",
    "Trenner nicht gespeichert: {msg}": "Séparateur non enregistré : {msg}",
    "Vorgang nicht ladbar: {msg}": "Lot illisible : {msg}",
    "Name nicht gespeichert: {msg}": "Nom non enregistré : {msg}",
    "Name und Adresse eintragen": "Saisir nom et adresse",
    "Token eintragen": "Saisir le jeton",
    "Kein Gerät gewählt": "Aucun appareil choisi",
    "Zuerst einen Scanner auswählen": "Choisissez d'abord un scanner",
    "Kein Archiv eingerichtet": "Aucune archive configurée",
    "Kein Archiv eingerichtet – Einstellungen": "Aucune archive configurée – réglages",
    "Nochmal zurück, um abzug zu verlassen": "Appuyez encore sur retour pour quitter abzug",
    "{n} ausgewählt": "{n} sélectionnés",
    "{n} Seiten": "{n} pages",
    "1 Seite": "1 page",
    "{n} S.": "{n} p.",
    "1 S.": "1 p.",
    "Seite {n}": "Page {n}",
    "Seite {n} von {m}": "Page {n} sur {m}",
    "Dokument {n}": "Document {n}",
    "{n} Dokumente vorbereitet": "{n} documents préparés",
    "1 Dokument vorbereitet": "1 document préparé",
    "{n} Seiten nach {target} übertragen": "{n} pages envoyées vers {target}",
    "1 Seite nach {target} übertragen": "1 page envoyée vers {target}",
    "{n} Seiten zu einem Dokument verbunden": "{n} pages fusionnées en un document",
    "{n} Vorgänge gelöscht": "{n} lots supprimés",
    "1 Vorgang gelöscht": "1 lot supprimé",
    "{n} Vorgänge und alle zugehörigen Scans werden dauerhaft entfernt.":
      "{n} lots et toutes leurs numérisations seront supprimés définitivement.",
    "{n} Seiten werden aus diesem Vorgang entfernt.": "{n} pages seront retirées de ce lot.",
    "Bereits exportiert – {time}": "Déjà exporté – {time}",
    "{n} von {m} Seiten exportiert": "{n} sur {m} pages exportées",
    "vor {n} Min.": "il y a {n} min",
    "vor {n} Std.": "il y a {n} h",
    "vor {n} Tagen": "il y a {n} jours",
    "vor 1 Tag": "il y a 1 jour",
    "gerade eben": "à l'instant",
    "Scanner „{name}“ gespeichert": "Scanner « {name} » enregistré",
    "„{name}“ wird bearbeitet": "Modification de « {name} »",
    "„{name}“ wird aus der Liste entfernt. Gescannte Seiten bleiben erhalten.":
      "« {name} » sera retiré de la liste. Les pages numérisées sont conservées.",
    "Strg": "Ctrl",
    "Shift": "Maj",
    "Entf": "Suppr",
    "Esc": "Échap",
    "+ Mausrad: Vorschaugröße": "+ molette : taille de l'aperçu",
    "+Klick": "+clic",
    "+Rad": "+molette",
    "Vorschaugröße statt Browser-Zoom": "taille de l'aperçu au lieu du zoom",
    "Anhängen / neuer Vorgang": "ajouter / nouveau lot",
    "Scannen neuer Vorgang": "numériser un nouveau lot",
    "Neuen Vorgang scannen": "Numériser un nouveau lot",
    "Am offenen Vorgang anhängen und scannen": "Ajouter au lot ouvert et numériser",
    "Scan-Modus wechseln und scannen": "changer de mode et numériser",
    "alle Seiten": "toutes les pages",
    "Gerät": "Appareil",
    "Drucker": "Imprimante",
    "Scanner ist nicht erreichbar. Am Gerät einschalten oder Netzwerk prüfen.":
      "Le scanner est injoignable. Allumez-le ou vérifiez le réseau.",
    "Scanner ist wieder erreichbar": "Le scanner répond de nouveau",
    "Scanner antwortet nicht – Aufwachversuch läuft": "Le scanner ne répond pas – tentative de réveil",
    "Einzug meldet leer - Scanner wird initialisiert": "Chargeur vide – initialisation du scanner",
    "Keine Seite gescannt: Der Einzug war leer. Papier einlegen und erneut scannen.":
      "Aucune page numérisée : le chargeur était vide. Chargez du papier et recommencez.",
    "Der Drucker arbeitet noch oder blockiert": "L'imprimante travaille encore ou est bloquée",
    "Es läuft bereits ein Scanvorgang": "Une numérisation est déjà en cours",
    "Scanner bereit": "Scanner prêt",
    "Sitzung nicht gefunden": "Lot introuvable",
    "Vorgang nicht gefunden": "Lot introuvable",
    "Seite nicht gefunden": "Page introuvable",
    "Dokument nicht gefunden": "Document introuvable",
    "Keine gültigen Seiten": "Aucune page valide",
    "Keine gültigen Seiten ausgewählt": "Aucune page valide sélectionnée",
    "Keine Vorgänge ausgewählt": "Aucun lot sélectionné",
    "Keine Dokumente angegeben": "Aucun document indiqué",
    "Konfiguration unvollständig": "Configuration incomplète",
    "Ziel nicht konfiguriert": "Destination non configurée",
    "Ein laufender Scan kann nicht gelöscht werden": "Une numérisation en cours ne peut pas être supprimée",
    "Name darf nicht leer sein": "Le nom ne doit pas être vide",
    "Name und Adresse sind erforderlich": "Nom et adresse sont obligatoires",
    "Scanner ist nicht erreichbar": "Le scanner est injoignable",
    "Gerät nicht gefunden": "Appareil introuvable",
    "Datei fehlt": "Fichier manquant",
    "Nicht gefunden": "Introuvable",
    "Änderung nicht mehr vorhanden": "La modification n'existe plus",
    "Unbekannte Quelle": "Source inconnue",
    "Unbekanntes Ziel": "Destination inconnue",
    "Auflösung muss 100/200/300/600 sein": "La résolution doit être 100/200/300/600",
    "HTTP 404 – Adresse oder Organisation falsch": "HTTP 404 – adresse ou organisation erronée",
    "Token wird abgelehnt": "le jeton est refusé",
    "Antwort ohne Task-ID": "Réponse sans ID de tâche",
    "Antwort ohne Dokument-ID": "Réponse sans ID de document",
  };


  /* ------------------------------------------------------------------ Muster
   * Für Texte, die Zahlen oder Namen enthalten. Regeln arbeiten auf dem
   * deutschen Original; $1..$n sind die Platzhalter.
   */
  function rule(lang, src, out) { (P[lang] = P[lang] || []).push([new RegExp(src), out]); }

  ["en", "it", "es", "fr"].forEach((l) => {
    rule(l, "^vor (\\d+) Min\\.$", { en: "$1 min ago", it: "$1 min fa", es: "hace $1 min", fr: "il y a $1 min" }[l]);
    rule(l, "^vor (\\d+) Std\\.$", { en: "$1 h ago", it: "$1 h fa", es: "hace $1 h", fr: "il y a $1 h" }[l]);
    rule(l, "^vor (\\d+) Tagen$", { en: "$1 days ago", it: "$1 giorni fa", es: "hace $1 días", fr: "il y a $1 jours" }[l]);
    rule(l, "^vor 1 Tag$", { en: "1 day ago", it: "1 giorno fa", es: "hace 1 día", fr: "il y a 1 jour" }[l]);
    rule(l, "^Seite (\\d+)$", { en: "Page $1", it: "Pagina $1", es: "Página $1", fr: "Page $1" }[l]);
    rule(l, "^Seite (\\d+) von (\\d+)$", { en: "Page $1 of $2", it: "Pagina $1 di $2", es: "Página $1 de $2", fr: "Page $1 sur $2" }[l]);
    rule(l, "^Dokument (\\d+)$", { en: "Document $1", it: "Documento $1", es: "Documento $1", fr: "Document $1" }[l]);
    rule(l, "^(\\d+) S\\.$", { en: "$1 p.", it: "$1 p.", es: "$1 pág.", fr: "$1 p." }[l]);
    rule(l, "^1 Seiten$", { en: "1 page", it: "1 pagina", es: "1 página", fr: "1 page" }[l]);
    rule(l, "^(\\d+) Seiten$", { en: "$1 pages", it: "$1 pagine", es: "$1 páginas", fr: "$1 pages" }[l]);
    rule(l, "^(\\d+) ausgewählt$", { en: "$1 selected", it: "$1 selezionati", es: "$1 seleccionados", fr: "$1 sélectionnés" }[l]);
    rule(l, "^1 Dokument$", { en: "1 document", it: "1 documento", es: "1 documento", fr: "1 document" }[l]);
    rule(l, "^(\\d+) Dokumente$", { en: "$1 documents", it: "$1 documenti", es: "$1 documentos", fr: "$1 documents" }[l]);
    rule(l, "^1 Dokument vorbereitet$", { en: "1 document prepared", it: "1 documento preparato", es: "1 documento preparado", fr: "1 document préparé" }[l]);
    rule(l, "^(\\d+) Dokumente vorbereitet$", { en: "$1 documents prepared", it: "$1 documenti preparati", es: "$1 documentos preparados", fr: "$1 documents préparés" }[l]);
    rule(l, "^(\\d+) von (\\d+) Seiten exportiert$", { en: "$1 of $2 pages exported", it: "$1 di $2 pagine esportate", es: "$1 de $2 páginas exportadas", fr: "$1 sur $2 pages exportées" }[l]);
    rule(l, "^Bereits exportiert – (.+)$", { en: "Already exported – $1", it: "Già esportato – $1", es: "Ya exportado – $1", fr: "Déjà exporté – $1" }[l]);
    rule(l, "^1 Seite nach (.+) übertragen$", { en: "1 page transferred to $1", it: "1 pagina inviata a $1", es: "1 página enviada a $1", fr: "1 page envoyée vers $1" }[l]);
    rule(l, "^(\\d+) Seiten nach (.+) übertragen$", { en: "$1 pages transferred to $2", it: "$1 pagine inviate a $2", es: "$1 páginas enviadas a $2", fr: "$1 pages envoyées vers $2" }[l]);
    rule(l, "^(\\d+) Seiten zu einem Dokument verbunden$", { en: "$1 pages merged into one document", it: "$1 pagine unite in un documento", es: "$1 páginas unidas en un documento", fr: "$1 pages fusionnées en un document" }[l]);
    rule(l, "^1 Vorgang gelöscht$", { en: "1 batch deleted", it: "1 lotto eliminato", es: "1 lote eliminado", fr: "1 lot supprimé" }[l]);
    rule(l, "^(\\d+) Vorgänge gelöscht$", { en: "$1 batches deleted", it: "$1 lotti eliminati", es: "$1 lotes eliminados", fr: "$1 lots supprimés" }[l]);
    rule(l, "^(\\d+) Vorgänge und alle zugehörigen Scans werden dauerhaft entfernt\\.$",
      { en: "$1 batches and all their scans will be removed permanently.",
        it: "$1 lotti e tutte le scansioni verranno rimossi definitivamente.",
        es: "$1 lotes y todos sus escaneos se eliminarán definitivamente.",
        fr: "$1 lots et toutes leurs numérisations seront supprimés définitivement." }[l]);
    rule(l, "^(\\d+) Seiten werden aus diesem Vorgang entfernt\\.$",
      { en: "$1 pages will be removed from this batch.",
        it: "$1 pagine verranno rimosse da questo lotto.",
        es: "$1 páginas se quitarán de este lote.",
        fr: "$1 pages seront retirées de ce lot." }[l]);
    rule(l, "^Scanner „(.+)“ gespeichert$", { en: "Scanner “$1” saved", it: "Scanner “$1” salvato", es: "Escáner “$1” guardado", fr: "Scanner « $1 » enregistré" }[l]);
    rule(l, "^„(.+)“ wird bearbeitet$", { en: "Editing “$1”", it: "Modifica di “$1”", es: "Editando “$1”", fr: "Modification de « $1 »" }[l]);
    rule(l, "^1 Seite gescannt$", { en: "1 page scanned", it: "1 pagina scansionata", es: "1 página escaneada", fr: "1 page numérisée" }[l]);
    rule(l, "^(\\d+) Seiten gescannt$", { en: "$1 pages scanned", it: "$1 pagine scansionate", es: "$1 páginas escaneadas", fr: "$1 pages numérisées" }[l]);
    rule(l, "^Scan fertig – 1 Seite$", { en: "Scan finished – 1 page", it: "Scansione completata – 1 pagina", es: "Escaneo terminado – 1 página", fr: "Numérisation terminée – 1 page" }[l]);
    rule(l, "^Scan fertig – (\\d+) Seiten$", { en: "Scan finished – $1 pages", it: "Scansione completata – $1 pagine", es: "Escaneo terminado – $1 páginas", fr: "Numérisation terminée – $1 pages" }[l]);
    // Fehlerzeilen „X fehlgeschlagen: …“ und Sammelmeldungen mit Doppelpunkt
    rule(l, "^(Scan|Löschen|Drehen|Sortieren|Zusammenfügen|Auswahl|Aufteilen|Übertragung|Speichern|Rückgängig) fehlgeschlagen: (.+)$",
      (m) => {
        const verb = { Scan: { en: "Scan", it: "Scansione", es: "Escaneo", fr: "Numérisation" } }[m[1]];
        return verb
          ? { en: `${verb} failed: ${m[2]}`, it: `${verb} non riuscita: ${m[2]}`, es: `${verb} fallido: ${m[2]}`, fr: `${verb} échouée : ${m[2]}` }[l]
          : `${m[1]}: ${m[2]}`;
      });
    rule(l, "^Suche fehlgeschlagen: (.+)$", { en: "Search failed: $1", it: "Ricerca non riuscita: $1", es: "Búsqueda fallida: $1", fr: "Recherche échouée : $1" }[l]);
    rule(l, "^Einstellungen nicht ladbar: (.+)$", { en: "Settings could not be loaded: $1", it: "Impostazioni non caricabili: $1", es: "No se pudieron cargar los ajustes: $1", fr: "Réglages illisibles : $1" }[l]);
    rule(l, "^Vorgang nicht ladbar: (.+)$", { en: "Batch could not be loaded: $1", it: "Lotto non caricabile: $1", es: "No se pudo cargar el lote: $1", fr: "Lot illisible : $1" }[l]);
    rule(l, "^Name nicht gespeichert: (.+)$", { en: "Name not saved: $1", it: "Nome non salvato: $1", es: "Nombre no guardado: $1", fr: "Nom non enregistré : $1" }[l]);
    rule(l, "^(\\d+) leere Seiten stillgelegt$", { en: "$1 blank pages disabled", it: "$1 pagine vuote disattivate", es: "$1 páginas vacías desactivadas", fr: "$1 pages vides désactivées" }[l]);
    rule(l, "^Prüfung fehlgeschlagen: (.+)$", { en: "Check failed: $1", it: "Controllo non riuscito: $1", es: "Comprobación fallida: $1", fr: "Vérification échouée : $1" }[l]);
    rule(l, "^Trenner nicht gespeichert: (.+)$", { en: "Divider not saved: $1", it: "Separatore non salvato: $1", es: "Separador no guardado: $1", fr: "Séparateur non enregistré : $1" }[l]);
    // Dialogtexte mit eingesetzten Zahlen
    rule(l, "^Für Stapel mit zwei Durchläufen: erst alle Vorderseiten scannen, Stapel umdrehen, dann alle Rückseiten scannen\\. Diese Funktion ordnet die Seiten dann abwechselnd: 1 vorne, 1 hinten, 2 vorne, 2 hinten – bei (\\d+) Seiten also (\\d+) Blätter\\.$",
      { en: "For stacks scanned in two passes: scan all front sides first, flip the stack, then scan all back sides. This function then interleaves them: 1 front, 1 back, 2 front, 2 back – $1 pages make $2 sheets.",
        it: "Per fasci scansionati in due passaggi: prima tutti i fronti, gira il fascio, poi tutti i retri. Questa funzione li alterna: 1 fronte, 1 retro, 2 fronte, 2 retro – $1 pagine fanno $2 fogli.",
        es: "Para tacos escaneados en dos pasadas: primero todos los anversos, gira el taco, luego todos los reversos. Esta función los alterna: 1 anverso, 1 reverso, 2 anverso, 2 reverso – $1 páginas son $2 hojas.",
        fr: "Pour les piles numérisées en deux passes : d'abord tous les rectos, retournez la pile, puis tous les versos. Cette fonction les alterne : 1 recto, 1 verso, 2 recto, 2 verso – $1 pages font $2 feuilles." }[l]);
    rule(l, "^1 Vorgang und alle zugehörigen Scans werden dauerhaft entfernt\\.$",
      { en: "1 batch and all its scans will be removed permanently.",
        it: "1 lotto e tutte le sue scansioni verranno rimossi definitivamente.",
        es: "1 lote y todos sus escaneos se eliminarán definitivamente.",
        fr: "1 lot et toutes ses numérisations seront supprimés définitivement." }[l]);
    rule(l, "^Download \\((\\d+)\\)$", { en: "Download ($1)", it: "Scarica ($1)", es: "Descargar ($1)", fr: "Télécharger ($1)" }[l]);
    rule(l, "^Exportieren \\((\\d+)\\)$", { en: "Export ($1)", it: "Esporta ($1)", es: "Exportar ($1)", fr: "Exporter ($1)" }[l]);
    rule(l, "^Übertragung nach (.+) läuft …$", { en: "Transferring to $1 …", it: "Trasferimento verso $1 …", es: "Transfiriendo a $1 …", fr: "Transfert vers $1 …" }[l]);
    rule(l, "^erreichbar \\((.+)\\)$", { en: "reachable ($1)", it: "raggiungibile ($1)", es: "accesible ($1)", fr: "accessible ($1)" }[l]);
    rule(l, "^nicht erreichbar – (.+)$", { en: "not reachable – $1", it: "non raggiungibile – $1", es: "no accesible – $1", fr: "inaccessible – $1" }[l]);
  });

  /* ------------------------------------------------------------------ Motor */
  let lang = detect();
  const originals = new WeakMap(); // Knoten -> deutscher Originaltext

  function norm(s) { return s.replace(/\s+/g, " ").trim(); }

  function translate(text) {
    if (lang === "de") return text;
    const raw = text;
    const key = norm(raw);
    if (!key || key.length < 2) return raw;
    const dict = S[lang] || {};
    let out = dict[key];
    if (out == null) {
      for (const [re, tpl] of P[lang] || []) {
        const m = key.match(re);
        if (!m) continue;
        out = typeof tpl === "function" ? tpl(m) : key.replace(re, tpl);
        break;
      }
    }
    if (out == null || out === key) return raw;
    // führende und folgende Leerzeichen des Originals erhalten
    const lead = raw.match(/^\s*/)[0];
    const trail = raw.match(/\s*$/)[0];
    return lead + out + trail;
  }

  const ATTRS = ["title", "aria-label", "placeholder", "alt"];

  function translateNode(node) {
    const parent = node.parentElement;
    if (parent && /^(SCRIPT|STYLE|CODE|PRE|TEXTAREA)$/.test(parent.tagName)) return;
    if (lang === "de") {
      const de = originals.get(node);
      if (de != null && node.nodeValue !== de) node.nodeValue = de;
      return;
    }
    if (!originals.has(node)) originals.set(node, node.nodeValue);
    const de = originals.get(node);
    const next = translate(de);
    if (node.nodeValue !== next) node.nodeValue = next;
  }

  function translateAttrs(el, force) {
    if (!el.getAttributeNames) return;
    ATTRS.forEach((attr) => {
      const cur = el.getAttribute(attr);
      if (cur == null) return;
      el.__i18n = el.__i18n || {};
      if (el.__i18n[attr] == null || force) el.__i18n[attr] = cur;
      const de = el.__i18n[attr];
      const next = lang === "de" ? de : translate(de);
      if (cur !== next) el.setAttribute(attr, next);
    });
  }

  function walk(root, force) {
    if (!root) return;
    if (root.nodeType === Node.TEXT_NODE) { translateNode(root); return; }
    if (root.nodeType !== Node.ELEMENT_NODE && root.nodeType !== Node.DOCUMENT_NODE) return;
    if (root.nodeType === Node.ELEMENT_NODE) translateAttrs(root, force);
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
    let n = walker.nextNode();
    while (n) {
      if (n.nodeType === Node.TEXT_NODE) translateNode(n);
      else translateAttrs(n, force);
      n = walker.nextNode();
    }
  }

  function setLang(next) {
    if (!SUPPORTED.includes(next)) next = "de";
    lang = next;
    localStorage.setItem(STORAGE_KEY, next);
    document.documentElement.lang = next;
    walk(document.body, false);
    document.dispatchEvent(new CustomEvent("abzug:lang", { detail: { lang: next } }));
  }

  function detect() {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved && SUPPORTED.includes(saved)) return saved;
    const list = navigator.languages && navigator.languages.length ? navigator.languages : [navigator.language || "de"];
    for (const tag of list) {
      const code = String(tag).slice(0, 2).toLowerCase();
      if (SUPPORTED.includes(code)) return code;
    }
    return "en";
  }

  function boot() {
    lang = lang || detect();
    document.documentElement.lang = lang;
    walk(document.body, false);
    document.dispatchEvent(new CustomEvent("abzug:lang", { detail: { lang } }));
    const mo = new MutationObserver((records) => {
      if (lang === "de") return;
      for (const r of records) {
        if (r.type === "characterData") translateNode(r.target);
        else if (r.type === "attributes") translateAttrs(r.target, false);
        else r.addedNodes.forEach((n) => walk(n, false));
      }
    });
    mo.observe(document.body, {
      subtree: true, childList: true, characterData: true,
      attributes: true, attributeFilter: ATTRS,
    });
  }

  /* Flaggen als SVG: Emoji-Flaggen zeigen unter Windows nur "DE"/"IT". */
  const FLAGS = {
    de: '<svg class="flag" viewBox="0 0 60 40" aria-hidden="true"><rect width="60" height="13.33" y="0" fill="#000"/><rect width="60" height="13.33" y="13.33" fill="#dd0000"/><rect width="60" height="13.33" y="26.66" fill="#ffce00"/></svg>',
    en: '<svg class="flag" viewBox="0 0 60 40" aria-hidden="true"><rect width="60" height="40" fill="#012169"/><path d="M0 0 60 40M60 0 0 40" stroke="#fff" stroke-width="8"/><path d="M0 0 60 40M60 0 0 40" stroke="#c8102e" stroke-width="4"/><path d="M30 0v40M0 20h60" stroke="#fff" stroke-width="13"/><path d="M30 0v40M0 20h60" stroke="#c8102e" stroke-width="8"/></svg>',
    it: '<svg class="flag" viewBox="0 0 60 40" aria-hidden="true"><rect width="20" height="40" fill="#009246"/><rect width="20" height="40" x="20" fill="#fff"/><rect width="20" height="40" x="40" fill="#ce2b37"/></svg>',
    es: '<svg class="flag" viewBox="0 0 60 40" aria-hidden="true"><rect width="60" height="40" fill="#aa151b"/><rect width="60" height="20" y="10" fill="#f1bf00"/></svg>',
    fr: '<svg class="flag" viewBox="0 0 60 40" aria-hidden="true"><rect width="20" height="40" fill="#0055a4"/><rect width="20" height="40" x="20" fill="#fff"/><rect width="20" height="40" x="40" fill="#ef4135"/></svg>',
  };

  window.ABZUG_I18N = { t: translate, setLang, flag: (code) => FLAGS[code] || "",
    get lang() { return lang || detect(); }, SUPPORTED, labels: {
    de: "Deutsch", en: "English", it: "Italiano", es: "Español", fr: "Français",
  } };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
