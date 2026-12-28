"""Wischen per Kamera bei offenem Rezept (kuechen-display#2): POST /geste legt einen Befehl rezeptschritt für die
Rückweg-Erweiterung ab, wie das Weckwort; ohne Rezept blättert die Kiosk-Seite."""

import http.client
import json
import queue
import threading
import time
from http.server import ThreadingHTTPServer

import dienst
import pytest
from vertrag import Ablage
from weckwort import Weckwort

HEADER = {"X-Kuechen": "1"}


@pytest.fixture(autouse=True)
def frisch(monkeypatch):
    monkeypatch.setattr(dienst, "weckwort", Weckwort(start=1))
    monkeypatch.setattr(dienst, "ablage", Ablage())


@pytest.fixture
def server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), dienst.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_address[1]
    srv.shutdown()


@pytest.fixture
def seite():
    q = queue.Queue()
    with dienst.abonnenten_sperre:
        dienst.abonnenten.append(q)
    yield q
    with dienst.abonnenten_sperre:
        dienst.abonnenten.remove(q)


def geste(port, daten):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.request("POST", "/geste", body=json.dumps(daten), headers=HEADER)
    status = c.getresponse().status
    c.close()
    return status


def befehle():
    with dienst.ablage_sperre:
        return [b for _, b in dienst.ablage.befehle]


def rezept_offen(dunkel=None):
    jetzt = time.monotonic()
    dienst.weckwort.rezept.melden(True, jetzt)
    if dunkel is not None:
        dienst.weckwort.anzeige.melden(dunkel, jetzt)


def seiten_ereignisse(q):
    liste = []
    while not q.empty():
        liste.append(q.get_nowait())
    return liste


@pytest.mark.parametrize("richtung, schritt", [("links", "vor"), ("rechts", "zurueck")])
def test_wischen_bei_offenem_rezept_blaettert_den_schritt(
    server, seite, richtung, schritt
):
    rezept_offen(dunkel=False)
    assert geste(server, {"art": "wischen", "richtung": richtung}) == 204
    (befehl,) = befehle()
    assert befehl["name"] == "rezeptschritt"
    assert befehl["argumente"] == {"richtung": schritt}
    assert befehl["id"].startswith("lokal-")  # kennt die Bridge nicht
    assert seiten_ereignisse(seite) == []  # die Kiosk-Seite blättert nicht mit


def test_wischen_ohne_rezept_geht_an_die_kiosk_seite(server, seite):
    assert geste(server, {"art": "wischen", "richtung": "links"}) == 204
    assert befehle() == []
    assert seiten_ereignisse(seite) == [
        ("geste", {"art": "wischen", "richtung": "links"})
    ]


def test_wischen_bei_dunklem_display_blaettert_nichts(server, seite):
    rezept_offen(dunkel=True)
    assert geste(server, {"art": "wischen", "richtung": "links"}) == 204
    assert befehle() == []
    assert seiten_ereignisse(seite) == []


def test_zwei_wischer_geben_zwei_befehle_mit_eigener_nummer(server):
    rezept_offen(dunkel=False)
    geste(server, {"art": "wischen", "richtung": "links"})
    geste(server, {"art": "wischen", "richtung": "links"})
    ids = [b["id"] for b in befehle()]
    assert len(ids) == 2 and len(set(ids)) == 2


def test_stopp_geht_weiter_an_die_seite_auch_bei_offenem_rezept(server, seite):
    rezept_offen(dunkel=False)
    assert geste(server, {"art": "stopp"}) == 204
    assert befehle() == []
    assert ("geste", {"art": "stopp"}) in seiten_ereignisse(seite)


@pytest.mark.parametrize("richtung", [[1], {"a": 1}, 5])
def test_richtung_ohne_text_bekommt_400_statt_abbruch(server, seite, richtung):
    assert geste(server, {"art": "wischen", "richtung": richtung}) == 400
    assert seiten_ereignisse(seite) == []
