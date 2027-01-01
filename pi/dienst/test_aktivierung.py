"""Aktivierungswort „Elektra“, mit oder ohne „Hey“ (#111): die Logik ohne Hark, Hark selbst über einen Stub."""

import logging
import re
from array import array
from pathlib import Path

import aktivierung
import dienst
import pytest
from aktivierung import (
    ELEKTRA,
    HEY_ELEKTRA,
    Aktivierung,
    HarkErkenner,
    hark_laden,
    wake_words,
    zu_schwach,
)
from vertrag import RAHMEN_PROBEN, ROH_BYTES, XVF_KANAELE
from weckwort import NACHLAUF_S, Lauscher


# --- Wann ausgewertet wird ---------------------------------------------------------------
def test_ohne_belegung_hoert_die_erkennung():
    assert Aktivierung().hoert(False, 100.0)


def test_bei_belegung_hoert_sie_nicht():
    assert not Aktivierung().hoert(True, 100.0)


def test_nach_der_belegung_gilt_noch_der_nachlauf():
    a = Aktivierung()
    assert not a.hoert(True, 100.0)
    assert not a.hoert(False, 100.0 + NACHLAUF_S - 0.1)
    assert a.hoert(False, 100.0 + NACHLAUF_S + 0.1)


def test_der_nachlauf_ist_derselbe_wie_beim_weckwort():
    from weckwort import Weckwort

    assert aktivierung.NACHLAUF_S == NACHLAUF_S
    w = Weckwort()
    a = Aktivierung()
    w.gesperrt(True, 50.0)
    a.gesperrt(True, 50.0)
    assert w.nachlauf_bis == a.nachlauf_bis


# --- Was ein Treffer tut -----------------------------------------------------------------
def test_treffer_bei_hellem_display_oeffnet_ohne_wecken():
    ruf = Aktivierung().ruf(False, 10.0, dunkel=False)
    assert ruf is not None and not ruf.wecken


def test_treffer_bei_dunklem_display_weckt_und_oeffnet():
    ruf = Aktivierung().ruf(False, 10.0, dunkel=True)
    assert ruf is not None and ruf.wecken and "dunkel" in ruf.grund


def test_treffer_bei_unbekanntem_display_weckt_auch():
    ruf = Aktivierung().ruf(False, 10.0, dunkel=None)
    assert ruf is not None and ruf.wecken and "unbekannt" in ruf.grund


@pytest.mark.parametrize("dunkel", [True, False, None])
def test_treffer_waehrend_ein_gespraech_dran_ist_loest_nichts_aus(dunkel):
    a = Aktivierung()
    assert a.ruf(True, 10.0, dunkel) is None
    assert a.treffer == 0


def test_treffer_im_nachlauf_loest_nichts_aus():
    a = Aktivierung()
    a.gesperrt(True, 10.0)
    assert a.ruf(False, 10.0 + NACHLAUF_S - 0.1, False) is None
    assert a.ruf(False, 10.0 + NACHLAUF_S + 0.1, False) is not None


# --- Hark-Hülle: Reset nach Treffer, Eingabe ----------------------------------------------
class FalscherStrom:
    def __init__(self, antworten=()):
        self.antworten = list(antworten)
        self.gepusht = []
        self.zurueckgesetzt = 0

    def push(self, proben):
        self.gepusht.append(proben)
        return self.antworten.pop(0) if self.antworten else []

    def reset(self):
        self.zurueckgesetzt += 1


def treffer(wert, schwelle=1.5, phrase="Hey Elektra"):
    return {
        "combined_score": wert,
        "threshold": schwelle,
        "time": 1.0,
        "phrase": phrase,
    }


def test_ohne_treffer_kein_reset_und_kein_ergebnis():
    s = FalscherStrom()
    e = HarkErkenner(s, lambda b: b)
    assert e.ton(b"abc") is None
    assert s.zurueckgesetzt == 0 and s.gepusht == [b"abc"]


def test_nach_einem_treffer_wird_der_strom_zurueckgesetzt():
    s = FalscherStrom([[treffer(7.0)]])
    e = HarkErkenner(s, lambda b: b)
    assert e.ton(b"x")["combined_score"] == 7.0
    assert s.zurueckgesetzt == 1


def test_bei_mehreren_treffern_zaehlt_der_beste():
    s = FalscherStrom([[treffer(3.0), treffer(8.0), treffer(5.0)]])
    assert HarkErkenner(s, lambda b: b).ton(b"x")["combined_score"] == 8.0


def test_zuruecksetzen_reicht_an_hark_weiter():
    s = FalscherStrom()
    HarkErkenner(s, lambda b: b).zuruecksetzen()
    assert s.zurueckgesetzt == 1


def test_lauscher_mit_hark_hat_nach_treffer_und_nach_pause_einen_frischen_strom():
    s = FalscherStrom([[], [treffer(6.0)], []])
    gehoert = []
    l = Lauscher(HarkErkenner(s, lambda b: b), gehoert.append, name="x")
    for _ in range(3):
        l.rahmen(b"r", True)
    l.rahmen(b"r", False)  # Gespräch beginnt: nicht mehr hören
    while not l.schlange.empty():
        l.schritt()
    assert [t["combined_score"] for t in gehoert] == [6.0]
    assert s.zurueckgesetzt == 2  # einmal nach dem Treffer, einmal nach dem Aussetzen


def test_lauscher_nimmt_hark_nie_die_mikrofonschleife_blockierend():
    l = Lauscher(HarkErkenner(FalscherStrom(), lambda b: b), lambda t: None)
    for _ in range(l.schlange.maxsize + 3):
        l.rahmen(b"r", True)
    assert l.verworfen == 3


# --- Laden: Hark erst beim Start, Fehler ins Journal ---------------------------------------
class FalscheMaschine:
    def __init__(self, fehler=None):
        self.fehler = fehler
        self.aufrufe = []
        self.strom = FalscherStrom()

    def HarkEngine(self, **kw):
        self.aufrufe.append(("engine", kw))
        if self.fehler:
            raise self.fehler
        return self

    def enroll(self, wort, **kw):
        self.aufrufe.append(("enroll", wort, kw))
        return wort

    def create_stream(self, ziele, on_near_miss=None):
        self.aufrufe.append(("stream", ziele))
        self.on_near_miss = on_near_miss
        return self.strom


class FalschesNumpy:
    int16 = "i2"
    float32 = "f4"


def test_modul_importiert_ohne_hark_und_numpy():
    # Die CI hat weder hark noch numpy; dieses Modul wurde oben schon importiert.
    import sys

    assert "hark" not in sys.modules


def test_laden_nimmt_suchwort_sprache_und_stufe_aus_der_festlegung():
    m = FalscheMaschine()
    erkenner, fehler = hark_laden(lambda name: m, lambda: FalschesNumpy)
    assert fehler is None and isinstance(erkenner, HarkErkenner)
    assert ("engine", {"threads": 2}) in m.aufrufe
    assert (
        "enroll",
        "Hey Elektra",
        {"language": "de", "sensitivity": "balanced", "threshold_override": 2.25},
    ) in m.aufrufe
    assert ("stream", ["Hey Elektra"]) in m.aufrufe


def test_both_words_share_one_stream_and_each_has_its_own_settings():
    """One stream: a hit on either word resets both, so one call never counts twice."""
    m = FalscheMaschine()
    hark_laden(lambda name: m, lambda: FalschesNumpy, words=(HEY_ELEKTRA, ELEKTRA))
    assert [a for a in m.aufrufe if a[0] == "stream"] == [
        ("stream", ["Hey Elektra", "Elektra"])
    ]
    settings = {a[1]: a[2] for a in m.aufrufe if a[0] == "enroll"}
    assert settings["Elektra"]["threshold_override"] == 1.75
    assert settings["Elektra"]["s1_threshold_override"] == -1.2
    assert "s1_threshold_override" not in settings["Hey Elektra"]


@pytest.mark.parametrize(
    "value, words",
    [
        (None, ["Hey Elektra"]),
        ("aus", ["Hey Elektra"]),
        (" AN ", ["Hey Elektra", "Elektra"]),
        ("ja", ["Hey Elektra"]),
    ],
)
def test_bare_word_needs_an_explicit_an(monkeypatch, caplog, value, words):
    monkeypatch.delenv("BARE_ELEKTRA", raising=False)
    if value is not None:
        monkeypatch.setenv("BARE_ELEKTRA", value)
    assert [word for word, _ in wake_words()] == words
    assert ("geht nicht" in caplog.text) is (value == "ja")


def test_unit_and_installer_use_the_same_folder_for_the_weights():
    """Otherwise the installer loads the weights for nothing and the first start needs the network."""
    pi = Path(__file__).resolve().parent.parent
    unit = (pi / "dienst/kuechen-dienst.service").read_text()
    script = (pi / "install-kiosk.sh").read_text()
    (a,) = re.findall(r"^Environment=HARK_CACHE_DIR=(.+)$", unit, re.MULTILINE)
    (b,) = re.findall(r"^export HARK_CACHE_DIR=(.+)$", script, re.MULTILINE)
    assert a == b.replace("$HOME", "/home/florian")


def test_weak_candidate_reaches_the_journal_but_neither_resets_nor_fires(caplog):
    """Hark often reports a call twice, first weak and then strong. A reset in between loses it."""
    m = FalscheMaschine()
    erkenner, _ = hark_laden(lambda name: m, lambda: FalschesNumpy)
    erkenner.zu_float = lambda daten: daten
    m.strom.antworten = [[], [treffer(4.66, 3.0)]]
    with caplog.at_level(logging.INFO, logger="aktivierung"):
        m.on_near_miss(treffer(1.7, 3.0))
        assert erkenner.ton(b"x") is None
        assert m.strom.zurueckgesetzt == 0
        assert erkenner.ton(b"x")["combined_score"] == 4.66
    assert (
        "„Hey Elektra“: Treffer 1.70 verworfen, unter der Schwelle 3.00" in caplog.text
    )


@pytest.mark.parametrize("wert", [-0.8, 1.49])
def test_hopeless_candidate_stays_out_of_the_journal(caplog, wert):
    with caplog.at_level(logging.INFO, logger="aktivierung"):
        zu_schwach(treffer(wert, 3.0))
    assert caplog.text == ""


def test_fehlendes_paket_ist_ein_satz_kein_absturz():
    def importieren(name):
        raise ImportError("No module named 'hark'")

    erkenner, fehler = hark_laden(importieren)
    assert (
        erkenner is None and "hark-ww fehlt" in fehler and "stimme-und-geste" in fehler
    )


def test_fehlende_gewichte_oder_netz_sind_ein_satz_kein_absturz():
    m = FalscheMaschine(fehler=OSError("Name or service not known"))
    erkenner, fehler = hark_laden(lambda name: m, lambda: FalschesNumpy)
    assert erkenner is None and "braucht es Netz" in fehler and "OSError" in fehler


# --- Im Dienst: Treffer, Schalter, Kanal -------------------------------------------------
@pytest.fixture
def dienst_lage(monkeypatch):
    """Frische Zustände; `ausfuehren` und `ws` ersetzt, damit nichts ins Netz geht."""
    ausgefuehrt = []
    monkeypatch.setattr(dienst, "leitung", dienst.Leitung())
    monkeypatch.setattr(dienst, "aktivierung", Aktivierung())
    monkeypatch.setattr(dienst, "weckwort", dienst.Weckwort(start=1))
    monkeypatch.setattr(dienst, "ws", object())
    monkeypatch.setattr(
        dienst,
        "weckwort_belegt",
        lambda: dienst.leitung.zustand != "aus" or dienst.leitung.mikro_offen,
    )
    monkeypatch.setattr(
        dienst, "ausfuehren", lambda aktionen: ausgefuehrt.extend(aktionen)
    )
    return ausgefuehrt


def arten(aktionen):
    return [(a.art, a.daten) for a in aktionen]


def test_treffer_beginnt_ein_gespraech_wie_der_tipp(dienst_lage):
    dienst.weckwort.anzeige.melden(False, __import__("time").monotonic())
    dienst.aktivierung_treffer(treffer(7.0))
    assert arten(dienst_lage) == [
        ("senden", {"type": "wort", "anlass": "weckwort"}),
        ("anzeige", {"ereignis": "zustand", "wert": "zuhoeren"}),
    ]
    assert dienst.leitung.mikro_offen
    assert dienst.weckwort.wecken_zaehler == 0  # Display war hell


def test_treffer_bei_dunklem_display_weckt_und_beginnt_das_gespraech(dienst_lage):
    dienst.weckwort.anzeige.melden(True, __import__("time").monotonic())
    dienst.aktivierung_treffer(treffer(7.0))
    assert dienst.weckwort.wecken_zaehler == 1
    assert ("senden", {"type": "wort", "anlass": "weckwort"}) in arten(dienst_lage)


def test_treffer_bei_unbekanntem_display_weckt(dienst_lage):
    dienst.aktivierung_treffer(treffer(7.0))
    assert dienst.weckwort.wecken_zaehler == 1


@pytest.mark.parametrize("zustand", ["zuhoeren", "nachdenken", "sprechen"])
def test_treffer_beendet_nie_ein_laufendes_gespraech(dienst_lage, zustand):
    dienst.leitung.zustand = zustand
    dienst.aktivierung_treffer(treffer(7.0))
    assert dienst_lage == []
    assert dienst.leitung.zustand == zustand
    assert dienst.weckwort.wecken_zaehler == 0


def test_treffer_knapp_nach_einem_tipp_beendet_das_gespraech_nicht(
    dienst_lage, monkeypatch
):
    """Prüfung sagt „frei“, dann öffnet ein Tipp das Gespräch, bevor der Treffer an der Leitung ist."""
    monkeypatch.setattr(dienst, "weckwort_belegt", lambda: False)
    dienst.leitung.mikro_offen = True
    dienst.leitung.zustand = "zuhoeren"
    dienst.aktivierung_treffer(treffer(7.0))
    assert dienst_lage == []


def test_treffer_nach_dem_gespraech_im_nachlauf_loest_nichts_aus(dienst_lage):
    dienst.leitung.zustand = "sprechen"
    dienst.aktivierung_treffer(treffer(7.0))  # sperrt und setzt den Nachlauf
    dienst.leitung.zustand = "aus"
    dienst.leitung.mikro_offen = False
    dienst.aktivierung_treffer(treffer(7.0))
    assert dienst_lage == []


def test_ohne_leitung_zur_bridge_nur_der_hinweis_und_trotzdem_wecken(
    dienst_lage, monkeypatch
):
    monkeypatch.setattr(dienst, "ws", None)
    dienst.weckwort.anzeige.melden(True, __import__("time").monotonic())
    dienst.aktivierung_treffer(treffer(7.0))
    assert arten(dienst_lage) == [
        (
            "anzeige",
            {"ereignis": "hinweis", "text": "Elektra ist gerade nicht erreichbar"},
        )
    ]
    assert dienst.leitung.zustand == "aus" and not dienst.leitung.mikro_offen
    assert dienst.weckwort.wecken_zaehler == 1


@pytest.mark.parametrize("wort", ["Hey Elektra", "Elektra"])
def test_beide_woerter_oeffnen_das_gespraech_und_stehen_im_journal(
    dienst_lage, caplog, wort
):
    with caplog.at_level(logging.INFO, logger="dienst"):
        dienst.aktivierung_treffer(treffer(7.05, 3.0, wort))
    assert f"Aktivierungswort „{wort}“: Treffer 7.05, Schwelle 3.00" in caplog.text
    assert ("senden", {"type": "wort", "anlass": "weckwort"}) in arten(dienst_lage)


def test_schalter_aus_startet_nichts(monkeypatch, caplog):
    gestartet = []
    monkeypatch.setattr(dienst, "thread_starten", lambda *a, **k: gestartet.append(a))
    monkeypatch.setenv("AKTIVIERUNG", "aus")
    with caplog.at_level(logging.INFO, logger="dienst"):
        dienst.aktivierung_starten()
    assert gestartet == [] and "Aktivierungswort aus" in caplog.text


@pytest.mark.parametrize("wert", ["ja", "1", "", "an aus"])
def test_ungueltiger_schalter_ist_aus_mit_fehler(monkeypatch, caplog, wert):
    gestartet = []
    monkeypatch.setattr(dienst, "thread_starten", lambda *a, **k: gestartet.append(a))
    monkeypatch.setenv("AKTIVIERUNG", wert)
    with caplog.at_level(logging.ERROR, logger="dienst"):
        dienst.aktivierung_starten()
    assert gestartet == [] and "geht nicht" in caplog.text


@pytest.mark.parametrize("wert", [None, "an", " AN "])
def test_schalter_an_ist_der_standard_und_startet_den_faden(monkeypatch, wert):
    gestartet = []
    monkeypatch.setattr(dienst, "thread_starten", lambda *a, **k: gestartet.append(k))
    if wert is None:
        monkeypatch.delenv("AKTIVIERUNG", raising=False)
    else:
        monkeypatch.setenv("AKTIVIERUNG", wert)
    dienst.aktivierung_starten()
    assert gestartet == [{"name": "aktivierung"}]


def test_fehlt_hark_laeuft_der_faden_still_zu_ende_mit_fehler_im_journal(
    monkeypatch, caplog
):
    monkeypatch.setattr(dienst, "aktivierung_lauscher", None)
    monkeypatch.setattr(
        dienst, "hark_laden", lambda **kw: (None, "Paket hark-ww fehlt")
    )
    with caplog.at_level(logging.ERROR, logger="dienst"):
        dienst.aktivierung_faden()
    assert "Aktivierungswort nicht verfügbar: Paket hark-ww fehlt" in caplog.text
    assert dienst.aktivierung_lauscher is None


def test_mikro_schleife_gibt_hark_kanal_1_und_der_bridge_kanal_0(monkeypatch):
    roh = array("h")
    for _ in range(RAHMEN_PROBEN):
        roh.extend([100, 200, 300, 400, 500, 600][:XVF_KANAELE])
    assert len(roh.tobytes()) == ROH_BYTES

    class Prozess:
        def __init__(self):
            self.stdout = self
            self.gegeben = False

        def read(self, n):
            if self.gegeben:
                return b""
            self.gegeben = True
            return roh.tobytes()

        def wait(self):
            return 0

    gesendet, fuer_hark = [], []

    class Hark:
        bereit = True

        def rahmen(self, ton, hoeren):
            fuer_hark.append((array("h", ton)[0] if ton else None, hoeren))

    runden = iter([True, False])
    monkeypatch.setattr(dienst.subprocess, "Popen", lambda *a, **k: Prozess())
    monkeypatch.setattr(dienst.time, "sleep", lambda s: None)
    monkeypatch.setattr(dienst, "lauscher", None)
    monkeypatch.setattr(dienst, "aktivierung_lauscher", Hark())
    monkeypatch.setattr(dienst, "aktivierung", Aktivierung())
    monkeypatch.setattr(dienst, "weckwort_belegt", lambda: False)
    monkeypatch.setattr(dienst, "leitung", dienst.Leitung())
    dienst.leitung.mikro_offen = True
    monkeypatch.setattr(
        dienst, "an_bruecke", lambda ton: gesendet.append(array("h", ton)[0])
    )
    dienst.mikro_schleife(weiter=lambda: next(runden))
    assert gesendet == [100]  # Kanal 0
    assert fuer_hark == [(200, True)]  # Kanal 1


def test_import_scheitert_mit_anderer_ausnahme_als_importerror_ist_ein_satz_kein_absturz():
    def importieren(name):
        raise RuntimeError("onnxruntime: libgomp fehlt")

    erkenner, fehler = hark_laden(importieren)
    assert erkenner is None and "RuntimeError" in fehler and "onnxruntime" in fehler


def test_lauscher_setzt_auch_bei_voller_schlange_zurueck():
    s = FalscherStrom()
    l = Lauscher(HarkErkenner(s, lambda b: b), lambda t: None)
    for _ in range(l.schlange.maxsize):
        l.rahmen(b"r", True)
    l.rahmen(b"r", False)  # Schlange voll: das Reset-Zeichen passt nicht hinein
    assert l.reset_aus
    l.rahmen(
        b"r", True
    )  # noch voll: Rahmen wird verworfen, nicht an den alten Strom gehängt
    assert l.reset_aus and l.verworfen >= 1
    while not l.schlange.empty():
        l.schritt()
    l.rahmen(b"r", False)  # jetzt ist Platz
    assert not l.reset_aus
    while not l.schlange.empty():
        l.schritt()
    assert s.zurueckgesetzt == 1
    assert len(s.gepusht) == l.schlange.maxsize


def test_neuer_rahmen_nach_offenem_reset_kommt_erst_nach_dem_reset():
    s = FalscherStrom()
    l = Lauscher(HarkErkenner(s, lambda b: b), lambda t: None)
    for _ in range(l.schlange.maxsize):
        l.rahmen(b"r", True)
    l.rahmen(b"r", False)
    l.schlange.get_nowait()  # Platz für genau ein Element
    l.rahmen(b"neu", True)  # Reset nimmt den Platz, der Rahmen wird verworfen
    assert not l.reset_aus and l.schlange.full()
    assert l.verworfen >= 1


@pytest.mark.parametrize("was", ["diktat", "wiedergabe"])
def test_treffer_bei_diktat_oder_wiedergabe_tut_nichts_mit_dem_echten_belegt(
    dienst_lage, monkeypatch, was
):
    import queue

    monkeypatch.undo()  # Fixture-Ersatz von weckwort_belegt zurücknehmen
    ausgefuehrt = []
    monkeypatch.setattr(dienst, "leitung", dienst.Leitung())
    monkeypatch.setattr(dienst, "aktivierung", Aktivierung())
    monkeypatch.setattr(dienst, "weckwort", dienst.Weckwort(start=1))
    monkeypatch.setattr(dienst, "ws", object())
    monkeypatch.setattr(dienst, "ausfuehren", lambda a: ausgefuehrt.extend(a))
    if was == "diktat":
        monkeypatch.setattr(dienst, "aufnahme", type("A", (), {"aktiv": True})())
    else:
        q: queue.Queue = queue.Queue()
        q.put(b"ton")
        monkeypatch.setattr(dienst, "wiedergabe", q)
    dienst.aktivierung_treffer(treffer(7.0))
    assert ausgefuehrt == [] and dienst.weckwort.wecken_zaehler == 0
