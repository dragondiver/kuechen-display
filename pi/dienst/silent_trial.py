"""Silent trial of the bare word „Elektra“ (kuechen-display#111).

The goal is to drop the „Hey“. Before that, somebody has to know how often the bare word fires
while people talk in the kitchen. This module listens for it next to „Hey Elektra“ and only takes
notes: a line in the journal and, if the switch says so, three seconds of sound. It never opens a
conversation.

The trial has a Hark stream of its own. A hit on the bare word resets only that stream, so it cannot
make the service miss a „Hey Elektra“. Every „Hey Elektra“ also contains „Elektra“, so a hit waits
HOLD_FRAMES for the real wake word before it counts as the bare word.

Switch: ELEKTRA_TRIAL in the unit, aus (default), an (journal only) or ton (journal and sound).
"""

from __future__ import annotations

import logging
import os

log = logging.getLogger("silent_trial")

WORD = "Elektra"
FILE_WORD = "elektra"  # in the name of the recording
# Measured on 01.01.2027 with Hark v0.6 at the board, 3 m, channel 1: 10 of 10 calls. With the
# defaults of Hark (-0.6 and 2.0) the first stage drops two or three of ten.
STAGE1_FROM = -1.2
THRESHOLD = 1.75
HOLD_FRAMES = 25  # 1.5 s at 60 ms per frame
MODES = ("aus", "an", "ton")


class SilentTrial:
    """Runs in the Hark thread. `frame` after every frame of the wake word, `wake_word` on its hit."""

    def __init__(self, stream, clips=None) -> None:
        self.stream = stream
        self.clips = clips  # HitClips, or None: journal only
        self.score: float | None = None  # a hit that still waits for „Hey Elektra“
        self.waited = 0
        self.quiet = (
            0  # frames after „Hey Elektra“ in which the bare word belongs to it
        )

    def frame(self, samples) -> None:
        hits = self.stream.push(samples)
        if hits:
            self.stream.reset()  # as the service would do if the bare word were the wake word
            best = max(h.get("combined_score", 0.0) for h in hits)
            if self.quiet:
                self._belongs(best)
            elif self.score is None:
                self.score, self.waited = best, 0
            else:
                self.score = max(self.score, best)
        self.quiet = max(0, self.quiet - 1)
        if self.score is not None:
            self.waited += 1
            if self.waited > HOLD_FRAMES:
                self._note()

    def wake_word(self) -> None:
        """„Hey Elektra“ was recognized: the same call, not a bare word."""
        if self.score is not None:
            self._belongs(self.score)
            self.score = None
        self.stream.reset()
        self.quiet = HOLD_FRAMES

    def reset(self) -> None:
        """Listening pauses. A hit that still waits counts now, while its sound is in memory."""
        if self.score is not None:
            self._note()
        self.stream.reset()
        self.quiet = 0

    def _belongs(self, score: float) -> None:
        log.info(
            "Aktivierungswort-Probe „%s“: %.2f, gehört zu „Hey Elektra“", WORD, score
        )

    def _note(self) -> None:
        score, self.score = self.score, None
        log.info(
            "Aktivierungswort-Probe „%s“: Treffer %.2f, Schwelle %.2f, nichts ausgelöst",
            WORD,
            score,
            THRESHOLD,
        )
        if self.clips is not None:
            self.clips.save(score, accepted=True, word=FILE_WORD)


def mode_from_environment() -> str:
    """Anything but `an` or `ton` means no trial: it needs an explicit yes."""
    mode = os.environ.get("ELEKTRA_TRIAL", "aus").strip().lower()
    if mode not in MODES:
        log.error(
            "ELEKTRA_TRIAL=%r geht nicht (aus, an oder ton), die Probe bleibt aus", mode
        )
        return "aus"
    return mode


def load(machine, mode: str, clips=None) -> SilentTrial | None:
    """A failing trial is a line in the journal. The wake word runs on without it."""
    if mode == "aus":
        return None
    try:
        target = machine.enroll(
            WORD,
            language="de",
            sensitivity="balanced",
            s1_threshold_override=STAGE1_FROM,
            threshold_override=THRESHOLD,
        )
        trial = SilentTrial(
            machine.create_stream([target]), clips if mode == "ton" else None
        )
    except Exception:  # Hark without pioborgelt/hark#3 raises TypeError, others vary
        log.exception("Aktivierungswort-Probe „%s“ startet nicht", WORD)
        return None
    sound = mode == "ton" and clips is not None and clips.enabled
    log.info(
        "Aktivierungswort-Probe „%s“ läuft still mit, Ton wird %s",
        WORD,
        "gespeichert" if sound else "nicht gespeichert",
    )
    return trial
