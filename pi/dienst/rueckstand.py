"""Rückstand in der Pipe zu pw-cat begrenzen (kuechen-display#187).

Die Wiedergabe schreibt alle 60 ms (Takt des Pi) einen Rahmen an pw-cat. Die Soundkarte
verbraucht im Takt ihres eigenen Quarzes. Läuft sie etwas langsamer, wächst der Inhalt der Pipe:
Gemessen waren es nach 33,7 h rund 5,8 s, direkt nach dem Dienststart 0 bis 120 ms. Alles, was
danach gespielt wird, kommt entsprechend später, und Verwerfen wirkt nicht auf das, was schon in
der Pipe liegt.

Gegenmittel: Vor dem Schreiben den Füllstand der Pipe lesen (FIONREAD). Liegt zu viel darin,
entfällt ein Rahmen, aber nur ein Rahmen Stille. Stimme, Gruß und Weckerton gehen immer hinaus.

Der Füllstand schwankt im Normalbetrieb um bis zu 120 ms, weil die Soundkarte blockweise liest
(PipeWire-Quantum 2048 bei 48 kHz, dazu 960 bei 16 kHz). Ein einzelner hoher Wert ist deshalb
kein Rückstand. Entschieden wird nach dem Minimum der letzten FENSTER Messungen: Das Minimum
folgt dem Sockel unter dem Sägezahn. FENSTER Takte (300 ms) sind länger als eine Blockperiode.
Übersprungen wird ab einem Sockel von mehr als SCHWELLE_S (60 ms, ein Rahmen). Der Auftrag nannte
etwa 120 ms für den Rohwert. Beim Minimum über das Fenster ist der Sockel im Normalbetrieb 0 und die
Schwankung steckt schon draußen, darum reicht 60 ms und lässt Luft zum Vertrag (0,3 s): Es bleiben
höchstens Sockel 60 ms plus 120 ms Schwankung plus ein Rahmen, also etwa 240 ms. In der Simulation
(test_rueckstand.py) bei 1 % langsamerem Verbraucher: höchster Stand 240 ms, nie trocken.

Reine Logik (test_rueckstand.py); nur `fuellstand` fasst ein Dateihandle an.
"""

from __future__ import annotations

import fcntl
import struct
import termios
from collections import deque

BYTES_PRO_S = 32000  # 16 kHz, s16, mono
SCHWELLE_S = 0.06  # Sockel, ab dem Stille entfällt
MELDE_S = 0.5  # Sockel, ab dem eine Zeile ins Journal geht
FENSTER = 5  # Messungen (Takte), über die das Minimum gebildet wird


def fuellstand(fd: int) -> int | None:
    """Bytes, die in der Pipe liegen (FIONREAD, Linux und macOS). None, wenn der Aufruf scheitert."""
    try:
        puffer = fcntl.ioctl(fd, termios.FIONREAD, struct.pack("i", 0))
    except (OSError, ValueError):
        return None
    return struct.unpack("i", puffer)[0]


class Rueckstand:
    """Zustand je pw-cat-Prozess; für einen neuen Prozess ein neues Objekt."""

    def __init__(
        self,
        schwelle_s: float = SCHWELLE_S,
        melde_s: float = MELDE_S,
        fenster: int = FENSTER,
    ):
        self.schwelle = schwelle_s * BYTES_PRO_S
        self.melde = melde_s * BYTES_PRO_S
        self.messungen: deque[int] = deque(maxlen=fenster)
        self.uebersprungen = 0
        self.gemeldet = False  # in dieser Episode ging schon eine Zeile raus
        self.ausgefallen = False  # FIONREAD scheiterte, einmal gemeldet

    def schreiben(self, fuell: int | None, stille: bool) -> tuple[bool, str | None]:
        """Entscheidung für den nächsten Takt: (soll der Rahmen geschrieben werden, Zeile fürs
        Journal oder None). `fuell` ist der Füllstand in Bytes vor dem Schreiben, `stille` sagt,
        dass der Rahmen reine Stille ist. Nur Stille darf entfallen."""
        if fuell is None:
            meldung = None
            if not self.ausgefallen:
                self.ausgefallen = True
                meldung = "Wiedergabe: Füllstand der Pipe nicht lesbar, spiele ohne Begrenzung (#187)"
            return True, meldung
        self.messungen.append(fuell)
        sockel = min(self.messungen)
        meldung = None
        if sockel > self.melde:
            if not self.gemeldet:
                self.gemeldet = True
                meldung = (
                    f"Wiedergabe: {round(sockel / BYTES_PRO_S * 1000)} ms Rückstand in der Pipe, "
                    "überspringe Stille (#187)"
                )
        elif sockel <= self.schwelle:
            self.gemeldet = False
        if stille and sockel > self.schwelle:
            self.uebersprungen += 1
            return False, meldung
        return True, meldung
