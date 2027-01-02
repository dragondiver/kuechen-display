// Camille on the recipe pages (draft: docs/entwuerfe/camille-kochansicht.html): practise French while the
// recipe stays open. Her face sits at the top right; a tap starts the conversation, pauses it and goes on.
// The state comes with /lage as `camille` ({zustand, text, satz}, pi/dienst/camille.py), taps go to POST /camille.
// Nothing moves here, only the picture changes. Orange means: the microphone is open.
// Loaded as a content script before rueckweg.js; testable with node (camille.test.js).

const KD_CAMILLE_HOST = 'mise-en-place.fhuber.com';
const KD_CAMILLE_PAGE = 'http://localhost:8080/?seite=camille';
const KD_CAMILLE_TEXT_MS = 6000;
const KD_CAMILLE_MOODS = {
  zuhoeren: ['ruhig', 'hört zu'],
  nachdenken: ['denkt', 'überlegt'],
  sprechen: ['spricht', 'spricht'],
};

// What she shows. lesson: state from the bridge, mood: what the device does, text: a failure or ''.
function kdCamilleView(lesson, mood, text) {
  const v = { zustand: 'bereit', bild: 'ruhig', wer: 'Camille', was: 'Französisch reden', offen: false, beenden: false, tipp: 'sprechen', name: 'Mit Camille reden' };
  if (lesson === 'laeuft' && Object.hasOwn(KD_CAMILLE_MOODS, mood)) {
    v.zustand = mood;
    v.bild = KD_CAMILLE_MOODS[mood][0];
    v.was = KD_CAMILLE_MOODS[mood][1];
    // While she thinks the microphone stays open, so that a sentence can be finished.
    v.offen = mood !== 'sprechen';
    v.tipp = 'pause';
    v.name = 'Pause machen';
  } else if (lesson === 'laeuft' || lesson === 'verbindet') {
    v.zustand = 'verbindet'; v.was = 'kommt gleich'; v.beenden = true; v.tipp = null; v.name = 'Camille kommt gleich';
  } else if (lesson === 'pause') {
    v.zustand = 'pause'; v.wer = 'Pause'; v.was = 'Mikrofon zu'; v.beenden = true; v.name = 'Weiterreden';
  }
  if (text) v.was = text;
  return v;
}

function kdCamilleTalks(lesson) { return lesson === 'verbindet' || lesson === 'laeuft'; }

// Where she sits on a page of mise-en-place, null for not at all.
// schritt: cooking view, zeile: overview (the header line is free on the right), ecke: other kd pages, there
// only while a conversation is open, because nobody starts one from the recipe list.
function kdCamillePlace(loc, lesson) {
  if (loc.host !== KD_CAMILLE_HOST) return null;
  const m = /^\/[a-z]{2}(?:-[A-Za-z]+)?\/kd\/recipes(?:\/([^/]+))?(\/overview)?\/?$/.exec(loc.pathname);
  if (!m) return null;
  if (m[1] && m[1] !== 'neu') return m[2] ? 'zeile' : 'schritt';
  return lesson === 'aus' ? null : 'ecke';
}

// A conversation that begins on a page without her (Spotify, YouTube, Haus) is shown on her own page.
// before is null until the first answer: then somebody has just come here on purpose.
function kdCamilleLeaves(place, before, now) {
  return place === null && before !== null && !kdCamilleTalks(before) && kdCamilleTalks(now);
}

const KD_CAMILLE_CSS = `
  :host { all: initial; position: fixed; top: 0; right: 0; z-index: 2147483600; }
  .camille { --g: 156px; --fg: #1b1a18; --mu: #85827a; --ln: #d3d2cc; --bg: #ecebe5; --ac: #e8762b;
             position: fixed; top: 20px; right: 48px; display: flex; align-items: center; gap: 22px; color: var(--fg);
             font: 400 24px/1.25 "Hanken Grotesk", "Nimbus Sans", sans-serif; user-select: none; -webkit-user-select: none; }
  .camille[hidden] { display: none; }
  button { all: unset; box-sizing: border-box; cursor: pointer; -webkit-tap-highlight-color: transparent; }
  .gesicht { position: relative; flex: none; width: var(--g); height: var(--g); border-radius: 50%; background: #bccdd3; overflow: hidden; transition: box-shadow .3s, background .3s; }
  .gesicht img { position: absolute; left: 4%; top: 5%; width: 92%; height: 92%; opacity: 0; transition: opacity .2s; }
  .camille[data-bild="ruhig"] .ruhig, .camille[data-bild="spricht"] .spricht, .camille[data-bild="denkt"] .denkt { opacity: 1; }
  .wort { text-align: right; color: var(--mu); pointer-events: none; }
  .wort b { display: block; font-weight: 500; font-size: 28px; color: var(--fg); }
  .wort span { display: block; white-space: nowrap; }
  .ende { display: none; height: 60px; line-height: 56px; padding: 0 22px; margin-top: 10px; border: 2px solid var(--mu); border-radius: 8px; color: var(--fg); pointer-events: auto; }
  .camille[data-beenden="ja"] .ende { display: inline-block; }
  .camille[data-zustand="sprechen"] .gesicht { box-shadow: 0 0 0 7px var(--bg), 0 0 0 10px var(--mu); }
  .camille[data-zustand="verbindet"] .gesicht { box-shadow: 0 0 0 7px var(--bg), 0 0 0 10px var(--ln); }
  .camille[data-offen="ja"] .gesicht { box-shadow: 0 0 0 7px var(--ac); }
  .camille[data-zustand="pause"] .gesicht { background: var(--ln); }
  .camille[data-zustand="pause"] img { filter: grayscale(1) opacity(.5); }
  .halt { position: absolute; inset: 0; display: none; place-items: center; }
  .camille[data-zustand="pause"] .halt { display: grid; }
  .halt svg { width: 40%; fill: var(--fg); }
  .camille[data-zustand="bereit"] { --g: 104px; top: 36px; }
  .camille[data-reiter="ja"] { top: 104px; }
  .camille[data-reiter="ja"][data-zustand="bereit"] { top: 124px; }
  /* Last step: "Fertig gekocht" needs the room and ends the conversation as well. */
  .camille[data-eng="ja"] .wort { display: none; }
  /* A sentence about a failure may take the room for a few seconds, wherever she sits. */
  .camille[data-text="ja"] .wort { display: block; background: var(--bg); padding: 6px 0 6px 14px; }
  .camille[data-text="ja"] .wort span { white-space: normal; max-width: 300px; font-size: 22px; }
  /* Overview: in the header line, 88 px high */
  .camille[data-ort="zeile"] { --g: 68px; top: 10px; gap: 18px; }
  .camille[data-ort="zeile"] .wort { display: flex; align-items: center; gap: 14px; }
  .camille[data-ort="zeile"] .ende { margin: 0; order: -1; }
  .camille[data-ort="zeile"] .wort b { font-size: 24px; }
  .camille[data-ort="zeile"] .wort span { font-size: 22px; }
  .camille[data-ort="ecke"] { --g: 104px; top: auto; right: 40px; bottom: 32px; }
  .camille[data-ort="ecke"]:not([data-text="ja"]) .wort { display: none; }`;

const KD_CAMILLE_HTML = function (url) {
  return `<div class="camille" hidden>
    <div class="wort"><b></b><span role="status"></span><button class="ende">Beenden</button></div>
    <button class="gesicht"><img class="ruhig" alt="" src="${url('camille-ruhig.webp')}"><img class="spricht" alt="" src="${url('camille-spricht.webp')}"><img class="denkt" alt="" src="${url('camille-denkt.webp')}">
      <i class="halt"><svg viewBox="0 0 64 64"><path d="M20 10l34 22-34 22z"/></svg></i></button>
  </div>`;
};

// deps: root (shadow root with KD_CAMILLE_HTML), loc, page() -> {reiter, eng} of the cooking view,
// send(action) -> Promise of {ok, daten}, leave() -> go to her own page, font() -> font family of the page or ''.
function kdCamille(deps) {
  const el = deps.root.querySelector('.camille'), who = el.querySelector('b'), what = el.querySelector('span');
  const face = el.querySelector('.gesicht'), end = el.querySelector('.ende');
  let lesson = null, mood = 'aus', text = '', own = '', timer = 0, sending = false;

  function view() { return kdCamilleView(lesson, mood, text || own); }
  // Called on every change and several times a second: mise-en-place switches pages without a reload.
  function refresh() {
    const place = lesson === null ? null : kdCamillePlace(deps.loc, lesson);
    el.hidden = !place;
    if (!place) return;
    const v = view(), page = place === 'schritt' ? deps.page() : { reiter: false, eng: false };
    const flag = function (on) { return on ? 'ja' : 'nein'; };
    const font = deps.font();
    if (font && el.style.fontFamily !== font) el.style.fontFamily = font;
    Object.assign(el.dataset, {
      ort: place, zustand: v.zustand, bild: v.bild, offen: flag(v.offen), beenden: flag(v.beenden),
      reiter: flag(page.reiter), eng: flag(page.eng), text: flag(text || own),
    });
    if (who.textContent !== v.wer) who.textContent = v.wer;
    if (what.textContent !== v.was) what.textContent = v.was;
    face.setAttribute('aria-label', v.name);
  }
  // `camille` and `zustand` from /lage.
  function update(state, device) {
    if (!state) return;
    const before = lesson;
    lesson = state.zustand;
    mood = device;
    text = state.text || '';
    if (kdCamilleLeaves(kdCamillePlace(deps.loc, lesson), before, lesson)) deps.leave();
    refresh();
  }
  function act(action) {
    if (!action || sending) return;
    sending = true;
    clearTimeout(timer);
    own = '';
    deps.send(action).then(function (answer) {
      sending = false;
      if (!answer.ok) {
        own = (answer.daten && answer.daten.fehler) || 'Camille kann gerade nicht';
        timer = setTimeout(function () { own = ''; refresh(); }, KD_CAMILLE_TEXT_MS);
      }
      refresh();
    });
  }
  face.addEventListener('click', function () { act(view().tipp); });
  end.addEventListener('click', function () { act('beenden'); });
  return {
    refresh: refresh,
    update: update,
    // "Fertig gekocht" ends the conversation too.
    cooked: function () { if (lesson !== null && lesson !== 'aus') act('beenden'); },
  };
}

if (typeof module !== 'undefined') {
  module.exports = { kdCamilleView, kdCamillePlace, kdCamilleLeaves, kdCamille, KD_CAMILLE_CSS, KD_CAMILLE_HTML };
}
