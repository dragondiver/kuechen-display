#!/usr/bin/env python3
"""Zählt Aufnahme-Ordner der Weckwort-Probe (kuechen-display#111) mit Hark, Vosk und
openWakeWord und gibt eine Markdown-Tabelle aus. Anleitung: docs/weckwort-probe.md

  python zaehle.py ORDNER [ORDNER ...] [--hark "Hey Elektra,Elektra"] [--vosk "hey electra"]
        [--oww alexa|PFAD.onnx] [--schwelle 0.5] [--stufe balanced] [--hark-version v5|v4]
        [--aufnahmen PFAD]

ORDNER liegt im Aufnahmen-Ordner (Standard ~/weckwort-probe, anders mit --aufnahmen oder der
Umgebungsvariable WECKWORT_AUFNAHMEN). Hat er Unterordner kanal-0 … kanal-5 (rufe --alle-kanaele),
gibt es eine Zeile je Kanal, sonst eine Zeile für den Ordner.

Spalten: Hark (Standard v0.5, --hark-version v4 für den alten Stand) einzeln (neuer Strom je Datei,
0,5 s Nullen davor) und als Strom (alle Dateien hintereinander, die strengere Zählweise); Vosk
unverändert und auf -6 dB Spitze angehoben (Treffer = Text ist genau das Wort); openWakeWord ab der
Schwelle, ebenfalls unverändert und angehoben.

Hark läuft in Docker ohne Netz (Colima: colima start). Der Aufnahmen-Ordner und der Ordner dieses
Skripts liegen im Container nur lesbar. Beide müssen unter $HOME liegen, sonst sieht Colima sie nicht.
Mit --hark "" oder --vosk "" fällt der Erkenner weg.
Vosk und openWakeWord brauchen ein venv mit den Paketen (Anleitung: docs/weckwort-probe.md).
"""

import argparse
import glob
import json
import os
import subprocess
import sys
import wave
from array import array
from pathlib import Path

SKRIPT = Path(__file__).resolve().parent
# weckwort_probe.py (Erkenner für openWakeWord) liegt im Repo bei den Pi-Werkzeugen.
PI_WERKZEUGE = SKRIPT.parents[1] / "pi" / "werkzeuge"
VOSK_NAME = "vosk-modell/vosk-model-small-de-0.15"
# Hark-Versionen: lokal getaggte Images, je eigenes Volume für die Gewichte
HARK = {"v4": ("hark:v0.4.0", "hark-data-v4"), "v5": ("hark:v0.5.0", "hark-data-v5")}


def aufnahmen_ordner(angabe: str | None = None) -> Path:
    """--aufnahmen vor WECKWORT_AUFNAHMEN vor ~/weckwort-probe."""
    wert = angabe or os.environ.get("WECKWORT_AUFNAHMEN") or "~/weckwort-probe"
    return Path(wert).expanduser().resolve()


def zeilen_finden(ordner: list[str], basis: Path) -> list[str]:
    """Je Ordner die Unterordner kanal-0 … kanal-9, sonst der Ordner selbst.

    Die Namen bleiben relativ zu `basis`; so sieht sie auch der Container.
    Ein Ordner ohne .wav ist ein Fehler.
    """
    zeilen = []
    for o in ordner:
        pfad = Path(o.rstrip("/") or "/")
        if pfad.is_absolute():
            try:
                pfad = pfad.resolve().relative_to(basis)
            except ValueError:
                sys.exit(f"{o} liegt nicht unter dem Aufnahmen-Ordner {basis}")
        o = str(pfad)
        kanaele = sorted(
            str(p.relative_to(basis))
            for p in (basis / o).glob("kanal-[0-9]")
            if p.is_dir()
        )
        zeilen += kanaele or [o]
    for z in zeilen:
        if not list((basis / z).glob("*.wav")):
            sys.exit(f"Keine .wav in {basis / z}")
    return zeilen


def lies(f) -> array:
    """Eine WAV-Datei als PCM16-Proben. Erwartet 16 kHz, mono, 16 Bit, sonst Abbruch mit Meldung."""
    with wave.open(str(f)) as w:
        if not (
            w.getframerate() == 16000
            and w.getnchannels() == 1
            and w.getsampwidth() == 2
        ):
            sys.exit(f"{f}: erwartet 16 kHz, mono, 16 Bit")
        return array("h", w.readframes(w.getnframes()))


def angehoben(p: array) -> array:
    """Auf -6 dB Spitze verstärkt (Verstärkung auch nach unten)."""
    spitze = max(1, max((abs(x) for x in p), default=1))
    g = 32768 * 10 ** (-6 / 20) / spitze
    return array("h", (max(-32768, min(32767, int(x * g))) for x in p))


def hark(basis: Path, ordner, woerter, stufe, version):
    image, volume = HARK[version]
    lauf = subprocess.run(
        [
            "docker", "run", "--rm", "--network", "none", "--entrypoint", "python",
            "-v", f"{volume}:/data",
            "-v", f"{basis}:/aufnahmen:ro",
            "-v", f"{SKRIPT}:/skript:ro",
            image, "/skript/hark_json.py", stufe, woerter, *ordner,
        ],
        check=False,
        capture_output=True,
        text=True,
    )  # fmt: skip
    zeile = [z for z in lauf.stdout.splitlines() if z.startswith("JSON")]
    if not zeile:
        sys.exit("Hark lief nicht (colima start?):\n" + lauf.stderr[-600:])
    return {(e["ordner"], e["wort"]): e for e in json.loads(zeile[0][4:])}


def main():
    a = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    a.add_argument("ordner", nargs="+")
    a.add_argument(
        "--aufnahmen", help="Ordner mit den Aufnahmen (Standard ~/weckwort-probe)"
    )
    a.add_argument("--hark", default="Hey Elektra")
    a.add_argument("--vosk", default="hey electra")
    a.add_argument("--vosk-modell", help=f"Standard: <aufnahmen>/{VOSK_NAME}")
    a.add_argument("--oww", default="")
    a.add_argument(
        "--oww-modelle",
        help="Ordner der fertigen Modelle (Standard: im venv unter <aufnahmen>)",
    )
    a.add_argument("--schwelle", type=float, default=0.5)
    a.add_argument("--stufe", default="balanced")
    a.add_argument("--hark-version", default="v5", choices=sorted(HARK))
    arg = a.parse_args()

    basis = aufnahmen_ordner(arg.aufnahmen)
    if not basis.is_dir():
        sys.exit(
            f"Aufnahmen-Ordner fehlt: {basis} (--aufnahmen oder WECKWORT_AUFNAHMEN)"
        )
    os.chdir(basis)

    zeilen = zeilen_finden(arg.ordner, basis)
    ton = {z: [lies(f) for f in sorted(glob.glob(f"{z}/*.wav"))] for z in zeilen}

    kopf, spalten = ["Ordner", "Rufe"], {z: [z, str(len(ton[z]))] for z in zeilen}

    woerter = [w.strip() for w in arg.hark.split(",") if w.strip()]
    if woerter:
        erg = hark(basis, zeilen, ",".join(woerter), arg.stufe, arg.hark_version)
        for w in woerter:
            kopf += [
                f"Hark {arg.hark_version} „{w}“ einzeln",
                f"Hark {arg.hark_version} „{w}“ Strom",
            ]
            for z in zeilen:
                e = erg[(z, w)]
                spalten[z] += [str(e["einzeln"]), str(e["strom"])]

    if arg.vosk:
        import vosk

        vosk.SetLogLevel(-1)
        modell = vosk.Model(
            str(
                Path(arg.vosk_modell).expanduser()
                if arg.vosk_modell
                else basis / VOSK_NAME
            )
        )
        gram = json.dumps(sorted({arg.vosk, arg.vosk.split()[-1], "weiter", "[unk]"}))

        def text(p):
            r = vosk.KaldiRecognizer(modell, 16000, gram)
            r.AcceptWaveform(p.tobytes())
            return json.loads(r.FinalResult())["text"]

        kopf += [f"Vosk „{arg.vosk}“", "Vosk angehoben", "davon „weiter“ gehört"]
        for z in zeilen:
            roh = [text(p) for p in ton[z]]
            laut = [text(angehoben(p)) for p in ton[z]]
            spalten[z] += [
                str(sum(t == arg.vosk for t in roh)),
                str(sum(t == arg.vosk for t in laut)),
                str(sum("weiter" in t for t in laut)),
            ]

    if arg.oww:
        sys.path.insert(0, str(PI_WERKZEUGE))
        from weckwort_probe import NACHLAUF_S, Erkenner

        if arg.oww.endswith(".onnx"):
            pfad = Path(arg.oww)
        else:
            if arg.oww_modelle:
                modelle = Path(arg.oww_modelle).expanduser()
            else:
                gefunden = sorted(
                    basis.glob(
                        "venv/lib/python3*/site-packages/openwakeword/resources/models"
                    )
                )
                if not gefunden:
                    sys.exit(
                        "Keine fertigen openWakeWord-Modelle im venv; --oww-modelle oder --oww PFAD.onnx"
                    )
                modelle = gefunden[-1]
            pfad = modelle / f"{arg.oww}_v0.1.onnx"
        erk = Erkenner(pfad)
        kopf += [
            f"openWakeWord {pfad.stem} ab {arg.schwelle}",
            "openWakeWord angehoben",
        ]
        for z in zeilen:
            # wie weckwort_probe.py zaehlen: Stille anhängen, der Erkenner meldet mit Verzug
            nach = array("h", [0] * int(NACHLAUF_S * 16000))
            spalten[z] += [
                str(
                    sum(
                        max(erk.werte(q + nach), default=0) >= arg.schwelle
                        for q in reihe
                    )
                )
                for reihe in (ton[z], [angehoben(p) for p in ton[z]])
            ]

    print("| " + " | ".join(kopf) + " |")
    print("|" + "---|" * len(kopf))
    for z in zeilen:
        print("| " + " | ".join(spalten[z]) + " |")


if __name__ == "__main__":
    main()
