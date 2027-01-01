# Probestück für die Mikrofonleiste

Ein Ausschnitt der Oberseite (142 × 28 mm) mit der Tasche für die ReSpeaker-Leiste, dazu ein
Bügel in drei Stempelhöhen. Damit lässt sich vor dem Gehäusedruck probieren, ob die Leiste auf
den Stiften sitzt und wie stark die Dichtungen gepresst werden. Aufbau, Messwerte und
Entscheidungen stehen in [#6](https://github.com/dragondiver/kuechen-display/issues/6)
(29.11.2026).

## Erzeugen

```bash
uv run --with build123d --with pyvista --with pillow python gehaeuse/probe/mikrofon_probe.py
```

Das Skript läuft gut eine halbe Minute und schreibt nach `gehaeuse/probe/ausgabe/`:

- `mikrofon_probe_oberseite.stl` und `.step`
- `mikrofon_probe_buegel.stl` und `.step`, alle drei Bügel nebeneinander
- Bilder: Schnitt durch einen Port, Längsschnitt, Innenansicht mit und ohne Einbauten, Ansicht
  von außen, beide Druckbetten

Geprüft werden die exportierten Dateien, auch die Seitenrichtung: Von außen gesehen, Vorderkante
zu dir, sitzt der Stift nahe MIC0 links, 23,70 mm vom linken Ende der Leiste, der andere bei
86,06 mm. Endet der Lauf mit „keine Fehler“, kann gedruckt werden.

## Drucken

| wann | Material | Dateien |
|---|---|---|
| 22.12. abends | PLA Basic schwarz | beide STL |
| 23.12. | PLA Wood, vorher 8 h bei 55 °C trocknen | nur `mikrofon_probe_oberseite.stl` |

Schichthöhe 0,2 mm, keine Stützen, Düse 0,4 mm. Die Teile liegen in den STL schon richtig:
Oberseite mit der Außenfläche auf dem Bett, Bügel mit den Stempeln nach oben. Nicht drehen und
in Bambu Studio nicht spiegeln. Die Bügel bleiben schwarz.

## Teile

- 2 ruthex-Einsätze M2,5 × 5,7
- 2 Schrauben M2,5 × 6, nie länger
- 2 Unterlegscheiben M2,5 mit 6 mm außen (DIN 125). Die große Form mit 8 mm passt nicht in die
  Senkung.
- 4 Membranen, außen 8, innen 4
- EPDM 1 mm, Locheisen 4 mm

## Zusammenbauen

1. Im Bügel liegt über jedem Durchgangsloch eine geschlossene Schicht von 0,2 mm. Mit einer
   Schraube oder einem 2,5-mm-Bohrer von Hand durchstoßen.
2. Einsätze in die Dome der Oberseite einschmelzen, bündig mit der Domfläche. Nicht tiefer als
   bündig, über dem Loch sind nur 1,3 mm bis zur Außenseite.
3. Membranen von unten auf die Haut kleben, mittig über die vier Löcher.
4. Vier Dichtungen aus EPDM schneiden, jede mit 4-mm-Loch. Außen rund oder ein Quadrat bis
   10 mm. Loch über das Loch der Membran legen.
5. Leiste einlegen: beschriftete Seite zur Haut, Buchse und Kabel nach hinten, MIC0 auf der
   Seite, die von außen gesehen links ist. Die Stifte gehen durch die Schraublöcher. Das Kabel
   läuft durch die flache Aussparung in der Hinterkante.
6. Bügel auflegen, Kerben nach vorne links. Vorne links ist innen auch auf der Oberseite
   markiert, mit einer runden Vertiefung. Liegt die Oberseite mit der Innenseite oben vor dir,
   Vorderkante zu dir, ist das die rechte Ecke.
7. Schrauben mit Scheibe handfest anziehen.

Die Kerben zeigen die Stempelhöhe:

| Kerben | Stempel | Dichtung gepresst auf | Stiftende bis Lochgrund |
|---|---|---|---|
| 1 | 3,4 mm | 0,9 mm | 0,9 mm |
| 2 | 3,6 mm | 0,7 mm | 0,7 mm |
| 3 | 3,8 mm | 0,5 mm | 0,5 mm |

## Prüfen und aufschreiben

Zuerst ohne Membranen und Dichtungen zusammenstecken, nur für die Passung. Wie stark gepresst
wird, zählt erst mit Membranen, sie tragen 0,45 mm auf.

- Passen die Stifte durch die Löcher der Platine?
- Liegt die Leiste gerade und flach?
- Zeichnet sich an allen vier Ports ein geschlossener Ring in der Dichtung ab? Besonders an den
  beiden äußeren nachsehen, die Platine wird nur an zwei Punkten gedrückt.
- Biegt sich der Bügel?
- Berührt die Buchse oder das Kabel etwas?
- Sind die Schrauben fest, bevor die Dichtung gepresst ist?
- Mit wie vielen Kerben sitzt es am besten?

Die Ergebnisse als Kommentar in #6.

## Druckprüfung

```bash
gehaeuse/druckpruefung.sh gehaeuse/probe/ausgabe/mikrofon_probe_oberseite.step gehaeuse/probe/ausgabe/mikrofon_probe_buegel.step
```

Stand 22.12.2026 enden beide Dateien mit `OK`. Die dünnste Wand der Oberseite ist die Haut mit
1,0 mm. Am Bügel bleiben diese Meldungen stehen:

- `several_solids`: drei Körper in einer Datei. Das sind die drei Bügel.
- `printing.skin_layers`, 0,2 mm, 6 Stellen: die Opferschicht über den Durchgangslöchern.
- `printing.bridge_length`, 7 mm, 6 Stellen: die Decke der Senkungen von 7 mm Durchmesser. Die
  Opferschicht schließt das Loch darin, damit die Brücke sauber wird. Ohne Stützen drucken.

Als Hinweis meldet sie außerdem `elephant_foot`: die vier Hautlöcher (2 mm) und die sechs
Senkungen liegen auf dem Bett und werden in den ersten Schichten etwas enger. Am Teil nachsehen,
ob die Hautlöcher offen sind.
