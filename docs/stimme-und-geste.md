# Stimme auf dem Küchen-Display

Stand 8.11.2026, zu #15 und rundfunk#128. Das Display ist ein Netz-Gerät der rundfunk-Bridge auf
raspi-agent. Ein Tipp aufs Mikrofon startet ein Gespräch mit Elektra, ihre Antwort kommt über den
Standard-Ausgang des Pi (beim Tischtest die Shokz per Bluetooth). Elektra kann dabei die Seiten
der Anzeige wechseln.

## Was läuft

| Teil | Datei im Repo | Wo |
|---|---|---|
| Küchen-Dienst: Seite, Bridge, Ton | `pi/dienst/dienst.py`, `vertrag.py` | Pi, Dienst `kuechen-dienst`, venv `~/kuechen-venv` |
| Weckwort „Weiter“/„Zurück“ | `pi/dienst/weckwort.py` | im Küchen-Dienst, Modell unter `~/kuechen-display/modelle/` |
| Aktivierungswort „Elektra“, mit oder ohne „Hey“ | `pi/dienst/aktivierung.py` | im Küchen-Dienst, Hark in `~/kuechen-venv`, Gewichte unter `~/.cache/hark-v06` |
| Gerätewerte für die Bridge | `pi/bruecke/geraete.conf` | raspi-agent, `/etc/systemd/system/rundfunk.service.d/` |
| Geheimnisse | nicht im Repo, 1Password `kuechen-display/.env` | Pi, `~/kuechen-display/.env` (Rechte 600); früher `~/.config/kuechen-display/geraete-token` |
| Kameradienst | `pi/gesten/` | Pi, Dienst `kuechen-gesten`, läuft dauerhaft und startet mit dem Pi (Entscheidung 16.12.2026) |
| Messskript Handpunkte | `pi/werkzeuge/handpunkte_messen.sh` | Pi, `~/kuechen-display/werkzeuge/` |

Der Küchen-Dienst liefert die Kiosk-Seite auf `http://localhost:8080/` aus und schickt ihr
Ereignisse unter `/ereignisse`. Er hält die WebSocket-Verbindung zu
`ws://raspi-agent.local:8000/geraet/netz` (Gerät `kueche`), schickt Kanal 0 des XVF3800 als
PCM16 mit 16 kHz und spielt Elektras Ton mit `pw-cat`. Zwischen zwei Antworten spielt er Stille,
damit Bluetooth wach bleibt; sonst fehlt am Anfang etwa eine Sekunde. Läuft die Schlange
mit Elektras Ton leer, geht Stille hinaus, bis der nächste Rahmen da ist. Der Dienst zählt
diese Unterläufe im Journal (#138, `pi/dienst/vorpuffer.py`). Ein Vorpuffer ist eingebaut, aber
aus: Er dehnte im Hörtest am 13.12.2026 die 60-ms-Lücken auf meist 180 ms und behob das Knacken
nicht.

## Bedienung

| Was | Wirkung |
|---|---|
| Tipp aufs Mikrofon, Elektra ist aus | Gespräch beginnt, sie hört zu |
| „Elektra“ oder „Hey Elektra“, Elektra ist aus | wie der Tipp, dazu ein kurzer Gruß („Hi“, „Hey“ oder „Hallo“, zufällig); bei dunklem Display geht es zusätzlich an (Abschnitt Aktivierungswort) |
| Tipp, während sie spricht | sie hört sofort auf und hört wieder zu |
| Tipp, während sie zuhört oder nachdenkt | Gespräch am Display beendet, Mikrofon zu |
| Tipp, die Bridge ist nicht erreichbar (Mikrofon blass) | vier Sekunden „Elektra ist gerade nicht erreichbar“, es beginnt nichts (#50) |
| flache Hand vor der Kamera, während sie spricht | wie Tipp beim Sprechen |
| flache Hand vor der Kamera, ein Timer läutet | der Alarm geht aus (#49) |
| Hand zügig nach links oder rechts wischen, Rezept offen | nächster oder vorheriger Schritt, wie das Weckwort „Weiter“/„Zurück“ (siehe „Gesten blättern das Rezept“) |

Das Mikrofon sitzt auf der Seite „Heute“ an der Figur. In einer App wie Spotify ist die Kiosk-Seite
weg; dort ist der Mikro-Knopf ganz rechts in der Rückweg-Leiste oben links (#70). Er wirkt wie der
Tipp aufs Mikrofon und leuchtet orange, solange Elektra dran ist.

## Was Elektra am Display kann

| Werkzeug | Beispiel | Wirkung |
|---|---|---|
| `seite_zeigen` | „zeig mir morgen“, „zurück zu heute“, „zeig die Apps“, „öffne die Anzeige“, „zeig mir die Einkaufsliste“, „öffne News“ | wechselt die Seite, aus einer App heraus zurück zum Kiosk. `seite` ist `heute`, `morgen`, `apps` oder `anzeige` (#179). `anzeige` öffnet die Apps-Seite mit der Ansicht Anzeige. Nur dort gibt es `reiter`: ohne Angabe bleibt der zuletzt gewählte, `ergebnis` wählt Ergebnis (dort ist noch nichts gespeichert), `einkauf` und `news` öffnen ihre Adresse wie ein Tipp. Unbekannter Reiter oder `reiter` bei einer anderen Seite: `ok:false` mit einem Satz |
| `blaettern` | „blätter weiter“, „eine Seite zurück“ | `richtung` ist `vor` oder `zurueck`. Die Anzeige rechnet die nächste Seite selbst aus, in der Reihe wie beim Wischen: Apps, Heute, Morgen (rundfunk#238). `vor` geht nach rechts. Am Rand bleibt die Anzeige stehen und quittiert `ok:false` mit „letzte Seite“ oder „erste Seite“. Elektra sagt das kurz. Im offenen Rezept quittiert die Rückweg-Leiste „Rezept offen“, in einer offenen App „App offen“. Dort gilt `rezeptschritt` |
| `app_oeffnen` | „öffne Spotify“, „öffne Rezepte“, „öffne YouTube“, „öffne Haus“ | öffnet die App; bietet die Bridge nur an, weil der Dienst `APPS = ["spotify", "rezepte", "youtube", "haus"]` meldet |
| `rezeptschritt` | „nächster Schritt“ | in der Koch-Ansicht von mise-en-place (`mise-en-place.fhuber.com/<locale>/kd/recipes/<id>`): `richtung` `vor` oder `zurueck` löst Pfeil rechts bzw. links aus, die Ansicht blättert. Auf der Rezeptauswahl (`/<locale>/kd/recipes`, ohne id) lösen `vor` und `zurueck` Pfeil runter bzw. hoch aus, die Liste blättert um eine Bildschirmhöhe. Auf der Übersicht eines Rezepts (`/<locale>/kd/recipes/<id>/overview`) löst `vor` Pfeil rechts aus (die Übersicht startet damit das Kochen), `zurueck` gibt dort eine kurze Fehlermeldung. Sonst hört Elektra „Es ist kein Rezept offen“ |
| `rezept_oeffnen` | „öffne das Rezept Caesar Salad“ (nach `search_recipes`) | öffnet die Übersicht des Rezepts, `mise-en-place.fhuber.com/de/kd/recipes/<id>/overview`; die ID kommt aus `search_recipes`. Die Übersicht und nicht die Koch-Ansicht, weil man dort die Portionen einstellt; „weiter“ startet das Kochen (#141) |
| `rezepte_suchen` | „zeig mir Hähnchenrezepte“, „zeig mir die Liste“ | öffnet die Rezeptauswahl und setzt den Begriff ins Suchfeld, auf demselben Weg wie das Diktat (`setzeWert` in `rueckweg.js`). Von einer anderen Seite aus hängt die Leiste `#kd-suche=<Begriff>` an die Adresse der Auswahl; nach der Navigation liest das Inhaltsskript den Hash, entfernt ihn und füllt das Feld. Beide Werkzeuge gibt es nur, wenn der Dienst `rezepte` in `APPS` meldet (#141) |
| `offenes_rezept` | „welches Rezept habe ich offen?“ | kein Befehl ans Display: Elektra bekommt von der Bridge den zuletzt gemeldeten Stand (Rezept-ID, Portionen, Schritt) und liest das Rezept mit `read_recipe`. Das Display meldet ihn mit der Nachricht `rezept` (rundfunk#246); das Werkzeug gibt es nur mit der App `rezepte` |
| `timer_stellen`, `timer_abfragen`, `timer_loeschen` | „stell einen Timer auf 18 Minuten für die Nudeln“, „wie lange noch?“, „Timer aus“ | Timer der Bridge, siehe „Timer“ unten. Gibt es nur für Timer, die an diesem Gerät gestellt wurden (kuechen-display#49) |

Auf der Kiosk-Seite (Heute, Morgen, Apps) führt `pi/kiosk/index.html` die Befehle selbst aus,
in einer Rezeptseite die Rückweg-Leiste. Beide prüfen ID (`[A-Za-z0-9_-]`, höchstens 64 Zeichen) und
Begriff (getrimmt, höchstens 80 Zeichen) noch einmal und quittieren Fehler mit einem Satz. Findet die
Leiste nach der Navigation 6 Sekunden lang kein Suchfeld, hängt die Meldung davon ab, woher der
Befehl kam. Kommt er aus der Leiste, steht die Befehls-ID im Hash. Die Leiste quittiert
dann den Fehler „Das Suchfeld ist auf der Seite nicht da.“, und Elektra hört ihn. Kommt er von der
Kiosk-Seite (`pi/kiosk/index.html`), hat die Seite schon vor der Navigation „Erledigt“ quittiert, und
Elektra hat es gehört. Der Hash hat dann keine ID. Die Leiste schreibt nur eine Warnung in die
Konsole.

Eine neue App braucht drei Stellen: den Namen in `APPS` (`pi/dienst/dienst.py`), `data-app` an ihrer
Kachel (`pi/kiosk/index.html`) und den Eintrag in `APPS` von `pi/kiosk-rueckweg/rueckweg.js`.

**Befehle in einer App.** Ist eine App vorn, hält der Küchen-Dienst einen Befehl der Bridge vier
Sekunden bereit. Die Rückweg-Leiste fragt jede Sekunde `GET http://localhost:8080/lage` mit dem Header
`X-Kuechen: 1` ab (über `hintergrund.js`, weil die Seite der App (https oder das Home-Assistant-Dashboard) localhost nicht selbst fragen darf; ohne den Header
antwortet der Dienst 403, #120), bekommt Elektras
Zustand und einen wartenden Befehl, führt ihn aus und quittiert. Holt ihn niemand ab, hört Elektra
„Die Anzeige ist nicht offen“. Als „App vorn“ gilt: Die Leiste hat in den letzten 2,5 Sekunden
gefragt und seitdem hat sich keine Kiosk-Seite verbunden.

Beim Beenden per Tipp schickt das Display `{"type":"ende"}` an die Bridge (seit 15.11.2026,
rundfunk#238). Sie schließt die Live-Sitzung sofort und antwortet mit dem Zustand „aus“. Vorher
wartete sie bis zu ihrer Ruhezeit.

**Lautstärke an die Bridge (#105, rundfunk#253).** Das Display meldet seine Schieberstellung. Die erste
Nachricht nach dem Verbinden ist `{"type":"hallo","apps":[…],"lautstaerke":N}` mit N von 0 bis 100, der
Stellung beim Verbinden (die gemerkte, auch wenn PipeWire noch nicht da ist). Danach geht bei jeder Änderung
`{"type":"lautstaerke","wert":N}` an die Bridge, egal ob der Schieber in der Leiste, der auf den Hauptseiten
oder ein Befehl der Bridge sie ausgelöst hat. Beim Ziehen kommt jede Zwischenstellung einzeln, in der
Reihenfolge der Änderungen, der zuletzt gemeldete Wert ist der Endstand. Die Bridge antwortet nicht. Ohne
Leitung wird nichts gesendet und nichts aufgehoben; beim nächsten Verbinden steht der Stand im hallo. Eine
Bridge ohne diese Nachricht warnt im Log und ignoriert das Feld im hallo. Von der Bridge zum Display gilt
weiter `{"type":"lautstaerke","wert":0..100}`.

## Timer

Seit kuechen-display#49. Entschieden am 16.12.2026: Der Alarm läutet nur an dem Gerät, an dem der Timer gestellt wurde (Küche oder Studio). Der Ton läuft bis zu einem Tipp, bis zur flachen Hand oder bis „Timer aus“, höchstens zwei Minuten. Elektra sagt einmal an, dass der Timer abgelaufen ist.

Die Bridge führt die Timer (rundfunk `timer.py`, SQLite, überlebt einen Neustart). Von Hand stellt man sie an der Timer-Kachel der Apps-Seite: feste Knöpfe 1, 3, 5, 10, 15 und 30 min (#174), jeder Tipp schickt `POST /timer` mit leerem Namen, also wie der Sprachbefehl ohne Namen. Die Grenzen prüft die Bridge; fehlt die Leitung, steht der Satz des Dienstes unter den Knöpfen. Tippt jemand denselben Knopf noch einmal, startet der Timer neu. Es kommt kein zweiter dazu, denn ein gleicher Name ersetzt den laufenden Timer (rundfunk `timer.py`). Die Bridge lehnt den neunten Timer ab und schreibt das nur in ihr Log. Die Seite zeigt keine Meldung. Darunter bleibt die Liste der laufenden Timer mit „Löschen“.

Elektra stellt Timer mit den Werkzeugen `timer_stellen` (Minuten oder Sekunden, Name), `timer_abfragen` und `timer_loeschen`; das Modell reicht Zahlen durch, das Ende rechnet der Code. Die Karte auf „Heute“ und die Koch-Ansicht von mise-en-place stellen Timer über `POST /timer` des Küchen-Dienstes (der schickt `timer_stellen` an die Bridge).

Vertrag, vollständig in `rundfunk/README.md` und `netzgeraet.py`:

- Display zur Bridge: `{"type":"timer_stellen","name"?,"sekunden"}`, `{"type":"timer_loeschen","id"}`, `{"type":"timer_ruhe","id"}` (Alarm beendet, die Bridge löscht den Timer).
- Bridge zum Display: `{"type":"timer","timer":[{"id","name","rest_s","dauer_s","klingelt"}]}`, immer der ganze Stand dieses Geräts, nach jedem `hallo` und bei jeder Änderung. Unbekannte Nachrichten ignoriert jede Seite, die Reihenfolge beim Ausrollen ist frei.

Was der Dienst daraus macht (`pi/dienst/timer.py`, `dienst.py`):

- Er rechnet `rest_s` auf die eigene monotone Uhr um und läutet zum Ende selbst, auch ohne Verbindung zur Bridge.
- Zur Seite geht das Ereignis `timer` nur, wenn sich anzeigt, was zu sehen ist: ganze Minuten („noch 12 min“), in der letzten Minute Sekunden („noch 45 s“), im Ablauf „fertig“. Dazu kommen `timer` in `/lage` (für die Koch-Ansicht) und der Stand beim Verbinden von `/ereignisse`.
- Der Ton `pi/ton/wecker.wav` (Erzeugung: `pi/ton/wecker_erzeugen.py`) läuft im Kreis in demselben `pw-cat`-Strom wie Elektras Stimme, leiser (Faktor 0,35), wenn sie spricht. Nach 120 s endet der Ton, die Karte bleibt auf „fertig“, bis jemand tippt.
- Display: Fängt ein Alarm an zu läuten, zählt der Dienst den Weckzähler hoch (derselbe wie beim Weckwort); der Schlafwächter schaltet ein dunkles Display daraufhin ein. Solange der Ton läutet, steht in `GET /wach` der Grund `timer` und das Display geht nicht aus. Endet der Alarm (Tipp, Hand, „Timer aus“ oder nach zwei Minuten), gilt wieder die normale Ruhezeit. Die Karte nach den zwei Minuten hält nicht wach. Seit #172, am Gerät noch nicht geprüft.
- Beenden: Tipp auf die Karte (`POST /timer/ruhe`), flache Hand (die Geste beendet zuerst einen laufenden Alarm und geht dann wie bisher an Elektra), „Timer aus“.
- „Timer aus“ ohne Weckwort: Solange der Alarmton läutet, bekommt ein zweiter Vosk-Erkenner (`TimerAus` in `weckwort.py`, gleiches Modell, eigene Grammatik `TIMER_AUS_GRAMMATIK`) den Ton von Kanal 0. Es zählt nur „timer aus“ oder „aus“ für sich allein (auch doppelt); „aus“ mit anderen Wörtern, „timer“ allein und die Blätterwörter lösen nichts aus und blättern hier nie. Er hört nicht, wenn kein Ton läutet (auch nicht nach den zwei Minuten, die Karte bleibt dann bis zum Tipp), und nicht, wenn Elektra, ein Diktat oder die Wiedergabe dran sind plus 1,5 s Nachlauf; im Gespräch gilt Elektras `timer_loeschen`. Derselbe Weg wie der Tipp (`quittieren`, dann `timer_ruhe` an die Bridge). Er hängt am Schalter `WECKWORT` und am Modell: ohne Vosk gibt es kein gesprochenes „Timer aus“, Tipp und Hand gehen weiter. Dasselbe Wort nicht zweimal in 1,5 s. Hat die Hand den Alarm beendet, während der Ton nicht mehr läuft, gehört sie wieder Elektra, die Karte bleibt.
- Beendet jemand den Alarm ohne Verbindung, merkt sich der Dienst das und schickt `timer_ruhe` nach dem nächsten `hallo`. Bis dahin bleibt der Timer verborgen.
- Die Ansage macht die Bridge über Live (`vorlesen`), nur am stellenden Gerät und nicht mitten im Gespräch. Ist Live nicht erreichbar, spielt sie den Piper-Satz „Timer abgelaufen.“. Das Studio (ESP32) bekommt von der Bridge einen kurzen Piepton und die Ansage, danach löscht sie den Timer, weil dort niemand quittieren kann.

Grenzen: höchstens 8 Timer je Gerät, höchstens 24 Stunden, ganze Sekunden, Name höchstens 40 Zeichen. Ein gleicher Name am gleichen Gerät ersetzt den laufenden Timer. Eine abgelehnte Anfrage (zu viele, ungültig) wird nur im Log der Bridge vermerkt.

Nicht gebaut: Leuchtleiste (#17). Plus/Minus, Ziffernfeld und Namenswahl beim Stellen von Hand (kuechen-display#174: nur feste Knöpfe, wenn sie nicht reichen).

### Abnahme am Gerät (zum Teil gemacht)

Bestanden sind Punkt 1 bis 3 (16.12.2026, #49) und die Knöpfe aus Punkt 4 (20.12.2026, #174). Ein Timer weckt auch das
dunkle Display (16.12.2026, #172). Zu Punkt 5, zu Punkt 6 und zum Satz bei gestoppter Bridge steht in den Issues kein
Ergebnis.

1. „Hey Elektra, stell einen Timer auf eine Minute.“ Karte unter dem Wetter, „noch 1 min“, dann Sekunden.
2. Zum Ende: Ton, weißer Rand, „fertig“, Elektra sagt den Timer an. Tippen beendet, die Karte verschwindet.
3. Dasselbe mit der flachen Hand und mit „Timer aus“ ohne Weckwort, während der Ton läutet. „Timer aus“ versteht die Erkennung trotz des eigenen Alarmtons (`journalctl -u kuechen-dienst | grep "Timer aus"`).
4. Timer-Kachel öffnen, jeden der sechs Knöpfe einmal tippen (nasse Finger): Karte unter dem Wetter und Eintrag in der Liste, „Löschen“ wirkt. Bridge stoppen, Knopf tippen: Satz „Elektra ist gerade nicht erreichbar“ unter den Knöpfen.
5. Netzwerk am Pi trennen, Timer stellen ist dann nicht möglich, ein laufender läutet trotzdem.
6. `sudo systemctl restart kuechen-dienst` mit laufendem Timer: der Stand kommt nach dem `hallo` zurück.

## Diktat ins Suchfeld

Ohne Elektra (#70, Festlegung 15.11.2026). Bekommt in einer App ein Textfeld den Fokus, zum Beispiel
Spotifys Suche „Was möchtest du wiedergeben?“, erscheint darunter der Knopf „Sprechen“. Tippen und
sprechen. Nach zwei Sekunden Pause hört er von selbst auf; noch mal tippen beendet sofort. Wer
nichts sagt, hat 10 Sekunden Bedenkzeit, länger als 20 Sekunden nimmt er nie auf (alle drei Werte
Florian, 15.11.2026: 1 s Pause hätte bei „spiel was von … äh … Queen“ zu früh geschnitten). Der Text
ersetzt den Inhalt des Feldes, ein Punkt am Ende fällt weg.

Die Rezeptauswahl von mise-en-place (mise-en-place#223) hat einen eigenen Mikrofon-Knopf und markiert ihn mit
`data-kd-diktat="<id des Textfelds>"`, etwa `<button data-kd-diktat="kd-suche">` neben
`<input id="kd-suche" type="search">`. Ein Tipp darauf startet das Diktat sofort, ohne das Feld zu fokussieren (der Fokus würde die Bildschirmtastatur hochholen; hat das Feld ihn schon, bleibt er),
der nächste Tipp während „Hört zu …“ beendet es; der Knopf „Sprechen“ zeigt dabei den Stand (nächster Absatz). Das Attribut wirkt nur auf `mise-en-place.fhuber.com` (`KOCH_ANSICHT.host` in `rueckweg.js`)
und nur bei echten Tipps (`isTrusted`); ein Skript mit `el.click()` startet nichts, und auf jedem anderen
Host bleibt es ohne Wirkung. Behandelt die Erweiterung den Tipp, kommt er bei der Seite nicht mehr an (ein eigener
`onClick`, der das Feld fokussiert, würde sonst die Tastatur hochholen). Gibt es die id nicht oder ist es kein
Textfeld, passiert nichts, die Seite bekommt den Tipp dann und fokussiert selbst. Während „Erkenne …“ und bei Fehlern tut der Tipp ebenfalls nichts.
Hat die Seite für das Feld einen eigenen Knopf, blendet die Erweiterung ihren Knopf „Sprechen“ im
Ruhezustand gar nicht erst ein. Während „Moment …“, „Hört zu …“, „Erkenne …“ und bei Fehlern erscheint er als
Anzeige in der Suchzeile, rechtsbündig an der linken Kante des Seitenknopfs und senkrecht mittig zu ihm, damit er
keinen Treffer verdeckt; ein Tipp darauf beendet die Aufnahme wie sonst. Endet das Diktat ohne Text, geht der
Stand auf „bereit“ zurück und der Knopf verschwindet. Auf anderen Seiten (Spotify) bleibt alles beim Alten.

Wer einen ganzen Satz sagt („spiel mir was von Queen“), bekommt nur den Suchbegriff ins Feld
(Florian, 15.11.2026). Ab vier Wörtern fragt der Dienst `gpt-6-luna`, was davon gesucht ist. Der
Code nimmt die Antwort nur, wenn sie kurz ist, einzeilig und mindestens ein Wort mit dem Gesagten
teilt. Sonst, und wenn das Modell nicht antwortet, kommt der erkannte Satz ins Feld. Bis drei Wörter
geht der Text ohne Modell durch, das ist dann schon ein Name. Die Anfrage läuft über OpenAIs Priority-Stufe, weil die Standardstufe
bei Messungen vom Pi bis 4,3 s brauchte, Priority höchstens 1,1 s. Sie kostet ungefähr 0,005 Cent.

Trägt der Knopf der Seite zusätzlich `data-kd-diktat-satz="ganz"` (Rezeptauswahl, mise-en-place#337), schickt
die Erweiterung `satz: "ganz"` mit `/diktat/ergebnis`. Der Dienst ruft dann das Modell nicht auf. Die Erweiterung
setzt den Satz so ins Feld, wie ihn jemand gesprochen hat (#164). Ohne das Attribut bleibt es bei der Kürzung.

Die Pause misst der Pegel: Der Boden ist das 10. Perzentil der Rahmen vor dem Sprechen. Sprache
heißt drei Rahmen (180 ms) mindestens 15 dB über dem Boden, Ruhe heißt unter Boden + 8 dB. Die
Werte stehen oben in `pi/dienst/diktat.py`. Zum Nachstellen schreibt der Dienst pro Diktat Dauer,
Grund fürs Ende, Boden und Spitze ins Journal:
`journalctl -u kuechen-dienst | grep Diktat`.

Der Küchen-Dienst nimmt dafür Kanal 0 des XVF3800 auf (`POST /diktat/start`, `/diktat/stopp`, `/diktat/ergebnis`,
`pi/dienst/diktat.py`) und schickt den Ton als WAV an die OpenAI-Transkription, Modell
`gpt-transcribe` (änderbar über `DIKTAT_MODELL`), Sprachen Deutsch und Englisch. Er braucht
`OPENAI_API_KEY` im 1Password-Environment `kuechen-display` (`docs/datenweg.md`). Ins Journal
schreibt er nur Längen und Zeiten, nicht was gesucht wurde. Kosten laut OpenAI 0,0045 $ pro Minute Ton.

Zum Prüfen ohne Finger: `wtype` ist auf dem Pi installiert. `wtype -M ctrl k -m ctrl` öffnet in
Spotify den Suchdialog (mit `XDG_RUNTIME_DIR` und `WAYLAND_DISPLAY=wayland-0`).

## Weckwort „Weiter“ und „Zurück“

Seit #89, Stand 18.11.2026. Ist ein Rezept von mise-en-place offen, hört das Display auf zwei Wörter. Der
Ton wird auf dem Pi ausgewertet, es verlässt kein Ton das Gerät.

| Lage | „Weiter“ / „Zurück“ |
|---|---|
| Rezept offen, Display an | blättert wie der Befehl `rezeptschritt` (`vor` bzw. `zurueck`), ohne Tipp und ohne Elektra |
| Rezept offen, Display dunkel | weckt nur, blättert nicht; das Display geht an und die 5 Minuten beginnen neu |
| Rezept offen, Zustand des Displays unbekannt | wie dunkel: wecken, nicht blättern |
| kein Rezept offen | nichts, der Ton wird nicht ausgewertet |
| Elektra hört zu, denkt oder spricht; ein Diktat läuft; Wiedergabe läuft | nichts, dazu noch 1,5 Sekunden danach |

„Rezept offen“ heißt: Auswahl, Übersicht oder Koch-Ansicht von mise-en-place, genau die Seiten, für die
`schrittTasten()` in `rueckweg.js` Tasten kennt. Auf der Übersicht blättert „Zurück“ nicht (dort gibt es nur
„vor“); es passiert nichts, im Journal steht „Hier geht es nur vor.“. „Zurück“ bei dunklem Display weckt nur,
wie „Weiter“ (Ergänzung zur Festlegung vom 18.11.2026).

### Wie es funktioniert

- Erkennung: Vosk (`pi/dienst/weckwort.py`) mit dem kleinen deutschen Modell `vosk-model-small-de-0.15` und
  einer Grammatik aus „weiter“, „zurück“, „[unk]“ (alles andere) und ein paar Ablenkwörtern (`ABLENKWOERTER`: electra, elektro, hey, hei, alexa, jarvis, seit #165). Ein Treffer darauf blättert nie; ohne sie würde ein Ruf wie „Hey Elektra“ als „weiter“ erkannt (kuechen-display#115). Sie liest dieselben Rahmen
  von Kanal 0 wie der Rest des Dienstes (`mikro_schleife`), in einem eigenen Faden, damit die
  Mikrofon-Schleife nie wartet.
- Es zählt nur ein Wort für sich allein, auch doppelt („weiter weiter“). „Wie geht es weiter“ erkennt die
  Grammatik als „[unk] [unk] [unk] weiter“ und löst nichts aus; ebenso eine Äußerung mit beiden Wörtern.
  Solche Fälle mit einem Wort darin stehen als „Verworfen, …“ im Journal. Das Wort allein ist die
  strengere Wahl; sie kostet vermutlich einige Treffer und lässt sich in `wort_lesen` lockern.
- Dasselbe Wort nicht zweimal innerhalb von 1,5 Sekunden.
- Rezept offen: Die Rückweg-Erweiterung meldet alle 2 Sekunden `POST /rezept {"offen": true}` (auch bei
  verborgener Seite, anders als die Abfrage von `/lage`). Die Meldung trägt außer `offen` auch `id`, `portionen`
  und `stand` des Rezepts. Der Dienst lässt die Meldung nach 8 Sekunden ohne
  Nachricht verfallen. Ist das Display seit der letzten Meldung dunkel geworden, verfällt sie nicht: Ein beim
  Einschlafen offenes Rezept bleibt offen, bis das Display wieder an ist oder die Kiosk-Seite sich meldet. Die
  Erweiterung meldet beim Verlassen der Seite „zu“, und der Dienst setzt „offen“ zurück, wenn die Kiosk-Seite
  sich verbindet.
- Rezept an die Bridge (rundfunk#246): Der Dienst macht aus `/rezept` die Nachricht `rezept` (`rezept_nachricht` in
  `pi/dienst/vertrag.py`) und schickt sie an die Bridge, aber nur, wenn sie sich von der letzten unterscheidet. Nach
  jedem `hallo` schickt er den letzten Stand noch einmal, jedoch nur, solange die Seite ihn meldet (`rezept.gilt`,
  Frist `REZEPT_FRIST_S` = 8 Sekunden, mit der Ausnahme für ein dunkles Display). Elektra liest ihn mit dem Werkzeug
  `offenes_rezept`.
- Display dunkel oder hell: Der Schlafwächter meldet es mit `GET /wach?dunkel=0|1` und dem Header `X-Kuechen: 1` (`docs/schlafen.md`; ohne Header antwortet der Dienst 403, das reine Lesen von `/wach` braucht ihn nicht). Schlägt die Meldung fehl, wiederholt der Wächter sie dreimal und schreibt jeden Fehlschlag ins Journal. Eine
  Meldung gilt 15 Sekunden. Davor und danach ist der Zustand unbekannt, und unbekannt heißt wecken, nicht
  blättern: Ein Wecken bei hellem Display schadet nicht, ein Blättern bei dunklem bliebe unbemerkt.
- Blättern bei hellem Display: Der Dienst legt in die Ablage (`Ablage`, wie ein Befehl der Bridge) einen lokalen
  Befehl `rezeptschritt` mit der Kennung `lokal-<n>`. Die Erweiterung holt ihn über `/lage` ab, löst die Taste
  aus und quittiert. Die Quittung eines lokalen Befehls geht nicht an die Bridge (sie kennt die Nummer nicht),
  sondern steht im Journal, ebenso ein Befehl, den niemand abgeholt hat.
- Ein erkanntes Wort hält das Display 6 Sekunden lang wach (Grund `weckwort` in `/wach`): Wer nur per Zuruf
  blättert, fasst es nicht an.

### Sichtbarkeit

Solange die Erkennung mithört (Rezept offen, kein Gespräch, kein Diktat), steht am Mikro-Knopf der
Rückweg-Leiste ein kleiner Punkt in Mintgrün. Er bewegt sich nicht. Nach einem erkannten Wort wächst er
0,7 Sekunden lang. Bei hellem Display ist das Blättern selbst die Rückmeldung, bei dunklem das Display, das
angeht.

### Einrichten

`pi/install-kiosk.sh` (aufgerufen von `pi/push.sh`) installiert `vosk` in `~/kuechen-venv` und holt das
Modell nach `~/kuechen-display/modelle/vosk-model-small-de-0.15`, aber nur, wenn es fehlt. Es lädt von
`https://alphacephei.com/vosk/models/vosk-model-small-de-0.15.zip` (rund 45 MB) und prüft die SHA-256-Summe der
Zip-Datei, bevor es entpackt. Die Summe steht in `VOSK_SHA256` in `pi/install-kiosk.sh` (gemessen am 18.11.2026). Steht dort der Platzhalter
`HIER_PRUEFSUMME_EINTRAGEN`, lädt das Skript nichts und meldet das. Das Weckwort darf beim Einrichten ausfallen (Pi offline, Download oder
Prüfsumme schlägt fehl): Das Skript nennt den Grund, richtet Dienst, Wächter und Kiosk trotzdem ein und weist am
Ende noch einmal darauf hin. Ein erneuter Lauf mit Netz holt Vosk und das Modell nach.

Fehlt das Paket oder das Modell, läuft der Dienst unverändert weiter und schreibt einmal beim Start
`Weckwort nicht verfügbar: …` ins Journal. Die Tests und die CI brauchen kein Vosk
(`pi/requirements-test.txt` bleibt wie es ist).

### Abschalten

In `pi/dienst/kuechen-dienst.service` steht die Zeile `Environment=WECKWORT=an`. Auf `aus` setzen und
`pi/push.sh` ausführen; im Journal steht dann `Weckwort aus`. Ein anderer Wert ist ein Fehler im Journal, und
das Weckwort bleibt aus. Direkt auf dem Pi, bis der nächste `push.sh` die Datei zurücksetzt:

```bash
ssh kuechen-display.local 'sudo sed -i "s/^Environment=WECKWORT=.*/Environment=WECKWORT=aus/" /etc/systemd/system/kuechen-dienst.service && sudo systemctl daemon-reload && sudo systemctl restart kuechen-dienst'
```

### Nachsehen per SSH

```bash
# läuft es, hat es das Modell gefunden
ssh kuechen-display.local 'journalctl -u kuechen-dienst -n 40 --no-pager | grep -i -E "weckwort|rezept"'

# live mitlesen: erkannte Wörter, Rezept offen/zu, Wecken, Blättern
ssh kuechen-display.local 'journalctl -u kuechen-dienst -f | grep -i -E "weckwort|rezept"'

# Stand: hört die Erkennung (weckwort), wie viele Wörter, was hält wach, Zähler fürs Wecken
ssh kuechen-display.local "curl -s -H 'X-Kuechen: 1' localhost:8080/lage; echo; curl -s localhost:8080/wach"

# Last der Erkennung
ssh kuechen-display.local 'top -b -n1 -H -p $(systemctl show -p MainPID --value kuechen-dienst) | head -15'
```

### Abnahme am Gerät

Mit Florian, in dieser Reihenfolge. Bis hierher ist nichts davon am Gerät gelaufen.

1. Nach `pi/push.sh`: Journal zeigt `Weckwort bereit (Modell vosk-model-small-de-0.15)`. Die Erweiterung ist neu
   zu laden (Version 17); sonst fehlt die Meldung „Rezept offen“.
2. Rezept öffnen (Koch-Ansicht), `curl -s -H 'X-Kuechen: 1' localhost:8080/lage` zeigt `"weckwort": true`, am Mikro-Knopf steht der
   Punkt. „Weiter“ sagen: Das Rezept blättert, der Punkt wächst kurz, das Journal zeigt `blättern vor`.
   Dasselbe mit „Zurück“. Auf der Übersicht: „Weiter“ startet das Kochen, „Zurück“ tut nichts.
3. Kein Rezept (Heute, Spotify): „Weiter“ sagen, nichts passiert, kein Punkt, kein Journaleintrag.
4. Rezept offen, `RUHE_S=20` setzen (`docs/schlafen.md`), das Display schlafen lassen. „Weiter“ sagen: Das
   Display geht an, das Rezept blättert nicht, im Journal steht `wecken (Display dunkel)`. Weckdauer mit der
   Uhr messen. Danach ein zweites „Weiter“: Es blättert.
5. Elektra: Gespräch beginnen und „Weiter“ sagen. Das Rezept blättert nicht. Beim Beenden des Gesprächs
   dauert es 1,5 Sekunden, bis die Erkennung wieder auswertet. Dasselbe beim Diktat.
6. Elektra spricht lange (Antwort mit „weiter“ im Text): löst nichts aus.
7. Küchengeräusche und Musik: Abzug, Wasserhahn, Spotify auf dem Evoke laufen lassen und mitzählen, wie oft das
   Rezept ungewollt blättert (Journal: `Weckwort „…“`).
8. Last: `top` wie oben, während gesprochen wird und während Ruhe ist.
9. Dienst von Hand beenden und starten: Im Journal steht kein Wecken beim Start eines schlafenden Displays.

### Nicht gemessen

Alles hier ist aus Quelltext und Handbuch, nicht aus einem Lauf am Gerät.

- Ob Vosk auf dem Pi 5 unter Python 3.13 läuft (das Rad `py3-none-manylinux2014_aarch64` für 0.3.45 gibt es
  auf PyPI) und wie hoch die Last der Erkennung ist.
- Ob „weiter“ und „zurück“ im Wörterbuch des Modells stehen (die Grammatik braucht beide) und wie viele Wörter
  die Erkennung trifft, vom Herd, vom Tisch, mit Küchengeräuschen und mit Musik.
- Wie oft „[unk]“ um ein echtes Wort steht und es als „nicht allein gesagt“ durchfällt. Zu viele Verluste:
  `wort_lesen` lockern.
- Die Wartezeit von „Weiter“ gesagt bis Blättern (Erkennung am Ende der Äußerung, Abholen über `/lage` jede
  Sekunde, Taste) und bis zum Einschalten des dunklen Displays (Erkennung, Frage jede Sekunde, `wlopm --on`).
- Ob die Seite bei dunklem Display als `hidden` gilt und ihre Zeitgeber gedrosselt werden. Der Dienst hält
  das Rezept dafür fest, aber ob es nötig ist, ist offen. Ebenso, ob die Rezept-Seite nach dem Einschlafen
  weiter ihre Tasten annimmt, wenn der Befehl beim Display an ankommt.
- Ob Elektras eigene Stimme (Bluetooth, ohne Echounterdrückung) trotz Sperre noch Wörter auslöst, die als
  Nachlauf nach 1,5 Sekunden ankommen.
- Ob Musik auf dem Evoke ungewollt „Weiter“ oder „Zurück“ auslöst.

## Aktivierungswort „Elektra“

Seit #111, Stand 01.01.2027. „Elektra“ beginnt ein Gespräch, so wie der Tipp auf die Figur, und Elektra
grüßt dazu kurz (Abschnitt „Gruß“). „Hey Elektra“ gilt weiterhin. Der Pi
wertet den Ton selbst aus. Bis zum Treffer verlässt kein Ton das Gerät. Der Erkenner ist Hark (Alpha, Paket `hark-ww`,
Version 0.6.0-alpha, im Skript auf einen Commit gepinnt) mit den Suchwörtern „Hey Elektra“ und „Elektra“, Sprache `de`, Stufe `balanced`. Er braucht nur numpy und
onnxruntime, kein PyTorch.

Beide Wörter laufen in einem Hark-Strom, jedes mit eigenen Werten (`HEY_ELEKTRA` und `ELEKTRA` in `pi/dienst/aktivierung.py`).
Beide sind nötig: Sucht Hark nur „Elektra“, erkennt es aus 3 m nur zwei von zehn Rufen „Hey Elektra“.

| Wort | Schwelle | Grenze der ersten Stufe | erkannt aus 3 m, Kanal 1 |
|---|---|---|---|
| „Hey Elektra“ | 2,25 | −0,6 (Standard von Hark) | 9 von 10 |
| „Elektra“ | 1,75 | −1,2 | 10 von 10 |

Hark prüft in zwei Stufen. Die erste ist klein und lässt Kandidaten durch, die zweite bewertet sie. Was die erste Stufe
aufhält, steht nicht im Journal. Die Werte gehören zu Hark v0.6. Mit v0.5 war die Schwelle für „Hey Elektra“ 3,0 (28.12.2026, #211),
weil v0.5 mit seiner eigenen Schwelle (1,5) in einer Woche 30 Mal das Wort meldete, ohne dass danach jemand sprach. v0.6 vergibt
niedrigere Werte. Kandidaten ab 1,5, die unter der Schwelle bleiben, stehen mit ihrem Wert im Journal. Mit diesen Werten
lässt sich die Schwelle nachstellen.

Das bloße „Elektra“ fällt auch mitten in Gesprächen. Dann grüßt das Display und hört zu, und der Ton aus dem Raum geht an die
Bridge und von dort an OpenAI. Spricht danach niemand, endet das Gespräch nach 8 Sekunden (`RUNDFUNK_RUHE_S`). Reden die Leute im Raum
weiter, endet es erst, wenn Elektra 30 Sekunden lang nichts gesagt und nichts erledigt hat (`RUNDFUNK_OHNE_ANTWORT_S`). Antwortet sie,
läuft es länger, höchstens 600 Sekunden. Der erste Satz nach dem Wecken gilt ihr auch ohne Namen, eine Antwort ist also
möglich. Die Zeiten sind die Standardwerte der Bridge. Ein Tipp auf die Figur beendet das Gespräch sofort.

| Lage | „Elektra“ oder „Hey Elektra“ |
|---|---|
| Elektra aus, Display an | Gespräch beginnt: `{"type":"wort","anlass":"weckwort"}` an die Bridge (der Tipp schickt `{"type":"wort"}` ohne Feld), Anzeige „zuhören“, Mikrofon offen; dazu der Gruß |
| Elektra aus, Display dunkel oder Zustand unbekannt | das Display geht an (derselbe Zähler wie beim Weckwort, `GET /wach`) und das Gespräch beginnt; ein Ruf genügt |
| Keine Leitung zur Bridge | wie beim Tipp: der Hinweis „Elektra ist gerade nicht erreichbar“, es beginnt nichts; ein dunkles Display geht trotzdem an |
| Elektra hört zu, denkt oder spricht; ein Diktat läuft; Wiedergabe läuft | nichts, dazu noch 1,5 Sekunden danach. Ein Treffer beendet nie ein laufendes Gespräch und unterbricht Elektra nicht |

Das Feld `anlass` ist neu (rundfunk#338). Solange ein anderes Gerät an telefon-ai verliehen ist (Freisprechen),
ignoriert die Bridge ein „wort“ mit `anlass` „weckwort“: Sie schickt den Zustand „aus“, es öffnet kein Gespräch, der Gruß
spielt trotzdem, weil das Display ihn vor der Entscheidung der Bridge abspielt. Ein Tipp (ohne Feld) öffnet weiter ein
Gespräch. Eine Bridge ohne diese Änderung liest das Feld nicht und verhält sich wie vorher.

Die Rückmeldung ist der Gruß: eine fertige Aufnahme von Elektras Stimme, die das Display sofort selbst abspielt,
ohne Umweg über die Bridge. Der Tipp auf die Figur grüßt nicht. Fehlt jede Aufnahme, gibt es keinen Gruß und
alles andere läuft wie vorher (dann ist die Rückmeldung wie beim Tipp nur die Anzeige „zuhören“).

### Gruß

Es gibt drei Aufnahmen: `pi/ton/gruss-hi.wav`, `gruss-hey.wav` und `gruss-hallo.wav`. Der Dienst lädt beim
Start alle `gruss-*.wav` aus `GRUSS_ORDNER` (Standard `pi/ton` im Repo, `~/kuechen-display/ton` auf dem Pi;
`push.sh` spiegelt die `.wav`-Dateien aus `pi/ton/`) und nimmt bei jedem Treffer zufällig eine. Format: WAV,
PCM 16 Bit, mono, 16 kHz. Der Dienst überspringt eine Datei mit anderem Format und schreibt eine Zeile ins
Journal. Die anderen gelten. Woher die Aufnahmen kommen: `docs/stimme-erzeugen.md`.

- Der Gruß liegt in einer eigenen Warteschlange (`pi/dienst/gruss.py`) und geht in der Wiedergabe vor. Die Bridge
  schickt gleich nach „wort“ den Zustand „zuhören“, und der leert die Wiedergabe; die Gruß-Schlange berührt das
  nicht. Den Gruß beenden der Tipp auf die Figur (`/tipp`), `/stopp` und die Geste Stopp. Auch ein Ausfall von
  `pw-cat` beendet ihn, damit das Mikrofon nicht dauerhaft stumm bleibt.
- Elektra soll den Gruß nicht hören. Sonst hielte sie ihn für Sprache des Nutzers (beim ESP32-Elektra
  „Hi-Taubheit“, rundfunk#48 und #60). Solange der Gruß läuft und danach 0,4 s schickt der Dienst der Bridge
  Stille statt Kanal 0, im selben 60-ms-Takt.
- Gezählt wird in Rahmen, nicht in Sekunden: 7 Rahmen (0,42 s) nach dem letzten Gruß-Rahmen. Beim ESP32 hat die
  Zeitmessung beim Verbindungsaufbau den Satzanfang verschluckt.
- Die Totzeit ist mit 0,4 s kürzer als die 0,8 s beim ESP32. So verliert niemand den Satzanfang, wenn er gleich
  weiterspricht.
- Insgesamt kommt nach dem Treffer rund 0,9 s lang kein Ton bei Elektra an: der Gruß (0,45 bis 0,53 s) plus
  0,42 s Totzeit.
- Während des Grußes und der Totzeit wertet auch Hark nichts aus (gilt als Wiedergabe, dazu die 1,5 s Nachlauf).
- Der Gruß lässt sich nur durch Entfernen der Dateien abschalten (`pi/ton/gruss-*.wav` löschen, `push.sh`); eine
  Lautstärke dafür gibt es nicht, es gilt die Lautstärke der Wiedergabe.

### Wie es funktioniert

- Hark hört auf Kanal 1 des XVF3800, das Gespräch mit der Bridge bleibt auf Kanal 0. `mikro_schleife` liest
  ohnehin alle sechs Kanäle.
- Hark rechnet in einem eigenen Faden (`Lauscher`, wie beim Weckwort), nicht im Mikrofon-Faden: Die zweite Stufe
  braucht auf dem Pi bis zu 104 ms je Kandidat, ein Rahmen ist 60 ms lang. Die Rahmen gehen unverändert hinein
  (960 Proben, float32 in [-1, 1]). Auf dem Mac liefern 60-ms-Rahmen dieselben Treffer wie 80-ms-Blöcke
  (je 9 von 10 Aufnahmen „Hey Elektra“ aus 1 m).
- Nach jedem Treffer setzt der Dienst den Hark-Strom zurück (`reset()`), sonst überhört Hark Folgerufe (#111,
  29.11.2026). Ein frischer Strom beginnt außerdem, sobald die Erkennung wieder Ton bekommt, also nach einem
  Gespräch, Diktat oder einer Wiedergabe. Nach Zeit wird nicht zurückgesetzt.
- Der Dienst lädt Hark erst beim Start und nicht beim Import. Das Laden (beim ersten Mal mit dem Herunterladen der
  Gewichte) läuft in einem eigenen Faden, der Dienst startet nicht erst danach.
- „Weiter“ und „Zurück“ (Vosk, #89) laufen unverändert daneben. Sobald ein Treffer das Gespräch öffnet, ist
  Vosk gesperrt, weil Elektra dran ist. Ob das #115 löst (Vosk hört „Elektra“ als „weiter“), hängt davon ab, wer
  den Ruf zuerst meldet; am Gerät nicht geprüft.

### Einrichten

`pi/install-kiosk.sh` (aufgerufen von `pi/push.sh`) installiert `hark-ww` in `~/kuechen-venv`:

```bash
~/kuechen-venv/bin/pip install "hark-ww @ git+https://github.com/pioborgelt/hark.git@7c225e92b09c74ee508ae8ef543716b806be3cad"  # v0.6.0-alpha plus pioborgelt/hark#3
```

Das Paket gibt es nicht auf PyPI, deshalb braucht der Pi `git` und Netz. Das Skript installiert nur, wenn die
Version 0.6.0a0 noch nicht da ist, und lädt danach die Gewichte (rund 41 MB) nach `~/.cache/hark-v06` vor. Der Ordner steht
als `HARK_CACHE_DIR` im Skript und in der Unit. Er ist nötig, weil v0.5 und v0.6 ihren Ordner gleich nennen: Im Standardordner
`~/.cache/hark` überschreibt die zuletzt gestartete Version die Gewichte der anderen.

Beim Ausrollen braucht der Pi Netz. Kann das Skript v0.6 nicht installieren, bleibt v0.5 im venv. v0.5 kennt die Grenze der
ersten Stufe als Parameter nicht, und dann fällt auch „Hey Elektra“ aus, bis das Skript mit Netz noch einmal lief. Nach dem Ausrollen muss im Journal
`Hark 0.6.0a0` stehen. Lizenz: Der Code steht unter MIT. Die
v0.5-Gewichte sind laut Release-Text auf frei lizenzierten Datensätzen trainiert; eine eigene Lizenzangabe für sie
fehlt im Repo (CC BY-NC 4.0 nennt die README nur für v0.4).

Wie beim Weckwort darf das ausfallen (offline, `git` fehlt): Das Skript nennt den Grund, richtet Dienst, Wächter
und Kiosk trotzdem ein und weist am Ende noch einmal darauf hin. Ein erneuter Lauf mit Netz holt es nach, danach
`sudo systemctl restart kuechen-dienst`. Fehlt das Paket, fehlen die Gewichte oder das Netz beim Start, läuft
der Dienst weiter und schreibt `Aktivierungswort nicht verfügbar: …` ins Journal. Die Tests und die CI brauchen
kein Hark und kein numpy (`pi/requirements-test.txt` bleibt wie es ist).

### Abschalten

Nur das bloße „Elektra“ abschalten, „Hey Elektra“ bleibt: in `pi/dienst/kuechen-dienst.service` die Zeile `Environment=BARE_ELEKTRA=an`
auf `aus` setzen und `pi/push.sh` ausführen. Fehlt die Zeile oder steht dort etwas anderes, gilt ebenfalls nur „Hey Elektra“. Direkt auf dem Pi,
bis der nächste `push.sh` die Datei zurücksetzt:

```bash
ssh kuechen-display.local 'sudo sed -i "s/^Environment=BARE_ELEKTRA=.*/Environment=BARE_ELEKTRA=aus/" /etc/systemd/system/kuechen-dienst.service && sudo systemctl daemon-reload && sudo systemctl restart kuechen-dienst'
```

Das ganze Aktivierungswort abschalten: In derselben Datei steht die Zeile `Environment=AKTIVIERUNG=an`. Auf `aus` setzen und
`pi/push.sh` ausführen; im Journal steht dann `Aktivierungswort aus`. Ein anderer Wert ist ein Fehler im
Journal, und das Aktivierungswort bleibt aus. Direkt auf dem Pi, bis der nächste `push.sh` die Datei zurücksetzt:

```bash
ssh kuechen-display.local 'sudo sed -i "s/^Environment=AKTIVIERUNG=.*/Environment=AKTIVIERUNG=aus/" /etc/systemd/system/kuechen-dienst.service && sudo systemctl daemon-reload && sudo systemctl restart kuechen-dienst'
```

### Ton der Treffer anhören

Seit 01.01.2027 (#211). Hark meldet das Wort manchmal, ohne dass jemand ruft. Was es dann gehört hat, zeigt der gespeicherte
Ton. Bei jedem Treffer und bei jedem verworfenen Kandidaten ab 1,5 schreibt der Dienst die letzten drei Sekunden von Kanal 1 in
eine WAV-Datei. In den Dateien können Gespräche aus der Küche zu hören sein. Deshalb gilt:

- Die Dateien liegen nur auf dem Pi, in `~/.local/share/kuechen-display/treffer-ton`. Nur der Benutzer `florian` kann sie lesen.
- Es gibt höchstens 50 Dateien. Nach 14 Tagen löscht der Dienst sie, auch wenn das Speichern abgeschaltet ist. Er prüft das
  beim Start, jede Stunde und nach jeder neuen Datei.
- Ohne Treffer und ohne Kandidaten ab 1,5 schreibt der Dienst keinen Ton auf die Karte. Die letzten drei Sekunden stehen nur im Arbeitsspeicher.

Der Dateiname nennt Zeit, Wort, Hark-Version, Wert und Ergebnis, zum Beispiel
`treffer-2027-01-02_18-04-11-250_hey-elektra_hark-0.6.0a0_2.04_verworfen.wav`. Beim bloßen Wort steht dort `elektra`.
Werte aus v0.5 und v0.6 lassen sich nicht vergleichen. Dateien ohne Wort und Version stammen von v0.5.
Ein Ruf kann zwei Dateien ergeben: „verworfen“ für das eine Wort und kurz danach „erkannt“ für das andere. Beim Auswerten die Zeiten vergleichen. Das Journal nennt dazu
den Pegel der lautesten und der leisesten Stelle. Zum Vergleich: In den Aufnahmen vom 29.11.2026 hat ein Ruf aus 3 m
an der lautesten Stelle etwa −45 dBFS. Der ruhige Raum hat etwa −82 dBFS. Die Dateien sind also leise. Zum Anhören die Lautstärke am Mac hochdrehen.

Auf den Mac holen:

```bash
mkdir -p ~/weckwort-probe/treffer && scp 'kuechen-display.local:.local/share/kuechen-display/treffer-ton/*.wav' ~/weckwort-probe/treffer/
```

Die Kopien auf dem Mac musst du selbst löschen.

Alle Dateien auf dem Pi sofort löschen:

```bash
ssh kuechen-display.local 'rm -f ~/.local/share/kuechen-display/treffer-ton/treffer-*.wav'
```

Abschalten: in `pi/dienst/kuechen-dienst.service` die Zeile `Environment=TREFFER_TON=an` auf `aus` setzen und `pi/push.sh` ausführen.
Fehlt die Zeile oder steht dort etwas anderes als `an`, speichert der Dienst keinen Ton.

### Im Journal

```bash
ssh kuechen-display.local 'journalctl -u kuechen-dienst -f | grep -i aktivierung'
```

| Zeile | Bedeutung |
|---|---|
| `Aktivierungswort bereit („Hey Elektra“ und „Elektra“, Hark 0.6.0a0, Kanal 1)` | Hark ist geladen, die Erkennung läuft |
| `Aktivierungswort „Elektra“: Treffer 2.51, Schwelle 1.75` | erkannt; in den Anführungszeichen steht das Wort, Display war an; das Gespräch beginnt |
| `… Treffer 2.51, Schwelle 1.75, wecken (Display dunkel), Zähler 3` | erkannt, Display war dunkel oder unbekannt; geweckt und Gespräch begonnen |
| `Aktivierungswort „Hey Elektra“: Treffer 1.66 verworfen, unter der Schwelle 2.25` | Hark meldet das Wort, aber zu schwach; nichts passiert (#211) |
| `Aktivierungswort: Ton der Treffer wird gespeichert` | nach „bereit“: `TREFFER_TON` steht auf `an`, sonst „wird nicht gespeichert“ |
| `Aktivierungswort: Ton gespeichert (treffer-….wav), lauteste Stelle -52 dBFS, leiseste -81 dBFS` | drei Sekunden Ton zu diesem Treffer liegen auf dem Pi (Abschnitt „Ton der Treffer anhören“) |
| `Aktivierungswort: Ton nicht gespeichert: …` | die Datei ließ sich nicht schreiben, zum Beispiel weil die Karte voll ist; die Erkennung läuft weiter |
| `Aktivierungswort „…“: Treffer … verworfen, ein Gespräch ist dran` | ein Treffer kam an, während Elektra, ein Diktat oder die Wiedergabe dran waren |
| `Aktivierungswort nicht verfügbar: …` | Paket, Gewichte oder Netz fehlten beim Start; das Aktivierungswort ist aus bis zum Neustart |
| `Gruß bereit: gruss-hallo.wav, gruss-hey.wav, gruss-hi.wav (…)` | beim Start: diese Dateien sind geladen |
| `Gruß nach „Hey Elektra“: Datei übersprungen: … Hz …` | beim Start: eine Datei hat das falsche Format, die anderen gelten |
| `Kein Gruß nach „Hey Elektra“: …` | beim Start, einmal: keine `gruss-*.wav` da oder keine brauchbar; es gibt keinen Gruß |
| `Gruß: spielt (n Rahmen)` | ein Treffer hat den Gruß gestartet |
| `Gruß: beendet (Tipp)` | Tipp, Stopp oder Geste Stopp haben den Gruß abgebrochen |
| `Aktivierungswort aus (AKTIVIERUNG=aus in der Unit)` | abgeschaltet |
| `BARE_ELEKTRA='…' geht nicht (an oder aus), …` | ungültiger Wert, es gilt nur „Hey Elektra“ |
| `AKTIVIERUNG='…' geht nicht (an oder aus), …` | ungültiger Wert, das Aktivierungswort bleibt aus |
| `Erkennung kommt nicht mit, … Rahmen verworfen` | Hark rechnet langsamer, als der Ton ankommt |
| `Erkennung ausgefallen, das Aktivierungswort ist aus bis zum Neustart` | Hark hat beim Rechnen eine Ausnahme geworfen (Traceback darüber); der Dienst läuft weiter |
| `Aktivierungswort: Gespräch läuft schon, nichts zu tun` | ein Tipp kam dem Treffer um Sekundenbruchteile zuvor; der Treffer ändert nichts |

### Nicht gemessen

Stand 06.12.2026. Hark v0.5 läuft seit 16:37 im Dienst auf dem Pi (PR #136). Die ersten beiden Rufe kamen an, beim ersten war das Display dunkel und ging an. Den Gruß gibt es seit 17:44 (PR #137). Nach einem Test sagte Florian: Der Gruß klingt gut, der Anfang der Frage kam an. Die Messungen stehen in #111 und in `docs/weckwort-probe.md`.

Hark v0.6 und das bloße „Elektra“ sind am 01.01.2027 mit Aufnahmen und einem Live-Lauf aus 3 m gemessen (#111), noch nicht über Tage im Dienst.
In 144 Sätzen mit ähnlichen Wörtern (Mac-Stimmen) lösen beide Wörter zusammen 36 Mal aus, am häufigsten bei „Hey Alexa, mach das
Licht an“, „Hey, Elektroschrott kommt in die andere Tonne“ und „Elektra spielt heute im Theater“. Mit v0.5 und „Hey Elektra“
allein waren es 27.

Weiter offen:

- Wie oft das bloße „Elektra“ bei Gesprächen im Raum falsch auslöst.
- Fehlauslöser im Gespräch und über einen Abend mit Musik und Fernseher (Elektriker, Elektrik, Elektronik waren auf dem Mac die Fehltreffer).
- Ob Kanal 1 eine Echounterdrückung hat. Das betrifft das Hineinrufen, während das Display spricht.
- Eine zweite Stimme: Karin mit „Hey Elektra“ am Board.
- Dauerbetrieb über Stunden.
- Ob die Totzeit von 0,4 s bei jedem Raumhall und jeder Bluetooth-Verzögerung reicht. Sie ist nicht systematisch gemessen. Ein Gespräch am Display belegt nicht, dass sie immer reicht.
- Die Wartezeit von „Hey Elektra“ bis zum offenen Mikrofon, auch aus dunklem Display.

## Einrichten

Alles vom Mac aus, im Checkout von `kuechen-display`.

**1. Token auf den Pi bringen.** Das Token der Bridge steht als `RUNDFUNK_GERAETE_TOKEN` im
1Password-Environment `kuechen-display/.env` und kommt mit `pi-env-push.sh` auf den Pi. Die
Schritte stehen in `docs/datenweg.md`, Abschnitt „Einrichten“. Bis das Environment eingerichtet
ist, gilt die frühere Datei `~/.config/kuechen-display/geraete-token` weiter.

**2. Gerätewerte für die Bridge einspielen.** Das braucht sudo auf raspi-agent und startet die
Bridge neu. Ein laufendes Gespräch mit Elektra im Studio bricht dabei ab.

```bash
scp pi/bruecke/geraete.conf raspi-agent.local:/tmp/geraete.conf
```

```bash
ssh -t raspi-agent.local 'sudo install -D -m 644 /tmp/geraete.conf /etc/systemd/system/rundfunk.service.d/geraete.conf && sudo systemctl daemon-reload && sudo systemctl restart rundfunk && systemctl is-active rundfunk'
```

**3. Dateien auf den Pi und einrichten.**

```bash
pi/push.sh
```

Das Skript spiegelt `pi/`, die Wetterbilder und die Figur (F2), ruft auf dem Pi
`install-kiosk.sh` auf und lädt den Kiosk neu. Einzelheiten: `docs/deploy.md`.

`install-kiosk.sh` legt `~/kuechen-venv` (`websockets`, `vosk`) und `~/gesten-venv` (MediaPipe) an,
installiert beide Units, startet `kuechen-dienst` neu und schaltet `kuechen-gesten` ein (`enable` und Neustart).

## Prüfen

```bash
ssh kuechen-display.local 'journalctl -u kuechen-dienst -n 20 --no-pager'
```

Nach dem Start steht dort „Mit der Bridge verbunden: … als kueche“. Bei einem Gespräch folgen
Zeilen wie `Zustand: zuhoeren`, `Zustand: sprechen`. Auf der Seite mit `?debug=1` zeigt die Zeile
unten links Elektras Zustand.

Unterläufe in Elektras Stimme (#138): Jede Stille mitten im Sprechen steht als
`Wiedergabe: Unterlauf beim Sprechen, N ms Stille` im Journal.

```bash
ssh kuechen-display.local 'journalctl -u kuechen-dienst --since today --no-pager | grep Unterlauf'
```

Eine Stille ab 10 Takten (600 ms) gilt als Pause und kommt nicht ins Journal.

Den Vorpuffer schaltet man mit `MINDEST` und `MAX_WARTEN` in `pi/dienst/vorpuffer.py` ein.
Beide stehen auf 1. Werte über 1 lassen den Dienst nach einem Unterlauf warten. Beide Werte
zusammen erhöhen, sonst bleibt die Wartezeit gleich. Der Vertrag (`pi/dienst/vertrag.py`)
erlaubt höchstens 0,3 s, das sind etwa 5 Takte.

Rückstand in der Pipe zu `pw-cat` (#187): Alles, was in der Pipe liegt, spielt später. Der Inhalt der Pipe
schwankt höchstens um 240 ms und wächst auch nach Tagen Laufzeit nicht. Nachmessen, 32000 Byte sind 1 s:

```bash
ssh kuechen-display.local 'python3 - $(pgrep -n -f "^pw-cat --playback")' <<'EOF'
import fcntl, os, struct, sys, termios
fd = os.open(f"/proc/{sys.argv[1]}/fd/0", os.O_RDONLY | os.O_NONBLOCK)  # stdin von pw-cat
n = struct.unpack("i", fcntl.ioctl(fd, termios.FIONREAD, b"\0\0\0\0"))[0]
print(n / 32000, "s in der Pipe")
EOF
```

Der Dienst begrenzt den Rückstand selbst: Liegt der Sockel (Minimum der letzten 5 Messungen) über
60 ms, entfällt ein Rahmen Stille. Stimme, Gruß und Weckerton entfallen nie. Ab 500 ms Sockel steht
einmal je Episode `Rückstand in der Pipe` im Journal, scheitert die Messung, einmal `Füllstand der
Pipe nicht lesbar`:

```bash
ssh kuechen-display.local 'journalctl -u kuechen-dienst --since today --no-pager | grep -E "Rückstand|Füllstand"'
```

Normalbetrieb am Gerät gemessen (20.12.2026, vor dem Fix, 40 s mit 2 ms Abstand, `pw-cat` seit 23 min): Die Soundkarte liest unregelmäßig, 3840 Byte in 79 % der 301 Lesungen, 5760 Byte in 16 %, 1920 Byte in 4 %, Abstände 85 bis 173 ms (Median 128). Der Füllstand lag zwischen 0 und 180 ms, im Mittel bei 71 ms, 18 % der Zeit leer. Das Minimum über 5 Messungen im Abstand von 60 ms war höchstens 60 ms und lag in 0 von 4000 Takten darüber, die Schwelle löst im Normalbetrieb also nicht aus. Nach dem Ende des Lesers meldet FIONREAD am Schreibende die alten Bytes weiter (5000 geschrieben, 5000 gemeldet), deshalb prüft die Schleife beim Überspringen zusätzlich `poll()`.

Die Wirkung des Fixes selbst ist am Gerät noch nicht gemessen; die Befehlszeile oben ist nicht auf dem Pi ausprobiert.

Nur die Ereignisse ansehen, die die Seite bekommt:

```bash
ssh kuechen-display.local 'curl -sN http://127.0.0.1:8080/ereignisse'
```

Einen Text in der Zeile der Seite anzeigen (zum Beispiel Anweisungen beim Messen):

```bash
ssh kuechen-display.local 'curl -s -X POST -H "X-Kuechen: 1" -d "{\"text\": \"Hallo\"}" http://127.0.0.1:8080/hinweis'
```

## Kamera im Alltag

Seit dem 16.12.2026 läuft `kuechen-gesten` dauerhaft und startet mit dem Pi (Entscheidung Florian,
sie ersetzt „Kamera nur beim Testen“ vom 8.11.2026). Wofür: die flache Hand beendet einen läutenden
Timer, und Wischen blättert die Schritte eines offenen Rezepts. Die Bilder bleiben auf dem Pi: Die
Kamera wird im Dienst gelesen, MediaPipe wertet sie im selben Prozess aus, nichts wird gespeichert oder
gesendet. Es gehen nur die erkannten Gesten (`wischen`, `stopp`) und die Handposition für die
Debug-Zeile an den Küchen-Dienst auf `127.0.0.1`.

Anhalten, etwa zum Messen oder mit `rpicam-hello` (Kamera und Dienst gehen nicht gleichzeitig):

```bash
ssh kuechen-display.local 'sudo systemctl stop kuechen-gesten'
```

Danach wieder starten (nach einem Neustart des Pi oder `pi/push.sh` läuft sie ohnehin wieder):

```bash
ssh kuechen-display.local 'sudo systemctl start kuechen-gesten'
```

Last und Fehlauslöser im Alltag sind noch nicht gemessen (kuechen-display#2). Das Journal zeigt jede
Minute die Zeile `Kamera: … Bilder/s, … CPU … %` und jede Geste als `Geste: {...}`:

```bash
ssh kuechen-display.local 'journalctl -u kuechen-gesten -f | grep -E "Geste|Kamera:"'
```

### Gesten blättern das Rezept

Der Weg vom Wischen zum Rezeptschritt: `gesten.py` erkennt das Wischen und schickt `POST /geste` an den
Küchen-Dienst. Ist die Kiosk-Seite vorn, bekommt sie die Geste als Ereignis und blättert die Seiten. Ist
ein Rezept von mise-en-place offen (die Rückweg-Erweiterung meldet es alle 2 s mit `POST /rezept`), legt der
Dienst stattdessen den Befehl `rezeptschritt` mit `vor` (nach links gewischt) oder `zurueck` (nach rechts) ab.
Die Erweiterung holt ihn über `/lage` und schickt `ArrowRight` oder `ArrowLeft` an die Koch-Ansicht: derselbe
Weg wie beim Weckwort. Bei dunklem Display geschieht nichts. Die Stopp-Geste geht dagegen immer weiter.
Am Display geprüft am 16.12.2026 (#2).

Die Kamera ist nicht pausiert, während das Display schläft. Der Dienst kennt den Zustand (`/wach?dunkel=`).
Seit #172 weckt ein läutender Timer das Display und hält es wach (siehe „Timer“), die flache Hand
erreicht also auch nach dem Wecken die Kamera. Pausieren ließe sich die Kamera im Schlaf damit erst,
wenn der Alarm sie wieder anschaltet, bevor jemand die Hand hebt. Das ist nicht gebaut und hier nur
als Möglichkeit festgehalten.

### Einstellen

Handgröße: Nur eine nahe Hand zählt. Gemessen wird der mittlere Abstand von Handgelenk zu den vier
Fingeransätzen in Bildhöhen. Standardgrenze 0,15, zwischen Maus und Tastatur (0,07 bis 0,13) und naher Hand
(0,17 bis 0,28). In der Küche hängt die Kamera über dem Display, dort kann die Grenze anders liegen: mit
`GESTEN_HAND_MIN` in der Unit ändern (`Environment=GESTEN_HAND_MIN=0.18`, `systemctl daemon-reload`, Neustart),
`0` schaltet sie aus. Die Debug-Zeile (`?debug=1`) zeigt die aktuelle Handgröße (`groesse`) im Ereignis `hand`.

Was die Kamera sieht, zeigt `rpicam-hello` als Fenster über dem Kiosk. Vorher den Kameradienst
stoppen, beide zusammen gehen nicht:

```bash
ssh kuechen-display.local 'sudo systemctl stop kuechen-gesten; WAYLAND_DISPLAY=wayland-0 XDG_RUNTIME_DIR=/run/user/1000 setsid -f rpicam-hello -t 120000 --viewfinder-width 960 --viewfinder-height 540 </dev/null >/dev/null 2>&1'
```

Handpunkte mitschneiden, mit Anweisungen und Countdown auf dem Display:

```bash
ssh kuechen-display.local 'sudo systemctl set-environment GESTEN_PUNKTE=1 && sudo systemctl restart kuechen-gesten'
```

```bash
ssh kuechen-display.local 'sh ~/kuechen-display/werkzeuge/handpunkte_messen.sh "Nach links wischen|12" "Tippen|12"'
```

```bash
ssh kuechen-display.local 'sudo systemctl unset-environment GESTEN_PUNKTE; sudo systemctl stop kuechen-gesten'
```

Ohne Argumente misst das Skript die sechs Handhaltungen vom 8.11.2026. Der Mitschnitt liegt in
`/tmp/handpunkte.txt`, die Abschnittsgrenzen in `/tmp/handpunkte-marken.txt`.

## Messwerte vom 8.11.2026

- Erste Antwort: Der Aufbau der Live-Sitzung bei OpenAI dauert im Studio im Median 2,3 s
  (66 Gespräche in 7 Tagen, 1,3 bis 3,8 s), in der Küche einmal 3,1 s. Ab der zweiten Frage
  liegen 0,1 bis 0,3 s zwischen „gehört“ und dem ersten Ton. Das Display verzögert nichts.
- Ende zu Ende: Uhrzeit, `seite_zeigen` morgen und heute mit Quittung, Abbruch per Tipp.
- Gesten: siehe `docs/kiosk-und-gesten.md`.

## Offen

- rundfunk braucht eine Nachricht `ende`, damit ein Tipp die Live-Sitzung sofort schließt, und
  Werkzeuge für „vor“ und „zurück“, damit man per Sprache blättern kann.
- Echounterdrückung ist mit Bluetooth nicht prüfbar. Sie braucht den Lautsprecher am XVF3800.
