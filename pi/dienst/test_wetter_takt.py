"""Takt des Wetterabrufs in daten_schleife (#204): in den ersten fünf Minuten einer Störung jede Minute,
sonst alle zehn Minuten. Die Uhr ist gestellt, Home Assistant gibt es nicht."""

import logging
from types import SimpleNamespace

import dienst
import pytest


class Ende(Exception):
    pass


def laufen(monkeypatch, gelingt, dauer_s):
    """Lässt daten_schleife `dauer_s` gestellte Sekunden laufen; `gelingt(n)` sagt, ob der n-te
    Wetterabruf klappt (True), scheitert (False) oder die Entität nicht findet ("404"). Gibt die Zeitpunkte der Wetter- und der Terminabrufe zurück."""
    uhr = [1000.0]
    wetter, termine = [], []

    def wetter_karte(*_args):
        wetter.append(uhr[0] - 1000)
        ergebnis = gelingt(len(wetter))
        if ergebnis is False:
            raise OSError("Home Assistant ist nicht da")
        fehlt = ergebnis == "404"
        return {
            "fehlt": fehlt,
            "unbekannt": fehlt,
            "zustand": "Keine Wetterdaten" if fehlt else "sunny",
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


def test_stoerung_fuenf_minuten_lang_jede_minute_dann_alle_zehn(monkeypatch, caplog):
    caplog.set_level(logging.INFO, "dienst")
    wetter, _ = laufen(monkeypatch, lambda n: n > 8, 2200)
    assert wetter == [0, 60, 120, 180, 240, 300, 900, 1500, 2100]
    meldungen = [r.getMessage() for r in caplog.records]
    assert sum("antwortet nicht" in m for m in meldungen) == 1
    assert sum("antwortet wieder" in m for m in meldungen) == 1


def test_nach_zwei_minuten_wieder_da_dann_zehn_minuten_takt(monkeypatch):
    wetter, _ = laufen(monkeypatch, lambda n: n > 2, 800)
    assert wetter == [0, 60, 120, 720]


def test_jede_neue_stoerung_bekommt_wieder_die_schnellen_versuche(monkeypatch):
    wetter, _ = laufen(monkeypatch, lambda n: n not in (2, 4), 1400)
    assert wetter == [0, 600, 660, 1260, 1320]


def test_fehlende_entitaet_zaehlt_als_stoerung(monkeypatch, caplog):
    caplog.set_level(logging.INFO, "dienst")
    # Erst nicht erreichbar, dann antwortet Home Assistant, kennt das Wetter aber noch nicht.
    folge = [False, "404", "404", True]
    wetter, _ = laufen(monkeypatch, lambda n: folge[n - 1] if n <= 4 else True, 800)
    assert wetter == [0, 60, 120, 180, 780]
    meldungen = [r.getMessage() for r in caplog.records]
    assert sum("dafür gibt es kein Bild" in m for m in meldungen) == 1
    assert sum("Keine Wetterdaten, Bild" in m for m in meldungen) == 1
