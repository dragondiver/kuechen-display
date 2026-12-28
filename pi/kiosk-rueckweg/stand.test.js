// Test für stand.js: node --test pi/kiosk-rueckweg/stand.test.js
const test = require('node:test');
const assert = require('node:assert');
const { kdRezeptInfo, kdStandLesen, kdStandSatz, kdSprung, kdTasteOhneWirkung, kdReiterNummer, kdSchonDa, kdTimerAuftrag, kdAnzeigeZiel } = require('./stand.js');

const schritt = (n, m, extra) => Object.assign({ ansicht: 'schritt', schritt: n, schritte: m, seite: 1, seiten: 1, reiter: '', reiterliste: [] }, extra);
const uebersicht = { ansicht: 'uebersicht', schritt: null, schritte: 6, seite: null, seiten: null, reiter: '', reiterliste: [] };

test('Satz', () => {
  assert.strictEqual(kdStandSatz(uebersicht), 'Übersicht');
  assert.strictEqual(kdStandSatz(schritt(3, 6)), 'Schritt 3 von 6');
  assert.strictEqual(kdStandSatz(schritt(3, 6, { seite: 2, seiten: 2 })), 'Schritt 3 von 6, Seite 2 von 2');
  assert.strictEqual(kdStandSatz(schritt(2, 4, { reiter: 'Dressing' })), 'Reiter Dressing, Schritt 2 von 4');
  assert.strictEqual(kdStandSatz(null), null);
  assert.strictEqual(kdStandSatz(schritt(null, 6)), null);
});

test('Lesen aus dem Element', () => {
  const el = { dataset: { kdAnsicht: 'schritt', kdSchritt: '3', kdSchritte: '6', kdSeite: '1', kdSeiten: '1', kdReiter: '' } };
  assert.deepStrictEqual(kdStandLesen({ querySelector: () => el }), schritt(3, 6));
  assert.strictEqual(kdStandLesen({ querySelector: () => null }), null);
  assert.strictEqual(kdStandLesen({ querySelector: () => ({ dataset: { kdAnsicht: 'x' } }) }), null);
});

test('Sprung zu Nummer', () => {
  assert.deepStrictEqual(kdSprung(schritt(1, 6), { nummer: 4 }), { ziel: 4, nachricht: { befehl: 'schritt', nummer: 4 } });
  assert.strictEqual(kdSprung(schritt(1, 6), { nummer: 7 }).fehler, 'Dieser Reiter hat nur 6 Schritte.');
  assert.strictEqual(kdSprung(schritt(1, 1), { nummer: 2 }).fehler, 'Dieser Reiter hat nur 1 Schritt.');
  assert.ok(kdSprung(schritt(1, 6), { nummer: 0 }).fehler);
  assert.ok(kdSprung(schritt(1, 6), { nummer: 2.5 }).fehler);
  assert.ok(kdSprung(schritt(1, 6), { nummer: 2, anzahl: 1, richtung: 'vor' }).fehler);
});

test('Sprung um Anzahl', () => {
  assert.deepStrictEqual(kdSprung(schritt(2, 6), { anzahl: 3, richtung: 'vor' }), { ziel: 5, nachricht: { befehl: 'um', anzahl: 3 } });
  assert.deepStrictEqual(kdSprung(schritt(4, 6), { anzahl: 2, richtung: 'zurueck' }), { ziel: 2, nachricht: { befehl: 'um', anzahl: -2 } });
  assert.strictEqual(kdSprung(schritt(5, 6), { anzahl: 2, richtung: 'vor' }).fehler, 'Dieser Reiter hat nur 6 Schritte.');
  assert.ok(kdSprung(schritt(2, 6), { anzahl: 2, richtung: 'zurueck' }).fehler.startsWith('So weit zurück'));
  assert.ok(kdSprung(schritt(2, 6), { anzahl: 1, richtung: 'seitwaerts' }).fehler);
  assert.ok(kdSprung(schritt(2, 6), { anzahl: 1 }).fehler);
});

test('Sprung von der Übersicht', () => {
  assert.deepStrictEqual(kdSprung(uebersicht, { anzahl: 3, richtung: 'vor' }), { ziel: 3, nachricht: { befehl: 'um', anzahl: 3 } });
  assert.strictEqual(kdSprung(uebersicht, { anzahl: 7, richtung: 'vor' }).fehler, 'Dieser Reiter hat nur 6 Schritte.');
  assert.strictEqual(kdSprung(uebersicht, { anzahl: 1, richtung: 'zurueck' }).fehler, 'Hier geht es nur vor.');
  assert.deepStrictEqual(kdSprung(uebersicht, { nummer: 2 }), { ziel: 2, nachricht: { befehl: 'schritt', nummer: 2 } });
});

test('Ohne Stand kein Sprung', () => {
  assert.strictEqual(kdSprung(null, { nummer: 2 }).fehler, 'Hier gibt es keine Schritte.');
  assert.strictEqual(kdSprung(null, { nummer: 2 }, false).fehler, 'Hier gibt es keine Schritte.');
});

test('Ladezustand: Element da, Stand noch nicht fertig', () => {
  assert.strictEqual(kdSprung(null, { nummer: 2 }, true).fehler, 'Die Seite lädt noch, versuch es gleich noch mal.');
  assert.deepStrictEqual(kdSprung(schritt(1, 6), { nummer: 2 }, true), { ziel: 2, nachricht: { befehl: 'schritt', nummer: 2 } });
});

test('Taste ohne Wirkung am Ende', () => {
  assert.strictEqual(kdTasteOhneWirkung(schritt(6, 6), 'vor'), true);
  assert.strictEqual(kdTasteOhneWirkung(schritt(6, 6, { seite: 2, seiten: 2 }), 'vor'), true);
  assert.strictEqual(kdTasteOhneWirkung(schritt(6, 6, { seite: 1, seiten: 2 }), 'vor'), false);
  assert.strictEqual(kdTasteOhneWirkung(schritt(5, 6), 'vor'), false);
  assert.strictEqual(kdTasteOhneWirkung(schritt(6, 6), 'zurueck'), false);
  // Reiter ohne Liste: gleiche Regel
  assert.strictEqual(kdTasteOhneWirkung(schritt(6, 6, { reiter: 'Dressing' }), 'vor'), true);
  assert.strictEqual(kdTasteOhneWirkung(uebersicht, 'vor'), false);
  assert.strictEqual(kdTasteOhneWirkung(null, 'vor'), false);
});

test('Ladezustand ist noch kein Stand', () => {
  const lies = (dataset) => kdStandLesen({ querySelector: () => ({ dataset }) });
  assert.strictEqual(lies({ kdAnsicht: 'schritt', kdSchritt: '1', kdSchritte: '0', kdSeite: '1', kdSeiten: '1' }), null);
  assert.strictEqual(lies({ kdAnsicht: 'uebersicht' }), null);
  assert.strictEqual(lies({ kdAnsicht: 'uebersicht', kdSchritte: '0' }), null);
  assert.deepStrictEqual(lies({ kdAnsicht: 'uebersicht', kdSchritte: '6' }), uebersicht);
});

// Reiter (ki-telefon#71)
const LISTE = [{ name: 'Ganzes Hähnchen', schritte: 3 }, { name: 'Pommes Spezial', schritte: 4 }];
const mitReitern = (n, name, extra) => schritt(n, LISTE.find((r) => r.name === name).schritte, Object.assign({ reiter: name, reiterliste: LISTE }, extra));
const reiterUebersicht = Object.assign({}, uebersicht, { schritte: 3, reiter: 'Ganzes Hähnchen', reiterliste: LISTE });

test('Reiterliste lesen, kaputtes JSON ist keine Liste', () => {
  const lies = (liste) => kdStandLesen({ querySelector: () => ({ dataset: { kdAnsicht: 'schritt', kdSchritt: '1', kdSchritte: '3', kdSeite: '1', kdSeiten: '1', kdReiter: 'Ganzes Hähnchen', kdReiterliste: liste } }) });
  assert.deepStrictEqual(lies(JSON.stringify(LISTE)).reiterliste, LISTE);
  assert.deepStrictEqual(lies('{kaputt').reiterliste, []);
  assert.deepStrictEqual(lies('{"name":"x"}').reiterliste, []);
  assert.deepStrictEqual(lies('[{"name":"A"}]').reiterliste, []);
  assert.deepStrictEqual(lies('[{"name":"A","schritte":0}]').reiterliste, []);
  assert.deepStrictEqual(lies(undefined).reiterliste, []);
  assert.strictEqual(lies('{kaputt').schritte, 3);
});

test('Name auf Reiternummer', () => {
  assert.deepStrictEqual(kdReiterNummer(LISTE, 'Pommes Spezial'), { nummer: 2, name: 'Pommes Spezial' });
  assert.deepStrictEqual(kdReiterNummer(LISTE, '  pommes SPEZIAL '), { nummer: 2, name: 'Pommes Spezial' });
  assert.deepStrictEqual(kdReiterNummer(LISTE, 'Pommes'), { nummer: 2, name: 'Pommes Spezial' });
  assert.deepStrictEqual(kdReiterNummer(LISTE, 'spezial'), { nummer: 2, name: 'Pommes Spezial' });
  assert.deepStrictEqual(kdReiterNummer(LISTE, 'ganzes'), { nummer: 1, name: 'Ganzes Hähnchen' });
  assert.strictEqual(kdReiterNummer(LISTE, 'Dressing').fehler, 'Einen Reiter Dressing gibt es hier nicht. Reiter: Ganzes Hähnchen, Pommes Spezial.');
  assert.strictEqual(kdReiterNummer(LISTE, 'mmes').fehler.startsWith('Einen Reiter mmes gibt es'), true);
  assert.strictEqual(kdReiterNummer([], 'x').fehler, 'Dieses Rezept hat keine Reiter.');
});

test('Name: genauer Treffer schlägt Wortanfang, mehrdeutig ist ein Fehler', () => {
  const l = [{ name: 'Sauce', schritte: 2 }, { name: 'Sauce Spezial', schritte: 3 }, { name: 'Salat', schritte: 1 }];
  assert.strictEqual(kdReiterNummer(l, 'sauce').nummer, 1);
  assert.strictEqual(kdReiterNummer(l, 'Sa').fehler, 'Sa passt auf mehrere Reiter: Sauce, Sauce Spezial, Salat.');
  assert.strictEqual(kdReiterNummer(l, 'Sauce Sp').nummer, 2);
});

test('Sprung zu Reiter mit Nummer', () => {
  assert.deepStrictEqual(kdSprung(mitReitern(1, 'Ganzes Hähnchen'), { reiter: 'pommes', nummer: 2 }), {
    ziel: 2, reiterName: 'Pommes Spezial', nachricht: { befehl: 'reiter', reiter: 2, nummer: 2 },
  });
  assert.deepStrictEqual(kdSprung(reiterUebersicht, { reiter: 'Pommes Spezial', nummer: 4 }).nachricht, { befehl: 'reiter', reiter: 2, nummer: 4 });
});

test('Sprung zu Reiter allein', () => {
  assert.deepStrictEqual(kdSprung(mitReitern(2, 'Ganzes Hähnchen'), { reiter: 'Pommes' }), {
    ziel: null, reiterName: 'Pommes Spezial', nachricht: { befehl: 'reiter', reiter: 2 },
  });
});

test('Reiter mit Anzahl ist ein Fehler', () => {
  assert.strictEqual(kdSprung(mitReitern(1, 'Ganzes Hähnchen'), { reiter: 'Pommes', anzahl: 1, richtung: 'vor' }).fehler, 'Reiter und Anzahl gehen nicht zusammen.');
});

test('Reiter ohne Reiterliste und unbekannter Reiter', () => {
  assert.strictEqual(kdSprung(schritt(1, 6), { reiter: 'Pommes' }).fehler, 'Dieses Rezept hat keine Reiter.');
  assert.strictEqual(kdSprung(mitReitern(1, 'Ganzes Hähnchen'), { reiter: 'Dressing', nummer: 1 }).fehler,
    'Einen Reiter Dressing gibt es hier nicht. Reiter: Ganzes Hähnchen, Pommes Spezial.');
  assert.strictEqual(kdSprung(mitReitern(1, 'Ganzes Hähnchen'), { reiter: 5 }).fehler, 'Der Reitername muss ein Text sein.');
  assert.ok(kdSprung(mitReitern(1, 'Ganzes Hähnchen'), { reiter: 'Pommes', nummer: 0 }).fehler);
});

test('Schrittgrenze gilt im Ziel-Reiter', () => {
  // Der offene Reiter hat 3 Schritte, das Ziel 4: Schritt 4 im Ziel ist erlaubt, Schritt 5 nicht.
  assert.ok(kdSprung(mitReitern(1, 'Ganzes Hähnchen'), { reiter: 'Pommes', nummer: 4 }).ziel === 4);
  assert.strictEqual(kdSprung(mitReitern(1, 'Ganzes Hähnchen'), { reiter: 'Pommes', nummer: 5 }).fehler,
    'Der Reiter Pommes Spezial hat nur 4 Schritte. Weitere Reiter: Ganzes Hähnchen.');
  assert.strictEqual(kdSprung(mitReitern(1, 'Pommes Spezial'), { reiter: 'Hähnchen', nummer: 4 }).fehler,
    'Der Reiter Ganzes Hähnchen hat nur 3 Schritte. Weitere Reiter: Pommes Spezial.');
});

test('Fehlermeldung nennt den Reiter, sobald es eine Liste gibt', () => {
  assert.strictEqual(kdSprung(mitReitern(1, 'Ganzes Hähnchen'), { nummer: 4 }).fehler, 'Der Reiter Ganzes Hähnchen hat nur 3 Schritte. Weitere Reiter: Pommes Spezial.');
  assert.strictEqual(kdSprung(mitReitern(3, 'Ganzes Hähnchen'), { anzahl: 1, richtung: 'vor' }).fehler, 'Der Reiter Ganzes Hähnchen hat nur 3 Schritte. Weitere Reiter: Pommes Spezial.');
  assert.strictEqual(kdSprung(reiterUebersicht, { nummer: 4 }).fehler, 'Der Reiter Ganzes Hähnchen hat nur 3 Schritte. Weitere Reiter: Pommes Spezial.');
  // Ohne Liste bleibt der alte Text.
  assert.strictEqual(kdSprung(schritt(1, 6, { reiter: 'X' }), { nummer: 7 }).fehler, 'Dieser Reiter hat nur 6 Schritte.');
});

test('Reiter-Sprung ist schon erledigt', () => {
  const ziel = kdSprung(mitReitern(2, 'Pommes Spezial'), { reiter: 'Pommes', nummer: 2 });
  assert.strictEqual(kdSchonDa(mitReitern(2, 'Pommes Spezial'), ziel), true);
  assert.strictEqual(kdSchonDa(mitReitern(3, 'Pommes Spezial'), ziel), false);
  assert.strictEqual(kdSchonDa(mitReitern(2, 'Ganzes Hähnchen'), ziel), false);
  const nurReiter = kdSprung(mitReitern(3, 'Pommes Spezial'), { reiter: 'Pommes' });
  assert.strictEqual(kdSchonDa(mitReitern(3, 'Pommes Spezial'), nurReiter), true);
  assert.strictEqual(kdSchonDa(reiterUebersicht, kdSprung(reiterUebersicht, { reiter: 'Hähnchen' })), false);
  assert.strictEqual(kdSchonDa(schritt(2, 6), { ziel: 2, nachricht: {} }), true);
});

test('Name mit Leerraum am Rand gilt als derselbe Reiter', () => {
  const offen = mitReitern(3, 'Ganzes Hähnchen', { reiter: '  Ganzes Hähnchen ' });
  assert.strictEqual(kdSprung(offen, { nummer: 4 }).fehler, 'Der Reiter Ganzes Hähnchen hat nur 3 Schritte. Weitere Reiter: Pommes Spezial.');
  assert.strictEqual(kdSchonDa(offen, kdSprung(offen, { reiter: 'hähnchen' })), true);
});

test('Nur der Reiter: auf Seite 2 nicht schon da, die Seite springt auf 1 zurück', () => {
  const sprung = kdSprung(mitReitern(3, 'Pommes Spezial'), { reiter: 'Pommes' });
  assert.strictEqual(kdSchonDa(mitReitern(3, 'Pommes Spezial', { seite: 2, seiten: 3 }), sprung), false);
  assert.strictEqual(kdSchonDa(mitReitern(3, 'Pommes Spezial', { seite: 1, seiten: 3 }), sprung), true);
  assert.strictEqual(kdSchonDa(mitReitern(3, 'Pommes Spezial', { seite: null, seiten: null }), sprung), true);
});

test('Taste ohne Wirkung mit Reitern (kuechen-display#154)', () => {
  // letzter Schritt jedes Reiters, auch des nicht letzten
  assert.strictEqual(kdTasteOhneWirkung(mitReitern(3, 'Ganzes Hähnchen'), 'vor'), true);
  assert.strictEqual(kdTasteOhneWirkung(mitReitern(4, 'Pommes Spezial'), 'vor'), true);
  assert.strictEqual(kdTasteOhneWirkung(mitReitern(3, 'Ganzes Hähnchen', { seite: 2, seiten: 2 }), 'vor'), true);
  // nicht letzter Schritt oder nicht letzte Seite
  assert.strictEqual(kdTasteOhneWirkung(mitReitern(2, 'Ganzes Hähnchen'), 'vor'), false);
  assert.strictEqual(kdTasteOhneWirkung(mitReitern(3, 'Ganzes Hähnchen', { seite: 1, seiten: 2 }), 'vor'), false);
  // zurück und Übersicht nie
  assert.strictEqual(kdTasteOhneWirkung(mitReitern(3, 'Ganzes Hähnchen'), 'zurueck'), false);
  assert.strictEqual(kdTasteOhneWirkung(reiterUebersicht, 'vor'), false);
});

test('Rezept aus der Adresse (rundfunk#246)', () => {
  assert.deepStrictEqual(kdRezeptInfo('/de/kd/recipes/42', '?servings=6'), { id: '42', portionen: 6 });
  assert.deepStrictEqual(kdRezeptInfo('/de/kd/recipes/42/', ''), { id: '42', portionen: null });
  assert.deepStrictEqual(kdRezeptInfo('/de/kd/recipes/abc-9_X/overview', ''), { id: 'abc-9_X', portionen: null });
  assert.deepStrictEqual(kdRezeptInfo('/en-US/kd/recipes/7/overview/', '?x=1&servings=2'), { id: '7', portionen: 2 });
  assert.deepStrictEqual(kdRezeptInfo('/de/kd/recipes/42', undefined), { id: '42', portionen: null });
});

test('Rezept aus der Adresse: Portionen nur als ganze Zahl ab 1', () => {
  for (const suche of ['?servings=0', '?servings=-2', '?servings=2.5', '?servings=abc', '?servings=', '?servings=1000']) {
    assert.strictEqual(kdRezeptInfo('/de/kd/recipes/42', suche).portionen, null, suche);
  }
});

test('Rezept aus der Adresse: Auswahl und fremde Seiten sind kein offenes Rezept', () => {
  assert.strictEqual(kdRezeptInfo('/de/kd/recipes', ''), null);
  assert.strictEqual(kdRezeptInfo('/de/kd/recipes/', ''), null);
  assert.strictEqual(kdRezeptInfo('/de/kd/plan', ''), null);
  assert.strictEqual(kdRezeptInfo('/de/kd/recipes/42/extra', ''), null);
  assert.strictEqual(kdRezeptInfo('/de/kd/recipes/4%202', ''), null);
  assert.strictEqual(kdRezeptInfo('/de/kd/recipes/' + 'x'.repeat(65), ''), null);
});

test('Timer-Auftrag der Seite', () => {
  const ok = (extra) => Object.assign({ quelle: 'kd-seite', art: 'timer_stellen', id: 1, sekunden: 1080 }, extra);
  assert.deepStrictEqual(kdTimerAuftrag(ok({ name: 'Nudeln' })), { daten: { sekunden: 1080, name: 'Nudeln' } });
  assert.deepStrictEqual(kdTimerAuftrag(ok()), { daten: { sekunden: 1080 } });
  assert.deepStrictEqual(kdTimerAuftrag(ok({ name: '  ' })), { daten: { sekunden: 1080 } });
  assert.deepStrictEqual(kdTimerAuftrag(ok({ name: ' Ein  sehr ' + 'x'.repeat(80) })).daten.name.length, 40);
  assert.deepStrictEqual(kdTimerAuftrag(ok({ sekunden: 86400 })), { daten: { sekunden: 86400 } });
  for (const s of [0, -1, 86401, 1.5, '60', null, undefined, NaN]) assert.ok(kdTimerAuftrag(ok({ sekunden: s })).fehler, String(s));
  assert.ok(kdTimerAuftrag(ok({ name: 5 })).fehler);
});

test('Timer-Auftrag: fremde Nachrichten sind keine', () => {
  assert.strictEqual(kdTimerAuftrag(null), null);
  assert.strictEqual(kdTimerAuftrag('x'), null);
  assert.strictEqual(kdTimerAuftrag({ quelle: 'andere', art: 'timer_stellen', sekunden: 60 }), null);
  assert.strictEqual(kdTimerAuftrag({ quelle: 'kd-seite', art: 'anderes', sekunden: 60 }), null);
});

test('Anzeige tab to address', () => {
  assert.deepStrictEqual(kdAnzeigeZiel(undefined), { adresse: null });
  assert.deepStrictEqual(kdAnzeigeZiel('ergebnis'), { adresse: null });
  assert.deepStrictEqual(kdAnzeigeZiel('einkauf'), { adresse: 'https://mise-en-place.fhuber.com/de/shopping' });
  assert.deepStrictEqual(kdAnzeigeZiel('news'), { adresse: 'https://www.tagesschau.de/' });
  for (const bad of ['wetter', 'toString', '', null, 1, ['news']]) assert.ok(kdAnzeigeZiel(bad).fehler, String(bad));
});
