"""Zähler für Unterläufe in Elektras Stimme, mit abschaltbarem Vorpuffer (kuechen-display#138).

Die Wiedergabe schreibt im festen 60-ms-Takt an pw-cat. War die Schlange in einem Takt leer,
geht sofort ein Rahmen Stille hinaus, auch mitten im Wort. Ein Unterlauf ist so eine Stille
mitten im Sprechen: Die Schlange lief leer und füllt sich wieder, ohne dass dazwischen
verworfen wurde. Der Dienst schreibt jeden Unterlauf ins Journal. Dauert die Stille MAX_LUECKE
Takte oder länger, ist es eine Pause vor einem neuen Satz und kein Unterlauf.

Die Klasse kann auch puffern: Nach leerer Schlange spielt sie erst wieder, wenn MINDEST
Rahmen bereitliegen oder der erste davon schon MAX_WARTEN Takte wartet. Mit den Standardwerten
1 und 1 ist das aus: Ein bereitliegender Rahmen spielt im selben Takt. Der Hörtest am
13.12.2026 zeigte, dass der Puffer das Knacken nicht behebt. Er dehnt 60-ms-Lücken auf meist
180 ms (Kommentare in #138). Werte über 1 schalten ihn wieder ein. Der Vertrag erlaubt
höchstens 0,3 s Verzögerung.

Reine Logik ohne pw-cat (test_vorpuffer.py).
"""

from __future__ import annotations

import queue
import threading

MINDEST = 1  # Rahmen, ab denen nach leerer Schlange wieder gespielt wird (1 = aus)
MAX_LUECKE = 10  # Takte Stille (600 ms), ab denen es eine Pause ist
MAX_WARTEN = 1  # Takte, die ein einzelner Rahmen höchstens wartet (1 = spielt sofort)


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
