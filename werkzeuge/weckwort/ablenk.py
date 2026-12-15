#!/usr/bin/env python3
"""Misst die Vosk-Grammatik des Küchen-Dienstes (kuechen-display#115): Wie oft würde eine
Aufnahme umblättern, die kein „Weiter“ und kein „Zurück“ enthält, und werden echte Rufe weiter
erkannt? Anleitung: docs/weckwort-probe.md (Tabelle „Welches Werkzeug läuft wo“).

  python ablenk.py ORDNER [ORDNER ...] [--grammatik JSON ...] [--conf 0.0,0.5,0.8]
        [--synthetisch] [--eigene ORDNER] [--aufnahmen PFAD] [--modell PFAD] [--liste]

ORDNER liegt im Aufnahmen-Ordner (Standard ~/weckwort-probe) und enthält .wav-Dateien (16 kHz, mono,
16 Bit), auch in Unterordnern (kanal-0 …). Jede Datei zählt als ein Ruf, der NICHT blättern darf.

--synthetisch erzeugt „Weiter“ und „Zurück“ mit macOS `say` (Stimme Anna, drei Tempi) als Ersatz für
echte Rufe; sie müssen weiter erkannt werden. --eigene ORDNER nimmt echte Rufe: Dateien, deren
Name mit „weiter“ oder „zurueck“ beginnt (weiter-01.wav, zurueck-03.wav).

Die Erkennung läuft wie im Dienst (pi/dienst/weckwort.py): Rahmen zu 60 ms, Ergebnis nur bei
Äußerungsende, danach die Regel `wort_lesen`. Am Ende jeder Datei kommt eine Sekunde Stille, damit
Vosk die Äußerung abschließt. --conf nennt Mindestschwellen für die Sicherheit (0 bis 1) des
schlechtesten Wortes; 0 heißt keine Schwelle.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import wave
from array import array
from pathlib import Path

SKRIPT = Path(__file__).resolve().parent
sys.path.insert(0, str(SKRIPT.parents[1] / "pi" / "dienst"))
import weckwort

VOSK_NAME = "vosk-modell/vosk-model-small-de-0.15"
RATE = 16000
RAHMEN = 960  # 60 ms wie im Dienst
STILLE_S = 1.0
TEMPI = (120, 170, 230)  # Wörter je Minute für `say -r`


def aufnahmen_ordner(angabe: str | None = None) -> Path:
    wert = angabe or os.environ.get("WECKWORT_AUFNAHMEN") or "~/weckwort-probe"
    return Path(wert).expanduser().resolve()


def lies(pfad: Path) -> array:
    with wave.open(str(pfad)) as w:
        if not (
            w.getframerate() == RATE and w.getnchannels() == 1 and w.getsampwidth() == 2
        ):
            sys.exit(f"{pfad}: erwartet 16 kHz, mono, 16 Bit")
        return array("h", w.readframes(w.getnframes()))


def erkennungen(modell, vosk, grammatik: str, proben: array) -> list[tuple[str, float]]:
    """Alle Äußerungen einer Aufnahme als (Text, kleinste Sicherheit der Wörter)."""
    erk = vosk.KaldiRecognizer(modell, RATE, grammatik)
    erk.SetWords(True)
    roh = (proben + array("h", [0] * int(STILLE_S * RATE))).tobytes()
    schritt = RAHMEN * 2
    ergebnisse = []
    for i in range(0, len(roh), schritt):
        if erk.AcceptWaveform(roh[i : i + schritt]):
            ergebnisse.append(json.loads(erk.Result()))
    ergebnisse.append(json.loads(erk.FinalResult()))
    aus = []
    for e in ergebnisse:
        if not e.get("text"):
            continue
        confs = [w["conf"] for w in e.get("result", [])] or [1.0]
        aus.append((e["text"], min(confs)))
    return aus


def blaettert(erkannt: list[tuple[str, float]], schwelle: float) -> set[str]:
    """Welche Wörter (vor/zurueck) der Dienst aus diesen Äußerungen auslösen würde."""
    wörter = set()
    for text, conf in erkannt:
        wort, _ = weckwort.wort_lesen(text)
        if wort and conf >= schwelle:
            wörter.add(wort)
    return wörter


def eigene_rufe(ordner: Path) -> tuple[dict[str, list[Path]], list[str]]:
    """Echte Rufe: weiter*.wav und zurueck*.wav. Alles andere kommt als Name zurück, nicht in die Zählung."""
    rufe: dict[str, list[Path]] = {weckwort.VOR: [], weckwort.ZURUECK: []}
    uebersprungen = []
    for d in sorted(ordner.iterdir()):
        name = d.name.lower()
        if name.endswith(".wav") and name.startswith("weiter"):
            rufe[weckwort.VOR].append(d)
        elif name.endswith(".wav") and name.startswith("zurueck"):
            rufe[weckwort.ZURUECK].append(d)
        else:
            uebersprungen.append(d.name)
    return rufe, uebersprungen


def synthetisch(ziel: Path) -> dict[str, list[Path]]:
    """„Weiter“ und „Zurück“ mit `say`, je Tempo eine Datei, als 16-kHz-mono-WAV."""
    ergebnis: dict[str, list[Path]] = {weckwort.VOR: [], weckwort.ZURUECK: []}
    for wort, name in ((weckwort.VOR, "Weiter"), (weckwort.ZURUECK, "Zurück")):
        for tempo in TEMPI:
            aiff = ziel / f"{wort}-{tempo}.aiff"
            wav = ziel / f"{wort}-{tempo}.wav"
            subprocess.run(
                ["say", "-v", "Anna", "-r", str(tempo), "-o", str(aiff), name],
                check=True,
            )
            subprocess.run(
                ["afconvert", "-f", "WAVE", "-d", "LEI16@16000", "-c", "1", str(aiff), str(wav)],
                check=True,
            )  # fmt: skip
            ergebnis[wort].append(wav)
    return ergebnis


def main() -> None:
    a = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    a.add_argument("ordner", nargs="*")
    a.add_argument("--aufnahmen")
    a.add_argument("--modell")
    a.add_argument(
        "--grammatik",
        action="append",
        help="JSON-Liste der Wörter; mehrfach für einen Vergleich (Standard: die des Dienstes)",
    )
    a.add_argument("--conf", default="0", help="Schwellen, mit Komma getrennt")
    a.add_argument("--synthetisch", action="store_true")
    a.add_argument(
        "--eigene", help="Ordner mit echten Rufen weiter-*.wav, zurueck-*.wav"
    )
    a.add_argument(
        "--liste", action="store_true", help="auch jede Datei mit ihrem Text"
    )
    arg = a.parse_args()

    basis = aufnahmen_ordner(arg.aufnahmen)
    modell_pfad = Path(arg.modell).expanduser() if arg.modell else basis / VOSK_NAME
    import vosk

    vosk.SetLogLevel(-1)
    modell = vosk.Model(str(modell_pfad))
    grammatiken = arg.grammatik or [weckwort.GRAMMATIK]
    schwellen = [float(s) for s in arg.conf.split(",")]

    negativ: dict[str, list[Path]] = {
        o: sorted((basis / o).rglob("*.wav")) for o in arg.ordner
    }
    for o, dateien in negativ.items():
        if not dateien:
            sys.exit(f"Keine .wav in {basis / o}")
    positiv: dict[str, list[Path]] = {weckwort.VOR: [], weckwort.ZURUECK: []}
    with tempfile.TemporaryDirectory() as tmp:
        if arg.synthetisch:
            for w, d in synthetisch(Path(tmp)).items():
                positiv[w] += d
        if arg.eigene:
            rufe, uebersprungen = eigene_rufe(Path(arg.eigene).expanduser())
            for w, d in rufe.items():
                positiv[w] += d
            for name in uebersprungen:
                print(f"übersprungen (Name beginnt nicht mit weiter/zurueck): {name}")
        gelesen = {
            d: lies(d) for ds in [*negativ.values(), *positiv.values()] for d in ds
        }

        for gram in grammatiken:
            print(f"\nGrammatik: `{gram}`\n")
            kopf = ["Ordner", "Dateien"] + [
                f"blättert (conf ≥ {s:g})" for s in schwellen
            ]
            print("| " + " | ".join(kopf) + " |")
            print("|" + "---|" * len(kopf))
            texte: dict[Path, list[tuple[str, float]]] = {}
            for d, p in gelesen.items():
                texte[d] = erkennungen(modell, vosk, gram, p)
            for o, dateien in negativ.items():
                zeile = [o, str(len(dateien))]
                for s in schwellen:
                    zeile.append(
                        str(sum(bool(blaettert(texte[d], s)) for d in dateien))
                    )
                print("| " + " | ".join(zeile) + " |")
            for w, dateien in positiv.items():
                if not dateien:
                    continue
                zeile = [f"Ruf „{w}“ (soll erkannt werden)", str(len(dateien))]
                for s in schwellen:
                    zeile.append(
                        f"{sum(blaettert(texte[d], s) == {w} for d in dateien)} erkannt"
                    )
                print("| " + " | ".join(zeile) + " |")
            if arg.liste:
                for d, t in texte.items():
                    print(f"  {d.name}: {t}")


if __name__ == "__main__":
    main()
