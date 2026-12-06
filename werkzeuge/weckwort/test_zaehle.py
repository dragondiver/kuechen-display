"""Reine Teile von zaehle.py (kuechen-display#111). Ohne Docker, Hark, Vosk und Modell."""

import types
import wave
from array import array

import pytest
import zaehle
from zaehle import angehoben, aufnahmen_ordner, lies, zeilen_finden


def wav(pfad, proben, kanaele=1, rate=16000, breite=2):
    pfad.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(pfad), "wb") as w:
        w.setnchannels(kanaele)
        w.setsampwidth(breite)
        w.setframerate(rate)
        w.writeframes(array("h", proben).tobytes())


# --- Aufnahmen-Ordner ------------------------------------------------------------------
def test_aufnahmen_ordner_nimmt_zuerst_die_option(monkeypatch, tmp_path):
    monkeypatch.setenv("WECKWORT_AUFNAHMEN", str(tmp_path / "env"))
    assert aufnahmen_ordner(str(tmp_path / "arg")) == (tmp_path / "arg").resolve()


def test_aufnahmen_ordner_nimmt_dann_die_umgebungsvariable(monkeypatch, tmp_path):
    monkeypatch.setenv("WECKWORT_AUFNAHMEN", str(tmp_path / "env"))
    assert aufnahmen_ordner() == (tmp_path / "env").resolve()


def test_aufnahmen_ordner_standard_ist_weckwort_probe_im_home(monkeypatch, tmp_path):
    monkeypatch.delenv("WECKWORT_AUFNAHMEN", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    assert aufnahmen_ordner() == (tmp_path / "weckwort-probe").resolve()


# --- Ordner und Kanäle finden ----------------------------------------------------------
def test_einfacher_ordner_ist_eine_zeile(tmp_path):
    wav(tmp_path / "studio-nah" / "ruf-01.wav", [0, 1])
    assert zeilen_finden(["studio-nah"], tmp_path) == ["studio-nah"]


def test_kanalordner_geben_eine_zeile_je_kanal_sortiert(tmp_path):
    for n in (5, 0, 3):
        wav(tmp_path / "fern-6k" / f"kanal-{n}" / "ruf-01.wav", [0, 1])
    assert zeilen_finden(["fern-6k"], tmp_path) == [
        "fern-6k/kanal-0",
        "fern-6k/kanal-3",
        "fern-6k/kanal-5",
    ]


def test_schraegstrich_am_ende_und_mehrere_ordner(tmp_path):
    wav(tmp_path / "a" / "ruf-01.wav", [0, 1])
    wav(tmp_path / "b" / "kanal-1" / "ruf-01.wav", [0, 1])
    assert zeilen_finden(["a/", "b"], tmp_path) == ["a", "b/kanal-1"]


def test_ordner_ohne_wav_ist_ein_fehler(tmp_path):
    (tmp_path / "leer").mkdir()
    with pytest.raises(SystemExit) as fehler:
        zeilen_finden(["leer"], tmp_path)
    assert "Keine .wav" in str(fehler.value)


def test_kanalordner_ohne_wav_ist_ein_fehler(tmp_path):
    (tmp_path / "fern-6k" / "kanal-0").mkdir(parents=True)
    with pytest.raises(SystemExit):
        zeilen_finden(["fern-6k"], tmp_path)


def test_kanalordner_nur_mit_einer_ziffer(tmp_path):
    wav(tmp_path / "x" / "ruf-01.wav", [0, 1])
    wav(tmp_path / "x" / "kanal-alt" / "ruf-01.wav", [0, 1])
    assert zeilen_finden(["x"], tmp_path) == ["x"]


def test_absoluter_pfad_unter_dem_aufnahmen_ordner_geht(tmp_path):
    wav(tmp_path / "a" / "kanal-1" / "ruf-01.wav", [0, 1])
    assert zeilen_finden([str(tmp_path / "a")], tmp_path) == ["a/kanal-1"]


def test_absoluter_pfad_ausserhalb_ist_eine_klare_meldung(tmp_path):
    basis = tmp_path / "aufnahmen"
    basis.mkdir()
    wav(tmp_path / "anderswo" / "ruf-01.wav", [0, 1])
    with pytest.raises(SystemExit) as fehler:
        zeilen_finden([str(tmp_path / "anderswo")], basis)
    assert "nicht unter dem Aufnahmen-Ordner" in str(fehler.value)


# --- Docker-Aufruf ---------------------------------------------------------------------
def test_hark_ruft_docker_ohne_netz_und_mit_nur_lesbaren_mounts(monkeypatch, tmp_path):
    aufrufe = []

    def falsch(argv, **kwargs):
        aufrufe.append(argv)
        antwort = (
            '[{"ordner": "a", "wort": "Hey Elektra", "n": 1, "einzeln": 1, "strom": 1}]'
        )
        return types.SimpleNamespace(stdout="JSON" + antwort, stderr="")

    monkeypatch.setattr(zaehle.subprocess, "run", falsch)
    erg = zaehle.hark(tmp_path, ["a"], "Hey Elektra", "balanced", "v5")
    argv = aufrufe[0]
    assert argv[argv.index("--network") + 1] == "none"
    assert f"{tmp_path}:/aufnahmen:ro" in argv
    assert f"{zaehle.SKRIPT}:/skript:ro" in argv
    assert "hark:v0.5.0" in argv
    assert erg[("a", "Hey Elektra")]["einzeln"] == 1


# --- WAV-Prüfung -----------------------------------------------------------------------
def test_lies_gibt_die_proben_zurueck(tmp_path):
    wav(tmp_path / "a.wav", [0, 5, -7, 32767])
    assert list(lies(tmp_path / "a.wav")) == [0, 5, -7, 32767]


@pytest.mark.parametrize(
    "kwargs",
    [{"kanaele": 2}, {"rate": 48000}, {"breite": 1}],
    ids=["stereo", "48-kHz", "8-Bit"],
)
def test_lies_lehnt_fremdes_format_ab(tmp_path, kwargs):
    pfad = tmp_path / "x.wav"
    with wave.open(str(pfad), "wb") as w:
        w.setnchannels(kwargs.get("kanaele", 1))
        w.setsampwidth(kwargs.get("breite", 2))
        w.setframerate(kwargs.get("rate", 16000))
        w.writeframes(bytes(8))
    with pytest.raises(SystemExit) as fehler:
        lies(pfad)
    assert "x.wav" in str(fehler.value)


# --- Verstärkung auf -6 dB -------------------------------------------------------------
def test_angehoben_bringt_die_spitze_auf_minus_6_db():
    ziel = 32768 * 10 ** (-6 / 20)
    p = angehoben(array("h", [100, -200, 50]))
    assert max(abs(x) for x in p) == pytest.approx(ziel, abs=1)


def test_angehoben_senkt_zu_laute_aufnahmen():
    p = angehoben(array("h", [32767, -32768, 0]))
    assert max(abs(x) for x in p) < 32767
    assert p[2] == 0


def test_angehoben_behaelt_vorzeichen_und_verhaeltnis():
    p = angehoben(array("h", [1000, -500]))
    assert p[0] > 0 > p[1]
    assert p[0] == pytest.approx(-2 * p[1], abs=2)


def test_angehoben_stille_bleibt_stille():
    assert list(angehoben(array("h", [0, 0, 0]))) == [0, 0, 0]
