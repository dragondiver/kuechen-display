"""Hark live am XVF3800: liest sechs Kanaele mit arecord, gibt einen davon an Hark.
Vor jedem Ruf kommt ein Ton (wie bei weckwort_probe.py rufe), nach einem Treffer ein hoeherer Doppelton.
Aufruf: hark_live.py [--kanal 1] [--anzahl 10] [--abstand 5] [--wort "Hey Elektra"]
Der Kuechen-Dienst muss dafuer angehalten sein (hark_live.sh macht das).
"""

import argparse
import math
import os
import subprocess
import tempfile
import time
import wave
from array import array

import numpy as np

a = argparse.ArgumentParser()
a.add_argument("--kanal", type=int, default=1)
a.add_argument("--anzahl", type=int, default=10)
a.add_argument(
    "--abstand", type=float, default=5.0, help="Sekunden zwischen den Toenen"
)
a.add_argument("--wort", default="Hey Elektra")
a.add_argument(
    "--frei",
    type=int,
    default=0,
    metavar="SEKUNDEN",
    help="ganz ohne Toene so lange zuhoeren; selbst rufen und mitzaehlen",
)
a.add_argument(
    "--mitschnitt",
    default="",
    metavar="DATEI.wav",
    help="mit --frei: alle sechs Kanaele nebenher als WAV sichern",
)
a.add_argument(
    "--ohne-ruhe-reset", action="store_true", help="Strom in Ruhe nicht zuruecksetzen"
)
a.add_argument(
    "--takt",
    type=float,
    default=0,
    metavar="SEKUNDEN",
    help="mit --frei: alle so viele Sekunden ein Startton",
)
a.add_argument(
    "--kein-doppelton",
    action="store_true",
    help="nach einem Treffer keinen Ton spielen",
)
a.add_argument(
    "--ohne-reset",
    action="store_true",
    help="Strom nach einem Treffer nicht zuruecksetzen (Verhalten vom ersten Lauf)",
)
arg = a.parse_args()


def ton(name, hertz, teile):
    pfad = os.path.join(tempfile.gettempdir(), name)
    p = array("h")
    for _ in range(teile):
        p.extend(
            int(9000 * math.sin(2 * math.pi * hertz * n / 16000)) for n in range(2400)
        )
        p.extend([0] * 1200)
    with wave.open(pfad, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(p.tobytes())
    return pfad


RUF, JA = ton("hark-ruf.wav", 880, 1), ton("hark-ja.wav", 1320, 2)
spiel = lambda pfad: subprocess.Popen(["pw-play", pfad], stderr=subprocess.DEVNULL)

from hark import streaming as s

eng = s.HarkEngine(threads=2)
z = eng.enroll(arg.wort, language="de")
fast = []
st = eng.create_stream([z], on_near_miss=fast.append)
if arg.frei:
    p = subprocess.Popen(
        [
            "arecord",
            "-q",
            "-D",
            "hw:CARD=L16K6Ch,DEV=0",
            "-f",
            "S16_LE",
            "-r",
            "16000",
            "-c",
            "6",
            "-d",
            str(arg.frei),
            "-t",
            "raw",
        ],
        stdout=subprocess.PIPE,
    )
    print(
        f"Hoere {arg.frei} s auf Kanal {arg.kanal}"
        + (
            f", Startton alle {arg.takt:g} s. Nach jedem Ton einmal „{arg.wort}“ sagen."
            if arg.takt
            else f", ohne Toene. „{arg.wort}“ rufen und mitzaehlen."
        ),
        flush=True,
    )
    n, gelesen, c0 = 0, 0, time.process_time()
    pegel, still, resets, toene = [], 0, 0, 0
    mit = None
    if arg.mitschnitt:
        mit = wave.open(arg.mitschnitt, "wb")  # noqa: SIM115  (bleibt über die Schleife offen)
        mit.setnchannels(6)
        mit.setsampwidth(2)
        mit.setframerate(16000)
    while True:
        roh = p.stdout.read(1280 * 6 * 2)
        if len(roh) < 1280 * 6 * 2:
            break
        gelesen += 1280
        if (
            arg.takt
            and gelesen / 16000 >= 2 + toene * arg.takt
            and gelesen / 16000 < arg.frei - 4
        ):
            toene += 1
            spiel(RUF)
            print(f"Ton {toene} bei {gelesen / 16000:.0f} s", flush=True)
        if mit:
            mit.writeframes(roh)
        x = (
            np.frombuffer(roh, dtype=np.int16)[arg.kanal :: 6].astype(np.float32)
            / 32768
        )
        treffer = list(st.push(x))
        if treffer and not arg.ohne_reset:
            st.reset()
            still = 0
        # Hark v0.4 wird nach einigen Sekunden Ruhe taub (kuechen-display#111): in Ruhe alle 2 s zuruecksetzen.
        pegel.append(float(np.sqrt((x**2).mean())))
        del pegel[:-125]
        boden = sorted(pegel)[len(pegel) // 10]
        still = still + 1 if pegel[-1] < 4 * boden else 0
        if not arg.ohne_ruhe_reset and still >= 25 and not st.pending:
            st.reset()
            still = 0
            resets += 1
        for d in treffer:
            n += 1
            print(
                f"{n}. Treffer bei {gelesen / 16000:.0f} s, Wert {d['combined_score']:.2f}",
                flush=True,
            )
        for d in fast:
            print(
                f"   fast bei {gelesen / 16000:.0f} s: {d['combined_score']:.2f}",
                flush=True,
            )
        fast.clear()
    if mit:
        mit.close()
        print(f"Mitschnitt: {arg.mitschnitt}")
    print(f"{resets} Resets in Ruhe")
    print(
        f"{n} Treffer in {gelesen / 16000:.0f} s, Kanal {arg.kanal}, CPU {100 * (time.process_time() - c0) / max(1, gelesen / 16000):.0f} % eines Kerns"
    )
    raise SystemExit
dauer = int(arg.anzahl * arg.abstand + 2)
p = subprocess.Popen(
    [
        "arecord",
        "-q",
        "-D",
        "hw:CARD=L16K6Ch,DEV=0",
        "-f",
        "S16_LE",
        "-r",
        "16000",
        "-c",
        "6",
        "-d",
        str(dauer),
        "-t",
        "raw",
    ],
    stdout=subprocess.PIPE,
)
print(
    f"{arg.anzahl} Rufe auf Kanal {arg.kanal}. Nach jedem Ton einmal „{arg.wort}“ sagen. Hoher Doppelton = erkannt.",
    flush=True,
)
gelesen, ruf, erkannt, c0 = 0, 0, set(), time.process_time()
while True:
    jetzt = gelesen / 16000
    if ruf < arg.anzahl and jetzt >= ruf * arg.abstand + 1:
        if ruf:
            print(
                "erkannt"
                if ruf in erkannt
                else (
                    "nicht erkannt"
                    + (
                        f" (fast: {max(d['combined_score'] for d in fast):.2f})"
                        if fast
                        else ""
                    )
                ),
                flush=True,
            )
        ruf += 1
        fast.clear()
        spiel(RUF)
        print(f"Ruf {ruf}/{arg.anzahl} … ", end="", flush=True)
    roh = p.stdout.read(1280 * 6 * 2)
    if len(roh) < 1280 * 6 * 2:
        break
    gelesen += 1280
    x = np.frombuffer(roh, dtype=np.int16)[arg.kanal :: 6].astype(np.float32) / 32768
    treffer = list(st.push(x))
    if treffer and not arg.ohne_reset:
        st.reset()  # ohne Reset ueberhoert Hark v0.4 die naechsten Rufe (kuechen-display#111)
    for d in treffer:
        if ruf and ruf not in erkannt:
            erkannt.add(ruf)
            arg.kein_doppelton or spiel(JA)
            print(f"[Wert {d['combined_score']:.2f}] ", end="", flush=True)
        else:
            print(f"[zweiter Treffer {d['combined_score']:.2f}] ", end="", flush=True)
if ruf:
    print("erkannt" if ruf in erkannt else "nicht erkannt")
print(
    f"{len(erkannt)} von {arg.anzahl} erkannt, Kanal {arg.kanal}, CPU {100 * (time.process_time() - c0) / max(1, gelesen / 16000):.0f} % eines Kerns"
)
