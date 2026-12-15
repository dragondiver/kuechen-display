"""Reine Teile von ablenk.py (kuechen-display#115). Ohne Vosk und Modell."""

from ablenk import blaettert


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
