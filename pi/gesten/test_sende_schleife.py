"""sende_schleife (#131): Ein Dienst, der Unsinn antwortet, darf den Sende-Thread nicht beenden."""

import http.client
import threading
import urllib.request

import gesten
import pytest


@pytest.mark.parametrize(
    "fehler",
    [
        http.client.BadStatusLine("garbage"),
        http.client.RemoteDisconnected("zu"),
        ConnectionResetError("reset"),
    ],
)
def test_sende_schleife_ueberlebt_fehler_des_dienstes(monkeypatch, fehler):
    angekommen = threading.Event()
    aufrufe = []

    class Antwort:
        def close(self):
            pass

    def urlopen(anfrage, timeout):
        aufrufe.append(anfrage.full_url)
        if len(aufrufe) == 1:
            raise fehler
        angekommen.set()
        return Antwort()

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(gesten, "ausgang", gesten.queue.Queue())
    gesten.ausgang.put(("geste", {"art": "stopp"}))
    gesten.ausgang.put(("geste", {"art": "stopp"}))
    thread = threading.Thread(target=gesten.sende_schleife, daemon=True)
    thread.start()
    assert angekommen.wait(timeout=5), "zweite Geste kam nicht mehr an"
    assert thread.is_alive()
