// Music button in the return bar (kuechen-display#208). Visible while a recipe is open; one tap asks the
// kitchen service (POST /musik) to have the rundfunk bridge play music that fits the recipe (rundfunk#366).
// The state of the search comes back with /lage as `musik`: {zustand: 'sucht'} while it runs, then
// {zustand: 'laeuft' | 'fehler', text} exactly once. The service keeps that state, so it survives a page
// change; a sentence that was handed out is not handed out again.
// Loaded as a content script before rueckweg.js; testable with node (music.test.js).

const KD_MUSIC_HOST = 'mise-en-place.fhuber.com';
const KD_MUSIC_NOTE_MS = 6000;

// The id of the open recipe (overview or cooking view), otherwise null.
function kdMusicRecipeId(loc) {
  if (loc.host !== KD_MUSIC_HOST) return null;
  const info = typeof kdRezeptInfo === 'function' ? kdRezeptInfo : require('./stand.js').kdRezeptInfo;
  const found = info(loc.pathname, loc.search);
  return found ? found.id : null;
}

// Placed between the microphone and the volume slider. The breathing animation is `atmen` from rueckweg.js.
const KD_MUSIC_CSS = `
      .leiste[data-musik="nein"] .music, .leiste[data-musik="nein"] .music-divider { display: none; }
      .music { cursor: pointer; }
      .leiste[data-musik="sucht"] .music { animation: atmen 1.4s ease-in-out infinite; }
      .leiste[data-verbunden="nein"] .music, .leiste:not([data-zustand="aus"]) .music { opacity: .25; }
      .music[aria-disabled="true"] { cursor: default; }
      .music[aria-disabled="true"]:active { background: transparent; }
      /* The sentence sits below the bar, in the left column of the recipe pages: it covers the back link and
         at most the title for a few seconds, never ingredients or steps. Taps go through it. */
      .music-note { position: absolute; top: 56px; left: 0; right: 0; box-sizing: border-box; padding: 12px 18px;
          border-radius: 18px; background: rgb(36,40,48); border: 1px solid rgba(255,255,255,.16);
          box-shadow: 0 6px 22px rgba(0,0,0,.35); color: #fff; pointer-events: none; overflow-wrap: anywhere;
          font: 500 21px/1.35 "Hanken Grotesk", "Nimbus Sans", sans-serif; }
      .music-note[data-art="fehler"] { background: rgb(120,30,30); }
      .music-note[hidden] { display: none; }`;

// deps: bar (.leiste, its data-zustand and data-verbunden are set by rueckweg.js), button, note,
// recipeId() -> id or null, send(id) -> Promise of {ok, daten}, font() -> font family of the page or ''.
function kdMusicButton(deps) {
  const bar = deps.bar, button = deps.button, note = deps.note;
  let searching = false, sending = false, noteTimer = 0, noteRecipe = null;

  function tappable() {
    return !!deps.recipeId() && !searching && !sending
      && bar.dataset.verbunden === 'ja' && bar.dataset.zustand === 'aus';
  }
  function hideNote() {
    clearTimeout(noteTimer);
    note.hidden = true;
    note.textContent = '';
  }
  // Called on every change and several times a second: mise-en-place switches pages without a reload.
  function refresh() {
    const id = deps.recipeId();
    bar.dataset.musik = !id ? 'nein' : searching || sending ? 'sucht' : 'ja';
    button.setAttribute('aria-disabled', tappable() ? 'false' : 'true');
    if (!note.hidden && id !== noteRecipe) hideNote();
  }
  function showNote(kind, text) {
    hideNote();
    // With no recipe open any more (Spotify, YouTube, Haus) there is no sentence; Elektra says it anyway.
    if (!deps.recipeId()) return;
    const font = deps.font();
    if (font) note.style.fontFamily = font;
    note.dataset.art = kind;
    note.textContent = text;
    note.hidden = false;
    noteRecipe = deps.recipeId();
    noteTimer = setTimeout(hideNote, KD_MUSIC_NOTE_MS);
  }
  // `musik` from /lage.
  function update(musik) {
    const state = musik && musik.zustand;
    if (state === 'sucht') {
      searching = true;
      hideNote();
    } else if (state === 'laeuft' || state === 'fehler') {
      searching = false;
      showNote(state, String(musik.text || ''));
    } else if (!sending) {
      searching = false;
    }
    refresh();
  }
  function tap() {
    if (!tappable()) return;
    const id = deps.recipeId();
    sending = true;
    hideNote();
    refresh();
    deps.send(id).then(function (answer) {
      sending = false;
      if (answer.ok) searching = true;
      else showNote('fehler', (answer.daten && answer.daten.fehler) || 'Die Musik ging nicht.');
      refresh();
    });
  }
  button.addEventListener('click', tap);
  refresh();
  return { refresh: refresh, update: update };
}

if (typeof module !== 'undefined') {
  module.exports = { kdMusicRecipeId, kdMusicButton, KD_MUSIC_CSS, KD_MUSIC_NOTE_MS };
}
