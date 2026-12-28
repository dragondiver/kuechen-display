// Regeln der Kiosk-Seite, die ohne Browser prüfbar sein sollen (pi/dienst/test_regeln.py, #50).
(function (aussen) {
  // Daten von Wetter und Terminen gelten eine Stunde als frisch (Festlegung 15.11.2026 in #15).
  const ALT_MS = 60 * 60 * 1000;
  // stand: Unix-Sekunden des letzten Abrufs, 0 oder fehlend = noch keiner. Genau eine Stunde ist
  // noch frisch. Ohne Stand gibt es nichts, was blass werden könnte.
  function istAlt(stand, jetztMs) {
    return !!stand && jetztMs - stand * 1000 > ALT_MS;
  }
  // Langes Drücken auf die Terminkarte sperrt die Termine (#82). Etwa 0,8 s, und der Finger bleibt
  // dabei fast still: Ein Wischen, Rollen oder Tippen auf „Morgen ›“ löst nichts aus.
  const LANG_MS = 800;
  const WACKEL_PX = 12;
  // dauerMs: wie lange der Finger liegt; wegPx: wie weit er seit dem Aufsetzen gewandert ist.
  function langerDruck(dauerMs, wegPx) {
    return dauerMs >= LANG_MS && wegPx <= WACKEL_PX;
  }
  // Lautstärke-Schieber (#103): Solange man zieht, etwas senden will und kurz danach gilt der eigene Wert,
  // sonst spränge der Griff mit einem Stand zurück, der vor der letzten Änderung abgeschickt wurde.
  const LAUTSTAERKE_SCHUTZ_MS = 1500;
  function standUebernehmen(eigenAktiv, jetztMs, schutzBisMs) {
    return !eigenAktiv && jetztMs >= schutzBisMs;
  }
  // Per Sprache blättern (rundfunk#238, Teil 2): Die Bridge kennt die offene Seite nicht, die Anzeige rechnet.
  // Reihe wie auf dem Bildschirm und beim Wischen, links nach rechts: Apps, Heute, Morgen (Index 0 bis 2,
  // wie `seite` in index.html). `vor` geht nach rechts. Am Rand Fehler, kein Kreis.
  const BLAETTER_SEITEN = 3;
  // Gibt { ziel: <Index> } oder { fehler: 'letzte Seite' } zurück.
  function naechsteSeite(index, richtung) {
    if (richtung !== 'vor' && richtung !== 'zurueck') return { fehler: 'Unbekannte Richtung: ' + richtung };
    const n = index + (richtung === 'vor' ? 1 : -1);
    if (n < 0) return { fehler: 'erste Seite' };
    if (n >= BLAETTER_SEITEN) return { fehler: 'letzte Seite' };
    return { ziel: n };
  }
  aussen.naechsteSeite = naechsteSeite;
  // Diktat der Einkaufsliste (#160, Bridge: rundfunk#298). Jede Nachricht trägt den ganzen Stand; die Seite
  // ersetzt ihren. Kommt länger nichts (Bridge weg, "zu" verloren), räumt die Seite selbst auf.
  const DIKTAT_ALT_MS = 3 * 60 * 1000;
  const DIKTAT_ERGEBNIS_MS = 3000;
  const DIKTAT_GRUENDE = {
    eingetragen: 'Auf der Liste',
    verworfen: 'Verworfen',
    leer: 'Nichts verstanden',
    fehler: 'Das hat nicht geklappt',
  };
  // Display forms of the mise-en-place unit names (#215): [amount 1 or none, any other amount].
  // Units not listed here (g, kg, ml, l, unknown ones) stay as they arrive.
  const DIKTAT_EINHEITEN = {
    stueck: ['', ''],
    el: ['EL', 'EL'],
    tl: ['TL', 'TL'],
    prise: ['Prise', 'Prisen'],
    bund: ['Bund', 'Bund'],
    dose: ['Dose', 'Dosen'],
    packung: ['Packung', 'Packungen'],
    handvoll: ['Handvoll', 'Handvoll'],
    zweig: ['Zweig', 'Zweige'],
    stiel: ['Stiel', 'Stiele'],
  };
  function diktatMenge(p) {
    if (p.unklar) return 'Menge unklar';
    const zahl = typeof p.menge === 'number' && isFinite(p.menge) ? String(Math.round(p.menge * 100) / 100).replace('.', ',') : '';
    let einheit = typeof p.einheit === 'string' ? p.einheit : '';
    if (Object.hasOwn(DIKTAT_EINHEITEN, einheit)) einheit = DIKTAT_EINHEITEN[einheit][zahl === '' || zahl === '1' ? 0 : 1];
    return (zahl + ' ' + einheit).trim();
  }
  // msg: die Nachricht des Dienstes; zuvorAnzahl: Zahl der Posten der letzten Liste (für die Zeile nach "zu").
  // Rückgabe: null = nichts anzeigen, sonst {art:'liste'|'ergebnis', kopf, posten:[{name, menge, unklar}],
  // weggelassen:[text], hinweis, dauerMs (null = bleibt bis zur nächsten Nachricht)}.
  function diktatAnsicht(msg, zuvorAnzahl) {
    if (!msg || typeof msg !== 'object') return null;
    if (msg.zustand === 'laeuft' || msg.zustand === 'wartet') {
      const posten = (Array.isArray(msg.posten) ? msg.posten : [])
        .filter(function (p) { return p && typeof p.name === 'string' && p.name; })
        .map(function (p) { return { name: p.name, menge: diktatMenge(p), unklar: !!p.unklar }; });
      const weggelassen = (Array.isArray(msg.weggelassen) ? msg.weggelassen : []).filter(function (t) { return typeof t === 'string' && t; });
      const laeuft = msg.zustand === 'laeuft';
      return {
        art: 'liste',
        zustand: msg.zustand,
        kopf: laeuft ? 'Diktat läuft' : 'Stimmt die Liste?',
        posten: posten,
        weggelassen: weggelassen,
        hinweis: laeuft && !posten.length ? 'Sag, was auf die Liste soll.' : '',
        dauerMs: null,
      };
    }
    if (msg.zustand === 'zu') {
      if (msg.grund === 'abgebrochen' || !Object.hasOwn(DIKTAT_GRUENDE, msg.grund)) return null;
      let kopf = DIKTAT_GRUENDE[msg.grund];
      if (msg.grund === 'eingetragen' && zuvorAnzahl > 0) kopf = zuvorAnzahl === 1 ? '1 Posten auf der Liste' : zuvorAnzahl + ' Posten auf der Liste';
      return { art: 'ergebnis', zustand: 'zu', kopf: kopf, posten: [], weggelassen: [], hinweis: '', dauerMs: DIKTAT_ERGEBNIS_MS };
    }
    return null;
  }
  aussen.DIKTAT_ALT_MS = DIKTAT_ALT_MS;
  aussen.DIKTAT_ERGEBNIS_MS = DIKTAT_ERGEBNIS_MS;
  aussen.diktatAnsicht = diktatAnsicht;
  aussen.LAUTSTAERKE_SCHUTZ_MS = LAUTSTAERKE_SCHUTZ_MS;
  aussen.standUebernehmen = standUebernehmen;
  aussen.ALT_MS = ALT_MS;
  aussen.istAlt = istAlt;
  aussen.LANG_MS = LANG_MS;
  aussen.WACKEL_PX = WACKEL_PX;
  aussen.langerDruck = langerDruck;
})(typeof module !== 'undefined' ? module.exports : (window.Regeln = {}));
