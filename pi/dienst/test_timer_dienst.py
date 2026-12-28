"""Timer im Küchen-Dienst (#49): POST /timer, Quittieren per Tipp und Geste, /lage, Nachschicken nach dem hallo,
Ton in der Wiedergabe, ohne Leitung weiterläuten."""

import asyncio
import http.client
import json
import queue
import sys
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

import dienst
import pytest
from timer import ALARM_S, Timerstand, Weckerton, standardname
from vertrag import RAHMEN_BYTES, Leitung

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "schlafen"))
from ruhe import WeckZaehler

HEADER = {"X-Kuechen": "1"}


def eintrag(tid=1, name="Nudeln", rest=600, klingelt=False):
    return {
        "id": tid,
        "name": name,
        "rest_s": rest,
        "dauer_s": 600,
        "klingelt": klingelt,
    }


class Gesendet(list):
    """Was an die Bridge ging; `verbunden["ja"] = False` trennt die Leitung."""

    def __init__(self):
        super().__init__()
        self.verbunden = {"ja": True}


@pytest.fixture(autouse=True)
def frisch(monkeypatch):
    monkeypatch.setattr(dienst, "timer_stand", Timerstand())
    monkeypatch.setattr(dienst, "timer_anzeige_letzte", None)
    monkeypatch.setattr(dienst, "leitung", Leitung())
    gesendet = Gesendet()
    verbunden = gesendet.verbunden

    def an_bruecke(nachricht):
        if not verbunden["ja"]:
            return False
        gesendet.append(nachricht)
        return True

    monkeypatch.setattr(dienst, "an_bruecke", an_bruecke)
    monkeypatch.setattr(dienst, "bruecke_steht", lambda: verbunden["ja"])
    return gesendet


@pytest.fixture
def server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), dienst.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_address[1]
    srv.shutdown()
    srv.server_close()


@pytest.fixture
def seite():
    q: queue.Queue = queue.Queue()
    dienst.abonnenten.append(q)
    yield q
    dienst.abonnenten.remove(q)


def ereignisse(q):
    liste = []
    while not q.empty():
        liste.append(q.get_nowait())
    return liste


def anfrage(port, methode, pfad, daten=None, header=HEADER):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.request(
        methode,
        pfad,
        body=None if daten is None else json.dumps(daten),
        headers=header,
    )
    r = c.getresponse()
    roh = r.read()
    c.close()
    try:
        return r.status, json.loads(roh)
    except ValueError:
        return r.status, None


# --- Bridge -> Seite ----------------------------------------------------------------------------


def test_nachricht_der_bridge_geht_als_ereignis_an_die_seite(seite):
    dienst.nachricht_verarbeiten(json.dumps({"type": "timer", "timer": [eintrag()]}))
    ((art, daten),) = ereignisse(seite)
    assert art == "timer"
    assert [(t["name"], t["text"], t["klingelt"]) for t in daten["timer"]] == [
        ("Nudeln", "noch 10 min", False)
    ]


def test_die_seite_bekommt_nur_eine_aenderung_nicht_jeden_takt(seite):
    dienst.timer_stand.von_bridge([eintrag(rest=600)], time.monotonic())
    dienst.timer_anzeigen()
    dienst.timer_anzeigen()
    dienst.timer_anzeigen()
    assert len(ereignisse(seite)) == 1


def test_die_minute_wechselt_die_seite_zeichnet_neu(seite):
    t0 = time.monotonic()
    dienst.timer_stand.von_bridge([eintrag(rest=125)], t0)
    dienst.timer_anzeigen()
    assert ereignisse(seite)[0][1]["timer"][0]["text"] == "noch 3 min"
    dienst.timer_stand.eintraege[1].ende = time.monotonic() + 61  # kurz vor der Grenze
    dienst.timer_anzeigen()
    assert ereignisse(seite)[0][1]["timer"][0]["text"] == "noch 2 min"
    dienst.timer_stand.eintraege[1].ende = time.monotonic() + 59
    dienst.timer_anzeigen()
    assert ereignisse(seite)[0][1]["timer"][0]["text"].endswith(" s")


def test_ablauf_ohne_leitung_laeutet_und_zeigt_fertig(seite, frisch):
    frisch.verbunden["ja"] = False
    dienst.timer_stand.von_bridge([eintrag(rest=1)], time.monotonic() - 2)
    assert dienst.timer_stand.takt(time.monotonic()) == [1]
    dienst.timer_anzeigen()
    assert dienst.timer_stand.ton_an()
    assert ereignisse(seite)[-1][1]["timer"][0]["text"] == "fertig"


# --- Seite / Erweiterung -> Bridge --------------------------------------------------------------


def test_timer_stellen_geht_an_die_bridge(server, frisch):
    status, _ = anfrage(server, "POST", "/timer", {"name": "Nudeln", "sekunden": 1080})
    assert status == 200
    assert frisch == [{"type": "timer_stellen", "sekunden": 1080, "name": "Nudeln"}]


@pytest.mark.parametrize(
    "daten",
    [
        {},
        {"sekunden": 0},
        {"sekunden": 99999},
        {"sekunden": "60"},
        {"sekunden": 60, "name": 4},
    ],
)
def test_ungueltiger_timer_wird_abgelehnt(server, frisch, daten):
    status, antwort = anfrage(server, "POST", "/timer", daten)
    assert status == 400 and antwort["fehler"]
    assert frisch == []


def test_ohne_leitung_kommt_503_mit_dem_satz_fuer_die_seite(server, frisch):
    frisch.verbunden["ja"] = False
    status, antwort = anfrage(server, "POST", "/timer", {"sekunden": 60})
    assert status == 503
    assert antwort == {"fehler": "Elektra ist gerade nicht erreichbar"}


def acht_laufen():
    liste = [eintrag(tid=i, name=f"Timer {i}") for i in range(1, 9)]
    dienst.timer_stand.von_bridge(liste, time.monotonic())


def test_neunter_timer_ist_409_mit_dem_satz_fuer_die_seite(server, frisch):
    acht_laufen()
    status, antwort = anfrage(server, "POST", "/timer", {"sekunden": 60})
    assert status == 409
    assert antwort == {"fehler": "Es laufen schon 8 Timer"}
    assert frisch == []


def test_gleicher_name_bei_acht_timern_geht_durch(server, frisch):
    acht_laufen()
    status, _ = anfrage(server, "POST", "/timer", {"name": "timer 3", "sekunden": 60})
    assert status == 200
    assert frisch == [{"type": "timer_stellen", "sekunden": 60, "name": "timer 3"}]


def test_ohne_leitung_ist_503_auch_bei_vollem_stand(server, frisch):
    acht_laufen()
    frisch.verbunden["ja"] = False
    status, antwort = anfrage(server, "POST", "/timer", {"sekunden": 60})
    assert status == 503
    assert antwort == {"fehler": "Elektra ist gerade nicht erreichbar"}


def test_ohne_namen_zaehlt_der_standardname_als_gleicher_name(server, frisch):
    liste = [eintrag(tid=i, name=f"Timer {i}") for i in range(1, 8)]
    liste.append(eintrag(tid=8, name="1-Minuten-Timer"))
    dienst.timer_stand.von_bridge(liste, time.monotonic())
    status, _ = anfrage(server, "POST", "/timer", {"sekunden": 60})
    assert status == 200
    assert frisch == [{"type": "timer_stellen", "sekunden": 60}]


def test_ohne_namen_und_ohne_treffer_ist_409(server, frisch):
    acht_laufen()
    status, _ = anfrage(server, "POST", "/timer", {"sekunden": 60})
    assert status == 409
    assert frisch == []


@pytest.mark.parametrize(
    "sekunden, name",
    [
        (3600, "1-Stunden-Timer"),
        (7200, "2-Stunden-Timer"),
        (120, "2-Minuten-Timer"),
        (90, "90-Sekunden-Timer"),
    ],
)
def test_standardname_wie_in_der_bridge(sekunden, name):
    assert standardname(sekunden) == name


@pytest.mark.parametrize("pfad", ["/timer", "/timer/loeschen", "/timer/ruhe"])
def test_ohne_header_abgewiesen(server, frisch, pfad):
    status, _ = anfrage(server, "POST", pfad, {"sekunden": 60, "id": 1}, header={})
    assert status == 403
    assert frisch == []


def test_loeschen_geht_an_die_bridge_und_der_stand_kommt_von_ihr(server, frisch):
    dienst.timer_stand.von_bridge([eintrag(rest=900)], time.monotonic())
    assert anfrage(server, "POST", "/timer/loeschen", {"id": 1})[0] == 200
    assert frisch == [{"type": "timer_loeschen", "id": 1}]
    assert (
        len(dienst.timer_stand.anzeige(time.monotonic())) == 1
    )  # erst die Bridge nimmt ihn heraus
    assert anfrage(server, "POST", "/timer/loeschen", {"id": "1"})[0] == 400
    assert anfrage(server, "POST", "/timer/loeschen", {})[0] == 400


def test_loeschen_ohne_leitung_ist_503_aber_ein_laeutender_geht_lokal(server, frisch):
    frisch.verbunden["ja"] = False
    dienst.timer_stand.von_bridge(
        [eintrag(1, rest=900), eintrag(2, "Reis", rest=0, klingelt=True)],
        time.monotonic(),
    )
    assert anfrage(server, "POST", "/timer/loeschen", {"id": 1})[0] == 503
    assert anfrage(server, "POST", "/timer/loeschen", {"id": 2})[0] == 200
    assert [t["id"] for t in dienst.timer_stand.anzeige(time.monotonic())] == [1]
    assert dienst.timer_stand.nachzuschicken() == [2]


def test_tipp_auf_die_karte_quittiert_und_meldet_ruhe(server, frisch, seite):
    dienst.timer_stand.von_bridge([eintrag(rest=0, klingelt=True)], time.monotonic())
    dienst.timer_anzeigen()
    ereignisse(seite)
    assert dienst.timer_stand.ton_an()
    assert anfrage(server, "POST", "/timer/ruhe", {})[0] == 200
    assert frisch == [{"type": "timer_ruhe", "id": 1}]
    assert not dienst.timer_stand.ton_an()
    assert ereignisse(seite)[-1][1]["timer"] == []


def test_flache_hand_beendet_den_alarm_und_geht_auch_an_elektra(server, frisch):
    dienst.timer_stand.von_bridge([eintrag(rest=0, klingelt=True)], time.monotonic())
    dienst.leitung.nachricht(json.dumps({"type": "zustand", "wert": "sprechen"}))
    assert anfrage(server, "POST", "/geste", {"art": "stopp"})[0] == 204
    arten = [n["type"] for n in frisch]
    assert "timer_ruhe" in arten and "geste" in arten
    assert not dienst.timer_stand.ton_an()


def test_flache_hand_ohne_alarm_bleibt_beim_alten(server, frisch):
    assert anfrage(server, "POST", "/geste", {"art": "stopp"})[0] == 204
    assert frisch == []  # kein Gespräch, kein Timer: nichts zu tun


@pytest.mark.parametrize("t0", [0.0, 200.3, 250.9, 1000.7, 123456.789])
def test_flache_hand_nach_dem_ton_laesst_die_karte_stehen(server, frisch, t0):
    dienst.timer_stand.von_bridge([eintrag(rest=1)], t0)
    dienst.timer_stand.takt(t0 + 1)
    # Eine Sekunde Luft: Bei t0 kurz vor einer Zweierpotenz (frisch gestartete Maschine) ist
    # (t0+121)-(t0+1) wegen der Rundung knapp unter 120, der Ton wäre noch nicht vorbei.
    dienst.timer_stand.takt(t0 + 1 + ALARM_S + 1)
    anfrage(server, "POST", "/geste", {"art": "stopp"})
    assert frisch == []
    assert dienst.timer_stand.anzeige(t0)[0]["klingelt"] is True


# --- /lage und neue Seite -----------------------------------------------------------------------


def test_lage_traegt_die_timer_fuer_die_koch_ansicht(server):
    dienst.timer_stand.von_bridge([eintrag(rest=1080, name="Nudeln")], time.monotonic())
    status, lage = anfrage(server, "GET", "/lage")
    assert status == 200
    (t,) = lage["timer"]
    assert (t["name"], t["dauer_s"], t["klingelt"]) == ("Nudeln", 600, False)
    assert 1078 <= t["rest_s"] <= 1080


def test_ereignisstrom_beginnt_mit_dem_stand_der_timer(server):
    dienst.timer_stand.von_bridge([eintrag(rest=300)], time.monotonic())
    c = http.client.HTTPConnection("127.0.0.1", server, timeout=5)
    c.request("GET", "/ereignisse")
    r = c.getresponse()
    gelesen = b""
    ende = time.monotonic() + 3
    while b"event: timer" not in gelesen and time.monotonic() < ende:
        gelesen += r.fp.readline()
    c.close()
    assert b"event: timer" in gelesen


# --- hallo und Ton ------------------------------------------------------------------------------


class FakeVerbindung:
    def __init__(self):
        self.gesendet = []

    async def send(self, text):
        self.gesendet.append(json.loads(text))


def test_ruhe_ohne_leitung_geht_nach_dem_hallo_nach(frisch, monkeypatch):
    frisch.verbunden["ja"] = False
    dienst.timer_stand.von_bridge([eintrag(rest=0, klingelt=True)], time.monotonic())
    dienst.timer_ruhe_senden(dienst.timer_stand.quittieren(False))
    assert frisch == []
    frisch.verbunden["ja"] = True
    monkeypatch.setattr(dienst, "ws", None)
    asyncio.run(dienst.bruecke_beginnen(FakeVerbindung()))
    assert {"type": "timer_ruhe", "id": 1} in frisch


def test_weckerton_laeuft_in_der_wiedergabe_unter_elektras_stimme(
    monkeypatch, tmp_path
):
    import wave

    ton = tmp_path / "wecker.wav"
    with wave.open(str(ton), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\x00\x10" * 960 * 3)
    wecker = Weckerton()
    assert wecker.laden(ton) is None
    monkeypatch.setattr(dienst, "weckerton", wecker)
    t0 = time.monotonic()
    dienst.timer_stand.von_bridge([eintrag(rest=0, klingelt=True)], t0)
    assert dienst.timer_stand.ton_an()
    rahmen = wecker.naechster(dienst.timer_stand.ton_an())
    assert rahmen is not None and len(rahmen) == RAHMEN_BYTES
    dienst.timer_stand.quittieren(False)
    assert wecker.naechster(dienst.timer_stand.ton_an()) is None


# --- „Timer aus“ gesprochen -----------------------------------------------------------------------


@pytest.fixture
def aus(monkeypatch):
    from weckwort import TimerAus

    monkeypatch.setattr(dienst, "timer_aus", TimerAus())
    monkeypatch.setattr(dienst, "weckwort_belegt", lambda: False)


def test_gesprochenes_timer_aus_beendet_den_alarm_wie_der_tipp(aus, frisch, seite):
    dienst.timer_stand.von_bridge([eintrag(rest=0, klingelt=True)], time.monotonic())
    assert dienst.timer_stand.ton_an()
    dienst.timer_aus_text("timer aus")
    assert frisch == [{"type": "timer_ruhe", "id": 1}]
    assert not dienst.timer_stand.ton_an()
    assert ereignisse(seite)[-1][1]["timer"] == []


def test_ohne_laeutenden_ton_tut_timer_aus_nichts(aus, frisch):
    dienst.timer_stand.von_bridge([eintrag(rest=900)], time.monotonic())
    dienst.timer_aus_text("timer aus")
    dienst.timer_aus_text("aus")
    assert frisch == []
    assert len(dienst.timer_stand.anzeige(time.monotonic())) == 1


@pytest.mark.parametrize("t0", [0.0, 200.3, 250.9, 1000.7, 123456.789])
def test_nach_dem_ton_bleibt_die_karte_und_timer_aus_wirkt_nicht(aus, frisch, t0):
    dienst.timer_stand.von_bridge([eintrag(rest=1)], t0)
    dienst.timer_stand.takt(t0 + 1)
    # Eine Sekunde Luft: Bei t0 kurz vor einer Zweierpotenz (frisch gestartete Maschine) ist
    # (t0+121)-(t0+1) wegen der Rundung knapp unter 120, der Ton wäre noch nicht vorbei.
    dienst.timer_stand.takt(t0 + 1 + ALARM_S + 1)
    dienst.timer_aus_text("timer aus")
    assert frisch == []


def test_timer_aus_wird_nicht_gehoert_wenn_nichts_laeutet(aus, monkeypatch):
    from weckwort import Lauscher

    class Nichts:
        def ton(self, d):
            return None

        def zuruecksetzen(self):
            pass

    monkeypatch.setattr(
        dienst, "timer_aus_lauscher", Lauscher(Nichts(), lambda t: None)
    )
    assert dienst.timer_aus_hoert() is False
    dienst.timer_stand.von_bridge([eintrag(rest=0, klingelt=True)], time.monotonic())
    assert dienst.timer_aus_hoert() is True


def test_blaetterwort_waehrend_des_alarms_blaettert_nicht_und_beendet_nichts(
    aus, frisch
):
    dienst.timer_stand.von_bridge([eintrag(rest=0, klingelt=True)], time.monotonic())
    dienst.timer_aus_text("weiter")
    assert frisch == [] and dienst.timer_stand.ton_an()


# --- läutender Alarm weckt und hält das Display wach (#172) -------------------------------
def wach_gruende():
    return dienst.wach.gruende(
        dienst.leitung.zustand, time.monotonic(), dienst.timer_stand.ton_an()
    )


def test_alarm_weckt_das_dunkle_display_und_haelt_es_wach(monkeypatch):
    monkeypatch.setattr(dienst.weckwort, "wecken_zaehler", 0)
    t0 = time.monotonic()
    dienst.timer_stand.von_bridge([eintrag(rest=5)], t0)
    dienst.timer_takt(t0 + 1)  # läuft noch
    assert dienst.weckwort.wecken_zaehler == 0
    assert "timer" not in wach_gruende()
    dienst.timer_takt(t0 + 6)  # Ende: Alarm beginnt
    assert dienst.weckwort.wecken_zaehler == 1
    assert "timer" in wach_gruende()
    dienst.timer_takt(t0 + 7)  # weiterer Takt weckt nicht noch einmal
    assert dienst.weckwort.wecken_zaehler == 1


def test_alarm_ende_nimmt_den_grund_weg(monkeypatch):
    t0 = time.monotonic()
    dienst.timer_stand.von_bridge([eintrag(rest=5)], t0)
    dienst.timer_takt(t0 + 6)
    assert "timer" in wach_gruende()
    dienst.timer_stand.quittieren(False)  # Tipp, Hand oder „Timer aus“
    assert "timer" not in wach_gruende()


def test_alarm_ende_durch_frist_nimmt_den_grund_weg():
    t0 = time.monotonic()
    dienst.timer_stand.von_bridge([eintrag(rest=5)], t0)
    dienst.timer_takt(t0 + 6)
    dienst.timer_takt(t0 + 6 + ALARM_S + 1)
    assert "timer" not in wach_gruende()


def test_wach_antwort_nennt_den_timer(server, monkeypatch):
    t0 = time.monotonic()
    dienst.timer_stand.von_bridge([eintrag(rest=0)], t0 - 1)
    dienst.timer_stand.takt(t0)
    c = http.client.HTTPConnection("127.0.0.1", server, timeout=5)
    c.request("GET", "/wach")
    antwort = json.loads(c.getresponse().read())
    c.close()
    assert antwort["haelt"] is True and "timer" in antwort["gruende"]


@pytest.mark.parametrize("minuten", [1, 3, 5, 10, 15, 30])
def test_knopf_der_timer_kachel_stellt_ohne_namen(server, frisch, minuten):
    # Genau der Body, den die Seite beim Tipp auf den Knopf schickt (#174).
    status, _ = anfrage(server, "POST", "/timer", {"sekunden": minuten * 60})
    assert status == 200
    assert frisch == [{"type": "timer_stellen", "sekunden": minuten * 60}]


# --- die Bridge meldet das Ende zuerst (#204) ---------------------------------------------------
@pytest.fixture
def zaehler(monkeypatch):
    monkeypatch.setattr(dienst.weckwort, "wecken_zaehler", 0)
    return lambda: dienst.weckwort.wecken_zaehler


def von_der_bridge(*eintraege):
    dienst.nachricht_verarbeiten(
        json.dumps({"type": "timer", "timer": list(eintraege)})
    )


def test_bridge_meldet_das_ende_vor_dem_takt_weckt_einmal(zaehler, caplog):
    caplog.set_level("INFO", "dienst")
    von_der_bridge(eintrag(rest=30))
    assert zaehler() == 0
    von_der_bridge(eintrag(rest=0, klingelt=True))
    assert zaehler() == 1
    assert "Timer 1 läutet" in caplog.messages
    dienst.timer_takt(time.monotonic() + 31)  # der eigene Takt weckt nicht noch einmal
    von_der_bridge(eintrag(rest=0, klingelt=True))  # die Wiederholung auch nicht
    assert zaehler() == 1


def test_nach_dem_neustart_weckt_ein_schon_laeutender_timer(zaehler):
    von_der_bridge(eintrag(rest=0, klingelt=True))
    assert zaehler() == 1


def test_laeutet_er_hier_schon_weckt_die_bridge_nicht_noch_einmal(zaehler):
    t0 = time.monotonic()
    dienst.timer_stand.von_bridge([eintrag(rest=5)], t0)
    dienst.timer_takt(t0 + 6)
    von_der_bridge(eintrag(rest=0, klingelt=True))
    assert zaehler() == 1


def test_quittierter_timer_weckt_nicht_wieder(zaehler, frisch):
    von_der_bridge(eintrag(rest=0, klingelt=True))
    frisch.verbunden["ja"] = False
    dienst.timer_ruhe_senden(dienst.timer_stand.quittieren(False))
    von_der_bridge(eintrag(rest=0, klingelt=True))  # die Bridge führt ihn noch
    assert zaehler() == 1
    assert dienst.timer_stand.anzeige(time.monotonic()) == []


def test_zwei_timer_in_einer_nachricht_beginnen_beide_und_wecken_einmal(
    zaehler, caplog
):
    caplog.set_level("INFO", "dienst")
    von_der_bridge(
        eintrag(1, rest=0, klingelt=True), eintrag(2, "Reis", rest=0, klingelt=True)
    )
    assert [m for m in caplog.messages if "läutet" in m] == [
        "Timer 1 läutet",
        "Timer 2 läutet",
    ]
    assert zaehler() == 1


# --- Neustart des Dienstes: kommt das Wecken beim Schlafwächter an? (#204) -----------------------
def waechter_fragt(server, waechter):
    """Eine Frage des Schlafwächters an den echten GET /wach; True heißt: Display einschalten."""
    _, antwort = anfrage(server, "GET", "/wach?dunkel=1")
    return waechter.neu(antwort["start"], antwort["wecken"])


def dienst_neu_starten(monkeypatch, start):
    monkeypatch.setattr(dienst.weckwort, "start", start)
    monkeypatch.setattr(dienst.weckwort, "wecken_zaehler", 0)
    monkeypatch.setattr(dienst, "timer_stand", Timerstand())


@pytest.mark.parametrize("frage_zuerst", [False, True])
def test_nach_dem_neustart_des_dienstes_weckt_der_waechter(
    server, monkeypatch, frage_zuerst
):
    waechter = WeckZaehler()
    dienst_neu_starten(monkeypatch, 1)
    assert waechter_fragt(server, waechter) is False  # läuft schon eine Weile

    dienst_neu_starten(monkeypatch, 2)
    antworten = []
    if frage_zuerst:
        antworten.append(waechter_fragt(server, waechter))
    von_der_bridge(eintrag(rest=0, klingelt=True))
    anfrage(server, "GET", "/wach")  # ein anderer Leser (curl) nimmt nichts weg
    antworten.append(waechter_fragt(server, waechter))
    antworten.append(waechter_fragt(server, waechter))
    assert antworten.count(True) == 1


def test_ein_neu_gestarteter_waechter_weckt_nicht_nachtraeglich(server, monkeypatch):
    dienst_neu_starten(monkeypatch, 1)
    von_der_bridge(eintrag(rest=0, klingelt=True))
    waechter = WeckZaehler()
    assert waechter_fragt(server, waechter) is False
    assert waechter_fragt(server, waechter) is False
