"""Camille on the display: contract, state, mouth and the way through the service."""

import http.client
import json
import queue
import threading
from array import array
from http.server import ThreadingHTTPServer

import dienst
import pytest
from camille import (
    SENTENCE_MAX,
    TEXT_MAX,
    TEXT_TTL_S,
    CamilleState,
    Mouth,
    camille_request,
)
from vertrag import Leitung


@pytest.mark.parametrize("action", ["sprechen", "pause", "beenden"])
def test_request_carries_the_action(action):
    assert camille_request({"aktion": action}) == {"type": "camille", "aktion": action}


@pytest.mark.parametrize("data", [{}, {"aktion": "ende"}, {"aktion": ["pause"]}])
def test_unknown_action_makes_no_request(data):
    assert camille_request(data) is None


def say(line, **msg):
    return [(a.art, a.daten) for a in line.nachricht(json.dumps(msg))]


def test_bridge_message_is_cleaned_and_shortened():
    [(kind, message)] = say(
        Leitung(), type="camille", zustand="laeuft", text=7, satz=" Il \n pleut. "
    )
    assert kind == "camille"
    assert message == {"zustand": "laeuft", "text": "", "satz": "Il pleut."}
    [(_, message)] = say(
        Leitung(), type="camille", zustand="aus", text="a" * 999, satz="b" * 999
    )
    assert len(message["text"]) == TEXT_MAX
    assert len(message["satz"]) == SENTENCE_MAX


@pytest.mark.parametrize("state", ["ende", None, ["laeuft"]])
def test_unknown_state_does_nothing(state):
    line = Leitung()
    assert say(line, type="camille", zustand=state) == []
    assert line.lesson == "aus"


def mood(line, value):
    say(line, type="zustand", wert=value)
    return line.mikro_offen


def test_microphone_is_closed_only_while_camille_speaks():
    line = Leitung()
    say(line, type="camille", zustand="laeuft")
    assert mood(line, "zuhoeren") is True
    assert mood(line, "nachdenken") is True
    assert mood(line, "sprechen") is False
    assert mood(line, "zuhoeren") is True
    assert mood(line, "aus") is False


def test_elektra_can_still_be_interrupted():
    line = Leitung()
    assert mood(line, "sprechen") is True
    say(line, type="camille", zustand="pause")
    assert mood(line, "sprechen") is True


def test_microphone_closes_when_the_lesson_is_reported_after_her_first_word():
    line = Leitung()
    assert mood(line, "sprechen") is True
    say(line, type="camille", zustand="laeuft")
    assert line.mikro_offen is False
    say(line, type="camille", zustand="aus")
    assert line.mikro_offen is True


def test_report_does_not_open_a_closed_microphone():
    line = Leitung()
    for state in ("verbindet", "laeuft", "pause", "aus"):
        say(line, type="camille", zustand=state)
        assert line.mikro_offen is False


def test_sentence_about_a_failure_is_shown_only_for_a_while():
    state = CamilleState()
    state.from_bridge({"zustand": "aus", "text": "Geht nicht.", "satz": ""}, 10)
    assert state.view(10 + TEXT_TTL_S)["text"] == "Geht nicht."
    assert state.view(11 + TEXT_TTL_S)["text"] == ""


def test_lost_line_ends_a_lesson_but_says_nothing_without_one():
    state = CamilleState()
    assert state.disconnected("Weg.", 1) is False
    assert state.view(1)["text"] == ""
    state.from_bridge({"zustand": "pause", "text": "", "satz": "Oui."}, 2)
    assert state.disconnected("Weg.", 3) is True
    assert state.view(3) == {"zustand": "aus", "text": "Weg.", "satz": ""}


def tone(level):
    return array("h", [level, -level] * 480).tobytes()


def test_mouth_follows_the_sound_and_closes_in_silence():
    mouth = Mouth()
    assert mouth.frame(tone(8000)) == "offen"
    assert mouth.frame(tone(2500)) is None  # held, or it flickers
    assert mouth.frame(tone(2500)) == "halb"
    assert mouth.frame(None) is None
    assert mouth.frame(None) == "zu"
    assert mouth.frame(None) is None


def test_mouth_moves_for_a_quiet_voice_but_not_for_noise():
    quiet = Mouth()
    assert quiet.frame(tone(900)) == "offen"
    assert Mouth().frame(tone(100)) is None


@pytest.fixture
def sent(monkeypatch):
    messages = []
    monkeypatch.setattr(dienst, "camille_state", CamilleState())
    monkeypatch.setattr(dienst, "mouth", Mouth())
    monkeypatch.setattr(dienst, "leitung", Leitung())
    monkeypatch.setattr(dienst, "ws", object())
    monkeypatch.setattr(dienst, "schleife", object())
    monkeypatch.setattr(dienst, "an_bruecke", lambda m: messages.append(m) or True)
    return messages


@pytest.fixture
def page(sent, monkeypatch):
    q = queue.Queue()
    monkeypatch.setattr(dienst, "abonnenten", [q])
    return lambda: [q.get_nowait() for _ in range(q.qsize())]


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
    body = None if data is None else json.dumps(data)
    c.request(method, path, body=body, headers=headers)
    r = c.getresponse()
    body = r.read()
    c.close()
    is_json = r.headers.get("Content-Type") == "application/json"
    return r.status, json.loads(body) if is_json else None


def bridge(**msg):
    dienst.nachricht_verarbeiten(json.dumps({"type": "camille", **msg}))


def test_tap_goes_to_the_bridge_and_opens_no_microphone(server, sent):
    assert call(server, "POST", "/camille", {"aktion": "sprechen"}) == (200, {})
    assert sent == [{"type": "camille", "aktion": "sprechen"}]
    assert dienst.leitung.mikro_offen is False


def test_unknown_action_is_refused(server, sent):
    assert call(server, "POST", "/camille", {"aktion": "ende"})[0] == 400
    assert sent == []


def test_tap_needs_the_header(server, sent):
    assert call(server, "POST", "/camille", {"aktion": "sprechen"}, {})[0] == 403
    assert sent == []


def test_without_the_bridge_the_tap_gets_a_sentence(server, monkeypatch):
    monkeypatch.setattr(dienst, "an_bruecke", lambda m: False)
    status, answer = call(server, "POST", "/camille", {"aktion": "sprechen"})
    assert (status, answer) == (503, {"fehler": "Camille ist gerade nicht erreichbar"})


@pytest.mark.parametrize("state", ["verbindet", "laeuft"])
def test_microphone_button_pauses_a_lesson(server, sent, state):
    bridge(zustand=state)
    assert call(server, "POST", "/tipp")[0] == 204
    assert sent == [{"type": "camille", "aktion": "pause"}]


def test_microphone_button_calls_elektra_while_the_lesson_is_paused(server, sent):
    bridge(zustand="pause")
    call(server, "POST", "/tipp")
    assert sent == [{"type": "wort"}]


def test_page_and_return_bar_get_her_state(server, page):
    bridge(zustand="laeuft", satz="Salut !")
    message = {"zustand": "laeuft", "text": "", "satz": "Salut !"}
    assert page() == [("camille", message)]
    assert call(server, "GET", "/lage")[1]["camille"] == message


def test_wake_word_is_off_while_camille_is_being_fetched(sent):
    assert dienst.weckwort_belegt() is False
    bridge(zustand="verbindet")
    assert dienst.weckwort_belegt() is True
    bridge(zustand="pause")
    assert dienst.weckwort_belegt() is False


def test_mouth_goes_to_the_page_only_in_a_lesson(page):
    dienst.camille_mouth(tone(8000))
    assert page() == []
    bridge(zustand="laeuft")
    page()
    dienst.camille_mouth(tone(8000))
    dienst.camille_mouth(tone(8000))
    assert page() == [("mund", {"wert": "offen"})]
