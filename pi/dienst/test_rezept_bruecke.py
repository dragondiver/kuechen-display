"""Das offene Rezept geht zur Bridge (rundfunk#246): Änderungen und nach dem hallo der Stand."""

import asyncio
import http.client
import json
import threading
import time
from http.server import ThreadingHTTPServer

import dienst
import pytest
from weckwort import Rezept

HEADER = {"X-Kuechen": "1"}


@pytest.fixture(autouse=True)
def frisch(monkeypatch):
    monkeypatch.setattr(dienst, "rezept_letzte", None)
    # Eigener Stand pro Test: weckwort.rezept ist sonst Prozess-global und bliebe über Tests hinweg gesetzt.
    monkeypatch.setattr(dienst.weckwort, "rezept", Rezept())
    gesendet = []
    monkeypatch.setattr(dienst, "an_bruecke", lambda n: gesendet.append(n) or True)
    return gesendet


@pytest.fixture
def server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), dienst.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_address[1]
    srv.shutdown()
    srv.server_close()


def melde(port, daten):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.request("POST", "/rezept", body=json.dumps(daten), headers=HEADER)
    r = c.getresponse()
    r.read()
    c.close()
    return r.status


def test_meldung_geht_als_rezept_nachricht_an_die_bruecke(server, frisch):
    daten = {"offen": True, "id": "42", "portionen": 6, "stand": "Schritt 3 von 6"}
    assert melde(server, daten) == 204
    assert frisch == [
        {"type": "rezept", "id": "42", "portionen": 6, "stand": "Schritt 3 von 6"}
    ]


def test_gleiche_meldung_alle_zwei_sekunden_geht_nur_einmal_zur_bruecke(server, frisch):
    daten = {"offen": True, "id": "42", "portionen": 6, "stand": "Übersicht"}
    for _ in range(3):
        assert melde(server, daten) == 204
    assert len(frisch) == 1
    assert melde(server, {**daten, "stand": "Schritt 1 von 6"}) == 204
    assert len(frisch) == 2 and frisch[1]["stand"] == "Schritt 1 von 6"


def test_rezept_zu_geht_als_id_null_an_die_bruecke(server, frisch):
    melde(server, {"offen": True, "id": "42"})
    assert melde(server, {"offen": False}) == 204
    assert frisch[-1] == {
        "type": "rezept",
        "id": None,
        "portionen": None,
        "stand": None,
    }


def test_alte_meldung_nur_mit_offen_bleibt_gueltig(server, frisch):
    """Eine Erweiterung ohne id (alter Stand) meldet weiter, die Bridge erfährt „kein Rezept“."""
    assert melde(server, {"offen": True}) == 204
    assert frisch == [{"type": "rezept", "id": None, "portionen": None, "stand": None}]


def test_meldung_ohne_offen_wird_weiter_abgelehnt_und_nicht_weitergegeben(
    server, frisch
):
    assert melde(server, {"id": "42"}) == 400
    assert frisch == []


class FakeVerbindung:
    def __init__(self):
        self.gesendet = []

    async def send(self, text):
        self.gesendet.append(json.loads(text))


def test_nach_dem_hallo_geht_der_stand_des_offenen_rezepts_nach(frisch, monkeypatch):
    dienst.weckwort.rezept.melden(True, time.monotonic())
    dienst.rezept_weiterleiten(
        {"type": "rezept", "id": "42", "portionen": 4, "stand": None}
    )
    frisch.clear()
    monkeypatch.setattr(dienst, "ws", None)
    v = FakeVerbindung()
    asyncio.run(dienst.bruecke_beginnen(v))
    assert v.gesendet[0]["type"] == "hallo"
    assert frisch == [{"type": "rezept", "id": "42", "portionen": 4, "stand": None}]


def test_nach_dem_hallo_ohne_offenes_rezept_geht_nichts_nach(frisch, monkeypatch):
    monkeypatch.setattr(dienst, "ws", None)
    asyncio.run(dienst.bruecke_beginnen(FakeVerbindung()))
    assert frisch == []
    dienst.rezept_weiterleiten(
        {"type": "rezept", "id": None, "portionen": None, "stand": None}
    )
    frisch.clear()
    asyncio.run(dienst.bruecke_beginnen(FakeVerbindung()))
    assert frisch == []


def test_nach_dem_hallo_geht_ein_verstummtes_rezept_nicht_mehr_nach(
    frisch, monkeypatch
):
    """Die Seite hat ohne pagehide aufgehört zu melden (Absturz): Frist wie beim Weckwort."""
    dienst.weckwort.rezept.melden(True, time.monotonic() - 60)
    dienst.rezept_weiterleiten(
        {"type": "rezept", "id": "42", "portionen": 4, "stand": None}
    )
    frisch.clear()
    monkeypatch.setattr(dienst, "ws", None)
    asyncio.run(dienst.bruecke_beginnen(FakeVerbindung()))
    assert frisch == []
