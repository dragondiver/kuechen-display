"""Prüft die Chromium-Richtlinie des Kiosks und die Startflags (#186)."""

import json
import re
from pathlib import Path

KIOSK = Path(__file__).resolve().parent
START = KIOSK.parent / "kiosk-start.sh"


def test_richtlinie_ist_gueltiges_json_und_sperrt_die_kamera():
    daten = json.loads((KIOSK / "chromium-richtlinie.json").read_text())
    assert daten["VideoCaptureAllowed"] is False


def test_richtlinie_laesst_das_mikrofon_in_ruhe():
    # Das Mikrofon liest der Küchen-Dienst selbst über ALSA; die Richtlinie ändert hier nichts.
    daten = json.loads((KIOSK / "chromium-richtlinie.json").read_text())
    assert "AudioCaptureAllowed" not in daten


def test_start_hat_genau_einen_disable_features_schalter_mit_beiden_features():
    # Chromium wertet nur den letzten --disable-features aus, ein zweiter Schalter hebt den ersten auf.
    schalter = re.findall(r"--disable-features=(\S+)", START.read_text())
    assert len(schalter) == 1
    assert set(schalter[0].split(",")) == {"Translate", "WebRtcPipeWireCamera"}
