# Druckprüfung vor dem Druck

Vor jedem Druck eines Gehäuseteils läuft die Druckprüfung von text-to-cad (`cad step dfm`)
über die STEP-Datei. Sie sucht Stellen, die eine 0,4-mm-Düse auf dem A1 nicht sauber druckt.
Die Prüfung läuft von Hand, nicht in der CI: Beim ersten Lauf lädt cad einen CAD-Kernel samt
Python-Umgebung nach `~/.cache/cad`, das sind etwa 0,7 bis 0,9 GB.

Das Skript `gehaeuse/druckpruefung.sh` ruft cad immer in derselben Version 0.11.22 über `uvx`
auf. Nichts wird global installiert, kein Plugin, kein Installer. Die Telemetrie von cad ist aus.

## Voraussetzung

`uv` ist installiert (`uv --version`). Python 3.14 holt `uvx` beim ersten Lauf selbst.

## Prüfen

1. STEP erzeugen. Für das Kamera-Probestück:

   ```bash
   uv run --with build123d --with pyvista --with pillow python gehaeuse/probe/kamera_probe.py
   ```

   Das Skript schreibt `gehaeuse/probe/ausgabe/kamera_probe.step`.

2. Prüfung laufen lassen:

   ```bash
   gehaeuse/druckpruefung.sh gehaeuse/probe/ausgabe/kamera_probe.step
   ```

   Mehrere Teile gehen in einem Aufruf: `gehaeuse/druckpruefung.sh a.step b.step`.
   Der erste Lauf dauert einige Minuten wegen des Downloads, danach Sekunden.

3. Ergebnis lesen. Die letzte Zeile pro Datei beginnt mit `OK`, `FAILED` oder `NOT CHECKED`.
   Das Skript endet mit demselben Status: 0 OK, 1 FAILED, 3 NOT CHECKED. Jeder Befund nennt
   eine Fläche oder Kante (`COMPOUND/face 8`) und das gemessene Maß.

Jeder neue Befund wird angesehen, bevor gedruckt wird. Ist er gewollt, kommt er mit Begründung
in das Issue des Teils und in die Liste unten.

Die Befunde am [Probestück Mikrofonleiste](probestueck-mikrofonleiste.md) stehen in dessen
Anleitung.

## Was die Prüfung sieht

Geprüft wird für FDM mit Bauraum 256 × 256 × 256 mm, Düse 0,4 mm und Schicht 0,2 mm:

- Überhänge flacher als 45°, die Stützen bräuchten
- Wände unter zwei Düsenbahnen, also unter 0,8 mm
- Brücken
- Messerkanten, also spitze Kanten unter 45°
- ob das Teil in den Bauraum passt

## Was sie nicht sieht

- Festigkeit. Die Stütze, die am 28.11.2026 abbrach, war druckbar und wird nicht gemeldet.
- Passungen nach dem Druck: ob Glas, Kamera oder Schrauben wirklich passen.
- Gewindeeinsätze und selbstschneidende Schrauben.
- Wie das Teil auf dem Bett liegt. Die Prüfung nimmt die Lage aus der STEP-Datei.

## Bekannte Befunde am Kamera-Probestück

Diese beiden meldet die Prüfung am Probestück, sie bleiben stehen:

- `printing.wall_supported`, 0,55 mm: Linsenloch zur Glastasche. Bewusst so, die Linsenmitte
  134,0 mm ist in [#6](https://github.com/dragondiver/kuechen-display/issues/6) festgelegt.
- `printing.wall_unsupported`, 0,74 mm: Fase vorn am Linsenloch gegen die 1-mm-Lippe. Bleibt
  so, entschieden am 06.12.2026 in #6.

Der Freistich hinter dem Loch ist zur Glastasche hin offen (Entscheidung vom 06.12.2026 in #6).
Bis dahin stand dort ein Steg von 0,1 mm. Diese Regel prüft auch das Probestück-Skript selbst.

## Version wechseln

Die Version steht oben in `gehaeuse/druckpruefung.sh` (`CAD_VERSION`). Gewechselt wird erst,
wenn der Unterschied zur alten Version durchgesehen ist, vor allem Telemetrie und Server.

## Was das Skript sonst tut

- Es setzt `DO_NOT_TRACK=1` und `CAD_TELEMETRY=0` und ruft vor der ersten Prüfung
  `cad telemetry off` auf. Der Sender von cad liest nur die Einstellungsdatei, nicht die Umgebung.
- Einstellungen und Zustand liegen in `~/.local/state/kuechen-display/cad`
  (oder unter `$XDG_STATE_HOME`).
- Es startet den lokalen Server von cad mit `cad server start` und hält ihn am Ende wieder an,
  auch wenn die Prüfung abbricht.

## Aufräumen

Wenn die Prüfung länger nicht gebraucht wird:

```bash
rm -rf ~/.cache/cad
```

```bash
rm -rf "${XDG_STATE_HOME:-$HOME/.local/state}/kuechen-display/cad"
```

Nach `cad server stop` kann ein leerer Ordner `/tmp/cad-<uid>/` übrig bleiben. Das ist der Socket-Ordner des Servers, er liegt nicht im `CAD_STATE_DIR`. Er darf weg.

Das Paket cad liegt zusätzlich im Cache von uv, Python 3.14 bei den Python-Versionen von uv.
Wer auch das entfernen will:

```bash
uv cache clean cad
```

```bash
uv python uninstall 3.14
```

Den zweiten Befehl nur, wenn sonst nichts Python 3.14 aus uv braucht.
