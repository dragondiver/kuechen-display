# Probe fürs Aktivierungswort „Hey Elektra“

Stand 06.12.2026. Alle Messungen und Festlegungen stehen in [#111](https://github.com/dragondiver/kuechen-display/issues/111).

Diese Seite beschreibt die Werkzeuge, mit denen sich das Aktivierungswort prüfen lässt: Rufe am Küchen-Display aufnehmen, mit Hark zählen und Hark live am Mikrofon hören lassen. Der Einbau läuft seit 06.12.2026 im Küchen-Dienst und steht in [Stimme auf dem Display](stimme-und-geste.html#aktivierungswort-hey-elektra).

## Was entschieden ist

- Das Wort ist „Hey Elektra“. Florian hat das am 29.11.2026 festgelegt und am 06.12.2026 bestätigt.
- Den Erkenner liefert [Hark](https://github.com/pioborgelt/hark), Version v0.6.0-alpha (Commit `7c225e92b09c74ee508ae8ef543716b806be3cad`). Suchwort „Hey Elektra“, Sprache `de`, Stufe `balanced`. Die Messungen auf dieser Seite sind von v0.5, soweit nichts anderes dabeisteht.
- Hark hört auf Kanal 1 des XVF3800. Das Gespräch mit der Bridge bleibt auf Kanal 0.
- Das bloße Wort „Elektra“ war mit v0.5 aus 3 m zu unsicher, live trafen 3 von 10 Rufen. Mit v0.6 waren es am 01.01.2027 zehn von zehn. Ob es bei Gesprächen falsch auslöst, misst die [stille Probe](stimme-und-geste.html#stille-probe-für-elektra-ohne-hey).
- Vosk bleibt für „Weiter“ und „Zurück“ (#89). openWakeWord mit eigenem Modell und Porcupine sind raus.

Der Schalter im Dienst heißt `AKTIVIERUNG=an|aus`. Er steht in `pi/dienst/kuechen-dienst.service`. Wie er sich umlegen lässt, steht im Abschnitt „Aktivierungswort „Hey Elektra““ von [Stimme auf dem Display](stimme-und-geste.html#aktivierungswort-hey-elektra).

## Welches Werkzeug läuft wo

| Werkzeug | macht | läuft auf |
|---|---|---|
| `pi/werkzeuge/weckwort_probe.py rufe ORDNER` | nimmt einzelne Rufe auf, jeden nach einem Ton | Pi |
| `pi/werkzeuge/weckwort_probe.py abend ORDNER` | nimmt den Raum ohne Ruf auf, in Stücken von 10 Minuten | Pi |
| `werkzeuge/weckwort/zaehle.py ORDNER` | zählt Aufnahmen mit Hark, auf Wunsch auch mit Vosk und openWakeWord | Mac |
| `werkzeuge/weckwort/ablenk.py ORDNER` | zählt, wie oft die Vosk-Grammatik für „Weiter“/„Zurück“ bei fremden Rufen blättern würde, mit `--synthetisch` (Mac-Stimme Anna) oder `--eigene ORDNER` (echte Rufe `weiter-*.wav`, `zurueck-*.wav`) als Gegenprobe | Mac |
| `pi/werkzeuge/hark_pi.py` | zählt Aufnahmen mit Hark, misst Rechenzeit und Speicher | Pi |
| `pi/werkzeuge/hark_live.sh` | lässt Hark live am Mikrofon hören | Pi |

Die Aufnahmen liegen auf dem Pi und auf dem Mac je unter `~/weckwort-probe`. Auf dem Mac gehören auch das venv und das Vosk-Modell dorthin. Nichts davon kommt ins Git.

## Vorher wissen

- Während einer Aufnahme und während eines Live-Laufs ist der Küchen-Dienst aus. Er hält das Mikrofon fest, zwei Programme können es nicht gleichzeitig lesen. Die Werkzeuge halten ihn an und starten ihn danach wieder, auch nach Strg-C. Während dieser Zeit zeigt das Display das letzte Bild, und Elektra hört nicht zu.
- Bricht die ssh-Sitzung mitten im Lauf ab, oder wird ein Werkzeug mit `kill` beendet, bleibt der Dienst aus. Dann starte ihn von Hand:

  ```bash
  ssh kuechen-display.local 'sudo systemctl start kuechen-dienst'
  ```

- Hark ist Alpha. Der Code steht unter MIT, die Gewichte unter CC BY-NC 4.0. Für den privaten Gebrauch ist das frei.
- Aufnahmen aus der Küche enthalten Gespräche der Familie. Sie bleiben auf Pi und Mac.

## Aufnehmen

Das Werkzeug muss auf dem Pi liegen. `pi/push.sh` spiegelt `pi/werkzeuge/` nach `~/kuechen-display/werkzeuge/` und startet den Dienst neu. Ohne Neustart geht eine einzelne Datei:

```bash
scp pi/werkzeuge/weckwort_probe.py kuechen-display.local:kuechen-display/werkzeuge/
```

Aufnehmen braucht auf dem Pi nur die Standardbibliothek. Vor jedem Ruf kommt ein kurzer Ton aus dem Lautsprecher. Sage danach einmal „Hey Elektra“, in normaler Lautstärke. Ohne `--anzahl` sind es 20 Rufe von je 4 Sekunden (`--sekunden` ändert die Länge).

```bash
ssh -t kuechen-display.local 'python3 kuechen-display/werkzeuge/weckwort_probe.py rufe weckwort-probe/hey-elektra-fern --anzahl 10'
```

Nach jedem Ruf steht die Spitze in dB in der Zeile. Werte unter −50 dB heißen, dass kaum Ton ankam. Das Werkzeug warnt am Ende. Kommt kein Ton aus dem Lautsprecher, meldet es das und macht ohne Ton weiter.

### Kanäle

Der XVF3800 liefert mit der 6-Kanal-Firmware sechs Kanäle (laut [Seeed-Wiki](https://wiki.seeedstudio.com/respeaker_xvf3800_introduction/)):

| Kanal | Inhalt | Wofür |
|---|---|---|
| 0 | aufbereitetes Audio (Conference) | Gespräch mit der Bridge; für Erkenner der schlechteste Kanal |
| 1 | aufbereitetes Audio (ASR) | Hark im Küchen-Dienst |
| 2 bis 5 | rohe Mikrofone 0 bis 3, ohne Echounterdrückung | zum Vergleichen |

Ohne Option speichert `rufe` nur Kanal 0. Das ist nicht der Kanal, den Hark im Dienst hört. Um Hark zu prüfen, nimm mit `--alle-kanaele` auf:

```bash
ssh -t kuechen-display.local 'python3 kuechen-display/werkzeuge/weckwort_probe.py rufe weckwort-probe/hey-elektra-fern-6k --anzahl 10 --alle-kanaele'
```

Es entsteht ein Ordner je Kanal, in jedem dieselben Dateinamen:

```
hey-elektra-fern-6k/kanal-0/ruf-01.wav … ruf-10.wav
hey-elektra-fern-6k/kanal-1/ruf-01.wav … ruf-10.wav
…
hey-elektra-fern-6k/kanal-5/ruf-01.wav … ruf-10.wav
```

Die sechs Dateien eines Rufs stammen aus demselben arecord-Lauf und liegen probengenau übereinander. Die Proben werden unverändert gespeichert, ohne Verstärkung. Die rohen Kanäle 2 bis 5 sind deutlich leiser. Das ist so gewollt. Die Spitze in der Zeile nach jedem Ruf gehört zu Kanal 0.

### Raum ohne Ruf

`abend` nimmt den Raum ohne Ruf auf, mit Gespräch, Kochen, Musik oder Fernseher. Es ist das Werkzeug für den Fehlauslöser-Test, der noch offen ist. Drei Stunden sind rund 350 MB. Der Dienst ist die ganze Zeit aus, und die ssh-Sitzung muss offen bleiben. Strg-C hört früher auf, die fertigen Stücke bleiben.

```bash
ssh -t kuechen-display.local 'python3 kuechen-display/werkzeuge/weckwort_probe.py abend weckwort-probe/abend --stunden 3'
```

`abend` speichert nur Kanal 0, 16 kHz, mono. Hark hört im Dienst auf Kanal 1. Die Aufnahme zeigt also, wie Hark auf dem schlechtesten Kanal reagiert, nicht wie im Dienst.

## Zählen auf dem Mac

`zaehle.py` zählt einen Aufnahme-Ordner und gibt eine Markdown-Tabelle aus. Hat der Ordner Unterordner `kanal-0` bis `kanal-5`, gibt es eine Zeile je Kanal.

### Zwei Zählweisen

Hark arbeitet mit einem Strom. Was vorher im Strom lag, beeinflusst das Ergebnis. Deshalb zählt `zaehle.py` auf zwei Arten:

- einzeln: Jede Datei läuft in einem frischen Strom, mit 0,5 s Nullen davor und 1,5 s Nullen danach.
- durchgehend: Alle Dateien eines Ordners laufen hintereinander durch einen Strom. Das ist die strengere Zählweise. Ein Ruf zählt, wenn ein Treffer in seine Datei fällt oder bis 0,3 s nach ihrem Ende.

Beide Zahlen stehen nebeneinander. In der Tabelle trägt die Spalte der durchgehenden Zählweise den Kopf „Strom“, wie in den Kommentaren von #111. Der Dienst setzt den Hark-Strom nach einem Treffer zurück (`pi/dienst/aktivierung.py`). Live am Mikrofon (Kanal 1, etwa 3 m) trafen 9 von 10 Rufe, siehe „Gemessen und nicht gemessen“.

### Einrichten

Der Mac braucht Colima mit Docker. Hark läuft im Container, ohne Netz, und die Aufnahmen sind nur lesbar eingebunden.

```bash
colima start
```

Das Image kommt über seinen Digest und bekommt ein lokales Tag. So bleibt die Version festgelegt. Der Digest gehört zu v0.5.0-alpha. Das Image trägt diese Version als Label.

```bash
docker pull ghcr.io/pioborgelt/hark@sha256:93eeba62bb47ef998638fd9e078d8d608b5e552b321b643fa7a4061aed0b5614
docker tag ghcr.io/pioborgelt/hark@sha256:93eeba62bb47ef998638fd9e078d8d608b5e552b321b643fa7a4061aed0b5614 hark:v0.5.0
```

Die Gewichte (47 MB) liegen im Docker-Volume `hark-data-v5`. Beim ersten Mal lädt Hark sie aus dem Netz, zuerst von Hugging Face (`Pioborgelt/hark`), danach von den GitHub-Releases. Hark prüft jede Datei gegen eine feste SHA-256-Summe (`hark/v5_runtime.py` im Image). Auf dem Pi lädt `pi/install-kiosk.sh` die Gewichte genauso vor und meldet eine falsche Prüfsumme. `zaehle.py` läuft mit `--network none` und kann das nicht. Deshalb läuft der erste Start einmal ohne diese Sperre:

```bash
docker run --rm --entrypoint python -v hark-data-v5:/data hark:v0.5.0 -c "from hark import streaming as s; s.HarkEngine(threads=2).enroll('Hey Elektra', language='de'); print('fertig')"
```

Aufnahmen vom Pi holen:

```bash
rsync -a kuechen-display.local:weckwort-probe/ ~/weckwort-probe/
```

Für Hark allein ist das genug. Vosk und openWakeWord liefern nur Vergleichszahlen (`--vosk`, `--oww`). Dafür braucht es ein venv im Aufnahmen-Ordner und für Vosk das Modell:

```bash
cd ~/weckwort-probe
uv venv --python 3.13 venv
uv pip install --python venv/bin/python vosk==0.3.44
curl -LO https://alphacephei.com/vosk/models/vosk-model-small-de-0.15.zip
mkdir -p vosk-modell && unzip -q vosk-model-small-de-0.15.zip -d vosk-modell
```

Für `--oww` kommt openWakeWord dazu: `uv pip install --python venv/bin/python --no-deps openwakeword==0.6.0` und dann `uv pip install --python venv/bin/python onnxruntime numpy scipy scikit-learn tqdm requests`. Die fertigen Modelle holt `import openwakeword.utils as u; u.download_models(['alexa'])`.

### Aufruf

```bash
~/weckwort-probe/venv/bin/python ~/Development/kuechen-display/werkzeuge/weckwort/zaehle.py hey-elektra-fern-6k --vosk ""
```

Die Ordnernamen gelten relativ zum Aufnahmen-Ordner. Der Standard ist `~/weckwort-probe`. Einen anderen Ordner nennt `--aufnahmen PFAD` oder die Umgebungsvariable `WECKWORT_AUFNAHMEN`. Das Skript und der Aufnahmen-Ordner müssen unter `$HOME` liegen, sonst sieht Colima sie nicht.

Ergebnis (Hark v0.5, „Hey Elektra“, `balanced`, 06.12.2026):

```text
| Ordner | Rufe | Hark v5 „Hey Elektra“ einzeln | Hark v5 „Hey Elektra“ Strom |
|---|---|---|---|
| hey-elektra-fern-6k/kanal-0 | 10 | 8 | 8 |
| hey-elektra-fern-6k/kanal-1 | 10 | 10 | 9 |
| hey-elektra-fern-6k/kanal-2 | 10 | 10 | 10 |
| hey-elektra-fern-6k/kanal-3 | 10 | 9 | 9 |
| hey-elektra-fern-6k/kanal-4 | 10 | 10 | 9 |
| hey-elektra-fern-6k/kanal-5 | 10 | 10 | 9 |
```

Die wichtigsten Optionen:

| Option | Wirkung |
|---|---|
| `--hark "Hey Elektra,Elektra"` | Suchwörter für Hark, durch Komma getrennt. Standard ist „Hey Elektra“. Mit `""` fällt Hark weg. |
| `--stufe sensitive` | Hark-Stufe, Standard `balanced`. |
| `--hark-version v4` | nur für alte Vergleiche: das Hark v0.4. Es braucht das Image `hark:v0.4.0` und das Volume `hark-data-v4` (Anlegen siehe unten). |
| `--vosk "hey electra"` | zählt mit Vosk, unverändert und auf −6 dB Spitze angehoben. Das ist der Standard, `""` lässt Vosk weg. |
| `--oww alexa` | zählt mit einem fertigen openWakeWord-Modell oder mit `PFAD.onnx`, ab `--schwelle` (Standard 0,5) |
| `--aufnahmen`, `--vosk-modell`, `--oww-modelle` | andere Orte als die Standardorte im Aufnahmen-Ordner |

Für `--hark-version v4` lege das Image wie oben an: `docker pull` mit dem Digest `sha256:39dea36d21bb653c15c7b888db7a4df93ca700587a47a3fee0442d264bac5778` aus `ghcr.io/pioborgelt/hark` (am 06.12.2026 auf ghcr abrufbar), dann `docker tag` mit `hark:v0.4.0`. Starte danach einmal ohne Netzsperre, damit die Gewichte in `hark-data-v4` landen. `docker image inspect hark:v0.4.0` zeigt den Digest und das Label `v0.4.0-alpha`. Dieser Weg ist für v0.4 nicht neu ausgeführt.

Die Tabelle zählt Rufe, also Dateien mit mindestens einem Treffer. Wie oft Hark in einer langen Aufnahme auslöst, sagt sie nicht. Für die Abendaufnahme (Stücke von 10 Minuten) taugt sie deshalb nur grob.

Bei einer neuen Hark-Version lohnt es sich, die vorhandenen Aufnahmen neu zu zählen. Beginne mit dem bloßen „Elektra“ (`elektra-fern-6k`, `studio-nah`, `studio-fern`). Nimm danach „Hey Elektra“ (`hey-elektra-fern-6k`).

## Zählen und Hören auf dem Pi

Hark läuft auf dem Pi in einem eigenen venv neben dem Küchen-Dienst. Der Dienst und sein venv bleiben unberührt.

```bash
ssh kuechen-display.local 'python3 -m venv ~/hark5-venv && ~/hark5-venv/bin/pip install "hark-ww @ git+https://github.com/pioborgelt/hark.git@v0.5.0-alpha"'
```

Der Dienst nutzt v0.6 mit eigenem Gewichte-Ordner. Wer v0.6 von Hand startet, setzt davor `HARK_CACHE_DIR=~/.cache/hark-v06`, sonst überschreibt es die Gewichte von v0.5 in `~/.cache/hark`. Nach `pi/push.sh` liegen die Werkzeuge unter `~/kuechen-display/werkzeuge/`.

### Zählen

`hark_pi.py` zählt dieselben zwei Zählweisen wie `zaehle.py` und misst dazu Rechenzeit und Speicher. Es läuft, während der Dienst läuft.

```bash
ssh kuechen-display.local 'cd weckwort-probe && ~/hark5-venv/bin/python ~/kuechen-display/werkzeuge/hark_pi.py "Hey Elektra" hey-elektra-fern-6k/kanal-1 hey-elektra-nah'
```

Je Ordner steht eine Zeile mit „einzeln“ und „Strom“ (die durchgehende Zählweise) und der Last als Anteil eines Kerns. Am Ende folgen 60 Sekunden Rauschen (Last in Ruhe) und der höchste Speicherstand des Prozesses.

### Live hören

`hark_live.sh` hält den Dienst an, liest alle sechs Kanäle mit arecord und gibt einen davon an Hark. Danach startet es den Dienst wieder, auch nach Strg-C oder wenn die ssh-Verbindung abreißt. Dafür ruft es `sudo systemctl` auf, deshalb `ssh -t`.

```bash
ssh -t kuechen-display.local 'kuechen-display/werkzeuge/hark_live.sh --kanal 1 --anzahl 10 --abstand 5'
```

Vor jedem Ruf kommt ein Ton, nach einem Treffer ein höherer Doppelton. Am Ende steht, wie viele Rufe erkannt wurden und wie hoch die Last war. Die Optionen:

| Option | Wirkung |
|---|---|
| `--kanal N` | welcher Kanal an Hark geht, Standard 1 |
| `--wort "Hey Elektra"` | Suchwort |
| `--frei SEKUNDEN` | ohne Töne zuhören, selbst rufen und mitzählen |
| `--takt SEKUNDEN` | mit `--frei`: alle so viele Sekunden ein Startton |
| `--mitschnitt DATEI.wav` | mit `--frei`: alle sechs Kanäle nebenher sichern, zum Nachzählen am Mac |
| `--kein-doppelton` | nach einem Treffer keinen Ton spielen |
| `--ohne-reset`, `--ohne-ruhe-reset` | den Strom nach einem Treffer oder in Ruhe nicht zurücksetzen |

Das Skript setzt den Strom nach jedem Treffer zurück und in Ruhe alle zwei Sekunden. Das ist die Abhilfe für einen Fehler in Hark v0.4, der Rufe überhörte (#111, 29.11.2026). Der Dienst setzt nach einem Treffer zurück, nicht nach Zeit. `HARK_VENV=PFAD` wählt ein anderes venv.

## Früher: openWakeWord

Die Probe begann am 22.11.2026 mit einem eigenen openWakeWord-Modell für „Elektra“, trainiert im Colab-Notebook. Das Modell erkannte Florians Rufe nicht, 0 von 20 aus 1 m und aus 3 m. Mac-Stimmen erkannte es (6 von 6 englische Stimmen). Auch Florians englisch gesprochenes „Electra“ blieb bei 0 von 5. Das fertige Modell „hey jarvis“ traf dagegen 4 von 5. Der Tonweg war also nicht schuld.

Danach kamen Porcupine (die kostenlose Stufe gibt es seit 30.06.2026 nicht mehr), Vosk (trifft „electra“, löst aber zu oft falsch aus) und Hark. Die Zahlen stehen in den Kommentaren von #111. Die frühere Anleitung liegt in der Git-Historie (`git log -p -- docs/weckwort-probe.md`).

`weckwort_probe.py zaehlen MODELL` gibt es noch. Es zählt ein openWakeWord-Modell über die Aufnahmen und hat Tests (`pi/werkzeuge/test_weckwort_probe.py`).

## Gemessen und nicht gemessen

Gemessen im Studio, je ein Durchgang. Die Rufe sind Florians Stimme. Für die Fehlauslöser kommen zehn Sätze mit der Mac-Stimme Anna dazu, die übrigen Gegenproben (Alexa, Hey Jarvis, Electra englisch) sind Aufnahmen von Florian. Quelle sind die Kommentare in #111 vom 06.12.2026.

- Aufnahmen aus 3 m, „Hey Elektra“, Hark v0.5 auf dem Mac, einzeln / durchgehend: Kanal 0 8 / 8, Kanal 1 10 / 9, Kanal 2 10 / 10, Kanal 3 9 / 9, Kanal 4 10 / 9, Kanal 5 10 / 9. Aus 1 m (`hey-elektra-nah`): 9 / 9.
- Hark v0.5 auf dem Pi hat dieselben Trefferzahlen wie auf dem Mac. Speicher des Prozesses 168 MB, Laden 1,0 s, in Ruhe 2 % eines Kerns, beim Zählen der Rufe 8 bis 11 %. Der längste 80-ms-Schritt dauerte 83 bis 104 ms. Er entsteht nur, wenn die zweite Stufe einen Kandidaten prüft. Die Temperatur stieg von 49 auf 53 °C, `throttled=0x0`.
- Live am XVF3800 auf Kanal 1, etwa 3 m, Abstand 5 s: „Hey Elektra“ 9 von 10, bloßes „Elektra“ 3 von 10.
- Fehlauslöser auf Aufnahmen: In zehn deutschen Sätzen (Mac-Stimme Anna) löst „Hey Elektra“ zweimal aus („Der Elektriker kommt morgen um zehn“, „Die Elektrik im Keller ist alt“). Auf „Alexa“ (6 Kanäle mal 10 Rufe) und auf „Hey Jarvis“ (5 Rufe) löst es nicht aus. Auf die 5 Rufe „Electra“ englisch löst es zweimal aus.
- Im Dienst am 06.12.2026: vier Rufe „Hey Elektra“, jeder mit Gruß.
- Im Dienst vom 21.12.2026, 18 Uhr, bis 28.12.2026 (#211): 36 Treffer mit der Schwelle 1,5. Nach 30 davon sprach niemand (Werte 1,51 bis 2,90). Die sechs Treffer mit Gespräch lagen bei 2,80, 3,27, 3,49, 5,50, 5,67 und 7,50. Seitdem gilt im Dienst die Schwelle 3,0.
- Beide Schwellen auf dem Pi, mit der Hülle aus `pi/dienst/aktivierung.py` (Rahmen zu 60 ms, Zurücksetzen nach jedem Treffer): zehn Rufe hintereinander, dazwischen 3 s und 4,6 s Raumrauschen. Aus 3 m auf Kanal 1 bei beiden Schwellen 9 und 9 von 10, aus 1 m 9 und 10 mit 1,5 gegen 9 und 9 mit 3,0.
- Hark meldet manche Rufe erst schwach und kurz danach stark, etwa 1,70 und dann 4,66. Die Schwelle muss deshalb in Hark stehen. Ein Filter nach dem Treffer verliert solche Rufe, weil der Strom dann schon zurückgesetzt ist.

Nicht gemessen und in #111 offen:

- Fehlauslöser über einen Abend mit Gespräch, Musik und Fernseher. Elektriker, Elektrik und Elektronik bleiben ein Risiko.
- Ob Kanal 1 die Echounterdrückung hat. Das betrifft das Hineinrufen, während das Display spricht.
- Eine zweite Stimme: Karin mit „Hey Elektra“ am Board.
- Dauerbetrieb über Stunden.
