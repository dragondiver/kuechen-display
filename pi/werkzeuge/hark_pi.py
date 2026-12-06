"""Hark (v0.4 oder v0.5, je nach venv) auf dem Pi: zaehlt Ordner einzeln und als Strom, misst Rechenzeit und Speicher.
Aufruf: hark_pi.py "<Wort>" <ordner> [...]
"""

import glob
import resource
import sys
import time
import wave

import numpy as np

t0 = time.perf_counter()
from hark import streaming as s

eng = s.HarkEngine(threads=2)
z = eng.enroll(sys.argv[1], language="de")
print(
    f"Laden: {time.perf_counter() - t0:.1f} s, Version {__import__('importlib.metadata').metadata.version('hark-ww')}"
)


def lies(f):
    with wave.open(f) as w:
        roh = w.readframes(w.getnframes())
    return np.frombuffer(roh, dtype=np.int16).astype(np.float32) / 32768


def lauf(a):
    st = eng.create_stream([z])
    h = []
    laengste = 0.0
    for i in range(0, len(a), 1280):
        t = time.perf_counter()
        h += list(st.push(a[i : i + 1280]))
        laengste = max(laengste, time.perf_counter() - t)
    return h + list(st.flush()), laengste


for ordner in sys.argv[2:]:
    ton = [lies(f) for f in sorted(glob.glob(ordner + "/*.wav"))]
    einzeln = sum(
        bool(
            lauf(
                np.concatenate(
                    [np.zeros(8000, np.float32), a, np.zeros(24000, np.float32)]
                )
            )[0]
        )
        for a in ton
    )
    alles = np.concatenate(ton + [np.zeros(32000, np.float32)])
    w0, c0 = time.perf_counter(), time.process_time()
    h, laengste = lauf(alles)
    wand, cpu = time.perf_counter() - w0, time.process_time() - c0
    grenzen, t = [], 0.0
    for a in ton:
        grenzen.append((t, t + len(a) / 16000))
        t += len(a) / 16000
    strom = sum(any(a0 <= d["time"] < a1 + 0.3 for d in h) for a0, a1 in grenzen)
    sek = len(alles) / 16000
    print(
        f"{ordner}: einzeln {einzeln}/{len(ton)}, Strom {strom}/{len(ton)} | {sek:.0f} s Ton in {wand:.1f} s, CPU {100 * cpu / sek:.0f} % eines Kerns, laengster 80-ms-Schritt {1000 * laengste:.0f} ms"
    )

# Ruhe: 60 s leises Rauschen, nur erste Stufe
ruhe = (np.random.default_rng(1).standard_normal(16000 * 60) * 0.001).astype(np.float32)
w0, c0 = time.perf_counter(), time.process_time()
h, laengste = lauf(ruhe)
print(
    f"Ruhe 60 s: {len(h)} Treffer, CPU {100 * (time.process_time() - c0) / 60:.0f} % eines Kerns, laengster Schritt {1000 * laengste:.0f} ms"
)
print(
    f"Speicher (max RSS): {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.0f} MB"
)
