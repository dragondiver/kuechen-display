"""Der Weg durch Handler.diktat: die Gesamtzeile im Journal muss sagen, woher der Begriff kommt."""

import urllib.error

import dienst
import diktat


class _Aufnahme:
    nummer = 7
    grund, boden_db = "Ruhe", -60.0

    def __init__(self):
        self.fertig = type("E", (), {"wait": lambda self, timeout=None: True})()

    def nehmen(self):
        return b"\0\0"

    def sekunden(self, ton):
        return 2.0

    def spitze(self):
        return -20.0


class _Handler:
    def __init__(self):
        self.antwort = None

    def antworte(self, code, daten):
        self.antwort = (code, daten)


def _lauf(monkeypatch, caplog, urlopen, daten=None):
    monkeypatch.setattr(dienst, "geheimnis", lambda *a: "k")
    monkeypatch.setattr(dienst, "aufnahme", _Aufnahme())
    monkeypatch.setattr(
        dienst, "transkribieren", lambda *a, **k: "zeig mir Rezepte mit Hähnchen"
    )
    monkeypatch.setattr(diktat.urllib.request, "urlopen", urlopen)
    h = _Handler()
    with caplog.at_level("INFO", logger="dienst"):
        dienst.Handler.diktat(h, "ergebnis", {"id": 7, **(daten or {})})
    gesamt = [r.getMessage() for r in caplog.records if "gesamt" in r.getMessage()]
    return h.antwort, gesamt


def test_gesamtzeile_sagt_rueckfall_nach_zeitablauf(monkeypatch, caplog):
    def urlopen(*a, **k):
        raise TimeoutError("timed out")

    antwort, gesamt = _lauf(monkeypatch, caplog, urlopen)
    assert antwort == (200, {"text": "Hähnchen"})
    assert len(gesamt) == 1
    assert "(Rückfall)" in gesamt[0]
    assert "Modell" not in gesamt[0]


def test_gesamtzeile_sagt_rueckfall_nach_netzfehler(monkeypatch, caplog):
    def urlopen(*a, **k):
        raise urllib.error.URLError("weg")

    _, gesamt = _lauf(monkeypatch, caplog, urlopen)
    assert "(Rückfall)" in gesamt[0]


def test_ganzer_satz_geht_ungekuerzt_ohne_modell(monkeypatch, caplog):
    def urlopen(*a, **k):
        raise AssertionError("Das Suchbegriff-Modell darf nicht laufen")

    antwort, gesamt = _lauf(monkeypatch, caplog, urlopen, {"satz": "ganz"})
    assert antwort == (200, {"text": "zeig mir Rezepte mit Hähnchen"})
    assert "(ganzer Satz)" in gesamt[0]


def test_ohne_satz_ganz_wird_gekuerzt(monkeypatch, caplog):
    def urlopen(*a, **k):
        raise TimeoutError("timed out")

    antwort, _ = _lauf(monkeypatch, caplog, urlopen, {"satz": "anders"})
    assert antwort == (200, {"text": "Hähnchen"})


def test_keine_sprache_geht_nicht_an_die_spracherkennung(monkeypatch, caplog):
    """Endet die Aufnahme ohne Sprache, kommt leerer Text zurück; die Erkennung wird nicht gerufen."""
    aufrufe = []

    class Stille(_Aufnahme):
        grund = "keine Sprache"

        def sekunden(self, ton):
            return 10.0

    monkeypatch.setattr(dienst, "geheimnis", lambda *a: "k")
    monkeypatch.setattr(dienst, "aufnahme", Stille())
    monkeypatch.setattr(
        dienst, "transkribieren", lambda *a, **k: aufrufe.append(a) or "erfunden"
    )
    h = _Handler()
    with caplog.at_level("INFO", logger="dienst"):
        dienst.Handler.diktat(h, "ergebnis", {"id": 7})
    assert h.antwort == (200, {"text": ""})
    assert aufrufe == []
    zeilen = [r.getMessage() for r in caplog.records]
    assert any("keine Sprache" in z and "10.0 s" in z and "Boden" in z for z in zeilen)
