Aufnahmen, die der Küchen-Dienst selbst abspielt. `push.sh` spiegelt die `.wav`-Dateien nach
`~/kuechen-display/ton/` auf dem Pi.

`gruss-hi.wav`, `gruss-hey.wav` und `gruss-hallo.wav` sind die Grüße nach „Hey Elektra“ (WAV, PCM16, mono,
16 kHz). Der Dienst lädt beim Start alle `gruss-*.wav` und spielt je Treffer zufällig eine. Ohne
Dateien gibt es keinen Gruß. Elektra hat die Wörter am 06.12.2026 im Gespräch live gesagt, mitgeschnitten am
Display. Herkunft: `docs/stimme-erzeugen.md`, Abschnitt „Gruß nach Hey Elektra“.
