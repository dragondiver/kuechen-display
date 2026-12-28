"""Timer am Küchen-Display (kuechen-display#49): Stand, Ablauf, Weckerton.

Die Bridge hält die Timer (rundfunk/src/rundfunk/timer.py) und schickt bei jeder Änderung den
ganzen Stand als Nachricht "timer". Dieses Modul rechnet die Restzeit beim Empfang auf die monotone
Uhr des Displays um und läutet zum Ende selbst: Fällt WLAN oder die Bridge aus, läutet ein schon
gestellter Timer trotzdem. Reine Logik ohne Netz und ohne Ton (test_timer.py).

Ein Timer läutet, bis jemand ihn quittiert (Tipp auf die Karte, flache Hand, „Timer aus“ per Stimme),
höchstens ALARM_S. Das gesprochene „Timer aus“ braucht kein Weckwort: Solange `ton_an()` gilt, hört ein
zweiter Vosk-Erkenner darauf (weckwort.py, `TimerAus`; dienst.py, `timer_aus_text`) und quittiert über
dasselbe `quittieren(nur_mit_ton=True)` wie die flache Hand. Ist der Ton nach ALARM_S vorbei, hört er nicht mehr. Danach schweigt der Ton, die Karte bleibt auf „fertig“, bis jemand tippt.
Quittiert wird mit der Nachricht "timer_ruhe"; ging das ohne Leitung, geht sie nach dem nächsten
„hallo“ nach, und der Timer bleibt bis dahin verborgen, auch wenn die Bridge ihn noch führt.
"""

from __future__ import annotations

import logging
import math
import threading
import wave
from array import array
from dataclasses import dataclass
from pathlib import Path

from vertrag import RAHMEN_BYTES, RATE

log = logging.getLogger("dienst")

ALARM_S = 120.0  # so lange läutet der Ton höchstens
MAX_SEKUNDEN = 24 * 3600
NAME_MAX = 40
# Spiegel von MAX_TIMER in rundfunk (src/rundfunk/timer.py): mehr Timer führt die Bridge nicht.
TIMER_MAX = 8
# Der Weckerton wird leiser, solange Elektra spricht (er läuft über dieselbe Ausgabe).
LEISE = 0.35


@dataclass
class Eintrag:
    id: int
    name: str
    dauer_s: int
    ende: float  # monotone Uhr
    klingelt_seit: float | None = None
    ton_aus: bool = False  # der Ton ist vorbei (Frist), die Karte bleibt

    def rest_s(self, jetzt: float) -> int:
        if self.klingelt_seit is not None:
            return 0
        return max(0, math.ceil(self.ende - jetzt))


def rest_text(rest_s: int, klingelt: bool) -> str:
    """„noch 12 min“, in der letzten Minute „noch 45 s“, danach „fertig“. Ganze Minuten, aufgerundet."""
    if klingelt:
        return "fertig"
    if rest_s <= 60:
        return f"noch {rest_s} s"
    minuten = math.ceil(rest_s / 60)
    if minuten < 60:
        return f"noch {minuten} min"
    stunden, rest = divmod(minuten, 60)
    return f"noch {stunden} h" + (f" {rest} min" if rest else "")


def stellen_pruefen(daten: dict) -> tuple[dict | None, str | None]:
    """Aus dem Body von POST /timer die Nachricht "timer_stellen" an die Bridge: (Nachricht, Fehler).
    sekunden: ganze Zahl von 1 bis 86400 (24 Stunden); name optional, höchstens NAME_MAX Zeichen."""
    sekunden = daten.get("sekunden")
    if type(sekunden) is not int or not 1 <= sekunden <= MAX_SEKUNDEN:
        return None, "sekunden muss eine ganze Zahl von 1 bis 86400 sein"
    nachricht: dict = {"type": "timer_stellen", "sekunden": sekunden}
    name = daten.get("name")
    if name is not None:
        if not isinstance(name, str):
            return None, "name muss Text sein"
        name = " ".join(name.split())[:NAME_MAX].strip()
        if name:
            nachricht["name"] = name
    return nachricht, None


def standardname(sekunden: int) -> str:
    """Name, den die Bridge vergibt, wenn keiner kommt (rundfunk timer.py, standardname)."""
    if sekunden % 3600 == 0:
        return f"{sekunden // 3600}-Stunden-Timer"
    if sekunden % 60 == 0:
        return f"{sekunden // 60}-Minuten-Timer"
    return f"{sekunden}-Sekunden-Timer"


class Timerstand:
    """Die Timer dieses Displays. Mehrere Fäden greifen zu (Leitung, Takt, HTTP): alles unter `sperre`."""

    def __init__(self) -> None:
        self.eintraege: dict[int, Eintrag] = {}
        # Quittiert, aber die Bridge weiß es vielleicht noch nicht: wird nach dem hallo nachgeschickt und
        # bis dahin aus der Anzeige gehalten.
        self.ruhe_offen: set[int] = set()
        # Letzter Befund beim Kürzen (zu viele, unbrauchbar), damit die Warnung nur bei Änderung kommt.
        self.befund: tuple[int, int] = (0, 0)
        self.sperre = threading.RLock()

    def voll_fuer(self, name: str) -> bool:
        """Laufen schon TIMER_MAX Timer und keiner heißt so? Gleicher Name ersetzt bei der Bridge den alten
        (Groß-/Kleinschreibung egal), dann ist Platz."""
        with self.sperre:
            if len(self.eintraege) < TIMER_MAX:
                return False
            return all(
                e.name.casefold() != name.casefold() for e in self.eintraege.values()
            )

    # --- von der Bridge ---------------------------------------------------------------------
    def von_bridge(self, liste: list, jetzt: float) -> list[int]:
        """Nachricht "timer": der ganze Stand ersetzt den alten. Was ein Timer lokal schon erlebt hat
        (läutet, Ton vorbei), bleibt ihm. Unbrauchbare Einträge fallen einzeln weg. Gibt die Ids zurück, die
        mit dieser Nachricht zu läuten anfangen (die Bridge meldet das Ende vor dem eigenen Takt)."""
        with self.sperre:
            neu: dict[int, Eintrag] = {}
            unbrauchbar = 0
            begonnen = []
            for roh in liste[:TIMER_MAX] if isinstance(liste, list) else []:
                e = _eintrag(roh, jetzt)
                if e is None:
                    unbrauchbar += 1
                    continue
                if e.id in self.ruhe_offen:
                    continue
                alt = self.eintraege.get(e.id)
                if alt is not None and alt.klingelt_seit is not None:
                    e.klingelt_seit, e.ton_aus = alt.klingelt_seit, alt.ton_aus
                elif e.klingelt_seit is not None:
                    begonnen.append(e.id)
                neu[e.id] = e
            # Was die Bridge nicht mehr führt, muss auch nicht mehr nachgeschickt werden.
            gefuehrt = (
                {_id(r) for r in liste if isinstance(r, dict)}
                if isinstance(liste, list)
                else set()
            )
            self.ruhe_offen &= gefuehrt
            zu_viele = max(len(liste) - TIMER_MAX, 0) if isinstance(liste, list) else 0
            befund = (zu_viele, unbrauchbar)
            if befund != self.befund and befund != (0, 0):
                # Nur Zahlen, keine Namen. Wieder dieselbe Zeile erst, wenn sich der Befund ändert.
                log.warning(
                    "Timer: Bridge schickt %d Einträge zu viel (Höchstzahl %d), %d unbrauchbar, verworfen",
                    zu_viele,
                    TIMER_MAX,
                    unbrauchbar,
                )
            self.befund = befund
            self.eintraege = neu
            return begonnen

    # --- Takt ---------------------------------------------------------------------------------
    def takt(self, jetzt: float) -> list[int]:
        """Läutet, was abgelaufen ist; beendet den Ton nach ALARM_S. Gibt die Ids zurück, die jetzt
        zu läuten anfangen."""
        begonnen = []
        with self.sperre:
            for e in self.eintraege.values():
                if e.klingelt_seit is None and e.ende <= jetzt:
                    e.klingelt_seit = jetzt
                    begonnen.append(e.id)
                if (
                    e.klingelt_seit is not None
                    and not e.ton_aus
                    and jetzt - e.klingelt_seit >= ALARM_S
                ):
                    e.ton_aus = True
        return begonnen

    def ton_an(self) -> bool:
        with self.sperre:
            return any(
                e.klingelt_seit is not None and not e.ton_aus
                for e in self.eintraege.values()
            )

    # --- Quittieren ---------------------------------------------------------------------------
    def quittieren(self, nur_mit_ton: bool, id: int | None = None) -> list[int]:
        """Läutende Timer beenden: der Timer ist weg, die Bridge soll `timer_ruhe` bekommen (Ids als Ergebnis).
        Mit `id` genau dieser, sonst alle läutenden. `nur_mit_ton`: nur die, deren Ton noch läuft (flache Hand:
        ohne läutenden Ton gehört sie Elektra)."""
        with self.sperre:
            ids = [
                e.id
                for e in self.eintraege.values()
                if e.klingelt_seit is not None
                and (id is None or e.id == id)
                and not (nur_mit_ton and e.ton_aus)
            ]
            for i in ids:
                del self.eintraege[i]
                self.ruhe_offen.add(i)
        return ids

    def entfernen(self, id: int) -> bool:
        """Einen noch laufenden Timer aus der Anzeige nehmen (die Bridge löscht ihn und schickt den neuen Stand)."""
        with self.sperre:
            return self.eintraege.pop(id, None) is not None

    def nachzuschicken(self) -> list[int]:
        with self.sperre:
            return sorted(self.ruhe_offen)

    # --- Anzeige ------------------------------------------------------------------------------
    def anzeige(self, jetzt: float) -> list[dict]:
        """Für die Seite und /lage, nach Ende sortiert; läutende zuerst."""
        with self.sperre:
            eintraege = sorted(
                self.eintraege.values(),
                key=lambda e: (e.klingelt_seit is None, e.ende),
            )
            liste = []
            for e in eintraege:
                rest = e.rest_s(jetzt)
                klingelt = e.klingelt_seit is not None
                liste.append(
                    {
                        "id": e.id,
                        "name": e.name,
                        "rest_s": rest,
                        "dauer_s": e.dauer_s,
                        "klingelt": klingelt,
                        "text": rest_text(rest, klingelt),
                    }
                )
            return liste


def _id(roh: dict) -> int | None:
    i = roh.get("id")
    return i if type(i) is int else None


def _eintrag(roh, jetzt: float) -> Eintrag | None:
    if not isinstance(roh, dict):
        return None
    tid, name = roh.get("id"), roh.get("name")
    rest, dauer = roh.get("rest_s"), roh.get("dauer_s")
    if (
        type(tid) is not int
        or not isinstance(name, str)
        or type(rest) is not int
        or rest < 0
        or type(dauer) is not int
        or dauer < 1
    ):
        return None
    name = " ".join(name.split())[:NAME_MAX]
    e = Eintrag(tid, name or "Timer", dauer, jetzt + rest)
    if roh.get("klingelt") is True:
        e.klingelt_seit = jetzt
    return e


# --- Weckerton --------------------------------------------------------------------------------
def mischen(wecker: bytes, stimme: bytes | None) -> bytes:
    """Ein Rahmen Weckerton, bei Sprache darunter leiser, mit Begrenzung (PCM16, gleiche Länge)."""
    a = array("h")
    a.frombytes(wecker)
    if stimme is None:
        return wecker
    b = array("h")
    b.frombytes(stimme)
    for i in range(min(len(a), len(b))):
        s = int(a[i] * LEISE) + b[i]
        a[i] = max(-32768, min(32767, s))
    return a.tobytes()


class Weckerton:
    """Der Weckerton als Rahmen zu 60 ms, im Kreis. Die Wiedergabe-Schleife holt je Rahmen `naechster`."""

    def __init__(self) -> None:
        self.rahmen: list[bytes] = []
        self.pos = 0

    def laden(self, pfad: Path) -> str | None:
        """Eine WAV (PCM16, mono, 16 kHz). None bei Erfolg, sonst der Fehlertext."""
        try:
            with wave.open(str(pfad), "rb") as w:
                kanaele, breite, rate = (
                    w.getnchannels(),
                    w.getsampwidth(),
                    w.getframerate(),
                )
                if (kanaele, breite, rate) != (1, 2, RATE):
                    return (
                        f"{pfad} ist {kanaele} Kanal/Kanäle, {breite * 8} Bit, {rate} Hz; "
                        f"gebraucht wird mono, 16 Bit, {RATE} Hz (pi/ton/README.md)"
                    )
                roh = w.readframes(w.getnframes())
        except FileNotFoundError:
            return f"{pfad} fehlt (pi/ton/README.md)"
        except (wave.Error, EOFError, OSError) as fehler:
            return f"{pfad} ist keine brauchbare WAV-Datei: {fehler}"
        if not roh:
            return f"{pfad} ist leer"
        rahmen = [roh[i : i + RAHMEN_BYTES] for i in range(0, len(roh), RAHMEN_BYTES)]
        rahmen[-1] = rahmen[-1].ljust(RAHMEN_BYTES, b"\0")
        self.rahmen = rahmen
        return None

    def naechster(self, laeuft: bool) -> bytes | None:
        """Der nächste Rahmen, solange `laeuft`; sonst None und der Ton beginnt beim nächsten Mal von vorn."""
        if not laeuft or not self.rahmen:
            self.pos = 0
            return None
        rahmen = self.rahmen[self.pos]
        self.pos = (self.pos + 1) % len(self.rahmen)
        return rahmen
