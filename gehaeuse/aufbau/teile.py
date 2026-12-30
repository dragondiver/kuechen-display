"""Teile, Druckplatten und Montageschritte für die Aufbau-Animation.

Das ist ein Schaubild und keine Druckdatei. Außenform und Kameraaufnahme sind festgelegt
(gehaeuse/zielentwurf, #6), alles andere hier ist ein Vorschlag, damit man den Zusammenbau
ansehen und prüfen kann. Das Skript rechnet jeden Montageweg durch, prüft den Platz
für den Schraubendreher und meldet beides.

Achsen wie in entwurf_o.py: x quer, y Tiefe (vorn negativ), z Höhe, Maße in mm.
An der Front zusätzlich: s die Schräge hinauf, t von der Frontfläche nach innen.

    uv run --with build123d --with trimesh --with manifold3d python gehaeuse/aufbau/teile.py
"""

import base64
import json
import math
import os
import sys

import numpy as np
import trimesh
from build123d import (
    Axis,
    Box,
    Cone,
    Cylinder,
    Plane,
    Polygon,
    Pos,
    Rot,
    SlotOverall,
    Sphere,
    extrude,
    fillet,
    offset,
)

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(os.path.dirname(HIER))
ZIEL = os.path.join(WURZEL, "docs", "entwuerfe", "aufbau", "teile.js")

# --- Zielentwurf (gehaeuse/zielentwurf/README.md)
B, TIEF, SCHRAEGE, GRAD = 235.0, 105.0, 150.0, 75.0
C, S = math.cos(math.radians(GRAD)), math.sin(math.radians(GRAD))
H = SCHRAEGE * S
YV, YH = -TIEF / 2, TIEF / 2
BILD_X, BILD_S = -16.3, 69.0  # Bildmitte
BILD_B, BILD_H = 172.82, 108.24
SPALTE = 93.0  # Bedienspalte

# --- am Teil gemessen (#3, #4, #6)
GLAS = (194.0, 119.0, 1.55)
KAM_S = 134.0
KAM_VORN = 8.5  # Platinenvorderseite hinter der Frontfläche
LS_RAHMEN, LS_KORB_R, LS_TIEF = 66.5, 31.0, 28.5
MIK = (110.0, 11.0, 1.25)
MIK_PORTS = [p - 55 for p in (5.45, 38.45, 71.45, 104.45)]
MIK_LOECHER = [p - 55 for p in (23.70, 86.06)]

# --- vom Foto geschätzt: muss Florian noch messen (#4, #18)
STAPEL = (88.0, 56.0, 88.0)
KERN = 46.0

# --- Annahmen
WAND = 3.0
DACH = 3.4  # 1 Haut + 0,45 Membran + 0,7 Dichtung + 1,25 Platine (#6)
FRONT_TIEF = 7.0  # so weit läuft die weiße Front oben und unten um die Kante

VORN = Plane(origin=(0, YV, 0), x_dir=(1, 0, 0), z_dir=(0, -S, C)).location


def q(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def fq(x0, x1, s0, s1, t0, t1):
    """Quader an der Front."""
    return VORN * q(x0, x1, s0, s1, -t1, -t0)


def fz(x, s, r, t0, t1, r1=None):
    """Zylinder oder Kegel an der Front; r an der Stelle t0, r1 an t1."""
    p = VORN * Pos(x, s, -(t0 + t1) / 2)
    return p * (Cylinder(r, t1 - t0) if r1 is None else Cone(r1, r, t1 - t0))


def zyl(x, y, z0, z1, r):
    return Pos(x, y, (z0 + z1) / 2) * Cylinder(r, z1 - z0)


def zx(x0, x1, y, z, r):
    return Pos((x0 + x1) / 2, y, z) * Rot(0, 90, 0) * Cylinder(r, abs(x1 - x0))


def zy(y0, y1, x, z, r):
    return Pos(x, (y0 + y1) / 2, z) * Rot(90, 0, 0) * Cylinder(r, abs(y1 - y0))


def yz(s, t):
    return (YV + s * C + t * S, s * S - t * C)


def prisma(punkte, x0, x1):
    return Pos(x0, 0, 0) * extrude(Plane.YZ * Polygon(*punkte, align=None), x1 - x0, dir=(1, 0, 0))


def aussen(x0, x1):
    """Außenform des Zielentwurfs, vordere Kanten oben und unten mit 7 mm Radius."""
    k = prisma([(YV, 0), yz(SCHRAEGE, 0), (YH, H), (YH, 0)], x0, x1)
    kanten = [
        e
        for e in k.edges().filter_by(Axis.X)
        if e.center().Y < YV + 1 or abs(e.center().Y - yz(SCHRAEGE, 0)[0]) < 1
    ]
    return fillet(kanten, 7)


teile = {}  # Name -> Liste (Stoff, Körper)


def teil(name, stoff, koerper):
    teile.setdefault(name, []).append((stoff, koerper))


SCHRAUBEN = []  # für die Werkzeugprüfung


def schraube(name, ort, richtung, r, laenge, stoff="stahl"):
    """Zylinderkopfschraube: ort = Auflage des Kopfs, richtung = wohin das Gewinde zeigt."""
    SCHRAUBEN.append((name, ort, richtung, 2 * r))
    pl = Plane(origin=ort, z_dir=richtung).location
    k = pl * Pos(0, 0, laenge / 2) * Cylinder(r, laenge)
    kopf = pl * Pos(0, 0, -r) * Cylinder(r * 1.83, 2 * r)
    kopf -= pl * Pos(0, 0, -2 * r + 0.6) * Cylinder(r * 0.95, 1.4)
    teil(name, stoff, k + kopf)


# Senkkopf M3 unter dem Boden (30.12.2026, #5): Kopf nach Norm 5,5 mm, Florians Schrauben haben etwa 5,3 mm
SENK_KOPF_R, SENK_LOCH_R = 2.75, 3.0
SENK_TIEF = SENK_LOCH_R - SENK_KOPF_R  # Kegel 90 Grad: so weit liegt der Kopf unter der Fläche


def senkloch(x, y):
    """Durchgangsloch im Boden mit Senkung von unten."""
    return zyl(x, y, -1, 4, 1.7) + Pos(x, y, (SENK_LOCH_R - 1.7) / 2) * Cone(SENK_LOCH_R, 1.7, SENK_LOCH_R - 1.7)


def senkschraube(name, x, y, laenge=8):
    """Senkkopfschraube M3 von unten in den Boden. Die Länge zählt mit Kopf."""
    SCHRAUBEN.append((name, (x, y, SENK_TIEF), (0, 0, 1), 0.0))
    kegel = SENK_KOPF_R - 1.5
    k = zyl(x, y, SENK_TIEF, SENK_TIEF + laenge, 1.5) + Pos(x, y, SENK_TIEF + kegel / 2) * Cone(SENK_KOPF_R, 1.5, kegel)
    for a, b in ((1.4, 0.3), (0.3, 1.4)):  # Kreuzschlitz
        k -= q(x - a, x + a, y - b, y + b, SENK_TIEF - 1, SENK_TIEF + 0.9)
    teil(name, "stahl", k)


def fp(x, s, t):
    y, z = yz(s, t)
    return (x, y, z)


REIN, RAUS = (0, S, -C), (0, -S, C)  # Richtungen quer zur Front

# ------------------------------------------------------------------ Frontplatte
FRONT_X = B / 2  # volle Breite: von vorn keine Holzkante (23.12.2026)
hohl = prisma(
    [yz((WAND + WAND * C) / S, WAND), yz((H - WAND + WAND * C) / S, WAND), (YH + 9, H - WAND), (YH + 9, WAND)],
    -B,
    B,
)
scheibe = fq(-B, B, -20, SCHRAEGE + 20, 0, FRONT_TIEF)
BLECH = 1.5  # so dick ist die weiße Kante, von der Seite gesehen


def wange(d, x0, x1):
    """Platz für die Holzseite hinter der weißen Kante, d = Fuge.

    Beide Rundungen haben denselben Mittelpunkt wie die 7-mm-Rundung außen, damit die Kante überall gleich dick ist.
    Unten läuft die Innenseite längs der Montagerichtung, sonst ginge die Haube nicht auf die Front.
    """
    b = BLECH + d
    r = 7 - b
    s0 = (7 + 7 * C) / S - r
    oben_ = yz((H - b + b * C) / S, b)
    k = prisma([yz(s0, b), oben_, (YH + 9, H - b), (YH + 9, -20), yz(s0, 60)], x0, x1)
    nah = lambda e, o: math.hypot(e.center().Y - o[0], e.center().Z - o[1]) < 0.5
    k = fillet([e for e in k.edges().filter_by(Axis.X) if nah(e, oben_)], r)
    return fillet([e for e in k.edges().filter_by(Axis.X) if nah(e, yz(s0, b))], r)


RAND = B / 2 - WAND - 0.2
front = (aussen(-FRONT_X, FRONT_X) & scheibe) - (hohl & q(-RAND, RAND, -B, B, -B, B))
front -= wange(0, RAND - 0.001, B) + wange(0, -B, -RAND + 0.001)
GX0, GX1 = BILD_X - GLAS[0] / 2, BILD_X + GLAS[0] / 2
GS0, GS1 = BILD_S - GLAS[1] / 2, BILD_S + GLAS[1] / 2
front -= fq(GX0 - 0.5, GX1 + 0.5, GS0 - 0.5, GS1 + 0.5, 1.0, 3.5)
front -= fq(BILD_X - BILD_B / 2 - 1, BILD_X + BILD_B / 2 + 1, BILD_S - BILD_H / 2 - 1, BILD_S + BILD_H / 2 + 1, -1, 2)
# Kameraaufnahme, Maße aus dem fünften Probestück (#6)
front -= fz(BILD_X, KAM_S, 4.45, -1, 4)
front -= fz(BILD_X, KAM_S, 4.95, -0.001, 0.5, 4.45)
front -= fz(BILD_X, KAM_S, 4.9, 2.0, 3.5)
KAM_L = [(sx * 10.5, KAM_S + d) for d in (0.0, 12.5) for sx in (-1, 1)]
for dx, s in KAM_L:
    front += fz(BILD_X + dx, s, 3.2, 3.0, KAM_VORN, 2.2)
    front -= fz(BILD_X + dx, s, 0.95, KAM_VORN - 4.5, KAM_VORN + 1)
i, a = 5.9, 7.5
front += fq(BILD_X - a, BILD_X - i, GS1 + 1, KAM_S + a, 3, 5.5)
front += fq(BILD_X + i, BILD_X + a, GS1 + 1, KAM_S + a, 3, 5.5)
front += fq(BILD_X - a, BILD_X + a, KAM_S + i, KAM_S + a, 3, 5.5)
# Bedienspalte
SK_S = BILD_S + BILD_H / 2 + 1 - 28.8  # Oberkante auf Höhe des Bildfensters
front -= fq(SPALTE - 4.3, SPALTE + 4.3, SK_S - 28.8, SK_S + 28.8, -1, 4)
KNOPF = {"lautstaerke": 47.0, "einaus": 27.0}
for s in KNOPF.values():
    front -= fz(SPALTE, s, 3.8, -1, 4)
front -= fz(SPALTE + 11, 27, 1.6, -1, 4)
# Dome für den Displayhalter und für die Seiten
LCD_HINTEN = 1 + GLAS[2] + 4.8
HALTER_D = [(-75, 137.0), (45, 137.0), (90, 37.0), (90, 12.0)]
FRONT_D = [(-108, 138.0), (108, 138.0), (108, 12.0)]
einsaetze = {k: [] for k in ("front", "oben", "chassis", "rueckdeckel", "rueckdeckel_usb", "seite_l_unten", "seite_l_kammer", "seite_r_unten", "seite_r_kammer")}
for x, s in HALTER_D:
    front += fz(x, s, 3.7, 3, LCD_HINTEN)
    front -= fz(x, s, 2.0, 1.4, LCD_HINTEN + 1)
    einsaetze["front"].append(fz(x, s, 2.1, LCD_HINTEN - 5.7, LCD_HINTEN))
for x, s in FRONT_D:
    front += fz(x, s, 4, 3, 9)
    front -= fz(x, s, 2.0, 2.8, 10)
    einsaetze["front"].append(fz(x, s, 2.1, 3.3, 9))

# ------------------------------------------------------------------ Display, Halter, Kamera
LX0, LX1 = GX0 + 7.44, GX1 - 2.0
DM = (LX0 + LX1) / 2
teil("display", "glas", fq(GX0, GX1, GS0, GS1, 1.0, 1 + GLAS[2]))
teil("display", "schwarz", fq(LX0, LX1, GS0 + 2, GS1 - 2, 1 + GLAS[2], LCD_HINTEN))
teil("display", "platine_blau", fq(DM - 55, DM + 55, BILD_S - 48.75, BILD_S + 48.75, LCD_HINTEN, LCD_HINTEN + 1.6))
PB = LCD_HINTEN + 1.6
for x, y, b, h, t in ((-10, 5, 12, 12, 1.4), (22, -12, 7, 7, 1.2), (-30, 20, 9, 5, 1.6), (30, 25, 14, 4, 2.0), (12, 30, 6, 6, 1.2)):
    teil("display", "chip", fq(DM + x - b / 2, DM + x + b / 2, BILD_S + y - h / 2, BILD_S + y + h / 2, PB, PB + t))
teil("display", "weiss", fq(DM - 52, DM - 47, BILD_S - 12, BILD_S + 12, PB, PB + 3))  # Buchse Flachbandkabel
teil("display", "weiss", fq(DM - 50, DM - 38, BILD_S - 44, BILD_S - 38, PB, PB + 5))  # 5 V
for x in (-29, 29):
    for s in (-24.5, 24.5):
        teil("display", "messing", fz(DM + x, BILD_S + s, 2.5, PB, PB + 8))

h0, h1 = LCD_HINTEN, LCD_HINTEN + 3
halter = fq(LX0 + 0.5, LX1 - 0.5, GS0 + 2.5, GS1 - 2.5, h0, h1)
halter -= fq(LX0 + 8, LX1 - 8, GS0 + 9.5, GS1 - 9.5, h0 - 1, h1 + 1)
halter -= fq(BILD_X - 15, BILD_X + 15, 122.5, 140, h0 - 1, h1 + 1)  # frei für die Kamera
for x, s in HALTER_D[:2]:
    halter += fq(x - 5, x + 5, 120, s + 4.5, h0, h1)
for x, s in HALTER_D[2:]:
    halter += fq(LX1 - 6, x + 4.5, s - 4, s + 4, h0, h1)
for x, s in HALTER_D:
    halter -= fz(x, s, 1.7, h0 - 1, h1 + 1)
    schraube("schr_halter", fp(x, s, h1), RAUS, 1.5, 6)
teil("halter", "innen", halter)

kv, kh = KAM_VORN, KAM_VORN + 1.12
ko = KAM_S + 14.5
platine = fq(BILD_X - 12.55, BILD_X + 12.55, ko - 23.8, ko, kv, kh)
for dx, s in KAM_L:
    platine -= fz(BILD_X + dx, s, 1.1, kv - 1, kh + 1)
teil("kamera", "platine_gruen", platine)
teil("kamera", "silber", fq(BILD_X - 5.4, BILD_X + 5.4, KAM_S - 5.4, KAM_S + 5.4, 3, 8.4))
teil("kamera", "linse", fz(BILD_X, KAM_S, 3.55, 0.3, 3))
teil("kamera", "schwarz", fq(BILD_X - 9.8, BILD_X + 9.8, ko - 23.8, ko - 18.1, kh, kh + 2.45))
for n in (0, 3):  # zwei Schrauben diagonal halten (28.11.2026)
    schraube("schr_kamera", fp(BILD_X + KAM_L[n][0], KAM_L[n][1], kh), RAUS, 1.0, 6)

# ------------------------------------------------------------------ Bedienspalte
diff = fq(SPALTE - 6.5, SPALTE + 6.5, SK_S - 30.5, SK_S + 30.5, 3, 3.8)
diff += fq(SPALTE - 4.2, SPALTE + 4.2, SK_S - 28.7, SK_S + 28.7, 0.4, 3)
for n in range(10):
    lang = 4.6 if n % 3 == 0 else 2.8
    diff -= fq(SPALTE - 4.3, SPALTE - 4.3 + lang, SK_S - 27.5 + n * 6, SK_S - 26.5 + n * 6, 0, 0.8)
teil("diffusor", "diffusor", diff)
teil("ledstreifen", "platine_blau", fq(SPALTE - 5, SPALTE + 5, SK_S - 29, SK_S + 29, 5.4, 7))
for n in range(8):
    s = SK_S - 24.5 + n * 7
    teil("ledstreifen", "led", fq(SPALTE - 2.5, SPALTE + 2.5, s - 2.5, s + 2.5, 3.9, 5.4))
for name, s in KNOPF.items():
    k = "drehgeber" if name == "lautstaerke" else "taster"
    teil(k, "silber", fq(SPALTE - 6, SPALTE + 6, s - 6, s + 6, 3, 10))
    teil(k, "silber", fz(SPALTE, s, 3.0, -5.5, 3))
    teil(k, "chip", fq(SPALTE - 5, SPALTE + 5, s - 5, s + 5, 10, 15))
    kn = fz(SPALTE, s, 6, -8, -0.3)
    kn -= VORN * Pos(SPALTE, s, 8 + 14 - 1.4) * Rot(90, 0, 0) * Sphere(14)
    kn -= fz(SPALTE, s, 3.05, -5.7, 1)
    teil("knopf_" + name, "orange" if name == "einaus" else "grau", kn)
    marke = fq(SPALTE - 0.5, SPALTE + 0.5, s + 2.4, s + 5, -7.9, -7) if name == "lautstaerke" else fz(SPALTE, s + 4, 0.8, -7.9, -7)
    teil("knopf_" + name, "weiss", marke)
teil("statusled", "led", fz(SPALTE + 11, 27, 1.5, -0.4, 5))
teil("statusled", "chip", fz(SPALTE + 11, 27, 2.2, 5, 8))

# ------------------------------------------------------------------ Oberseite mit Mikrofonleiste
ZD = H - DACH
IX = B / 2 - WAND
PX = IX - 0.2
hinter_front = fq(-B, B, -50, SCHRAEGE + 50, FRONT_TIEF + 0.1, 300)
oben = aussen(-PX, PX) & q(-B, B, -80, YH, ZD, H + 1) & hinter_front
MY = (yz(SCHRAEGE, 0)[0] + YH) / 2
oben -= q(BILD_X - 56, BILD_X + 56, MY - 6.2, MY + 6.2, ZD - 1, H - 1)
oben -= q(BILD_X - 10, BILD_X + 11, MY + 6, MY + 14, ZD - 1, ZD + 0.8)  # Kabel flach nach hinten
oben -= q(BILD_X - 14, BILD_X + 14, -12, 0, ZD - 1, ZD + 1)  # mehr Luft über der Kameraplatine
for p in MIK_PORTS:
    oben -= zyl(BILD_X + p, MY - 0.1, H - 3, H + 1, 1.0)
for p in MIK_LOECHER:
    oben += zyl(BILD_X + p, MY - 0.04, ZD - 1, H - 0.5, 1.5)
BX = 62.0
for sx in (-1, 1):
    oben += zyl(BILD_X + sx * BX, MY, H - 6.95, ZD + 0.5, 4.5)
    oben -= zyl(BILD_X + sx * BX, MY, H - 8, H - 1.25, 1.7)
    einsaetze["oben"].append(zyl(BILD_X + sx * BX, MY, H - 6.95, H - 1.25, 1.75))
# y = 23 lässt dem Schraubendreher für die oberen Frontschrauben Platz
OBEN_D = [(sx * 106, y) for sx in (-1, 1) for y in (23, 37)]
for x, y in OBEN_D:
    oben += zyl(x, y, 134, ZD + 0.5, 4.2)
    oben -= zyl(x, y, 133, 140.3, 2.0)
    einsaetze["oben"].append(zyl(x, y, 134, 139.7, 2.1))
    schraube("schr_oben", (x, y, 130), (0, 0, 1), 1.5, 8)
# Rückdeckel: zwei Haken greifen vor diese Leisten, unten halten ihn zwei Schrauben durch den Boden
HAKEN_X, LASCHE_X = (-55, 55), (-78, 78)
for x in HAKEN_X:
    oben += q(x - 9, x + 9, 46.8, 49.3, ZD - 3, ZD + 0.5)
haut = H - 1
for p in MIK_PORTS:
    r = zyl(BILD_X + p, MY - 0.1, haut - 0.45, haut, 4) - zyl(BILD_X + p, MY - 0.1, haut - 1, haut + 1, 2)
    teil("membranen", "membran", r + zyl(BILD_X + p, MY - 0.1, haut - 0.12, haut - 0.02, 2.05))
    teil("dichtungen", "epdm", zyl(BILD_X + p, MY - 0.1, haut - 1.15, haut - 0.45, 4.6) - zyl(BILD_X + p, MY - 0.1, haut - 2, haut, 2))
mz1 = haut - 1.15
mz0 = mz1 - MIK[2]
leiste = q(BILD_X - 55, BILD_X + 55, MY - 5.5, MY + 5.5, mz0, mz1)
for p in MIK_LOECHER:
    leiste -= zyl(BILD_X + p, MY - 0.04, mz0 - 1, mz1 + 1, 1.575)
teil("mikrofonleiste", "platine_schwarz", leiste)
teil("mikrofonleiste", "weiss", q(BILD_X - 55 + 47.45, BILD_X - 55 + 63.91, MY - 0.67, MY + 5.5, mz0 - 2.07, mz0))
for p in MIK_PORTS:
    teil("mikrofonleiste", "silber", q(BILD_X + p - 1.8, BILD_X + p + 1.8, MY - 1.6, MY + 1.4, mz0 - 1.2, mz0))
bz = H - 6.95


def buegel(stempel, dx=0.0, dy=0.0):
    b = q(BILD_X - BX - 5, BILD_X + BX + 5, MY - 5, MY + 5, bz - 2, bz)
    for p in MIK_LOECHER:
        b += zyl(BILD_X + p, MY - 0.04, bz - 0.5, bz + stempel, 3)
        b -= zyl(BILD_X + p, MY - 0.04, bz + stempel - 2.5, bz + stempel + 1, 1.65)
    for sx in (-1, 1):
        b -= zyl(BILD_X + sx * BX, MY, bz - 3, bz + 1, 1.4)
    return Pos(dx, dy, 0) * b


teil("buegel", "innen", buegel(mz0 - bz))
for sx in (-1, 1):
    schraube("schr_buegel", (BILD_X + sx * BX, MY, bz - 2), (0, 0, 1), 1.25, 6)

# ------------------------------------------------------------------ Seiten, Lautsprecher, Kammern
LY, LZ = 10.0, 52.0
KX, KW = 68.0, 1.6  # innere Lage und Wandstärke der Kammer
KAMMER_D = [(-10, 12), (34, 12), (14, 105)]
BODEN_D = {-1: [-26, 22], 1: [2, 22]}  # rechts vorn muss die untere Frontschraube frei bleiben


# unten in Montagerichtung abgeschrägt, sonst streift die Haube beim Aufsetzen die Front
einzug = hohl & fq(-B, B, (WAND + FRONT_TIEF * C) / S + 0.15, 300, -20, 300)


def seite(sx):
    n = "seite_" + ("r" if sx > 0 else "l")
    x0, x1 = (IX, B / 2) if sx > 0 else (-B / 2, -IX)
    n0, n1 = (IX - 11.5, IX + 0.5) if sx > 0 else (-IX - 0.5, -IX + 11.5)
    k = aussen(x0, x1)
    k -= fq(-B, B, -20, SCHRAEGE + 20, -5, FRONT_TIEF + 0.1) - wange(0.1, -B, B)
    for r in range(-6, 7):
        z = r * 4.6
        halb = math.sqrt(max(31.0**2 - z * z, 0)) - 1.0
        if halb < 4:
            continue
        for v in (-1, 1):
            lang = halb - 2.0
            schlitz = Plane.YZ * Pos(LY + v * (2 + lang / 2), LZ + z) * SlotOverall(lang, 2.0)
            k -= Pos(x0 - 1, 0, 0) * extrude(schlitz, 5, dir=(1, 0, 0))
    for y in BODEN_D[sx]:
        k += q(n0, n1, y - 5, y + 5, WAND + 0.1, 12)
        k -= zyl(sx * 108, y, 0, 10, 2.0) & q(-B, B, -B, B, WAND, 12)
        einsaetze[n + "_unten"].append(zyl(sx * 108, y, 3.1, 8.8, 2.1))
    for x, y in OBEN_D:
        if x * sx > 0:
            k += q(n0, n1, y - 5, y + 5, 130, 133.9)
            k -= zyl(x, y, 129, 135, 1.7)
    for x, s in FRONT_D:
        if x * sx > 0:
            k += fq(n0, n1, s - 4.5, s + 4.5, 9.1, 13)
            k -= fz(x, s, 1.7, 8, 14)
    for y, z in KAMMER_D:
        k += zx(sx * 108, sx * (IX + 0.5), y, z, 4)
        k -= zx(sx * 107, sx * (B / 2 - 1.5), y, z, 2.0)
        einsaetze[n + "_kammer"].append(zx(sx * 108, sx * 113.7, y, z, 2.1))
    return k


def kammer(sx):
    """Geschlossene Kammer hinter dem Lautsprecher; vorn folgt sie der Schräge."""
    prof = [yz(21.9, 16), yz(54, 16), yz(56.5, 13.5), yz(107, 13.5), (47, 99.9), (47, 17)]
    a0, a1 = (KX, IX - 0.05) if sx > 0 else (-IX + 0.05, -KX)
    i0, i1 = (KX + KW, IX + 5) if sx > 0 else (-IX - 5, -KX - KW)
    innen = Pos(i0, 0, 0) * extrude(offset(Plane.YZ * Polygon(*prof, align=None), -KW), i1 - i0, dir=(1, 0, 0))
    k = prisma(prof, a0, a1)
    if sx > 0:  # Aussparung für die Klammer der USB-C-Buchse im Rückdeckel
        k -= q(60, 82.6, 36, 60, 10, 36)
        innen -= q(60, 82.6 + KW, 36 - KW, 60, 10, 36 + KW)
    k -= innen
    r = LS_RAHMEN / 2 + 0.3
    k -= q(*sorted((sx * (IX - 3.3), sx * (IX + 1))), LY - r, LY + r, LZ - r, LZ + r)
    for y, z in KAMMER_D:
        k += (zx(sx * 104, sx * 107.9, y, z, 4) + q(*sorted((sx * 104, sx * 107.9)), y - 4, y + 4, *sorted((z, 18 if z < 50 else 99)))) - innen
        k -= zx(sx * 103, sx * 109, y, z, 1.7)
    return k, innen


volumen = {}
for sx, n in ((-1, "l"), (1, "r")):
    teil("seite_" + n, "holz", seite(sx))
    k, innen = kammer(sx)
    teil("kammer_" + n, "innen", k)
    luft = innen & q(*sorted((sx * (KX + KW), sx * (IX - 3))), -60, 60, 0, 150)
    ls = q(*sorted((sx * (IX - 3), sx * (IX - 0.02))), LY - LS_RAHMEN / 2, LY + LS_RAHMEN / 2, LZ - LS_RAHMEN / 2, LZ + LS_RAHMEN / 2)
    ls -= zx(sx * (IX - 4), sx * (IX + 1), LY, LZ, 29)
    for wy in (-1, 1):
        for wz in (-1, 1):
            ls -= zx(sx * (IX - 4), sx * (IX + 1), LY + wy * 26.7, LZ + wz * 26.7, 2.25)
    teil("lautsprecher_" + n, "chip", ls)
    x3 = IX - 3
    korb = Pos(sx * (x3 - 5), LY, LZ) * Rot(0, 90, 0) * Cylinder(LS_KORB_R, 10)
    konus = Pos(sx * (x3 - 13.5), LY, LZ) * Rot(0, 90 * sx, 0) * Cone(22, LS_KORB_R, 7)
    magnet = Pos(sx * (x3 - 22.75), LY, LZ) * Rot(0, 90, 0) * Cylinder(22, 11.5)
    teil("lautsprecher_" + n, "schwarz", korb + konus)
    teil("lautsprecher_" + n, "silber", magnet)
    teil("lautsprecher_" + n, "membran", Pos(sx * (x3 + 1.2), LY, LZ) * Rot(0, 90 * sx, 0) * Cone(12, 28, 2.4))
    # schwarzer Bezug hinter den Langlöchern (22.12.2026, #3): Bespannstoff von Dynavox, Befestigung offen
    teil("lautsprecher_" + n, "gummi", zx(sx * (IX - 0.5), sx * (IX - 0.05), LY, LZ, 28.9))
    volumen[n] = (luft.volume - (korb + konus + magnet).volume) / 1e6
    for y, z in KAMMER_D:
        schraube("schr_kammer_" + n, (sx * 104, y, z), (sx, 0, 0), 1.5, 8)
for x, s in FRONT_D:
    schraube("schr_front", fp(x, s, 13), RAUS, 1.5, 8)

# ------------------------------------------------------------------ Boden, Rückdeckel
boden = q(-PX, PX, -80, YH - WAND - 0.1, 0, WAND) & hinter_front
for sx in (-1, 1):
    for y in BODEN_D[sx]:
        boden -= senkloch(sx * 108, y)
        senkschraube("schr_boden", sx * 108, y)
CH = (-64.0, 52.0)
boden += q(CH[0] - 3.5, CH[0] - 0.5, -6, 48, 2.5, 8) + q(CH[1] + 0.5, CH[1] + 3.5, -6, 48, 2.5, 8)
CH_D = [(-58, 20), (48.5, 20)]
for x, y in CH_D:
    boden -= senkloch(x, y)
    senkschraube("schr_chassis", x, y)
for x in LASCHE_X:
    boden -= senkloch(x, 45)
    senkschraube("schr_rueck", x, 45)
teil("boden", "innen", boden)
# Vier Gummifüße 13 × 13 × 4 mm tragen das Gerät, der Sockel verdeckt sie und hängt 0,5 mm über der Platte (#5).
# Die hinteren sitzen möglichst weit hinten, sonst kippt das Gerät beim Tippen oben aufs Bild leichter.
# Der Sockel lässt alle Schrauben im Boden frei.
sockel = q(-103, 103, -40, 40, -3.5, -0.01) - q(-95, 95, -32, 32, -5, 1)
for sx in (-1, 1):
    ecke = sorted((sx * 82, sx * 103)), sorted((sx * 83.7, sx * 97.3))
    sockel += q(*ecke[0], 31, 49, -3.5, -0.01)
    sockel -= q(*ecke[1], 20, 47, -5, 1)
    for y in (-25.2, 40.2):
        x = sx * (90.5 if y > 0 else 88.2)
        teil("fuesse", "gummi", q(x - 6.5, x + 6.5, y - 6.5, y + 6.5, -4, -0.01))
teil("sockel", "schwarz", sockel)

rueck = q(-PX, PX, YH - WAND, YH, 0, ZD - 0.4)
for z0, reihen in ((H - 32, 5), (10, 2)):
    for r in range(reihen):
        for v in (-1, 1):
            sl = Plane.XZ * Pos(v * 36, z0 + r * 4.6) * SlotOverall(64, 2.0)
            rueck -= Pos(0, YH + 1, 0) * extrude(sl, 6, dir=(0, -1, 0))
# Ladebuchse HuaLiSiJi (30.12.2026, #5). Aus dem Händlerbild: Flansch 24 × 10,2 × 5, mit Knickschutz 35 lang.
# Vom Bild geschätzt, nach der Lieferung messen: Kragen 1,3 vor dem Flansch, Körper 11,6 × 9.
# Der Flansch liegt in einer Tasche, dort ist die Wand nur so dick wie der Kragen lang. So geht der Stecker ganz hinein.
USB = (61.0, 25.0)
USB_WAND, USB_KRAGEN, USB_FLANSCH = 1.4, 1.3, 5.0
KL_LUFT = 0.5  # Klammer bis Dom: Sie klemmt auch noch, wenn der Flansch bis 0,4 mm dünner ist
UX, UZ = USB
UF = YH - USB_WAND  # Vorderseite des Flanschs
USB_SCHR = (UX - 16.6, UX + 16.6)
rueck -= q(UX - 5, UX + 5, YH - 5, YH + 1, UZ - 2.2, UZ + 2.2)
rueck -= q(UX - 12.3, UX + 12.3, YH - WAND - 1, UF, UZ - 5.4, UZ + 5.4)
KL1 = UF - USB_FLANSCH - 2.0  # Klammer: Platte 3 mm, zwei Füße von 2 mm drücken auf die Ohren des Flanschs
for x in USB_SCHR:
    dom = zy(KL1 + KL_LUFT, YH - WAND + 0.5, x, UZ, 4)
    rueck += dom
    rueck -= zy(KL1, KL1 + 6.4, x, UZ, 2.0)
    einsaetze["rueckdeckel_usb"].append(zy(KL1 + KL_LUFT, KL1 + KL_LUFT + 5.7, x, UZ, 2.1))
    schraube("schr_usb", (x, KL1 - 3, UZ), (0, 1, 0), 1.5, 8)
klammer = q(UX - 20.6, UX + 20.6, KL1 - 3, KL1, UZ - 5.5, UZ + 8.5)
for v in (-1, 1):
    klammer += q(*sorted((UX + v * 6.4, UX + v * 12)), KL1 - 1, UF - USB_FLANSCH - 0.05, UZ - 4.5, UZ + 4.5)
klammer -= q(UX - 6.4, UX + 6.4, KL1 - 4, UF, UZ - 6, UZ + 4.9)  # nach unten offen, geht über das Kabel
for x in USB_SCHR:
    klammer -= zy(KL1 - 4, KL1 + 1, x, UZ, 1.7)
teil("usbklammer", "innen", klammer)
for x in HAKEN_X:
    rueck += q(x - 7, x + 7, 43.4, 50, ZD - 7, ZD - 3.6) + q(x - 7, x + 7, 43.4, 46.2, ZD - 7, ZD - 0.6)
for x in LASCHE_X:
    rueck += q(x - 6, x + 6, 40.5, 50, 3.35, 12)
    rueck -= zyl(x, 45, 2, 10.5, 2.0)
    einsaetze["rueckdeckel"].append(zyl(x, 45, 3.4, 9.1, 2.1))
teil("rueckdeckel", "holz", rueck)
# derselbe schwarze Bespannstoff wie an den Seiten, unten vor der Zuluft, oben erst nach der Temperaturmessung (#5)
RY = YH - WAND
teil("rueckstoff", "gummi", q(-71, 71, RY - 0.45, RY - 0.05, 6.5, 18.5) + q(-71, 71, RY - 0.45, RY - 0.05, H - 35, H - 11))
flansch = Pos(UX, UF - USB_FLANSCH / 2, UZ) * Rot(90, 0, 0) * extrude(SlotOverall(24, 7.8), USB_FLANSCH / 2, both=True)
flansch += q(UX - 5.8, UX + 5.8, UF - USB_FLANSCH, UF, UZ - 5.1, UZ + 5.1)
teil("usbbuchse", "schwarz", flansch + q(UX - 5.8, UX + 5.8, UF - 28.5, UF - 4, UZ - 4.5, UZ + 4.5) + zy(UF - 35, UF - 28, UX, UZ, 3.5))
teil("usbbuchse", "silber", q(UX - 4.45, UX + 4.45, UF - 1, UF + USB_KRAGEN, UZ - 1.6, UZ + 1.6) - q(UX - 4.1, UX + 4.1, UF, YH + 1, UZ - 1.25, UZ + 1.25))

# ------------------------------------------------------------------ Chassis, Pi-Stapel, Kernplatine
ZC = 6.0
SY1 = YH - WAND - 2
SY0 = SY1 - STAPEL[1]
chassis = q(CH[0], CH[1], SY0, SY1, WAND + 0.3, ZC)
KH = -49.5  # Halteplatte der Kernplatine, steht links neben dem Stapel
chassis += q(KH, KH + 3, -4, 46, ZC - 0.5, 80) - q(KH - 1, KH + 4, 6, 36, 14, 70)
for x, y in CH_D:
    chassis += zyl(x, y, ZC - 0.5, 10, 3.2) if x > 0 else zyl(x, y, ZC - 0.5, 10, 4)
    chassis -= zyl(x, y, 2, 9.4, 2.0)
    einsaetze["chassis"].append(zyl(x, y, WAND + 0.4, 9.1, 2.1))
KY, KZ = 21.0, 52.0
for y in (-19.5, 19.5):
    for z in (-19.5, 19.5):
        chassis += zx(KH - 2, KH + 0.5, KY + y, KZ + z, 3)
        chassis -= zx(KH - 3, KH + 4, KY + y, KZ + z, 1.05)
        schraube("schr_kern", (KH - 3.6, KY + y, KZ + z), (1, 0, 0), 1.25, 6)
kp = q(KH - 3.6, KH - 2, KY - 23, KY + 23, KZ - 23, KZ + 23)
teil("kernplatine", "platine_schwarz", kp)
kx = KH - 3.6
teil("kernplatine", "weiss", q(kx - 3, kx, KY - 9, KY + 9, KZ + 13, KZ + 18))  # Mikrofonkabel
teil("kernplatine", "chip", q(kx - 1.4, kx, KY - 8, KY + 2, KZ - 4, KZ + 6))
teil("kernplatine", "silber", q(kx - 3.4, kx, KY + 12, KY + 22.5, KZ - 4, KZ + 5))  # USB-C
teil("kernplatine", "weiss", q(kx - 5.5, kx, KY - 22, KY - 15, KZ - 5, KZ + 3))  # SPEAKER
teil("kernplatine", "gruen", q(kx - 9, kx, KY - 14, KY - 4, KZ - 22, KZ - 15))  # Klemme 12 V

SM = (SY0 + SY1) / 2


def st(x0, x1, y0, y1, z0, z1):
    return q(x0, x1, SM + y0, SM + y1, ZC + z0, ZC + z1)


teil("stapel", "acryl", st(-44, 44, -28, 28, 0, 2.8))
for dy in (-11, 11):
    for dz in (13.9, 35.5):
        teil("stapel", "zelle", zx(-36, 33.5, SM + dy, ZC + dz, 10.6))
        teil("stapel", "silber", zx(33.5, 35.2, SM + dy, ZC + dz, 5))
teil("stapel", "platine_schwarz", st(-44, 44, -28, 28, 50, 51.6))
teil("stapel", "silber", st(36, 44.6, 12, 21, 51.6, 55))  # USB-C zum Laden, Lage offen
teil("stapel", "chip", st(-10, 4, -8, 6, 51.6, 54) + st(14, 24, 4, 14, 51.6, 55.5))
teil("stapel", "platine_gruen", st(-42.5, 42.5, -28, 28, 70, 71.6))
teil("stapel", "silber", st(25, 43.5, -26, -12, 71.6, 88) + st(25, 43.5, -8, 6, 71.6, 88))
teil("stapel", "silber", st(23, 43.5, 10, 26, 71.6, 85))
kuehl = st(-36, 18, -20, 22, 73.5, 76)
for n in range(9):
    kuehl += st(-35 + n * 2.6, -34 + n * 2.6, -20, 22, 76, 84)
teil("stapel", "silber", kuehl)
teil("stapel", "chip", zyl(3, SM + 1, ZC + 76, ZC + 84, 13))
for x in (-40, 18):
    for y in (-24.5, 24.5):
        teil("stapel", "messing", zyl(x, SM + y, ZC + 2.8, ZC + 50, 2) + zyl(x, SM + y, ZC + 51.6, ZC + 70, 2))

teil("front", "weiss_front", front)
teil("oben", "holz", oben)
teil("chassis", "rot", chassis)
for host, liste in einsaetze.items():
    for e in liste:
        teil("eins_" + host, "messing", e)

# ------------------------------------------------------------------ Probestück Mikrofonleiste (steht noch aus)
mikprobe = oben & q(BILD_X - 71, BILD_X + 71, MY - 13, MY + 15, 100, 160)
teil("probe_mik", "holz", mikprobe)
for n, d in enumerate((-0.25, 0.0, 0.25)):
    teil(f"probe_buegel_{n}", "holz", buegel(mz0 - bz + d))

# ================================================================== Netze
print("Netze …", flush=True)


def netz(koerper):
    """Je Fläche eigene Ecken, damit Kanten hart bleiben und Rundungen weich."""
    p, n, f = [], [], []
    for fl in koerper.faces():
        ecken, dreiecke = fl.tessellate(0.12, 0.35)
        if not dreiecke:
            continue
        v = np.array([(e.X, e.Y, e.Z) for e in ecken])
        d = np.array(dreiecke)
        kreuz = np.cross(v[d[:, 1]] - v[d[:, 0]], v[d[:, 2]] - v[d[:, 0]])
        nn = np.zeros_like(v)
        for c in range(3):
            np.add.at(nn, d[:, c], kreuz)
        nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-12)
        f.append(d + sum(len(x) for x in p))
        p.append(v)
        n.append(nn)
    return np.vstack(p), np.vstack(n), np.vstack(f)


NETZ = {name: [(stoff, *netz(k)) for stoff, k in liste] for name, liste in teile.items()}

stl = {
    "fertig_sockel": "gehaeuse/renders/tischstaender/sockel.stl",
    "fertig_leiste": "gehaeuse/renders/tischstaender/leiste.stl",
    "fertig_kamera": "gehaeuse/probe/ausgabe/kamera_probe.stl",
}
fehlt = [p for p in stl.values() if not os.path.exists(os.path.join(WURZEL, p))]
if fehlt:
    sys.exit("Es fehlen Druckdateien (Anleitungen in docs/tischstaender.md und docs/probestueck-kamera.md): " + ", ".join(fehlt))
for name, pfad in stl.items():
    m = trimesh.load(os.path.join(WURZEL, pfad))
    if max(m.extents) < 1:
        m.apply_scale(1000)
    v = m.triangles.reshape(-1, 3)
    NETZ[name] = [("elfenbein" if name == "fertig_leiste" else "probe", v, np.repeat(m.face_normals, 3, axis=0), np.arange(len(v)).reshape(-1, 3))]

# ================================================================== Druckplatten
R = {
    "liegt": np.eye(3),
    "kopf": np.diag([1.0, -1.0, -1.0]),
    "front": np.array([[1, 0, 0], [0, C, S], [0, -S, C]]) @ np.eye(3),
    "ruecken": np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float),
    "links": np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float),
    "rechts": np.array([[0, -1, 0], [0, 0, 1], [-1, 0, 0]], float),
}
R["frontkopf"] = np.diag([1.0, -1.0, -1.0]) @ R["front"]  # Sichtseite aufs Bett
R["frontauf"] = R["front"]
R["quer"] = np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]], float)  # Innenseite aufs Bett, längs zwischen die Kammern
PLATTEN = {
    "staender": [("fertig_sockel", "liegt", 0, 0)],
    "leiste": [("fertig_leiste", "liegt", 0, 0)],
    "kamera": [("fertig_kamera", "liegt", 0, 0)],
    "mikprobe": [("probe_mik", "kopf", 0, 45), ("probe_buegel_0", "liegt", 0, 0), ("probe_buegel_1", "liegt", 0, -20), ("probe_buegel_2", "liegt", 0, -40)],
    "probefront": [("front", "frontkopf", 0, 0)],
    "probeseite": [("seite_l", "links", -62, 0), ("kammer_l", "rechts", 60, 0)],
    "chassis": [("chassis", "liegt", 0, 0)],
    "innen1": [("boden", "liegt", 0, 68), ("halter", "frontkopf", 0, -58)],
    "innen2": [("kammer_l", "rechts", -55, 25), ("kammer_r", "links", 55, 25), ("buegel", "liegt", 0, 102), ("usbklammer", "quer", 0, 25), ("sockel", "liegt", 0, -80)],
    "front": [("front", "frontkopf", 0, 0)],
    "holz1": [("seite_l", "links", -58, 0), ("seite_r", "rechts", 58, 0)],
    "holz2": [("rueckdeckel", "ruecken", 0, -42), ("oben", "kopf", 0, 74)],
    "grau": [("knopf_lautstaerke", "frontauf", 0, 0)],
    "orange": [("knopf_einaus", "frontauf", 0, 0)],
    "diffusor": [("diffusor", "frontauf", 0, 0)],
}


def grenzen(name, rot=None):
    v = np.vstack([p for _, p, _, _ in NETZ[name]])
    if rot is not None:
        v = v @ rot.T
    return v.min(0), v.max(0)


platten = {}
fehler = []
for pname, posten in PLATTEN.items():
    raus, kaesten = [], []
    for name, lage, px, py in posten:
        rot = R[lage]
        lo, hi = grenzen(name, rot)
        weg = np.array([px, py, 0]) - np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])
        a, b = lo + weg, hi + weg
        if max(abs(a[:2]).max(), abs(b[:2]).max()) > 128:
            fehler.append(f"Platte {pname}: {name} ragt über das Bett ({a.round(1)} bis {b.round(1)})")
        for andere, c, d in kaesten:
            if (a[:2] < d[:2]).all() and (c[:2] < b[:2]).all():
                fehler.append(f"Platte {pname}: {name} liegt auf {andere}")
        kaesten.append((name, a, b))
        m = np.eye(4)
        m[:3, :3], m[:3, 3] = rot, weg
        raus.append({"teil": name, "m": [round(x, 5) for x in m.T.flatten()], "mass": [round(float(x), 1) for x in hi - lo]})
    platten[pname] = {"teile": raus, "hoehe": round(max(float(b[2]) for _, _, b in kaesten), 1)}

# ================================================================== Montage: Wege und Kollisionsprüfung
f_hinein = lambda d: [round(c * d, 3) for c in REIN]  # von hinten auf die Front zu
# Ein Weg ist ein Versatz [x, y, z] oder eine Folge von Stationen [x, y, z, Grad]. Grad kippt um die Achse DREH.
DREH = (44.0, 141.0)  # y, z an den Haken des Rückdeckels
KAMMER_L = [[7, 150, 0, 0], [7, 24, 0, 0], [0, 21, 0, 0]]
KAMMER_R = [[-7, 150, 0, 0], [-7, 3, 0, 0]]
SCHRITTE = [
    ("front", [("eins_front", f_hinein(60))]),
    ("oben", [("eins_oben", [0, 0, -60])]),
    ("seite_l", [("eins_seite_l_unten", [0, 0, -50]), ("eins_seite_l_kammer", [70, 0, 0])]),
    ("seite_r", [("eins_seite_r_unten", [0, 0, -50]), ("eins_seite_r_kammer", [-70, 0, 0])]),
    ("chassis", [("eins_chassis", [0, 0, -30])]),
    ("rueckdeckel", [("eins_rueckdeckel", [0, 0, -40])]),
    ("rueckdeckel", [("eins_rueckdeckel_usb", [0, -40, 0])]),
    ("front", [("display", f_hinein(130))]),
    ("front", [("halter", f_hinein(110))]),
    ("front", [("schr_halter", f_hinein(60))]),
    ("front", [("kamera", f_hinein(90))]),
    ("front", [("schr_kamera", f_hinein(50))]),
    ("front", [("diffusor", f_hinein(80))]),
    ("front", [("ledstreifen", f_hinein(100))]),
    ("front", [("drehgeber", f_hinein(80)), ("taster", f_hinein(80)), ("statusled", f_hinein(80))]),
    ("oben", [("membranen", [0, 0, -70])]),
    ("oben", [("dichtungen", [0, 0, -70])]),
    ("oben", [("mikrofonleiste", [0, 0, -80])]),
    ("oben", [("buegel", [0, 0, -80])]),
    ("oben", [("schr_buegel", [0, 0, -45])]),
    # Haube: Seiten an die Oberseite, solange innen alles leer ist
    ("+seite_l>oben", [-90, 0, 0]),
    ("+seite_r>oben", [90, 0, 0]),
    ("oben", [("schr_oben", [0, 0, -60])]),
    ("+oben>front", f_hinein(130)),
    ("front", [("schr_front", f_hinein(60))]),
    # Lautsprecher stecken schon in ihrer Kammer
    ("front", [("lautsprecher_l", KAMMER_L), ("kammer_l", KAMMER_L)]),
    ("front", [("schr_kammer_l", [50, 0, 0])]),
    ("front", [("lautsprecher_r", KAMMER_R), ("kammer_r", KAMMER_R)]),
    ("front", [("schr_kammer_r", [-50, 0, 0])]),
    ("front", [("boden", [0, 0, -110])]),
    ("front", [("schr_boden", [0, 0, -45])]),
    ("front", [("sockel", [0, 0, -60])]),
    ("front", [("fuesse", [0, 0, -60])]),
    ("chassis", [("stapel", [0, 0, 120])]),
    ("chassis", [("kernplatine", [-70, 0, 0])]),
    ("chassis", [("schr_kern", [-40, 0, 0])]),
    ("+chassis>front", [0, 190, 0]),
    ("front", [("schr_chassis", [0, 0, -45])]),
    ("rueckdeckel", [("rueckstoff", [0, -40, 0])]),
    ("rueckdeckel", [("usbbuchse", [0, -60, 0])]),
    ("rueckdeckel", [("usbklammer", [0, 0, 60])]),  # von oben über das Kabel
    ("rueckdeckel", [("schr_usb", [0, -45, 0])]),
    ("+rueckdeckel>front", [[0, 130, -4, 4], [0, 0, -4, 4], [0, 0, -0.25, 4]]),  # gekippt einhängen, dann anklappen
    ("front", [("schr_rueck", [0, 0, -45])]),
    ("front", [("knopf_lautstaerke", f_hinein(-70)), ("knopf_einaus", f_hinein(-70))]),
]
# gehören ineinander: Gewinde im Kernloch, Einsätze im Kunststoff, Pressungen
ERLAUBT = ("schr_", "eins_")


def volumennetz(name):
    raus = []
    for _, k in teile[name]:
        p, _, f = netz(k)
        m = trimesh.Trimesh(p, f, process=False)
        m.merge_vertices(digits_vertex=5)
        raus.append(m)
    return raus


VOL = {n: volumennetz(n) for n in teile if not n.startswith("probe_")}
undicht = [n for n, l in VOL.items() if not all(m.is_volume for m in l)]


def lage(s):
    """Station [x, y, z] oder [x, y, z, Grad] als Matrix."""
    m = np.eye(4)
    if len(s) > 3:
        m = trimesh.transformations.rotation_matrix(math.radians(s[3]), [1, 0, 0], [0, *DREH])
    m[:3, 3] += s[:3]
    return m


def stationen(weg):
    """Prüfstellen auf dem Weg, 25 je Abschnitt: (Text, Matrix)."""
    if not isinstance(weg[0], (list, tuple)):
        return [(f"{a:.0%} des Wegs", lage(np.array(weg, float) * a)) for a in WEGPUNKTE]
    ecken = [np.array(s, float) for s in weg] + [np.zeros(4)]
    return [(f"{a:.0%} vor Station {n + 2}", lage(q_ + (p_ - q_) * a)) for n, (p_, q_) in enumerate(zip(ecken, ecken[1:])) for a in WEGPUNKTE]


def ueberschneidung(a, b, matrix):
    v = 0.0
    for m in VOL[a]:
        ecken = trimesh.transform_points(trimesh.bounds.corners(m.bounds), matrix)
        lo, hi = ecken.min(0), ecken.max(0)
        for o in VOL[b]:
            l2, h2 = o.bounds
            if (lo >= h2 - 1e-3).any() or (l2 >= hi - 1e-3).any() or not (m.is_volume and o.is_volume):
                continue
            bewegt = m.copy()
            bewegt.apply_transform(matrix)
            s = trimesh.boolean.intersection([bewegt, o], engine="manifold")
            v += abs(s.volume) if len(s.faces) else 0.0
    return v


def werkzeugweg(ort, richtung, kopf, da):
    """Freie Länge für einen Schraubendreher hinter dem Schraubenkopf und das Teil, das im Weg ist."""
    d = -np.array(richtung, float) / np.linalg.norm(richtung)
    o = np.array(ort, float) + d * (kopf + 0.3)
    m = trimesh.geometry.align_vectors([0, 0, 1], d)
    m[:3, 3] = o + d * 75
    stab = trimesh.creation.cylinder(WERKZEUG_R, 150, sections=24)
    stab.apply_transform(m)
    frei = (150.0, "")
    for n in da:
        for k in VOL[n]:
            if (k.bounds[0] >= stab.bounds[1]).any() or (k.bounds[1] <= stab.bounds[0]).any() or not k.is_volume:
                continue
            s = trimesh.boolean.intersection([stab, k], engine="manifold")
            if len(s.faces) and abs(s.volume) > 0.5:
                frei = min(frei, (max(float(((s.vertices - o) @ d).min()), 0.0), n))
    return frei


WERKZEUG_R, WERKZEUG_FREI = 4.0, 100.0  # Schaft 8 mm, so weit muss er mindestens frei sein
WEGPUNKTE = [(n / 24) ** 1.5 for n in range(25)]  # dichter kurz vor dem Ziel
gruppen = {g: [g] for g in ("front", "oben", "seite_l", "seite_r", "chassis", "rueckdeckel")}
funde, engste = [], (999.0, "", "")
ohne_pruefung = "--ohne-pruefung" in sys.argv  # dann ist über Wege und Werkzeug nichts bekannt
if not ohne_pruefung:
    print("Montagewege und Werkzeug …", flush=True)
    for ziel, zug in SCHRITTE:
        baugruppe = ziel.startswith("+")
        if baugruppe:
            quelle, ziel = ziel[1:].split(">")
            paare = [(n, zug) for n in gruppen.pop(quelle)]
        else:
            paare = zug
        for n, w in paare:
            for o in gruppen[ziel]:
                locker = n.startswith(ERLAUBT) or o.startswith(ERLAUBT)
                if n.startswith(ERLAUBT) and o.startswith(ERLAUBT):
                    continue
                v, wo = max(((ueberschneidung(n, o, m), wo) for wo, m in stationen(w)), key=lambda x: x[0])
                if v > (150 if locker else 1):
                    funde.append(f"{n} gegen {o}: {v:.1f} mm³ bei {wo}")
        for n, _ in [] if baugruppe else paare:  # in einer Baugruppe sind die Schrauben schon fest
            for name, ort, richtung, kopf in SCHRAUBEN:
                if name != n:
                    continue
                frei, wer = werkzeugweg(ort, richtung, kopf, [x for x in gruppen[ziel] if not x.startswith("eins_")])
                engste = min(engste, (frei, n, wer))
                if frei < WERKZEUG_FREI:
                    funde.append(f"{n} bei {tuple(round(float(x)) for x in ort)}: nur {frei:.0f} mm frei fürs Werkzeug, dann {wer}")
        gruppen[ziel] += [n for n, _ in paare]

# Gegenproben: Behauptungen, die in der Animation stehen
kam_zuerst = max(ueberschneidung("display", "kamera", m) for _, m in stationen(f_hinein(130)))
freie_tiefe = ((SY0 - YV) - (BILD_S + 25.5) * C) / S  # bis zum Stapel, in Höhe der Kernplatine
bedarf = PB + 8 + 1.6 + 10  # Bolzen, Platine, Bauteile (10 mm vom Foto geschätzt)

# ================================================================== Ausgabe
puffer, verzeichnis, stand = [], {}, 0
for name, liste in NETZ.items():
    nach = {}
    for stoff, p, n, f in liste:
        nach.setdefault(stoff, []).append((p, n, f))
    eintrag = []
    for stoff, sl in nach.items():
        p = np.vstack([x[0] for x in sl])
        n = np.vstack([x[1] for x in sl])
        versatz = np.cumsum([0] + [len(x[0]) for x in sl[:-1]])
        f = np.vstack([x[2] + o for x, o in zip(sl, versatz)])
        pb = np.round(p * 100).astype("<i2").tobytes()
        nb = np.round(n * 127).astype("i1")
        nb = np.hstack([nb, np.zeros((len(nb), 1), "i1")]).tobytes()
        pb += b"\0" * (-len(pb) % 4)
        fb = f.astype("<u4").tobytes()
        eintrag.append([stoff, len(p), f.size, stand])
        for b in (pb, nb, fb):
            puffer.append(b)
            stand += len(b)
    lo, hi = grenzen(name)
    verzeichnis[name] = {"netze": eintrag, "mass": [round(float(x), 1) for x in hi - lo], "mitte": [round(float(x), 1) for x in (hi + lo) / 2]}
    if name in teile:
        verzeichnis[name]["cm3"] = round(sum(k.volume for _, k in teile[name]) / 1000, 1)

daten = {"teile": verzeichnis, "platten": platten, "kammer_l": {k: round(v, 2) for k, v in volumen.items()}, "mik": {"y": MY, "z": mz0}, "kern": [kx, KY, KZ], "skala": [SPALTE, round(SK_S, 2)], "schritte": SCHRITTE, "dreh": DREH, "geprueft": False if fehler + funde else None if ohne_pruefung else True}
os.makedirs(os.path.dirname(ZIEL), exist_ok=True)
with open(ZIEL, "w") as aus:
    aus.write("/* erzeugt von gehaeuse/aufbau/teile.py, nicht von Hand ändern */\n")
    aus.write("window.KD_AUFBAU=" + json.dumps(daten, ensure_ascii=False, separators=(",", ":")) + ";\n")
    aus.write('window.KD_NETZE="' + base64.b64encode(b"".join(puffer)).decode() + '";\n')

print(f"{len(teile)} Teile, {sum(e[2] for t in verzeichnis.values() for e in t['netze']) // 3} Dreiecke, {os.path.getsize(ZIEL) / 1e6:.1f} MB")
for n in ("front", "oben", "seite_l", "rueckdeckel", "boden", "chassis", "kammer_l", "kammer_r", "halter", "usbklammer"):
    print(f"  {n:12s} {verzeichnis[n]['mass']} mm, {verzeichnis[n]['cm3']} cm³")
print("  Kammervolumen netto:", {k: f"{v:.2f} l" for k, v in volumen.items()})
_, kam = grenzen("kamera")
print(f"  Kamera bis Oberseite: Oberkante {kam[2]:.2f}, Dach innen {ZD:.2f} (Aussparung +1,0)")
bolzen = PB + 8
kante = (SY0 - YV) * S - (ZC + STAPEL[2]) * C
print(f"  Displaybolzen enden {bolzen:.1f} mm hinter der Front, Stapelkante oben bei {kante:.1f} mm")
print(f"  Gegenprobe Kamera vor Display: {kam_zuerst:.0f} mm³ Überschneidung")
print(f"  Gegenprobe Kernplatine auf den Displaybolzen: braucht {bedarf:.1f} mm, frei sind {freie_tiefe:.1f} mm")
if engste[1]:
    print(f"  Schraubendreher 8 mm: am engsten bei {engste[1]}, {engste[0]:.0f} mm frei bis {engste[2] or 'nichts mehr'}")
if undicht:
    print("  nicht geprüft, Netz nicht dicht:", ", ".join(undicht))
for x in fehler + funde:
    print("  FEHLER", x)
if ohne_pruefung:
    print("Prüfung übersprungen: Montagewege und Werkzeug (--ohne-pruefung)")
if fehler + funde:
    print(f"{len(fehler + funde)} Befunde")
elif not ohne_pruefung:
    print("keine Kollision auf den Montagewegen, alle Schrauben erreichbar")
sys.exit(1 if fehler + funde else 0)
