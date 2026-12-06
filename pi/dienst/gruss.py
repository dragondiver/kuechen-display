"""Gruß nach „Hey Elektra“ (kuechen-display#111).

Nach einem Treffer des Aktivierungsworts spielt das Display selbst eine fertige Aufnahme von Elektras
Stimme ab. Es liegen mehrere im Ordner (`gruss-*.wav`: „Hi“, „Hey“, „Hallo“), je Treffer wird zufällig
eine gewählt. Beim Tipp auf die Figur gibt es keinen Gruß. Über die Bridge läuft nichts.

- Eigene Warteschlange, nicht die der Wiedergabe. Gleich nach „wort“ schickt die Bridge „zuhoeren“,
  und jeder Zustand außer „sprechen“ leert die Wiedergabe (vertrag.py, Aktion „verwerfen“). Läge der
  Gruß dort, wäre er weg, bevor er hörbar wird. Die Gruß-Schlange leert nur `stoppen()`: der Tipp
  oder die Geste Stopp.
- Solange der Gruß läuft und danach noch `NACH_S` schickt der Dienst der Bridge Stille statt Kanal 0,
  sonst hört Elektra sich selbst („Hi-Taubheit“, rundfunk#48/#60). Die Totzeit ist 0,4 s statt 0,8 s,
  damit niemand, der gleich weiterspricht, den Satzanfang verliert. Gezählt wird in Rahmen, nicht
  in Sekunden: Zeitmessung beim Verbindungsaufbau hat in rundfunk den Satzanfang verschluckt.
  Ein Mikrofonrahmen und ein Wiedergaberahmen dauern beide 60 ms.

Reine Logik ohne pw-cat und Netz (test_gruss.py).
"""

from __future__ import annotations

import math
import random
import threading
import wave
from collections import deque
from pathlib import Path

from vertrag import RAHMEN_BYTES, RAHMEN_PROBEN, RATE

NACH_S = 0.4
# Aufrunden: 0,4 s sind 6,67 Rahmen; lieber 7 (0,42 s) als 6 (0,36 s).
NACH_RAHMEN = math.ceil(NACH_S * RATE / RAHMEN_PROBEN)
HINWEIS = "Herkunft der Dateien: docs/stimme-erzeugen.md, Abschnitt Gruß"
MUSTER = "gruss-*.wav"


def rahmen_lesen(pfad: Path) -> tuple[list[bytes] | None, str | None]:
    """Liest eine WAV (PCM16, mono, 16 kHz) in Rahmen zu 60 ms; der letzte wird mit Stille
    aufgefüllt. Gibt (Rahmen, None) oder (None, Fehlertext) zurück."""
    try:
        with wave.open(str(pfad), "rb") as w:
            kanaele, breite, rate = w.getnchannels(), w.getsampwidth(), w.getframerate()
            if (kanaele, breite, rate) != (1, 2, RATE):
                return None, (
                    f"{pfad} ist {kanaele} Kanal/Kanäle, {breite * 8} Bit, {rate} Hz; "
                    f"gebraucht wird mono, 16 Bit, {RATE} Hz ({HINWEIS})"
                )
            roh = w.readframes(w.getnframes())
    except FileNotFoundError:
        return None, f"{pfad} fehlt ({HINWEIS})"
    except (wave.Error, EOFError, OSError) as fehler:
        return None, f"{pfad} ist keine brauchbare WAV-Datei: {fehler} ({HINWEIS})"
    if not roh:
        return None, f"{pfad} ist leer ({HINWEIS})"
    rahmen = [roh[i : i + RAHMEN_BYTES] for i in range(0, len(roh), RAHMEN_BYTES)]
    rahmen[-1] = rahmen[-1].ljust(RAHMEN_BYTES, b"\0")
    return rahmen, None


class Gruss:
    """Zustand des Grußes. Kennt weder pw-cat noch Bridge. Zwei Fäden greifen zu: die
    Wiedergabe-Schleife (`naechster`) und die Mikro-Schleife (`stumm`), dazu der Faden von Hark
    und die HTTP-Fäden (`starten`, `stoppen`); alles unter einer Sperre."""

    def __init__(self, zufall=random.choice) -> None:
        self.zufall = zufall  # im Test ersetzbar
        self.kandidaten: list[list[bytes]] = []  # je Datei die Rahmen
        self.rahmen: list[bytes] = []  # die Rahmen des zuletzt gestarteten Grußes
        self.offen: deque[bytes] = deque()
        self.nach = 0  # Mikrofonrahmen Stille, die nach dem letzten Rahmen noch folgen
        self.gespielt = False
        self.sperre = threading.Lock()

    def laden(self, pfad: Path) -> str | None:
        """Eine einzelne Datei als einzigen Gruß. None bei Erfolg, sonst der Fehlertext."""
        rahmen, fehler = rahmen_lesen(pfad)
        with self.sperre:
            self.kandidaten = [rahmen] if rahmen else []
        return fehler

    def laden_ordner(self, ordner: Path) -> tuple[list[str], list[str]]:
        """Alle `gruss-*.wav` im Ordner. Gibt (geladene Namen, Fehlertexte) zurück; eine Datei mit
        falschem Format wird übersprungen und steht in den Fehlertexten. Fehlt der Ordner oder liegt
        keine Datei darin, ist die Liste der Namen leer und ein Fehlertext sagt es."""
        dateien = sorted(ordner.glob(MUSTER)) if ordner.is_dir() else []
        if not dateien:
            with self.sperre:
                self.kandidaten = []
            return [], [f"keine {MUSTER} in {ordner} ({HINWEIS})"]
        kandidaten, namen, fehler = [], [], []
        for datei in dateien:
            rahmen, f = rahmen_lesen(datei)
            if rahmen:
                kandidaten.append(rahmen)
                namen.append(datei.name)
            else:
                fehler.append(f)
        with self.sperre:
            self.kandidaten = kandidaten
        return namen, fehler

    def verfuegbar(self) -> bool:
        return bool(self.kandidaten)

    def starten(self) -> bool:
        """Wählt einen Gruß und legt ihn in die Schlange. False, wenn keiner geladen ist."""
        with self.sperre:
            if not self.kandidaten:
                return False
            self.rahmen = self.zufall(self.kandidaten)
            self.offen = deque(self.rahmen)
            self.nach = 0
            self.gespielt = False
            return True

    def naechster(self) -> bytes | None:
        """Der nächste Rahmen für pw-cat, None wenn nichts zu spielen ist. Mit dem letzten Rahmen
        beginnt die Totzeit, in derselben Sperre: sonst gäbe es einen Rahmen Lücke."""
        with self.sperre:
            if not self.offen:
                return None
            rahmen = self.offen.popleft()
            self.gespielt = True
            if not self.offen:
                self.nach = NACH_RAHMEN
            return rahmen

    def stoppen(self) -> bool:
        """Tipp oder Geste Stopp: den Rest des Grußes verwerfen. War schon etwas zu hören, bleibt die
        Totzeit für das, was noch im Raum klingt. True, wenn ein Gruß lief."""
        with self.sperre:
            if not self.offen:
                return False
            self.offen.clear()
            self.nach = NACH_RAHMEN if self.gespielt else 0
            self.gespielt = False
            return True

    def stumm(self) -> bool:
        """Ein Mikrofonrahmen ist da: Stille statt Kanal 0 an die Bridge? Zählt die Totzeit herunter,
        deshalb für jeden Rahmen genau einmal aufrufen."""
        with self.sperre:
            if self.offen:
                return True
            if self.nach > 0:
                self.nach -= 1
                return True
            return False

    def laeuft(self) -> bool:
        """Gruß oder Totzeit dran (ändert nichts). Für `weckwort_belegt`."""
        with self.sperre:
            return bool(self.offen) or self.nach > 0
