"""Probestück: obere Mitte der Front mit Glasstufe, Kameraloch und einem Stück Dach.

Zum Anhalten von Display und Kamera, bevor das Gehäuse konstruiert wird (#6).
Achsen: x quer, y entlang der Schräge nach oben (wie in entwurf_o.py gemessen),
z von der Frontfläche nach innen. Die Frontfläche liegt beim Druck auf dem Bett.

Aufruf aus dem Repo:
    uv run --with build123d --with pyvista --with pillow python gehaeuse/probe/kamera_probe.py
"""

import math
import os

import numpy as np
import pyvista as pv
from build123d import (
    Box,
    Cone,
    Cylinder,
    Plane,
    Polygon,
    Pos,
    export_step,
    export_stl,
    extrude,
)

HIER = os.path.dirname(os.path.abspath(__file__))
ZIEL = os.path.join(HIER, "ausgabe")

# --- Entwurf O (gehaeuse/zielentwurf)
NEIGUNG = 75.0  # Grad
SCHRAEGE = 150.0  # Länge der Front: 148 im Entwurf, am 27.11.2026 um 2 mm verlängert (Dach höher)
WAND = 3.0  # Dach und Front, angenommen
GLAS_OBEN = 128.5  # Glasoberkante auf der Schräge (S0 - 2 + 59,5)
FENSTER_OBEN = 124.1  # Oberkante des Bildfensters

# --- am Teil gemessen, 22.11.2026 (#4, #6)
GLAS_DICK = 1.55  # 1,5 bis 1,6 mit Folie
UEBERSTAND = 2.0  # Glas über dem LCD-Modul, oben
KAM_LINSE_UEBER_PLATINE = 8.2  # Platinenvorderseite bis Linsenfront
KAM_GEHAEUSE_HOCH = 5.5  # silbernes Kameragehäuse über der Platine
KAM_PLATINE = (
    25.1,
    23.8,
)  # normal eingebaut (27.11.2026): 25,1 quer, 23,8 entlang der Schräge, Stecker unten
KAM_LINSE_ZUR_STECKERKANTE = 9.3  # aus 25.11.: Kante gegenüber bis Gehäuse-Unterseite 19,9, also Linse 14,5 von dort
KAM_STECKER_HOCH = 2.45

KAM_GEHAEUSE = 10.8  # Kantenlänge des Kameragehäuses
KAM_TUBUS_R = 7.1 / 2  # Linsentubus

KAM_LOCH_PAAR = (
    21.0  # Mittenabstand der zwei Löcher einer Reihe: außen 23,13, Loch 1,98 bis 2,2
)
KAM_LOCH_REIHE = 12.5  # Mittenabstand der beiden Reihen: außen 14,5, Loch 1,98 bis 2,2

# --- aus den Zeichnungen, nicht gemessen
KAM_LOCH_RAND = 2.0  # erste Lochreihe: Abstand zur Platinenkante gegenüber dem Stecker
LCD_DICK = 4.8
KAM_PLATINE_DICK = 1.12

# --- was das Probestück ausprobiert
LIPPE = 1.0  # Rahmenlippe über dem Glas (Entwurf: 2,8)
STUETZE_LUFT = 0.0  # Platine liegt auf, kein Polster (Florian, 28.11.2026)
STUETZE_R = 2.2  # oben an der Platine
STUETZE_FUSS_R = 3.2  # unten; mit 2,2 durchgehend ist am 28.11. eine Stütze abgebrochen
SCHRAUBLOCH_R = (
    0.95  # Kernloch für M2; 1,7 mm war für die stumpfen DIN-912-Schrauben zu eng
)
LOCH_SPIEL = (
    0.9  # Luft um den Tubus; mit 0,5 konnte die Linse nicht scharfstellen (28.11.)
)
FREISTICH_R = (
    4.9  # hinten rund ums Loch frei, damit nichts auf den Fuß des Tubus drückt
)
FREISTICH_TIEF = 1.0
MIN_WAND = 0.8  # zwei Bahnen der 0,4-mm-Düse; dünner wird offen gezeichnet (Florian, 06.12.2026)
FUEHRUNG = 2.5  # Höhe der drei Wände; sie führen nur das silberne Gehäuse und bleiben unter der Platine
KAM_S = (
    134.0  # Linsenmitte auf der Schräge (Entwurf 137; 133,5 bis zur vierten Fassung)
)
SPIEL = 0.5  # rundum
BREITE = 60.0
DACH_TIEF = 20.0

T = math.radians(NEIGUNG)
H = SCHRAEGE * math.sin(T)


def dach_s(z, innen):
    """Lage der Dachfläche auf der Schräge in der Tiefe z."""
    return (H - (WAND if innen else 0) + z * math.cos(T)) / math.sin(T)


def quader(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(
        x1 - x0, y1 - y0, z1 - z0
    )


def baue():
    # Das silberne Kameragehäuse liegt auf der Rückseite der Frontplatte auf. Die Platine ist
    # kein Anschlag: Die Kamera sitzt schräg darauf, und neben ihr stehen Bauteile (Foto 22.11.).
    z_gehaeuse = WAND
    z_platine = z_gehaeuse + KAM_GEHAEUSE_HOCH  # Platinenvorderseite
    linse = z_platine - KAM_LINSE_UEBER_PLATINE  # Linsenfront hinter der Frontfläche
    z_glas = LIPPE + GLAS_DICK  # Glasrückseite
    tasche = GLAS_OBEN + SPIEL

    profil = [
        (FENSTER_OBEN, 0),
        (SCHRAEGE, 0),
        (dach_s(DACH_TIEF, False), DACH_TIEF),
        (dach_s(DACH_TIEF, True), DACH_TIEF),
        (dach_s(WAND, True), WAND),
        (FENSTER_OBEN, WAND),
    ]
    teil = Pos(-BREITE / 2, 0, 0) * extrude(
        Plane.YZ * Polygon(*profil, align=None), BREITE
    )
    # Tasche fürs Glas: bleibt nur die Lippe stehen
    teil -= quader(-BREITE, BREITE, FENSTER_OBEN - 1, tasche, LIPPE, WAND + 1)
    # Loch für den Linsentubus, vorn leicht angefast
    r = KAM_TUBUS_R + LOCH_SPIEL
    teil -= Pos(0, KAM_S, WAND / 2) * Cylinder(r, WAND + 2)
    teil -= Pos(0, KAM_S, 0.25) * Cone(r + 0.5, r, 0.5)
    # Freistich von hinten: Das Kameragehäuse liegt nur noch außen auf.
    teil -= Pos(0, KAM_S, WAND - FREISTICH_TIEF / 2 + 0.01) * Cylinder(
        FREISTICH_R, FREISTICH_TIEF + 0.02
    )
    # Zwischen Freistich und Glastasche bliebe ein Steg, der zu dünn zum Drucken ist (0,1 mm,
    # #6, 06.12.2026). Dort ist er offen bis in die Tasche. Der Schnitt reicht so weit quer, bis
    # die Restwand senkrecht zum Freistich mindestens MIN_WAND misst.
    abstand = KAM_S - tasche  # Linsenmitte zur Taschenwand
    if abstand - FREISTICH_R < MIN_WAND:
        x_offen = math.sqrt(max((FREISTICH_R + MIN_WAND) ** 2 - abstand**2, 0.0))
        x_offen = math.ceil(x_offen * 20) / 20  # auf 0,05 mm aufrunden
        # Oben endet der Schnitt in der Linsenmitte, also ganz im Freistich: Ein Ende knapp
        # über dem Kreis ließe dort eine Kerbe mit Messerkante stehen.
        teil -= quader(
            -x_offen,
            x_offen,
            tasche - 0.01,
            KAM_S,
            WAND - FREISTICH_TIEF - 0.01,
            WAND + 0.01,
        )
    # Führung für die Kamera: drei niedrige Wände ums Kameragehäuse, unten offen zum Display.
    i = KAM_GEHAEUSE / 2 + SPIEL
    a = i + 1.6
    unten = tasche + 0.5
    teil += quader(-a, -i, unten, KAM_S + a, WAND, WAND + FUEHRUNG)
    teil += quader(i, a, unten, KAM_S + a, WAND, WAND + FUEHRUNG)
    teil += quader(-a, a, KAM_S + i, KAM_S + a, WAND, WAND + FUEHRUNG)
    # Vier Stützen an allen Löchern der Platine. Normal eingebaut liegt die untere Lochreihe
    # auf Höhe der Linse und damit über der Glaskante, die obere 12,5 mm darüber.
    kante = KAM_S + (
        KAM_PLATINE[1] - KAM_LINSE_ZUR_STECKERKANTE
    )  # Platinenkante gegenüber dem Stecker, oben
    lx = KAM_LOCH_PAAR / 2
    reihe_oben = kante - KAM_LOCH_RAND
    reihe_unten = reihe_oben - KAM_LOCH_REIHE
    loecher = [
        (-lx, reihe_oben),
        (lx, reihe_oben),
        (-lx, reihe_unten),
        (lx, reihe_unten),
    ]
    z_stuetze = z_platine - STUETZE_LUFT
    for hx, hy in loecher:
        teil += Pos(hx, hy, (WAND + z_stuetze) / 2) * Cone(
            STUETZE_FUSS_R, STUETZE_R, z_stuetze - WAND
        )
    # Stege von den unteren Stützen zu den seitlichen Führungswänden, sonst bleibt ein schmaler Spalt
    for seite in (-1, 1):
        x0, x1 = sorted((seite * (a - 0.1), seite * lx))
        teil += quader(
            x0, x1, reihe_unten - 1.0, reihe_unten + 1.0, WAND, WAND + FUEHRUNG
        )
    for hx, hy in loecher:
        teil -= Pos(hx, hy, z_stuetze - 2.5 + 0.5) * Cylinder(SCHRAUBLOCH_R, 5 + 1)

    g = KAM_GEHAEUSE / 2
    px0, px1 = -KAM_PLATINE[0] / 2, KAM_PLATINE[0] / 2
    py0, py1 = KAM_S - KAM_LINSE_ZUR_STECKERKANTE, kante
    z_pl_hinten = z_platine + KAM_PLATINE_DICK
    einbauten = {
        "glas": quader(
            -BREITE / 2, BREITE / 2, FENSTER_OBEN - 12, GLAS_OBEN, LIPPE, z_glas
        ),
        "lcd": quader(
            -BREITE / 2,
            BREITE / 2,
            FENSTER_OBEN - 12,
            GLAS_OBEN - UEBERSTAND,
            z_glas,
            z_glas + LCD_DICK,
        ),
        "kam_tubus": Pos(0, KAM_S, (linse + z_gehaeuse) / 2)
        * Cylinder(KAM_TUBUS_R, z_gehaeuse - linse),
        "kam_gehaeuse": quader(-g, g, KAM_S - g, KAM_S + g, z_gehaeuse, z_platine),
        "kam_platine": quader(px0, px1, py0, py1, z_platine, z_pl_hinten),
        "kam_stecker": quader(
            -9.8,
            9.8,
            py0,
            py0 + 5.71,
            z_pl_hinten,
            z_pl_hinten + KAM_STECKER_HOCH,
        ),
    }
    masse = {
        "Kameragehäuse zur Glasrückseite (Tiefe)": z_gehaeuse - z_glas,
        "Kameragehäuse zur LCD-Kante (Schräge)": KAM_S - g - (GLAS_OBEN - UEBERSTAND),
        "Loch zur Glastasche (Schräge)": KAM_S - r - tasche,
        "Platine vorn oben zum Dach (senkrecht)": (dach_s(z_platine, True) - py1)
        * math.sin(T),
        "Platine über der LCD-Rückseite (Tiefe)": z_platine - (z_glas + LCD_DICK),
        "Untere Stützen zur Glastasche (Schräge)": reihe_unten
        - STUETZE_FUSS_R
        - tasche,
        "Wände bis zur Platine (Platz für Bauteile)": z_platine - WAND - FUEHRUNG,
        "Stützen unter der Platine (Auflage)": z_platine - z_stuetze,
        "Linse hinter der Frontfläche": linse,
    }
    return teil, einbauten, masse


def material(teil, start, richtung, laenge, schritt=0.01):
    """Wie weit ab start in richtung Material liegt, an der Geometrie abgetastet (höchstens laenge)."""
    n = 0
    while n * schritt < laenge:
        d = (n + 0.5) * schritt
        p = tuple(s + d * r for s, r in zip(start, richtung, strict=True))
        if not teil.is_inside(p):
            break
        n += 1
    return n * schritt


def strahl(teil, z, grad, schritt, laenge):
    """Ein Strahl von der Mitte des Freistichs radial nach außen, im Winkel grad zur Taschenwand.

    Fängt im leeren Freistich an. Liefert ("offen", 0) ohne Material auf den ersten laenge mm
    hinter dem Kreis, ("wand", d) mit d als Abstand vom Kreis bis dahin, wo der Strahl nach dem
    ersten Material wieder ins Leere tritt, und ("dick", laenge), wenn er bis zum Ende im
    Material bleibt.
    """
    w = math.radians(grad)
    sw, cw = math.sin(w), -math.cos(w)

    def punkt(r):
        return (sw * r, KAM_S + cw * r, z)

    if teil.is_inside(punkt(FREISTICH_R - 0.05)):
        raise RuntimeError(
            f"Freistich nicht gefunden: Material bei {grad:.2f} Grad, Tiefe {z:.2f} mm"
        )
    im_material = False
    n = 0
    while n * schritt < laenge:
        r = FREISTICH_R + (n + 0.5) * schritt
        innen = teil.is_inside(punkt(r))
        if innen and not im_material:
            im_material = True
        elif not innen and im_material:
            lo, hi = r - schritt, r  # Austritt dazwischen, auf 0,001 mm halbieren
            for _ in range(6):
                mitte = (lo + hi) / 2
                if teil.is_inside(punkt(mitte)):
                    lo = mitte
                else:
                    hi = mitte
            return "wand", (lo + hi) / 2 - FREISTICH_R
        n += 1
    return ("dick", laenge) if im_material else ("offen", 0.0)


def wand_freistich_tasche(teil):
    """Dünnste Wand zwischen Freistich und Glastasche, gemessen an der Geometrie.

    Strahlen gehen von der Mitte des Freistichs radial nach außen, in drei Tiefen, über den
    ganzen Winkelbereich zur Taschenwand. Die Wand ist der Abstand vom Kreis bis dorthin, wo
    der Strahl nach dem ersten Material wieder ins Leere tritt. So zählt auch die Ecke des
    Schnitts: Der Strahl knapp hinter der Ecke tritt dort aus dem Material, und sein Abstand
    zum Kreis ist die Restwand. Ein Strahl ganz ohne Material ist offen (0). Mehr als das
    Doppelte von MIN_WAND wird nicht weiter gemessen.

    Zwei Durchgänge: grob (0,25 Grad, 0,04 mm), dann fein (0,02 Grad, 0,005 mm) rund um jede
    Stelle, an der sich offen und Material abwechseln, und rund um die dünnste grobe Wand.
    Liefert die dünnste Wand, die Zahl offener Strahlen und die Zahl aller (grob und fein).
    """
    tasche = GLAS_OBEN + SPIEL
    grenze = 2 * MIN_WAND
    # Nur der Ausschnitt um den Freistich, sonst dauert das Abtasten zu lange.
    rand = FREISTICH_R + grenze + 0.5
    teil = teil & quader(
        -rand, rand, tasche - 0.5, KAM_S + 0.5, WAND - FREISTICH_TIEF - 0.5, WAND + 0.5
    )
    # Winkelbereich: bis dahin, wo die Taschenwand weiter als FREISTICH_R + grenze entfernt ist.
    wmax = math.degrees(math.acos(min((KAM_S - tasche) / (FREISTICH_R + grenze), 1.0)))
    grob, fein = 0.25, 0.02
    n_grob = math.ceil(wmax / grob)
    duennste = grenze
    offen = gesamt = 0
    for z in (WAND - FREISTICH_TIEF + 0.1, WAND - FREISTICH_TIEF / 2, WAND - 0.1):
        ergebnis = {}
        for i in range(-n_grob, n_grob + 1):
            ergebnis[i] = strahl(teil, z, i * grob, 0.04, grenze)
        verfeinern = set()
        kleinste = min(
            ergebnis,
            key=lambda i: ergebnis[i][1] if ergebnis[i][0] == "wand" else grenze + 1,
        )
        if ergebnis[kleinste][0] == "wand":
            verfeinern.add(kleinste)
        for i in range(-n_grob, n_grob):
            if (ergebnis[i][0] == "offen") != (ergebnis[i + 1][0] == "offen"):
                verfeinern.update((i, i + 1))
        for art, d in ergebnis.values():
            gesamt += 1
            offen += art == "offen"
            if art == "wand":
                duennste = min(duennste, d)
        bearbeitet = set()
        for i in sorted(verfeinern):
            for k in range(-round(grob / fein), round(grob / fein) + 1):
                j = round(i * grob / fein) + k
                if j in bearbeitet:
                    continue
                bearbeitet.add(j)
                art, d = strahl(teil, z, j * fein, 0.005, min(duennste + 0.1, grenze))
                gesamt += 1
                offen += art == "offen"
                if art == "wand":
                    duennste = min(duennste, d)
    if gesamt == 0:
        raise RuntimeError("Wandmessung ohne einen einzigen Strahl")
    return duennste, offen, gesamt


def pruefe(teil, einbauten, masse):
    fehler = []
    for name, wert in masse.items():
        print(f"  {name:45s} {wert:+.2f} mm")
        if name.startswith(("Linse hinter", "Stützen unter")):
            continue
        if wert < 0.3:
            fehler.append(f"zu wenig Luft: {name} {wert:+.2f} mm")
    wand, offen, gesamt = wand_freistich_tasche(teil)
    print(
        f"  {'Freistich zur Glastasche, dünnste Wand':45s} {wand:+.2f} mm"
        f" (offen an {offen} von {gesamt} Stellen)"
    )
    if wand < MIN_WAND:
        fehler.append(
            f"Wand zwischen Freistich und Glastasche {wand:.2f} mm:"
            f" offen lassen oder mindestens {MIN_WAND:.1f} mm"
        )
    if abs(masse["Stützen unter der Platine (Auflage)"]) > 0.01:
        fehler.append("Stützen enden nicht an der Platine")
    if masse["Linse hinter der Frontfläche"] < 0:
        fehler.append("Linse steht über die Frontfläche hinaus")
    for name, k in einbauten.items():
        schnitt = teil & k
        v = schnitt.volume if schnitt is not None else 0
        if v > 0.01:
            fehler.append(f"Durchdringung: Probestück und {name}, {v:.1f} mm³")
    namen = list(einbauten)
    for n, a in enumerate(namen):
        for b in namen[n + 1 :]:
            if a.startswith("kam") and b.startswith("kam"):
                continue
            schnitt = einbauten[a] & einbauten[b]
            v = schnitt.volume if schnitt is not None else 0
            if v > 0.01:
                fehler.append(f"Durchdringung: {a} und {b}, {v:.1f} mm³")
    return fehler


FARBEN = {
    "teil": (0.93, 0.93, 0.90),
    "glas": (0.35, 0.55, 0.70),
    "lcd": (0.55, 0.57, 0.60),
    "kam_tubus": (0.12, 0.12, 0.13),
    "kam_gehaeuse": (0.72, 0.73, 0.75),
    "kam_platine": (0.10, 0.45, 0.20),
    "kam_stecker": (0.85, 0.82, 0.70),
}


def netz(koerper):
    ecken, dreiecke = koerper.tessellate(0.05, 0.2)
    v = np.array([(q.X, q.Y, q.Z) for q in ecken])
    f = np.hstack([[3, *t] for t in dreiecke])
    return pv.PolyData(v, f)


def bild(netze, datei, richtung, oben, schnitt_x=None, nur_teil=False):
    pl = pv.Plotter(off_screen=True, window_size=(1400, 1000))
    pl.set_background("white")
    for name, m in netze.items():
        if nur_teil and name != "teil":
            continue
        if schnitt_x is not None:
            m = m.clip(normal=(1, 0, 0), origin=(schnitt_x, 0, 0))
            if m.n_points == 0:
                continue
        pl.add_mesh(m, color=FARBEN[name], ambient=0.35, diffuse=0.7, specular=0.05)
        kanten = m.extract_feature_edges(feature_angle=25)
        if kanten.n_points:
            pl.add_mesh(kanten, color="black", line_width=1.5)
    alle = pv.merge(list(netze.values()))
    mitte = np.array(alle.center)
    pl.camera.position = tuple(
        mitte + np.array(richtung, dtype=float) * alle.length * 3
    )
    pl.camera.focal_point = tuple(mitte)
    pl.camera.up = oben
    pl.enable_parallel_projection()
    pl.reset_camera()
    pl.camera.zoom(1.1)
    pl.screenshot(os.path.join(ZIEL, datei))
    pl.close()


if __name__ == "__main__":
    os.makedirs(ZIEL, exist_ok=True)
    teil, einbauten, masse = baue()
    g = teil.bounding_box().size
    print(
        f"Probestück {g.X:.1f} x {g.Y:.1f} x {g.Z:.1f} mm, Volumen {teil.volume / 1000:.1f} cm³"
    )
    fehler = pruefe(teil, einbauten, masse)
    for z in fehler:
        print("  FEHLER " + z)
    print("  keine Fehler" if not fehler else f"  {len(fehler)} Fehler")
    # Für den Slicer in die Mitte des Betts (256 x 256 mm) schieben, sonst liegt das Teil halb daneben.
    m = teil.bounding_box().center()
    druck = Pos(128 - m.X, 128 - m.Y, 0) * teil
    export_stl(druck, os.path.join(ZIEL, "kamera_probe.stl"))
    export_step(druck, os.path.join(ZIEL, "kamera_probe.step"))
    netze = {"teil": netz(teil), **{n: netz(k) for n, k in einbauten.items()}}
    bild(netze, "1_schnitt_mitte.png", (1, 0, 0), (0, 1, 0), schnitt_x=0)
    bild(netze, "2_innen_schraeg.png", (0.5, -0.6, 1), (0, 1, 0))
    bild(netze, "3_innen_nur_teil.png", (0.5, -0.6, 1), (0, 1, 0), nur_teil=True)
    bild(netze, "4_vorn_nur_teil.png", (0, 0, -1), (0, 1, 0), nur_teil=True)
    print("fertig:", ZIEL)
    raise SystemExit(1 if fehler else 0)
