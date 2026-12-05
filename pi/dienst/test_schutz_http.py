"""Header-Pflicht (X-Kuechen) für /geste, /hinweis, /hand, /messung und /weg (#114) und für GET /lage (#120)."""

import http.client
import json
import threading
import time
from http.server import ThreadingHTTPServer

import dienst
import pytest

HEADER = {"X-Kuechen": "1"}
PFADE = ["/geste", "/hinweis", "/hand", "/messung", "/weg"]


@pytest.fixture
def server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), dienst.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_address[1]
    srv.shutdown()
    srv.server_close()


def post(port, pfad, header=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.request("POST", pfad, body="{}", headers=header or {})
    r = c.getresponse()
    r.read()
    c.close()
    return r.status


@pytest.mark.parametrize("pfad", PFADE)
def test_ohne_header_403(server, pfad):
    assert post(server, pfad) == 403


@pytest.mark.parametrize("pfad", PFADE)
def test_mit_header_wie_bisher(server, pfad):
    assert post(server, pfad, HEADER) == 204


def test_ohne_header_kein_seiteneffekt(server, monkeypatch):
    gesendet = []
    monkeypatch.setattr(dienst, "an_seite", lambda *a: gesendet.append(a))
    assert post(server, "/hinweis") == 403
    assert post(server, "/hinweis", HEADER) == 204
    assert len(gesendet) == 1


def get(port, pfad, header=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.request("GET", pfad, headers=header or {})
    r = c.getresponse()
    roh = r.read()
    c.close()
    return r.status, roh


def test_lage_ohne_header_403_ohne_nebenwirkung(server):
    jetzt = time.monotonic()
    befehl = {"name": "rezeptschritt", "id": "lokal-1"}
    with dienst.ablage_sperre:
        dienst.ablage.app_zuletzt = None
        dienst.ablage.ablegen(befehl, jetzt)
    try:
        status, _ = get(server, "/lage")
        assert status == 403
        # Der Befehl liegt noch da, und keine App gilt als vorn.
        assert [b for _, b in dienst.ablage.befehle] == [befehl]
        assert dienst.ablage.app_zuletzt is None
        # Mit Header kommt er wie bisher heraus.
        status, roh = get(server, "/lage", HEADER)
        assert status == 200
        assert json.loads(roh)["befehl"] == befehl
        assert dienst.ablage.app_zuletzt is not None
    finally:
        with dienst.ablage_sperre:
            dienst.ablage.befehle.clear()
            dienst.ablage.app_zuletzt = None


# --- Host- und Herkunftsprüfung (#131) ---


def roh_get(port, pfad, header, host=None):
    """GET mit frei wählbarem Host (http.client setzt sonst 127.0.0.1:port); liest nur den Anfang."""
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.putrequest("GET", pfad, skip_host=True)
    if host is not None:
        c.putheader("Host", host)
    for k, v in header.items():
        c.putheader(k, v)
    c.endheaders()
    r = c.getresponse()
    kopf = r.status
    c.close()
    return kopf


@pytest.fixture
def spur(monkeypatch):
    """Zählt die Nebenwirkungen von /ereignisse."""
    aufrufe = []
    monkeypatch.setattr(
        dienst.ablage, "kiosk_vorn", lambda t: aufrufe.append("vorn") or []
    )
    monkeypatch.setattr(
        dienst.weckwort.rezept, "zuruecksetzen", lambda: aufrufe.append("rezept")
    )
    return aufrufe


@pytest.mark.parametrize(
    "header",
    [
        {"Sec-Fetch-Site": "cross-site"},
        {"Sec-Fetch-Site": "same-site"},
        {"Origin": "https://evil.example"},
        {"Origin": "http://localhost:1"},
        {"Sec-Fetch-Site": "cross-site", "Origin": "https://evil.example"},
    ],
)
def test_ereignisse_fremde_herkunft_403_ohne_nebenwirkung(server, spur, header):
    assert roh_get(server, "/ereignisse", header, f"localhost:{server}") == 403
    assert spur == []


@pytest.mark.parametrize(
    "host", ["evil.example", "evil.example:{p}", "localhost", "localhost:1", None]
)
def test_fremder_host_403_auf_jeder_route(server, spur, host):
    host = host.format(p=server) if host else host
    for pfad in ["/ereignisse", "/", "/lage", "/wach"]:
        assert roh_get(server, pfad, {"X-Kuechen": "1"}, host) == 403
    assert spur == []


def post_mit_host(port, pfad, host):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.putrequest("POST", pfad, skip_host=True)
    c.putheader("Host", host)
    c.putheader("X-Kuechen", "1")
    c.putheader("Content-Length", "2")
    c.endheaders(b"{}")
    r = c.getresponse()
    r.read()
    c.close()
    return r.status


def test_fremder_host_403_auch_bei_post(server):
    assert post_mit_host(server, "/hinweis", "evil.example") == 403
    assert post_mit_host(server, "/hinweis", f"localhost:{server}") == 204


@pytest.mark.parametrize(
    "header",
    [
        {},  # curl
        {"Sec-Fetch-Site": "same-origin"},  # EventSource der Kiosk-Seite
        {"Sec-Fetch-Site": "same-origin", "Origin": "http://localhost:{p}"},
        {"Sec-Fetch-Site": "none"},
    ],
)
@pytest.mark.parametrize("host", ["localhost:{p}", "127.0.0.1:{p}"])
def test_ereignisse_erlaubte_aufrufer_kommen_durch(server, spur, header, host):
    header = {k: v.format(p=server) for k, v in header.items()}
    assert roh_get(server, "/ereignisse", header, host.format(p=server)) == 200
    assert "vorn" in spur and "rezept" in spur
