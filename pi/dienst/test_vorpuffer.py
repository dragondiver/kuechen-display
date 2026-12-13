"""Unterlauf-Zähler und Vorpuffer für Elektras Stimme (#138)."""

import queue

from vorpuffer import MAX_LUECKE, Vorpuffer


def takte(p, q, n):
    return [p.naechster(q) for _ in range(n)]


def schlange(*rahmen):
    q = queue.Queue()
    for r in rahmen:
        q.put(r)
    return q


def test_leere_schlange_gibt_stille():
    p = Vorpuffer()
    assert takte(p, queue.Queue(), 3) == [(None, None)] * 3


def test_genug_rahmen_spielen_sofort():
    p = Vorpuffer(mindest=3, max_warten=3)
    q = schlange(b"a", b"b", b"c")
    assert [r for r, _ in takte(p, q, 3)] == [b"a", b"b", b"c"]


def test_einzelner_rahmen_wartet_hoechstens_max_warten_takte():
    # Satzende mit nur einem Rahmen: er darf nicht liegen bleiben.
    p = Vorpuffer(mindest=3, max_warten=3)
    q = schlange(b"a")
    assert [r for r, _ in takte(p, q, 3)] == [None, None, b"a"]


def test_luecke_mitten_im_sprechen_wird_gemeldet_und_aufgefangen():
    p = Vorpuffer(mindest=3, max_warten=3)
    q = schlange(b"a", b"b", b"c")
    takte(p, q, 3)
    # Schlange leer: ein Takt Stille, der Abriss beginnt
    assert p.naechster(q) == (None, None)
    q.put(b"d")
    # ein Rahmen allein wartet, bis Nachschub kommt
    assert p.naechster(q) == (None, None)
    q.put(b"e")
    q.put(b"f")
    rahmen, luecke = p.naechster(q)
    assert rahmen == b"d" and luecke == 2  # zwei Takte Stille
    # danach läuft es durch, ohne neue Meldung
    assert takte(p, q, 2) == [(b"e", None), (b"f", None)]


def test_nach_verwerfen_ist_der_naechste_satz_keine_luecke():
    p = Vorpuffer()
    q = schlange(b"a")
    p.naechster(q)
    p.naechster(q)  # leer gelaufen
    p.zuruecksetzen()
    q.put(b"b")
    assert p.naechster(q) == (b"b", None)


def test_laufender_satz_spielt_auch_einzelne_rahmen_ohne_warten():
    p = Vorpuffer(mindest=3, max_warten=3)
    q = schlange(b"a", b"b", b"c")
    takte(p, q, 2)
    # nur noch einer in der Schlange: kein erneutes Warten, solange es läuft
    assert p.naechster(q) == (b"c", None)


def _unterlauf_vorbereiten(p, q):
    """Ein Satz läuft, die Schlange läuft leer (kein verwerfen danach)."""
    for r in (b"a", b"b", b"c"):
        q.put(r)
    takte(p, q, 3)
    assert p.naechster(q) == (None, None)  # leer gelaufen


def test_lange_pause_ohne_verwerfen_ist_keine_luecke():
    p = Vorpuffer(mindest=3, max_warten=3)
    q = queue.Queue()
    _unterlauf_vorbereiten(p, q)
    takte(p, q, 100)
    for r in (b"d", b"e", b"f"):
        q.put(r)
    assert takte(p, q, 3) == [(b"d", None), (b"e", None), (b"f", None)]


def test_kurze_luecke_wird_gemeldet():
    p = Vorpuffer(mindest=3, max_warten=3)
    q = queue.Queue()
    _unterlauf_vorbereiten(p, q)
    takte(p, q, 1)  # zwei Takte Stille insgesamt
    for r in (b"d", b"e", b"f"):
        q.put(r)
    assert p.naechster(q) == (b"d", 2)


def test_grenze_max_luecke():
    # MAX_LUECKE - 1 Takte Stille: noch Unterlauf. MAX_LUECKE Takte: Pause.
    for stille, erwartet in ((MAX_LUECKE - 1, MAX_LUECKE - 1), (MAX_LUECKE, None)):
        p = Vorpuffer(mindest=1, max_warten=1)
        q = queue.Queue()
        q.put(b"a")
        p.naechster(q)
        assert p.naechster(q) == (None, None)  # Takt 1 der Stille
        takte(p, q, stille - 1)
        q.put(b"b")
        assert p.naechster(q) == (b"b", erwartet)


def test_standardwerte_puffern_nicht():
    # Ohne Vorpuffer: Ein Rahmen nach dem Unterlauf spielt im selben Takt.
    p = Vorpuffer()
    q = schlange(b"a")
    assert p.naechster(q) == (b"a", None)
    assert p.naechster(q) == (None, None)  # Unterlauf beginnt
    assert p.naechster(q) == (None, None)
    q.put(b"b")
    assert p.naechster(q) == (b"b", 2)  # Lücke = Zahl der leeren Takte
