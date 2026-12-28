"""Skript der Kiosk-Seite (pi/kiosk/index.html, #204): Ein Stück daraus läuft mit Node gegen ein
Minimal-DOM, ohne Browser."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

HTML = (Path(__file__).parents[1] / "kiosk" / "index.html").read_text(encoding="utf-8")

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="kein node")


def node(skript, zone="Europe/Berlin"):
    aus = subprocess.run(
        ["node", "-e", skript],
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, "TZ": zone},
    )
    return json.loads(aus.stdout)


def uhrzeit_um(zeitpunkt):
    funktion = re.search(
        r"^  function uhrzeit\(\) \{\n.*?^  \}$", HTML, re.MULTILINE | re.DOTALL
    )
    return node(f"""
const felder = {{}};
const document = {{ getElementById: id => (felder[id] ||= {{}}) }};
const Echt = Date;
globalThis.Date = class extends Echt {{
  constructor(...a) {{ super(...(a.length ? a : [{json.dumps(zeitpunkt)}])); }}
}};
{funktion.group(0)}
uhrzeit();
console.log(JSON.stringify([felder['datum'].textContent, felder['datum-morgen'].textContent]));
""")


@pytest.mark.parametrize(
    "zeitpunkt, heute, morgen",
    [
        # Vor der Zeitumstellung: 24 Stunden später ist schon übermorgen.
        ("2027-03-27T23:30:00+01:00", "Samstag, 27. März", "Sonntag, 28. März"),
        # Nach der Rückstellung: 24 Stunden später ist noch derselbe Tag.
        ("2027-10-31T00:30:00+02:00", "Sonntag, 31. Oktober", "Montag, 1. November"),
        ("2027-12-31T12:00:00+01:00", "Freitag, 31. Dezember", "Samstag, 1. Januar"),
    ],
)
def test_morgen_ist_der_naechste_kalendertag(zeitpunkt, heute, morgen):
    assert uhrzeit_um(zeitpunkt) == [heute, morgen]


def timer_kachel_getippt(weg):
    zeile = re.search(
        r"^  document\.querySelector\('\.app\[data-timer\]'\).*$", HTML, re.MULTILINE
    )
    return node(f"""
let offen = false, klick;
const weg = {weg};
const document = {{ querySelector: () => ({{ addEventListener: (_, f) => {{ klick = f; }} }}) }};
const timerListe = {{ classList: {{ add: () => {{ offen = true; }} }} }};
function timerFehler() {{}}
{zeile.group(0)}
klick();
console.log(JSON.stringify(offen));
""")


def test_tipp_auf_die_timer_kachel_oeffnet_die_liste():
    assert timer_kachel_getippt(0) is True
    assert timer_kachel_getippt(11) is True


def test_wischer_ueber_die_timer_kachel_oeffnet_nichts():
    assert timer_kachel_getippt(12) is False
    assert timer_kachel_getippt(300) is False
