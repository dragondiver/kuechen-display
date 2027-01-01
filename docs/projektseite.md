# Projektseite

Die Seite liegt in `docs/projekt/` und erscheint nach dem Merge unter
<https://dragondiver.github.io/kuechen-display/projekt/>:

- `index.html`: Projektseite, `messungen.html`: Messprotokoll des Tischtests
- `stil.css`: gemeinsame Gestaltung beider Seiten
- `sprache.js`: Umschalter Deutsch/Englisch. Jeder Text steht doppelt im HTML
  (`<span lang="de">…</span><span lang="en">…</span>`), Texte aus dem Skript als `{ de: …, en: … }`.
  Wer einen Text ändert, ändert beide Sprachen.
- `exploded.js`: baut das 3D-Modell und zerlegt es beim Scrollen. Die Teile kommen aus
  `docs/entwuerfe/aufbau/teile.js`, derselben Datei wie bei der [Aufbau-Animation](aufbau-animation.md)
- `modell.js`: das ältere Modell aus Blender. Die Seite lädt es nicht mehr, nur die
  [Ansichten des Zielentwurfs](zielentwurf-ansichten.md) entstehen noch daraus
- `bilder/`: Renders, Wetterbilder, Tischfotos

## Lokal ansehen

```bash
python3 -m http.server 8765 --bind 127.0.0.1 --directory docs
```

Dann <http://localhost:8765/projekt/> öffnen. Der Server muss in `docs` starten, sonst fehlen die Teile
für das 3D-Modell und die Seite zeigt nur das Renderbild.

## 3D-Modell ändern

Maße und Form stehen in `gehaeuse/aufbau/teile.py`. Nach einer Änderung `teile.js` neu erzeugen, wie in
[Aufbau-Animation erzeugen](aufbau-animation.md) beschrieben. Die Projektseite übernimmt das ohne weiteren Schritt.

Wohin ein Teil beim Zerlegen fährt und wann, steht in `exploded.js` in der Tabelle `OFFSETS`. Ein neues Teil ohne
Eintrag fährt mit seiner Baugruppe mit. Schrauben zeigt die Projektseite nicht. Farben stehen in `MATERIALS`,
fehlt eine, bleibt das Teil grau und die Browser-Konsole nennt das Material.

## Bevor neue Bilder hineinkommen

Das Repo ist öffentlich, und iPhone-Fotos enthalten GPS-Koordinaten. Fotos nie direkt kopieren, sondern
ohne Metadaten neu speichern. Prüfen:

```bash
python3 -c "import glob; from PIL import Image; [print(f, len(dict(Image.open(f).getexif()))) for f in glob.glob('docs/**/*.jp*g', recursive=True)]"
```

Jede Zeile muss mit `0` enden. Dasselbe gilt für Namen, Adressen, den Wohnort und Bestellnummern.
