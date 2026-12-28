"""Music for the open recipe (kuechen-display#208): contract, state and the way through the service."""

import asyncio
import http.client
import json
import threading
from http.server import ThreadingHTTPServer

import dienst
import pytest
from music import NO_ANSWER, RESULT_TTL_S, SEARCH_TIMEOUT_S, MusicState
from vertrag import MUSIC_TEXT_MAX, Leitung, music_request

SEARCHING = {"zustand": "sucht", "text": ""}


def test_request_carries_the_recipe_id():
    assert music_request({"id": "42"}) == {"type": "musik", "id": "42"}


@pytest.mark.parametrize("data", [{}, {"id": 42}, {"id": "a b"}, {"id": "x" * 65}])
def test_unusable_recipe_id_makes_no_request(data):
    assert music_request(data) is None


def answer(**fields):
    actions = Leitung().nachricht(json.dumps({"type": "musik", **fields}))
    return [(a.art, a.daten) for a in actions]


def test_bridge_messages_become_music_actions():
    assert answer(zustand="sucht", text="") == [("musik", SEARCHING)]
    playing = {"zustand": "laeuft", "text": "Zuerst läuft Ya Rayah."}
    assert answer(**playing) == [("musik", playing)]


def test_bridge_text_is_shortened_and_never_empty_for_a_result():
    assert len(answer(zustand="fehler", text="a" * 500)[0][1]["text"]) == MUSIC_TEXT_MAX
    assert answer(zustand="fehler")[0][1]["text"] == "Die Musik ging nicht."
    assert answer(zustand="laeuft", text=7)[0][1]["text"] == "Die Musik läuft."


@pytest.mark.parametrize("state", ["pause", None, ["sucht"]])
def test_unknown_state_does_nothing(state):
    assert answer(zustand=state) == []


def test_result_is_handed_out_only_once():
    state = MusicState()
    assert state.start(0)
    assert state.poll(1) == SEARCHING
    state.from_bridge("laeuft", "Los.", 5)
    assert state.poll(5.5) == {"zustand": "laeuft", "text": "Los."}
    assert state.poll(6) is None


def test_second_start_while_searching_is_refused():
    state = MusicState()
    assert state.start(0)
    assert not state.start(10)


def test_search_ends_after_a_minute_without_an_answer():
    state = MusicState()
    state.start(0)
    assert state.poll(SEARCH_TIMEOUT_S - 1) == SEARCHING
    assert state.poll(SEARCH_TIMEOUT_S) == {"zustand": "fehler", "text": NO_ANSWER}
    assert state.poll(SEARCH_TIMEOUT_S + 1) is None
    assert state.start(SEARCH_TIMEOUT_S + 2)


def test_searching_from_the_bridge_counts_from_the_tap():
    state = MusicState()
    state.start(0)
    state.from_bridge("sucht", "", 30)
    assert state.poll(SEARCH_TIMEOUT_S)["text"] == NO_ANSWER


def test_searching_from_the_bridge_without_a_tap_drops_the_old_result():
    """After a restart of the service the bridge may still be searching."""
    state = MusicState()
    state.from_bridge("fehler", "Alt.", 0)
    state.from_bridge("sucht", "", 1)
    assert state.poll(2) == SEARCHING


def test_a_dropped_line_keeps_a_result_that_is_already_there():
    state = MusicState()
    state.start(0)
    state.from_bridge("laeuft", "Los.", 1)
    state.disconnected("Weg.", 2)
    assert state.poll(3) == {"zustand": "laeuft", "text": "Los."}


def test_result_nobody_fetched_is_dropped():
    state = MusicState()
    state.start(0)
    state.from_bridge("fehler", "Nein.", 2)
    assert state.poll(2 + RESULT_TTL_S + 1) is None


@pytest.fixture
def sent(monkeypatch):
    messages = []
    monkeypatch.setattr(dienst, "music_state", MusicState())
    monkeypatch.setattr(dienst, "leitung", dienst.Leitung())
    monkeypatch.setattr(dienst, "ws", object())
    monkeypatch.setattr(dienst, "schleife", object())
    monkeypatch.setattr(dienst, "an_bruecke", lambda m: messages.append(m) or True)
    return messages


@pytest.fixture
def server(sent):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), dienst.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_address[1]
    srv.shutdown()
    srv.server_close()


def call(port, method, path, data=None, headers=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    headers = {"X-Kuechen": "1"} if headers is None else headers
    c.request(
        method, path, body=None if data is None else json.dumps(data), headers=headers
    )
    r = c.getresponse()
    body = r.read()
    c.close()
    is_json = r.headers.get("Content-Type") == "application/json"
    return r.status, json.loads(body) if is_json else None


def test_tap_sends_one_request_and_lage_reports_the_search(server, sent):
    for _ in range(2):
        assert call(server, "POST", "/musik", {"id": "42"}) == (200, {})
    assert sent == [{"type": "musik", "id": "42"}]
    assert call(server, "GET", "/lage")[1]["musik"] == SEARCHING


def test_answer_of_the_bridge_arrives_once_in_lage(server, sent):
    call(server, "POST", "/musik", {"id": "42"})
    dienst.nachricht_verarbeiten(
        '{"type":"musik","zustand":"fehler","text":"Spotify fehlt."}'
    )
    assert call(server, "GET", "/lage")[1]["musik"] == {
        "zustand": "fehler",
        "text": "Spotify fehlt.",
    }
    assert call(server, "GET", "/lage")[1]["musik"] is None


def test_without_bridge_the_bar_gets_the_sentence(server, sent, monkeypatch):
    monkeypatch.setattr(dienst, "ws", None)
    status, data = call(server, "POST", "/musik", {"id": "42"})
    assert (status, data) == (503, {"fehler": "Elektra ist gerade nicht erreichbar"})
    assert sent == []
    assert call(server, "GET", "/lage")[1]["musik"] is None


def test_bad_id_is_rejected(server, sent):
    assert call(server, "POST", "/musik", {"id": "../x"})[0] == 400
    assert sent == []


def test_post_without_own_header_is_rejected(server, sent):
    assert call(server, "POST", "/musik", {"id": "42"}, headers={})[0] == 403
    assert sent == []


def test_a_request_that_never_left_does_not_block_the_button(server, sent, monkeypatch):
    monkeypatch.setattr(dienst, "an_bruecke", lambda m: False)
    assert call(server, "POST", "/musik", {"id": "42"})[0] == 503
    assert call(server, "GET", "/lage")[1]["musik"] is None
    monkeypatch.setattr(dienst, "an_bruecke", lambda m: sent.append(m) or True)
    assert call(server, "POST", "/musik", {"id": "42"})[0] == 200
    assert sent == [{"type": "musik", "id": "42"}]


class Stop(Exception):
    pass


class DroppingLine:
    """A connection to the bridge that ends right after the hello, during a search."""

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def send(self, text):
        pass

    def __aiter__(self):
        dienst.music_state.start(dienst.time.monotonic())
        return self

    async def __anext__(self):
        raise StopAsyncIteration


def test_a_dropped_line_ends_the_search(sent, monkeypatch):
    async def stop(seconds):
        raise Stop

    monkeypatch.setattr(dienst, "ws", None)
    monkeypatch.setattr(dienst, "geheimnis", lambda *a: "token")
    monkeypatch.setattr(dienst.websockets, "connect", lambda *a, **k: DroppingLine())
    monkeypatch.setattr(dienst.asyncio, "sleep", stop)
    with pytest.raises(Stop):
        asyncio.run(dienst.bruecke_schleife())
    assert dienst.music_state.poll(dienst.time.monotonic()) == {
        "zustand": "fehler",
        "text": "Elektra ist gerade nicht erreichbar",
    }
