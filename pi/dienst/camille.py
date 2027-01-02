"""Camille on the display: French conversation in the kitchen (contract: rundfunk#28).

The lesson runs on the phone, the bridge is the remote control in between. The display sends what was
tapped and shows what the bridge reports:

    display -> bridge  {"type":"camille","aktion":"sprechen"|"pause"|"beenden"}
    bridge -> display  {"type":"camille","zustand":"aus"|"verbindet"|"laeuft"|"pause","text":"…","satz":"…"}

The bridge always sends the whole state. `text` is a short German sentence if something did not work,
`satz` is Camille's last French sentence. What she is doing (listening, thinking, speaking) comes with
the usual "zustand" messages. Pure logic, the caller passes the time (time.monotonic).
"""

from __future__ import annotations

import math
import threading
from array import array

ACTIONS = ("sprechen", "pause", "beenden")
STATES = ("aus", "verbindet", "laeuft", "pause")
TEXT_MAX = 200
SENTENCE_MAX = 600
# A sentence about a failure is shown for this long, also on a page that opens later.
TEXT_TTL_S = 8


def _clean(value, limit: int) -> str:
    return " ".join(value.split())[:limit] if isinstance(value, str) else ""


def camille_request(data: dict) -> dict | None:
    """From POST /camille the message for the bridge, None for an unknown action."""
    action = data.get("aktion")
    if not isinstance(action, str) or action not in ACTIONS:
        return None
    return {"type": "camille", "aktion": action}


def camille_answer(msg: dict) -> dict | None:
    """A "camille" message of the bridge, checked and shortened. Unknown state: None."""
    state = msg.get("zustand")
    if not isinstance(state, str) or state not in STATES:
        return None
    return {
        "zustand": state,
        "text": _clean(msg.get("text"), TEXT_MAX),
        "satz": _clean(msg.get("satz"), SENTENCE_MAX),
    }


class CamilleState:
    """The last state the bridge has sent, for GET /lage and for a page that has just opened."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._message = {"zustand": "aus", "text": "", "satz": ""}
        self._arrived = 0.0

    @property
    def state(self) -> str:
        return self._message["zustand"]

    def from_bridge(self, message: dict, now: float) -> None:
        with self._lock:
            self._message, self._arrived = dict(message), now

    def disconnected(self, text: str, now: float) -> bool:
        """The line to the bridge dropped. True if that ended something the display was showing."""
        with self._lock:
            if self._message["zustand"] == "aus":
                return False
            self._message = {"zustand": "aus", "text": text, "satz": ""}
            self._arrived = now
            return True

    def view(self, now: float) -> dict:
        with self._lock:
            message = dict(self._message)
            if now - self._arrived > TEXT_TTL_S:
                message["text"] = ""
            return message


class Mouth:
    """Camille's mouth from the sound that is being played: "zu", "halb" or "offen".

    Measured against the loudest recent frame, so it does not depend on how loud the voice is mixed."""

    SILENCE = 150.0  # RMS of a 16-bit frame below which the mouth is always closed
    HALF = 0.16
    OPEN = 0.5
    DECAY = 0.995  # per frame of 60 ms: the reference halves in about 8 s
    HOLD = 2  # frames a position stays, or the mouth flickers

    def __init__(self) -> None:
        self.position = "zu"
        self._peak = 0.0
        self._held = self.HOLD

    def frame(self, pcm: bytes | None) -> str | None:
        """One frame of the voice, None for silence. Returns the new position if it changed."""
        level = _rms(pcm) if pcm else 0.0
        self._peak = max(level, self._peak * self.DECAY)
        self._held += 1
        if level < self.SILENCE or level < self._peak * self.HALF:
            position = "zu"
        elif level < self._peak * self.OPEN:
            position = "halb"
        else:
            position = "offen"
        if position == self.position or self._held < self.HOLD:
            return None
        self.position, self._held = position, 0
        return position


def _rms(pcm: bytes) -> float:
    samples = array("h")
    samples.frombytes(pcm[: len(pcm) // 2 * 2])
    some = samples[::4]  # every fourth sample is enough for a level
    return math.sqrt(sum(s * s for s in some) / len(some)) if some else 0.0
