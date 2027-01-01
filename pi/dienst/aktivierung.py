"""Aktivierungswort „Elektra“, mit oder ohne „Hey“ (kuechen-display#111).

Das Wort beginnt ein Gespräch, wie heute der Tipp auf die Figur: Es löst `leitung.tipp(...)` aus,
also `{"type":"wort","anlass":"weckwort"}` an die Bridge (der Tipp schickt `{"type":"wort"}` ohne Feld, rundfunk#338) und die Anzeige „zuhoeren“. Erkannt wird auf dem Pi mit Hark
(Alpha, Paket `hark-ww`), auf Kanal 1 des XVF3800; das Gespräch mit der Bridge bleibt auf Kanal 0.
Kein Ton verlässt das Gerät.

- Display dunkel (oder Zustand unbekannt): ein Ruf weckt und öffnet das Gespräch.
- Display an: ein Ruf öffnet das Gespräch.
- Läuft schon ein Gespräch, ein Diktat oder eine Wiedergabe (samt Nachlauf): der Ton wird nicht
  ausgewertet. Ein Treffer beendet nie ein laufendes Gespräch und unterbricht Elektra nicht.

Alles Entscheidende ist reine Logik ohne Hark, Uhr und Netz (test_aktivierung.py). Hark wird erst
in `hark_laden` importiert: Fehlt das Paket, das Gewicht oder das Netz beim ersten Start, läuft der
Dienst weiter und schreibt einen Fehler ins Journal.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass

from weckwort import NACHLAUF_S

log = logging.getLogger("aktivierung")

SPRACHE = "de"
EMPFINDLICHKEIT = "balanced"

# The wake words with their settings for enroll(). Both open a conversation. Each needs its own entry:
# a search for „Elektra“ alone misses most calls with „Hey“ (2 of 10 from 3 m).
#
# threshold_override is the lowest score that counts as a call. The values belong to Hark v0.6, whose
# scores are lower than those of v0.5 (#111, 01.01.2027). „Hey Elektra“: with 2.25 the recordings give
# as many false hits as v0.5 did with 3.0; with its default v0.5 reported the word 30 times within a
# week without anybody talking afterwards (#211). The value has to go into Hark itself: Hark reports
# some calls twice, first weak and then strong. Filtering afterwards would lose the call, because the
# first hit resets the stream.
#
# s1_threshold_override is the gate of the small first stage. With the default of Hark (-0.6) it drops
# two or three of ten calls of the bare word from 3 m before the second stage hears them.
HEY_ELEKTRA = ("Hey Elektra", {"threshold_override": 2.25})
ELEKTRA = ("Elektra", {"threshold_override": 1.75, "s1_threshold_override": -1.2})
JOURNAL_AB = 1.5  # weaker candidates do not even reach the journal
KANAL = 1  # Kanal 1 des XVF3800; Kanal 0 geht an die Bridge
HARK_FAEDEN = 2
# Einrichtung steht in docs/stimme-und-geste.md, Abschnitt „Aktivierungswort“.
HINWEIS_EINRICHTUNG = (
    "Einrichtung: docs/stimme-und-geste.md, Abschnitt Aktivierungswort"
)


@dataclass
class Ruf:
    """Was ein Treffer auslöst: das Gespräch öffnen, und ob vorher geweckt wird."""

    wecken: bool
    grund: str = ""  # nur fürs Journal


class Aktivierung:
    """Zustand der Auswertung. Kennt weder Hark noch Uhr noch Netz."""

    def __init__(self) -> None:
        self.nachlauf_bis = 0.0
        self.treffer = 0  # zählt angenommene Rufe

    def gesperrt(self, belegt: bool, jetzt: float) -> bool:
        """`belegt`: Elektra, Diktat oder Wiedergabe sind dran. Danach noch NACHLAUF_S, wie beim
        Weckwort: Das Ende ihrer Stimme klingt im Raum nach."""
        if belegt:
            self.nachlauf_bis = jetzt + NACHLAUF_S
        return belegt or jetzt < self.nachlauf_bis

    def hoert(self, belegt: bool, jetzt: float) -> bool:
        """Soll die Erkennung jetzt Ton bekommen?"""
        return not self.gesperrt(belegt, jetzt)

    def ruf(self, belegt: bool, jetzt: float, dunkel: bool | None) -> Ruf | None:
        """Ein Treffer. None, wenn er nichts auslösen darf (ein Gespräch ist dran oder gerade
        zu Ende). `dunkel` None heißt: Zustand des Displays unbekannt; dann wird geweckt, denn ein
        Wecken bei hellem Display ist harmlos."""
        if self.gesperrt(belegt, jetzt):
            return None
        self.treffer += 1
        if dunkel is None:
            return Ruf(True, "Zustand des Displays unbekannt")
        if dunkel:
            return Ruf(True, "Display dunkel")
        return Ruf(False)


# --- Hark --------------------------------------------------------------------------------
class HarkErkenner:
    """Dünne Hülle um einen Hark-Strom; nicht Teil der Tests (braucht Paket und Gewichte), dort
    steht ein Stub. Passt zu `Lauscher`: `ton` gibt den Treffer zurück, wenn es einen gab."""

    def __init__(self, strom, zu_float, clips=None) -> None:
        self.strom = strom
        self.clips = clips  # HitClips: records what led to a hit (#211), or None
        # PCM16-Bytes -> float32 in [-1, 1]; kommt aus hark_laden (numpy), im Test ein Stub.
        self.zu_float = zu_float

    def ton(self, daten: bytes) -> dict | None:
        """Ein Rahmen (60 ms, 960 Proben). Das Ergebnis ist der beste Treffer oder None.

        Nach einem Treffer wird der Strom zurückgesetzt; sonst überhört Hark Folgerufe (#111).
        """
        if self.clips is not None:
            self.clips.frame(
                daten
            )  # before push: Hark reports weak candidates inside it
        treffer = self.strom.push(self.zu_float(daten))
        if not treffer:
            return None
        self.strom.reset()
        bester = max(treffer, key=lambda t: t.get("combined_score", 0.0))
        if self.clips is not None:
            self.clips.save(bester, accepted=True)
        return bester

    def zuruecksetzen(self) -> None:
        self.strom.reset()
        if self.clips is not None:
            self.clips.clear()


def wake_words() -> list[tuple[str, dict]]:
    """BARE_ELEKTRA=an|aus in the unit. Without an explicit `an` the word needs its „Hey“."""
    switch = os.environ.get("BARE_ELEKTRA", "aus").strip().lower()
    if switch not in ("an", "aus"):
        log.error(
            "BARE_ELEKTRA=%r geht nicht (an oder aus), es gilt nur „Hey Elektra“",
            switch,
        )
    return [HEY_ELEKTRA, ELEKTRA] if switch == "an" else [HEY_ELEKTRA]


def zu_schwach(info: dict) -> None:
    """Candidate below its threshold: only a line in the journal, to adjust the value later (#211)."""
    wert = info.get("combined_score", 0.0)
    if wert >= JOURNAL_AB:
        log.info(
            "Aktivierungswort „%s“: Treffer %.2f verworfen, unter der Schwelle %.2f",
            info.get("phrase", "?"),
            wert,
            info.get("threshold", 0.0),
        )


def hark_laden(
    importieren=None, numpy_laden=None, clips=None, words=(HEY_ELEKTRA,)
) -> tuple[HarkErkenner | None, str | None]:
    """Lädt Hark und die Gewichte. Gibt (Erkenner, None) oder (None, Fehlertext) zurück.

    Weder ein fehlendes Paket noch fehlende Gewichte oder Netz bricht den Dienst ab; der Fehler
    kommt als ein Satz zurück, den der Aufrufer einmal ins Journal schreibt.
    """
    try:
        streaming = (
            importieren("hark.streaming")
            if importieren
            else __import__("hark.streaming", fromlist=["streaming"])
        )
        np = numpy_laden() if numpy_laden else __import__("numpy")
    except ImportError as fehler:
        return None, f"Paket hark-ww fehlt ({fehler}); {HINWEIS_EINRICHTUNG}"
    except Exception as fehler:  # noqa: BLE001 - kaputte Installation: onnxruntime/numpy werfen RuntimeError, OSError u. a.
        return None, (
            f"Hark lässt sich nicht importieren ({type(fehler).__name__}: {fehler}); "
            f"{HINWEIS_EINRICHTUNG}"
        )

    def weak(info: dict) -> None:
        zu_schwach(info)
        wert = info.get("combined_score", 0.0)
        if clips is not None and wert >= JOURNAL_AB:
            clips.save(info, accepted=False)

    try:
        maschine = streaming.HarkEngine(threads=HARK_FAEDEN)
        ziele = [
            maschine.enroll(
                wort, language=SPRACHE, sensitivity=EMPFINDLICHKEIT, **werte
            )
            for wort, werte in words
        ]
        strom = maschine.create_stream(ziele, on_near_miss=weak)
    except Exception as fehler:  # noqa: BLE001 - Hark wirft je nach Ursache viele Arten (Netz, Prüfsumme, Datei)
        return None, (
            f"Hark startet nicht ({type(fehler).__name__}: {fehler}); beim ersten Start "
            f"braucht es Netz für die Gewichte (rund 41 MB); {HINWEIS_EINRICHTUNG}"
        )

    def zu_float(daten: bytes):
        return np.frombuffer(daten, dtype=np.int16).astype(np.float32) / 32768.0

    return HarkErkenner(strom, zu_float, clips), None
