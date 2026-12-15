"""Reine Teile von ablenk.py (kuechen-display#115). Ohne Vosk und Modell."""

from ablenk import blaettert, eigene_rufe


def test_ablenkwort_blaettert_nie():
    assert blaettert([("electra", 1.0), ("hey electra", 1.0)], 0.0) == set()


def test_weiter_allein_blaettert_und_zurueck_auch():
    assert blaettert([("weiter", 0.9)], 0.0) == {"vor"}
    assert blaettert([("zurück", 0.9)], 0.0) == {"zurueck"}


def test_schwelle_nimmt_unsichere_treffer_weg():
    assert blaettert([("weiter", 0.6)], 0.7) == set()
    assert blaettert([("weiter", 0.6)], 0.5) == {"vor"}


def test_weiter_im_satz_blaettert_nicht():
    assert blaettert([("hey weiter", 1.0)], 0.0) == set()


def test_eigene_rufe_sortiert_nach_namen_und_meldet_den_rest(tmp_path):
    for n in (
        "weiter-01.wav",
        "Weiter-02.wav",
        "zurueck-01.wav",
        "zurück-01.wav",
        "x.wav",
        "weiter.txt",
    ):
        (tmp_path / n).write_bytes(b"")
    rufe, rest = eigene_rufe(tmp_path)
    assert [p.name for p in rufe["vor"]] == ["Weiter-02.wav", "weiter-01.wav"]
    assert [p.name for p in rufe["zurueck"]] == ["zurueck-01.wav"]
    assert sorted(rest) == ["weiter.txt", "x.wav", "zurück-01.wav"]
