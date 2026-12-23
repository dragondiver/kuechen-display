"""Entwurf O: Keilgehaeuse im Braun-Stil nach dem RT 20 fuer das Kuechen-Display (#1).

Aktueller Entwurf (seit 15.10.2026, Aussehen vom 23.12.2026). Mit `w75 acht` 235 x 105 x 145 mm,
es steht 4 mm hoch auf Gummifuessen:
- keine senkrechte Lippe, die Frontplatte laeuft vom Boden schraeg nach oben (75 Grad)
- weisser Rahmen ueber dem Displayrand, sichtbar ist nur die Bildflaeche; Kamera mittig im Rahmen
- die weisse Front laeuft ueber die volle Breite, von der Seite ist sie eine 1,5 mm duenne Kante
- Bedienspalte rechts: zwei gleiche Knoepfe (Ø 12 mm, oben Lautstaerke grau, unten Ein/Aus orange),
  orange LED neben der Ein/Aus-Taste, mit `skala` die Leuchtleiste darueber, ohne Rahmen und mit
  der Oberkante auf Hoehe des Bildfensters (#7, #17)
- Mikrofonleiste (reSpeaker Flex XVF3800 Linear-4) innen unter der Oberseite, aussen nur vier Schallloecher (#6)
- Lautsprecher seitlich hinter Langloechern mit schwarzem Bezug (#3)
- dunkler, zurueckgesetzter Sockel, der die vier Gummifuesse verdeckt (#5)
- mit `mantel`: Holzmantel an Seiten, Oberseite und Rueckdeckel

Aufruf:  blender -b -P entwurf_o.py -- w75 acht mantel skala [quick] [ansicht ...]
Schalter: w<Grad> Neigung (ohne Angabe 60), acht = Waveshare 8inch DSI LCD (C) (ohne: 7 Zoll),
          mantel, holz, schlitze, skala, innen, grau, weiss, schwarzfront
Ansichten: iso front side back top detail   (ohne Angabe: iso front detail side)

Maße in Metern. Gesichert: Mikrofonabstand 33 mm, akustische Ports 7 mm, Linear-Platine ca.
115 mm lang (Seeed, aus DXF abgelesen); Display 8 Zoll aus der Waveshare-Zeichnung
(referenz/8inch-dsi-lcd_c.pdf, nur lokal). Geschaetzt und nach dem Tischtest (#18) zu ersetzen:
Rueckseite und Lochbild des Displays, Kernboard, Pi-Stapel mit UPS HAT, Lautsprecher, Kamera,
Lage von Lueftung und Buchsen. Die frueheren Buchstaben (entwurf_c.py bis entwurf_n.py) sind
die Entwurfsgeschichte.
"""
import bpy, bmesh, sys, math, os
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
quick = "quick" in argv
innen = "innen" in argv
grau = "grau" in argv
weiss = "weiss" in argv
schwarzfront = "schwarzfront" in argv
mantel = "mantel" in argv
skala = "skala" in argv
acht = "acht" in argv  # Waveshare 8inch DSI LCD (C), Masse aus Waveshare-Zeichnung (referenz/8inch-dsi-lcd_c.pdf)
holz = "holz" in argv or mantel
schlitze = holz or "schlitze" in argv
WINKEL = next((int(a[1:]) for a in argv if a.startswith("w") and a[1:].isdigit()), 60)
views = [a for a in argv if a not in ("quick", "innen", "grau", "weiss", "schwarzfront", "holz", "schlitze", "mantel", "skala", "acht") and not (a.startswith("w") and a[1:].isdigit())] or (["innen_iso", "innen_side", "innen_back"] if innen else ["iso", "front", "detail", "side"])
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "renders")
mm = lambda v: v / 1000.0

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def mat(name, color, rough=0.5, metal=0.0, emit=None, strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = strength
    return m

def put(o, m):
    o.data.materials.append(m)
    return o

def box(name, size, loc, m, bevel=0.0, seg=4, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.rotation_euler = rot
    if bevel:
        bv = o.modifiers.new("bevel", "BEVEL")
        bv.width = bevel
        bv.segments = seg
    bpy.ops.object.shade_smooth()
    return put(o, m)

def prisma(name, punkte, x0, x1, m):
    # Profil aus (y, z) in mm, laengs x von x0 bis x1 (in Metern) gezogen
    n = len(punkte)
    ecken = [(x, mm(y), mm(z)) for x in (x0, x1) for y, z in punkte]
    flaechen = [list(range(n)), list(range(n, 2 * n))] + [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    netz = bpy.data.meshes.new(name)
    netz.from_pydata(ecken, [], flaechen)
    bm = bmesh.new()
    bm.from_mesh(netz)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(netz)
    bm.free()
    o = bpy.data.objects.new(name, netz)
    bpy.context.collection.objects.link(o)
    return put(o, m)

def rundung(vor, ecke, nach, r, teile=8):
    # Punkte (y, z) einer Rundung mit Radius r an einer Ecke des Profils
    e = Vector(ecke)
    u, w = (Vector(vor) - e).normalized(), (Vector(nach) - e).normalized()
    halb = u.angle(w) / 2
    mitte = e + (u + w).normalized() * r / math.sin(halb)
    a, b = e + u * r / math.tan(halb) - mitte, e + w * r / math.tan(halb) - mitte
    voll = a.angle(b)
    return [tuple(mitte + (a * math.sin((1 - i / teile) * voll) + b * math.sin(i / teile * voll)) / math.sin(voll)) for i in range(teile + 1)]

def verstecken(o):
    o.hide_render = True
    o.hide_viewport = True

def schneiden(o, werkzeug, art="DIFFERENCE", anwenden=False):
    b = o.modifiers.new("schnitt", "BOOLEAN")
    b.object = werkzeug
    b.operation = art
    b.solver = "EXACT"
    b.material_mode = "TRANSFER"
    if anwenden:
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier=b.name)

def glaetten(o):
    # weich schattieren, Kanten ab 30 Grad bleiben scharf
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(30))

def cyl(name, r, depth, loc, m, rot=(0, 0, 0), verts=32):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, location=loc, rotation=rot, vertices=verts)
    o = bpy.context.active_object
    o.name = name
    bpy.ops.object.shade_smooth()
    return put(o, m)

CREAM = mat("gehaeuse", (0.62, 0.62, 0.60), 0.55)
BLACK = mat("glas", (0.01, 0.012, 0.015), 0.12)
GRILLE = mat("gitter", (0.09, 0.095, 0.105), 0.8)
HOLE = mat("loch", (0.0, 0.0, 0.0), 1.0)
SOCKEL = mat("sockel", (0.009, 0.010, 0.011), 0.7)
RUBBER = mat("gummi", (0.015, 0.015, 0.015), 0.9)
BEZUG = mat("bezug", (0.006, 0.006, 0.006), 1.0)
LOCHWAND = mat("lochwand", (0.10, 0.05, 0.02), 0.9)  # Holz im Loch, dunkel, weil die Projektseite keine Schatten rechnet
SCREEN = mat("screen", (0.01, 0.01, 0.012), 0.35, 0, (0.03, 0.03, 0.035), 1.0)
TEXT = mat("text", (1, 1, 1), 0.5, 0, (1.0, 1.0, 1.0), 6.0)
TEXT2 = mat("text2", (0.55, 0.55, 0.57), 0.5, 0, (0.6, 0.6, 0.62), 3.0)
TEAL = mat("orange_led", (0.9, 0.3, 0.03), 0.4, 0, (1.0, 0.33, 0.04), 14.0)
ORANGE = mat("orange", (0.9, 0.32, 0.03), 0.4)
WHITE = mat("weiss", (0.9, 0.9, 0.88), 0.5)
LENS = mat("linse", (0.02, 0.03, 0.06), 0.05, 0.3)
FLOOR = mat("boden", (0.32, 0.33, 0.35), 0.55)
SILVER = mat("silber", (0.6, 0.6, 0.62), 0.35, 0.9)
TILES = [mat("t1", (0.9, 0.32, 0.03), 0.4, 0, (1.0, 0.33, 0.04), 0.8),
         mat("t2", (0.1, 0.1, 0.11), 0.4, 0, (0.22, 0.22, 0.24), 0.5),
         mat("t3", (0.1, 0.1, 0.11), 0.4, 0, (0.22, 0.22, 0.24), 0.5),
         mat("t4", (0.1, 0.1, 0.11), 0.4, 0, (0.22, 0.22, 0.24), 0.5)]

# Gehaeuse: Keilprofil (y = Tiefe, z = Hoehe), Ausdehnung in x
W = mm(235 if acht else 230)
U0 = -16.3 if acht else -18  # 8″: Rand links = Rand unten = 14 mm  # Display nach links versetzt, rechts Platz fuer die Bedienspalte
SL = 150.0 if acht else 146.0  # Laenge der Schraege; 8″: 148 bis 27.11.2026, Dach 2 mm hoeher (kuechen-display#6)
_t = math.radians(WINKEL)
TIEFE = 113.0 if WINKEL == 60 else 105.0  # steiler: Tiefe halten, Oberseite waechst
HOEHE = SL * math.sin(_t)
YF = -TIEFE / 2
prof = [(YF, 0), (YF + SL * math.cos(_t), HOEHE), (TIEFE / 2, HOEHE), (TIEFE / 2, 0)]
verts = [(-W / 2, mm(y), mm(z)) for y, z in prof] + [(W / 2, mm(y), mm(z)) for y, z in prof]
n = len(prof)
faces = [list(range(n))[::-1], list(range(n, 2 * n))]
for i in range(n):
    j = (i + 1) % n
    faces.append([i, j, n + j, n + i])
me = bpy.data.meshes.new("keil")
me.from_pydata(verts, [], faces)
me.update()
body = bpy.data.objects.new("gehaeuse", me)
bpy.context.collection.objects.link(body)
bpy.context.view_layer.objects.active = body
me.update()
wattr = me.attributes.new(name="bevel_weight_edge", type="FLOAT", domain="EDGE")
for e in me.edges:
    a, b = e.vertices
    if abs(a - b) == n and min(a, b) in (0, 1):
        wattr.data[e.index].value = 1.0
bv = body.modifiers.new("weich", "BEVEL")
bv.width = mm(7)
bv.segments = 8
bv.limit_method = "WEIGHT"
bv2 = body.modifiers.new("scharf", "BEVEL")
bv2.width = mm(0.8)
bv2.segments = 2
bv2.limit_method = "ANGLE"
bv2.angle_limit = math.radians(30)
bpy.ops.object.shade_smooth()
put(body, CREAM)

# Frontpanel an der 60-Grad-Flaeche
TH = math.radians(WINKEL)
slope = Vector((0, math.cos(TH), math.sin(TH)))
normal = Vector((0, -math.sin(TH), math.cos(TH)))
start = Vector((0, mm(YF), mm(0)))
center = start + slope * mm(71 if acht else 72)
KAMV = 63 if acht else 66  # 8″: Linsenmitte 134,0 mm auf der Schraege, am Probestueck festgelegt 29.11.2026
def pt(u, v, nn=0.0, abs_x=False):
    p = center + Vector((mm(u if abs_x else u + U0), 0, 0)) + slope * mm(v) + normal * mm(nn)
    return (p.x, p.y, p.z)
rot = (TH, 0, 0)

LEISTE = mat("kameraleiste", (0.02, 0.02, 0.022), 0.55)
# weisser Rahmen: Fenster nur so gross wie die Bildflaeche (154,5 x 87 mm + 1 mm), Display liegt dahinter
bpy.ops.mesh.primitive_cube_add(size=1, location=pt(0, -2, 0))
fenster = bpy.context.active_object
fenster.name = "fenster"
AW, AH = (172.82, 108.24) if acht else (154.5, 87)
fenster.scale = (mm(AW + 2), mm(AH + 2), mm(6))
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
fenster.rotation_euler = rot
put(fenster, CREAM)
fb = fenster.modifiers.new("rund", "BEVEL"); fb.width = mm(2); fb.segments = 4
fenster.hide_render = True
fenster.hide_viewport = True
bf = body.modifiers.new("fenster", "BOOLEAN"); bf.object = fenster; bf.operation = "DIFFERENCE"; bf.solver = "EXACT"

def yz(s_, t):  # s_ in mm die Schraege hinauf, t von der Frontflaeche nach innen
    return (YF + s_ * math.cos(TH) + t * math.sin(TH), s_ * math.sin(TH) - t * math.cos(TH))
def auf_hoehe(z, t):
    return yz((z + t * math.cos(TH)) / math.sin(TH), t)

def aushoehlen(dicke):
    # Hohlraum abziehen; die Front bleibt doppelt so dick, weil Bildfenster und Skala 3 bis 5 mm tief eingeschnitten sind
    x, z1, y1 = W / 2 - mm(dicke), HOEHE - dicke, TIEFE / 2 - dicke
    innen_ = prisma("hohl_schnitt", [auf_hoehe(dicke, 2 * dicke), auf_hoehe(z1, 2 * dicke), (y1, z1), (y1, dicke)], -x, x, CREAM)
    verstecken(innen_)
    schneiden(body, innen_)

NN_UI = -5.4
box("glasrand", (mm(AW + 5.5), mm(AH + 5), mm(0.2)), pt(0, -2, -2.95), BLACK, rot=rot)
box("screen", (mm(AW), mm(AH), mm(0.2)), pt(0, -2, -2.8), SCREEN, rot=rot)

def label(body_text, size, u, v, m, align="CENTER", nn=3.6):
    c = bpy.data.curves.new("t_" + body_text, "FONT")
    c.body = body_text
    c.size = mm(size)
    c.align_x = align
    o = bpy.data.objects.new("t_" + body_text, c)
    bpy.context.collection.objects.link(o)
    o.location = pt(u, v, nn + NN_UI)
    o.rotation_euler = rot
    o.data.materials.append(m)
    return o

FX, FY = AW / 154.5, AH / 87
label("14:32", 18 * FY, -70 * FX, 18 * FY, TEXT, "LEFT")
label("Sonntag, 4. Oktober", 4.6 * FY, -70 * FX, 8 * FY, TEXT2, "LEFT")
names = ["Rezepte", "YouTube", "Browser", "Eigene Apps"]
for i, u in enumerate([x * FX for x in (-54.6, -18.2, 18.2, 54.6)]):
    box("kachel", (mm(32 * FX), mm(28 * FY), mm(0.6)), pt(u, -24 * FY, 3.5 + NN_UI), TILES[i], bevel=mm(3), seg=4, rot=rot)
    label(names[i], 4.4 * FX, u, -26 * FY, TEXT, nn=4.3)
bpy.ops.mesh.primitive_uv_sphere_add(radius=mm(2.2), location=pt(68 * FX, 36 * FY, 4 + NN_UI), segments=20, ring_count=10)
put(bpy.context.active_object, TEAL)

# Mikrofonleiste liegt innen unter der Oberseite, von aussen sind nur die vier Schallloecher zu sehen (29.11.2026, #6)
MIKY = mm((YF + SL * math.cos(_t) + TIEFE / 2) / 2)
MIKX = [mm(U0 + u) for u in (-49.5, -16.5, 16.5, 49.5)]
cyl("kamera_ring", mm(4.2), mm(1.2), pt(0, KAMV, 0.6), SILVER, rot=rot, verts=32)
cyl("kamera_linse", mm(3.0), mm(1.6), pt(0, KAMV, 0.9), LENS, rot=rot, verts=32)
cyl("kamera_led", mm(1.0), mm(0.8), pt(10, KAMV, 0.4), TEAL, rot=rot, verts=12)

# Lautsprecher: regelmaessiges Lochraster (Braun-Art) und oranger Drehknopf
fy = mm(YF)
if schwarzfront:
    box("frontplatte", (mm(34), mm(132.6), mm(1.0)), pt(95.5, 6.3, 0.5, abs_x=True), LEISTE, bevel=mm(1), seg=3, rot=rot)
# Bedienspalte rechts neben dem Display, auf der geneigten Flaeche
COLX = 93
TASTE = mat("taste", (0.16, 0.16, 0.17), 0.5)
TASTE_ORANGE = mat("taste_orange", (0.694, 0.095, 0.012), 0.5)  # wie im Aufbau-Modell, #d9571c
def mulde_knopf(name, v, marke, m):
    # gleiche Bedienelemente: Zylinder mit nach innen gewoelbter Mulde (Kugel abgezogen)
    k = cyl(name, mm(6), mm(8), pt(COLX, v, 4.0, abs_x=True), m, rot=rot, verts=64)
    R, tiefe = 14.0, 1.4
    bpy.ops.mesh.primitive_uv_sphere_add(radius=mm(R), location=pt(COLX, v, 8.0 + R - tiefe, abs_x=True), segments=192, ring_count=96)
    kugel = bpy.context.active_object
    kugel.hide_render = True
    kugel.hide_viewport = True
    b = k.modifiers.new("mulde", "BOOLEAN")
    b.object = kugel
    b.operation = "DIFFERENCE"
    b.solver = "EXACT"
    if marke == "strich":
        box(name + "_marke", (mm(1.0), mm(2.6), mm(0.4)), pt(COLX, v + 3.7, 7.8, abs_x=True), WHITE, rot=rot)
    else:
        cyl(name + "_marke", mm(0.8), mm(0.4), pt(COLX, v + 4.0, 7.8, abs_x=True), WHITE, rot=rot, verts=16)
    cyl(name + "_fuge", mm(6.7), mm(0.6), pt(COLX, v, 0.2, abs_x=True), HOLE, rot=rot, verts=64)

mulde_knopf("lautstaerke", -24, "strich", TASTE)
mulde_knopf("ein_aus", -44, "punkt", TASTE_ORANGE)
if skala:
    # Leuchtleiste wie die Skala beim RT 20: senkrechtes Fenster mit warmem Licht und feinen Strichen
    GLUT = mat("skala_licht", (0.80, 0.50, 0.34), 0.35, 0, (1.0, 0.50, 0.28), 1.1)
    # ohne Rahmen: Oeffnung in der Front, das Licht 0,4 mm dahinter; Oberkante auf Hoehe des Bildfensters
    SKH = 57.6
    SKV = -2 + AH / 2 + 1 - SKH / 2
    box("skala_schnitt", (mm(8.6), mm(SKH), mm(7)), pt(COLX, SKV, -1.5, abs_x=True), CREAM, rot=rot)
    oeffnung = bpy.context.active_object
    verstecken(oeffnung)
    schneiden(body, oeffnung)
    box("skala", (mm(8.5), mm(SKH - 0.1), mm(2.6)), pt(COLX, SKV, -1.7, abs_x=True), GLUT, rot=rot)
    for i in range(10):
        lang = 5.0 if i % 3 == 0 else 3.0
        box("strich", (mm(lang), mm(0.5), mm(0.2)), pt(COLX - 4.25 + lang / 2, SKV - 27 + i * 6, -0.4, abs_x=True), mat("strich_" + str(i), (0.35, 0.33, 0.30), 0.6), rot=rot)
    box("zeiger", (mm(8.5), mm(0.8), mm(0.25)), pt(COLX, SKV + 9, -0.4, abs_x=True), mat("zeiger", (0.75, 0.12, 0.04), 0.5, 0, (0.9, 0.12, 0.03), 0.8), rot=rot)
cyl("status", mm(1.2), mm(0.8), pt(COLX + 11, -44, 0.4, abs_x=True), TEAL, rot=rot, verts=16)  # orange LED rechts neben der Ein/Aus-Taste


# Seitenlautsprecher in beiden Seitenwaenden (Treiber ca. 65 mm)
SPK_Y, SPK_Z = (19 if WINKEL == 60 else 10), 52

def holz_mat():
    # helles Kirsch-/Eschenfurnier wie beim RT 20, Maserung waagerecht
    m = bpy.data.materials.new("furnier")
    m.use_nodes = True
    nt = m.node_tree
    N, Lk = nt.nodes, nt.links
    b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord")
    wv = N.new("ShaderNodeTexWave")
    wv.wave_type = "BANDS"; wv.bands_direction = "Z"
    wv.inputs["Scale"].default_value = 45
    wv.inputs["Distortion"].default_value = 9
    wv.inputs["Detail"].default_value = 3
    cr = N.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.25
    cr.color_ramp.elements[0].color = (0.50, 0.26, 0.11, 1)
    cr.color_ramp.elements[1].position = 0.85
    cr.color_ramp.elements[1].color = (0.60, 0.33, 0.14, 1)
    Lk.new(tc.outputs["Object"], wv.inputs["Vector"])
    Lk.new(wv.outputs["Fac"], cr.inputs["Fac"])
    Lk.new(cr.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.45
    return m

if holz:
    FURNIER = holz_mat()
    if mantel:
        bsdf = FURNIER.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Roughness"].default_value = 0.75
        wvn = [n for n in FURNIER.node_tree.nodes if n.type == "TEX_WAVE"][0]
        wvn.inputs["Distortion"].default_value = 3
        wvn.inputs["Scale"].default_value = 90
        crn = [n for n in FURNIER.node_tree.nodes if n.type == "VALTORGB"][0]
        crn.color_ramp.elements[0].color = (0.40, 0.23, 0.11, 1)
        crn.color_ramp.elements[1].color = (0.46, 0.27, 0.13, 1)
    # Das Holz liegt buendig in der Aussenform: Jedes Teil ist das Gehaeuse, geschnitten mit einem Profil.
    # Vorn bleiben 7 mm weiss (die Frontplatte). An den Seiten deckt das Holz auch diese Zone ab, bis auf eine
    # 1,5 mm duenne weisse Kante. Deren Innenrundung hat denselben Mittelpunkt wie die Rundung aussen.
    HOLZ, TIEF, KANTE = 2.0, 7.0, 1.5
    # 7 mm Fase im Bevel ist der Abstand zur Kante, der Radius folgt aus dem Winkel
    r_unten = bv.width * 1000 * math.tan(TH / 2) - KANTE
    r_oben = bv.width * 1000 * math.tan((math.pi - TH) / 2) - KANTE
    s0 = bv.width * 1000 - r_unten
    hinten, oben, unten = TIEFE / 2 + 10, HOEHE + 10, -10
    profil = [auf_hoehe(oben, TIEF), auf_hoehe(HOEHE - KANTE, TIEF)]
    profil += rundung(profil[-1], auf_hoehe(HOEHE - KANTE, KANTE), yz(s0, KANTE), r_oben)
    profil += rundung(auf_hoehe(HOEHE - KANTE, KANTE), yz(s0, KANTE), yz(s0, TIEF), r_unten)
    profil += [yz(s0, TIEF), auf_hoehe(unten, TIEF), (hinten, unten), (hinten, oben)]
    XI = W / 2 - mm(HOLZ)
    dach = [auf_hoehe(oben, TIEF), auf_hoehe(HOEHE - HOLZ, TIEF), (hinten, HOEHE - HOLZ), (hinten, oben)]
    wand = [(TIEFE / 2 - HOLZ, unten), (TIEFE / 2 - HOLZ, HOEHE - HOLZ), (hinten, HOEHE - HOLZ), (hinten, unten)]
    stuecke = {-1: (profil, -W, -XI), 1: (profil, XI, W)}
    if mantel:
        # Holzmantel wie beim RT 20: auch Oberseite und Rueckseite, zwischen den Seiten
        stuecke["mantel_oben"] = (dach, -XI, XI)
        stuecke["mantel_hinten"] = (wand, -XI, XI)
    holzteile = {}
    for k, (punkte, x0, x1) in stuecke.items():
        f = prisma(k if isinstance(k, str) else "furnier", punkte, x0, x1, FURNIER)
        schneiden(f, body, "INTERSECT", anwenden=True)
        f.data.materials.clear()
        put(f, FURNIER)
        for flaeche in f.data.polygons:
            flaeche.material_index = 0
        holzteile[k] = f
    for punkte, x0, x1 in stuecke.values():
        w = prisma("holz_schnitt", punkte, x0, x1, CREAM)
        verstecken(w)
        schneiden(body, w)

def durchbrechen(f, stifte, ruecken):
    # Langloecher durch das Holz, dahinter eine schwarze Flaeche
    bpy.ops.object.select_all(action="DESELECT")
    for o in stifte:
        o.select_set(True)
    bpy.context.view_layer.objects.active = stifte[0]
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.join()
    schneiden(f, stifte[0], anwenden=True)
    bpy.data.objects.remove(stifte[0], do_unlink=True)
    glaetten(f)
    ruecken()

for side in (-1, 1):
    if innen and side == -1:
        continue
    if schlitze:
        # Langloecher wie beim RT 20: waagerechte Schlitze im Kreis, in der Mitte geteilt
        R = 31.0
        stifte = []
        for k in range(-6, 7):
            z = k * 4.6
            halb = math.sqrt(max(R * R - z * z, 0)) - 1.0
            if halb < 4:
                continue
            for seite in (-1, 1):
                laenge = halb - 2.0
                y = seite * (2.0 + laenge / 2)
                stifte.append(box("schlitz", (mm(8.0 if holz else 1.0), mm(laenge), mm(2.0)), (side * W / 2, mm(SPK_Y + y), mm(SPK_Z + z)), LOCHWAND if holz else HOLE, bevel=mm(0.9), seg=4))
        if holz:
            # schwarzer Bezug hinter den Langloechern (22.12.2026, #3)
            durchbrechen(holzteile[side], stifte, lambda: cyl("schlitz_bezug", mm(31.5), mm(0.3), (side * (W / 2 - mm(HOLZ / 2)), mm(SPK_Y), mm(SPK_Z)), BEZUG, rot=(0, math.pi / 2, 0), verts=64))
    else:
        for iy in range(-8, 9):
            for iz in range(-8, 9):
                y, z = iy * 4.5, iz * 4.5
                if y * y + z * z <= 31 ** 2:
                    cyl("loch", mm(1.1), mm(0.8), (side * W / 2, mm(SPK_Y + y), mm(SPK_Z + z)), HOLE, rot=(0, math.pi / 2, 0), verts=14)

# Innenleben (Annahmen, nur bei durchsichtigem Gehaeuse sichtbar)
PCB = mat("pcb", (0.02, 0.025, 0.03), 0.5)
PIGREEN = mat("pi", (0.03, 0.3, 0.08), 0.5)
ALU = mat("alu", (0.55, 0.56, 0.58), 0.35, 0.9)
CELL = mat("zelle", (0.08, 0.2, 0.55), 0.4)
CONE = mat("kegel", (0.015, 0.015, 0.018), 0.7)
RIBBON = mat("band", (0.82, 0.82, 0.8), 0.6)
# vier 21700-Zellen im Tray unten
for k in range(4):
    cyl("zelle", mm(10.5), mm(70), (mm(-31.5 + k * 21), mm(10), mm(14)), CELL, rot=(math.pi / 2, 0, 0), verts=32)
box("tray", (mm(88), mm(76), mm(2)), (0, mm(10), mm(3.5)), PCB)
# UPS-HAT und Pi 5 (88 x 56 mm) mit Aktivkuehler
box("ups", (mm(88), mm(56), mm(2)), (0, mm(8), mm(29)), PCB, bevel=mm(1), seg=2)
box("pi", (mm(85), mm(56), mm(2)), (0, mm(8), mm(41)), PIGREEN, bevel=mm(1), seg=2)
box("kuehler", (mm(40), mm(40), mm(11)), (mm(-8), mm(8), mm(48)), ALU)
# Treiber links und rechts (FR 7 angenommen: 65 mm, ca. 25 mm tief)
for side in (-1, 1):
    cyl("korb", mm(33), mm(10), (side * mm(97), mm(SPK_Y), mm(SPK_Z)), PCB, rot=(0, math.pi / 2, 0), verts=48)
    cyl("kegel", mm(28), mm(8), (side * mm(100), mm(SPK_Y), mm(SPK_Z)), CONE, rot=(0, math.pi / 2, 0), verts=48)
    cyl("magnet", mm(13), mm(14), (side * mm(85), mm(SPK_Y), mm(SPK_Z)), ALU, rot=(0, math.pi / 2, 0), verts=32)
# Mikrofonplatine hinter der oberen Blende, Kernboard an der Rueckwand, Flachbandkabel
box("micpcb", (mm(115), mm(15), mm(1.6)), (mm(U0), MIKY, mm(HOEHE - 4)), PCB)
for x in MIKX:
    cyl("mikro", mm(1.8), mm(0.3), (x, MIKY, mm(HOEHE - 3.1)), SILVER, verts=24)
    cyl("mikro", mm(0.5), mm(0.4), (x, MIKY, mm(HOEHE - 3.05)), HOLE, verts=16)
box("kern", (mm(80), mm(3), mm(60)), (0, mm(TIEFE / 2 - 8.5), mm(88)), PCB)
p1 = Vector((mm(U0), MIKY, mm(HOEHE - 5))); p2 = Vector((0, mm(TIEFE / 2 - 10.5), mm(95)))
d = p2 - p1
q = d.to_track_quat("Y", "Z")
box("band", (mm(24), d.length, mm(0.4)), (p1 + p2) / 2, RIBBON, rot=tuple(q.to_euler()))

# Rueckseite: Lueftung, Buchsen
back = mm(TIEFE / 2)
# Rueckseite (Rueckdeckel, weiss): Lueftung als Langloecher wie die Lautsprecher,
# unten Zuluft, oben Abluft (Kamineffekt fuer den Pi), dazu nur USB-C zum Laden
def lueftung(z0, reihen):
    return [box("lueftung", (mm(64), mm(8.0 if mantel else 1.0), mm(2.0)), (seite * mm(36), back, mm(z0 + r * 4.6)), LOCHWAND if mantel else HOLE, bevel=mm(0.9), seg=4)
            for r in range(reihen) for seite in (-1, 1)]
OBEN, UNTEN = (HOEHE - 32, 5), (10, 2)  # Abluft, Zuluft: unterste Reihe, Zahl der Reihen
stifte = lueftung(*OBEN) + lueftung(*UNTEN)
if mantel:
    def dunkel():
        for z0, reihen in (OBEN, UNTEN):
            box("lueftung_dunkel", (mm(138), mm(0.3), mm((reihen - 1) * 4.6 + 4)), (0, back - mm(HOLZ / 2), mm(z0 + (reihen - 1) * 2.3)), HOLE)
    durchbrechen(holzteile["mantel_hinten"], stifte, dunkel)
    loecher = [cyl("schallloch", mm(1.0), mm(8), (x, MIKY, mm(HOEHE)), LOCHWAND, verts=24) for x in MIKX]
    durchbrechen(holzteile["mantel_oben"], loecher, lambda: [cyl("schallloch", mm(1.3), mm(0.3), (x, MIKY, mm(HOEHE - HOLZ + 0.2)), HOLE, verts=24) for x in MIKX])
else:
    for x in MIKX:
        cyl("schallloch", mm(1.0), mm(0.4), (x, MIKY, mm(HOEHE - 0.15)), HOLE, verts=24)
box("usbc", (mm(9), mm(1.0), mm(3.4)), (mm(80), back + mm(0.2), mm(28)), BLACK, bevel=mm(1.2), seg=3)
# Vier Gummifuesse 13 x 13 x 4 mm tragen das Geraet. Der Sockel verdeckt sie, ist 3,5 mm hoch und haengt
# 0,5 mm ueber der Platte. Hinten sitzen die Fuesse weiter aussen, dort hat er zwei Ausbuchtungen
# (23.12.2026, #5, Masse aus gehaeuse/aufbau/teile.py).
SOCKELTEILE = [(-103, 103, -40, -32), (-82, 82, 32, 40)]
for sx in (-1, 1):
    for xa, xb, ya, yb in ((95, 103, -32, 20), (97.3, 103, 20, 49), (83.7, 97.3, 47, 49), (82, 83.7, 31, 49)):
        SOCKELTEILE.append((*sorted((sx * xa, sx * xb)), ya, yb))
    for x, y in ((88.2, -25.2), (90.5, 40.2)):
        box("fuss", (mm(13), mm(13), mm(4)), (mm(sx * x), mm(y), -mm(2)), RUBBER)
for xa, xb, ya, yb in SOCKELTEILE:
    box("sockel", (mm(xb - xa), mm(yb - ya), mm(3.5)), (mm((xa + xb) / 2), mm((ya + yb) / 2), -mm(1.75)), SOCKEL)

bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, -mm(4)))
put(bpy.context.active_object, FLOOR)

if innen:
    aushoehlen(3)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.5, 0, 0.1))
    cut = bpy.context.active_object
    cut.name = "schnitt"
    cut.scale = (1.0, 1.0, 0.6)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    cut.hide_render = True
    cut.hide_viewport = True
    bm = body.modifiers.new("schnitt", "BOOLEAN")
    bm.object = cut
    bm.operation = "DIFFERENCE"
    bm.solver = "EXACT"

world = bpy.data.worlds.new("w")
bpy.ops.object.select_all(action="DESELECT")
body.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.object.convert(target="MESH")
glaetten(body)
# Unter den Lampen hier kippt das Orange der Taste ins Rote, deshalb fuer den Render mehr Gruen
TASTE_ORANGE.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.72, 0.17, 0.012, 1)
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (0.82, 0.85, 0.9, 1)
bg.inputs["Strength"].default_value = 0.18

target = bpy.data.objects.new("ziel", None)
bpy.context.collection.objects.link(target)

def light(name, loc, size, energy):
    l = bpy.data.lights.new(name, "AREA")
    l.shape = "SQUARE"
    l.size = size
    l.energy = energy
    o = bpy.data.objects.new(name, l)
    bpy.context.collection.objects.link(o)
    o.location = loc
    c = o.constraints.new("TRACK_TO")
    c.target = target
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"

light("key", (-0.5, -0.8, 0.7), 0.7, 28)
light("fill", (0.8, -0.5, 0.3), 0.8, 9)
light("rim", (0.15, 0.8, 0.6), 0.6, 14)

cam_data = bpy.data.cameras.new("kamera")
cam = bpy.data.objects.new("kamera", cam_data)
bpy.context.collection.objects.link(cam)
c = cam.constraints.new("TRACK_TO")
c.target = target
c.track_axis = "TRACK_NEGATIVE_Z"
c.up_axis = "UP_Y"
scene.camera = cam

scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 24 if quick else 64
scene.cycles.use_denoising = True
scene.render.resolution_x = 960 if quick else 1280
scene.render.resolution_y = 720 if quick else 960
scene.view_settings.view_transform = "Standard"
scene.view_settings.exposure = -0.2
scene.render.image_settings.file_format = "PNG"

mid = Vector((0, 0, mm(HOEHE / 2)))
VIEWS = {
    "iso": (-35, 24, 1.0, 55, mid),
    "front": (0, 30, 1.0, 55, mid),
    "side": (90, 3, 1.0, 55, mid),
    "back": (180, 12, 1.0, 55, mid),
    "top": (0, 84, 1.0, 55, mid),
    "detail": (-20, 32, 0.42, 85, Vector(pt(0, 50, 0))),
    "leicht": (-22, 16, 0.5, 55, mid),
    "hinten": (155, 18, 1.0, 55, mid),
    "gitter": (-75, 12, 0.32, 85, Vector((-W / 2, mm(SPK_Y), mm(SPK_Z)))),
    "lippe": (-38, 14, 0.42, 85, Vector((mm(30), mm(-51.5), mm(22)))),
    "oben": (-25, 55, 0.5, 70, Vector((mm(20), mm(10), mm(110)))),
    "spalte": (25, 30, 0.36, 85, Vector(pt(COLX, 0, 4, abs_x=True))),
    "bedien": (20, 38, 0.30, 85, Vector(pt(COLX, -30, 4, abs_x=True))),
    "innen_iso": (-55, 26, 1.0, 55, mid),
    "innen_side": (-90, 6, 1.0, 55, mid),
    "innen_back": (-150, 18, 1.0, 55, mid),
}
for name in views:
    az, el, dist, lens, tgt = VIEWS[name]
    cam_data.lens = lens
    target.location = tgt
    a, e = math.radians(az), math.radians(el)
    cam.location = tgt + Vector((dist * math.cos(e) * math.sin(a), -dist * math.cos(e) * math.cos(a), dist * math.sin(e)))
    scene.render.filepath = os.path.join(OUT, f"entwurf_o_{name}{'' if WINKEL == 60 else f'_w{WINKEL}'}{'_8zoll' if acht else ''}{'_skala' if skala else ''}{'_mantel' if mantel else ('_holz' if holz else ('_schlitze' if schlitze else ''))}{'_weiss' if weiss else ''}{'_schwarzfront' if schwarzfront else ''}{'_grau' if grau else ''}{'_quick' if quick else ''}.png")
    bpy.ops.render.render(write_still=True)
    print("fertig:", scene.render.filepath)
