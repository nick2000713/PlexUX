# Neue Version von Arctic Fuse 3 übernehmen

`skin.plexux` ist Arctic Fuse 3 in einer festen Version (`upstream.json`) plus `patches.py` plus die ganzen Dateien in
`overlay/`. Kodi aktualisiert daran nichts von selbst. Ein Update passiert nur, wenn jemand diese Liste durchgeht.

## 1. Ansehen, was auf uns zukommt

    git -C upstream/af3-git fetch --tags
    python3 skin/build.py --compare v3.9.0

Das schreibt `dist/update-v3.9.0.md`: welche Patches noch passen, welche Dateien von uns sich im Original geändert haben
und alle Commits dazwischen. Nichts wird dabei gebaut oder installiert.

- [ ] Jeder Patch mit «PASST NICHT»: im Original nachsehen, was dort jetzt steht, und den Patch anpassen. Ein Patch, der
      nicht passt, bricht den Bau ab. Er wird nie still übersprungen.
- [ ] Jeder Patch mit «Datei geändert, ansehen»: passt noch, kann aber etwas anderes bedeuten.
- [ ] Jede Datei aus `overlay/`, die im Original geändert wurde: Diff lesen (der Befehl steht im Bericht) und Brauchbares
      von Hand übernehmen.

## 2. Bauen

    python3 skin/build.py --tag v3.9.0

- [ ] Keine Zeile mit `FAIL`.
- [ ] **Ansichten:** `overlay/1080i/script-skinviewtypes-includes.xml` ist das Ergebnis von `script.skinvariables`, nicht
      von Hand geschrieben. Hat sich `shortcuts/skinviewtypes.json` im Original geändert: Datei aus `overlay/` weglassen,
      einmal starten, die erzeugte Datei vom Gerät wieder nach `overlay/` holen. Der Kommentar oben muss bleiben.
- [ ] `<requires>` in der `addon.xml` des Originals mit `write_addon_xml` in `build.py` vergleichen.

## 3. Auf dem Gerät ansehen

Nach dem Start zuerst das Protokoll: `Misplaced`, `Error parsing boolean`, `invalid include` und `Traceback` dürfen nicht
neu dazukommen. (`skinvariables-homewidgets-standard-onunload` und `defs_dialog_colorbutton` meldet schon das Original.)

- [ ] Start: Landschaft, Balken, erste Reihe da, dann erst weg
- [ ] Home, Filme, Anime, Serien im Seitenmenü: Poster gehen ineinander über, nichts wird schwarz, Ecken bleiben rund,
      Logo gleitet, überzählige Poster blenden aus
- [ ] Hoch aus der ersten Reihe landet auf Recommended / Library / Collections / Categories, nicht auf einem anderen Hub
- [ ] Recommended zu Library und zurück: die Namen der Tabs stehen still
- [ ] OK auf einen Film, eine Serie, eine Folge; Zurück: Hintergrund bleibt stehen
- [ ] Balken, Häkchen und Gruppenzahl auf allen Kachelarten, kein grüner Ring vom Original
- [ ] Langer Druck auf einen Titel: unser Menü, nicht das von Kodi
- [ ] Suche aus dem Seitenmenü: Tastatur, Treffer, nichts vom Menü scheint durch
- [ ] Einstellungen: PlexUX ist der erste Eintrag
- [ ] Im Video: Steuerung (Runter), Folgenliste (nochmal Runter), Ton, Untertitel, Einstellungen, View mode
- [ ] Intro überspringen, Nächste Folge, letzte Folge einer Serie
- [ ] Zurück, solange der Wartebildschirm steht: es darf kein Video mehr kommen
- [ ] Jahreszeiten-Bild und neutrales Bild (PlexUX-Einstellungen)

Beim Testen Videos vor 90 % der Laufzeit lassen. Danach zählt Plex sie als gesehen, auch nach wenigen Sekunden.

## 4. Festhalten

- [ ] `tag` in `upstream.json` auf die neue Version, `version` erhöhen
- [ ] `python3 -m unittest discover -s script.plexux.helper/tests`
- [ ] `python3 release.py` (baut die Pakete und bricht bei privaten Daten ab)
