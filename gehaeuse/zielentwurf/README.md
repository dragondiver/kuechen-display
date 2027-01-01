# Zielentwurf für das Gehäuse

Florian hat am 22.11.2026 festgelegt: Das Außendesign ist Entwurf O in der Variante
`w75 acht mantel skala`. Das zeigen die Screenshots in `projektseite/` und das Bild
`docs/projekt/bilder/entwurf-fertig.jpg`. Über das Aussehen wird nicht neu verhandelt,
nur über Maße, wenn sie nicht passen. Am 23.12.2026 hat Florian selbst
[fünf Dinge geändert](#änderungen-vom-23122026). Modell und Bilder zeigen diesen Stand.

Die Konstruktion A vom 19.11. (`gehaeuse/cad/gehaeuse.py`, PR #98) ist gestrichen.

## Wo das Ziel zu sehen ist

Maßgeblich ist das Blender-Modell, das bis zum 01.01.2027 auf der Projektseite zu drehen war. Die Screenshots in
`projektseite/` halten es im Stand vom 23.12.2026 fest, mit Holzmaserung, Bildschirminhalt und Skala.
`projektseite/seite_uebersicht.jpg` zeigt alle acht Richtungen auf einem Blatt.

Seit [#224](https://github.com/dragondiver/kuechen-display/pull/224) zeigt die
[Projektseite](https://dragondiver.github.io/kuechen-display/projekt/) die Teile der Aufbau-Animation aus
`gehaeuse/aufbau/teile.py`. Außenform und Maße sind gleich. Ein Unterschied ist zu sehen: Um das Bild liegt ein
schwarzer Rand von 1 mm, weil das Fenster so viel größer ist als die Bildfläche und dahinter das Displayglas sitzt.

![Zielentwurf aus acht Richtungen](projektseite/seite_uebersicht.jpg)

## Was hier liegt

| Datei | Inhalt |
|---|---|
| `ansichten.py` | holt das Modell aus `docs/projekt/modell.js` und rendert die Ansichten |
| `entwurf_o.glb` | dasselbe Modell als GLB (wird vom Skript geschrieben) |
| `ansichten/` | acht Rundumansichten, vier gerade Ansichten, zwei Übersichtsblätter |
| `projektseite.py` | nimmt Screenshots der heutigen Projektseite auf und legt sie nach `projektseite_aktuell/` (nicht im Git) |
| `projektseite/` | die Screenshots vom 23.12.2026: acht Richtungen, ein Blick von oben, ein Übersichtsblatt |

Quelle des Modells ist `gehaeuse/blender/entwurf_o.py`; `werkzeuge/modell_exportieren.py`
macht daraus `docs/projekt/modell.js`.

## Ansichten neu erzeugen

```bash
uv run --with pyvista --with trimesh --with pillow python gehaeuse/zielentwurf/ansichten.py
```

Die heutige Projektseite aufnehmen, zum Vergleich mit dem Zielentwurf (braucht Google Chrome und Netz):

```bash
uv run --with playwright --with pillow python gehaeuse/zielentwurf/projektseite.py
```

Der Lauf von `ansichten.py` braucht kein Fenster und dauert unter einer Minute. Das Skript gibt außerdem die
Maße jeder Baugruppe aus. `entwurf_o.glb` und `ansichten/` stehen in `.gitignore`, weil
sie sich jederzeit neu erzeugen lassen.

## Änderungen vom 23.12.2026

Nach einem Vergleich mit dem Braun RT 20 hat Florian fünf Dinge am Aussehen geändert:

- Der Knopf für Ein/Aus ist orange, der für die Lautstärke bleibt grau. Beide haben dieselbe Form.
- Die weiße Front läuft über die volle Breite von 235 mm. Von vorn ist keine Holzkante zu sehen, von der Seite
  eine 1,5 mm dünne weiße Kante.
- Die Skala hat keinen Rahmen, ihre Oberkante liegt auf Höhe des Bildfensters.
- Ein dunkler, zurückgesetzter Sockel verdeckt die Füße. Das Gerät steht auf vier Gummifüßen von
  13 × 13 × 4 mm in den Ecken des Sockels, der Sockel ist 3,5 mm hoch und trägt nichts
  ([#5](https://github.com/dragondiver/kuechen-display/issues/5)).
- Hinter den Langlöchern der Lautsprecher sitzt ein schwarzer Bezug (festgelegt am 22.12., #3).

Sie stehen in `gehaeuse/blender/entwurf_o.py`, außerdem in `gehaeuse/aufbau/teile.py` und damit auf der
Projektseite und in der
[Aufbau-Animation](https://dragondiver.github.io/kuechen-display/entwuerfe/aufbau/).

## Änderung vom 29.11.2026

Der graue Streifen auf der Oberseite entfällt. Die Mikrofonleiste sitzt innen, von außen sind nur ihre vier
Schalllöcher im Holz zu sehen ([#6](https://github.com/dragondiver/kuechen-display/issues/6)). Modell und Bilder
zeigen das seit dem 23.12.2026.

## Woran der Entwurf zu erkennen ist

Stand 23.12.2026:

- Holzmantel um Oberseite, Seiten und Rücken, Kanten gerundet
- weiße Frontplatte über die volle Breite, 75° geneigt, Ecken weich, von der Seite eine 1,5 mm dünne Kante
- Display hinter dem weißen Rahmen, sichtbar ist nur die Bildfläche
- Kamera mittig über dem Bild
- Skala ohne Rahmen rechts neben dem Bild, Oberkante auf Höhe des Bildfensters
- darunter zwei Drehknöpfe gleicher Form, Lautstärke grau, Ein/Aus orange
- Lautsprechergitter als Langlöcher im Kreis auf beiden Seiten, dahinter schwarzer Bezug
- vier Schalllöcher der Mikrofone in der Oberseite, keine sichtbare Leiste
- Lüftungsschlitze oben und unten im Rücken
- dunkler Sockel, ringsum zurückgesetzt, verdeckt die Gummifüße

## Maße

Gemessen am Modell:

| | |
|---|---|
| Breite | 235 mm |
| Tiefe | 105 mm |
| Höhe ohne Füße | 145 mm |
| Gummifüße | 13 × 13 × 4 mm |
| Sockel | 3,5 mm hoch |
| Länge der Schräge | 150 mm |
| Oberseite | 66,5 mm |
| Neigung der Front | 75° |
| Rückwand | lotrecht |
| Linsenmitte auf der Schräge | 134 mm |

Bis 27.11.2026 war das Gehäuse 143 mm hoch, die Schräge 148 mm lang. Florian hat das Dach um 2 mm
angehoben, damit die Kamera normal eingebaut über das Display passt, und am 29.11.2026 die Maße der
Kameraaufnahme am Probestück bestätigt. Die Tabelle dazu steht in
[#6](https://github.com/dragondiver/kuechen-display/issues/6), das Probestück in `gehaeuse/probe/`.
Titelbild und Screenshots sind vom 23.12.2026.

Florian hat am 22.11.2026 alle Angaben vom 19.11. gestrichen (Tiefe 120 mm, Höhe 152 mm,
Schräge 157 mm, Kernplatine auf den Display-Bolzen, Neubau in Code-CAD). Es gilt der Stand
davor. Ob die Einbauten in diese Maße passen, ist neu zu prüfen.

Die Rundumbilder sind in Parallelprojektion gerendert, damit senkrechte Kanten im Bild
senkrecht bleiben.
