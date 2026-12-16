"""Die Datei wecker.wav im Repo ist die Ausgabe von wecker_erzeugen.py (Herkunft siehe README.md)."""

import wave
from pathlib import Path

import wecker_erzeugen

ORDNER = Path(__file__).parent


def test_die_datei_im_repo_ist_reproduzierbar(tmp_path):
    neu = tmp_path / "wecker.wav"
    wecker_erzeugen.schreiben(neu)
    assert neu.read_bytes() == (ORDNER / "wecker.wav").read_bytes()


def test_format_mono_16_bit_16_khz_und_gruppe_von_vier_toenen():
    with wave.open(str(ORDNER / "wecker.wav"), "rb") as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, 16000)
        assert abs(w.getnframes() / 16000 - 1.5) < 0.01
        roh = w.readframes(w.getnframes())
    proben = [
        int.from_bytes(roh[i : i + 2], "little", signed=True)
        for i in range(0, len(roh), 2)
    ]
    laut = [abs(p) > 3000 for p in proben]
    # Jeder Piep schwingt durch Null; gezählt werden Pausen von mindestens 20 ms zwischen lauten Stellen.
    pausen = 0
    still = 0
    gesehen = False
    for l in laut:
        if l:
            if gesehen and still >= 320:
                pausen += 1
            gesehen, still = True, 0
        else:
            still += 1
    assert pausen == 3  # vier Töne = drei Lücken dazwischen
    assert max(abs(p) for p in proben) < 32767 * 0.5
