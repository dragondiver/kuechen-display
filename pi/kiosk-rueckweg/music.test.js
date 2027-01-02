// Test for the music button: node --test pi/kiosk-rueckweg/music.test.js
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { kdMusicRecipeId, kdMusicButton, KD_MUSIC_CSS, KD_MUSIC_NOTE_MS } = require('./music.js');

const file = (name) => fs.readFileSync(path.join(__dirname, name), 'utf8');
const page = (pathname, host) => ({ host: host || 'mise-en-place.fhuber.com', pathname: pathname, search: '' });

// A bar with a connection and no conversation, with fake elements.
function setup(t) {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const bar = { dataset: { verbunden: 'ja', zustand: 'aus' } };
  const button = { attributes: {}, setAttribute(k, v) { this.attributes[k] = v; }, addEventListener(e, f) { this[e] = f; } };
  // No innerHTML on purpose: the sentence must arrive as text.
  const note = { dataset: {}, style: {}, hidden: true, textContent: '' };
  const env = { id: '42', sent: [], answer: { ok: true, daten: {} } };
  env.music = kdMusicButton({
    bar, button, note,
    recipeId: () => env.id,
    send: (id) => { env.sent.push(id); return Promise.resolve(env.answer); },
    font: () => 'PageFont',
  });
  env.tap = async () => { button.click(); await null; };
  return Object.assign(env, { bar, button, note });
}

test('recipe id only on overview and cooking view', () => {
  assert.strictEqual(kdMusicRecipeId(page('/de/kd/recipes/42')), '42');
  assert.strictEqual(kdMusicRecipeId(page('/de/kd/recipes/42/overview')), '42');
  assert.strictEqual(kdMusicRecipeId(page('/de/kd/recipes')), null);
  assert.strictEqual(kdMusicRecipeId(page('/de/kd/recipes/42', 'open.spotify.com')), null);
});

test('the button follows a page change without reload', (t) => {
  const env = setup(t);
  assert.strictEqual(env.bar.dataset.musik, 'ja');
  env.id = null;
  env.music.refresh();
  assert.strictEqual(env.bar.dataset.musik, 'nein');
});

test('a tap sends the id once and shows the search', async (t) => {
  const env = setup(t);
  await env.tap();
  await env.tap();
  assert.deepStrictEqual(env.sent, ['42']);
  assert.strictEqual(env.bar.dataset.musik, 'sucht');
  assert.strictEqual(env.button.attributes['aria-disabled'], 'true');
});

test('a second tap before the answer sends nothing', (t) => {
  const env = setup(t);
  env.button.click();
  env.button.click();
  assert.deepStrictEqual(env.sent, ['42']);
});

test('no sentence when no recipe is open as the result arrives', (t) => {
  const env = setup(t);
  env.music.update({ zustand: 'sucht', text: '' });
  env.id = null;
  env.music.refresh();
  env.music.update({ zustand: 'laeuft', text: 'Los.' });
  assert.strictEqual(env.note.hidden, true);
});

test('nothing happens during a conversation or without connection', async (t) => {
  const env = setup(t);
  for (const [key, value] of [['zustand', 'sprechen'], ['verbunden', 'nein']]) {
    const before = env.bar.dataset[key];
    env.bar.dataset[key] = value;
    env.music.refresh();
    await env.tap();
    assert.strictEqual(env.button.attributes['aria-disabled'], 'true');
    env.bar.dataset[key] = before;
  }
  assert.deepStrictEqual(env.sent, []);
});

test('a search from the service survives a reload', async (t) => {
  const env = setup(t);
  env.music.update({ zustand: 'sucht', text: '' });
  assert.strictEqual(env.bar.dataset.musik, 'sucht');
  await env.tap();
  assert.deepStrictEqual(env.sent, []);
});

test('the sentence shows as text for a few seconds', (t) => {
  const env = setup(t);
  for (const kind of ['laeuft', 'fehler']) {
    env.music.update({ zustand: kind, text: '<b>Ya Rayah</b>' });
    assert.strictEqual(env.note.hidden, false);
    assert.strictEqual(env.note.textContent, '<b>Ya Rayah</b>');
    assert.strictEqual(env.note.dataset.art, kind);
    assert.strictEqual(env.note.style.fontFamily, 'PageFont');
    assert.strictEqual(env.bar.dataset.musik, 'ja');
    env.music.update(null);  // handed out once, the next /lage has nothing
    t.mock.timers.tick(KD_MUSIC_NOTE_MS - 1);
    assert.strictEqual(env.note.hidden, false);
    t.mock.timers.tick(1);
    assert.strictEqual(env.note.hidden, true);
  }
});

test('leaving the recipe removes the sentence for good', (t) => {
  const env = setup(t);
  env.music.update({ zustand: 'laeuft', text: 'Los.' });
  env.id = null;
  env.music.refresh();
  env.id = '42';
  env.music.refresh();
  assert.strictEqual(env.note.hidden, true);
});

test('a refused tap shows the reason', async (t) => {
  const env = setup(t);
  env.answer = { ok: false, daten: { fehler: 'Elektra ist gerade nicht erreichbar' } };
  await env.tap();
  assert.strictEqual(env.note.textContent, 'Elektra ist gerade nicht erreichbar');
  assert.strictEqual(env.bar.dataset.musik, 'ja');
});

test('the background passes /musik on to the service', async () => {
  let listener;
  const calls = [];
  vm.runInNewContext(file('hintergrund.js'), {
    chrome: { tabs: { onUpdated: { addListener() {} } }, runtime: { onMessage: { addListener: (f) => { listener = f; } } } },
    fetch: (url, init) => { calls.push([url, init.body]); return Promise.resolve({ ok: true, headers: { get: () => '' } }); },
    URL,
  });
  await new Promise((done) => listener({ art: 'melde', pfad: '/musik', daten: { id: '42' } }, {}, done));
  assert.deepStrictEqual(calls, [['http://localhost:8080/musik', '{"id":"42"}']]);
});

test('the manifest loads the helpers before rueckweg.js', () => {
  assert.deepStrictEqual(JSON.parse(file('manifest.json')).content_scripts[0].js, ['stand.js', 'music.js', 'camille.js', 'rueckweg.js']);
});

// The real content scripts over a stand-in DOM: every selector gives one element that remembers what
// was set on it.
function fakeElement() {
  const found = {};
  return {
    dataset: {}, hidden: true, textContent: '', classList: { add() {}, remove() {}, toggle() {} },
    style: { setProperty() {} }, setAttribute() {}, addEventListener() {}, append() {},
    querySelector(s) { return (found[s] = found[s] || fakeElement()); },
    attachShadow() { return (this.shadow = fakeElement()); },
  };
}

test('rueckweg.js hands `musik` from /lage to the button', () => {
  const created = [];
  const lage = { zustand: 'aus', verbunden: true, musik: { zustand: 'laeuft', text: 'Los.' } };
  const context = {
    location: Object.assign(page('/de/kd/recipes/42/overview'), { origin: 'https://mise-en-place.fhuber.com', hash: '' }),
    document: {
      hidden: false, documentElement: fakeElement(), addEventListener() {},
      createElement() { const e = fakeElement(); created.push(e); return e; },
      getElementById: () => null, querySelector: () => null, querySelectorAll: () => [],
    },
    chrome: { runtime: { getURL: (name) => name, sendMessage(m, done) { if (m.art === 'lage') done(lage); else done({ ok: true, daten: {} }); } } },
    sessionStorage: { getItem: () => null }, addEventListener() {}, postMessage() {},
    setInterval() {}, setTimeout() {}, clearTimeout() {}, URLSearchParams,
  };
  context.window = context.top = context;
  vm.createContext(context);
  for (const name of ['stand.js', 'music.js', 'camille.js', 'rueckweg.js']) vm.runInContext(file(name), context);
  const note = created[0].shadow.querySelector('.music-note');
  assert.strictEqual(note.textContent, 'Los.');
  assert.strictEqual(note.hidden, false);
});

// Orange, wake word dot and click of the microphone must not reach the music button.
test('the microphone is addressed by its class, not as "button"', () => {
  const source = file('rueckweg.js');
  const bar = source.slice(source.indexOf('  schatten.innerHTML'), source.indexOf("  document.documentElement.append(wirt)"));
  assert.doesNotMatch(bar, /\.leiste[^\n{]*\sbutton/);
  assert.doesNotMatch(bar, /button::after/);
  assert.doesNotMatch(source, /schatten\.querySelector\('button'\)/);
  assert.doesNotMatch(KD_MUSIC_CSS, /f39a2b/);
});
