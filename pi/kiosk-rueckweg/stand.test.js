// Test für stand.js: node --test pi/kiosk-rueckweg/stand.test.js
const test = require('node:test');
const assert = require('node:assert');
const { kdStandLesen, kdStandSatz, kdSprung, kdTasteOhneWirkung } = require('./stand.js');

const schritt = (n, m, extra) => Object.assign({ ansicht: 'schritt', schritt: n, schritte: m, seite: 1, seiten: 1, reiter: '' }, extra);
const uebersicht = { ansicht: 'uebersicht', schritt: null, schritte: 6, seite: null, seiten: null, reiter: '' };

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
  assert.strictEqual(kdTasteOhneWirkung(schritt(6, 6, { reiter: 'Dressing' }), 'vor'), false);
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
