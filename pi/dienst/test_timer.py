"""Timer am Display (#49): Stand aus der Bridge, Läuten ohne Leitung, Quittieren, Anzeige, Weckerton."""

import json
import wave

import pytest
from timer import (
    ALARM_S,
    LEISE,
    Timerstand,
    Weckerton,
    mischen,
    rest_text,
    stellen_pruefen,
)
from vertrag import RAHMEN_BYTES, RATE, Leitung


def eintrag(tid=1, name="Nudeln", rest=600, dauer=600, klingelt=False):
    return {
        "id": tid,
        "name": name,
        "rest_s": rest,
        "dauer_s": dauer,
        "klingelt": klingelt,
    }


# --- Text ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "rest, klingelt, erwartet",
    [
        (1080, False, "noch 18 min"),
        (601, False, "noch 11 min"),  # aufrunden: nie früher „fertig“ als es ist
        (121, False, "noch 3 min"),
        (120, False, "noch 2 min"),
        (61, False, "noch 2 min"),
        (60, False, "noch 60 s"),  # die letzte Minute zählt Sekunden
        (45, False, "noch 45 s"),
        (1, False, "noch 1 s"),
        (0, False, "noch 0 s"),
        (3600, False, "noch 1 h"),
        (5400, False, "noch 1 h 30 min"),
        (0, True, "fertig"),
    ],
)
def test_restzeit_in_minuten_die_letzte_minute_in_sekunden(rest, klingelt, erwartet):
    assert rest_text(rest, klingelt) == erwartet


# --- Stand --------------------------------------------------------------------------------------


def test_bridge_stand_wird_auf_die_monotone_uhr_umgerechnet():
    t = Timerstand()
    t.von_bridge([eintrag(rest=600)], jetzt=1000.0)
    assert t.anzeige(1000.0)[0]["rest_s"] == 600
    assert t.anzeige(1100.5)[0]["rest_s"] == 500  # aufgerundet
    assert t.anzeige(1100.5)[0]["text"] == "noch 9 min"


def test_ohne_bridge_laeutet_der_timer_zum_ende_selbst():
    t = Timerstand()
    t.von_bridge([eintrag(rest=30)], jetzt=0.0)
    assert t.takt(29.0) == [] and not t.ton_an()
    assert t.takt(30.0) == [1]
    assert t.ton_an()
    assert (
        t.anzeige(31.0)[0]["klingelt"] is True
        and t.anzeige(31.0)[0]["text"] == "fertig"
    )
    assert t.takt(32.0) == []  # nur einmal anfangen


def test_der_ton_endet_nach_zwei_minuten_die_karte_bleibt():
    t = Timerstand()
    t.von_bridge([eintrag(rest=1)], jetzt=0.0)
    t.takt(1.0)
    t.takt(1.0 + ALARM_S - 0.1)
    assert t.ton_an()
    t.takt(1.0 + ALARM_S)
    assert not t.ton_an()
    assert t.anzeige(500.0)[0]["klingelt"] is True


def test_neuer_stand_ersetzt_den_alten_und_laeutendes_bleibt_erhalten():
    t = Timerstand()
    t.von_bridge([eintrag(1, rest=5), eintrag(2, "Reis", rest=900)], jetzt=0.0)
    t.takt(5.0)
    t.takt(5.0 + ALARM_S)  # Ton von Timer 1 ist vorbei
    # Die Bridge schickt wieder beide (ein dritter kam dazu): Timer 1 läutet nicht von vorn.
    t.von_bridge(
        [
            eintrag(1, rest=0, klingelt=True),
            eintrag(2, "Reis", rest=700),
            eintrag(3, "Ei", rest=60),
        ],
        jetzt=200.0,
    )
    assert not t.ton_an()
    assert [e["id"] for e in t.anzeige(200.0)] == [
        1,
        3,
        2,
    ]  # läutende zuerst, dann nach Ende
    # Die Bridge führt Timer 2 nicht mehr (gelöscht per Stimme): er verschwindet.
    t.von_bridge([eintrag(1, rest=0, klingelt=True)], jetzt=201.0)
    assert [e["id"] for e in t.anzeige(201.0)] == [1]


def test_bridge_meldet_klingelt_bei_unbekanntem_timer_laeutet_sofort():
    t = Timerstand()
    t.von_bridge([eintrag(rest=0, klingelt=True)], jetzt=10.0)
    assert t.ton_an()


def test_unbrauchbare_eintraege_fallen_einzeln_weg():
    t = Timerstand()
    t.von_bridge(
        [
            eintrag(1),
            {"id": "x", "name": "a", "rest_s": 1, "dauer_s": 1},
            {"id": 3, "name": 5, "rest_s": 1, "dauer_s": 1},
            {"id": 4, "name": "a", "rest_s": -1, "dauer_s": 1},
            {"id": 5, "name": "a", "rest_s": 1, "dauer_s": 0},
            {"id": 6, "name": "a", "rest_s": True, "dauer_s": 1},
            "kein Objekt",
            eintrag(7, "  Langer   Name " + "x" * 80),
        ],
        jetzt=0.0,
    )
    assert [e["id"] for e in t.anzeige(0.0)] == [1, 7]
    assert len(t.anzeige(0.0)[1]["name"]) <= 40
    t.von_bridge("kaputt", jetzt=0.0)
    assert t.anzeige(0.0) == []


def test_nie_mehr_als_acht_timer():
    t = Timerstand()
    t.von_bridge([eintrag(i, f"t{i}") for i in range(12)], jetzt=0.0)
    assert len(t.anzeige(0.0)) == 8


# --- Quittieren ---------------------------------------------------------------------------------


def test_quittieren_nimmt_laeutende_weg_und_merkt_es_fuer_die_bridge():
    t = Timerstand()
    t.von_bridge([eintrag(1, rest=1), eintrag(2, "Reis", rest=900)], jetzt=0.0)
    t.takt(1.0)
    assert t.quittieren(False) == [1]
    assert not t.ton_an()
    assert [e["id"] for e in t.anzeige(2.0)] == [2]
    assert t.nachzuschicken() == [1]
    # Die Bridge hat die Nachricht noch nicht verarbeitet und führt Timer 1 weiter: er bleibt verborgen.
    t.von_bridge(
        [eintrag(1, rest=0, klingelt=True), eintrag(2, "Reis", rest=898)], jetzt=3.0
    )
    assert [e["id"] for e in t.anzeige(3.0)] == [2] and not t.ton_an()
    assert t.nachzuschicken() == [1]
    # Nach ihrem nächsten Stand ohne Timer 1 ist nichts mehr nachzuschicken.
    t.von_bridge([eintrag(2, "Reis", rest=890)], jetzt=10.0)
    assert t.nachzuschicken() == []


def test_flache_hand_beendet_nur_einen_laeutenden_ton():
    t = Timerstand()
    t.von_bridge([eintrag(1, rest=1)], jetzt=0.0)
    assert t.quittieren(True) == []  # läutet noch nicht
    t.takt(1.0)
    t.takt(1.0 + ALARM_S)  # Ton vorbei, Karte „fertig“
    assert t.quittieren(True) == []  # die Hand gehört dann Elektra, die Karte bleibt
    assert t.anzeige(500.0)[0]["klingelt"] is True
    assert t.quittieren(False, 1) == [1]  # Tipp auf die Karte


def test_tipp_auf_die_karte_quittiert_genau_einen():
    t = Timerstand()
    t.von_bridge([eintrag(1, rest=1), eintrag(2, "Reis", rest=1)], jetzt=0.0)
    t.takt(1.0)
    assert t.quittieren(False, 2) == [2]
    assert t.ton_an()  # Timer 1 läutet weiter
    assert t.quittieren(False, 9) == []


def test_laufender_timer_laesst_sich_nicht_quittieren():
    t = Timerstand()
    t.von_bridge([eintrag(1, rest=900)], jetzt=0.0)
    assert t.quittieren(False, 1) == []
    assert t.entfernen(1) is True and t.anzeige(0.0) == []


# --- POST /timer --------------------------------------------------------------------------------


def test_stellen_prueft_dauer_und_name():
    assert stellen_pruefen({"sekunden": 1080, "name": "Nudeln"}) == (
        {"type": "timer_stellen", "sekunden": 1080, "name": "Nudeln"},
        None,
    )
    assert stellen_pruefen({"sekunden": 60}) == (
        {"type": "timer_stellen", "sekunden": 60},
        None,
    )
    assert stellen_pruefen({"sekunden": 60, "name": "   "})[0] == {
        "type": "timer_stellen",
        "sekunden": 60,
    }
    name = stellen_pruefen({"sekunden": 60, "name": " Ein  sehr " + "x" * 80})[0][
        "name"
    ]
    assert len(name) == 40 and name.startswith("Ein sehr x")
    for falsch in (0, -1, 86401, 1.5, "60", True, None):
        assert stellen_pruefen({"sekunden": falsch})[0] is None
    assert stellen_pruefen({"sekunden": 86400})[0] is not None
    assert stellen_pruefen({"sekunden": 60, "name": 5})[0] is None
    assert stellen_pruefen({})[1]


# --- Vertrag ------------------------------------------------------------------------------------


def test_nachricht_timer_wird_zur_aktion():
    liste = [eintrag()]
    a = Leitung().nachricht(json.dumps({"type": "timer", "timer": liste}))
    assert [(x.art, x.daten) for x in a] == [("timer", {"liste": liste})]
    assert Leitung().nachricht(json.dumps({"type": "timer", "timer": []}))[0].daten == {
        "liste": []
    }
    assert Leitung().nachricht(json.dumps({"type": "timer", "timer": "x"})) == []
    assert Leitung().nachricht(json.dumps({"type": "timer"})) == []


# --- Weckerton ----------------------------------------------------------------------------------


def _wav(pfad, rate=RATE, kanaele=1, sekunden=0.2):
    with wave.open(str(pfad), "wb") as w:
        w.setnchannels(kanaele)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x10\x10" * int(rate * kanaele * sekunden))


def test_weckerton_laeuft_im_kreis_solange_der_timer_laeutet(tmp_path):
    _wav(tmp_path / "w.wav")
    w = Weckerton()
    assert w.laden(tmp_path / "w.wav") is None
    assert len(w.rahmen) == 4 and all(len(r) == RAHMEN_BYTES for r in w.rahmen)
    assert w.naechster(False) is None
    erste = [w.naechster(True) for _ in range(5)]
    assert erste[0] == erste[4]  # ein Umlauf, dann von vorn
    assert w.naechster(False) is None
    assert w.pos == 0  # nach dem Ende beginnt der Ton wieder am Anfang


def test_weckerton_falsche_datei_gibt_fehlertext(tmp_path):
    w = Weckerton()
    assert "fehlt" in w.laden(tmp_path / "nix.wav")
    _wav(tmp_path / "stereo.wav", kanaele=2)
    assert "mono" in w.laden(tmp_path / "stereo.wav")
    _wav(tmp_path / "rate.wav", rate=44100)
    assert "16000" in w.laden(tmp_path / "rate.wav")
    (tmp_path / "kaputt.wav").write_bytes(b"kein wav")
    assert "keine brauchbare" in w.laden(tmp_path / "kaputt.wav")
    assert w.naechster(True) is None  # ohne Ton nichts zu spielen


def test_mischen_legt_den_ton_leiser_unter_die_stimme_und_begrenzt():
    from array import array

    ton = array("h", [10000, -10000, 32767, 0]).tobytes()
    stimme = array("h", [1000, 1000, 32767, -5]).tobytes()
    erg = array("h")
    erg.frombytes(mischen(ton, stimme))
    assert list(erg) == [
        int(10000 * LEISE) + 1000,
        int(-10000 * LEISE) + 1000,
        32767,
        -5,
    ]
    assert mischen(ton, None) == ton


# --- „Timer aus“ ohne Weckwort (nur bei läutendem Alarm) ----------------------------------------


def test_timer_aus_nur_das_wort_allein_zaehlt():
    from weckwort import timer_aus_lesen

    for ja in ("timer aus", "aus", "aus aus", "Timer Aus"):
        assert timer_aus_lesen(ja), ja
    for nein in (
        "",
        "timer",
        "[unk] aus",
        "aus [unk]",
        "mach das licht aus",
        "weiter",
        "zurück",
        "electra",
        "timer weiter",
    ):
        assert not timer_aus_lesen(nein), nein


def test_timer_aus_hoert_nur_bei_laeutendem_ton_und_wenn_niemand_sonst_dran_ist():
    from weckwort import NACHLAUF_S, TimerAus

    t = TimerAus()
    assert not t.hoert(False, False, 0.0)
    assert t.hoert(True, False, 0.0)
    assert not t.hoert(True, True, 1.0)  # Elektra spricht
    assert not t.hoert(True, False, 1.0 + NACHLAUF_S - 0.1)  # Nachlauf
    assert t.hoert(True, False, 1.0 + NACHLAUF_S + 0.1)


def test_timer_aus_wirkt_nicht_ohne_alarm_und_nicht_doppelt():
    from weckwort import ENTPRELL_S, TimerAus

    t = TimerAus()
    assert t.wort("timer aus", False, False, 0.0) is False  # nichts läutet
    assert t.wort("timer aus", True, False, 1.0) is True
    assert t.wort("timer aus", True, False, 1.0 + ENTPRELL_S / 2) is False  # Nachhall
    assert t.wort("timer aus", True, False, 1.0 + ENTPRELL_S + 0.1) is True
    assert t.wort("weiter", True, False, 20.0) is False  # blättert hier nie


def test_zweiter_erkenner_nutzt_dasselbe_modell():
    from weckwort import TIMER_AUS_GRAMMATIK, VoskErkenner

    class Kaldi:
        def __init__(self, modell, rate, grammatik):
            self.args = (modell, rate, grammatik)

    class Vosk:
        KaldiRecognizer = Kaldi

    e = VoskErkenner(Vosk, "modell", 16000)
    z = e.weiterer(TIMER_AUS_GRAMMATIK)
    assert z.erkenner.args == ("modell", 16000, TIMER_AUS_GRAMMATIK)
    assert e.erkenner.args[2] != TIMER_AUS_GRAMMATIK


# --- Warnung beim Kürzen -----------------------------------------------------------------------


def test_zu_lange_liste_warnt_einmal_pro_befund_ohne_namen(caplog):
    s = Timerstand()
    lang = [eintrag(i, name=f"Geheim{i}") for i in range(1, 11)]
    with caplog.at_level("WARNING", logger="dienst"):
        s.von_bridge(lang, 0.0)
        s.von_bridge(lang, 1.0)  # gleicher Befund: keine zweite Zeile
    zeilen = [r.getMessage() for r in caplog.records]
    assert len(zeilen) == 1 and "2 Einträge zu viel" in zeilen[0]
    assert "Geheim" not in zeilen[0]
    assert len(s.eintraege) == 8
    with caplog.at_level("WARNING", logger="dienst"):
        s.von_bridge(lang[:9], 2.0)  # anderer Befund: neue Zeile
    assert len(caplog.records) == 2


def test_unbrauchbarer_eintrag_warnt_und_ruhe_danach_nicht(caplog):
    s = Timerstand()
    kaputt = [eintrag(1), {"id": "x", "name": "Eier"}]
    with caplog.at_level("WARNING", logger="dienst"):
        s.von_bridge(kaputt, 0.0)
        s.von_bridge([eintrag(1)], 1.0)  # in Ordnung: keine Warnung
    zeilen = [r.getMessage() for r in caplog.records]
    assert len(zeilen) == 1 and "1 unbrauchbar" in zeilen[0] and "Eier" not in zeilen[0]
    with caplog.at_level("WARNING", logger="dienst"):
        s.von_bridge(kaputt, 2.0)  # Befund kehrt zurück: wieder eine Zeile
    assert len(caplog.records) == 2
