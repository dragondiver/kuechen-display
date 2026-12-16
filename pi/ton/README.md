Aufnahmen, die der Küchen-Dienst selbst abspielt. `push.sh` spiegelt die `.wav`-Dateien nach
`~/kuechen-display/ton/` auf dem Pi.

`gruss-hi.wav`, `gruss-hey.wav` und `gruss-hallo.wav` sind die Grüße nach „Hey Elektra“ (WAV, PCM16, mono,
16 kHz). Der Dienst lädt beim Start alle `gruss-*.wav` und spielt je Treffer zufällig eine. Ohne
Dateien gibt es keinen Gruß. Elektra hat die Wörter am 06.12.2026 im Gespräch live gesagt, mitgeschnitten am
Display. Herkunft: `docs/stimme-erzeugen.md`, Abschnitt „Gruß nach Hey Elektra“.

## wecker.wav (kuechen-display#49)

Weckerton der Timer: vier Pieptöne zu 2 kHz, dann Pause, 1,5 s, mono, 16 kHz, PCM16. Selbst erzeugt mit
`wecker_erzeugen.py` (nur Standardbibliothek, keine fremde Aufnahme); `test_wecker_erzeugen.py` prüft, dass die
Datei im Repo genau dieser Ausgabe entspricht. `push.sh` kopiert sie mit den anderen `*.wav`. Der Dienst
spielt sie im Kreis, solange ein Timer läutet (`pi/dienst/timer.py`).
