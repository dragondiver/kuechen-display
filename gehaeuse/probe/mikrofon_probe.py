"""Probestück für die Mikrofonleiste: Ausschnitt der Oberseite und Bügel in drei Höhen (#6).

Weltkoordinaten: x nach rechts (von vorn gesehen), y nach hinten, z nach oben. Die Außenfläche
der Oberseite liegt bei z = 0, alles innen bei negativem z. Die Mitte der Leiste ist x = y = 0.
Die Leiste ist nicht spiegelgleich, deshalb muss das System rechtshändig bleiben.

Zum Drucken wird die Oberseite um 180° um die y-Achse gedreht (Außenfläche auf dem Bett). Die
Bügel liegen wie eingebaut, Stempel nach oben.

Aufruf aus dem Repo:
    uv run --with build123d --with pyvista --with pillow python gehaeuse/probe/mikrofon_probe.py
"""

import os

import numpy as np
import pyvista as pv
import vtk
from build123d import (
    Axis,
    Box,
    Compound,
    Cone,
    Cylinder,
    Edge,
    Pos,
    Rectangle,
    export_step,
    export_stl,
    import_step,
)

HIER = os.path.dirname(os.path.abspath(__file__))
ZIEL = os.path.join(HIER, "ausgabe")

# --- Leiste, am Teil gemessen (Florian, 29.11.2026). x ab linker Kante, y ab Vorderkante.
PLATINE = (110.0, 11.0, 1.25)
PORT_X = (5.45, 38.45, 71.45, 104.45)  # MIC0 bis MIC3
PORT_Y = 5.4
PORT_D = 0.6
LOCH_X = (23.70, 86.06)
LOCH_Y = 5.46
LOCH_D = 3.15
FREIFLAECHE_D = 6.32  # um die Schraublöcher, Bauteilseite
BUCHSE_X = (47.45, 63.91)
BUCHSE_Y = (4.83, 11.0)  # Überstand hinten nicht gemessen
BUCHSE_HOCH = 2.07  # unter der Platinenunterseite
MIK_HOCH = 1.25
MIK_GRUND = (3.6, 3.0)  # Grundfläche der Mikrofone, angenommen

# --- Schichten an jedem Port (Florian, 29.11.2026)
HAUT = 1.0
HAUTLOCH_D = 2.0
MEMBRAN_D = (8.0, 4.0)
MEMBRAN_DICK = 0.45
DICHTUNG_QUADRAT = 10.0  # größte Form, die Florian schneidet
DICHTUNG_LOCH_D = 4.0

# --- Oberseite
AUSSCHNITT = (142.0, 28.0)
WAND = 3.4
TASCHE = (112.0, 12.4)
DOM_X = 62.0
DOM_D = 9.0
DOM_ENDE = 7.0  # unter der Außenfläche
EINSATZ_D = 4.0  # Loch für ruthex M2,5 x 5,7
EINSATZ_TIEF = 5.7
EINSATZ = (4.6, 5.7)  # Einsatz selbst: D1, Länge (Datenblatt bei 3DJake)
STIFT_D = 2.9
STIFT_ENDE = 5.2  # unter der Außenfläche
STIFT_FASE = 0.4
KABEL_BREIT = 21.0  # Aussparung für das 12,85 mm breite Flachbandkabel
KABEL_TIEF = 1.0
MARKE_D = 3.0
MARKE_TIEF = 0.6
MARKE = (-66.0, -10.0)  # innen vorne links

# --- Bügel
BUEGEL_LANG = 134.0
BUEGEL_BREIT = 10.0
BUEGEL_DICK = 6.0
STEMPEL_D = 6.0
STEMPEL_HOCH = (3.4, 3.6, 3.8)  # 1, 2 oder 3 Kerben
STIFTLOCH_D = 3.4
STIFTLOCH_TIEF = 2.5
SENKUNG_D = 7.0  # von unten, für Kopf und Scheibe
SCHRAUBE_REST = 2.0  # Material unter der Scheibe
DURCHGANG_D = 2.8
OPFER = 0.2  # eine geschlossene Schicht über dem Durchgang, wird durchstoßen
FREI_D = 5.4  # Vertiefung an den Domen, falls ein Einsatz vorsteht
FREI_TIEF = 0.4
KERBE = 1.0
KERBE_X = (-55.0, -52.5, -50.0)
ABSTAND_BUEGEL = 16.0  # Mittenabstand auf dem Druckbett

# --- Schraube M2,5 x 6 mit Scheibe nach DIN 125 (nur für die Bilder und die Prüfung)
SCHRAUBE_LANG = 6.0
SCHEIBE = (6.0, 0.5)
KOPF = (4.5, 2.5)

BETT = 256.0
MIN_WAND = 0.8


def wx(x):
    return x - PLATINE[0] / 2


def wy(y):
    return y - PLATINE[1] / 2


Y_SCHRAUBEN = wy(LOCH_Y)
Z_BUEGEL_OBEN = -DOM_ENDE
Z_BUEGEL_UNTEN = -DOM_ENDE - BUEGEL_DICK


def dichtung_dick(stempel):
    """Wie dick die Dichtung bei dieser Stempelhöhe gepresst ist."""
    return DOM_ENDE - HAUT - MEMBRAN_DICK - PLATINE[2] - stempel


def quader(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(
        x1 - x0, y1 - y0, z1 - z0
    )


def zylinder(x, y, z0, z1, d):
    return Pos(x, y, (z0 + z1) / 2) * Cylinder(d / 2, z1 - z0)


def oberseite():
    ax, ay = AUSSCHNITT[0] / 2, AUSSCHNITT[1] / 2
    tx, ty = TASCHE[0] / 2, TASCHE[1] / 2
    teil = quader(-ax, ax, -ay, ay, -WAND, 0)
    teil -= quader(-tx, tx, -ty, ty, -WAND - 1, -HAUT)
    mitte_buchse = wx(sum(BUCHSE_X) / 2)
    teil -= quader(
        mitte_buchse - KABEL_BREIT / 2,
        mitte_buchse + KABEL_BREIT / 2,
        ty - 0.01,
        ay + 1,
        -WAND - 1,
        -WAND + KABEL_TIEF,
    )
    teil -= zylinder(*MARKE, -WAND - 1, -WAND + MARKE_TIEF, MARKE_D)
    for x in PORT_X:
        teil -= zylinder(wx(x), wy(PORT_Y), -HAUT - 1, 1, HAUTLOCH_D)
    for x in LOCH_X:
        spitze = -STIFT_ENDE + STIFT_FASE
        teil += zylinder(wx(x), Y_SCHRAUBEN, spitze, -HAUT + 0.01, STIFT_D)
        teil += Pos(wx(x), Y_SCHRAUBEN, spitze - STIFT_FASE / 2) * Cone(
            STIFT_D / 2 - STIFT_FASE, STIFT_D / 2, STIFT_FASE
        )
    for seite in (-1, 1):
        x = seite * DOM_X
        teil += zylinder(x, Y_SCHRAUBEN, -DOM_ENDE, -WAND + 0.01, DOM_D)
        teil -= zylinder(
            x, Y_SCHRAUBEN, -DOM_ENDE - 1, -DOM_ENDE + EINSATZ_TIEF, EINSATZ_D
        )
    return teil


def buegel(stempel):
    lx, by = BUEGEL_LANG / 2, BUEGEL_BREIT / 2
    z0, z1 = Z_BUEGEL_UNTEN, Z_BUEGEL_OBEN
    teil = quader(-lx, lx, Y_SCHRAUBEN - by, Y_SCHRAUBEN + by, z0, z1)
    for x in LOCH_X:
        teil += zylinder(wx(x), Y_SCHRAUBEN, z1 - 0.01, z1 + stempel, STEMPEL_D)
        teil -= zylinder(
            wx(x),
            Y_SCHRAUBEN,
            z1 + stempel - STIFTLOCH_TIEF,
            z1 + stempel + 1,
            STIFTLOCH_D,
        )
    z_scheibe = z1 - SCHRAUBE_REST
    for seite in (-1, 1):
        x = seite * DOM_X
        teil -= zylinder(x, Y_SCHRAUBEN, z0 - 1, z_scheibe, SENKUNG_D)
        teil -= zylinder(x, Y_SCHRAUBEN, z_scheibe + OPFER, z1 + 1, DURCHGANG_D)
        teil -= zylinder(x, Y_SCHRAUBEN, z1 - FREI_TIEF, z1 + 1, FREI_D)
    vorn = Y_SCHRAUBEN - by
    for x in KERBE_X[: STEMPEL_HOCH.index(stempel) + 1]:
        teil -= quader(
            x - KERBE / 2, x + KERBE / 2, vorn - 1, vorn + KERBE, z0 - 1, z1 + 1
        )
    return teil


def einbauten(stempel):
    """Leiste, Membranen und Dichtungen in der Lage, die diese Stempelhöhe ergibt."""
    g = dichtung_dick(stempel)
    z_membran = -HAUT - MEMBRAN_DICK
    z_oben = z_membran - g
    z_unten = z_oben - PLATINE[2]
    platine = quader(wx(0), wx(PLATINE[0]), wy(0), wy(PLATINE[1]), z_unten, z_oben)
    for x in PORT_X:
        platine -= zylinder(wx(x), wy(PORT_Y), z_unten - 1, z_oben + 1, PORT_D)
    for x in LOCH_X:
        platine -= zylinder(wx(x), Y_SCHRAUBEN, z_unten - 1, z_oben + 1, LOCH_D)
    buchse = quader(
        wx(BUCHSE_X[0]),
        wx(BUCHSE_X[1]),
        wy(BUCHSE_Y[0]),
        wy(BUCHSE_Y[1]),
        z_unten - BUCHSE_HOCH,
        z_unten,
    )
    mikros, membranen, dichtungen = [], [], []
    for x in PORT_X:
        px, py = wx(x), wy(PORT_Y)
        mx, my = MIK_GRUND[0] / 2, MIK_GRUND[1] / 2
        mikros.append(
            quader(px - mx, px + mx, py - my, py + my, z_unten - MIK_HOCH, z_unten)
        )
        membranen.append(
            zylinder(px, py, z_membran, -HAUT, MEMBRAN_D[0])
            - zylinder(px, py, z_membran - 1, 1, MEMBRAN_D[1])
        )
        q = DICHTUNG_QUADRAT / 2
        dichtungen.append(
            quader(px - q, px + q, py - q, py + q, z_oben, z_membran)
            - zylinder(px, py, z_oben - 1, z_membran + 1, DICHTUNG_LOCH_D)
        )
    return {
        "platine": platine,
        "buchse": buchse,
        "mikrofone": Compound(mikros),
        "membranen": Compound(membranen),
        "dichtungen": Compound(dichtungen),
    }


def schrauben():
    """Einsätze, Scheiben und Schrauben, nur für Bilder und Prüfung."""
    einsatz, scheibe, schraube = [], [], []
    z_scheibe = Z_BUEGEL_OBEN - SCHRAUBE_REST
    z_kopf = z_scheibe - SCHEIBE[1]
    for seite in (-1, 1):
        x = seite * DOM_X
        einsatz.append(
            zylinder(x, Y_SCHRAUBEN, -DOM_ENDE, -DOM_ENDE + EINSATZ[1], EINSATZ[0])
            - zylinder(x, Y_SCHRAUBEN, -DOM_ENDE - 1, 1, 2.5)
        )
        scheibe.append(
            zylinder(x, Y_SCHRAUBEN, z_kopf, z_scheibe, SCHEIBE[0])
            - zylinder(x, Y_SCHRAUBEN, z_kopf - 1, z_scheibe + 1, 2.7)
        )
        schraube.append(
            zylinder(x, Y_SCHRAUBEN, z_kopf - KOPF[1], z_kopf, KOPF[0])
            + zylinder(x, Y_SCHRAUBEN, z_kopf - 0.01, z_kopf + SCHRAUBE_LANG, 2.5)
        )
    return {
        "einsatz": Compound(einsatz),
        "scheibe": Compound(scheibe),
        "schraube": Compound(schraube),
    }


# ---------------------------------------------------------------- Druckdateien


def druck_oberseite(teil):
    """Um 180° um die y-Achse gedreht (Außenfläche unten) und auf die Bettmitte geschoben."""
    gedreht = teil.rotate(Axis.Y, 180)
    m = gedreht.bounding_box()
    c = m.center()
    return Pos(BETT / 2 - c.X, BETT / 2 - c.Y, -m.min.Z) * gedreht


def druck_buegel(teile):
    platte = []
    for n, teil in enumerate(teile):
        m = teil.bounding_box()
        c = m.center()
        y = BETT / 2 + (n - 1) * ABSTAND_BUEGEL
        platte.append(Pos(BETT / 2 - c.X, y - c.Y, -m.min.Z) * teil)
    return Compound(platte)


def exportiere(teil, name):
    export_stl(
        teil, os.path.join(ZIEL, name + ".stl"), tolerance=0.005, angular_tolerance=0.1
    )
    export_step(teil, os.path.join(ZIEL, name + ".step"))


# ---------------------------------------------------------------- Messen an der Geometrie


def schnittflaechen(teil, z):
    """Flächen im waagrechten Schnitt durch ein Druckteil in der Höhe z."""
    ebene = Pos(BETT / 2, BETT / 2, z) * Rectangle(BETT + 40, BETT + 40)
    return (teil & ebene).faces()


def strecken(teil, x, y):
    """Die Stücke einer senkrechten Geraden bei (x, y), die im Material liegen."""
    linie = Edge.make_line((x, y, -40), (x, y, 40))
    treffer = teil & linie
    if treffer is None:
        return []
    kanten = treffer.edges() if hasattr(treffer, "edges") else treffer
    paare = []
    for k in kanten:
        b = k.bounding_box()
        paare.append((b.min.Z, b.max.Z))
    return sorted(paare)


def mitte(form):
    c = form.bounding_box().center()
    return np.array((c.X, c.Y))


def groesse(form):
    s = form.bounding_box().size
    return np.array((s.X, s.Y))


def lage_oberseite(druck):
    """Lage der Merkmale, nur aus der Druckgeometrie. Außen ist unten (auf dem Bett).

    Vorn ist die Seite gegenüber der Kabelaussparung. Wer von außen auf die eingebaute Oberseite
    sieht, mit der Vorderkante zu sich, hat rechts = hinten x außen.
    """
    wand = max(schnittflaechen(druck, WAND - 1.4), key=lambda f: f.area)
    tasche = max(wand.inner_wires(), key=lambda w: groesse(w).prod())
    t_mitte = mitte(tasche)
    # Was in Höhe der Aussparung zusätzlich fehlt: Kabelaussparung (groß) und Marke (klein).
    hoch = max(schnittflaechen(druck, WAND - 0.4), key=lambda f: f.area)
    wand_oben = Pos(0, 0, 1.0) * wand
    fehlt = sorted((wand_oben - hoch).faces(), key=lambda f: f.area, reverse=True)
    aussparung = fehlt[0]
    hinten_y = np.sign(mitte(aussparung)[1] - t_mitte[1])
    hinten = np.array((0.0, hinten_y, 0.0))
    aussen = np.array((0.0, 0.0, -1.0))
    rechts = np.cross(hinten, aussen)[:2]
    hinten = hinten[:2]

    def von_vorn(p):
        d = p - t_mitte
        return float(d @ rechts), float(d @ hinten)

    stifte = [
        f
        for f in schnittflaechen(druck, STIFT_ENDE - 1.2)
        if np.all(groesse(f) < STIFT_D + 0.3)
    ]
    stifte = sorted((von_vorn(mitte(f)), float(groesse(f)[0])) for f in stifte)
    haut = max(schnittflaechen(druck, HAUT / 2), key=lambda f: f.area)
    loecher = sorted(
        (von_vorn(mitte(w)), float(groesse(w)[0])) for w in haut.inner_wires()
    )
    klein = [f for f in fehlt[1:] if f.area > 1]
    return {
        "tasche": groesse(tasche),
        "stifte": stifte,
        "loecher": loecher,
        "marke": [von_vorn(mitte(f)) for f in klein],
        "kabel": von_vorn(mitte(aussparung)),
        "rechts": rechts,
        "hinten": hinten,
        "mitte": t_mitte,
    }


def pruefe_lage_oberseite(druck):
    fehler = []
    lage = lage_oberseite(druck)
    halb = PLATINE[0] / 2
    ab_links = [s[0][0] + halb for s in lage["stifte"]]
    if len(ab_links) != 2 or not np.allclose(ab_links, LOCH_X, atol=0.02):
        fehler.append(
            "Stifte von links: "
            + ", ".join(f"{v:.2f}" for v in ab_links)
            + f" mm, soll {LOCH_X[0]:.2f} und {LOCH_X[1]:.2f} (gespiegelt?)"
        )
    ports = [s[0][0] + halb for s in lage["loecher"]]
    if len(ports) != 4 or not np.allclose(ports, PORT_X, atol=0.02):
        fehler.append(f"Hautlöcher von links: {np.round(ports, 2)}, soll {PORT_X}")
    marke = lage["marke"]
    if len(marke) != 1 or not (marke[0][0] < 0 and marke[0][1] < 0):
        fehler.append(f"Marke nicht vorne links: {np.round(marke, 1).tolist()}")
    return fehler, lage, ab_links, ports


def lage_buegel(druck):
    """Je Bügel: Stempelhöhe, Kerben und Stempel ab linker Leistenkante, aus der Druckgeometrie.

    Die Bügel liegen wie eingebaut (Stempel oben). Vorn ist die Kante mit den Kerben.
    """
    liste = []
    for k in sorted(druck.solids(), key=lambda s: mitte(s)[1]):
        m = mitte(k)
        stempel = k.bounding_box().max.Z - BUEGEL_DICK
        platte = max(schnittflaechen(k, BUEGEL_DICK / 2 - 1), key=lambda f: f.area)
        voll = Pos(m[0], m[1], BUEGEL_DICK / 2 - 1) * Rectangle(*groesse(platte))
        kerben = [f for f in (voll - platte).faces() if 0.5 < f.area < 2]
        vorn = np.sign(np.mean([mitte(f)[1] for f in kerben]) - m[1])
        hinten = np.array((0.0, -vorn, 0.0))
        rechts = np.cross(hinten, np.array((0.0, 0.0, 1.0)))[:2]
        kerben_x = sorted(float((mitte(f) - m) @ rechts) for f in kerben)
        stempelflaechen = schnittflaechen(k, BUEGEL_DICK + stempel - 0.5)
        ab_links = sorted(
            float((mitte(f) - m) @ rechts) + PLATINE[0] / 2 for f in stempelflaechen
        )
        liste.append(
            {"stempel": stempel, "kerben": kerben_x, "ab_links": ab_links, "mitte": m}
        )
    return liste


def pruefe_lage_buegel(druck):
    fehler = []
    liste = lage_buegel(druck)
    if len(liste) != 3:
        fehler.append(f"{len(liste)} Bügel statt 3")
    for b in liste:
        name = f"Bügel {b['stempel']:.1f}"
        if len(b["ab_links"]) != 2 or not np.allclose(b["ab_links"], LOCH_X, atol=0.02):
            fehler.append(f"{name}: Stempel von links {np.round(b['ab_links'], 2)}")
        soll = round((b["stempel"] - STEMPEL_HOCH[0]) / 0.2) + 1
        if len(b["kerben"]) != soll or not all(x < -40 for x in b["kerben"]):
            fehler.append(
                f"{name}: Kerben {np.round(b['kerben'], 1)}, soll {soll} links"
            )
    return fehler, liste


def wandstaerke(teil, ausnahmen=(), raster=1.0):
    """Dünnste Wand: von Punkten auf der Oberfläche senkrecht nach innen bis zum Austritt.

    ausnahmen sind Zylinder (x, y, z0, z1, r), in denen nicht gemessen wird (Opferschicht).
    """
    ecken, dreiecke = teil.tessellate(0.02, 0.35)
    v = np.array([(q.X, q.Y, q.Z) for q in ecken])
    netz = pv.PolyData(v, np.hstack([[3, *t] for t in dreiecke])).clean()
    baum = vtk.vtkStaticCellLocator()
    baum.SetDataSet(netz)
    baum.BuildLocator()
    punkte = netz.points[netz.faces.reshape(-1, 4)[:, 1:]]
    duennste, ort, strahlen = 99.0, None, 0
    t, sub = vtk.reference(0.0), vtk.reference(0)
    treffer, pc = [0.0] * 3, [0.0] * 3
    for a, b, c in punkte:
        n = np.cross(b - a, c - a)
        flaeche = np.linalg.norm(n)
        if flaeche < 0.02:  # Splitter der Vernetzung
            continue
        n = n / flaeche
        laengste = max(
            np.linalg.norm(b - a), np.linalg.norm(c - b), np.linalg.norm(a - c)
        )
        k = max(1, int(np.ceil(laengste / raster)))
        for i in range(k):
            for j in range(k - i):
                u, w = (i + 1 / 3) / k, (j + 1 / 3) / k
                p = a + u * (b - a) + w * (c - a)
                if any(
                    np.hypot(p[0] - x, p[1] - y) <= r and z0 <= p[2] <= z1
                    for x, y, z0, z1, r in ausnahmen
                ):
                    continue
                start = p - n * 0.003
                strahlen += 1
                if baum.IntersectWithLine(
                    start, p - n * 6.0, 1e-6, t, treffer, pc, sub
                ):
                    d = float(np.linalg.norm(np.array(treffer) - p))
                    if d < duennste:
                        duennste, ort = d, p
    return duennste, ort, strahlen


def offene_kanten(datei):
    netz = pv.read(datei).clean(tolerance=1e-7)
    return netz.extract_feature_edges(
        boundary_edges=True,
        non_manifold_edges=True,
        feature_edges=False,
        manifold_edges=False,
    ).n_cells


def volumen(a, b):
    schnitt = a & b
    if schnitt is None:
        return 0.0
    if hasattr(schnitt, "solids"):
        return sum(s.volume for s in schnitt.solids())
    return sum(s.volume for f in schnitt for s in f.solids())


def pruefe():
    """Alle Prüfungen an den exportierten Dateien. Liefert die Liste der Fehler."""
    fehler = []
    tabelle = []

    def zeile(name, wert, ok, text):
        tabelle.append(f"  {name:52s} {wert:26s} {'ok' if ok else 'FEHLER'}")
        if not ok:
            fehler.append(text)

    druck_o = import_step(os.path.join(ZIEL, "mikrofon_probe_oberseite.step"))
    druck_b = import_step(os.path.join(ZIEL, "mikrofon_probe_buegel.step"))

    # Ein Körper je Teil, dicht, auf dem Bett
    for name, form, datei, anzahl in (
        ("Oberseite", druck_o, "mikrofon_probe_oberseite.stl", 1),
        ("Bügel", druck_b, "mikrofon_probe_buegel.stl", 3),
    ):
        koerper = form.solids()
        offen = offene_kanten(os.path.join(ZIEL, datei))
        gueltig = all(k.is_valid for k in koerper)
        zeile(
            f"{name}: Körper, offene Kanten im STL",
            f"{len(koerper)}, {offen}",
            len(koerper) == anzahl and offen == 0 and gueltig,
            f"{name}: nicht dicht oder falsche Zahl von Körpern",
        )
        b = form.bounding_box()
        passt = (
            b.min.X >= 0
            and b.min.Y >= 0
            and b.max.X <= BETT
            and b.max.Y <= BETT
            and abs(b.min.Z) < 0.001
        )
        zeile(
            f"{name}: Größe auf dem Bett",
            f"{b.size.X:.1f} x {b.size.Y:.1f} x {b.size.Z:.1f} mm",
            passt,
            f"{name}: liegt nicht auf dem Bett",
        )

    # Ausrichtung, nur aus der Druckgeometrie
    f_o, lage, ab_links, _ = pruefe_lage_oberseite(druck_o)
    zeile(
        "Stifte von außen, ab linker Leistenkante",
        " / ".join(f"{v:.2f}" for v in ab_links) + " mm",
        not f_o,
        "; ".join(f_o),
    )
    f_b, buegel_liste = pruefe_lage_buegel(druck_b)
    for b in buegel_liste:
        zeile(
            f"Bügel {b['stempel']:.1f}: Kerben links, Stempel ab links",
            f"{len(b['kerben'])}, " + " / ".join(f"{v:.2f}" for v in b["ab_links"]),
            not f_b,
            "; ".join(f_b),
        )

    # Zurück in die Einbaulage, aus den exportierten Dateien
    teil = (Pos(-BETT / 2, -BETT / 2, 0) * druck_o.solids()[0]).rotate(Axis.Y, 180)
    buegel_welt = {}
    for k in druck_b.solids():
        m = mitte(k)
        stempel = round(k.bounding_box().max.Z - BUEGEL_DICK, 2)
        buegel_welt[stempel] = Pos(-m[0], Y_SCHRAUBEN - m[1], Z_BUEGEL_UNTEN) * k

    # Haut und Löcher
    dicken = []
    for x in PORT_X:
        for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2)):
            s = strecken(teil, wx(x) + dx, wy(PORT_Y) + dy)
            dicken.append(sum(z1 - z0 for z0, z1 in s))
    zeile(
        "Haut unter den Ports (16 Stellen)",
        f"{min(dicken):.2f} bis {max(dicken):.2f} mm",
        max(abs(d - HAUT) for d in dicken) < 0.01,
        "Haut nicht 1,0 mm",
    )
    versatz = max(
        np.hypot(p[0] - wx(x), p[1] - wy(PORT_Y))
        for (p, _), x in zip(lage["loecher"], PORT_X, strict=True)
    )
    d_loch = [d for _, d in lage["loecher"]]
    zeile(
        "Hautlöcher zu den Ports: Versatz, Durchmesser",
        f"{versatz:.3f} mm, {min(d_loch):.2f} mm",
        versatz < 0.02 and max(abs(d - HAUTLOCH_D) for d in d_loch) < 0.02,
        "Hautlöcher nicht über den Ports",
    )

    # Durchdringungen und Abstände je Stempelhöhe
    for stempel in STEMPEL_HOCH:
        b = buegel_welt[stempel]
        e = einbauten(stempel)
        g = dichtung_dick(stempel)
        groesste, wo = 0.0, ""
        for tname, t in (("Oberseite", teil), ("Bügel", b)):
            for ename, k in e.items():
                v = volumen(t, k)
                if v >= groesste:
                    groesste, wo = v, f"{tname} und {ename}"
        v = volumen(teil, b)
        if v >= groesste:
            groesste, wo = v, "Oberseite und Bügel"
        zeile(
            f"Stempel {stempel}: Dichtung gepresst, Durchdringung",
            f"{g:.2f} mm, {groesste:.3f} mm³",
            groesste < 0.001,
            f"Stempel {stempel}: Durchdringung {wo}",
        )
        buchse = b.distance_to(e["buchse"])
        zeile(
            f"Stempel {stempel}: Luft Buchse zum Bügel",
            f"{buchse:.2f} mm",
            buchse >= 0.5,
            f"Stempel {stempel}: Buchse zu nah am Bügel",
        )
        for x in LOCH_X:
            stift = teil & zylinder(wx(x), Y_SCHRAUBEN, -10, -HAUT - 0.5, STIFT_D + 1)
            radial = stift.solids()[0].distance_to(b)
            # Lochgrund und Stiftende auf der Achse
            grund = strecken(b, wx(x), Y_SCHRAUBEN)[-1][1]
            spitze = strecken(teil, wx(x), Y_SCHRAUBEN)[0][0]
            axial = spitze - grund
            zeile(
                f"Stempel {stempel}: Stift bei {x:.2f}, Luft seitlich / Grund",
                f"{radial:.2f} / {axial:.2f} mm",
                radial >= 0.2 and axial >= 0.3,
                f"Stempel {stempel}: Stift klemmt oder sitzt auf",
            )

    # Schrauben und Einsätze
    s = strecken(teil, DOM_X - 0.001, Y_SCHRAUBEN)
    rest = sum(z1 - z0 for z0, z1 in s)
    zeile(
        "Material über dem Einsatz",
        f"{rest:.2f} mm",
        rest >= 1.2,
        "zu wenig über dem Einsatz",
    )
    spitze = Z_BUEGEL_OBEN - SCHRAUBE_REST - SCHEIBE[1] + SCHRAUBE_LANG
    grund = -DOM_ENDE + EINSATZ_TIEF
    zeile(
        "M2,5 x 6: im Einsatz, Luft bis Lochgrund",
        f"{spitze + DOM_ENDE:.2f} / {grund - spitze:.2f} mm",
        spitze < grund and spitze + DOM_ENDE >= 3,
        "Schraube zu lang oder zu kurz",
    )

    # Dünnste Wand
    opfer = [
        (seite * DOM_X, Y_SCHRAUBEN, -DOM_ENDE - SCHRAUBE_REST - 0.01,
         -DOM_ENDE - SCHRAUBE_REST + OPFER + 0.01, DURCHGANG_D / 2 + 0.05)
        for seite in (-1, 1)
    ]  # fmt: skip
    for name, t, aus in [("Oberseite", teil, ())] + [
        (f"Bügel {h}", buegel_welt[h], opfer) for h in STEMPEL_HOCH
    ]:
        d, ort, n = wandstaerke(t, aus)
        zeile(
            f"{name}: dünnste Wand ({n} Strahlen)",
            f"{d:.2f} mm",
            d >= MIN_WAND,
            f"{name}: Wand {d:.2f} mm bei {np.round(ort, 2)}",
        )
    for h in STEMPEL_HOCH:
        s = strecken(buegel_welt[h], DOM_X, Y_SCHRAUBEN)
        dick = sum(z1 - z0 for z0, z1 in s)
        zeile(
            f"Bügel {h}: Opferschicht über dem Durchgang",
            f"{dick:.2f} mm",
            abs(dick - OPFER) < 0.01,
            f"Bügel {h}: Opferschicht fehlt",
        )

    print("\n".join(tabelle))
    return fehler


# ---------------------------------------------------------------- Bilder

FARBEN = {
    "oberseite": (0.80, 0.66, 0.46),
    "buegel": (0.30, 0.31, 0.33),
    "platine": (0.10, 0.45, 0.20),
    "buchse": (0.93, 0.92, 0.86),
    "mikrofone": (0.72, 0.73, 0.76),
    "membranen": (0.25, 0.55, 0.85),
    "dichtungen": (0.80, 0.25, 0.20),
    "einsatz": (0.85, 0.65, 0.15),
    "scheibe": (0.60, 0.62, 0.66),
    "schraube": (0.55, 0.57, 0.60),
}


def netz(koerper):
    ecken, dreiecke = koerper.tessellate(0.02, 0.15)
    v = np.array([(q.X, q.Y, q.Z) for q in ecken])
    f = np.hstack([[3, *t] for t in dreiecke])
    return pv.PolyData(v, f)


def bild(
    formen,
    datei,
    richtung,
    oben,
    groesse_px=(1800, 1100),
    ausschnitt=None,
    bett=False,
    texte=(),
):
    """Parallelprojektion. ausschnitt = (Mitte, halbe Höhe in mm)."""
    pl = pv.Plotter(off_screen=True, window_size=groesse_px)
    pl.set_background("white")
    for name, farbe, form in formen:
        m = netz(form)
        pl.add_mesh(m, color=farbe, ambient=0.35, diffuse=0.7, specular=0.05)
        kanten = m.extract_feature_edges(feature_angle=25)
        if kanten.n_points:
            pl.add_mesh(kanten, color="black", line_width=1.5)
    if bett:
        rand = pv.Box(bounds=(0, BETT, 0, BETT, -0.02, -0.01))
        pl.add_mesh(rand.extract_feature_edges(), color="gray", line_width=2)
    for text, ort in texte:
        pl.add_point_labels(
            [ort],
            [text],
            font_size=18,
            text_color="black",
            shape=None,
            show_points=False,
            always_visible=True,
        )
    alle = pv.merge([netz(f) for _, _, f in formen])
    mitte_ = np.array(alle.center)
    if bett:
        mitte_ = np.array((BETT / 2, BETT / 2, 0))
    if ausschnitt:
        mitte_ = np.array(ausschnitt[0], dtype=float)
    pl.camera.position = tuple(mitte_ + np.array(richtung, dtype=float) * 600)
    pl.camera.focal_point = tuple(mitte_)
    pl.camera.up = oben
    pl.enable_parallel_projection()
    if ausschnitt:
        pl.camera.parallel_scale = ausschnitt[1]
    else:
        pl.reset_camera()
        pl.camera.zoom(1.25)
    pl.reset_camera_clipping_range()
    pl.screenshot(os.path.join(ZIEL, datei))
    pl.close()


def bilder(teil, buegel_teile, druck_o, druck_b):
    h = STEMPEL_HOCH[1]
    alle = {"oberseite": teil, "buegel": buegel_teile[1], **einbauten(h), **schrauben()}

    def liste(namen):
        return [(n, FARBEN[n], alle[n]) for n in namen]

    def scheibe(namen, box):
        ergebnis = []
        for n in namen:
            s = alle[n] & box
            if s is not None and s.solids():
                ergebnis.append((n, FARBEN[n], Compound(s.solids())))
        return ergebnis

    # Schnitt quer durch den Port MIC0, Blick von links
    px = wx(PORT_X[0])
    box = quader(px - 0.02, px + 0.02, -20, 20, -20, 2)
    y_text = 9.0
    bild(
        scheibe(list(alle), box),
        "1_schnitt_port.png",
        (-1, 0, 0),
        (0, 0, 1),
        groesse_px=(1800, 1000),
        ausschnitt=((px, 2.0, -6.0), 8.0),
        texte=[
            ("Haut 1,0", (px, y_text, -0.5)),
            ("Membran 0,45", (px, y_text, -1.25)),
            (f"Dichtung {dichtung_dick(h):.1f}".replace(".", ","), (px, y_text, -1.8)),
            ("Platine 1,25", (px, y_text, -2.8)),
            ("Mikrofon", (px, y_text, -4.0)),
            ("Bügel", (px, y_text, -10.0)),
        ],
    )
    # Schnitt längs durch die Mittellinie der Schraublöcher, Blick von vorn
    box = quader(-80, 80, Y_SCHRAUBEN - 0.02, Y_SCHRAUBEN + 0.02, -20, 2)
    laengs = scheibe(list(alle), box)
    bild(
        laengs,
        "2_schnitt_laengs.png",
        (0, -1, 0),
        (0, 0, 1),
        groesse_px=(2400, 420),
        ausschnitt=((0, 0, -6), 13.0),
    )
    for name, x in (("2b_schnitt_links.png", -46), ("2c_schnitt_rechts.png", 46)):
        bild(
            laengs,
            name,
            (0, -1, 0),
            (0, 0, 1),
            ausschnitt=((x, 0, -6), 13.0),
        )
    # Von innen (unten) schräg, vorne ist unten im Bild
    innen = (-0.25, -0.55, -0.8)
    bild(
        liste(
            [
                "oberseite",
                "platine",
                "buchse",
                "mikrofone",
                "buegel",
                "scheibe",
                "schraube",
            ]
        ),
        "3_innen_mit_einbauten.png",
        innen,
        (0, 1, 0),
    )
    bild(liste(["oberseite"]), "4_innen_nur_oberseite.png", innen, (0, 1, 0))
    bild(liste(["oberseite"]), "5_innen_gerade.png", (0, 0, -1), (0, 1, 0))
    bild(liste(["oberseite"]), "6_aussen_von_oben.png", (0, 0, 1), (0, 1, 0))
    # Druckplatten
    for name, form, datei in (
        ("oberseite", druck_o, "7_druckbett_oberseite.png"),
        ("buegel", druck_b, "8_druckbett_buegel.png"),
    ):
        farbe = [(name, FARBEN[name], form)]
        bild(farbe, datei, (-0.2, -0.6, 0.8), (0, 0, 1), bett=True)
        bild(
            farbe,
            datei.replace(".png", "_nah.png"),
            (-0.2, -0.6, 0.8),
            (0, 0, 1),
            ausschnitt=((BETT / 2, BETT / 2, 4), 45.0),
        )


if __name__ == "__main__":
    os.makedirs(ZIEL, exist_ok=True)
    teil = oberseite()
    buegel_teile = [buegel(h) for h in STEMPEL_HOCH]
    druck_o = druck_oberseite(teil)
    druck_b = druck_buegel(buegel_teile)
    exportiere(druck_o, "mikrofon_probe_oberseite")
    exportiere(druck_b, "mikrofon_probe_buegel")
    print(
        f"Oberseite {druck_o.volume / 1000:.1f} cm³, "
        f"Bügel zusammen {sum(s.volume for s in druck_b.solids()) / 1000:.1f} cm³"
    )
    fehler = pruefe()
    for z in fehler:
        print("  FEHLER " + z)
    print("  keine Fehler" if not fehler else f"  {len(fehler)} Fehler")
    bilder(teil, buegel_teile, druck_o, druck_b)
    print("fertig:", ZIEL)
    raise SystemExit(1 if fehler else 0)
