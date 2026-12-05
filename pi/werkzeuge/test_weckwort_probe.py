"""Zähllogik der Weckwort-Probe (kuechen-display#111). Ohne Ton, Modell und Pi."""

import contextlib
import types
import wave
from array import array
from pathlib import Path

import pytest
from weckwort_probe import (
    RAHMEN,
    RAHMEN_S,
    RATE,
    SPERRE_S,
    XVF_KANAELE,
    Abbruch,
    abend_tabelle,
    ausloeser,
    kanaele_trennen,
    kanal0,
    main,
    pegel_db,
    rahmen,
    rufe_tabelle,
    treffer,
    wav_dateien,
    wav_lesen,
    wav_schreiben,
    zaehlen,
    zeit_text,
)


# --- Kanal 0 aus sechs Kanälen ---------------------------------------------------------
def test_kanal0_nimmt_jede_sechste_probe():
    roh = array("h", [10, 1, 2, 3, 4, 5, 20, 1, 2, 3, 4, 5]).tobytes()
    assert list(kanal0(roh)) == [10, 20]


def test_kanal0_laesst_angebrochenen_rahmen_weg():
    roh = array("h", [10, 1, 2, 3, 4, 5, 20, 1, 2]).tobytes() + b"\x07"
    assert list(kanal0(roh)) == [10]


def test_kanal0_anderer_kanal_und_andere_breite():
    roh = array("h", [1, 2, 3, 4]).tobytes()
    assert list(kanal0(roh, kanaele=2, kanal=1)) == [2, 4]


def test_kanaele_trennen_gibt_jedem_kanal_seine_proben():
    roh = array("h", [10, 11, 12, 13, 14, 15, 20, 21, 22, 23, 24, 25]).tobytes()
    kanaele = kanaele_trennen(roh)
    assert [list(k) for k in kanaele] == [
        [10, 20],
        [11, 21],
        [12, 22],
        [13, 23],
        [14, 24],
        [15, 25],
    ]


def test_kanaele_trennen_laesst_angebrochenen_rahmen_weg():
    roh = array("h", [1, 2, 3, 4, 5, 6, 7, 8, 9]).tobytes() + b"\x07"
    kanaele = kanaele_trennen(roh)
    assert len(kanaele) == XVF_KANAELE
    assert [list(k) for k in kanaele] == [[1], [2], [3], [4], [5], [6]]


# --- Pegel -----------------------------------------------------------------------------
def test_pegel_volle_aussteuerung_ist_null_db():
    assert pegel_db(array("h", [0, -32768, 5])) == pytest.approx(0.0)


def test_pegel_halbe_aussteuerung_sind_minus_sechs_db():
    assert pegel_db(array("h", [16384])) == pytest.approx(-6.02, abs=0.01)


def test_pegel_stille_und_leer_sind_minus_unendlich():
    assert pegel_db(array("h", [0, 0])) == float("-inf")
    assert pegel_db(array("h")) == float("-inf")


# --- Rahmen ----------------------------------------------------------------------------
def test_rahmen_fuellt_den_letzten_mit_stille():
    stuecke = list(rahmen(array("h", [1, 2, 3, 4, 5]), groesse=2))
    assert [list(s) for s in stuecke] == [[1, 2], [3, 4], [5, 0]]


def test_rahmen_veraendert_die_eingabe_nicht():
    proben = array("h", [1, 2, 3])
    list(rahmen(proben, groesse=2))
    assert list(proben) == [1, 2, 3]


def test_rahmen_ohne_proben_ergibt_nichts():
    assert list(rahmen(array("h"))) == []


# --- Treffer bei einzelnen Rufen -------------------------------------------------------
def test_treffer_zaehlt_ab_der_schwelle():
    werte = [0.9, 0.5, 0.49, 0.0]
    assert treffer(werte, 0.5) == 2
    assert treffer(werte, 0.3) == 3
    assert treffer([], 0.5) == 0


# --- Auslöser in einer langen Aufnahme -------------------------------------------------
def test_ein_ruf_ueber_mehrere_rahmen_zaehlt_einmal():
    werte = [0.0, 0.6, 0.9, 0.7, 0.0, 0.0]
    assert ausloeser(werte, 0.5, sperre=5) == [(1, 0.9)]


def test_nach_der_sperre_zaehlt_ein_neuer_ausloeser():
    werte = [0.8, 0.8, 0.0, 0.8]
    assert ausloeser(werte, 0.5, sperre=2) == [(0, 0.8), (3, 0.8)]


def test_dauerhaft_ueber_der_schwelle_zaehlt_je_sperre_einmal():
    assert len(ausloeser([0.9] * 10, 0.5, sperre=5)) == 2


def test_unter_der_schwelle_und_leer_ergibt_nichts():
    assert ausloeser([0.1, 0.49], 0.5, sperre=5) == []
    assert ausloeser([], 0.5, sperre=5) == []


def test_sperre_null_haengt_nicht():
    assert ausloeser([0.9, 0.9], 0.5, sperre=0) == [(0, 0.9), (1, 0.9)]


# --- Ausgabe ---------------------------------------------------------------------------
def test_zeit_text():
    assert zeit_text(0) == "00:00"
    assert zeit_text(252.9) == "04:12"


def test_rufe_tabelle_zeigt_treffer_von_aufnahmen_je_schwelle():
    zeilen = rufe_tabelle(
        {"herd-ruhe": [0.9, 0.45, 0.2], "tisch": [0.65]}, schwellen=(0.3, 0.5, 0.7)
    )
    assert zeilen[0].split() == ["Rufe", "0,3", "0,5", "0,7"]
    assert zeilen[1].split() == ["herd-ruhe", "2/3", "1/3", "1/3"]
    assert zeilen[2].split() == ["tisch", "1/1", "1/1", "0/1"]


def test_abend_tabelle_rechnet_auf_die_stunde_um():
    # Eine halbe Stunde Stille mit zwei Ausschlägen, weit genug auseinander.
    werte = [0.0] * round(1800 / RAHMEN_S)
    werte[100] = 0.6
    werte[5000] = 0.9
    zeilen = abend_tabelle([werte], schwellen=(0.5, 0.7))
    assert zeilen[1].split() == ["0,5", "2", "4,0"]
    assert zeilen[2].split() == ["0,7", "1", "2,0"]


def test_abend_tabelle_zaehlt_je_datei_und_summiert():
    sperre = round(SPERRE_S / RAHMEN_S)
    eins = [0.9] + [0.0] * (sperre * 2)
    zeilen = abend_tabelle([eins, eins], schwellen=(0.5,))
    assert zeilen[1].split()[1] == "2"


def test_abend_tabelle_ohne_ton_teilt_nicht_durch_null():
    assert abend_tabelle([], schwellen=(0.5,))[1].split() == ["0,5", "0", "–"]


# --- Dateien ---------------------------------------------------------------------------
def test_wav_hin_und_zurueck(tmp_path):
    proben = array("h", [0, 1000, -1000, 32767])
    wav_schreiben(tmp_path / "a.wav", proben)
    assert wav_lesen(tmp_path / "a.wav") == proben


def test_wav_lesen_lehnt_fremdes_format_ab(tmp_path):
    pfad = tmp_path / "stereo.wav"
    with wave.open(str(pfad), "wb") as datei:
        datei.setnchannels(2)
        datei.setsampwidth(2)
        datei.setframerate(RATE)
        datei.writeframes(b"\x00" * 8)
    with pytest.raises(Abbruch, match="2 Kanäle"):
        wav_lesen(pfad)


def test_wav_dateien_sortiert_und_meldet_leere_ordner(tmp_path):
    with pytest.raises(Abbruch, match="Ordner fehlt"):
        wav_dateien(tmp_path / "gibt-es-nicht")
    with pytest.raises(Abbruch, match="Keine .wav"):
        wav_dateien(tmp_path)
    for name in ("ruf-02.wav", "ruf-01.wav"):
        wav_schreiben(tmp_path / name, array("h", [0] * RAHMEN))
    assert [p.name for p in wav_dateien(tmp_path)] == ["ruf-01.wav", "ruf-02.wav"]


# --- Aufruf: Fehler enden mit einem Satz und Code 1, nicht still ------------------------
def test_zaehlen_ohne_aufnahmen_ist_ein_fehler(tmp_path, capsys):
    assert main(["zaehlen", str(tmp_path / "elektra.onnx")]) == 1
    assert "Nichts zu zählen" in capsys.readouterr().err


def test_zaehlen_mit_fehlendem_modell_ist_ein_fehler(tmp_path, capsys):
    assert (
        main(["zaehlen", str(tmp_path / "elektra.onnx"), "--abend", str(tmp_path)]) == 1
    )
    assert "Modell fehlt" in capsys.readouterr().err


def test_zaehlen_lehnt_tflite_ab(tmp_path, capsys):
    modell = tmp_path / "elektra.tflite"
    modell.write_bytes(b"")
    assert main(["zaehlen", str(modell), "--abend", str(tmp_path)]) == 1
    assert ".onnx" in capsys.readouterr().err


# --- rufe: ein Kanal oder alle sechs, ohne Mikrofon ------------------------------------
def _aufnahme_vortaeuschen(monkeypatch, sekunden=2):
    """Ersetzt arecord, Dienst, Ton und Wartezeit. Jeder Kanal hat einen eigenen, festen Wert."""
    rahmen_zahl = RATE * sekunden
    roh = array("h", [100, 200, 300, 400, 500, 600] * rahmen_zahl).tobytes()
    roh += b"\x01"  # angebrochener Rahmen am Ende
    monkeypatch.setattr(
        "weckwort_probe.subprocess.run",
        lambda *a, **k: types.SimpleNamespace(returncode=0, stdout=roh),
    )
    monkeypatch.setattr("weckwort_probe.dienst_angehalten", contextlib.nullcontext)
    monkeypatch.setattr("weckwort_probe.time.sleep", lambda s: None)
    return rahmen_zahl


def test_rufe_ohne_flag_schreibt_kanal_0_in_den_ordner(tmp_path, monkeypatch, capsys):
    rahmen_zahl = _aufnahme_vortaeuschen(monkeypatch)
    assert main(["rufe", str(tmp_path), "--anzahl", "2"]) == 0
    assert sorted(p.name for p in tmp_path.iterdir()) == ["ruf-01.wav", "ruf-02.wav"]
    proben = wav_lesen(tmp_path / "ruf-01.wav")
    assert len(proben) == rahmen_zahl
    assert set(proben) == {100}
    assert "sechs Kanälen" not in capsys.readouterr().out


def test_rufe_mit_flag_schreibt_sechs_unterordner(tmp_path, monkeypatch, capsys):
    rahmen_zahl = _aufnahme_vortaeuschen(monkeypatch)
    assert main(["rufe", str(tmp_path), "--anzahl", "2", "--alle-kanaele"]) == 0
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        f"kanal-{k}" for k in range(6)
    ]
    for kanal in range(6):
        for name in ("ruf-01.wav", "ruf-02.wav"):
            proben = wav_lesen(tmp_path / f"kanal-{kanal}" / name)
            assert len(proben) == rahmen_zahl
            assert set(proben) == {100 * (kanal + 1)}
    ausgabe = capsys.readouterr().out
    # Die gedruckte Spitze bleibt der Wert von Kanal 0 (100 von 32768).
    assert "Spitze -50,3 dB" in ausgabe
    assert "sechs Kanälen" in ausgabe


def test_rufe_mit_flag_lehnt_vorhandene_aufnahmen_ab(tmp_path, monkeypatch, capsys):
    _aufnahme_vortaeuschen(monkeypatch)
    (tmp_path / "kanal-3").mkdir()
    wav_schreiben(tmp_path / "kanal-3" / "ruf-01.wav", array("h", [0] * RAHMEN))
    assert main(["rufe", str(tmp_path), "--alle-kanaele"]) == 1
    assert "schon Rufe" in capsys.readouterr().err


# --- zaehlen --rufe: gleichnamige Ordner bleiben getrennt ------------------------------
def test_zaehlen_rufe_haelt_gleichnamige_ordner_auseinander(
    tmp_path, monkeypatch, capsys
):
    class Attrappe:
        def __init__(self, modell):
            pass

        def werte(self, proben):
            return [proben[0] / 1000]

    monkeypatch.setattr("weckwort_probe.Erkenner", Attrappe)
    ordner = []
    for eltern, wert in (("a", 900), ("b", 100)):
        kanal = tmp_path / eltern / "kanal-0"
        kanal.mkdir(parents=True)
        wav_schreiben(kanal / "ruf-01.wav", array("h", [wert] * RAHMEN))
        ordner.append(str(kanal))

    zaehlen(tmp_path / "elektra.onnx", [Path(o) for o in ordner], None, 0.5)

    ausgabe = capsys.readouterr().out
    assert f"  {ordner[0]}: 0,90" in ausgabe
    assert f"  {ordner[1]}: 0,10" in ausgabe
