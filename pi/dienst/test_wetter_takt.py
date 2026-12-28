"""Takt des Wetterabrufs in daten_schleife (#204): nach einem Fehlschlag einmal nach einer Minute,
sonst alle zehn Minuten. Die Uhr ist gestellt, Home Assistant gibt es nicht."""

import logging
from types import SimpleNamespace

import dienst
import pytest


class Ende(Exception):
    pass


def laufen(monkeypatch, gelingt, dauer_s):
    """Lässt daten_schleife `dauer_s` gestellte Sekunden laufen; `gelingt(n)` sagt, ob der n-te
    Wetterabruf klappt. Gibt die Zeitpunkte der Wetter- und der Terminabrufe zurück."""
    uhr = [1000.0]
    wetter, termine = [], []

    def wetter_karte(*_args):
        wetter.append(uhr[0] - 1000)
        if not gelingt(len(wetter)):
            raise OSError("Home Assistant ist nicht da")
        return {
            "unbekannt": False,
            "zustand": "sunny",
            "temperatur": "20°",
            "bild": "sonne",
            "stand": len(wetter),
        }

    def zyklus(*_args):
        termine.append(uhr[0] - 1000)

    def warten(timeout):
        uhr[0] += timeout
        if uhr[0] - 1000 > dauer_s:
            raise Ende

    monkeypatch.setattr(dienst, "time", SimpleNamespace(monotonic=lambda: uhr[0]))
    monkeypatch.setattr(dienst, "geheimnis", lambda *_: "token")
    monkeypatch.setattr(dienst, "HomeAssistant", lambda *_: None)
    monkeypatch.setattr(dienst, "ha_verbindung", None)
    monkeypatch.setattr(dienst, "wetter_karte", wetter_karte)
    monkeypatch.setattr(dienst, "sperre", SimpleNamespace(aktiv=False, zyklus=zyklus))
    monkeypatch.setattr(
        dienst, "termine_wecker", SimpleNamespace(wait=warten, clear=lambda: None)
    )
    monkeypatch.setattr(dienst, "letzte_daten", {})
    with pytest.raises(Ende):
        dienst.daten_schleife()
    return wetter, termine


def test_ohne_fehler_alle_zehn_minuten(monkeypatch):
    wetter, termine = laufen(monkeypatch, lambda n: True, 1500)
    assert wetter == [0, 600, 1200]
    assert termine == list(range(0, 1501, 120))


def test_nach_einem_fehlschlag_nach_einer_minute_dann_wieder_zehn(monkeypatch):
    wetter, _ = laufen(monkeypatch, lambda n: n > 1, 1300)
    assert wetter == [0, 60, 660, 1260]


def test_bleibt_es_gestoert_folgt_auf_den_zweiten_versuch_der_zehn_minuten_takt(
    monkeypatch, caplog
):
    caplog.set_level(logging.INFO, "dienst")
    wetter, _ = laufen(monkeypatch, lambda n: n > 3, 2000)
    assert wetter == [0, 60, 660, 1260, 1860]
    meldungen = [r.getMessage() for r in caplog.records]
    assert sum("antwortet nicht" in m for m in meldungen) == 1
    assert meldungen.count("Wetter: Home Assistant antwortet wieder") == 1


def test_jede_neue_stoerung_bekommt_wieder_die_eine_minute(monkeypatch):
    wetter, _ = laufen(monkeypatch, lambda n: n not in (2, 4), 1400)
    assert wetter == [0, 600, 660, 1260, 1320]
