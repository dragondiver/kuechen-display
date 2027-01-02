// Rules of Camille's page: node --test pi/kiosk/camille.test.js
const test = require('node:test');
const assert = require('node:assert');
const { view, tapAction, change, isDark } = require('./camille.js');

test('the microphone is shown open exactly while it is open', () => {
  assert.deepStrictEqual(['zuhoeren', 'nachdenken', 'sprechen', 'aus'].map((m) => view('laeuft', m, true, '').mikro),
    ['offen', 'offen', 'zu', 'zu']);
  for (const lesson of ['aus', 'verbindet', 'pause', null]) assert.strictEqual(view(lesson, 'zuhoeren', true, '').mikro, 'zu');
  for (const m of ['zuhoeren', 'nachdenken', 'sprechen']) {
    const v = view('laeuft', m, true, '');
    assert.strictEqual(v.zeile, v.mikro === 'offen' ? 'Mikrofon offen' : 'Mikrofon zu');
  }
});

test('the buttons fit the state', () => {
  const buttons = (lesson, mood) => { const v = view(lesson, mood, true, ''); return [v.los, v.pause, v.ende]; };
  assert.deepStrictEqual(buttons('aus', 'aus'), ['Französisch reden', false, false]);
  assert.deepStrictEqual(buttons('verbindet', 'aus'), ['', false, true]);
  assert.deepStrictEqual(buttons('laeuft', 'zuhoeren'), ['', true, true]);
  assert.deepStrictEqual(buttons('pause', 'aus'), ['Weiter reden', false, true]);
});

test('without the first report of the device she is still on her way', () => {
  assert.strictEqual(view('laeuft', 'aus', true, '').zustand, 'verbindet');
});

test('Elektra talking in the pause does not wake Camille', () => {
  assert.strictEqual(view('pause', 'sprechen', true, '').zustand, 'pause');
  assert.strictEqual(view('aus', 'sprechen', true, '').zustand, 'bereit');
});

test('a sentence about a failure replaces the second line', () => {
  assert.strictEqual(view('pause', 'aus', true, 'Das Gerät war gerade besetzt.').zeile, 'Das Gerät war gerade besetzt.');
  assert.strictEqual(view('aus', 'aus', false, '').zeile, 'Gerade nicht erreichbar');
});

test('a tap on her starts, pauses and goes on', () => {
  assert.deepStrictEqual(['aus', null, 'pause', 'laeuft', 'verbindet'].map(tapAction), ['sprechen', 'sprechen', 'sprechen', 'pause', null]);
});

test('her page comes up when a lesson begins, not while it goes on', () => {
  const opens = (a, b) => change(a, b, '').open;
  assert.ok(opens('aus', 'verbindet') && opens('pause', 'laeuft') && opens(null, 'laeuft'));
  assert.ok(!opens('verbindet', 'laeuft') && !opens('laeuft', 'laeuft') && !opens('laeuft', 'pause') && !opens(null, 'pause') && !opens(null, 'aus'));
});

test('she waves only after a real conversation that ended well', () => {
  const waves = (a, b, text) => change(a, b, text || '').farewell;
  assert.ok(waves('laeuft', 'aus') && waves('pause', 'aus'));
  assert.ok(!waves('laeuft', 'aus', 'Abgerissen.') && !waves('verbindet', 'aus') && !waves(null, 'aus') && !waves('aus', 'aus'));
});

// Fixed offset per case, so the test does not depend on the time zone of the machine.
function at(month, day, hour, minute, offset) {
  return { getFullYear: () => 2027, getHours: () => hour, getMinutes: () => minute, getTimezoneOffset: () => offset,
    valueOf: () => new Date(2027, month - 1, day, hour, minute).getTime() };
}
test('dark after sunset in Stuttgart, winter and summer', () => {
  const winter = (h, m) => isDark(at(12, 21, h, m, -60)), summer = (h, m) => isDark(at(6, 21, h, m, -120));
  assert.ok(winter(7, 30) && !winter(9, 0) && !winter(16, 0) && winter(17, 0));  // 08:13 to 16:29
  assert.ok(summer(4, 30) && !summer(6, 0) && !summer(21, 0) && summer(22, 0));  // 05:21 to 21:30
});
