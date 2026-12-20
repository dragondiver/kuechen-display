"""Rückstand in der Pipe zu pw-cat (#187): Entscheidung, Füllstand und Simulation."""

import os
import random

from rueckstand import BYTES_PRO_S, Rueckstand, fuellstand

RAHMEN = 1920  # 60 ms
TAKT_MS = 60.0


def test_fuellstand_liest_die_pipe():
    r, w = os.pipe()
    try:
        assert fuellstand(r) == 0
        os.write(w, b"x" * 1234)
        assert fuellstand(r) == 1234
        assert fuellstand(w) in (0, 1234)  # beide Enden gültig, nur kein Absturz
    finally:
        os.close(r)
        os.close(w)


def test_fuellstand_ungueltiger_fd_gibt_none():
    r, w = os.pipe()
    os.close(r)
    os.close(w)
    assert fuellstand(r) is None


def test_ausfall_wird_einmal_gemeldet_und_spielt_weiter():
    x = Rueckstand()
    ergebnisse = [x.schreiben(None, True) for _ in range(5)]
    assert all(s for s, _ in ergebnisse)
    assert sum(1 for _, m in ergebnisse if m) == 1


def test_stimme_wird_nie_uebersprungen():
    x = Rueckstand()
    for _ in range(50):
        s, _ = x.schreiben(10 * BYTES_PRO_S, False)  # 10 s Rückstand
        assert s


def test_stille_entfaellt_erst_wenn_der_sockel_hoch_ist():
    x = Rueckstand()
    hoch = int(0.2 * BYTES_PRO_S)
    # Ein hoher Wert allein ist kein Rückstand, solange das Fenster noch tiefe Werte enthält.
    assert x.schreiben(0, True)[0]
    assert x.schreiben(hoch, True)[0]
    assert x.schreiben(hoch, True)[0]
    for _ in range(6):
        ergebnis = x.schreiben(hoch, True)[0]
    assert not ergebnis


def test_meldung_einmal_je_episode():
    x = Rueckstand()
    gross = int(0.8 * BYTES_PRO_S)
    meldungen = [x.schreiben(gross, True)[1] for _ in range(40)]
    assert sum(1 for m in meldungen if m) == 1
    for _ in range(10):  # Rückstand abgebaut, Episode vorbei
        x.schreiben(0, True)
    assert x.schreiben(gross, True)[1] is None  # Fenster noch nicht voll hoch
    meldungen = [x.schreiben(gross, True)[1] for _ in range(10)]
    assert sum(1 for m in meldungen if m) == 1


class Pipe:
    """Pipe mit einem Verbraucher, der alle `periode_ms` einen Block von höchstens `block` Bytes
    abholt (wie die Soundkarte über PipeWire). `periode_ms` über dem Sollwert heißt: zu langsam."""

    def __init__(self, periode_ms, block, versatz_ms=30.0):
        self.fuell = 0
        self.periode = periode_ms
        self.block = block
        self.naechst = versatz_ms
        self.trocken = 0  # Abholungen, bei denen weniger als ein Block da war

    def bis(self, t_ms):
        while self.naechst <= t_ms:
            if self.fuell < self.block and t_ms > 60000:  # Anlauf zählt nicht
                self.trocken += 1
            self.fuell -= min(self.fuell, self.block)
            self.naechst += self.periode


def simulieren(dauer_s, faktor, mit_begrenzung, block=3840, versatz_ms=30.0):
    """Schleife wie wiedergabe_schleife mit Sprache in Abschnitten. Gibt (Pipe, Rückstand,
    höchster Füllstand nach dem Anlauf, geschriebene Sprachrahmen, erzeugte Sprachrahmen) zurück."""
    pipe = Pipe(block / BYTES_PRO_S * 1000 * faktor, block, versatz_ms)
    x = Rueckstand()
    erzeugt = []
    geschrieben = []
    hoechst = 0
    takte = int(dauer_s * 1000 / TAKT_MS)
    nr = 0
    for i in range(takte):
        t = i * TAKT_MS
        pipe.bis(t)
        # 3 s Sprache alle 20 s, dazwischen Stille
        spricht = (i * TAKT_MS) % 20000 < 3000
        if spricht:
            erzeugt.append(nr)
        fuell = pipe.fuell
        if mit_begrenzung:
            schreiben, _ = x.schreiben(fuell, not spricht)
        else:
            schreiben = True
        if schreiben:
            pipe.fuell += RAHMEN
            if spricht:
                geschrieben.append(nr)
        if spricht:
            nr += 1
        if t > 60000:
            hoechst = max(hoechst, pipe.fuell)
    return pipe, x, hoechst, geschrieben, erzeugt


def test_simulation_ohne_gegenmittel_waechst_der_rueckstand():
    pipe, _, _, _, _ = simulieren(4 * 3600, 1.01, False)
    # 1 % von 4 h sind 144 s Rückstand.
    assert pipe.fuell / BYTES_PRO_S > 100


def test_simulation_mit_gegenmittel_bleibt_der_rueckstand_begrenzt():
    pipe, x, hoechst, geschrieben, erzeugt = simulieren(4 * 3600, 1.01, True)
    assert hoechst / BYTES_PRO_S < 0.3  # unter dem Vertrag von 300 ms
    assert x.uebersprungen > 0
    assert pipe.trocken == 0
    # Jeder Sprachrahmen kommt an, vollständig und in Reihenfolge.
    assert geschrieben == erzeugt


def test_blockweiser_verbraucher_ohne_drift_loest_nichts_aus():
    for versatz in (0.0, 7.0, 30.0, 59.0, 90.0, 119.0):
        pipe, x, _, geschrieben, erzeugt = simulieren(
            1800, 1.0, True, versatz_ms=versatz
        )
        assert x.uebersprungen == 0, versatz
        assert pipe.trocken == 0, versatz
        assert geschrieben == erzeugt


def test_blockweiser_verbraucher_auch_mit_kleinem_block():
    pipe, x, _, _, _ = simulieren(1800, 1.0, True, block=1920)
    assert x.uebersprungen == 0
    assert pipe.trocken == 0


class UnregelmaessigePipe(Pipe):
    """Verbraucher nach dem Muster vom Gerät (20.12.2026): Blöcke zu 3840 B (79 %), 5760 B (16 %)
    und 1920 B (5 %), Abstände von etwa 60 bis 180 ms. Der Sollzeitpunkt wächst mit der Blockgröße
    (`faktor` über 1 = zu langsam), der echte Zeitpunkt streut darum um höchstens 25 ms. So
    summiert sich die Streuung nicht zu Drift."""

    def __init__(self, faktor, versatz_ms=30.0):
        super().__init__(0, 0, versatz_ms)
        self.block = 0
        self.rng = random.Random(187)
        self.faktor = faktor
        self.soll = versatz_ms
        self.naechster_block()

    def naechster_block(self):
        self.soll += self.block / BYTES_PRO_S * 1000 * self.faktor
        self.block = self.rng.choices([3840, 5760, 1920], [79, 16, 5])[0]
        self.naechst = self.soll + self.rng.uniform(-25, 25)

    def bis(self, t_ms):
        while self.naechst <= t_ms:
            self.fuell -= min(self.fuell, self.block)
            self.naechster_block()


def simulieren_unregelmaessig(dauer_s, faktor):
    pipe = UnregelmaessigePipe(faktor)
    x = Rueckstand()
    hoechst = 0
    for i in range(int(dauer_s * 1000 / TAKT_MS)):
        t = i * TAKT_MS
        pipe.bis(t)
        schreiben, _ = x.schreiben(pipe.fuell, True)
        if schreiben:
            pipe.fuell += RAHMEN
        if t > 60000:
            hoechst = max(hoechst, pipe.fuell)
    return pipe, x, hoechst


def test_unregelmaessiger_verbraucher_ohne_drift_loest_nichts_aus():
    _, x, hoechst = simulieren_unregelmaessig(3600, 1.0)
    assert x.uebersprungen == 0
    assert hoechst / BYTES_PRO_S < 0.3


def test_unregelmaessiger_verbraucher_mit_drift_bleibt_begrenzt():
    _, x, hoechst = simulieren_unregelmaessig(4 * 3600, 1.01)
    assert x.uebersprungen > 0
    assert hoechst / BYTES_PRO_S < 0.3
