// Camille on the recipe pages: node --test pi/kiosk-rueckweg/camille.test.js
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const { kdCamilleView, kdCamillePlace, kdCamilleLeaves, kdCamille, KD_CAMILLE_HTML } = require('./camille.js');

const file = (name) => fs.readFileSync(path.join(__dirname, name), 'utf-8');
const at = (pathname, host) => ({ host: host || 'mise-en-place.fhuber.com', pathname });

test('the orange ring is there exactly while the microphone is open', () => {
  assert.deepStrictEqual(['zuhoeren', 'nachdenken', 'sprechen', 'aus'].map((m) => kdCamilleView('laeuft', m, '').offen), [true, true, false, false]);
  for (const lesson of ['aus', 'verbindet', 'pause']) assert.strictEqual(kdCamilleView(lesson, 'zuhoeren', '').offen, false);
});

test('a tap starts, pauses and goes on, and does nothing while she is being fetched', () => {
  assert.deepStrictEqual(['aus', 'laeuft', 'pause', 'verbindet'].map((l) => kdCamilleView(l, 'zuhoeren', '').tipp), ['sprechen', 'pause', 'sprechen', null]);
  assert.deepStrictEqual(['aus', 'laeuft', 'pause', 'verbindet'].map((l) => kdCamilleView(l, 'zuhoeren', '').beenden), [false, false, true, true]);
});

test('her place: cooking view, overview, and elsewhere only during a lesson', () => {
  assert.strictEqual(kdCamillePlace(at('/de/kd/recipes/42'), 'aus'), 'schritt');
  assert.strictEqual(kdCamillePlace(at('/de/kd/recipes/42/overview'), 'aus'), 'zeile');
  for (const p of ['/de/kd/recipes', '/de/kd/recipes/neu']) {
    assert.strictEqual(kdCamillePlace(at(p), 'aus'), null);
    assert.strictEqual(kdCamillePlace(at(p), 'pause'), 'ecke');
  }
  assert.strictEqual(kdCamillePlace(at('/de/shopping'), 'laeuft'), null);
  assert.strictEqual(kdCamillePlace(at('/de/kd/recipes/42', 'open.spotify.com'), 'laeuft'), null);
});

test('a lesson that begins without her on the page leads to her own page', () => {
  assert.ok(kdCamilleLeaves(null, 'aus', 'verbindet') && kdCamilleLeaves(null, 'pause', 'laeuft'));
  assert.ok(!kdCamilleLeaves('schritt', 'aus', 'verbindet'));
  assert.ok(!kdCamilleLeaves(null, null, 'laeuft') && !kdCamilleLeaves(null, 'verbindet', 'laeuft') && !kdCamilleLeaves(null, 'laeuft', 'pause'));
});

function element() {
  const found = {}, handlers = {};
  return { dataset: {}, style: {}, hidden: true, textContent: '', attributes: {},
    setAttribute(k, v) { this.attributes[k] = v; }, addEventListener(t, f) { handlers[t] = f; }, click() { handlers.click(); },
    querySelector(s) { return (found[s] = found[s] || element()); } };
}
function setup(loc, answer) {
  const root = element(), sent = [], left = [];
  const c = kdCamille({ root, loc, page: () => ({ reiter: true, eng: false }), font: () => '', leave: () => left.push(1),
    send: (a) => { sent.push(a); return Promise.resolve(answer || { ok: true, daten: {} }); } });
  const el = root.querySelector('.camille');
  return { c, el, sent, left, face: el.querySelector('.gesicht'), end: el.querySelector('.ende'), what: el.querySelector('span') };
}
const settle = () => new Promise((done) => setImmediate(done));

test('she appears with the first answer of the service and sends what was tapped', async () => {
  const s = setup(at('/de/kd/recipes/42'));
  s.c.refresh();
  assert.strictEqual(s.el.hidden, true);
  s.c.update({ zustand: 'aus', text: '' }, 'aus');
  assert.strictEqual(s.el.hidden, false);
  assert.strictEqual(s.el.dataset.reiter, 'ja');
  s.face.click(); await settle();
  s.c.update({ zustand: 'laeuft', text: '' }, 'zuhoeren');
  s.face.click(); await settle();
  s.c.update({ zustand: 'pause', text: '' }, 'aus');
  s.end.click(); await settle();
  assert.deepStrictEqual(s.sent, ['sprechen', 'pause', 'beenden']);
  assert.strictEqual(s.left.length, 0);
});

test('an old service without `camille` shows nothing', () => {
  const s = setup(at('/de/kd/recipes/42'));
  s.c.update(undefined, 'aus');
  assert.strictEqual(s.el.hidden, true);
});

test('"Fertig gekocht" ends a lesson, and only a lesson', async () => {
  const s = setup(at('/de/kd/recipes/42'));
  s.c.cooked();
  s.c.update({ zustand: 'aus', text: '' }, 'aus');
  s.c.cooked();
  assert.deepStrictEqual(s.sent, []);
  s.c.update({ zustand: 'pause', text: '' }, 'aus');
  s.c.cooked(); await settle();
  assert.deepStrictEqual(s.sent, ['beenden']);
});

test('a refused tap shows the sentence of the service', async (t) => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const s = setup(at('/de/kd/recipes/42'), { ok: false, daten: { fehler: 'Camille ist gerade nicht erreichbar' } });
  s.c.update({ zustand: 'aus', text: '' }, 'aus');
  s.face.click(); await settle();
  assert.strictEqual(s.what.textContent, 'Camille ist gerade nicht erreichbar');
  t.mock.timers.tick(6000);
  assert.strictEqual(s.what.textContent, 'Französisch reden');
});

test('on Spotify a lesson that starts opens her page once', () => {
  const s = setup(at('/', 'open.spotify.com'));
  for (const z of ['aus', 'verbindet', 'laeuft']) s.c.update({ zustand: z, text: '' }, 'aus');
  assert.strictEqual(s.left.length, 1);
  assert.strictEqual(s.el.hidden, true);
});

test('pictures and path are allowed in the extension', () => {
  const manifest = JSON.parse(file('manifest.json'));
  const used = [...KD_CAMILLE_HTML((n) => 'X:' + n).matchAll(/X:([a-z.-]+)/g)].map((m) => m[1]);
  assert.deepStrictEqual(used.sort(), [...manifest.web_accessible_resources[0].resources].sort());
  for (const n of used) assert.ok(fs.existsSync(path.join(__dirname, n)), n);
  assert.match(file('hintergrund.js'), /const ERLAUBT = .*'\/camille'/);
});
