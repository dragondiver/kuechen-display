"""Apps-Seite der Kiosk-Seite (pi/kiosk/index.html, kuechen-display#10): sechs Kacheln, die Anzeige mit drei Reitern,
und dieselben Apps in Dienst und Rückweg-Leiste. Geprüft wird der Text der Seite, ohne Browser."""

import json
import re
from pathlib import Path

import dienst

PI = Path(__file__).resolve().parents[1]
HTML = (PI / "kiosk" / "index.html").read_text(encoding="utf-8")
RUECKWEG = (PI / "kiosk-rueckweg" / "rueckweg.js").read_text(encoding="utf-8")
MANIFEST = json.loads(
    (PI / "kiosk-rueckweg" / "manifest.json").read_text(encoding="utf-8")
)

ADRESSEN = {
    "rezepte": "https://mise-en-place.fhuber.com/de/kd/recipes",
    "spotify": "https://open.spotify.com/",
    "youtube": "https://www.youtube.com/",
    "haus": "http://raspi-agent.local:8123/haus-uebersicht/haus",
}


def kacheln():
    return re.findall(
        r'<div class="app"([^>]*)><div class="symbol( orange)?">.*?<div class="appname">([^<]*)</div>',
        HTML,
    )


def test_sechs_kacheln_in_dieser_reihenfolge():
    assert [name for _, _, name in kacheln()] == [
        "Rezepte",
        "Anzeige",
        "Timer",
        "Spotify",
        "YouTube",
        "Haus",
    ]


def test_nur_rezepte_ist_orange():
    assert [name for _, orange, name in kacheln() if orange] == ["Rezepte"]


def test_adressen_der_kacheln():
    gefunden = {}
    for attr, _, _ in kacheln():
        app = re.search(r'data-app="([^"]+)"', attr)
        if app:
            gefunden[app.group(1)] = re.search(r'data-adresse="([^"]+)"', attr).group(1)
    assert gefunden == ADRESSEN


def test_eine_apps_seite_drei_punkte():
    assert len(re.findall(r'<div class="raster">', HTML)) == 1
    assert (
        re.search(r'<div class="punkte" id="punkte">((?:<i[^>]*></i>)+)</div>', HTML)
        .group(1)
        .count("<i")
        == 3
    )
    assert "const HEUTE = 1, LETZTE = 2" in HTML
    assert "const SEITEN = { apps: 0," in HTML


def test_anzeige_hat_drei_reiter():
    reiter = re.findall(r'data-reiter="([^"]+)"(?: data-adresse="([^"]+)")?', HTML)
    assert reiter == [
        ("ergebnis", ""),
        ("einkauf", "https://mise-en-place.fhuber.com/de/shopping"),
        ("news", "https://www.tagesschau.de/"),
    ]
    assert "Noch kein Ergebnis" in HTML


def test_dienst_meldet_die_kacheln_mit_adresse():
    assert dienst.APPS == ["spotify", "rezepte", "youtube", "haus"]
    for name in dienst.APPS:
        assert f'data-app="{name}"' in HTML


def test_rueckweg_kennt_dieselben_adressen():
    for name, adresse in ADRESSEN.items():
        assert f"{name}: '{adresse}'" in RUECKWEG


def test_rueckweg_leiste_auch_auf_dem_haus_dashboard():
    treffer = MANIFEST["content_scripts"][0]["matches"]
    assert treffer == ["https://*/*", "http://raspi-agent.local:8123/*"]
