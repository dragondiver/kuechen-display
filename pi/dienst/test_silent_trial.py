"""Silent trial of the bare „Elektra“ (#111): it takes notes and never touches the wake word."""

import logging
import re
from array import array
from pathlib import Path

import pytest
from aktivierung import HarkErkenner, hark_laden
from hit_clips import HitClips
from silent_trial import HOLD_FRAMES, SilentTrial, load, mode_from_environment
from test_aktivierung import FalscherStrom, FalschesNumpy, treffer
from vertrag import RAHMEN_PROBEN

FRAME = array("h", [5] * RAHMEN_PROBEN).tobytes()
PI = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def journal(caplog):
    caplog.set_level(logging.INFO)


def setup(tmp_path, wake=(), bare=(), sound=True):
    """The recognizer as in the service, with one stub stream per word."""
    clips = HitClips(tmp_path / "clips", True)
    main, side = FalscherStrom(wake), FalscherStrom(bare)
    trial = SilentTrial(side, clips if sound else None)
    return HarkErkenner(main, lambda b: b, clips, trial), main, side, clips


def names(clips):
    return (
        sorted(p.name for p in clips.folder.glob("*")) if clips.folder.exists() else []
    )


def run(erkenner, frames):
    return [erkenner.ton(FRAME) for _ in range(frames)]


def test_bare_word_opens_nothing_and_leaves_the_wake_word_stream_alone(
    tmp_path, caplog
):
    e, main, side, clips = setup(tmp_path, bare=[[treffer(2.5)]])
    assert run(e, HOLD_FRAMES + 2) == [None] * (HOLD_FRAMES + 2)
    assert main.zurueckgesetzt == 0 and side.zurueckgesetzt == 1
    assert caplog.text.count("Treffer 2.50, Schwelle 1.75, nichts ausgelöst") == 1
    (name,) = names(clips)
    assert "_elektra_" in name and name.endswith("_2.50_erkannt.wav")


def test_both_in_the_same_frame_is_the_wake_word(tmp_path):
    e, *_, clips = setup(tmp_path, wake=[[treffer(4.0)]], bare=[[treffer(2.5)]])
    assert e.ton(FRAME)["combined_score"] == 4.0
    run(e, HOLD_FRAMES + 2)
    assert all("_hey-elektra_" in n for n in names(clips)) and len(names(clips)) == 1


def test_bare_word_just_before_the_wake_word_belongs_to_it(tmp_path, caplog):
    wake = [[]] * HOLD_FRAMES + [[treffer(4.0)]]
    e, *_, clips = setup(tmp_path, wake=wake, bare=[[treffer(2.5)]])
    run(e, 2 * HOLD_FRAMES + 2)
    assert "2.50, gehört zu „Hey Elektra“" in caplog.text
    assert "nichts ausgelöst" not in caplog.text
    assert ["_hey-elektra_" in n for n in names(clips)] == [True]


@pytest.mark.parametrize(
    "gap, bare", [(0, False), (HOLD_FRAMES - 1, False), (HOLD_FRAMES, True)]
)
def test_bare_word_just_after_the_wake_word_belongs_to_it(tmp_path, caplog, gap, bare):
    # the trial does not see the frame of the wake word itself
    e, *_ = setup(tmp_path, wake=[[treffer(4.0)]], bare=[[]] * gap + [[treffer(2.5)]])
    run(e, 3 * HOLD_FRAMES)
    assert ("nichts ausgelöst" in caplog.text) is bare


def test_two_hits_on_one_word_are_one_line_with_the_better_score(tmp_path, caplog):
    e, *_, clips = setup(tmp_path, bare=[[treffer(1.8)], [], [treffer(2.9)]])
    run(e, HOLD_FRAMES + 3)
    assert caplog.text.count("nichts ausgelöst") == 1 and "Treffer 2.90" in caplog.text
    assert len(names(clips)) == 1


def test_waiting_hit_is_kept_when_listening_pauses(tmp_path, caplog):
    e, main, _, clips = setup(tmp_path, bare=[[treffer(2.5)]])
    e.ton(FRAME)
    e.zuruecksetzen()
    assert "Treffer 2.50" in caplog.text and len(names(clips)) == 1
    assert len(clips.frames) == 0 and main.zurueckgesetzt == 1


def test_journal_only_writes_no_sound(tmp_path, caplog):
    e, *_, clips = setup(tmp_path, bare=[[treffer(2.5)]], sound=False)
    run(e, HOLD_FRAMES + 2)
    assert "nichts ausgelöst" in caplog.text and names(clips) == []


def test_broken_trial_ends_and_the_wake_word_runs_on(tmp_path, caplog):
    e, _, side, _ = setup(tmp_path, wake=[[], [treffer(4.0)]])
    side.push = lambda samples: 1 / 0
    assert e.ton(FRAME) is None
    assert e.trial is None and "Probe ausgefallen" in caplog.text
    assert e.ton(FRAME)["combined_score"] == 4.0


# --- Loading and switch ------------------------------------------------------------------
class Machine:
    def __init__(self, old=False):
        self.old, self.enrolled, self.streams = old, [], []

    def HarkEngine(self, **kw):
        return self

    def enroll(self, word, **kw):
        if self.old and "s1_threshold_override" in kw:
            raise TypeError("unexpected keyword argument 's1_threshold_override'")
        self.enrolled.append((word, kw))
        return word

    def create_stream(self, targets, on_near_miss=None):
        self.streams.append(targets)
        return FalscherStrom()


def loaded(machine, mode):
    return hark_laden(lambda name: machine, lambda: FalschesNumpy, trial_mode=mode)


def test_trial_gets_a_stream_and_thresholds_of_its_own():
    m = Machine()
    e, error = loaded(m, "an")
    assert error is None and e.trial is not None
    assert m.streams == [["Hey Elektra"], ["Elektra"]]
    kw = m.enrolled[1][1]
    assert (kw["s1_threshold_override"], kw["threshold_override"]) == (-1.2, 1.75)


def test_switched_off_there_is_only_the_wake_word():
    m = Machine()
    e, _ = loaded(m, "aus")
    assert e.trial is None and m.streams == [["Hey Elektra"]]


def test_hark_without_the_override_runs_without_the_trial(caplog):
    e, error = loaded(Machine(old=True), "ton")
    assert error is None and e is not None and e.trial is None
    assert "startet nicht" in caplog.text


@pytest.mark.parametrize("mode, sound", [("an", False), ("ton", True)])
def test_only_ton_records(tmp_path, mode, sound):
    clips = HitClips(tmp_path, True)
    assert (load(Machine(), mode, clips).clips is clips) is sound


@pytest.mark.parametrize(
    "value, mode",
    [(None, "aus"), ("aus", "aus"), ("an", "an"), (" TON ", "ton"), ("ja", "aus")],
)
def test_switch_needs_an_explicit_yes(monkeypatch, caplog, value, mode):
    monkeypatch.delenv("ELEKTRA_TRIAL", raising=False)
    if value is not None:
        monkeypatch.setenv("ELEKTRA_TRIAL", value)
    assert mode_from_environment() == mode
    assert ("geht nicht" in caplog.text) is (value == "ja")


def test_unit_and_installer_use_the_same_folder_for_the_weights():
    """Otherwise the installer loads the weights for nothing and the first start needs the network."""
    unit = (PI / "dienst/kuechen-dienst.service").read_text()
    script = (PI / "install-kiosk.sh").read_text()
    (a,) = re.findall(r"^Environment=HARK_CACHE_DIR=(.+)$", unit, re.MULTILINE)
    (b,) = re.findall(r"^export HARK_CACHE_DIR=(.+)$", script, re.MULTILINE)
    assert a == b.replace("$HOME", "/home/florian")
