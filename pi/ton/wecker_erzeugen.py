"""Erzeugt wecker.wav, den Weckerton der Timer (kuechen-display#49).

Kurze Pieptöne in Vierergruppen, Braun-Wecker-Stil wie in #15: vier Töne zu 2 kHz, dann eine Pause.
Eine Gruppe dauert 1,5 s; der Küchen-Dienst spielt die Datei im Kreis, solange ein Timer läutet
(höchstens zwei Minuten). Nur Standardbibliothek, kein Netz.

    python3 pi/ton/wecker_erzeugen.py            # schreibt pi/ton/wecker.wav
    python3 pi/ton/wecker_erzeugen.py ausgabe.wav

Format wie die Grüße: WAV, PCM16, mono, 16 kHz. Pegel -9 dBFS, damit die Summe mit Elektras Stimme
nicht übersteuert (der Dienst senkt den Ton unter Sprache zusätzlich ab).
"""

import math
import struct
import sys
import wave
from pathlib import Path

RATE = 16000
FREQUENZ = 2000.0
PIEP_S = 0.09
LUECKE_S = 0.08
GRUPPEN_PAUSE_S = 0.82
TOENE = 4
PEGEL = 0.35  # etwa -9 dBFS
ANSTIEG_S = 0.005  # weiches Ein- und Ausblenden gegen Knacken


def piep() -> list[int]:
    n = int(PIEP_S * RATE)
    ansteig = int(ANSTIEG_S * RATE)
    proben = []
    for i in range(n):
        huelle = min(1.0, i / ansteig, (n - 1 - i) / ansteig)
        proben.append(
            int(32767 * PEGEL * huelle * math.sin(2 * math.pi * FREQUENZ * i / RATE))
        )
    return proben


def gruppe() -> list[int]:
    proben: list[int] = []
    for _ in range(TOENE):
        proben += piep() + [0] * int(LUECKE_S * RATE)
    return proben + [0] * int(GRUPPEN_PAUSE_S * RATE)


def schreiben(pfad: Path) -> None:
    proben = gruppe()
    with wave.open(str(pfad), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(struct.pack(f"<{len(proben)}h", *proben))


if __name__ == "__main__":
    ziel = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else Path(__file__).with_name("wecker.wav")
    )
    schreiben(ziel)
    print(f"{ziel}: {len(gruppe()) / RATE:.2f} s")
