"""pi/push.sh: arguments, and nothing reaches the Pi after a typo.
ssh and rsync are stand-ins on the PATH that only write down their arguments."""

import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent / "push.sh"
STUB = '#!/bin/sh\necho "$(basename "$0") $*" >> "$LOG"\n'


def run(tmp_path, *args, **env):
    for name in ("ssh", "rsync", "uv", "sleep"):
        stub = tmp_path / name
        stub.write_text(STUB)
        stub.chmod(0o755)
    log = tmp_path / "log"
    log.write_text("")
    clean = {
        k: v
        for k, v in os.environ.items()
        if k not in ("ZIEL", "PFAD", "NUR_ZEIGEN", "KIOSK_ZUSATZ")
    }
    result = subprocess.run(
        ["bash", str(SCRIPT), *args],
        env=clean
        | {"PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}", "LOG": str(log)}
        | env,
        check=False,
        capture_output=True,
        text=True,
        timeout=60,
    )
    calls = log.read_text().splitlines()
    return (
        result,
        [c for c in calls if c.startswith("ssh ")],
        [c for c in calls if c.startswith("rsync ")],
    )


@pytest.mark.parametrize(
    "args, env", [(("--nur-zeigen",), {}), ((), {"NUR_ZEIGEN": "1"})]
)
def test_show_only_never_writes(tmp_path, args, env):
    result, ssh, rsync = run(tmp_path, *args, **env)
    assert result.returncode == 0, result.stderr
    assert ssh == []
    assert rsync and all("--dry-run" in call for call in rsync)
    assert "Nichts geändert" in result.stdout


def test_plain_call_deploys_to_the_kitchen_display(tmp_path):
    result, ssh, rsync = run(tmp_path)
    assert result.returncode == 0, result.stderr
    assert any("install-kiosk.sh" in call for call in ssh)
    assert rsync and all(
        " kuechen-display.local:" in call and "--dry-run" not in call for call in rsync
    )


def test_ziel_argument_wins_over_the_variable(tmp_path):
    result, ssh, rsync = run(tmp_path, "--ziel", "other.invalid", ZIEL="wrong.invalid")
    assert result.returncode == 0, result.stderr
    assert all("other.invalid" in call for call in ssh + rsync)
    assert not any("wrong.invalid" in call for call in ssh + rsync)


@pytest.mark.parametrize(
    "args", [("--nurzeigen",), ("--ziel",), ("--ziel", "--nur-zeigen"), ("x",)]
)
def test_wrong_arguments_stop_before_anything_runs(tmp_path, args):
    result, ssh, rsync = run(tmp_path, *args)
    assert result.returncode == 2
    assert ssh == rsync == []
