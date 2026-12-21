"""Gruß nach „Hey Elektra“ (#111): Logik ohne pw-cat und ohne Netz."""

import http.client
import logging
import threading
import wave
from array import array
from http.server import ThreadingHTTPServer
from pathlib import Path

import dienst
import pytest
from aktivierung import Aktivierung
from gruss import NACH_RAHMEN, Gruss, rahmen_lesen
from vertrag import RAHMEN_BYTES, RAHMEN_PROBEN, ROH_BYTES, XVF_KANAELE
from vorpuffer import Vorpuffer


def wav_schreiben(
    pfad, proben=2 * RAHMEN_PROBEN + 100, kanaele=1, breite=2, rate=16000
):
    with wave.open(str(pfad), "wb") as w:
        w.setnchannels(kanaele)
        w.setsampwidth(breite)
        w.setframerate(rate)
        w.writeframes(
            b"\x01\x00" * proben * kanaele if breite == 2 else b"\x01" * proben
        )
    return pfad


# --- Datei -------------------------------------------------------------------------------
def test_wav_wird_in_rahmen_zu_60_ms_geschnitten_der_letzte_mit_stille_aufgefuellt(
    tmp_path,
):
    rahmen, fehler = rahmen_lesen(wav_schreiben(tmp_path / "g.wav"))
    assert fehler is None
    assert len(rahmen) == 3 and {len(r) for r in rahmen} == {RAHMEN_BYTES}
    assert rahmen[0][:2] == b"\x01\x00"
    assert rahmen[2][-2:] == b"\x00\x00"  # 100 Proben Ton, der Rest Stille


@pytest.mark.parametrize(
    "kwargs, teil",
    [
        ({"rate": 24000}, "24000 Hz"),
        ({"kanaele": 2}, "2 Kanal"),
        ({"breite": 1}, "8 Bit"),
        ({"proben": 0}, "leer"),
    ],
)
def test_falsches_format_ist_ein_fehlertext_und_kein_gruss(tmp_path, kwargs, teil):
    rahmen, fehler = rahmen_lesen(wav_schreiben(tmp_path / "g.wav", **kwargs))
    assert rahmen is None and teil in fehler


def test_fehlende_datei_und_keine_wav(tmp_path):
    rahmen, fehler = rahmen_lesen(tmp_path / "nichts.wav")
    assert rahmen is None and "fehlt" in fehler
    (tmp_path / "x.wav").write_bytes(b"kein RIFF")
    rahmen, fehler = rahmen_lesen(tmp_path / "x.wav")
    assert rahmen is None and "keine brauchbare WAV" in fehler


# --- Zustand -----------------------------------------------------------------------------
def gruss_mit(n):
    g = Gruss()
    g.kandidaten = [[bytes([i + 1]) * RAHMEN_BYTES for i in range(n)]]
    return g


def test_totzeit_sind_sieben_rahmen_fuer_0_4_sekunden():
    assert NACH_RAHMEN == 7  # 0,4 s / 60 ms = 6,67, aufgerundet


def test_ohne_geladenen_gruss_startet_nichts():
    g = Gruss()
    assert not g.verfuegbar() and not g.starten()
    assert g.naechster() is None and not g.stumm() and not g.laeuft()


def test_rahmen_kommen_der_reihe_nach_und_die_totzeit_beginnt_mit_dem_letzten():
    g = gruss_mit(2)
    assert g.starten() and g.laeuft()
    assert g.naechster()[0] == 1
    assert g.nach == 0
    assert g.naechster()[0] == 2
    assert g.nach == NACH_RAHMEN
    assert g.naechster() is None


def test_stumm_zaehlt_rahmen_nicht_sekunden():
    g = gruss_mit(2)
    g.starten()
    assert [g.stumm() for _ in range(5)] == [
        True
    ] * 5  # beliebig lang, solange er läuft
    g.naechster()
    g.naechster()
    erg = [g.stumm() for _ in range(NACH_RAHMEN + 3)]
    assert erg == [True] * NACH_RAHMEN + [False] * 3
    assert not g.laeuft()


def test_stoppen_verwirft_den_rest_und_haelt_nur_nach_gespieltem_die_totzeit():
    g = gruss_mit(3)
    g.starten()
    assert g.stoppen()  # noch nichts gespielt: sofort frei
    assert not g.stumm() and g.naechster() is None
    g.starten()
    g.naechster()
    assert g.stoppen()
    assert g.naechster() is None
    assert [g.stumm() for _ in range(NACH_RAHMEN + 1)] == [True] * NACH_RAHMEN + [False]


def test_stoppen_ohne_gruss_tut_nichts():
    assert not gruss_mit(2).stoppen()


# --- Im Dienst ---------------------------------------------------------------------------
@pytest.fixture
def lage(monkeypatch, tmp_path):
    ausgefuehrt = []
    g = Gruss()
    assert g.laden(wav_schreiben(tmp_path / "g.wav")) is None
    monkeypatch.setattr(dienst, "gruss", g)
    monkeypatch.setattr(dienst, "vorpuffer", Vorpuffer())
    monkeypatch.setattr(dienst, "leitung", dienst.Leitung())
    monkeypatch.setattr(dienst, "aktivierung", Aktivierung())
    monkeypatch.setattr(dienst, "weckwort", dienst.Weckwort(start=1))
    monkeypatch.setattr(dienst, "ws", object())
    monkeypatch.setattr(dienst, "ausfuehren", lambda a: ausgefuehrt.extend(a))
    return ausgefuehrt


def treffer():
    return {"combined_score": 7.0, "threshold": 1.5}


def test_treffer_spielt_den_gruss_und_oeffnet_das_gespraech(lage):
    dienst.aktivierung_treffer(treffer())
    assert dienst.gruss.laeuft() and len(dienst.gruss.offen) == 3
    assert ("senden", {"type": "wort", "anlass": "weckwort"}) in [
        (a.art, a.daten) for a in lage
    ]


def test_treffer_ohne_leitung_zur_bridge_gibt_keinen_gruss(lage, monkeypatch):
    monkeypatch.setattr(dienst, "ws", None)
    dienst.aktivierung_treffer(treffer())
    assert not dienst.gruss.laeuft()


def test_treffer_waehrend_ein_gespraech_dran_ist_gibt_keinen_gruss(lage):
    dienst.leitung.zustand = "sprechen"
    dienst.leitung.mikro_offen = True
    dienst.aktivierung_treffer(treffer())
    assert not dienst.gruss.laeuft()


def test_der_gruss_ueberlebt_zuhoeren_von_der_bridge_direkt_nach_wort(
    lage, monkeypatch
):
    monkeypatch.undo()  # `ausfuehren` echt: „verwerfen“ soll wirklich laufen
    g = Gruss()
    g.kandidaten = [[bytes(RAHMEN_BYTES)] * 3]
    monkeypatch.setattr(dienst, "gruss", g)
    monkeypatch.setattr(dienst, "leitung", dienst.Leitung())
    monkeypatch.setattr(dienst, "an_bruecke", lambda d: True)
    monkeypatch.setattr(dienst, "an_seite", lambda *a: 1)
    monkeypatch.setattr(dienst, "ws", object())
    dienst.wiedergabe.put(b"x" * RAHMEN_BYTES)
    g.starten()
    dienst.ausfuehren(dienst.leitung.tipp(True))
    dienst.ausfuehren(dienst.leitung.nachricht('{"type":"zustand","wert":"zuhoeren"}'))
    assert dienst.wiedergabe.empty()  # die Wiedergabe ist geleert
    assert len(g.offen) == 3  # der Gruß nicht


def test_verwerfen_der_wiedergabe_laesst_die_gruss_schlange_in_ruhe(lage):
    dienst.gruss.starten()
    dienst.verwerfen()
    assert len(dienst.gruss.offen) == 3


@pytest.fixture
def server(lage, monkeypatch):
    monkeypatch.setattr(dienst, "an_seite", lambda *a: 1)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), dienst.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_address[1]
    srv.shutdown()
    srv.server_close()


def post(port, pfad, body="{}"):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.request("POST", pfad, body=body, headers={"X-Kuechen": "1"})
    c.getresponse().read()
    c.close()


def test_tipp_ohne_treffer_spielt_keinen_gruss(server):
    post(server, "/tipp")
    assert not dienst.gruss.laeuft()


@pytest.mark.parametrize(
    "pfad, body",
    [("/tipp", "{}"), ("/stopp", "{}"), ("/geste", '{"art":"stopp"}')],
)
def test_tipp_und_stopp_beenden_den_gruss(server, pfad, body):
    dienst.aktivierung_treffer(treffer())
    assert dienst.gruss.laeuft()
    dienst.gruss.naechster()  # ein Rahmen ist schon draußen
    post(server, pfad, body)
    assert not dienst.gruss.offen and dienst.gruss.naechster() is None


def test_andere_gesten_beenden_den_gruss_nicht(server):
    dienst.aktivierung_treffer(treffer())
    post(server, "/geste", '{"art":"weiter"}')
    assert len(dienst.gruss.offen) == 3


def test_waehrend_des_grusses_ist_die_erkennung_belegt(lage):
    assert not dienst.weckwort_belegt()
    dienst.gruss.starten()
    assert dienst.weckwort_belegt()


# --- Wiedergabe und Mikrofon im Takt -----------------------------------------------------
def test_wiedergabe_spielt_den_gruss_vor_der_bridge_stimme(lage, monkeypatch):
    dienst.gruss.starten()
    dienst.wiedergabe.put(b"B" * RAHMEN_BYTES)
    geschrieben = []

    class Stdin:
        def write(self, rahmen):
            geschrieben.append(rahmen)
            if len(geschrieben) == 5:
                raise BrokenPipeError

        def flush(self):
            pass

        def fileno(self):
            return -1  # ungültig: der Füllstand ist nicht lesbar, die Schleife spielt weiter (#187)

    class Prozess:
        stdin = Stdin()

        def poll(self):
            return 1

    runden = iter([True, False])
    monkeypatch.setattr(dienst.subprocess, "Popen", lambda *a, **k: Prozess())
    monkeypatch.setattr(dienst.time, "sleep", lambda s: None)
    dienst.wiedergabe_schleife(weiter=lambda: next(runden))
    assert geschrieben[:3] == dienst.gruss.rahmen  # der Gruß (3 Rahmen) zuerst
    assert geschrieben[3] == b"B" * RAHMEN_BYTES
    assert geschrieben[4] == bytes(RAHMEN_BYTES)  # danach Stille


def test_pw_cat_startet_nicht_dann_bleibt_der_gruss_nicht_offen(lage, monkeypatch):
    dienst.gruss.starten()

    def kaputt(*a, **k):
        raise FileNotFoundError("pw-cat")

    runden = iter([True, False])
    monkeypatch.setattr(dienst.subprocess, "Popen", kaputt)
    dienst.wiedergabe_schleife(weiter=lambda: next(runden), warten=lambda s: None)
    assert not dienst.gruss.offen and not dienst.gruss.laeuft()
    assert not dienst.gruss.stumm()  # nichts gespielt, keine Totzeit
    assert not dienst.weckwort_belegt()


def test_pw_cat_bricht_im_lauf_ab_dann_endet_der_gruss_mit_kurzer_totzeit(
    lage, monkeypatch
):
    dienst.gruss.starten()
    geschrieben = []

    class Stdin:
        def write(self, rahmen):
            geschrieben.append(rahmen)
            raise BrokenPipeError

        def flush(self):
            pass

        def fileno(self):
            return -1  # ungültig: der Füllstand ist nicht lesbar, die Schleife spielt weiter (#187)

    class Prozess:
        stdin = Stdin()

        def poll(self):
            return 1

    runden = iter([True, False])
    monkeypatch.setattr(dienst.subprocess, "Popen", lambda *a, **k: Prozess())
    monkeypatch.setattr(dienst.time, "sleep", lambda s: None)
    dienst.wiedergabe_schleife(weiter=lambda: next(runden))
    assert len(geschrieben) == 1 and not dienst.gruss.offen
    # Ein Rahmen ging raus: die Totzeit gilt noch, dann ist das Mikrofon wieder frei.
    assert [dienst.gruss.stumm() for _ in range(NACH_RAHMEN + 1)] == [
        True
    ] * NACH_RAHMEN + [False]
    assert not dienst.weckwort_belegt()


def test_mikro_schickt_waehrend_gruss_plus_totzeit_stille_dann_echten_ton(
    lage, monkeypatch
):
    ton = array("h", [7] * RAHMEN_PROBEN * XVF_KANAELE).tobytes()
    assert len(ton) == ROH_BYTES
    frames = 3 + NACH_RAHMEN + 4
    dienst.gruss.starten()
    dienst.leitung.mikro_offen = True

    class Prozess:
        def __init__(self):
            self.stdout = self
            self.i = 0

        def read(self, n):
            if self.i >= frames:
                return b""
            if self.i < 3:
                dienst.gruss.naechster()  # die Wiedergabe schreibt einen Rahmen
            self.i += 1
            return ton

        def wait(self):
            return 0

    gesendet = []
    runden = iter([True, False])
    monkeypatch.setattr(dienst.subprocess, "Popen", lambda *a, **k: Prozess())
    monkeypatch.setattr(dienst.time, "sleep", lambda s: None)
    monkeypatch.setattr(dienst, "lauscher", None)
    monkeypatch.setattr(dienst, "aktivierung_lauscher", None)
    monkeypatch.setattr(dienst, "an_bruecke", gesendet.append)
    dienst.mikro_schleife(weiter=lambda: next(runden))
    assert len(gesendet) == frames  # der Takt bleibt: jeder Rahmen geht raus
    assert {len(r) for r in gesendet} == {RAHMEN_BYTES}
    stille = [r == bytes(RAHMEN_BYTES) for r in gesendet]
    # Rahmen 0..2: Gruß; mit dem Rahmen, in dem der letzte Gruß-Rahmen rausgeht, beginnt die Totzeit
    # (7 Rahmen, dieser eingeschlossen); danach der echte Kanal 0 (Wert 7).
    assert stille == [True] * (3 + NACH_RAHMEN - 1) + [False] * 5
    assert array("h", gesendet[-1])[0] == 7


# --- Auswahl und Start --------------------------------------------------------------------
def test_je_treffer_wird_ueber_den_zufall_ein_gruss_gewaehlt():
    g = Gruss(zufall=lambda liste: liste[-1])
    g.kandidaten = [[b"a" * RAHMEN_BYTES], [b"b" * RAHMEN_BYTES, b"c" * RAHMEN_BYTES]]
    assert g.starten()
    assert g.naechster() == b"b" * RAHMEN_BYTES and g.naechster() == b"c" * RAHMEN_BYTES
    g.zufall = lambda liste: liste[0]
    assert g.starten() and g.naechster() == b"a" * RAHMEN_BYTES


def test_der_echte_zufall_waehlt_nur_aus_den_kandidaten():
    g = Gruss()
    g.kandidaten = [[bytes([i]) * RAHMEN_BYTES] for i in range(3)]
    gewaehlt = set()
    for _ in range(60):
        g.starten()
        gewaehlt.add(g.naechster()[0])
        g.stoppen()
    assert gewaehlt == {0, 1, 2}


def ordner_mit(tmp_path, **dateien):
    for name, kwargs in dateien.items():
        wav_schreiben(tmp_path / f"{name}.wav", **kwargs)
    return tmp_path


def test_ordner_laedt_alle_gruss_dateien_und_nur_diese(tmp_path):
    ordner_mit(tmp_path, **{"gruss-hi": {}, "gruss-hey": {}, "anderes": {}})
    g = Gruss()
    namen, fehler = g.laden_ordner(tmp_path)
    assert namen == ["gruss-hey.wav", "gruss-hi.wav"] and fehler == []
    assert len(g.kandidaten) == 2


def test_kaputte_datei_wird_uebersprungen_die_anderen_bleiben(tmp_path):
    ordner_mit(
        tmp_path, **{"gruss-hi": {}, "gruss-hey": {"rate": 44100}, "gruss-hallo": {}}
    )
    g = Gruss()
    namen, fehler = g.laden_ordner(tmp_path)
    assert namen == ["gruss-hallo.wav", "gruss-hi.wav"]
    assert len(fehler) == 1 and "gruss-hey.wav" in fehler[0] and "44100" in fehler[0]


def test_keine_gueltige_datei_oder_kein_ordner_ist_ein_fehler_und_kein_gruss(tmp_path):
    ordner_mit(tmp_path, **{"gruss-hi": {"rate": 8000}})
    g = Gruss()
    namen, fehler = g.laden_ordner(tmp_path)
    assert namen == [] and not g.verfuegbar() and not g.starten()
    namen, fehler = g.laden_ordner(tmp_path / "gibtsnicht")
    assert namen == [] and len(fehler) == 1 and "keine gruss-*.wav" in fehler[0]


def test_die_gruesse_im_repo_haben_das_format_des_dienstes():
    ordner = Path(dienst.__file__).resolve().parent.parent / "ton"
    g = Gruss()
    namen, fehler = g.laden_ordner(ordner)
    assert fehler == []
    assert namen == ["gruss-hallo.wav", "gruss-hey.wav", "gruss-hi.wav"]


# --- Start: Journal -----------------------------------------------------------------------
def treffer_ohne_gruss(monkeypatch):
    monkeypatch.setattr(dienst, "leitung", dienst.Leitung())
    monkeypatch.setattr(dienst, "aktivierung", Aktivierung())
    monkeypatch.setattr(dienst, "weckwort", dienst.Weckwort(start=1))
    monkeypatch.setattr(dienst, "ws", object())
    aktionen = []
    monkeypatch.setattr(dienst, "ausfuehren", aktionen.extend)
    dienst.aktivierung_treffer(treffer())
    return aktionen


def test_ohne_dateien_eine_zeile_im_journal_beim_start_und_sonst_still(
    monkeypatch, tmp_path, caplog
):
    g = Gruss()
    monkeypatch.setattr(dienst, "gruss", g)
    monkeypatch.setattr(dienst, "GRUSS_ORDNER", tmp_path)
    with caplog.at_level(logging.INFO, logger="dienst"):
        dienst.gruss_laden()
    zeilen = [r for r in caplog.records if "Gruß" in r.getMessage()]
    assert len(zeilen) == 1 and "Kein Gruß" in zeilen[0].getMessage()
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="dienst"):
        aktionen = treffer_ohne_gruss(monkeypatch)
    assert not g.laeuft() and not g.stumm()
    assert ("senden", {"type": "wort", "anlass": "weckwort"}) in [
        (a.art, a.daten) for a in aktionen
    ]
    assert not [r for r in caplog.records if "Gruß" in r.getMessage()]


def test_eine_kaputte_von_drei_ist_eine_zeile_und_die_zwei_anderen_gelten(
    monkeypatch, tmp_path, caplog
):
    ordner_mit(
        tmp_path, **{"gruss-hi": {}, "gruss-hey": {"kanaele": 2}, "gruss-hallo": {}}
    )
    monkeypatch.setattr(dienst, "gruss", Gruss())
    monkeypatch.setattr(dienst, "GRUSS_ORDNER", tmp_path)
    with caplog.at_level(logging.INFO, logger="dienst"):
        dienst.gruss_laden()
    warnungen = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnungen) == 1 and "gruss-hey.wav" in warnungen[0].getMessage()
    assert "Gruß bereit: gruss-hallo.wav, gruss-hi.wav" in caplog.text
    assert len(dienst.gruss.kandidaten) == 2


def test_nur_falsche_formate_sind_eine_zeile_und_kein_gruss(
    monkeypatch, tmp_path, caplog
):
    ordner_mit(tmp_path, **{"gruss-hi": {"rate": 44100}, "gruss-hey": {"breite": 1}})
    monkeypatch.setattr(dienst, "gruss", Gruss())
    monkeypatch.setattr(dienst, "GRUSS_ORDNER", tmp_path)
    with caplog.at_level(logging.INFO, logger="dienst"):
        dienst.gruss_laden()
    zeilen = [r for r in caplog.records if "Gruß" in r.getMessage()]
    assert len(zeilen) == 1 and not dienst.gruss.verfuegbar()
    assert "44100 Hz" in zeilen[0].getMessage()


def test_standardordner_liegt_neben_dem_dienstordner():
    assert dienst.GRUSS_ORDNER.name == "ton"
    assert dienst.GRUSS_ORDNER.parent == Path(dienst.__file__).resolve().parent.parent


# --- Rückstand in der Pipe (#187) ---------------------------------------------------------
HOCH = 10 * 32000  # 10 s in der Pipe
TIEF = 0


class _Stdin:
    def __init__(self, geschrieben):
        self.geschrieben = geschrieben

    def write(self, rahmen):
        self.geschrieben.append(rahmen)

    def flush(self):
        pass

    def fileno(self):
        return -1


def _prozess(geschrieben, tot):
    class Prozess:
        stdin = _Stdin(geschrieben)

        def poll(self):
            return 1 if tot else None

    return Prozess()


def test_rueckstand_ueberspringt_nur_stille_und_schreibt_den_rest_unveraendert(
    lage, monkeypatch
):
    w = dienst.Weckerton()
    w.rahmen = [b"W" * RAHMEN_BYTES]
    monkeypatch.setattr(dienst, "weckerton", w)
    ton = [False]
    monkeypatch.setattr(dienst.timer_stand, "ton_an", lambda: ton[0])
    dienst.gruss.starten()
    dienst.wiedergabe.put(b"B" * RAHMEN_BYTES)
    geschrieben = []
    aufrufe = [0]

    def fuell(fd):
        aufrufe[0] += 1
        n = aufrufe[0]
        if n == 6:
            ton[0] = True  # ab dem nächsten Takt läutet der Wecker
        elif n == 7:
            ton[0] = False
        if n >= 10:
            raise OSError("Ende")
        return HOCH if n <= 7 else TIEF

    runden = iter([True, False])
    monkeypatch.setattr(dienst, "fuellstand", fuell)
    monkeypatch.setattr(
        dienst.subprocess, "Popen", lambda *a, **k: _prozess(geschrieben, False)
    )
    monkeypatch.setattr(dienst.time, "sleep", lambda s: None)
    dienst.wiedergabe_schleife(weiter=lambda: next(runden))
    stille = bytes(RAHMEN_BYTES)
    # Gruß (3), Stimme, Wecker und die Stille bei tiefem Stand; die Stille bei hohem Stand
    # (Takte 5 und 6) fehlt.
    assert geschrieben[:3] == dienst.gruss.rahmen
    assert geschrieben[3:] == [
        b"B" * RAHMEN_BYTES,
        dienst.mischen(b"W" * RAHMEN_BYTES, None),
        stille,
        stille,
    ]


def test_tiefer_stand_schreibt_alles(lage, monkeypatch):
    geschrieben = []
    aufrufe = [0]

    def fuell(fd):
        aufrufe[0] += 1
        if aufrufe[0] > 4:
            raise OSError("Ende")
        return TIEF

    runden = iter([True, False])
    monkeypatch.setattr(dienst, "fuellstand", fuell)
    monkeypatch.setattr(
        dienst.subprocess, "Popen", lambda *a, **k: _prozess(geschrieben, False)
    )
    monkeypatch.setattr(dienst.time, "sleep", lambda s: None)
    dienst.wiedergabe_schleife(weiter=lambda: next(runden))
    assert geschrieben == [bytes(RAHMEN_BYTES)] * 4


def test_toter_pw_cat_wird_auch_beim_ueberspringen_von_stille_bemerkt(
    lage, monkeypatch, caplog
):
    dienst.gruss.starten()
    dienst.gruss.naechster()
    dienst.gruss.naechster()
    dienst.gruss.naechster()  # Gruß abgespielt, danach nur Stille
    geschrieben = []
    aufrufe = [0]

    def fuell(fd):
        aufrufe[0] += 1
        if aufrufe[0] > 3:
            raise RuntimeError("Schleife hat den toten Prozess nicht bemerkt")
        return HOCH

    runden = iter([True, False])
    monkeypatch.setattr(dienst, "fuellstand", fuell)
    monkeypatch.setattr(
        dienst.subprocess, "Popen", lambda *a, **k: _prozess(geschrieben, True)
    )
    monkeypatch.setattr(dienst.time, "sleep", lambda s: None)
    with caplog.at_level(logging.WARNING):
        dienst.wiedergabe_schleife(weiter=lambda: next(runden))
    assert geschrieben == []
    assert aufrufe[0] == 1
    assert "pw-cat beendet" in caplog.text
