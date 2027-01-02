#!/usr/bin/env python3
"""Küchen-Dienst: Kiosk-Seite, Sprachweg zur rundfunk-Bridge und Ton (kuechen-display#15, rundfunk#128).

Ein Prozess, vier Aufgaben:
- liefert die Kiosk-Seite aus (pi/kiosk) auf http://localhost:8080/ und schickt ihr
  Ereignisse als Server-Sent Events an /ereignisse;
- verbindet sich als Netz-Gerät mit der Bridge (Vertrag: rundfunk/src/rundfunk/netzgeraet.py),
  schickt das Mikrofon (XVF3800, ALSA hw, Kanal 0) und spielt Elektras Stimme ab;
- nimmt Gesten vom Kameradienst (pi/gesten) an und reicht sie an Seite und Bridge weiter;
- holt Wetter und Termine aus Home Assistant und schickt sie der Seite (docs/datenweg.md).

Ein Gespräch beginnt mit einem Tipp auf die Figur (Festlegung 8.11.2026) oder mit dem Ruf „Hey
Elektra“ (Aktivierungswort, #111, aktivierung.py; Kanal 1 des XVF3800, Schalter AKTIVIERUNG).
Ton geht an den Standardausgang von PipeWire (beim Tischtest Bluetooth).

Anleitung: docs/stimme-und-geste.md
"""

from __future__ import annotations

import asyncio
import itertools
import json
import logging
import os
import queue
import subprocess
import sys
import threading
import time
from datetime import datetime
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

import websockets
from aktivierung import KANAL as AKTIVIERUNG_KANAL
from aktivierung import Aktivierung, hark_laden, wake_words
from camille import CamilleState, Mouth, camille_request
from diktat import (
    MAX_S,
    MIN_S,
    Aufnahme,
    DiktatFehler,
    braucht_modell,
    suchbegriff,
    transkribieren,
)
from gruss import Gruss
from hass import HomeAssistant, termine_karte, wetter_karte
from hit_clips import clips_from_environment, hark_version
from konfig import geheimnis
from lautstaerke import Lautstaerke, pipewire_anteil, pruefen
from music import MusicState
from netz import Netz, hat_route
from rueckstand import Rueckstand, fuellstand
from sperre import HINWEIS_FEHLER, Sperre
from statisch import StatischOhneCache
from timer import (
    TIMER_MAX,
    Timerstand,
    Weckerton,
    mischen,
    standardname,
    stellen_pruefen,
)
from vertrag import (
    NICHT_ERREICHBAR,
    RAHMEN_BYTES,
    RAHMEN_PROBEN,
    RATE,
    ROH_BYTES,
    XVF_KANAELE,
    Ablage,
    Aktion,
    Leitung,
    abgelaufene_melden,
    kanal,
    music_request,
    quittung_leiten,
    rezept_nachricht,
)
from vorpuffer import Vorpuffer
from wach import Wach
from weckwort import (
    NICHTS,
    TIMER_AUS_GRAMMATIK,
    VOR,
    WECKEN,
    ZURUECK,
    Lauscher,
    TimerAus,
    Weckwort,
    erkenner_laden,
)

PORT = 8080
SEITE = os.environ.get(
    "KIOSK_VERZEICHNIS", os.path.expanduser("~/kuechen-display/kiosk")
)
BRUECKE = os.environ.get("BRUECKE_URL", "ws://raspi-agent.local:8000/geraet/netz")
GERAET = os.environ.get("GERAET_ID", "kueche")
TOKEN_DATEI = Path(
    os.environ.get(
        "TOKEN_DATEI", os.path.expanduser("~/.config/kuechen-display/geraete-token")
    )
)
MIKRO = os.environ.get("MIKRO_GERAET", "hw:CARD=L16K6Ch,DEV=0")
# Apps, die die Kiosk-Seite per app_oeffnen öffnen kann; jede braucht eine Kachel mit
# data-app=<name> in pi/kiosk/index.html (#70). Ohne Eintrag bietet die Bridge Elektra das
# Werkzeug gar nicht erst an.
APPS: list[str] = ["spotify", "rezepte", "youtube", "haus"]
RAHMEN_S = RAHMEN_PROBEN / RATE
# Home Assistant (docs/datenweg.md). Ohne HA_TOKEN läuft der Dienst weiter, nur ohne Wetter
# und Termine.
HA_URL = os.environ.get("HA_URL", "http://raspi-agent.local:8123")
HA_TOKEN_DATEI = Path(
    os.environ.get(
        "HA_TOKEN_DATEI", os.path.expanduser("~/.config/kuechen-display/ha-token")
    )
)
WETTER_ENTITAET = os.environ.get("WETTER_ENTITAET", "weather.stuttgart_schn")
TEMPERATUR_SENSOR = os.environ.get(
    "TEMPERATUR_SENSOR", "sensor.stuttgart_schn_temperatur"
)
# Sensor "aktuelle Warnstufe" der Integration dwd_weather_warnings (#37); leer = keine Warnung.
WARNUNG_SENSOR = os.environ.get(
    "WARNUNG_SENSOR", "sensor.kreis_ludwigsburg_aktuelle_warnstufe"
)
ORT = os.environ.get("ORT", "Kornwestheim")
# Kalender der CalDAV-Integration, durch Komma getrennt; die Reihenfolge gibt die Farbe des
# Punkts (Festlegung 15.11.2026 in #15: Family und Abfall).
KALENDER = [
    k.strip()
    for k in os.environ.get("KALENDER", "calendar.family,calendar.abfall").split(",")
    if k.strip()
]
# Helfer, der die Termine sperrt ("on" = gesperrt, #82); leer = Sperre aus, langes Drücken tut nichts.
SPERRE_ENTITAET = os.environ.get("SPERRE_ENTITAET", "input_boolean.termine_privat")
ZONE = ZoneInfo(os.environ.get("ZEITZONE", "Europe/Berlin"))
# Termine alle zwei Minuten (Wunsch 15.11.2026), das Wetter weiter alle zehn.
TERMINE_TAKT_S = 120
# So oft fragt der Dienst nur den Sperr-Helfer ab (eine Zustandsabfrage); ein Wechsel stößt den
# Terminzyklus sofort an (kuechen-display#107).
SPERRE_TAKT_S = 3
WETTER_TAKT_S = 600
WETTER_WIEDERHOLEN_S = 60  # so oft in den ersten WETTER_SCHNELL_S einer Störung (#204)
WETTER_SCHNELL_S = 300  # ein Neustart von Home Assistant dauert 1 bis 2 Minuten
NETZ_TAKT_S = 5
WPCTL_TIMEOUT_S = 2

log = logging.getLogger("dienst")
leitung = Leitung()
leitung_sperre = threading.Lock()
abonnenten: list[queue.Queue] = []
abonnenten_sperre = threading.Lock()
wiedergabe: queue.Queue[bytes] = queue.Queue()
# Gegen 60-ms-Abrisse mitten im Wort, wenn ein Rahmen der Bridge knapp zu spät kommt (#138).
vorpuffer = Vorpuffer()
schleife: asyncio.AbstractEventLoop | None = None
# Letzter Stand je Ereignisart, den eine neu geöffnete Seite sofort bekommt (z. B. "wetter").
letzte_daten: dict[str, dict] = {}
sperre = Sperre(SPERRE_ENTITAET)
termine_wecker = threading.Event()
ha_verbindung: HomeAssistant | None = None  # gesetzt, sobald der Dienst ein Token hat
ws = None  # aktuelle Leitung zur Bridge oder None
# Befehle für eine offene App ohne Kiosk-Seite; die Rückweg-Erweiterung holt sie über /lage (#70).
ablage = Ablage()
ablage_sperre = threading.Lock()
GESCHUETZT = {
    "/tipp",
    "/stopp",
    "/quittung",
    "/diktat/start",
    "/diktat/stopp",
    "/diktat/ergebnis",
    "/video",
    "/rezept",
    "/sperren",
    "/lautstaerke",
    "/geste",
    "/timer",
    "/timer/loeschen",
    "/timer/ruhe",
    "/hinweis",
    "/hand",
    "/messung",
    "/weg",
    "/musik",
    "/camille",
}
# Obergrenze für POST-Bodies. Die größten echten (Videoliste der Rückweg-Erweiterung, /messung)
# liegen unter 2 KiB.
POST_MAX_BYTES = 64 * 1024
# The music search started from the return bar (#208, music.py).
music_state = MusicState()
# French with Camille (camille.py): her state for the page and the return bar, her mouth for the page.
camille_state = CamilleState()
mouth = Mouth()
# Was das Display wach hält (#48): Elektra und Video; der Schlafwächter fragt über GET /wach.
wach = Wach()
wach_sperre = threading.Lock()
# Diktat ins Suchfeld (#70), ohne Elektra; der Schlüssel kommt aus dem 1Password-Environment.
aufnahme = Aufnahme(RATE)
aufnahme_sperre = threading.Lock()
DIKTAT_MODELL = os.environ.get("DIKTAT_MODELL", "gpt-transcribe")
DIKTAT_TEXT_MODELL = os.environ.get("DIKTAT_TEXT_MODELL", "gpt-6-luna")
OPENAI_DATEI = Path(os.path.expanduser("~/.config/kuechen-display/openai-key"))
# Weckwort „Weiter“/„Zurück“ bei offenem Rezept (#89, docs/stimme-und-geste.md). Schalter: WECKWORT=an|aus
# in der Unit (kuechen-dienst.service).
WECKWORT_MODELL = Path(
    os.environ.get(
        "WECKWORT_MODELL",
        os.path.expanduser("~/kuechen-display/modelle/vosk-model-small-de-0.15"),
    )
)
weckwort = Weckwort()
weckwort_sperre = threading.Lock()
lauscher: Lauscher | None = None
timer_aus = TimerAus()  # „Timer aus“ ohne Weckwort, nur bei läutendem Alarm (#49)
timer_aus_lauscher: Lauscher | None = None
# Aktivierungswort „Elektra“ oder „Hey Elektra“ (#111, docs/stimme-und-geste.md). Schalter in der Unit:
# AKTIVIERUNG=an|aus und BARE_ELEKTRA=an|aus (aus: nur mit „Hey“).
aktivierung = Aktivierung()
aktivierung_sperre = threading.Lock()
aktivierung_lauscher: Lauscher | None = None  # erst gesetzt, wenn Hark geladen ist
# Three seconds of sound per wake word hit, on the Pi only (#211). Switch: TREFFER_TON in the unit.
hit_clips = clips_from_environment()
# Gruß nach „Hey Elektra“ (#111, gruss.py): eigene Schlange, nicht die der Wiedergabe.
GRUSS_ORDNER = Path(
    os.environ.get("GRUSS_ORDNER", str(Path(__file__).resolve().parent.parent / "ton"))
)
gruss = Gruss()
lokal_zaehler = 0
# Lautstärke (#99): eine Stellung 0 bis 100 für Schieber und Bridge-Befehl, gemerkt über Neustarts.
LAUTSTAERKE_DATEI = Path(
    os.environ.get(
        "LAUTSTAERKE_DATEI",
        os.path.expanduser("~/.config/kuechen-display/lautstaerke"),
    )
)
lautstaerke_stand = Lautstaerke(LAUTSTAERKE_DATEI)
# Timer (#49, timer.py): die Bridge führt sie, das Display läutet selbst, auch ohne Leitung. Der Weckerton
# (ton/wecker.wav, Herkunft pi/ton/README.md) läuft über dieselbe Ausgabe wie Elektras Stimme.
WECKER_DATEI = GRUSS_ORDNER / "wecker.wav"
timer_stand = Timerstand()
TIMER_VOLL = f"Es laufen schon {TIMER_MAX} Timer"  # Satz für die Seite, wenn die Bridge den neunten ablehnen würde
weckerton = Weckerton()
CAMILLE_UNREACHABLE = "Camille ist gerade nicht erreichbar"
timer_anzeige_letzte: list | None = None
TIMER_TAKT_S = 0.5


# --- Seite --------------------------------------------------------------------
def an_seite(art: str, daten: dict) -> int:
    """Ereignis an alle offenen Seiten; gibt die Zahl der Empfänger zurück."""
    with abonnenten_sperre:
        for q in abonnenten:
            q.put((art, daten))
        return len(abonnenten)


def bruecke_steht() -> bool:
    return ws is not None and schleife is not None


def an_bruecke(nachricht: dict | bytes) -> bool:
    if not bruecke_steht():
        return False
    daten = (
        nachricht
        if isinstance(nachricht, bytes)
        else json.dumps(nachricht, ensure_ascii=False)
    )
    asyncio.run_coroutine_threadsafe(_senden(daten), schleife)
    return True


# Das offene Rezept zur Bridge (rundfunk#246): die zuletzt gemeldete Nachricht. Die Bridge bekommt nur
# Änderungen und nach jedem hallo den aktuellen Stand; eine Bridge ohne diese Nachricht ignoriert sie.
rezept_sperre = threading.Lock()
rezept_letzte: dict | None = None


def rezept_weiterleiten(nachricht: dict) -> None:
    global rezept_letzte
    with rezept_sperre:
        if nachricht == rezept_letzte:
            return
        rezept_letzte = nachricht
        an_bruecke(nachricht)


async def _senden(daten) -> None:
    try:
        if ws is not None:
            await ws.send(daten)
    except websockets.ConnectionClosed:
        pass


def ausfuehren(aktionen: list[Aktion]) -> None:
    for a in aktionen:
        if a.art == "senden":
            if not an_bruecke(a.daten):
                log.warning("Keine Leitung zur Bridge, %s nicht gesendet", a.daten)
                an_seite("verbindung", {"da": False})
        elif a.art == "verwerfen":
            verwerfen()
        elif a.art == "lautstaerke":
            lautstaerke(a.daten["wert"])
        elif a.art == "timer":
            timer_von_bridge(a.daten["liste"])
        elif a.art == "musik":
            log.info("Music: %s from the bridge", a.daten["zustand"])
            music_state.from_bridge(
                a.daten["zustand"], a.daten["text"], time.monotonic()
            )
        elif a.art == "camille":
            jetzt = time.monotonic()
            if a.daten["zustand"] != camille_state.state:
                log.info("Camille: %s %s", a.daten["zustand"], a.daten["text"])
            camille_state.from_bridge(a.daten, jetzt)
            an_seite("camille", camille_state.view(jetzt))
        elif a.art == "anzeige":
            daten = dict(a.daten)
            art = daten.pop("ereignis")
            if art == "zustand":
                log.info("Zustand: %s", daten["wert"])
            if art != "befehl":
                an_seite(art, daten)
                continue
            # Ist eine App vorn, hängt an /ereignisse höchstens noch die verlassene Kiosk-Seite,
            # deren Abbruch der Dienst erst beim nächsten Schreiben merkt. Dann holt die
            # Rückweg-Erweiterung den Befehl ab, sonst die Kiosk-Seite.
            with ablage_sperre:
                app_vorn = ablage.app_vorn(time.monotonic())
            if app_vorn or an_seite(art, daten) == 0:
                log.info("Befehl %s für die App bereitgelegt", daten.get("name"))
                befehl_ablegen(daten)


def befehl_ablegen(befehl: dict) -> None:
    with ablage_sperre:
        ablage.ablegen(befehl, time.monotonic())
    zeitgeber = threading.Timer(Ablage.FRIST_S + 0.5, ablage_aufraeumen)
    zeitgeber.daemon = True
    zeitgeber.start()


def ablage_aufraeumen() -> None:
    """Befehle, die keine App abgeholt hat: laut zurückmelden. Bei einem lokalen Befehl (Weckwort)
    ins Journal, denn die Bridge kennt seine Nummer nicht."""
    try:
        with ablage_sperre:
            alt = ablage.abgelaufen(time.monotonic())
    except Exception:
        log.exception("Ablage aufräumen")
        return
    bridge, journal = abgelaufene_melden(alt)
    for zeile in journal:
        log.warning("%s", zeile)
    for nachricht in bridge:
        an_bruecke(nachricht)


# --- Timer (kuechen-display#49) ------------------------------------------------
def timer_anzeigen() -> None:
    """Der Seite den Stand der Timer schicken, wenn sich an dem, was sie zeigt, etwas geändert hat: ganze
    Minuten, in der letzten Minute Sekunden. So kommt die Seite ohne eigene Uhr aus, und es wird nur gezeichnet,
    was sich ändert (keine dauernde Bewegung)."""
    global timer_anzeige_letzte
    anzeige = timer_stand.anzeige(time.monotonic())
    schluessel = [(t["id"], t["name"], t["text"], t["klingelt"]) for t in anzeige]
    if schluessel == timer_anzeige_letzte:
        return
    timer_anzeige_letzte = schluessel
    an_seite("timer", {"timer": anzeige})


def timer_von_bridge(liste: list) -> None:
    """Nachricht "timer" der Bridge: der ganze Stand."""
    begonnen = timer_stand.von_bridge(liste, time.monotonic())
    log.info("Timer: %d von der Bridge", len(timer_stand.eintraege))
    timer_laeuten(begonnen)
    timer_anzeigen()


def timer_laeuten(begonnen: list[int]) -> None:
    """Beginnt ein Alarm, wird ein dunkles Display geweckt (#172): derselbe Weckzähler wie beim Weckwort,
    den der Schlafwächter über GET /wach liest. Wach gehalten wird es dann über den Grund `timer`
    (wach.gruende), solange der Ton läutet."""
    for tid in begonnen:
        log.info("Timer %d läutet", tid)
    if begonnen:
        with weckwort_sperre:
            weckwort.wecken()


def timer_ruhe_senden(ids: list[int]) -> None:
    """Die Bridge erfährt, dass ein Alarm beendet ist. Ohne Leitung bleibt es in `ruhe_offen` und geht
    nach dem nächsten hallo raus (bruecke_beginnen)."""
    for tid in ids:
        an_bruecke({"type": "timer_ruhe", "id": tid})
    if ids:
        log.info("Timer: Alarm beendet (%s)", ", ".join(str(i) for i in ids))
        timer_anzeigen()


def timer_takt(jetzt: float) -> None:
    """Ein Takt: läutet, was abgelaufen ist."""
    timer_laeuten(timer_stand.takt(jetzt))
    timer_anzeigen()


def timer_schleife() -> None:
    """Läutet, was abgelaufen ist, und beendet den Ton nach zwei Minuten. Läuft ohne Bridge weiter."""
    while True:
        try:
            timer_takt(time.monotonic())
        except Exception:
            log.exception("Timer-Takt")
        time.sleep(TIMER_TAKT_S)


def weckerton_laden() -> None:
    fehler = weckerton.laden(WECKER_DATEI)
    if fehler:
        log.warning("Kein Weckerton, Timer läuten nur auf der Karte: %s", fehler)
    else:
        log.info(
            "Weckerton bereit: %s (%d Rahmen)", WECKER_DATEI.name, len(weckerton.rahmen)
        )


def host_erlaubt(host: str | None, port: int) -> bool:
    return host in (f"localhost:{port}", f"127.0.0.1:{port}")


class Handler(StatischOhneCache):
    def log_message(self, format, *args):
        pass

    def parse_request(self) -> bool:
        """Jede Anfrage muss an localhost oder 127.0.0.1 auf dem eigenen Port gehen. Ein Browser schickt
        den Namen aus der Adresszeile als Host; eine fremde Seite, die ihren Namen auf 127.0.0.1 zeigen
        lässt (DNS-Rebinding), kommt mit ihrem eigenen Namen und wird hier abgewiesen (#131)."""
        if not super().parse_request():
            return False
        if not host_erlaubt(self.headers.get("Host"), self.server.server_address[1]):
            self.send_error(403)
            return False
        return True

    def ereignisse_erlaubt(self) -> bool:
        """Der Strom hat Nebenwirkungen (Kiosk vorn, Rezept zurücksetzen). Durch kommt die Kiosk-Seite
        (EventSource derselben Herkunft: Sec-Fetch-Site same-origin, bei GET ohne Origin) und curl
        (beides fehlt). Eine Seite aus dem Netz ist cross-site und trägt ihren Origin (#131)."""
        port = self.server.server_address[1]
        if self.headers.get("Sec-Fetch-Site", "same-origin") not in (
            "same-origin",
            "none",
        ):
            return False
        origin = self.headers.get("Origin")
        return origin is None or origin in (
            f"http://localhost:{port}",
            f"http://127.0.0.1:{port}",
        )

    def do_GET(self):
        if self.path == "/lage":
            return self.lage()
        if urlsplit(self.path).path == "/wach":
            return self.wach_lage()
        if self.path != "/ereignisse":
            return super().do_GET()
        if not self.ereignisse_erlaubt():
            self.send_error(403)
            return
        with ablage_sperre:
            offen = ablage.kiosk_vorn(time.monotonic())
        # Die Kiosk-Seite ist vorn, also ist kein Rezept offen (die Erweiterung läuft nur in https-Seiten und auf dem Home-Assistant-Dashboard).
        with weckwort_sperre:
            weckwort.rezept.zuruecksetzen()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        q: queue.Queue = queue.Queue()
        with abonnenten_sperre:
            abonnenten.append(q)
        # Neue Seite: gleich den aktuellen Stand, damit nach einem Neuladen nichts falsch steht.
        q.put(("verbindung", {"da": ws is not None}))
        q.put(("zustand", {"wert": leitung.zustand}))
        q.put(("camille", camille_state.view(time.monotonic())))
        q.put(("lautstaerke", {"wert": lautstaerke_stand.stellung}))
        for befehl in offen:
            log.info("Befehl %s an die neue Kiosk-Seite", befehl.get("name"))
            q.put(("befehl", befehl))
        for art, e in list(letzte_daten.items()):
            q.put((art, e))
        q.put(("timer", {"timer": timer_stand.anzeige(time.monotonic())}))
        try:
            while True:
                try:
                    art, e = q.get(timeout=15)
                    self.wfile.write(
                        f"event: {art}\ndata: {json.dumps(e, ensure_ascii=False)}\n\n".encode()
                    )
                except queue.Empty:
                    self.wfile.write(b": still\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            with abonnenten_sperre:
                abonnenten.remove(q)

    def lage(self) -> None:
        """Für die Rückweg-Erweiterung in einer App: Elektras Zustand und ein wartender Befehl."""
        # Der Aufruf meldet eine App als vorn und nimmt einen Befehl aus der Ablage. Eine fremde Seite im
        # Kiosk soll ihn nicht abholen können, also wie bei den POST-Wegen nur mit eigenem Header (#120).
        if self.headers.get("X-Kuechen") != "1":
            self.send_error(403)
            return
        jetzt = time.monotonic()
        with ablage_sperre:
            ablage.app_meldet(jetzt)
            befehl = ablage.abholen(jetzt)
        if befehl:
            log.info("Befehl %s von der App abgeholt", befehl.get("name"))
        roh = json.dumps(
            {
                "zustand": leitung.zustand,
                "verbunden": ws is not None,
                "befehl": befehl,
                "diktat": aufnahme.aktiv,
                "weckwort": weckwort_hoert(),
                "wort": weckwort.gehoert,
                "lautstaerke": lautstaerke_stand.stellung,
                "timer": timer_stand.anzeige(jetzt),
                "musik": music_state.poll(jetzt),
                "camille": camille_state.view(jetzt),
            },
            ensure_ascii=False,
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(roh)))
        self.end_headers()
        self.wfile.write(roh)

    def wach_lage(self) -> None:
        """Für den Schlafwächter (pi/schlafen): Darf das Display ausgehen? Er meldet dabei mit
        ?dunkel=0|1, ob es dunkel ist, und bekommt zurück, ob ein Weckwort geweckt haben will (#89)."""
        jetzt = time.monotonic()
        dunkel = parse_qs(urlsplit(self.path).query).get("dunkel", [None])[0]
        # Mit ?dunkel= setzt der Aufruf Zustand: wie bei den POST-Wegen nur mit eigenem Header, den eine
        # fremde Seite im Kiosk nicht ohne Vorabfrage mitschicken kann. Das reine Lesen bleibt offen.
        if dunkel is not None and self.headers.get("X-Kuechen") != "1":
            self.send_error(403)
            return
        with weckwort_sperre:
            if dunkel in ("0", "1"):
                weckwort.anzeige.melden(dunkel == "1", jetzt)
            elif dunkel is not None:
                log.warning("/wach: dunkel=%r ist weder 0 noch 1", dunkel[:20])
            start, zaehler = weckwort.start, weckwort.wecken_zaehler
        with wach_sperre:
            gruende = wach.gruende(leitung.zustand, jetzt, timer_stand.ton_an())
        roh = json.dumps(
            {
                "haelt": bool(gruende),
                "gruende": gruende,
                "start": start,
                "wecken": zaehler,
            }
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(roh)))
        self.end_headers()
        self.wfile.write(roh)

    def antworte(self, code: int, daten: dict) -> None:
        roh = json.dumps(daten, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(roh)))
        self.end_headers()
        self.wfile.write(roh)

    def timer(self, pfad: str, daten: dict) -> None:
        """Timer stellen (Kachel, Koch-Ansicht über die Rückweg-Erweiterung, #49), löschen, Alarm quittieren.
        Stellen und Löschen gehen über die Bridge, die den Stand führt: ohne Leitung 503 mit dem Satz, den die
        Seite zeigt. Ein läutender Timer lässt sich auch ohne Leitung quittieren."""
        tid = daten.get("id")
        if pfad == "/timer":
            nachricht, fehler = stellen_pruefen(daten)
            if nachricht is None:
                return self.antworte(400, {"fehler": fehler})
            # Erst die Leitung: beim Trennen bleibt der Stand stehen und wäre veraltet.
            if not bruecke_steht():
                return self.antworte(503, {"fehler": NICHT_ERREICHBAR})
            name = nachricht.get("name") or standardname(nachricht["sekunden"])
            if timer_stand.voll_fuer(name):
                return self.antworte(409, {"fehler": TIMER_VOLL})
            if not an_bruecke(nachricht):
                return self.antworte(503, {"fehler": NICHT_ERREICHBAR})
            log.info(
                "Timer: %s, %d s angefordert",
                nachricht.get("name", "ohne Namen"),
                nachricht["sekunden"],
            )
            return self.antworte(200, {})
        if pfad == "/timer/ruhe":
            if tid is not None and type(tid) is not int:
                return self.antworte(400, {"fehler": "id muss eine ganze Zahl sein"})
            timer_ruhe_senden(timer_stand.quittieren(False, tid))
            return self.antworte(200, {})
        if type(tid) is not int:
            return self.antworte(400, {"fehler": "id muss eine ganze Zahl sein"})
        if timer_stand.quittieren(False, tid):
            timer_ruhe_senden([tid])
            return self.antworte(200, {})
        if not an_bruecke({"type": "timer_loeschen", "id": tid}):
            return self.antworte(503, {"fehler": NICHT_ERREICHBAR})
        self.antworte(200, {})

    def music(self, daten: dict) -> None:
        """Music for the open recipe (#208): pass the tap on to the bridge. Without a connection the bar
        gets the sentence to show; while a search runs, another tap does nothing."""
        request = music_request(daten)
        if request is None:
            return self.antworte(400, {"fehler": "id ist keine gültige Rezept-ID"})
        if not bruecke_steht():
            return self.antworte(503, {"fehler": NICHT_ERREICHBAR})
        if not music_state.start(time.monotonic()):
            return self.antworte(200, {})
        if not an_bruecke(request):
            music_state.cancel()
            return self.antworte(503, {"fehler": NICHT_ERREICHBAR})
        log.info("Music: requested for recipe %s", request["id"])
        self.antworte(200, {})

    def camille(self, daten: dict) -> None:
        """A tap on Camille or her buttons: pass it on, the bridge answers with her new state."""
        request = camille_request(daten)
        if request is None:
            return self.antworte(400, {"fehler": "aktion ist unbekannt"})
        if not an_bruecke(request):
            return self.antworte(503, {"fehler": CAMILLE_UNREACHABLE})
        log.info("Camille: %s tapped", request["aktion"])
        self.antworte(200, {})

    def diktat(self, schritt: str, daten: dict) -> None:
        """start: Aufnahme an, Antwort mit ihrer Nummer. stopp: Aufnahme aus (Tipp).
        ergebnis {id, satz?}: wartet, bis diese Aufnahme endet (Ruhe, Tipp, Frist), und gibt den
        erkannten Text zurück; für eine veraltete Nummer sofort leeren Text. Mit satz "ganz"
        (Knopf mit data-kd-diktat-satz="ganz") kommt der Satz ungekürzt zurück."""
        if schritt == "stopp":
            with aufnahme_sperre:
                aufnahme.beenden("Tipp")
            return self.antworte(200, {})
        schluessel = geheimnis("OPENAI_API_KEY", OPENAI_DATEI)
        if not schluessel:
            return self.antworte(
                503, {"fehler": "Kein OpenAI-Schlüssel auf dem Display."}
            )
        if schritt == "start":
            with aufnahme_sperre:
                nummer = aufnahme.start()
            log.info("Diktat: Aufnahme %d läuft", nummer)
            return self.antworte(200, {"id": nummer})
        if not aufnahme.fertig.wait(timeout=MAX_S + 1):
            with aufnahme_sperre:
                aufnahme.beenden("Zeit abgelaufen")  # Mikrofon lieferte nichts mehr
        with aufnahme_sperre:
            if daten.get("id") != aufnahme.nummer:
                return self.antworte(200, {"text": ""})
            ton = aufnahme.nehmen()
            grund, boden, spitze = aufnahme.grund, aufnahme.boden_db, aufnahme.spitze()
        dauer = aufnahme.sekunden(ton)
        # Nur Längen und Pegel ins Journal, nicht was gesucht wurde. Die Pegel sind zum
        # Nachstellen der Schwellen in diktat.py.
        werte = f"{dauer:.1f} s Ton, Ende: {grund}, Boden {boden:.0f} dB, Spitze {spitze:.0f} dB"
        if dauer < MIN_S:
            log.info("Diktat: %s, zu kurz", werte)
            return self.antworte(200, {"text": ""})
        if grund == "keine Sprache":
            # Nur Raumton: nicht an die Spracherkennung, die könnte daraus Text erfinden.
            log.info("Diktat: %s, keine Sprache, nicht erkannt", werte)
            return self.antworte(200, {"text": ""})
        beginn = time.monotonic()
        try:
            text = transkribieren(ton, RATE, schluessel, DIKTAT_MODELL)
        except DiktatFehler as fehler:
            log.warning("Diktat: %s; %s", werte, fehler)
            return self.antworte(502, {"fehler": "Die Spracherkennung ging nicht."})
        erkannt = time.monotonic() - beginn
        # Ein ganzer Satz („spiel mir was von Queen“) gehört nicht ins Suchfeld. Das Modell
        # zieht den Suchbegriff heraus; geht das schief, streicht der Rückfall Füllwörter.
        begriff, wie = text, "kurz"
        if daten.get("satz") == "ganz":
            wie = "ganzer Satz"
        elif braucht_modell(text):
            begriff, quelle = suchbegriff(text, schluessel, DIKTAT_TEXT_MODELL)
            if quelle == "rueckfall":
                wie = "Rückfall"
            else:
                wie = "Modell, unverändert" if begriff == text else "Modell"
        log.info(
            "Diktat: %s, %.1f s Erkennung, %.1f s gesamt, %d → %d Zeichen (%s)",
            werte,
            erkannt,
            time.monotonic() - beginn,
            len(text),
            len(begriff),
            wie,
        )
        self.antworte(200, {"text": begriff})

    def do_POST(self):
        try:
            laenge = int(self.headers.get("Content-Length", 0))
        except ValueError:
            laenge = -1
        if laenge < 0:
            self.antworte(400, {"fehler": "Content-Length ungültig"})
            return
        if laenge > POST_MAX_BYTES:
            # Den Body nicht lesen; die Verbindung schließen, sonst bliebe er im Strom hängen.
            self.close_connection = True
            self.antworte(413, {"fehler": f"Body größer als {POST_MAX_BYTES} Bytes"})
            return
        roh = self.rfile.read(laenge).decode(errors="replace")
        try:
            daten = json.loads(roh) if roh else {}
        except json.JSONDecodeError:
            daten = {}
        except (ValueError, RecursionError):
            # Zu lange Ziffernfolge (int-Grenze) oder zu tiefe Verschachtelung: sonst bricht die
            # Anfrage ohne Antwort ab (#131).
            self.antworte(400, {"fehler": "Body nicht lesbar"})
            return
        # Was Mikrofon oder Elektra auslöst, nur mit eigenem Header. Eine fremde Webseite im Kiosk
        # kann ihn nicht ohne Vorabfrage (OPTIONS, beantwortet der Dienst nicht) mitschicken;
        # ohne ihn könnte sie per no-cors-POST das Mikrofon öffnen (verifier zu #71).
        if self.path in GESCHUETZT and self.headers.get("X-Kuechen") != "1":
            self.send_error(403)
            return
        if self.path == "/weg":
            # fetch mit keepalive der Kiosk-Seite beim Verlassen (sendBeacon kann keinen Header setzen)
            with ablage_sperre:
                ablage.kiosk_geht()
            self.send_response(204)
            self.end_headers()
            return
        if not isinstance(daten, dict):
            log.warning("POST %s: Body ist kein JSON-Objekt: %s", self.path, roh[:80])
            self.antworte(400, {"fehler": "Body muss ein JSON-Objekt sein"})
            return
        if self.path == "/lautstaerke":
            # Der Schieber der Rückweg-Leiste (#99). Ungültige Werte ändern nichts.
            stellung = pruefen(daten.get("wert"))
            if stellung is None:
                log.warning("Lautstärke: ungültiger Wert %s", roh[:80])
                self.antworte(
                    400, {"fehler": "wert muss eine ganze Zahl von 0 bis 100 sein"}
                )
                return
            lautstaerke(stellung)
            self.antworte(200, {"wert": stellung})
            return
        if self.path == "/video":
            # Die Rückweg-Erweiterung meldet die <video>-Elemente der offenen Seite (#48).
            with wach_sperre:
                vorher = wach.video_laeuft(time.monotonic())
                probleme = wach.video_melden(daten.get("videos"), time.monotonic())
                jetzt_an = wach.video_laeuft(time.monotonic())
            for problem in probleme:
                log.warning("Video-Meldung: %s", problem)
            if jetzt_an != vorher:
                log.info(
                    "Video: %s", "läuft, hält das Display wach" if jetzt_an else "aus"
                )
            self.send_response(204)
            self.end_headers()
            return
        if self.path == "/rezept":
            # Die Rückweg-Erweiterung meldet alle 2 s, ob ein Rezept von mise-en-place offen ist (#89).
            offen = daten.get("offen")
            if not isinstance(offen, bool):
                log.warning("Rezept-Meldung ohne offen=true/false: %s", roh[:80])
                self.send_error(400)
                return
            with weckwort_sperre:
                vorher = weckwort.rezept.offen
                weckwort.rezept.melden(offen, time.monotonic())
            if offen != vorher:
                log.info("Rezept: %s", "offen" if offen else "zu")
            rezept_weiterleiten(rezept_nachricht(daten))
            self.send_response(204)
            self.end_headers()
            return
        if self.path == "/musik":
            return self.music(daten)
        if self.path == "/camille":
            return self.camille(daten)
        if self.path in ("/timer", "/timer/loeschen", "/timer/ruhe"):
            return self.timer(self.path, daten)
        if self.path in ("/diktat/start", "/diktat/stopp", "/diktat/ergebnis"):
            return self.diktat(self.path.rsplit("/", 1)[1], daten)
        if self.path == "/tipp" and camille_state.state in ("verbindet", "laeuft"):
            # The microphone button of the return bar during a lesson. "ende" or "wort" would take the
            # device away from Camille, so the button does what a tap on her does.
            an_bruecke({"type": "camille", "aktion": "pause"})
        elif self.path == "/tipp":
            with leitung_sperre:
                gruss_beenden("Tipp")
                ausfuehren(leitung.tipp(ws is not None))
        elif self.path == "/stopp":
            with leitung_sperre:
                gruss_beenden("Stopp")
                ausfuehren(leitung.stopp())
        elif self.path == "/quittung":
            nachricht, zeile = quittung_leiten(daten)
            if nachricht:
                an_bruecke(nachricht)
            if zeile:
                log.info("%s", zeile)
        elif self.path == "/geste":
            # Vom Kameradienst: an die Seite (Blättern, Rückmeldung) und Stopp an die Bridge.
            if "richtung" in daten and not isinstance(daten["richtung"], str):
                self.antworte(400, {"fehler": "richtung muss ein Text sein"})
                return
            log.info("Geste: %s", daten)
            if daten.get("art") == "wischen" and geste_blaettert_rezept(daten):
                pass  # Rezept offen: die Kiosk-Seite ist nicht vorn und bekommt das Wischen nicht
            else:
                an_seite("geste", daten)
            if daten.get("art") == "stopp":
                # Läutet ein Timer, beendet die flache Hand zuerst den Alarm (#49); Elektra bekommt sie auch.
                timer_ruhe_senden(timer_stand.quittieren(True))
                with leitung_sperre:
                    gruss_beenden("Geste Stopp")
                    ausfuehren(leitung.stopp())
        elif self.path == "/hinweis":
            # Text in der Zeile der Seite, z. B. Anweisungen beim Messen der Gesten.
            an_seite("text", {"rolle": "hinweis", "text": str(daten.get("text", ""))})
        elif self.path == "/sperren":
            # Langes Drücken auf die Terminkarte (#82). Die Sperre gilt erst, wenn Home Assistant sie hat.
            if not sperre.aktiv:
                self.send_error(404)
                return
            if ha_verbindung is None:
                log.warning("Sperre: kein Home-Assistant-Zugang (HA_TOKEN fehlt)")
                an_seite("hinweis", {"text": HINWEIS_FEHLER})
            else:
                sperre.sperren(
                    ha_verbindung,
                    letzte_daten,
                    an_seite,
                    lambda text: an_seite("hinweis", {"text": text}),
                )
        elif self.path == "/hand":
            an_seite("hand", daten)
        elif self.path == "/messung":
            log.info("Messung Seite: %s", roh)
        else:
            self.send_error(404)
            return
        self.send_response(204)
        self.end_headers()


# --- Weckwort -----------------------------------------------------------------
WORT_TEXT = {VOR: "weiter", ZURUECK: "zurück"}  # fürs Journal: das gesagte Wort


def weckwort_belegt() -> bool:
    """Elektra, ein Diktat oder Wiedergabe sind dran: Dann wertet die Erkennung nichts aus."""
    return (
        leitung.zustand != "aus"
        or leitung.mikro_offen
        or aufnahme.aktiv
        or not wiedergabe.empty()
        or gruss.laeuft()
        or camille_state.state == "verbindet"
    )


def weckwort_hoert() -> bool:
    """Bekommt die Erkennung gerade Ton? Zeigt die Rückweg-Leiste an. Ohne Erkennung nie."""
    if lauscher is None or not lauscher.bereit:
        return False
    with weckwort_sperre:
        return weckwort.hoert(weckwort_belegt(), time.monotonic())


def weckwort_text(text: str) -> None:
    """Läuft im Faden der Erkennung: ein Ergebnis auswerten und ausführen."""
    jetzt = time.monotonic()
    with weckwort_sperre:
        treffer = weckwort.wort(text, weckwort_belegt(), jetzt)
        zaehler = weckwort.wecken_zaehler
    if treffer is None or treffer.aktion == NICHTS:
        return
    if treffer.aktion == WECKEN:
        log.info(
            "Weckwort „%s“: wecken (%s), Zähler %d",
            WORT_TEXT[treffer.wort],
            treffer.grund,
            zaehler,
        )
        return
    global lokal_zaehler
    lokal_zaehler += 1  # nur dieser Faden schreibt
    richtung = "vor" if treffer.aktion == VOR else "zurueck"
    with wach_sperre:
        wach.wort_gehoert(jetzt)
    log.info("Weckwort „%s“: blättern %s", WORT_TEXT[treffer.wort], richtung)
    befehl_ablegen(
        {
            "id": f"lokal-{lokal_zaehler}",
            "name": "rezeptschritt",
            "argumente": {"richtung": richtung},
        }
    )


GESTE_RICHTUNG = {
    "links": "vor",
    "rechts": "zurueck",
}  # wie auf dem Touchscreen: nach links wischen = weiter
geste_zaehler = itertools.count(1)


def geste_blaettert_rezept(daten: dict) -> bool:
    """Wischen bei offenem Rezept (kuechen-display#2): ein Schritt vor oder zurück, auf demselben Weg wie das
    Weckwort (Befehl rezeptschritt für die Rückweg-Erweiterung). True, wenn das Wischen damit erledigt ist;
    False, wenn kein Rezept offen ist und die Kiosk-Seite blättert. Bei dunklem Display geschieht nichts."""
    richtung = GESTE_RICHTUNG.get(daten.get("richtung"))
    jetzt = time.monotonic()
    with weckwort_sperre:
        offen = weckwort.rezept.gilt(jetzt, weckwort.anzeige.seit(jetzt))
        dunkel = weckwort.anzeige.stand(jetzt)
    if not offen or richtung is None:
        return False
    if dunkel:
        log.info("Wischen bei dunklem Display, nicht geblättert")
        return True
    befehl_ablegen(
        {
            "id": f"lokal-geste-{next(geste_zaehler)}",
            "name": "rezeptschritt",
            "argumente": {"richtung": richtung},
        }
    )
    return True


def timer_aus_hoert() -> bool:
    """Bekommt die „Timer aus“-Erkennung gerade Ton? Nur solange ein Alarmton läutet."""
    if timer_aus_lauscher is None or not timer_aus_lauscher.bereit:
        return False
    with weckwort_sperre:
        return timer_aus.hoert(
            timer_stand.ton_an(), weckwort_belegt(), time.monotonic()
        )


def timer_aus_text(text: str) -> None:
    """Läuft im Faden der Erkennung: „Timer aus“ beendet den Alarm, auf demselben Weg wie der Tipp
    auf die Karte und die flache Hand (quittieren und timer_ruhe an die Bridge)."""
    with weckwort_sperre:
        treffer = timer_aus.wort(
            text, timer_stand.ton_an(), weckwort_belegt(), time.monotonic()
        )
    if not treffer:
        return
    log.info("Timer aus (gesprochen): %r", text)
    timer_ruhe_senden(timer_stand.quittieren(True))


def weckwort_starten() -> None:
    """Schalter WECKWORT=an|aus; Vosk und Modell werden erst hier geladen. Jeder Ausgang ins
    Journal, auch der stille Fall „aus“."""
    global lauscher, timer_aus_lauscher
    schalter = os.environ.get("WECKWORT", "an").strip().lower()
    if schalter == "aus":
        log.info("Weckwort aus (WECKWORT=aus in der Unit)")
        return
    if schalter != "an":
        log.error(
            "WECKWORT=%r geht nicht (an oder aus), das Weckwort bleibt aus", schalter
        )
        return
    erkenner, fehler = erkenner_laden(WECKWORT_MODELL, RATE)
    if erkenner is None:
        log.error("Weckwort nicht verfügbar: %s", fehler)
        return
    lauscher = Lauscher(erkenner, weckwort_text)
    thread_starten(lauscher.lauf, name="weckwort")
    timer_aus_lauscher = Lauscher(
        erkenner.weiterer(TIMER_AUS_GRAMMATIK), timer_aus_text, name="Timer aus"
    )
    thread_starten(timer_aus_lauscher.lauf, name="timer-aus")
    log.info(
        "Weckwort bereit (Modell %s), hört bei offenem Rezept zu", WECKWORT_MODELL.name
    )


# --- Aktivierungswort ---------------------------------------------------------
def aktivierung_hoert() -> bool:
    """Bekommt Hark gerade Ton? Nicht, solange Elektra, ein Diktat oder die Wiedergabe dran sind."""
    with aktivierung_sperre:
        return aktivierung.hoert(weckwort_belegt(), time.monotonic())


def aktivierung_treffer(treffer: dict) -> None:
    """Läuft im Faden von Hark: Das Aktivierungswort beginnt ein Gespräch, wie der Tipp auf die Figur."""
    jetzt = time.monotonic()
    with weckwort_sperre:
        dunkel = weckwort.anzeige.stand(jetzt)
    with aktivierung_sperre:
        ruf = aktivierung.ruf(weckwort_belegt(), jetzt, dunkel)
    wert = treffer.get("combined_score", 0.0)
    schwelle = treffer.get("threshold", 0.0)
    if ruf is None:
        log.info(
            "Aktivierungswort „%s“: Treffer %.2f (Schwelle %.2f) verworfen, ein Gespräch ist dran",
            treffer.get("phrase", "?"),
            wert,
            schwelle,
        )
        return
    zaehler = None
    if ruf.wecken:
        with weckwort_sperre:
            zaehler = weckwort.wecken()
    log.info(
        "Aktivierungswort „%s“: Treffer %.2f, Schwelle %.2f%s",
        treffer.get("phrase", "?"),
        wert,
        schwelle,
        f", wecken ({ruf.grund}), Zähler {zaehler}" if ruf.wecken else "",
    )
    with leitung_sperre:
        # Zwischen Prüfung und hier kann ein Tipp ein Gespräch geöffnet haben: `tipp` würde es beenden.
        if leitung.zustand != "aus" or leitung.mikro_offen:
            log.info("Aktivierungswort: Gespräch läuft schon, nichts zu tun")
            return
        # Der Gruß zuerst: Ab dem ersten Mikrofonrahmen nach `tipp` geht sonst Kanal 0 zur Bridge.
        # Ohne Leitung öffnet `tipp` nichts, dann gibt es auch keinen Gruß.
        if ws is not None and gruss.starten():
            log.info("Gruß: spielt (%d Rahmen)", len(gruss.rahmen))
        ausfuehren(leitung.tipp(ws is not None, weckwort=True))


def gruss_beenden(wer: str) -> None:
    """Tipp oder Geste Stopp während des Grußes: sofort aufhören (nur das verwirft den Gruß)."""
    if gruss.stoppen():
        log.info("Gruß: beendet (%s)", wer)


def gruss_laden() -> None:
    """Beim Start einmal: alle `gruss-*.wav` aus dem Ordner. Eine Datei mit falschem Format wird
    übersprungen (eine Zeile im Journal); ist keine brauchbar, gibt es keinen Gruß (eine Zeile).
    Alles andere läuft wie bisher."""
    namen, fehler = gruss.laden_ordner(GRUSS_ORDNER)
    if not namen:
        log.warning("Kein Gruß nach „Hey Elektra“: %s", "; ".join(fehler))
        return
    for f in fehler:
        log.warning("Gruß nach „Hey Elektra“: Datei übersprungen: %s", f)
    log.info("Gruß bereit: %s (je Treffer eine zufällig)", ", ".join(namen))


def aktivierung_faden() -> None:
    """Lädt Hark (beim ersten Start mit Netz für die Gewichte) und lässt es dann rechnen. Ein
    Fehler beim Laden kommt ins Journal, der Dienst läuft ohne Aktivierungswort weiter."""
    global aktivierung_lauscher
    words = wake_words()
    erkenner, fehler = hark_laden(clips=hit_clips, words=words)
    if erkenner is None:
        log.error("Aktivierungswort nicht verfügbar: %s", fehler)
        return
    neu = Lauscher(erkenner, aktivierung_treffer, name="das Aktivierungswort")
    aktivierung_lauscher = neu
    log.info(
        "Aktivierungswort bereit (%s, Hark %s, Kanal %d)",
        " und ".join(f"„{wort}“" for wort, _ in words),
        hark_version(),
        AKTIVIERUNG_KANAL,
    )
    log.info(
        "Aktivierungswort: Ton der Treffer wird %s",
        "gespeichert" if hit_clips.enabled else "nicht gespeichert",
    )
    neu.lauf()


def aktivierung_starten() -> None:
    """Schalter AKTIVIERUNG=an|aus. Hark lädt in einem eigenen Faden, damit der Start nicht auf das
    Netz wartet. Jeder Ausgang ins Journal, auch der stille Fall „aus“."""
    schalter = os.environ.get("AKTIVIERUNG", "an").strip().lower()
    if schalter == "aus":
        log.info("Aktivierungswort aus (AKTIVIERUNG=aus in der Unit)")
        return
    if schalter != "an":
        log.error(
            "AKTIVIERUNG=%r geht nicht (an oder aus), das Aktivierungswort bleibt aus",
            schalter,
        )
        return
    thread_starten(aktivierung_faden, name="aktivierung")


# --- Ton ----------------------------------------------------------------------
def verwerfen() -> None:
    # Erst leeren, dann zurücksetzen: Holt der Wiedergabe-Faden dazwischen noch einen alten
    # Rahmen, setzt `zuruecksetzen` den Zustand danach ohnehin zurück.
    n = 0
    while True:
        try:
            wiedergabe.get_nowait()
            n += 1
        except queue.Empty:
            break
    vorpuffer.zuruecksetzen()
    if n:
        log.info("Wiedergabe: %d Rahmen verworfen", n)


def pipewire_setzen(stellung: int) -> bool:
    """Stellt PipeWire auf die Lautstärke zur Stellung (lautstaerke.py). False, wenn wpctl scheitert."""
    try:
        r = subprocess.run(
            [
                "wpctl",
                "set-volume",
                "@DEFAULT_AUDIO_SINK@",
                f"{pipewire_anteil(stellung):.3f}",
            ],
            check=False,
            timeout=WPCTL_TIMEOUT_S,
        )
    except subprocess.TimeoutExpired:
        # Der Aufruf läuft unter der Lautstärke-Sperre und über den Bridge-Befehl im Faden der Schleife.
        log.warning("Lautstärke: wpctl antwortet nicht (%d s)", WPCTL_TIMEOUT_S)
        return False
    except OSError as e:
        log.warning("Lautstärke: wpctl nicht gestartet: %s", e)
        return False
    return r.returncode == 0


def lautstaerke(wert: int) -> None:
    """Der eine Weg für Schieber (POST /lautstaerke) und Bridge-Befehl: merken und einstellen."""
    with lautstaerke_stand.sperre:
        lautstaerke_stand.setzen(wert)
        log.info("Lautstärke: %d", wert)
        pipewire_setzen(wert)
        # Alle offenen Kiosk-Seiten zeigen den neuen Stand (#103), egal wer ihn ausgelöst hat. Unter der
        # Sperre, damit zwei gleichzeitige Aufrufe ihre Meldungen nicht vertauschen (put blockiert nicht).
        an_seite("lautstaerke", {"wert": wert})
        # Die Bridge erfährt den Stand auch (rundfunk#253). an_bruecke legt die Nachricht nur in die
        # Schleife der Bridge-Verbindung und wartet nicht auf das Netz. Jede Stellung geht einzeln raus,
        # in der Reihenfolge der Aufrufe; die zuletzt gemeldete ist so immer der Endstand. Ohne Leitung
        # geschieht nichts, beim nächsten Verbinden steht der Stand im hallo.
        an_bruecke({"type": "lautstaerke", "wert": wert})


def lautstaerke_wiederherstellen(versuche: int = 30, pause_s: float = 2.0) -> None:
    """Beim Start die gemerkte Stellung einstellen (geladen wird sie in main, damit /lage sie sofort
    kennt). PipeWire läuft beim Systemstart oft noch nicht, deshalb ein paar Versuche. Stellt in der
    Zwischenzeit jemand die Lautstärke, gilt das."""
    with lautstaerke_stand.sperre:
        stellung = lautstaerke_stand.stellung
    for versuch in range(versuche):
        with lautstaerke_stand.sperre:
            if lautstaerke_stand.stellung != stellung:
                return
            if pipewire_setzen(stellung):
                log.info("Lautstärke: Stellung %d wiederhergestellt", stellung)
                return
        time.sleep(pause_s)
    log.warning(
        "Lautstärke: PipeWire nicht erreicht, Stellung %d nicht gesetzt", stellung
    )


def camille_mouth(frame: bytes | None) -> None:
    """Camille's mouth follows the voice being played. Only changes go to the page, and only in a lesson."""
    position = mouth.frame(frame if camille_state.state == "laeuft" else None)
    if position is not None:
        an_seite("mund", {"wert": position})


def wiedergabe_schleife(weiter=lambda: True, warten=time.sleep) -> None:
    """Schreibt im 60-ms-Takt an pw-cat: Elektras Stimme oder Stille.

    Nach leerer Schlange wartet die Stimme im Vorpuffer auf Nachschub (vorpuffer.py, #138), damit
    ein knapp verspäteter Rahmen kein Loch mitten ins Wort reißt.

    Die Stille hält den Ausgang wach. Bluetooth verschluckt sonst beim Aufwachen
    rund eine Sekunde (Tischtest 8.11.2026).

    Die Pipe zu pw-cat füllt sich trotzdem: Der Takt kommt vom Pi, verbraucht wird im Takt der
    Soundkarte, und die ist etwas langsamer (nach 33,7 h lagen 5,8 s in der Pipe, #187). Verwerfen
    wirkt nur auf die Schlange, nicht auf das, was schon in der Pipe liegt. Darum liest die Schleife
    vor jedem Schreiben den Füllstand und lässt bei Rückstand einen Rahmen Stille aus (rueckstand.py).
    Stimme, Gruß und Weckerton gehen immer hinaus.
    """
    stille = bytes(RAHMEN_BYTES)
    gestoert = False
    while weiter():
        try:
            prozess = subprocess.Popen(
                [
                    "pw-cat",
                    "--playback",
                    "--raw",
                    "--format",
                    "s16",
                    "--rate",
                    str(RATE),
                    "--channels",
                    "1",
                    "--latency",
                    "60ms",
                    "--media-role",
                    "Assistant",
                    "-",
                ],
                stdin=subprocess.PIPE,
            )
        except OSError as fehler:
            # Fehlt pw-cat, wäre ein Prozessende ein Neustart alle 5 s ohne Aussicht auf Besserung (#122).
            if not gestoert:
                log.warning("pw-cat startet nicht: %s, neuer Versuch in 2 s", fehler)
            gestoert = True
            # Ohne Wiedergabe bliebe der Gruß offen: Das Mikrofon schickte dauerhaft Stille.
            gruss.stoppen()
            warten(2)
            continue
        if gestoert:
            log.info("pw-cat läuft wieder")
            gestoert = False
        takt = time.monotonic()
        rueckstand = Rueckstand()
        try:
            while True:
                # Der Gruß geht vor; `verwerfen` (Bridge) kommt an ihn nicht heran.
                rahmen = gruss.naechster()
                if rahmen is None:
                    rahmen, luecke = vorpuffer.naechster(wiedergabe)
                    if luecke is not None:
                        log.info(
                            "Wiedergabe: Unterlauf beim Sprechen, %d ms Stille (#138)",
                            round(luecke * RAHMEN_S * 1000),
                        )
                    camille_mouth(rahmen)
                    # Der Weckerton eines Timers (#49) läuft unter Elektras Stimme weiter, leiser.
                    wecker = weckerton.naechster(timer_stand.ton_an())
                    if wecker is not None:
                        rahmen = mischen(wecker, rahmen)
                    elif rahmen is None:
                        rahmen = stille
                # Die Zähler oben (Vorpuffer, Gruß, Weckerton) sind in diesem Takt schon gelaufen;
                # entfällt Stille, ändert das nichts an ihnen.
                schreiben, meldung = rueckstand.schreiben(
                    fuellstand(prozess.stdin.fileno()), rahmen is stille
                )
                if meldung:
                    log.warning(meldung)
                if schreiben:
                    prozess.stdin.write(rahmen)
                    prozess.stdin.flush()
                elif prozess.poll() is not None:
                    # Solange Stille entfällt, schreibt nichts und merkt den Tod von pw-cat nicht.
                    # Der Füllstand hilft nicht: Nach dem Ende des Lesers meldet FIONREAD am
                    # Schreibende die alten Bytes weiter (am Gerät gemessen, 20.12.2026). Dieselbe
                    # Ausnahme wie beim Schreiben, damit der Neustart unten läuft.
                    raise BrokenPipeError
                takt += RAHMEN_S
                pause = takt - time.monotonic()
                if pause > 0:
                    time.sleep(pause)
                elif pause < -0.5:
                    takt = time.monotonic()  # nach einem Hänger nicht hinterherhetzen
        except (BrokenPipeError, OSError):
            log.warning("pw-cat beendet (Code %s), starte neu", prozess.poll())
            # Der Rest des Grußes wird nie gespielt. Lief schon etwas, gilt die Totzeit noch kurz.
            gruss.stoppen()
            time.sleep(1)


def mikro_schleife(weiter=lambda: True, warten=time.sleep) -> None:
    """Liest den XVF3800 direkt über ALSA (PipeWire reicht im Profil 2.1 nur zwei Kanäle durch)
    und schickt Kanal 0, solange das Mikrofon offen ist."""
    gestoert = False
    while weiter():
        try:
            prozess = subprocess.Popen(
                [
                    "arecord",
                    "-q",
                    "-D",
                    MIKRO,
                    "-f",
                    "S16_LE",
                    "-r",
                    str(RATE),
                    "-c",
                    str(XVF_KANAELE),
                    "-t",
                    "raw",
                ],
                stdout=subprocess.PIPE,
            )
        except OSError as fehler:
            if not gestoert:
                log.warning("arecord startet nicht: %s, neuer Versuch in 2 s", fehler)
            gestoert = True
            warten(2)
            continue
        gestoert = False
        log.info("Mikrofon %s offen", MIKRO)
        while True:
            roh = prozess.stdout.read(ROH_BYTES)
            if len(roh) < ROH_BYTES:
                break
            ton = kanal(roh)
            # Während des Grußes und danach Stille statt Kanal 0, im selben Takt (gruss.py).
            stumm = gruss.stumm()
            if leitung.mikro_offen:
                an_bruecke(bytes(RAHMEN_BYTES) if stumm else ton)
            if aufnahme.aktiv:
                with aufnahme_sperre:
                    aufnahme.rahmen(ton)
            if lauscher is not None:
                lauscher.rahmen(ton, weckwort_hoert())
            if timer_aus_lauscher is not None:
                timer_aus_lauscher.rahmen(ton, timer_aus_hoert())
            if aktivierung_lauscher is not None and aktivierung_lauscher.bereit:
                # Hark hört auf Kanal 1; das Gespräch mit der Bridge bleibt auf Kanal 0.
                hoeren = aktivierung_hoert()
                aktivierung_lauscher.rahmen(
                    kanal(roh, AKTIVIERUNG_KANAL) if hoeren else b"", hoeren
                )
        log.warning("arecord beendet (Code %s), starte neu", prozess.wait())
        time.sleep(2)


# --- Daten aus Home Assistant -------------------------------------------------
class Abruf:
    """Ein Abruf aus Home Assistant mit eigenem Fehlerstand: Schlägt er fehl, behält die Seite
    den letzten Stand; der Fehler steht einmal im Journal, bis es wieder geht."""

    def __init__(self, was: str) -> None:
        self.was = was
        self.gestoert = False

    def __call__(self, holen):
        try:
            ergebnis = holen()
        except (OSError, ValueError) as fehler:
            if not self.gestoert:
                log.warning("%s: Home Assistant antwortet nicht: %s", self.was, fehler)
            self.gestoert = True
            return None
        except Exception:
            # Tiefer falsch geformte Antworten (AttributeError, TypeError, ...) dürfen den
            # Datenfaden nicht beenden: Er startet nicht neu (#118). Der Traceback kommt einmal
            # je Störung ins Journal, die Seite behält den letzten Stand.
            if not self.gestoert:
                log.exception("%s: Abruf fehlgeschlagen", self.was)
            self.gestoert = True
            return None
        if self.gestoert:
            log.info("%s: Home Assistant antwortet wieder", self.was)
        self.gestoert = False
        return ergebnis


def daten_schleife() -> None:
    """Holt alle zwei Minuten (bei einem Wechsel der Sperre sofort) die Termine und alle zehn Minuten das Wetter und schickt beides
    der Seite. Scheitert das Wetter oder kennt Home Assistant die Entität noch nicht, folgt in den ersten fünf
    Minuten jede Minute ein Versuch, danach wieder alle zehn Minuten."""
    token = geheimnis("HA_TOKEN", HA_TOKEN_DATEI)
    if token is None:
        log.warning(
            "Kein Wetter, keine Termine: HA_TOKEN fehlt (siehe docs/datenweg.md)"
        )
        return
    global ha_verbindung
    ha = ha_verbindung = HomeAssistant(HA_URL, token)
    wetter_abruf, termine_abruf = Abruf("Wetter"), Abruf("Termine")
    gemeldet = None
    fehlt_gemeldet: list[str] = []
    wetter_faellig = time.monotonic()
    wetter_stoerung_seit = None
    if sperre.aktiv:
        thread_starten(
            sperre.beobachten,
            ha,
            termine_wecker.set,
            SPERRE_TAKT_S,
            name="sperre_beobachten",
        )
    while True:
        karte = None
        jetzt = time.monotonic()
        if jetzt >= wetter_faellig:
            karte = wetter_abruf(
                lambda: wetter_karte(
                    ha, WETTER_ENTITAET, TEMPERATUR_SENSOR, ORT, WARNUNG_SENSOR, ZONE
                )
            )
            pause = WETTER_TAKT_S
            fehlt = karte.pop("fehlt") if karte is not None else True
            if not fehlt:
                wetter_stoerung_seit = None
            else:
                if wetter_stoerung_seit is None:
                    wetter_stoerung_seit = jetzt
                if jetzt - wetter_stoerung_seit < WETTER_SCHNELL_S:
                    pause = WETTER_WIEDERHOLEN_S
            wetter_faellig = jetzt + pause
        if karte is not None:
            if karte["unbekannt"] and karte["zustand"] != gemeldet:
                log.warning(
                    "Wetter: %s liefert '%s', dafür gibt es kein Bild",
                    WETTER_ENTITAET,
                    karte["zustand"],
                )
            gemeldet = karte["zustand"] if karte["unbekannt"] else None
            if karte != {**letzte_daten.get("wetter", {}), "stand": karte["stand"]}:
                log.info(
                    "Wetter: %s, %s, Bild %s",
                    karte["temperatur"],
                    karte["zustand"],
                    karte["bild"],
                )
            letzte_daten["wetter"] = karte
            an_seite("wetter", karte)

        # Erst der Helfer, dann (nur wenn nicht gesperrt) die Termine; gesperrt wird nichts abgerufen.
        alt = {
            k: v
            for k, v in letzte_daten.get("termine", {}).items()
            if k not in ("gesperrt", "sperrbar")
        }

        def termine_holen():
            nonlocal fehlt_gemeldet
            karte = termine_abruf(
                lambda: termine_karte(ha, KALENDER, datetime.now(ZONE))
            )
            if karte is not None:
                fehlt = karte.pop("fehlt")
                if fehlt and fehlt != fehlt_gemeldet:
                    log.warning(
                        "Termine: Home Assistant kennt %s nicht", ", ".join(fehlt)
                    )
                fehlt_gemeldet = fehlt
            return karte

        termine = sperre.zyklus(ha, termine_holen, letzte_daten, an_seite)
        if termine is not None and {**termine, "stand": 0} != {**alt, "stand": 0}:
            log.info(
                "Termine: heute %d, morgen %d, Woche %d",
                len(termine["heute"]),
                len(termine["morgen"]),
                sum(len(t["termine"]) for t in termine["woche"]),
            )
        # Wartet höchstens einen Takt, bei einem Wechsel des Sperr-Helfers oder fälligem Wetter kürzer.
        termine_wecker.wait(
            max(0, min(TERMINE_TAKT_S, wetter_faellig - time.monotonic()))
        )
        termine_wecker.clear()


def netz_schleife() -> None:
    """Meldet der Seite „Kein Netz“, wenn die Standardroute fehlt (pi/dienst/netz.py, #50)."""
    netz = Netz()
    while True:
        try:
            with open("/proc/net/route") as datei:
                route = hat_route(datei.read())
        except OSError:
            route = None
        neu = netz.pruefen(route)
        if neu is not None:
            log.info("Netz: %s", "wieder da" if neu else "keine Standardroute")
            letzte_daten["netz"] = {"da": neu}
            an_seite("netz", {"da": neu})
        time.sleep(NETZ_TAKT_S)


# --- Bridge -------------------------------------------------------------------
def hallo_nachricht() -> dict:
    """Erste Nachricht an die Bridge. Aufrufer hält die Lautstärke-Sperre, wenn Stand und Leitung zusammenpassen müssen."""
    return {"type": "hallo", "apps": APPS, "lautstaerke": lautstaerke_stand.stellung}


async def bruecke_beginnen(verbindung) -> None:
    """hallo senden, dann erst die Leitung freigeben (`ws`), damit keine Meldung vor dem hallo rausgeht,
    egal wie `send` sich verhält. Hat sich die Stellung seit dem Lesen fürs hallo geändert, geht die
    aktuelle als Meldung nach. Die Prüfung und das Setzen von `ws` laufen unter der Lautstärke-Sperre:
    Eine Änderung davor sieht die Prüfung, eine danach sieht `lautstaerke()` mit gesetzter Leitung. Das
    Nachschicken geht über an_bruecke (Schleife), damit es hinter keiner späteren Meldung einsortiert wird."""
    global ws
    with lautstaerke_stand.sperre:
        hallo = hallo_nachricht()
    await verbindung.send(json.dumps(hallo))
    with lautstaerke_stand.sperre:
        ws = verbindung
        if lautstaerke_stand.stellung != hallo["lautstaerke"]:
            an_bruecke({"type": "lautstaerke", "wert": lautstaerke_stand.stellung})
    # Nach dem hallo der Stand des offenen Rezepts (rundfunk#246), auch bei Wiederverbindung.
    # Nur, wenn die Seite es noch meldet: Dieselbe Frist wie beim Weckwort (weckwort.rezept.gilt, 8 s,
    # mit Ausnahme für ein dunkles Display). Nach einem Absturz ohne pagehide bleibt sonst ein altes
    # Rezept stehen.
    with weckwort_sperre:
        jetzt = time.monotonic()
        meldet_noch = weckwort.rezept.gilt(jetzt, weckwort.anzeige.seit(jetzt))
    # Alarme, die ohne Leitung quittiert wurden (#49): die Bridge löscht den Timer erst jetzt.
    for tid in timer_stand.nachzuschicken():
        an_bruecke({"type": "timer_ruhe", "id": tid})
    with rezept_sperre:
        if (
            meldet_noch
            and rezept_letzte is not None
            and rezept_letzte["id"] is not None
        ):
            an_bruecke(rezept_letzte)


def nachricht_verarbeiten(nachricht: str) -> None:
    """Eine Textnachricht der Bridge. Was dabei schiefgeht, steht im Journal, und die
    Verbindung bleibt: Eine kaputte Nachricht darf den Sprachweg nicht beenden (#102)."""
    try:
        with leitung_sperre:
            aktionen = leitung.nachricht(nachricht)
        if not aktionen:
            log.warning("Nachricht der Bridge ohne Wirkung: %s", nachricht[:200])
        ausfuehren(aktionen)
    except Exception:
        log.exception("Nachricht der Bridge nicht verarbeitbar: %s", nachricht[:200])


async def bruecke_schleife() -> None:
    global ws
    token = geheimnis("RUNDFUNK_GERAETE_TOKEN", TOKEN_DATEI)
    warte = 1
    while True:
        try:
            async with websockets.connect(
                BRUECKE,
                additional_headers={
                    "Authorization": f"Bearer {token}",
                    "Device-Id": GERAET,
                },
                max_size=None,
            ) as verbindung:
                await bruecke_beginnen(verbindung)
                warte = 1
                log.info("Mit der Bridge verbunden: %s als %s", BRUECKE, GERAET)
                an_seite("verbindung", {"da": True})
                async for nachricht in verbindung:
                    if isinstance(nachricht, bytes):
                        if len(nachricht) == RAHMEN_BYTES:
                            wiedergabe.put(nachricht)
                        else:
                            log.warning(
                                "Wiedergabe-Rahmen mit %d Bytes verworfen",
                                len(nachricht),
                            )
                    else:
                        nachricht_verarbeiten(nachricht)
        except (OSError, websockets.WebSocketException) as fehler:
            log.warning("Bridge nicht erreichbar oder getrennt: %s", fehler)
        ws = None
        music_state.disconnected(NICHT_ERREICHBAR, time.monotonic())
        if camille_state.disconnected(CAMILLE_UNREACHABLE, time.monotonic()):
            an_seite("camille", camille_state.view(time.monotonic()))
        with leitung_sperre:
            ausfuehren(leitung.getrennt())
        an_seite("verbindung", {"da": False})
        await asyncio.sleep(warte)
        warte = min(warte * 2, 30)


def thread_starten(ziel, *args, name: str | None = None) -> threading.Thread:
    """Startet einen Daemon-Thread, dessen Ausnahme den ganzen Prozess beendet (#122).

    Ein Thread, der an einer Ausnahme stirbt, ließe den HTTP-Server weiterlaufen, während Daten,
    Ton oder Netzprüfung stillstehen. Also kommt der Traceback samt Threadname ins Journal und
    `os._exit(1)` beendet den Dienst; systemd startet ihn nach `RestartSec` neu (`Restart=on-failure`).
    Ein regulär endender Thread (Weckwort ohne Modell, `lautstaerke_wiederherstellen` nach Erfolg)
    beendet nichts, nur eine Ausnahme tut das. Threads, die selbst alles fangen, bleiben unberührt."""
    name = name or getattr(ziel, "__name__", "thread")

    def lauf() -> None:
        try:
            ziel(*args)
        except BaseException:
            log.exception("Thread %s ausgefallen, der Dienst beendet sich", name)
            os._exit(1)

    thread = threading.Thread(target=lauf, daemon=True, name=name)
    thread.start()
    return thread


def bruecke_faden() -> None:
    global schleife
    schleife = asyncio.new_event_loop()
    schleife.run_until_complete(bruecke_schleife())


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(levelname)s %(message)s", stream=sys.stdout
    )
    if geheimnis("RUNDFUNK_GERAETE_TOKEN", TOKEN_DATEI) is None:
        log.error("RUNDFUNK_GERAETE_TOKEN fehlt (siehe docs/stimme-und-geste.md)")
        sys.exit(1)
    weckwort_starten()
    aktivierung_starten()
    # Always, also with recording switched off: old recordings have to go away (#211).
    thread_starten(hit_clips.cleanup_loop, name="hit-clips")
    gruss_laden()
    weckerton_laden()
    lautstaerke_stand.laden()
    for ziel in (
        lautstaerke_wiederherstellen,
        bruecke_faden,
        wiedergabe_schleife,
        mikro_schleife,
        daten_schleife,
        netz_schleife,
        timer_schleife,
    ):
        thread_starten(ziel)
    server = ThreadingHTTPServer(("127.0.0.1", PORT), partial(Handler, directory=SEITE))
    server.daemon_threads = True
    log.info("Kiosk-Seite aus %s auf http://localhost:%d/", SEITE, PORT)
    server.serve_forever()


if __name__ == "__main__":
    main()
