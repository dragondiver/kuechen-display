"""Recordings of wake word hits (#211): what is written, who may read it, when it goes away."""

import logging
import os
import stat
import wave
from array import array

import dienst
import hit_clips
import pytest
from aktivierung import HarkErkenner, hark_laden
from hit_clips import (
    FRAMES,
    MAX_AGE_S,
    MAX_FILES,
    MAX_TRIAL_FILES,
    HitClips,
    clips_from_environment,
)
from test_aktivierung import FalscheMaschine, FalscherStrom, FalschesNumpy, treffer
from vertrag import RAHMEN_PROBEN


def frame(value: int) -> bytes:
    return array("h", [value] * RAHMEN_PROBEN).tobytes()


@pytest.fixture
def clips(tmp_path):
    return HitClips(tmp_path / "clips", True)


def files(c: HitClips) -> list:
    return sorted(c.folder.glob("*")) if c.folder.exists() else []


def test_clip_holds_exactly_the_last_three_seconds(clips):
    for i in range(FRAMES + 5):
        clips.frame(frame(i))
    path = clips.save(2.04, accepted=False)
    with wave.open(str(path)) as wav:
        assert (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) == (
            1,
            2,
            16000,
        )
        assert wav.getnframes() == 48000
        samples = array("h", wav.readframes(48000))
    assert samples[0] == 5 and samples[-1] == FRAMES + 4
    assert path.name.startswith("treffer-20") and path.name.endswith(
        "_2.04_verworfen.wav"
    )


def test_only_the_service_user_can_read_the_recordings(clips):
    clips.frame(frame(1))
    path = clips.save(3.5, accepted=True)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(clips.folder.stat().st_mode) == 0o700


def test_switched_off_nothing_is_kept_and_nothing_is_written(tmp_path):
    c = HitClips(tmp_path / "clips", False)
    c.frame(frame(1))
    assert len(c.frames) == 0
    assert c.save(5.0, accepted=True) is None
    assert files(c) == []


def test_journal_names_file_and_levels(clips, caplog):
    for _ in range(10):
        clips.frame(frame(0))
    for _ in range(3):
        clips.frame(frame(3277))  # a tenth of full scale: -20 dBFS
    with caplog.at_level(logging.INFO, logger="hit_clips"):
        path = clips.save(2.0, accepted=False)
    assert path.name in caplog.text
    assert "lauteste Stelle -20 dBFS, leiseste -100 dBFS" in caplog.text


def test_full_disk_is_a_line_in_the_journal_and_leaves_no_half_file(
    clips, caplog, monkeypatch
):
    def broken(fd, mode):
        os.close(fd)
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(hit_clips.os, "fdopen", broken)
    clips.frame(frame(1))
    with caplog.at_level(logging.WARNING, logger="hit_clips"):
        assert clips.save(2.0, accepted=False) is None
    assert "Ton nicht gespeichert" in caplog.text
    assert files(clips) == []


def test_any_error_while_recording_leaves_the_wake_word_running(
    clips, caplog, monkeypatch
):
    monkeypatch.setattr(hit_clips, "levels", lambda frames: 1 / 0)
    _, erkenner = loaded(clips, [[treffer(4.66, 3.0)]])
    assert erkenner.ton(frame(1))["combined_score"] == 4.66
    assert "Ton nicht gespeichert" in caplog.text


def test_existing_folder_becomes_private(clips):
    clips.folder.mkdir(mode=0o755)
    clips.frame(frame(1))
    clips.save(2.0, accepted=False)
    assert stat.S_IMODE(clips.folder.stat().st_mode) == 0o700


# --- Cleanup -----------------------------------------------------------------------------
def old_file(c: HitClips, name: str, changed: float):
    c.folder.mkdir(exist_ok=True)
    path = c.folder / name
    path.write_bytes(b"x")
    os.utime(path, (changed, changed))
    return path


def test_cleanup_deletes_after_14_days_even_when_switched_off(tmp_path):
    c = HitClips(tmp_path / "clips", False)
    now = 2_000_000_000.0
    gone = old_file(c, "treffer-a.wav", now - MAX_AGE_S - 1)
    kept = old_file(c, "treffer-b.wav", now - MAX_AGE_S + 1)
    c.cleanup(now)
    assert not gone.exists() and kept.exists()


def test_cleanup_keeps_the_50_newest(clips):
    now = 2_000_000_000.0
    for i in range(MAX_FILES + 3):
        old_file(clips, f"treffer-{i:03}.wav", now - i)
    clips.cleanup(now)
    left = [p.name for p in files(clips)]
    assert len(left) == MAX_FILES
    assert left[-1] == f"treffer-{MAX_FILES - 1:03}.wav"


def test_trial_keeps_20_files_and_never_pushes_out_the_wake_word(clips):
    now = 2_000_000_000.0
    for i in range(60):  # the newest 60 are all from the trial
        old_file(clips, f"treffer-t{i:03}_elektra_hark-1_2.00_erkannt.wav", now - i)
    for i in range(35):
        name = f"treffer-w{i:03}_hey-elektra_hark-1_2.00_erkannt.wav"
        old_file(clips, name, now - 100 - i)
    clips.cleanup(now)
    left = [p.name for p in files(clips)]
    assert sum("_elektra_" in n for n in left) == MAX_TRIAL_FILES
    assert sum("_hey-elektra_" in n for n in left) == MAX_FILES - MAX_TRIAL_FILES
    assert "treffer-t000_elektra_hark-1_2.00_erkannt.wav" in left


def test_file_name_carries_word_and_hark_version(clips, monkeypatch):
    monkeypatch.setattr(hit_clips.metadata, "version", lambda name: "0.6.0a0")
    clips.frame(frame(1))
    assert clips.save(2.5, accepted=True).name.endswith(
        "_hey-elektra_hark-0.6.0a0_2.50_erkannt.wav"
    )
    assert clips.save(1.8, accepted=True, word="elektra").name.endswith(
        "_elektra_hark-0.6.0a0_1.80_erkannt.wav"
    )


def test_cleanup_leaves_foreign_files_alone(clips):
    foreign = old_file(clips, "notiz.wav", 0.0)
    clips.cleanup(2_000_000_000.0)
    assert foreign.exists()


def test_cleanup_without_a_folder_is_fine(clips, caplog):
    clips.cleanup()
    assert caplog.text == ""


# --- Together with Hark --------------------------------------------------------------------
def loaded(clips, answers):
    m = FalscheMaschine()
    erkenner, _ = hark_laden(lambda name: m, lambda: FalschesNumpy, clips=clips)
    erkenner.zu_float = lambda daten: daten
    m.strom.antworten = answers
    return m, erkenner


def test_hit_is_recorded_including_the_frame_that_triggered_it(clips):
    _, erkenner = loaded(clips, [[], [treffer(4.66, 3.0), treffer(3.2, 3.0)]])
    erkenner.ton(frame(7))
    assert erkenner.ton(frame(8))["combined_score"] == 4.66
    (path,) = files(clips)
    assert path.name.endswith("_4.66_erkannt.wav")
    with wave.open(str(path)) as wav:
        samples = array("h", wav.readframes(wav.getnframes()))
    assert samples[0] == 7 and samples[-1] == 8


@pytest.mark.parametrize("score, count", [(1.49, 0), (1.5, 1), (2.9, 1)])
def test_weak_candidate_is_recorded_from_the_journal_limit(clips, score, count):
    m, erkenner = loaded(clips, [])
    erkenner.ton(frame(1))
    m.on_near_miss(treffer(score, 3.0))
    assert len(files(clips)) == count


def test_reset_after_a_pause_drops_the_old_sound(clips):
    _, erkenner = loaded(clips, [])
    erkenner.ton(frame(1))
    erkenner.zuruecksetzen()
    assert len(clips.frames) == 0


def test_without_clips_the_recognizer_works_as_before():
    erkenner = HarkErkenner(FalscherStrom([[treffer(4.0)]]), lambda b: b)
    assert erkenner.ton(b"x")["combined_score"] == 4.0


# --- Switch --------------------------------------------------------------------------------
@pytest.mark.parametrize(
    "value, enabled", [(None, False), ("aus", False), ("an", True), ("ja", False)]
)
def test_recording_needs_an_explicit_an(monkeypatch, caplog, value, enabled):
    monkeypatch.delenv("TREFFER_TON", raising=False)
    if value is not None:
        monkeypatch.setenv("TREFFER_TON", value)
    with caplog.at_level(logging.ERROR, logger="hit_clips"):
        assert clips_from_environment().enabled is enabled
    assert ("geht nicht" in caplog.text) is (value == "ja")


# --- Wiring in the service -------------------------------------------------------------------
def test_service_hands_the_clips_to_hark(monkeypatch):
    got = {}
    monkeypatch.setattr(
        dienst, "hark_laden", lambda **kw: got.update(kw) or (None, "x")
    )
    monkeypatch.delenv("ELEKTRA_TRIAL", raising=False)
    dienst.aktivierung_faden()
    assert got == {"clips": dienst.hit_clips, "trial_mode": "aus"}


def test_service_cleans_up_even_when_recording_is_off(monkeypatch):
    """main() up to the HTTP server: the cleanup thread starts whatever the switch says."""

    class Stop(Exception):
        pass

    def no_server(*args, **kw):
        raise Stop

    started = []
    monkeypatch.setattr(dienst.hit_clips, "enabled", False)
    monkeypatch.setattr(dienst, "geheimnis", lambda *args: "token")
    for name in (
        "weckwort_starten",
        "aktivierung_starten",
        "gruss_laden",
        "weckerton_laden",
    ):
        monkeypatch.setattr(dienst, name, lambda: None)
    monkeypatch.setattr(dienst.lautstaerke_stand, "laden", lambda: None)
    monkeypatch.setattr(
        dienst, "thread_starten", lambda target, *args, **kw: started.append(target)
    )
    monkeypatch.setattr(dienst, "ThreadingHTTPServer", no_server)
    with pytest.raises(Stop):
        dienst.main()
    assert dienst.hit_clips.cleanup_loop in started
