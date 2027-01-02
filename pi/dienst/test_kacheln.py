"""Apps-Seite der Kiosk-Seite (pi/kiosk/index.html, kuechen-display#10): sieben Kacheln, die Anzeige mit drei Reitern,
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
        r'<div class="app"([^>]*)><div class="symbol( orange| gesicht)?">.*?<div class="appname">([^<]*)</div>',
        HTML,
    )


def test_sieben_kacheln_in_dieser_reihenfolge():
    assert [name for _, _, name in kacheln()] == [
        "Rezepte",
        "Anzeige",
        "Timer",
        "Spotify",
        "YouTube",
        "Haus",
        "Camille",
    ]


def test_nur_rezepte_ist_orange():
    assert [name for _, art, name in kacheln() if art == " orange"] == ["Rezepte"]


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


def test_return_bar_uses_the_same_addresses_for_the_anzeige_tabs():
    stand = (PI / "kiosk-rueckweg" / "stand.js").read_text(encoding="utf-8")
    tabs = re.findall(r'data-reiter="([^"]+)" data-adresse="([^"]+)"', HTML)
    assert [name for name, _ in tabs] == ["einkauf", "news"]
    for name, address in tabs:
        assert f"{name}: '{address}'" in stand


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


# --- Timer von Hand stellen (#174) ---------------------------------------------------------------------------


def timer_knoepfe():
    return re.findall(
        r'<div class="t-knopf" role="button" data-minuten="(\d+)"><b>(\d+)</b><span>min</span></div>',
        HTML,
    )


def test_timer_ansicht_hat_sechs_feste_knoepfe():
    assert timer_knoepfe() == [(m, m) for m in ("1", "3", "5", "10", "15", "30")]


def test_knopf_ist_mindestens_64_px_hoch():
    hoehe = re.search(r"\.t-knopf \{ height: (\d+)px", HTML)
    assert hoehe and int(hoehe.group(1)) >= 64


def test_tipp_schickt_post_timer_mit_minuten_mal_60_ohne_namen():
    # Der Tipp liest data-minuten und schickt nur "sekunden": kein Name, also wie der Sprachbefehl ohne Namen.
    assert "const sekunden = Number(k.dataset.minuten) * 60;" in HTML
    assert "melde('/timer', { sekunden: sekunden })" in HTML
    assert "melde('/timer', { sekunden: sekunden, name" not in HTML
    assert [int(m) * 60 for m, _ in timer_knoepfe()] == [60, 180, 300, 600, 900, 1800]


def test_fehlersatz_des_dienstes_steht_unter_den_knoepfen():
    assert 'id="t-fehler"' in HTML
    assert "timerFehler(j.fehler" in HTML
    # die Liste mit Löschen bleibt
    assert "melde('/timer/loeschen', { id: t.id })" in HTML


def test_camilles_pictures_exist_and_are_deployed():
    pictures = re.findall(r'data-src="camille/([^"]+)"', HTML)
    assert len(pictures) == 10
    drafts = PI.parent / "docs" / "entwuerfe" / "camille"
    assert [p for p in pictures if not (drafts / p).is_file()] == []
    push = (PI / "push.sh").read_text(encoding="utf-8")
    assert "docs/entwuerfe/camille/" in push and "$PFAD/kiosk/camille " in push
