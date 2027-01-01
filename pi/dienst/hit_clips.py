"""Short recordings of what Hark took for „Hey Elektra“ or „Elektra“ (kuechen-display#211, #111).

The display reported the wake word about 30 times a week without anybody calling, and nobody knew
what it had heard. For every hit, and for every candidate that reaches the journal, this module
writes the last three seconds of channel 1 to a WAV file on the Pi, so that somebody can listen.

Florian decided on 01.01.2027: three seconds per hit, on the Pi only, at most 50 files, deleted
after 14 days. The switch is TREFFER_TON in the unit; without it nothing is recorded. The silent
trial of the bare word (silent_trial.py) shares the 50 files and gets at most 20 of them, so that it
cannot push out the recordings of „Hey Elektra“.

The last three seconds always sit in memory. They only reach the disk on a hit or a candidate. A
failing recording must never stop the wake word or the service, so every error ends here as a line
in the journal.
"""

from __future__ import annotations

import io
import logging
import math
import os
import time
import wave
from array import array
from collections import deque
from datetime import datetime
from importlib import metadata
from pathlib import Path

from silent_trial import FILE_WORD
from vertrag import RAHMEN_PROBEN

log = logging.getLogger("hit_clips")

RATE = 16000
SECONDS = 3.0
MAX_FILES = 50
MAX_TRIAL_FILES = 20  # of these 50
MAX_AGE_S = 14 * 24 * 3600
CLEANUP_INTERVAL_S = 3600
PATTERN = "treffer-*.wav"  # cleanup touches nothing else in the folder
TRIAL_PART = f"_{FILE_WORD}_"  # „_hey-elektra_“ does not contain it
FRAMES = round(SECONDS * RATE / RAHMEN_PROBEN)
LOUD_FRAMES = 3  # about 0.2 s, roughly a syllable
SILENCE_DBFS = -100.0


def power(pcm: bytes) -> float:
    """Mean square of a PCM16 frame, 1.0 is full scale."""
    samples = array("h", pcm)
    if not samples:
        return 0.0
    return sum(s * s for s in samples) / len(samples) / 32768**2


def dbfs(value: float) -> float:
    return max(SILENCE_DBFS, 10 * math.log10(value)) if value > 0 else SILENCE_DBFS


def levels(frames: list[bytes]) -> tuple[float, float]:
    """Loudest 0.2 s and quietest frame in dBFS."""
    powers = [power(f) for f in frames]
    n = min(LOUD_FRAMES, len(powers))
    loudest = max(sum(powers[i : i + n]) / n for i in range(len(powers) - n + 1))
    return dbfs(loudest), dbfs(min(powers))


def hark_version() -> str:
    """Scores of different versions cannot be compared, so the file name carries the version."""
    try:
        return metadata.version("hark-ww")
    except metadata.PackageNotFoundError:
        return "unbekannt"


class HitClips:
    """Keeps the last seconds in memory and writes them on a hit. `frame`, `clear` and `save` run
    in the Hark thread; `cleanup` also runs in a thread of its own."""

    def __init__(self, folder: Path, enabled: bool) -> None:
        self.folder = folder
        self.enabled = enabled
        self.frames: deque[bytes] = deque(maxlen=FRAMES)

    def frame(self, pcm: bytes) -> None:
        if self.enabled:
            self.frames.append(pcm)

    def clear(self) -> None:
        """After a pause the older sound does not belong to the next hit."""
        self.frames.clear()

    def save(
        self, score: float, accepted: bool, word: str = "hey-elektra"
    ) -> Path | None:
        if not self.enabled or not self.frames:
            return None
        try:
            return self._write(score, accepted, word)
        except Exception:  # an exception here would switch the wake word off (Lauscher)
            log.exception("Aktivierungswort: Ton nicht gespeichert")
            return None

    def _write(self, score: float, accepted: bool, word: str) -> Path | None:
        frames = list(self.frames)
        loudest, quietest = levels(frames)
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S-%f")[:-3]
        kind = "erkannt" if accepted else "verworfen"
        name = f"treffer-{stamp}_{word}_hark-{hark_version()}_{score:.2f}_{kind}.wav"
        path = self.folder / name
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(RATE)
            wav.writeframes(b"".join(frames))
        try:
            self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            self.folder.chmod(0o700)  # mkdir leaves an existing folder as it is
            # Only the service user may read the recordings.
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "wb") as file:
                file.write(buffer.getvalue())
        except OSError as error:
            log.warning("Aktivierungswort: Ton nicht gespeichert: %s", error)
            try:
                path.unlink(missing_ok=True)  # no half file
            except OSError:
                pass
            return None
        log.info(
            "Aktivierungswort: Ton gespeichert (%s), lauteste Stelle %.0f dBFS, leiseste %.0f dBFS",
            path.name,
            loudest,
            quietest,
        )
        self.cleanup()
        return path

    def cleanup(self, now: float | None = None) -> None:
        """Deletes recordings older than 14 days and the oldest ones beyond 50 (the trial: 20). Also
        works when recording is switched off, so that old files still go away."""
        now = time.time() if now is None else now
        try:
            files = []
            for path in self.folder.glob(PATTERN):
                try:
                    files.append((path.stat().st_mtime, path))
                except FileNotFoundError:
                    continue  # the other thread was faster
            files.sort(reverse=True)
            kept = trial = 0
            for changed, path in files:
                is_trial = TRIAL_PART in path.name
                if (
                    kept >= MAX_FILES
                    or now - changed > MAX_AGE_S
                    or (is_trial and trial >= MAX_TRIAL_FILES)
                ):
                    path.unlink(missing_ok=True)
                    continue
                kept += 1
                trial += is_trial
        except Exception:  # in its own thread an exception would end the service
            log.exception("Aktivierungswort: Aufräumen fehlgeschlagen")

    def cleanup_loop(self) -> None:
        while True:
            self.cleanup()
            time.sleep(CLEANUP_INTERVAL_S)


def clips_from_environment() -> HitClips:
    """TREFFER_TON=an records. Anything else does not: recording needs an explicit yes."""
    folder = Path(
        os.environ.get("TREFFER_TON_ORDNER")
        or os.path.expanduser("~/.local/share/kuechen-display/treffer-ton")
    )
    switch = os.environ.get("TREFFER_TON", "aus").strip().lower()
    if switch not in ("an", "aus"):
        log.error(
            "TREFFER_TON=%r geht nicht (an oder aus), es wird kein Ton gespeichert",
            switch,
        )
    return HitClips(folder, switch == "an")
