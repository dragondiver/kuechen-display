"""Laeuft im Hark-Container. Zaehlt je Ordner und Wort einzeln und als Strom, gibt JSON aus.
Aufruf: hark_json.py <empfindlichkeit> "<Wort1>,<Wort2>" <ordner> [...]   (Ordner relativ zu /aufnahmen)
"""

import glob
import json
import sys
import wave

import numpy as np
from hark import streaming as s

eng = s.HarkEngine(threads=2)
SENS = sys.argv[1]
try:
    SENS = float(SENS)
except ValueError:
    pass
ziele = {
    p: eng.enroll(p, language="de", sensitivity=SENS) for p in sys.argv[2].split(",")
}


def lies(f):
    with wave.open(f) as w:
        assert w.getframerate() == 16000 and w.getnchannels() == 1, f
        roh = w.readframes(w.getnframes())
    return np.frombuffer(roh, dtype=np.int16).astype(np.float32) / 32768


def treffer(a, ziel):
    st = eng.create_stream([ziel])
    h = []
    for i in range(0, len(a), 1280):
        h += list(st.push(a[i : i + 1280]))
    return h + list(st.flush())


aus = []
for ordner in sys.argv[3:]:
    dateien = sorted(glob.glob(f"/aufnahmen/{ordner}/*.wav"))
    ton = [lies(f) for f in dateien]
    for wort, z in ziele.items():
        einzeln = sum(
            bool(
                treffer(
                    np.concatenate(
                        [np.zeros(8000, np.float32), a, np.zeros(24000, np.float32)]
                    ),
                    z,
                )
            )
            for a in ton
        )
        grenzen, t = [], 0.0
        for a in ton:
            grenzen.append((t, t + len(a) / 16000))
            t += len(a) / 16000
        h = (
            treffer(np.concatenate(ton + [np.zeros(32000, np.float32)]), z)
            if ton
            else []
        )
        strom = sum(any(a0 <= d["time"] < a1 + 0.3 for d in h) for a0, a1 in grenzen)
        aus.append(
            {
                "ordner": ordner,
                "wort": wort,
                "n": len(dateien),
                "einzeln": einzeln,
                "strom": strom,
            }
        )
print("JSON" + json.dumps(aus))
