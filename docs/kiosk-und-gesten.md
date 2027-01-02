# Kiosk und Gesten auf dem Pi

Stand 17.12.2026, zu #15 (Ruhebildschirm), #2 (Gesten), #49 (Timer) und #10 (Apps). Auf dem Display läuft der
Ruhebildschirm aus Entwurf C4 im Chromium-Kiosk. Es gibt drei Seiten: Apps, Heute und Morgen/Woche. Uhr, Datum,
Wetter und Termine sind echt und kommen aus Home Assistant (`docs/datenweg.md`). Unten rechts sitzt die Figur (F2).
Ein Tipp darauf startet ein Gespräch mit Elektra (`docs/stimme-und-geste.md`). Läuft ein Timer, steht auf „Heute“
unter dem Wetter eine Karte dafür (Abschnitt „Timer“). Die Kamera läuft dauerhaft und startet mit dem Pi. Eine
Handgeste blättert die Seiten um, und die flache Hand beendet Elektras Antwort oder einen läutenden Timer.

## Was läuft

| Teil | Datei im Repo | Auf dem Pi |
|---|---|---|
| Kiosk-Seite mit Schrift | `pi/kiosk/index.html`, `pi/kiosk/schrift/` | `~/kuechen-display/kiosk/` |
| Wetterbild (W5, flach) | `docs/entwuerfe/wetter/flach/*.png` | `~/kuechen-display/kiosk/wetter/` |
| Figur (F2) | `docs/entwuerfe/figur/*-klein.png` | `~/kuechen-display/kiosk/figur/` |
| Küchen-Dienst: Seite und Ereignisse | `pi/dienst/dienst.py` | Dienst `kuechen-dienst` |
| Wetter und Termine aus Home Assistant (#58) | `pi/dienst/hass.py`, `pi/dienst/daten.py` | im Dienst `kuechen-dienst` |
| Timer: Stand und Alarm (#49) | `pi/dienst/timer.py`, Karte in `pi/kiosk/index.html` | im Dienst `kuechen-dienst` |
| Kameradienst | `pi/gesten/gesten.py`, `geste.py` | Dienst `kuechen-gesten`, läuft dauerhaft (seit 16.12.2026) |
| Rückweg-Leiste auf App-Seiten mit Mikro-Knopf (#10, #70) | `pi/kiosk-rueckweg/` | `~/kuechen-display/kiosk-rueckweg/`, siehe `docs/spotify.md` |
| Lautstärke: Schieber in der Rückweg-Leiste, Umrechnung im Dienst (#99) | `pi/kiosk-rueckweg/rueckweg.js`, `pi/dienst/lautstaerke.py` | siehe „Lautstärke“ unten |
| Lautstärke: Schieber auf den Hauptseiten neben dem Mikrofon (#103) | `pi/kiosk/index.html`, `pi/kiosk/regeln.js` | siehe „Lautstärke“ unten |
| Fensterregel und Panel (Bildschirmtastatur) | `pi/kiosk/labwc-rc.xml`, `pi/kiosk/wf-panel-pi.ini` | `~/.config/labwc/rc.xml`, `~/.config/wf-panel-pi/wf-panel-pi.ini` |
| Chromium-Autostart | `pi/kiosk/kiosk.desktop`, `pi/kiosk-start.sh` | `~/.config/autostart/kiosk.desktop`, `~/kuechen-display/kiosk-start.sh` |
| Display nach Ruhe aus (#48) | `pi/schlafen/` | Dienst `kuechen-schlafen`, siehe `docs/schlafen.md` |
| Deploy vom Mac | `pi/push.sh` | – |
| Einrichtung | `pi/install-kiosk.sh` | `~/kuechen-display/install-kiosk.sh` |

Der Küchen-Dienst liefert die Seite auf `http://localhost:8080/` aus (nur lokal erreichbar) und
schickt ihr Ereignisse als Server-Sent Events an `/ereignisse`. Der Kameradienst liest die Kamera,
findet mit MediaPipe die Hände und schickt erkannte Gesten per POST an den Küchen-Dienst
(`/geste`, `/hand`, mit dem Header `X-Kuechen: 1`, sonst antwortet der Dienst 403; das gilt auch für `/hinweis`, `/messung` und `/weg`). Bilder verlassen das Gerät nicht und werden nicht gespeichert.

## Gesten

Festlegung in #2:

| Geste | Wirkung |
|---|---|
| Hand zügig quer wischen, nach links | nächste Seite rechts (Heute → Morgen) |
| nach rechts | Seite links (Heute → Apps) |
| flache Hand, Finger nach oben, ca. 0,6 s ruhig | Stopp: Elektra hört auf zu sprechen; läutet ein Timer, beendet sie zuerst den Alarm (#49) |

Bei offenem Rezept blättert das Wischen die Schritte statt der Seiten (`docs/stimme-und-geste.md`,
„Gesten blättern das Rezept“).

So entscheidet der Code (Schwellen oben in `pi/gesten/geste.py`, Tests in `test_geste.py`):

- **Welche Hand:** Die Kamera sucht bis zu zwei Hände und nimmt die höher gehaltene. Mit nur einer
  gesuchten Hand blieb sie an der Hand hängen, die auf dem Tisch lag.
- **Nur nahe Hände:** Eine Hand mit Handgröße unter 0,15 (mittlerer Abstand Handgelenk zu Fingeransätzen,
  in Bildhöhen) zählt nicht, auch wenn sie höher hängt als die nahe. Einstellbar mit `GESTEN_HAND_MIN`.
- **Wischen:** 0,28 Bildbreiten quer in höchstens 0,25 s, also gut 1,1 Bildbreiten/s. Das Ausholen
  vor dem Wischen ist langsamer und zählt nicht. Nach jeder Geste 1,2 s Pause.
- **Flache Hand:** eigene Regel aus den 21 Handpunkten, nicht MediaPipes „Open_Palm“. Jede der vier
  Fingerspitzen ist mindestens 1,45-mal so weit vom Handgelenk entfernt wie ihr Fingeransatz, und
  der Mittelfinger zeigt nach oben (Richtungswert ab 0,7).
- **Stopp nach dem Wischen:** Bis 2,0 s nach einem Wischen gibt es keinen Stopp, und das 0,6-s-Halten
  beginnt erst danach. Eine Hand, die zwischen zwei Wischern kurz flach innehält, stoppt also nichts. Ein
  gewollter Stopp direkt nach dem Wischen braucht dafür gut 2,6 s.
- Die Kamera nimmt den Sensormodus 2304 × 1296 und damit den vollen Weitwinkel. Ohne Vorgabe wählt
  libcamera 1536 × 864, beim IMX708 ein Ausschnitt aus der Mitte.
- Kabel nach unten ist der Normalfall. Mit `KAMERA_KOPFUEBER=1` dreht der Dienst das Bild um 180°.

## Einrichten oder aktualisieren

```bash
pi/push.sh
```

Siehe `docs/deploy.md`. Die erste Einrichtung (Token, Gerätewerte der Bridge) steht in
`docs/stimme-und-geste.md`.

## Lautstärke

Seit 22.11.2026 (#99). In der Rückweg-Leiste sitzt rechts vom Mikro-Knopf ein Schieber. Er ist eine
Übergangslösung, bis ein Drehregler in der Gehäusefront sitzt. Er gibt es nur dort, wo die Leiste ist, also in den Apps (`https`-Seiten). Auf den Hauptseiten des Kiosks
gibt es keine Leiste (dort hängt das Mikrofon an der Figur); dort sitzt seit #103 ein eigener Schieber,
siehe unten.

Die Stellung des Schiebers geht von 0 bis 100. 0 ist stumm, 1 bis 100 werden linear auf 35 bis 100 %
PipeWire umgerechnet. Der Grund steht im Tischtest vom 22.11.2026 (#18): PipeWire rechnet kubisch auf den
ALSA-Regler um. 15 % sind stumm, 30 % sind -31 dB, 60 % -13 dB, 100 % 0 dB. Unter 35 % gäbe es nichts
Hörbares. Die Umrechnung steht in `pi/dienst/lautstaerke.py` (`pipewire_anteil`, mit Tests) und gilt für
jeden Weg:

- Der Schieber schickt `POST /lautstaerke` mit `{"wert": 0..100}` (Header `X-Kuechen: 1` wie bei
  `/tipp`, sonst 403). Keine Zahl, keine ganze Zahl oder außerhalb von 0 bis 100 gibt 400 und ändert nichts.
- Der Bridge-Befehl `lautstaerke` (rundfunk) geht durch dieselbe Funktion (`lautstaerke()` in
  `dienst.py`). Sein Wertebereich bleibt 0 bis 100, nur die Bedeutung hat sich geändert: Früher war
  `wert` der PipeWire-Anteil in Prozent, jetzt ist es die Stellung des Schiebers.
- Der Schieber zeigt, was der Dienst meldet (`lautstaerke` in `GET /lage`, das die Leiste jede Sekunde
  holt). Stellt Elektra über die Bridge um, zieht der Schieber nach. Beim Ziehen und anderthalb Sekunden
  danach gilt der eigene Wert.
- Der Dienst meldet jede Änderung auch an die Bridge (`{"type":"lautstaerke","wert":N}`), und das hallo
  beim Verbinden trägt die Stellung (#105, Einzelheiten in `docs/stimme-und-geste.md`). Die Bridge setzt
  beim Verbinden deshalb keine eigene Lautstärke mehr.

Der Dienst merkt sich die Stellung in `~/.config/kuechen-display/lautstaerke` (anderer Ort:
`LAUTSTAERKE_DATEI`) und stellt sie beim Start wieder ein. Fehlt die Datei oder ist ihr Inhalt keine Zahl
von 0 bis 100, gilt 60. PipeWire läuft beim Systemstart oft noch nicht, deshalb versucht der Dienst es bis
zu 30-mal im Abstand von 2 s. Der ALSA-Regler `PCM`,1 am Board steht fest auf -10 dB und gehört nicht dazu.

### Schieber auf den Hauptseiten (#103)

Auf den Seiten des Kiosks (Apps, Heute, Morgen) steht am rechten Rand, rechts neben dem Mikrofon der Figur,
ein senkrechter Schieber in einer Glaspille (56 × 330 px, rechts oben ist laut). Links vom Mikrofon wäre die
Sprechzeile im Weg, deshalb nicht dort. Er sendet wie der Schieber der Leiste `POST /lautstaerke`, gedrosselt
alle 120 ms, und bleibt nach dem Loslassen stehen.

Den Stand bekommt er als Ereignis `lautstaerke` (`{"wert": 0..100}`) aus `/ereignisse`. Der Dienst schickt es
einer neuen Kiosk-Seite beim Verbinden und allen offenen Seiten bei jeder Änderung, egal ob Schieber, Leiste
oder Bridge sie ausgelöst hat. Er ruft nicht `GET /lage` ab: Das hat Nebenwirkungen (es meldet dem Dienst, dass
eine App vorn ist, und nimmt einen wartenden Befehl aus der Ablage). Nur die Rückweg-Leiste darf `/lage` abfragen. Der Dienst verlangt dafür den Header `X-Kuechen: 1` und antwortet sonst
403, ohne die App als vorn zu melden und ohne einen Befehl herauszugeben (#120).

Berührungen des Schiebers sehen die Wisch- und Langdruck-Regeln der Seite nicht, und er liegt nicht in der
Figur, löst also kein Gespräch aus. Ob ein neuer Stand übernommen wird, entscheidet `Regeln.standUebernehmen`
(`regeln.js`, mit Test).

### Diktat der Einkaufsliste (#160)

Die Bridge schickt während des Diktats die Nachricht `diktat` (`zustand` `laeuft`, `wartet` oder `zu`, dazu
`posten`, `weggelassen`, `grund`; Vertrag in `rundfunk/src/rundfunk/netzgeraet.py`). `pi/dienst/vertrag.py`
(`diktat_anzeige`) prüft und kürzt sie und gibt sie als Ereignis `diktat` an `/ereignisse`. Die Seite zeigt
eine Karte über allen Seiten: „Diktat läuft“ mit der wachsenden Liste, bei `wartet` „Stimmt die Liste?“, bei
`zu` kurz (3 s) das Ergebnis („3 Posten auf der Liste“, „Verworfen“ …). Bei `abgebrochen` und bei Zustand
`aus` verschwindet sie sofort. Kommt 3 Minuten nichts mehr, räumt die Seite selbst auf. Die Regeln stehen in
`regeln.js` (`diktatAnsicht`, mit Test). Das Display antwortet nichts.

### Timer (#49)

Karte, Alarmton und Bedienung stehen in `stimme-und-geste.md`, Abschnitt „Timer“. Für den Kiosk gilt:

- `pi/kiosk/index.html`: Unter dem Wetter auf „Heute“ steht eine Karte, solange ein Timer läuft (bis zu drei Zeilen, dann „+n weitere“). Im Ablauf bekommt sie den weißen Rand und „fertig“; ein Tipp beendet den Alarm. Es gibt keine Animation. Die Kachel „Timer“ auf der Apps-Seite öffnet eine einfache Liste mit „Löschen“ (bei einem läutenden „Aus“).
- Rückweg-Leiste (Manifest 30): `/timer` steht in `ERLAUBT` in `hintergrund.js`. In der Koch-Ansicht von mise-en-place stellt die Seite einen Timer per `window.postMessage({quelle:'kd-seite', art:'timer_stellen', id, name?, sekunden})` an sich selbst; `rueckweg.js` prüft ihn (`kdTimerAuftrag` in `stand.js`, mit Test) und ruft `POST /timer` auf. Zurück kommen Nachrichten mit `quelle:'kd-rueckweg'`: `bereit` (die Erweiterung ist da; auf `{quelle:'kd-seite', art:'hallo'}` kommt sie nochmal), `timer` (Stand aus `/lage`, bei jeder Änderung) und `timer_antwort` (`ok`, `fehler`). Die Seite zeigt ihren Knopf erst nach `bereit`. Die Seite von mise-en-place ist seit mise-en-place#347 gebaut: Jeder Schritt mit einer Zeit im Text bekommt einen Knopf „18 min starten“. Der Timer heißt „Schritt n“, mit Reitern „<Reiter> · Schritt n“, eine zweite Zeit im selben Schritt „Schritt n (2)“.

### Music for the open recipe (#208)

On the overview and the cooking view of a recipe the return bar has a button with a note, between the
microphone and the volume slider. One tap starts music that fits the dish on the Evoke (rundfunk#366). No
conversation with Elektra opens; the bridge says in one sentence what plays first.

- While the search runs the button pulses orange and another tap does nothing.
- Then the bar shows the sentence, or the reason why it did not work, below itself for 6 seconds. It covers
  the back link and at most the title, not the ingredients or the step. If no recipe is open by then, the
  bar shows nothing.
- During a conversation and without a connection the button is dimmed and does nothing.
- If no result has arrived 60 seconds after the tap, the bar shows „Elektra antwortet nicht.“
- If the connection to the bridge drops during a search, the search ends at once with „Elektra ist gerade
  nicht erreichbar“.

Contract: the bar sends `POST /musik` `{"id": "42"}` (header `X-Kuechen: 1`) to the service. The service
sends `{"type":"musik","id":"42"}` to the bridge. It answers the bar with 400 for an unusable id, and with
503 and a sentence without a connection. The bridge answers
`{"type":"musik","zustand":"sucht"|"laeuft"|"fehler","text":"…"}`.

The service keeps the state of the search (`pi/dienst/music.py`) and passes it on as `musik` in
`GET /lage`. It reports `sucht` as long as the search runs. It hands out a result exactly once, and drops a
result that nobody fetched within 6 seconds. A page change therefore keeps the search, and a reload does
not bring back an old sentence. The button itself is in `pi/kiosk-rueckweg/music.js`.

Check after a deploy (`pi/push.sh`, [deploy.md](deploy.md); the bridge goes first): open a recipe, tap the
note, wait for the music and the sentence. The journal of the service shows both steps:

```
ssh kuechen-display.local "journalctl -u kuechen-dienst -n 50 --no-pager | grep Music"
```

### Camille: French in the kitchen

Camille is a French-speaking acquaintance. You talk to her on her own page or next to an open recipe. The lesson runs on the phone (ki-telefon), the rundfunk bridge lends it the display. The display shows her face, sends the taps and plays her voice.

**Her own page** (`pi/kiosk/camille.js`, `camille.css`): the tile "Camille" opens it, `http://localhost:8080/?seite=camille` too. The page also opens by itself when a lesson starts by voice.

- Tap her or "Französisch reden" to start. Tap her again for a pause, and once more to go on. "Beenden" ends the lesson, and the phone evaluates it.
- "Apps" during a lesson makes a pause. The page never leaves an open microphone behind.
- "Mitlesen" shows her last sentence. It is off each time the page opens.
- The page moves only during a lesson and for one minute after it opens. This is the exception to the rule "no permanent motion".
- Without a lesson the display goes back to "Heute" after five minutes. In a pause it stays.

**Next to the recipe** (`pi/kiosk-rueckweg/camille.js`): her face is at the top right of the cooking view, and in the header line of the overview. "Fertig gekocht" ends the lesson as well. If a lesson starts while Spotify, YouTube or Haus is open, the display changes to her own page.

**The microphone** is open while she listens and while she thinks. The ring is orange then. While she speaks, the kitchen service closes it. After two minutes of silence the phone makes a pause. In the pause the display belongs to Elektra again. The microphone button of the return bar makes a pause too.

**How it is connected:**

| From | To | Message |
|---|---|---|
| page or return bar | service | `POST /camille` with `{"aktion":"sprechen"}`, `"pause"` or `"beenden"`. Answers: 200, 400 (unknown action), 503 (no bridge) |
| service | bridge | `{"type":"camille","aktion":"…"}` |
| bridge | service | `{"type":"camille","zustand":"aus"\|"verbindet"\|"laeuft"\|"pause","text":"…","satz":"…"}` |
| service | page | the events `camille` and `mund` (`zu`, `halb`, `offen`) on `/ereignisse`, and the field `camille` in `/lage` |

`text` is a short German sentence if something did not work. The display shows it for 8 seconds. `satz` is her last French sentence. The service calculates the mouth from the loudness of the voice it plays (`pi/dienst/camille.py`).

**Roll out** in this order: ki-telefon, rundfunk, mise-en-place, then the display with `pi/push.sh`. After that restart the kiosk, because Chromium loads the extension only at the start ([Kiosk sofort neu starten](#kiosk-sofort-neu-starten)).

**Check after the rollout:**

1. Open the tile "Camille" and tap "Französisch reden". She speaks within a few seconds, and her mouth moves with the sound.
2. Answer her. The ring is orange while she listens.
3. Tap her. "Pause" appears. Say "Hey Elektra": Elektra answers.
4. Tap her again. The lesson goes on.
5. Tap "Beenden". She waves.
6. Open a recipe and do steps 1 to 4 with the face at the top right. Turn a page during the lesson.
7. Watch the rain on her page. If it jerks, write it in the issue: the animation is not measured on the Pi 5 yet.

### Rezeptschritt: Sprung und Stand (#142)

Elektras Werkzeug `rezeptschritt` kennt zusätzlich `nummer` (Sprung zu Schritt n) und `anzahl` mit `richtung`
(k Schritte vor oder zurück). `pi/kiosk-rueckweg/rueckweg.js` prüft die Grenzen am Stand der Seite
(`data-kd-stand` aus mise-en-place, gelesen und geprüft in `stand.js`, Test: `node --test pi/kiosk-rueckweg/stand.test.js`)
und schickt den Sprung per `window.postMessage` an die Seite. Quittiert wird erst nach dem Wechsel, höchstens 3 s später,
mit dem Feld `stand` („Schritt 3 von 6“). Der Dienst gibt `stand` unverändert an die Bridge weiter.

Reiter (ki-telefon#71):

- Zeigt die Seite Reiter, meldet `data-kd-stand` zusätzlich `data-kd-reiterliste`. Das ist ein JSON wie
  `[{"name":"Ganzes Hähnchen","schritte":3},…]`. Kaputtes JSON gilt als keine Liste.
- Auf der Übersicht steht in `data-kd-reiter` der Name des ersten Reiters.
- „Vor“ auf dem letzten Schritt (letzte Seite) eines Reiters ändert nichts, mise-en-place springt am Reiterende nie weiter,
  auch nicht in den nächsten Reiter. Dort quittiert die Erweiterung sofort statt nach 3 s (`kdTasteOhneWirkung`, #154).
- `rezeptschritt` bekommt den optionalen Parameter `reiter` (Name als Text), allein oder mit `nummer`.
  Mit `anzahl` ist es ein Fehler.
- `kdReiterNummer` in `stand.js` bildet den Namen auf die Reiternummer ab. Groß/Klein zählt nicht,
  Leerraum am Rand wird getrimmt. Erst gilt ein genauer Treffer, dann der Wortanfang eines Reiternamens
  („Pommes“ → „Pommes Spezial“).
- Bei keinem oder mehreren Treffern gibt es einen Fehler mit der Liste der Reiter.
- Die Schrittgrenze prüft gegen die Schrittzahl des Ziel-Reiters.
- Die Seite bekommt `{quelle:'kd-rueckweg', befehl:'reiter', reiter:<n>, nummer?:<m>}`, alle Nummern ab 1.
  Von der Übersicht navigiert sie selbst.
- Mit Reiterliste nennen die Fehlermeldungen den Reiter: „Der Reiter Ganzes Hähnchen hat nur 3 Schritte.
  Weitere Reiter: Pommes Spezial.“
- Die Quittung nennt ihn im `stand`: „Reiter Pommes Spezial, Schritt 2 von 4“.
- Der Dienst reicht `reiter` mit den anderen Argumenten unverändert durch.

### Rückbau, wenn der Drehregler sitzt

Der Schieber hängt an einem Block in `pi/kiosk-rueckweg/rueckweg.js`, markiert mit
`=== Lautstärke-Schieber (#99) ===` bis `=== Ende Lautstärke-Schieber ===`. Entfernen:

1. Diesen Block und die drei Stellen, die ihn benutzen: `${regler.css}` und `${regler.html}` in der Vorlage,
   `regler.start(schatten, melde)` unter dem Klick auf den Mikro-Knopf und `regler.zeige(lage.lautstaerke)` in `frage()`.
2. In `pi/kiosk-rueckweg/hintergrund.js` `'/lautstaerke'` aus `ERLAUBT`. Die Manifest-Version erhöhen.
3. In `pi/dienst/dienst.py` die Route `POST /lautstaerke` samt Eintrag in `GESCHUETZT` und
   `test_lautstaerke_http.py` (die Tests der Route).
4. Den Schieber der Hauptseiten (#103): in `pi/kiosk/index.html` die drei Blöcke mit
   `=== Lautstärke-Schieber (#103) ===` (CSS, Markup `#lautstaerke`, Skript) bis `=== Ende Lautstärke-Schieber ===`,
   in `pi/kiosk/regeln.js` `standUebernehmen` und `LAUTSTAERKE_SCHUTZ_MS` samt Test in `test_regeln.py`.
   Die Meldung `lautstaerke` in `/ereignisse` und ihre Tests kann bleiben, ein Drehregler mit Anzeige braucht sie.

Bleiben muss, was der Drehregler und Elektra weiter brauchen: `lautstaerke.py` mit der Umrechnung und der
gemerkten Stellung, `lautstaerke()` für den Bridge-Befehl und das Wiederherstellen beim Start. Der Eintrag
`lautstaerke` in `/lage` kann bleiben, die Leiste liest ihn dann nur nicht mehr. Wie der Drehregler später
die Stellung setzt (Hardware, Weg zum Dienst), ist offen.

## Bildschirmtastatur

Tippt man in ein Textfeld (zum Beispiel die Suche im Spotify-Player), geht unten die
Bildschirmtastatur von Pi OS auf (squeekboard, deutsches Layout). Sie läuft schon von Haus aus.
Damit sie sichtbar wird, braucht es drei Dinge, eingerichtet von `pi/install-kiosk.sh` und
`pi/kiosk-start.sh`:

- Chromium startet mit `--enable-wayland-ime --wayland-text-input-version=3`. Ohne diese Flags
  meldet Chromium squeekboard kein Textfeld.
- Kein `--kiosk`. Im Vollbild blendet labwc die Layer-Shell-Ebene aus, in der squeekboard liegt.
  squeekboard meldete dann „sichtbar“, auf dem Bildschirm war aber nichts (15.11.2026).
- Stattdessen maximiert eine labwc-Fensterregel (`pi/kiosk/labwc-rc.xml`, für alle Fenster
  `chrom*`) Chromium ohne Titelleiste, und das Panel blendet sich aus (`autohide=true` in
  `pi/kiosk/wf-panel-pi.ini`).

`install-kiosk.sh` legt beide Dateien nur ab, wenn sie sich unterscheiden. Beim ersten Mal sichert
es die alte Datei als `*.vor-kiosk`, lädt labwc neu (`kill -HUP`) und startet das Panel neu.

Von Hand ein- und ausblenden (zum Prüfen ohne Finger):

```bash
ssh kuechen-display.local 'DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus busctl --user call sm.puri.OSK0 /sm/puri/OSK0 sm.puri.OSK0 SetVisible b true'
```

Das Panel (Taskleiste) läuft im Kiosk nicht. Auch ausgeblendet ließ es oben einen Streifen von
etwa 5 px stehen, und seine Hinweise (Updates, „power supply not capable …“) erschienen über dem
Kiosk. `pi/kiosk-start.sh` beendet es deshalb bei jedem Start. Pi OS startet es über
`/etc/xdg/labwc/autostart`, und labwc läuft mit `-m` (eigene und System-Konfiguration werden
zusammengeführt), ein eigener Autostart kann es also nicht weglassen. Folgen: Über VNC gibt es
keine Taskleiste, und die Akku-Anzeige (`batteryTray.py`, ein Symbol im Panel) ist nicht zu sehen.
Den Akku-Wächter betrifft das nicht. Panel für eine VNC-Sitzung zurückholen:

```bash
ssh kuechen-display.local 'WAYLAND_DISPLAY=wayland-0 XDG_RUNTIME_DIR=/run/user/1000 setsid -f lwrespawn /usr/bin/wf-panel-pi'
```

Ein Neustart des Kiosks beendet es wieder. `pi/kiosk/wf-panel-pi.ini` (`autohide=true`) bleibt,
damit ein von Hand gestartetes Panel nicht über dem Kiosk steht.

## Kiosk sofort neu starten

```bash
ssh kuechen-display.local "pkill -o -x chromium; i=0; while pgrep -x chromium >/dev/null && [ \$i -lt 20 ]; do sleep 0.5; i=\$((i+1)); done; if pgrep -x chromium >/dev/null; then pkill -x chromium; sleep 2; pkill -9 -x chromium; fi; setsid -f sh kuechen-display/kiosk-start.sh '?debug=1' </dev/null >/tmp/kiosk.log 2>&1"
```

Die Backslashes vor `$i` und `$((i+1))` stehen da, weil die Zeile in doppelten Anführungszeichen steht: Ohne sie würde schon der Mac die Variable ersetzen, und die Warteschleife bräche sofort ab.

`pkill -o -x chromium` trifft nur den ältesten Chromium-Prozess, den Hauptprozess, und lässt ihn
sauber herunterfahren, damit frische Cookies auf die Platte kommen. Die Schleife wartet bis zu
10 s, bis kein Chromium mehr läuft; danach wird hart beendet. Ein `pkill -f chromium…` würde die
eigene ssh-Befehlszeile mit beenden. Läuft kein Chromium, schadet das nichts.

Das System läuft auf `en_GB`. Damit Chromium kein Übersetzungsfenster zeigt, reichen die Flags
`--lang=de-DE --disable-features=Translate` allein nicht: In
`~/.config/chromium/Default/Preferences` müssen außerdem `translate.enabled` auf `false` und die
Sprachen unter `intl` auf `de` stehen (bei beendetem Chromium ändern).

### Kamera im Browser sperren

Seiten wie YouTube fragen die Kamera an; dann zeigte xdg-desktop-portal-gtk „Allow app to Use the Camera?“
(#186). Der Kiosk braucht keine Kamera, die Gesten lesen sie direkt (`kuechen-gesten`, picamera2) und bleiben
davon unberührt. Zwei Teile: die Richtlinie `pi/kiosk/chromium-richtlinie.json` (`VideoCaptureAllowed: false`),
die `install-kiosk.sh` nach `/etc/chromium/policies/managed/kuechen-display.json` kopiert, und das Feature
`WebRtcPipeWireCamera` in der `--disable-features`-Liste von `kiosk-start.sh`. Ein normaler Deploy
(`pi/push.sh`) bringt beides auf den Pi. Das Mikrofon bleibt unverändert (der Dienst liest es selbst über ALSA).
Prüfen: YouTube öffnen, es kommt kein Dialog; `chrome://policy` listet `VideoCaptureAllowed` mit Wert `false`.
Stand: nicht am Gerät getestet.

Zusätze an der Adresse:

- `?debug=1` zeigt unten links live, was die Kamera sieht (Handposition x/y, Handform, Sicherheit),
  die letzte Geste und Elektras Zustand.
- `?messen=1` blättert 60 s lang selbst hin und her und schreibt die Bildraten ins Journal des Dienstes.

## Prüfen

```bash
ssh kuechen-display.local 'journalctl -u kuechen-gesten -f | grep -E "Geste|Kamera:"'
```

Jede Minute steht dort eine Zeile `Kamera: … Bilder/s, … CPU … %`, jede erkannte Geste als
`Geste: {...}`.

## Messwerte vom 8.11.2026 (Tischtest am Schreibtisch)

Die Kamera lag unter dem Display und schaute leicht nach oben, später sitzt sie darüber.

- Ausholen vor dem Wischen: 0,3 bis 0,8 Bildbreiten/s, echte Wischer 1,7 bis 2,5. Mit dem alten
  Zeitfenster (0,8 s) zählte das Ausholen als Wischen in die Gegenrichtung.
- Flache Hand, kleinster Fingerwert: vor der Brust 1,57 bis 1,79, auf Bauchhöhe 1,83 bis 1,86,
  seitlich 1,59 bis 1,65. Faust 0,57, halb offene Hand 0,17, normal bewegte Hände im Median 1,36.
  MediaPipes „Open_Palm“ erkannte die seitliche flache Hand nur in 7 von 47 Bildern.
- Fingerrichtung: erhobene flache Hand 0,95 bis 1,0, Hand flach auf dem Tisch −0,8, normal
  bewegte Hände höchstens 0,61. Ohne diese Prüfung löste die liegende Hand alle 1,2 s einen Stopp aus.
- Handgröße (mittlerer Abstand Handgelenk zu Fingeransätzen): nah an der Kamera 0,17 bis 0,28,
  aus normaler Sitzposition 0,10 bis 0,15, Hand an Maus oder Tastatur 0,07 bis 0,13.
- Bildrate: eine Hand 28 Bilder/s (32 ms), zwei Hände 15 bis 18 Bilder/s (54 bis 65 ms). MediaPipes
  reine Handerkennung ist nicht schneller als der Gesture Recognizer.

## Messwerte vom 29.10.2026

- Glaseffekt (`backdrop-filter: blur(28px)`) mit Kamera-Erkennung gleichzeitig, `?messen=1`:
  beim Gleiten 56 Bilder/s (8 von 703 Frames über 33 ms), in Ruhe 59 Bilder/s.
- Handerkennung bei 640 × 360 mit einer Hand: 30 Bilder/s, im Mittel 31 ms, etwa ein Kern. Mit
  15 Bildern/s gingen schnelle Wischbewegungen verloren.
- Temperatur 54 °C, keine Drosselung (`throttled=0x0`).

## Bekannte Grenzen

- Seit der Suche nach zwei Händen schafft die Kamera nur 15 bis 18 Bilder/s. Nahe, schnelle Wischer
  gehen dabei verloren (12 s nah wischen: 7 Bilder mit Hand, kein Wischer erkannt).
- Hände an Maus oder Tastatur haben Wischer ausgelöst. Seit 16.12.2026 zählt nur eine Hand mit
  Handgröße ab 0,15. Die Grenze ist am Schreibtisch gemessen, in der Küche noch nicht geprüft.
- Seit 16.12.2026 ist der Stopp nach einem Wischen für 2,0 s gesperrt (Hand hält zwischen zwei Wischern
  flach inne). Mit Testfolgen belegt (`test_geste.py`), am Gerät noch nicht.
- Die Kamera läuft dauerhaft und braucht etwa einen Kern (29.10.: 30 Bilder/s, im Mittel 31 ms). Last und
  Fehlauslöser im Alltag sind noch nicht gemessen.
- Alle Werte stammen vom Schreibtisch. In der Küche hängt die Kamera über dem Display und die
  Abstände sind andere.
- Schrift: Die Seite bringt Hanken Grotesk mit (`pi/kiosk/schrift/`, eine Datei für alle Stärken,
  Lizenz OFL, nur lateinische Zeichen). Auf dem Pi gibt es weder SF Pro noch Helvetica, und Nimbus
  Sans hat keinen dünnen Schnitt. Die Wahl ist ein Vorschlag (#15) und am Display noch nicht
  angesehen. Die Entwürfe in `docs/entwuerfe/ruhebildschirm.html` nutzen weiter die Apple-Systemschrift.

## Apps-Seite (#10)

Eine Seite links von Heute, Reihenfolge der Seiten: Apps ← Heute → Morgen/Woche (drei Punkte unten). Sieben Kacheln in zwei Reihen:

| Kachel | Wirkung |
|---|---|
| Rezepte (orange) | öffnet die Rezepte von mise-en-place |
| Anzeige | Ansicht mit den Reitern Ergebnis, Einkauf, News |
| Timer | Liste der laufenden Timer (#49) |
| Spotify | `https://open.spotify.com/` |
| YouTube | `https://www.youtube.com/` |
| Haus | Home-Assistant-Dashboard `http://raspi-agent.local:8123/haus-uebersicht/haus` |
| Camille | ihre eigene Seite: Französisch reden ohne Rezept ([Camille](#camille-french-in-the-kitchen)) |

Elektra öffnet per Stimme („öffne YouTube“) die Kacheln mit Adresse. Der Dienst meldet dafür in `APPS` `spotify`, `rezepte`, `youtube`, `haus` an die Bridge. Timer, Anzeige und Camille sind Ansichten in der Seite selbst und stehen nicht darin. Die Anzeige öffnet Elektra mit `seite_zeigen` (`docs/stimme-und-geste.md`).

Anzeige: Ein Tipp wählt den Reiter. „Ergebnis“ zeigt das letzte Ergebnis von Elektra. Dafür gibt es noch keinen Speicher, bis dahin steht dort „Noch kein Ergebnis“. „Einkauf“ öffnet `https://mise-en-place.fhuber.com/de/shopping`, „News“ `https://www.tagesschau.de/`, beide im selben Fenster mit der Rückweg-Leiste. Per Stimme geht das seit #179 („öffne die Anzeige“, „zeig mir die Einkaufsliste“). Aus einer App heraus führt die Rückweg-Leiste direkt zur Einkaufs- oder News-Adresse; die beiden Adressen stehen deshalb auch in `pi/kiosk-rueckweg/stand.js`. Nach dem Laden der Kiosk-Seite ist der Reiter Ergebnis gewählt. Den Reiter Ergebnis per Stimme zu füllen ist nicht gebaut (#146).

Haus: Die Seite läuft auf `http`. Die Rückweg-Leiste sitzt dort, weil das Manifest genau diesen Ursprung (`http://raspi-agent.local:8123/*`) zusätzlich nennt. Angemeldet ist der Home-Assistant-Benutzer `kueche` (kein Admin); er wird einmal am Display angemeldet und bleibt im Chromium-Profil.
