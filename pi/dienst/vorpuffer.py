"""Vorpuffer für Elektras Stimme (kuechen-display#138).

Die Wiedergabe schreibt im festen 60-ms-Takt an pw-cat. War die Schlange in einem Takt leer,
ging bisher sofort ein Rahmen Stille hinaus, auch mitten im Wort: Kam ein Rahmen der Bridge
ein paar Millisekunden zu spät, hörte man einen harten Abriss von 60 ms (Mitschnitt 12.12.2026,
Knacken an genau diesen Stellen).

Jetzt gilt: Nach leerer Schlange spielt die Wiedergabe erst wieder, wenn MINDEST Rahmen
bereitliegen oder der erste davon schon MAX_WARTEN Takte wartet (sonst bliebe das Ende eines
Satzes liegen). Das sind höchstens 2 Takte Stille, also 0,12 s Verzögerung. Der Vertrag erlaubt
0,3 s.

Ein Unterlauf ist eine Stille mitten im Sprechen: Die Schlange lief leer und füllt sich wieder,
ohne dass dazwischen verworfen wurde. Der Dienst schreibt ihn ins Journal. Dauert die Stille
MAX_LUECKE Takte oder länger, ist es eine Pause vor einem neuen Satz und kein Unterlauf.

Reine Logik ohne pw-cat (test_vorpuffer.py).
"""

from __future__ import annotations

import queue
import threading

MINDEST = 3  # Rahmen, ab denen nach leerer Schlange wieder gespielt wird (180 ms)
MAX_LUECKE = 10  # Takte Stille (600 ms), ab denen es eine Pause ist
MAX_WARTEN = (
    3  # Takte, die ein einzelner Rahmen höchstens wartet, bevor er trotzdem spielt
)


class Vorpuffer:
    """Zustand zwischen Schlange und pw-cat. `naechster` läuft im Faden der Wiedergabe,
    `zuruecksetzen` im Faden, der verwirft; die Sperre hält beides zusammen."""

    def __init__(self, mindest: int = MINDEST, max_warten: int = MAX_WARTEN):
        self.mindest = mindest
        self.max_warten = max_warten
        self.sperre = threading.Lock()
        self.spielt = False  # zuletzt ging ein Rahmen der Bridge hinaus
        self.abgerissen = False  # leer gelaufen, seitdem nicht verworfen
        self.wartet = 0  # Takte, die bereitliegende Rahmen schon warten
        self.luecke = 0  # Takte Stille seit dem Abriss

    def naechster(
        self, schlange: queue.Queue[bytes]
    ) -> tuple[bytes | None, int | None]:
        """Der nächste Rahmen der Bridge oder None (dann Stille). Zweiter Wert: Länge einer eben
        beendeten Lücke mitten im Sprechen in Takten, sonst None."""
        with self.sperre:
            if self.spielt:
                try:
                    return schlange.get_nowait(), None
                except queue.Empty:
                    self.spielt = False
                    self.abgerissen = True
                    self.wartet = 0
                    self.luecke = 1
                    return None, None
            if schlange.qsize() == 0:
                self.wartet = 0
                return self._stille()
            self.wartet += 1
            if schlange.qsize() < self.mindest and self.wartet < self.max_warten:
                return self._stille()
            try:
                rahmen = schlange.get_nowait()
            except queue.Empty:  # inzwischen verworfen
                self.wartet = 0
                return self._stille()
            luecke = self.luecke if self.abgerissen else None
            self.spielt = True
            self.abgerissen = False
            self.wartet = 0
            self.luecke = 0
            return rahmen, luecke

    def _stille(self) -> tuple[None, None]:
        if self.abgerissen:
            self.luecke += 1
            if self.luecke >= MAX_LUECKE:  # Pause, nächster Satz: keine Meldung
                self.abgerissen = False
                self.luecke = 0
        return None, None

    def zuruecksetzen(self) -> None:
        """Verworfen (Elektra spricht nicht mehr): Was danach kommt, ist ein neuer Satz, keine Lücke."""
        with self.sperre:
            self.spielt = False
            self.abgerissen = False
            self.wartet = 0
            self.luecke = 0
