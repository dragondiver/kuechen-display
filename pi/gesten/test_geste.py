from geste import (
    HANDGROESSE_MIN,
    PAUSE_S,
    STOPP_HALTEN_S,
    STOPP_NACH_WISCHEN_S,
    Beobachtung,
    Gestenerkenner,
    flache_hand,
    gestenhand,
    handgroesse,
    handgroesse_min,
)


def folge(erkenner, punkte, geste="", sicherheit=0.0, takt=1 / 30, start=0.0):
    ereignisse = []
    for i, (x, y) in enumerate(punkte):
        e = erkenner.beobachte(Beobachtung(start + i * takt, x, y, geste, sicherheit))
        if e:
            ereignisse.append(e)
    return ereignisse


def quer(von, bis, schritte, y=0.5):
    return [(von + (bis - von) * i / (schritte - 1), y) for i in range(schritte)]


def test_hand_nach_links_des_menschen_ist_wischen_links():
    # Im Kamerabild läuft sie dabei nach rechts.
    assert folge(Gestenerkenner(), quer(0.3, 0.7, 6)) == [
        {"art": "wischen", "richtung": "links"}
    ]


def test_hand_nach_rechts_ist_wischen_rechts():
    assert folge(Gestenerkenner(), quer(0.7, 0.3, 6)) == [
        {"art": "wischen", "richtung": "rechts"}
    ]


def test_langsames_schieben_ist_kein_wischen():
    # 0,4 Bildbreite in 1 s: Hand wird beim Kochen bewegt, nicht gewischt.
    assert folge(Gestenerkenner(), quer(0.3, 0.7, 30)) == []


def test_schraege_bewegung_ist_kein_wischen():
    punkte = [(0.3 + 0.08 * i, 0.2 + 0.1 * i) for i in range(6)]
    assert folge(Gestenerkenner(), punkte) == []


def test_flache_hand_ruhig_ist_stopp():
    punkte = [(0.5, 0.5)] * 24
    assert folge(Gestenerkenner(), punkte, "Open_Palm", 0.9) == [{"art": "stopp"}]


def test_flache_hand_zu_kurz_ist_kein_stopp():
    assert folge(Gestenerkenner(), [(0.5, 0.5)] * 5, "Open_Palm", 0.9) == []


def test_faust_ist_kein_stopp():
    assert folge(Gestenerkenner(), [(0.5, 0.5)] * 24, "Closed_Fist", 0.9) == []


def test_unsichere_flache_hand_ist_kein_stopp():
    assert folge(Gestenerkenner(), [(0.5, 0.5)] * 24, "Open_Palm", 0.4) == []


def test_zurueckfuehren_der_hand_blaettert_nicht_zurueck():
    erkenner = Gestenerkenner()
    hin = folge(erkenner, quer(0.3, 0.7, 6))
    zurueck = folge(erkenner, quer(0.7, 0.3, 6), start=6 / 30)
    assert hin == [{"art": "wischen", "richtung": "links"}]
    assert zurueck == []


def test_nach_der_pause_wieder_bereit():
    erkenner = Gestenerkenner()
    folge(erkenner, quer(0.3, 0.7, 6))
    spaeter = folge(erkenner, quer(0.3, 0.7, 6), start=6 / 30 + PAUSE_S)
    assert spaeter == [{"art": "wischen", "richtung": "links"}]


def test_hand_lange_weg_setzt_zurueck():
    erkenner = Gestenerkenner()
    folge(erkenner, quer(0.3, 0.45, 3))
    erkenner.keine_hand(0.45)
    # Ohne die ersten Punkte reicht der Rest nicht für ein Wischen.
    assert folge(erkenner, quer(0.5, 0.7, 3), start=0.6) == []


def test_kurzer_aussetzer_beim_schnellen_wischen_wird_ueberbrueckt():
    erkenner = Gestenerkenner()
    folge(erkenner, quer(0.25, 0.4, 3))
    erkenner.keine_hand(0.12)  # zwei Bilder verwischt
    assert folge(erkenner, quer(0.55, 0.7, 3), start=0.15) == [
        {"art": "wischen", "richtung": "links"}
    ]


def test_ausholen_vor_dem_wischen_blaettert_nicht():
    # Tischtest 8.11.2026: Vor dem Wischen nach links führt die Hand gemächlich nach rechts,
    # 0,76 → 0,45 in 0,8 s. Erst danach kommt der eigentliche Wischer, 0,17 → 0,59 in 0,23 s.
    erkenner = Gestenerkenner()
    ausholen = folge(erkenner, quer(0.76, 0.45, 25), takt=1 / 30)
    # Dazwischen ist die Hand am Bildrand kurz weg (im Mitschnitt 0,4–0,9 s).
    wischen = folge(erkenner, quer(0.17, 0.59, 8), takt=1 / 30, start=1.3)
    assert ausholen == []
    assert wischen == [{"art": "wischen", "richtung": "links"}]


def test_flache_hand_mit_messwerten_vom_tischtest_ist_stopp():
    # Tischtest 8.11.2026: Hand oben im Bild, MediaPipe meldet Open_Palm mit 0,50–0,64.
    erkenner = Gestenerkenner()
    werte = [0.51, 0.53, 0.54, 0.6, 0.62, 0.62, 0.6, 0.61, 0.64, 0.6, 0.57, 0.59]
    ereignisse = []
    for i in range(24):
        e = erkenner.beobachte(
            Beobachtung(i / 30, 0.67, 0.11, "Open_Palm", werte[i % len(werte)])
        )
        if e:
            ereignisse.append(e)
    assert ereignisse == [{"art": "stopp"}]


class P:
    def __init__(self, x, y):
        self.x, self.y = x, y


def test_erhobene_hand_zaehlt_nicht_die_auf_dem_tisch():
    tisch = [P(0.73, 0.91)] * 21
    erhoben = [P(0.45, 0.5)] * 21
    assert gestenhand([tisch, erhoben]) == 1
    assert gestenhand([erhoben, tisch]) == 0


def hand(spitze_zu_ansatz):
    """21 Punkte: Handgelenk unten, vier Finger senkrecht nach oben."""
    punkte = [P(0.5, 0.8)] + [P(0.5, 0.8)] * 20
    for n, (ansatz, spitze) in enumerate(((5, 8), (9, 12), (13, 16), (17, 20))):
        x = 0.47 + 0.02 * n
        punkte[ansatz] = P(x, 0.8 - 0.1)
        punkte[spitze] = P(x, 0.8 - 0.1 * spitze_zu_ansatz)
    return punkte


def test_flache_hand_aus_punkten_mit_messwerten():
    # Tischtest 8.11.2026: flache Hand ab 1,57, normal bewegte Hand im Median 1,36,
    # Faust 0,57, halb offen 0,17.
    assert flache_hand(hand(1.57))
    assert flache_hand(hand(1.86))
    assert not flache_hand(hand(1.36))
    assert not flache_hand(hand(0.57))
    assert not flache_hand(hand(0.17))


def test_ein_gekruemmter_finger_reicht_fuer_nicht_flach():
    punkte = hand(1.8)
    punkte[16] = P(punkte[13].x, 0.8 - 0.1 * 0.6)
    assert not flache_hand(punkte)


def test_flache_hand_auf_dem_tisch_ist_kein_stopp():
    # Tischtest 8.11.2026: Die liegende Hand löste alle 1,2 s einen Stopp aus. Ihre Finger
    # zeigen im Bild nach unten (Richtung -0,8), bei der erhobenen Hand nach oben (0,95–1,0).
    punkte = hand(1.8)
    punkte = [
        P(p.x, 1.6 - p.y) for p in punkte
    ]  # an der Waagrechten gespiegelt: Finger nach unten
    assert not flache_hand(punkte)


def hand_der_groesse(g, x=0.5, y=0.5):
    """Handgelenk bei (x, y), die vier Fingeransätze im Abstand g (in Bildhöhen) senkrecht darüber."""
    punkte = [P(x, y)] * 21
    for ansatz in (5, 9, 13, 17):
        punkte[ansatz] = P(x, y - g)
    return punkte


def test_handgroesse_ist_der_abstand_in_bildhoehen():
    assert abs(handgroesse(hand_der_groesse(0.2)) - 0.2) < 1e-9
    # Waagrecht zählt die Breite mit dem Seitenverhältnis: 0,1 Bildbreiten sind 0,178 Bildhöhen.
    quer_hand = [P(0.5, 0.5)] * 21
    for ansatz in (5, 9, 13, 17):
        quer_hand[ansatz] = P(0.6, 0.5)
    assert abs(handgroesse(quer_hand) - 0.1 * 16 / 9) < 1e-9


def test_standardgrenze_liegt_zwischen_maus_und_naher_hand():
    # Tischtest 8.11.2026: Maus und Tastatur 0,07–0,13, nah an der Kamera 0,17–0,28.
    assert 0.13 < HANDGROESSE_MIN < 0.17


def test_nur_nahe_haende_zaehlen():
    for g in (0.07, 0.10, 0.13):
        assert gestenhand([hand_der_groesse(g)], HANDGROESSE_MIN) is None
    for g in (0.17, 0.22, 0.28):
        assert gestenhand([hand_der_groesse(g)], HANDGROESSE_MIN) == 0


def test_ferne_hand_weiter_oben_verdraengt_die_nahe_nicht():
    # Die ferne Hand ist höher im Bild, zählt aber nicht; die nahe darunter schon.
    fern = hand_der_groesse(0.09, y=0.2)
    nah = hand_der_groesse(0.22, y=0.7)
    assert gestenhand([fern, nah], HANDGROESSE_MIN) == 1
    assert gestenhand([nah, fern], HANDGROESSE_MIN) == 0


def test_ohne_grenze_zaehlt_jede_hand():
    assert gestenhand([hand_der_groesse(0.05)]) == 0


def test_grenze_aus_der_umgebung():
    assert handgroesse_min(None) == HANDGROESSE_MIN
    assert handgroesse_min("") == HANDGROESSE_MIN
    assert handgroesse_min("0.2") == 0.2
    assert handgroesse_min("0") == 0.0
    assert handgroesse_min("viel") == HANDGROESSE_MIN
    assert handgroesse_min("-1") == HANDGROESSE_MIN


# --- Stopp zwischen zwei Wischern (kuechen-display#2) ------------------------------------------------
def wischen_dann_flache_hand(halten_s):
    """Wischen, danach die Hand flach und ruhig halten, bis halten_s vergangen sind."""
    erkenner = Gestenerkenner()
    ereignisse = folge(erkenner, quer(0.3, 0.7, 6))
    n = int(halten_s * 30)
    start = 6 / 30
    for i in range(n):
        e = erkenner.beobachte(Beobachtung(start + i / 30, 0.7, 0.4, "Open_Palm", 0.9))
        if e:
            ereignisse.append(e)
    return ereignisse


def test_innehalten_nach_dem_wischen_ist_kein_stopp():
    # Die flache Hand ruht 2,5 s nach dem Wischen: Vor der Änderung kam nach der Pause (1,2 s) sofort ein Stopp.
    assert wischen_dann_flache_hand(2.5) == [{"art": "wischen", "richtung": "links"}]


def test_gewollter_stopp_kommt_nach_dem_wischen_nach_der_sperre_und_dem_halten():
    ereignisse = wischen_dann_flache_hand(STOPP_NACH_WISCHEN_S + STOPP_HALTEN_S + 0.5)
    assert ereignisse == [
        {"art": "wischen", "richtung": "links"},
        {"art": "stopp"},
    ]


def test_stopp_ohne_wischen_davor_bleibt_so_schnell_wie_vorher():
    assert folge(Gestenerkenner(), [(0.5, 0.5)] * 24, "Open_Palm", 0.9) == [
        {"art": "stopp"}
    ]


def test_zwei_wischer_mit_flacher_pause_dazwischen_geben_keinen_stopp():
    erkenner = Gestenerkenner()
    ereignisse = folge(erkenner, quer(0.3, 0.7, 6))
    # 1,5 s flach und ruhig, dann der zweite Wischer zurück
    for i in range(45):
        e = erkenner.beobachte(Beobachtung(0.2 + i / 30, 0.7, 0.4, "Open_Palm", 0.9))
        if e:
            ereignisse.append(e)
    ereignisse += folge(erkenner, quer(0.7, 0.3, 6), start=0.2 + 45 / 30)
    assert [e["art"] for e in ereignisse] == ["wischen", "wischen"]
