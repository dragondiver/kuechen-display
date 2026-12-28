"""Regeln der Kiosk-Seite (pi/kiosk/regeln.js): Alter von Wetter und Terminen (#50), langer Druck (#82).

Die Regel steht in JavaScript, damit die Seite sie nutzt; geprüft wird sie hier mit Node (auf
dem Mac und in GitHub Actions vorhanden, sonst übersprungen)."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

REGELN = Path(__file__).parents[1] / "kiosk" / "regeln.js"
JETZT = 1_800_000_000  # Unix-Sekunden

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="kein node")


def ist_alt(stand, jetzt_s):
    skript = (
        f"const r = require({json.dumps(str(REGELN))});"
        f"console.log(JSON.stringify(r.istAlt({json.dumps(stand)}, {jetzt_s * 1000})));"
    )
    aus = subprocess.run(
        ["node", "-e", skript], capture_output=True, text=True, check=True
    )
    return json.loads(aus.stdout)


def test_frisch_ist_nicht_blass():
    assert ist_alt(JETZT - 60, JETZT) is False


def test_genau_eine_stunde_ist_noch_frisch():
    assert ist_alt(JETZT - 3600, JETZT) is False


def test_eine_sekunde_mehr_als_eine_stunde_ist_blass():
    assert ist_alt(JETZT - 3601, JETZT) is True


def test_viel_aelter_ist_blass():
    assert ist_alt(JETZT - 6 * 3600, JETZT) is True


@pytest.mark.parametrize("stand", [0, None])
def test_ohne_stand_gibt_es_nichts_zu_verblassen(stand):
    assert ist_alt(stand, JETZT) is False


def lang(dauer_ms, weg_px):
    skript = (
        f"const r = require({json.dumps(str(REGELN))});"
        f"console.log(JSON.stringify(r.langerDruck({dauer_ms}, {weg_px})));"
    )
    aus = subprocess.run(
        ["node", "-e", skript], capture_output=True, text=True, check=True
    )
    return json.loads(aus.stdout)


@pytest.mark.parametrize(
    "dauer_ms,weg_px,erwartet",
    [
        (800, 0, True),  # genau 0,8 s zählt
        (1500, 12, True),  # kleines Wackeln ist erlaubt
        (799, 0, False),  # ein Tippen oder ein kurzer Halt
        (300, 0, False),
        (900, 13, False),  # Wischen oder Rollen
        (900, 80, False),
    ],
)
def test_langer_druck_braucht_zeit_und_ruhe(dauer_ms, weg_px, erwartet):
    assert lang(dauer_ms, weg_px) is erwartet


def uebernehmen(eigen_aktiv, jetzt_ms, schutz_bis_ms):
    skript = (
        f"const r = require({json.dumps(str(REGELN))});"
        f"console.log(JSON.stringify(r.standUebernehmen({json.dumps(eigen_aktiv)}, {jetzt_ms}, {schutz_bis_ms})));"
    )
    aus = subprocess.run(
        ["node", "-e", skript], capture_output=True, text=True, check=True
    )
    return json.loads(aus.stdout)


@pytest.mark.parametrize(
    "eigen,jetzt,bis,erwartet",
    [
        (False, 5000, 0, True),  # Ruhe: dem Dienst glauben
        (True, 5000, 0, False),  # Finger liegt oder Senden steht aus
        (False, 5000, 5001, False),  # kurz nach dem Loslassen
        (False, 5001, 5001, True),  # Schutzzeit genau um
    ],
)
def test_schieber_folgt_dem_stand_nur_in_ruhe(eigen, jetzt, bis, erwartet):
    assert uebernehmen(eigen, jetzt, bis) is erwartet


def diktat(msg, zuvor=0):
    skript = (
        f"const r = require({json.dumps(str(REGELN))});"
        f"console.log(JSON.stringify(r.diktatAnsicht({json.dumps(msg)}, {zuvor})));"
    )
    aus = subprocess.run(
        ["node", "-e", skript], capture_output=True, text=True, check=True
    )
    return json.loads(aus.stdout)


def test_diktat_laeuft_ohne_posten_zeigt_hinweis():
    a = diktat({"zustand": "laeuft", "posten": [], "weggelassen": []})
    assert a["kopf"] == "Diktat läuft"
    assert a["posten"] == []
    assert a["hinweis"] != ""
    assert a["dauerMs"] is None


def test_diktat_laeuft_zeigt_die_wachsende_liste_mit_menge_und_einheit():
    a = diktat(
        {
            "zustand": "laeuft",
            "posten": [
                {"name": "Hafermilch", "menge": 2, "einheit": "l", "unklar": False},
                {"name": "Mehl", "menge": 1.5, "einheit": "kg", "unklar": False},
            ],
            "weggelassen": [],
        }
    )
    assert [(p["name"], p["menge"]) for p in a["posten"]] == [
        ("Hafermilch", "2 l"),
        ("Mehl", "1,5 kg"),
    ]
    assert a["hinweis"] == ""


def test_diktat_unklare_menge_wird_so_genannt():
    a = diktat(
        {
            "zustand": "laeuft",
            "posten": [
                {"name": "Nudeln", "menge": 1, "einheit": "Stück", "unklar": True}
            ],
        }
    )
    assert a["posten"] == [{"name": "Nudeln", "menge": "Menge unklar", "unklar": True}]


def test_diktat_wartet_fragt_nach_und_zeigt_weggelassenes():
    a = diktat(
        {
            "zustand": "wartet",
            "posten": [
                {"name": "Butter", "menge": 250, "einheit": "g", "unklar": False}
            ],
            "weggelassen": ["ähm, noch was"],
        }
    )
    assert a["kopf"] == "Stimmt die Liste?"
    assert a["weggelassen"] == ["ähm, noch was"]
    assert a["dauerMs"] is None


@pytest.mark.parametrize(
    "grund,zuvor,kopf",
    [
        ("eingetragen", 3, "3 Posten auf der Liste"),
        ("eingetragen", 1, "1 Posten auf der Liste"),
        ("eingetragen", 0, "Auf der Liste"),
        ("verworfen", 3, "Verworfen"),
        ("leer", 0, "Nichts verstanden"),
        ("fehler", 2, "Das hat nicht geklappt"),
    ],
)
def test_diktat_zu_zeigt_das_ergebnis_kurz_ohne_liste(grund, zuvor, kopf):
    a = diktat({"zustand": "zu", "posten": [], "grund": grund}, zuvor)
    assert a["kopf"] == kopf
    assert a["posten"] == []
    assert 0 < a["dauerMs"] <= 5000


@pytest.mark.parametrize(
    "msg",
    [
        {"zustand": "zu", "grund": "abgebrochen"},  # Gerät schläft: gleich weg
        {"zustand": "zu"},
        {"zustand": "tanzen"},
        {},
        None,
    ],
)
def test_diktat_ohne_anzuzeigendes_ist_weg(msg):
    assert diktat(msg) is None


def test_diktat_posten_ohne_namen_werden_uebergangen():
    a = diktat({"zustand": "laeuft", "posten": [{"menge": 1}, None, {"name": ""}]})
    assert a["posten"] == []


@pytest.mark.parametrize(
    "amount,unit,shown",
    [
        (2, "stueck", "2"),
        (1, "stueck", "1"),
        (1, "prise", "1 Prise"),
        (2, "prise", "2 Prisen"),
        (1, "dose", "1 Dose"),
        (2, "dose", "2 Dosen"),
        (1, "packung", "1 Packung"),
        (3, "packung", "3 Packungen"),
        (1, "zweig", "1 Zweig"),
        (3, "zweig", "3 Zweige"),
        (1, "stiel", "1 Stiel"),
        (2, "stiel", "2 Stiele"),
        (1.5, "dose", "1,5 Dosen"),
        (0.5, "packung", "0,5 Packungen"),
        (1.001, "dose", "1 Dose"),  # the shown number decides
        (1, "el", "1 EL"),
        (2, "tl", "2 TL"),
        (1, "bund", "1 Bund"),
        (2, "bund", "2 Bund"),
        (1, "handvoll", "1 Handvoll"),
        (2, "handvoll", "2 Handvoll"),
        (250, "g", "250 g"),
        (2, "kg", "2 kg"),
        (200, "ml", "200 ml"),
        (1, "l", "1 l"),
        (2, "becher", "2 becher"),
        (2, "constructor", "2 constructor"),
        (None, "dose", "Dose"),
        (None, "stueck", ""),
        (2, None, "2"),
        (None, None, ""),
    ],
)
def test_dictation_shows_readable_units(amount, unit, shown):
    a = diktat(
        {
            "zustand": "laeuft",
            "posten": [{"name": "Basil", "menge": amount, "einheit": unit}],
        }
    )
    assert a["posten"][0]["menge"] == shown


def test_dictation_unclear_amount_wins_over_the_unit():
    a = diktat(
        {
            "zustand": "laeuft",
            "posten": [
                {"name": "Basil", "menge": 1, "einheit": "stueck", "unklar": True}
            ],
        }
    )
    assert a["posten"][0]["menge"] == "Menge unklar"


def naechste_seite(index, richtung):
    skript = (
        f"const r = require({json.dumps(str(REGELN))});"
        f"console.log(JSON.stringify(r.naechsteSeite({index}, {json.dumps(richtung)})));"
    )
    aus = subprocess.run(
        ["node", "-e", skript], capture_output=True, text=True, check=True
    )
    return json.loads(aus.stdout)


def test_blaettern_heute_vor_ist_morgen():
    assert naechste_seite(1, "vor") == {"ziel": 2}


def test_blaettern_morgen_vor_ist_letzte_seite():
    assert naechste_seite(2, "vor") == {"fehler": "letzte Seite"}


def test_blaettern_heute_zurueck_sind_die_apps():
    assert naechste_seite(1, "zurueck") == {"ziel": 0}


def test_blaettern_apps_vor_ist_heute():
    assert naechste_seite(0, "vor") == {"ziel": 1}


def test_blaettern_apps_zurueck_ist_erste_seite():
    assert naechste_seite(0, "zurueck") == {"fehler": "erste Seite"}


def test_blaettern_unbekannte_richtung():
    assert "fehler" in naechste_seite(1, "seitwaerts")
