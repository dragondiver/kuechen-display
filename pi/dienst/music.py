"""State of the music search started from the return bar (kuechen-display#208).

The service keeps it so that it survives page changes on the display. The bar reads it with
GET /lage: "sucht" as long as the search runs, a result exactly once. Pure logic, the caller passes
the time (time.monotonic).
"""

from __future__ import annotations

import logging
import threading

log = logging.getLogger("dienst")

SEARCH_TIMEOUT_S = 60
# A result nobody has fetched by then is stale and is dropped (the bar shows it for this long).
RESULT_TTL_S = 6
NO_ANSWER = "Elektra antwortet nicht."


class MusicState:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._since: float | None = None  # a search runs since then
        self._result: tuple[dict, float] | None = None  # (message, arrived at)

    def _expire(self, now: float) -> None:
        if self._since is not None and now - self._since >= SEARCH_TIMEOUT_S:
            log.warning("Music: no answer from the bridge in %d s", SEARCH_TIMEOUT_S)
            self._result = (
                {"zustand": "fehler", "text": NO_ANSWER},
                self._since + SEARCH_TIMEOUT_S,
            )
            self._since = None

    def start(self, now: float) -> bool:
        """A tap on the button. False while a search is already running."""
        with self._lock:
            self._expire(now)
            if self._since is not None:
                return False
            self._since, self._result = now, None
            return True

    def cancel(self) -> None:
        """The request never left the display."""
        with self._lock:
            self._since = None

    def disconnected(self, text: str, now: float) -> None:
        """The line to the bridge dropped: a running search gets no answer any more. A result that is
        already there stays."""
        with self._lock:
            self._expire(now)
            if self._since is None:
                return
            log.warning("Music: lost the bridge while searching")
            self._since = None
            self._result = ({"zustand": "fehler", "text": text}, now)

    def from_bridge(self, state: str, text: str, now: float) -> None:
        with self._lock:
            if state == "sucht":
                if self._since is None:
                    self._since, self._result = now, None
                return
            # Also after the timeout: a late answer still says what is about to happen.
            self._since = None
            self._result = ({"zustand": state, "text": text}, now)

    def poll(self, now: float) -> dict | None:
        """For GET /lage: the running search, or a fresh result, which is handed out only once."""
        with self._lock:
            self._expire(now)
            if self._since is not None:
                return {"zustand": "sucht", "text": ""}
            if self._result is None:
                return None
            message, arrived = self._result
            self._result = None
            return message if now - arrived <= RESULT_TTL_S else None
