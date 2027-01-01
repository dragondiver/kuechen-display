# Aufbau-Animation erzeugen

Stand 23.12.2026. Die Seite [Küchen-Display Aufbau](entwuerfe/aufbau/index.html) zeigt in 33 Schritten,
in welcher Reihenfolge gedruckt wird, wie das Gehäuse zusammengebaut wird und wo es in der Küche steht.

Sie ist ein Schaubild. Festgelegt sind Außenform, Kameraaufnahme und Standort. Aufteilung in Platten,
Halter, Kammern, Chassis und Schrauben sind ein Vorschlag nach
[#5](https://github.com/dragondiver/kuechen-display/issues/5). Aus diesen Teilen wird nicht gedruckt.

Das Aussehen folgt dem Zielentwurf mit den fünf Änderungen vom 23.12.2026, die Liste steht in der
[README des Zielentwurfs](https://github.com/dragondiver/kuechen-display/blob/main/gehaeuse/zielentwurf/README.md#änderungen-vom-23122026).

## Dateien

| Datei | Inhalt |
|---|---|
| `gehaeuse/aufbau/teile.py` | Maße, Teile, Druckplatten und Montagewege |
| `docs/entwuerfe/aufbau/teile.js` | vom Skript erzeugt (2,6 MB), nicht von Hand ändern. Auch die [Projektseite](projektseite.md) lädt diese Datei |
| `docs/entwuerfe/aufbau/schritte.js` | Texte, Dauer, Blickwinkel, Stand je Schritt und die Liste der offenen Punkte |
| `docs/entwuerfe/aufbau/aufbau.js` | zeichnet die Animation, dazu Kabel, Drucker und Küche |
| `docs/entwuerfe/aufbau/index.html` | Seite und Gestaltung |

## Teile ändern

Voraussetzung ist `uv`. Dazu müssen drei Druckdateien lokal liegen, sie sind nicht im Git:

- `sockel.stl` und `leiste.stl` in `gehaeuse/renders/tischstaender/`, siehe [Tischständer](tischstaender.md)
- `kamera_probe.stl` in `gehaeuse/probe/ausgabe/`, siehe [Probestück Kamera](probestueck-kamera.md)

Fehlt eine davon, hält das Skript an und nennt sie.

1. Maße in `gehaeuse/aufbau/teile.py` ändern.
2. Im Wurzelverzeichnis des Repos ausführen, dauert etwa 30 Sekunden:

   ```bash
   uv run --with build123d --with trimesh --with manifold3d python gehaeuse/aufbau/teile.py
   ```

3. Die Ausgabe lesen. In Ordnung ist sie, wenn am Ende `keine Kollision auf den Montagewegen, alle Schrauben erreichbar`
   steht. Sonst nennt sie bei einer Kollision die zwei Teile, das Volumen der Überschneidung und die Stelle auf dem
   Weg, bei einer Schraube den freien Platz und das Teil, das im Weg ist.

Mit `--ohne-pruefung` am Ende des Befehls entfallen beide Prüfungen.

## Was geprüft wird

Jeder Montageweg wird an 25 Stellen auf Überschneidungen gerechnet, ein Weg mit mehreren Abschnitten an 25 Stellen
je Abschnitt. Kommt ein Einsatz oder eine Schraube
vor, sind 150 mm³ erlaubt, weil Gewinde im Kernloch sitzen. Das Skript prüft auch, ob jede Platte aufs Bett passt.

An jeder Schraube müssen hinter dem Kopf 100 mm für einen 8 mm dicken Schraubendreher frei sein, und zwar in dem
Schritt, in dem sie eingedreht wird.

Nicht geprüft werden Druckbarkeit, Festigkeit, Toleranzen und Kabelwege.

## Schritte und Texte ändern

`schritte.js` bearbeiten, der Kopf der Datei erklärt die Felder. Der `stand` eines Schritts ist `fertig`,
`fest`, `plan` (Vorschlag) oder `offen`. Wird etwas in einem Issue entschieden, hier nachziehen.

## Ansehen

```bash
python3 -m http.server 8791 --bind 127.0.0.1 --directory docs/entwuerfe/aufbau
```

Dann <http://localhost:8791> öffnen. three.js und die Schrift kommen aus dem Netz.
