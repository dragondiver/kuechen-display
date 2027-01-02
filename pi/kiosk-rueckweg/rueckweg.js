// Rückweg aus einer App (kuechen-display#10). Der Kiosk hat keine Tabs und keinen Zurück-Knopf.
// Diese Leiste sitzt oben links über jeder https-Seite (und dem Home-Assistant-Dashboard auf http), die man von der Apps-Seite aus öffnet.
// Bei Spotify liegt sie über dem Logo; daneben ist die Kopfzeile bis zur Suche frei.
// Die Musik läuft auf dem Evoke weiter, wenn man zurückgeht, weil Spotify Connect sie dort hält.
// Der Mikro-Knopf rechts startet und beendet das Gespräch mit Elektra wie der Tipp aufs Mikrofon
// der Kiosk-Seite (#70). Befehle, die Elektra währenddessen schickt („zurück zu heute“), holt die
// Leiste jede Sekunde über den Hintergrund (hintergrund.js) beim Küchen-Dienst ab.
// Ist ein Rezept offen, hört der Küchen-Dienst auf „Weiter“ und „Zurück“ (#89); die Leiste meldet ihm
// das Rezept (meldeRezept) und zeigt einen Punkt am Mikro-Knopf, solange er mithört.
// With a recipe open there is also a music button right of the microphone (#208, music.js), and Camille at the
// top right of the page (camille.js).
(function () {
  if (window.top !== window || document.getElementById('kuechen-rueckweg')) return;
  const RUHE = 'http://localhost:8080/';
  const wirt = document.createElement('div');
  wirt.id = 'kuechen-rueckweg';
  const schatten = wirt.attachShadow({ mode: 'closed' });
  // Gleiche Strichstärke und Ecken wie die Symbole auf der Apps-Seite (pi/kiosk/index.html).
  const linie = 'fill="none" stroke="#fff" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"';
  // === Lautstärke-Schieber (#99) ===================================================================
  // Übergangslösung, bis ein Drehregler in der Gehäusefront sitzt. Alles dazu steht in diesem Block und
  // hängt an vier Stellen: dem Block selbst, ${regler.css} und ${regler.html} in der Vorlage unten,
  // regler.start() nach dem Aufbau und regler.zeige() in frage(). Rückbau: docs/kiosk-und-gesten.md.
  // Der Stand kommt aus /lage (lautstaerke, 0 bis 100) und gehört dem Küchen-Dienst. Dort wird auch
  // umgerechnet; der Schieber kennt nur die Stellung.
  const regler = (function () {
    const ruhe = { wert: 60, bereit: false, zieht: false, bis: 0 };  // bis: so lange keinem /lage-Stand glauben
    let feld = null, symbol = null, sendeZeitgeber = 0, wirt = null, melden = null;
    const lautsprecher = 'M12 26h8l12-10v32L20 38h-8z';
    const wellen = '<path d="M42 24a12 12 0 0 1 0 16M48 18a20 20 0 0 1 0 28"/>';
    const stumm = '<path d="M42 26l12 12M54 26L42 38"/>';
    function anzeigen(wert) {
      feld.value = wert;
      feld.style.setProperty('--fuellung', wert + '%');
      symbol.innerHTML = '<path d="' + lautsprecher + '"/>' + (wert === 0 ? stumm : wellen);
      wirt.dataset.stumm = wert === 0 ? 'ja' : 'nein';
    }
    function senden() {
      sendeZeitgeber = 0;
      melden('/lautstaerke', { wert: ruhe.wert }).then(function (a) {
        if (!a.ok) console.warn('Küchen-Display: Lautstärke ging nicht:', a.daten.fehler || a);
      });
    }
    return {
      css: `
      /* Schieber: gleiche Höhe wie die Knöpfe (44 px), Spur 6 px, Griff 28 px in der Orange des Mikros.
         Die Fläche zum Greifen ist die ganze Höhe des Felds, nicht nur der Griff. */
      .regler { display: flex; align-items: center; gap: 2px; padding: 0 10px 0 6px; opacity: .25; transition: opacity .3s; }
      .regler[data-bereit="ja"] { opacity: 1; }
      .regler svg { width: 26px; height: 26px; flex: none; }
      .regler[data-stumm="ja"] svg { opacity: .6; }
      .regler input { -webkit-appearance: none; appearance: none; width: 150px; height: 44px; margin: 0; background: transparent;
                      touch-action: none; cursor: pointer; -webkit-tap-highlight-color: transparent; outline: none;
                      --fuellung: 60%; }
      .regler input::-webkit-slider-runnable-track {
        height: 6px; border-radius: 3px;
        background: linear-gradient(to right, rgb(243,154,43) var(--fuellung), rgba(255,255,255,.22) var(--fuellung)); }
      .regler input::-webkit-slider-thumb {
        -webkit-appearance: none; appearance: none; width: 28px; height: 28px; margin-top: -11px; border-radius: 50%;
        background: #fff4e2; border: 0; box-shadow: 0 0 0 4px rgba(243,154,43,.35), 0 2px 8px rgba(0,0,0,.45); }
      .regler input:active::-webkit-slider-thumb { box-shadow: 0 0 0 8px rgba(243,154,43,.35), 0 2px 8px rgba(0,0,0,.45); }`,
      html: `
      <i class="trenner"></i>
      <div class="regler" data-bereit="nein" data-stumm="nein">
        <svg viewBox="0 0 64 64" ${linie}></svg>
        <input type="range" min="0" max="100" step="1" value="60" aria-label="Lautstärke">
      </div>`,
      start: function (schattenWurzel, meldeFunktion) {
        wirt = schattenWurzel.querySelector('.regler');
        feld = wirt.querySelector('input');
        symbol = wirt.querySelector('svg');
        melden = meldeFunktion;
        anzeigen(ruhe.wert);
        // Beim Ziehen alle 120 ms senden, damit man die Lautstärke schon beim Schieben hört; der letzte
        // Wert geht auf jeden Fall noch raus.
        feld.addEventListener('input', function () {
          ruhe.wert = Number(feld.value);
          ruhe.zieht = true;
          ruhe.bis = Date.now() + 1500;
          anzeigen(ruhe.wert);
          if (!sendeZeitgeber) sendeZeitgeber = setTimeout(senden, 120);
        });
        feld.addEventListener('change', function () { ruhe.zieht = false; });
      },
      // Stand aus /lage. Solange man zieht und kurz danach gilt der eigene Wert, sonst sprang der Griff
      // mit einer Antwort zurück, die vor der letzten Änderung abgeschickt wurde.
      zeige: function (wert) {
        if (!feld || typeof wert !== 'number') return;
        wirt.dataset.bereit = 'ja';
        if (ruhe.zieht || sendeZeitgeber || Date.now() < ruhe.bis) return;
        if (wert !== ruhe.wert || !ruhe.bereit) { ruhe.wert = wert; anzeigen(wert); }
        ruhe.bereit = true;
      },
    };
  })();
  // === Ende Lautstärke-Schieber ====================================================================

  schatten.innerHTML = `
    <style>
      :host { all: initial; position: fixed; top: 8px; left: 8px; z-index: 2147483647; }
      .leiste { display: flex; gap: 4px; padding: 0 4px; height: 48px; align-items: center; border-radius: 24px;
                background: rgba(36,40,48,.78); backdrop-filter: blur(20px) saturate(1.3);
                border: 1px solid rgba(255,255,255,.16); box-shadow: 0 4px 18px rgba(0,0,0,.35); }
      a, button { all: unset; width: 44px; height: 44px; border-radius: 22px; display: grid; place-items: center;
          -webkit-tap-highlight-color: transparent; transition: background .15s; }
      a:active, button:active { background: rgba(255,255,255,.18); }
      button { transition: background .2s, opacity .3s; }
      .mic { cursor: pointer; }
      /* Mikro-Knopf (#149): Ohne Gespräch neutral grau wie die anderen Knöpfe. Im Gespräch voll orange
         gefüllt, das Symbol dunkel, und die ganze Leiste bekommt einen orangen Rand. */
      .mic { background: rgba(255,255,255,.1); }
      .leiste:not([data-zustand="aus"]) { border-color: #f39a2b; }
      .leiste:not([data-zustand="aus"]) .mic { background: #f39a2b; }
      .leiste:not([data-zustand="aus"]) .mic svg { stroke: #1b1408; }
      .leiste[data-zustand="nachdenken"] .mic { animation: atmen 1.4s ease-in-out infinite; }
      .leiste[data-verbunden="nein"] .mic { opacity: .25; }
      /* Weckwort (#89): ein stiller Punkt am Mikro-Knopf, solange der Dienst auf „Weiter“ und „Zurück“ hört.
         Er steht still. Nur ein erkanntes Wort lässt ihn kurz wachsen. */
      .mic { position: relative; }
      .mic::after { content: ''; position: absolute; right: 6px; bottom: 6px; width: 7px; height: 7px; border-radius: 50%;
                      background: #8fd6c4; opacity: 0; transform: scale(.4); transition: opacity .3s, transform .25s; }
      .leiste[data-weckwort="ja"] .mic::after { opacity: .85; transform: scale(1); }
      .leiste:not([data-zustand="aus"]) .mic::after { box-shadow: 0 0 0 1.5px #1b1408; }
      .leiste[data-weckwort="ja"].gehoert .mic::after { transform: scale(1.9); opacity: 1; }
      @keyframes atmen { 50% { background: rgba(243,154,43,.35); } }
      svg { width: 26px; height: 26px; }
      .trenner { width: 1px; height: 22px; background: rgba(255,255,255,.18); }
      ${regler.css}
      ${KD_MUSIC_CSS}
    </style>
    <div class="leiste" data-zustand="aus" data-verbunden="nein" data-musik="nein">
      <a href="${RUHE}?seite=apps" aria-label="Apps">
        <svg viewBox="0 0 64 64" ${linie}><rect x="12" y="12" width="16" height="16" rx="4"/><rect x="36" y="12" width="16" height="16" rx="4"/><rect x="12" y="36" width="16" height="16" rx="4"/><rect x="36" y="36" width="16" height="16" rx="4"/></svg>
      </a>
      <i class="trenner"></i>
      <a href="${RUHE}" aria-label="Heute">
        <svg viewBox="0 0 64 64" ${linie}><circle cx="32" cy="32" r="20"/><path d="M32 20v12l8 6"/></svg>
      </a>
      <i class="trenner"></i>
      <button class="mic" aria-label="Mit Elektra sprechen">
        <svg viewBox="0 0 64 64" ${linie}><rect x="24" y="10" width="16" height="28" rx="8"/><path d="M16 32a16 16 0 0 0 32 0M32 48v8M24 56h16"/></svg>
      </button>
      <i class="trenner music-divider"></i>
      <button class="music" aria-label="Musik zum Rezept">
        <svg viewBox="0 0 64 64" ${linie}><path d="M25 46V16l26-6v30"/><circle cx="18" cy="46" r="7"/><circle cx="44" cy="40" r="7"/></svg>
      </button>
      ${regler.html}
    </div>
    <div class="music-note" role="status" hidden></div>`;
  document.documentElement.append(wirt);

  const leiste = schatten.querySelector('.leiste');
  let diktatLage = function () {};  // wird unten vom Diktat gesetzt
  let letztesWort = null, gehoertZeitgeber = 0;  // Weckwort-Rückmeldung, siehe frage()
  const SEITEN = ['heute', 'morgen', 'apps'];
  const APPS = {
    spotify: 'https://open.spotify.com/',
    rezepte: 'https://mise-en-place.fhuber.com/de/kd/recipes',
    youtube: 'https://www.youtube.com/',
    haus: 'http://raspi-agent.local:8123/haus-uebersicht/haus',
  };  // wie data-app in pi/kiosk/index.html
  // Koch-Ansicht von mise-en-place (kuechen-display#75): /<locale>/kd/recipes/<id>, z. B. /de/kd/recipes/42.
  // Sie hört auf keydown an window (ArrowRight = nächster Schritt, ArrowLeft = vorheriger).
  const KOCH_ANSICHT = { host: 'mise-en-place.fhuber.com', pfad: /^\/[a-z]{2}(?:-[A-Za-z]+)?\/kd\/recipes\/[^/]+\/?$/ };
  const SCHRITT_TASTE = { vor: 'ArrowRight', zurueck: 'ArrowLeft' };  // Werte laut rundfunk-Werkzeug rezeptschritt
  // Rezeptauswahl (mise-en-place#223): /<locale>/kd/recipes ohne id. Sie blättert ihre Liste mit ArrowDown/ArrowUp um eine Bildschirmhöhe.
  const AUSWAHL_PFAD = /^\/[a-z]{2}(?:-[A-Za-z]+)?\/kd\/recipes\/?$/;
  const AUSWAHL_TASTE = { vor: 'ArrowDown', zurueck: 'ArrowUp' };
  // Übersicht eines Rezepts: /<locale>/kd/recipes/<id>/overview. „vor“ startet das Kochen (ArrowRight), „zurück“ gibt es dort nicht.
  const UEBERSICHT_PFAD = /^\/[a-z]{2}(?:-[A-Za-z]+)?\/kd\/recipes\/[^/]+\/overview\/?$/;
  const UEBERSICHT_TASTE = { vor: 'ArrowRight' };
  // Elektra öffnet ein Rezept oder sucht (#141). Die Bridge prüft die Werte schon (rundfunk: server.py),
  // die Leiste prüft sie noch einmal, weil sie eine Adresse daraus baut.
  const REZEPT_ID = /^[A-Za-z0-9_-]{1,64}$/;
  const SUCHE_MAX = 80;
  const SUCHE_HASH = '#kd-suche=';  // trägt den Suchbegriff über die Navigation zur Rezeptauswahl
  function uebersichtAdresse(id) {
    return 'https://mise-en-place.fhuber.com/de/kd/recipes/' + encodeURIComponent(id) + '/overview';
  }
  function schrittTasten() {
    if (location.host !== KOCH_ANSICHT.host) return null;
    if (KOCH_ANSICHT.pfad.test(location.pathname)) return SCHRITT_TASTE;
    if (AUSWAHL_PFAD.test(location.pathname)) return AUSWAHL_TASTE;
    if (UEBERSICHT_PFAD.test(location.pathname)) return UEBERSICHT_TASTE;
    return null;
  }
  function melde(pfad, daten) {
    return new Promise(function (fertig) {
      function nichts(grund) { return { ok: false, daten: { fehler: grund } }; }
      try {
        chrome.runtime.sendMessage({ art: 'melde', pfad: pfad, daten: daten }, function (a) {
          if (chrome.runtime.lastError) fertig(nichts('Erweiterung: ' + chrome.runtime.lastError.message));
          else fertig(a || nichts('Keine Antwort vom Hintergrund'));
        });
      } catch (e) { fertig(nichts('Erweiterung: ' + e.message)); }  // z. B. nach Neuladen der Erweiterung
    });
  }
  function quittiere(id, fehler, danach, stand) {
    const daten = fehler ? { id: id, ok: false, fehler: fehler } : { id: id, ok: true };
    if (!fehler && stand) daten.stand = stand;
    melde('/quittung', daten).then(danach || function () {});
  }
  // rezeptschritt (#142): quittiert wird erst, wenn die Seite den neuen Stand zeigt (data-kd-stand, siehe
  // stand.js), höchstens STAND_WARTEN_MS. Der Befehl steht solange in sessionStorage, weil die Übersicht beim
  // Start des Kochens die Seite neu laden kann; das neue Inhaltsskript quittiert dann (standWeiter()).
  // Die Bridge wartet länger (rundfunk), die 3 s hier bleiben darunter.
  const STAND_WARTEN_MS = 3000;
  const STAND_TAKT_MS = 100;
  const STAND_SPEICHER = 'kd-rezeptschritt';
  let standWartet = null;  // { id, vorher, bis, zeitgeber } im laufenden Inhaltsskript
  function standLesen() { return kdStandLesen(document); }
  function standAbschluss(id) {
    // Nur wer den Eintrag noch hält, quittiert: so quittiert ein Befehl nie doppelt.
    let eintrag = null;
    try { eintrag = JSON.parse(sessionStorage.getItem(STAND_SPEICHER) || 'null'); } catch (e) { /* kein Speicher */ }
    if (!eintrag || eintrag.id !== id) return;
    try { sessionStorage.removeItem(STAND_SPEICHER); } catch (e) { /* weiter */ }
    if (standWartet && standWartet.id === id) { clearInterval(standWartet.zeitgeber); standWartet = null; }
    const stand = kdStandSatz(standLesen());
    quittiere(id, null, null, stand);
  }
  function standWarten(id, vorher, bis) {
    if (standWartet) standAbschluss(standWartet.id);  // ein neuer Befehl beendet den alten mit dem Stand, den es gibt
    try { sessionStorage.setItem(STAND_SPEICHER, JSON.stringify({ id: id, vorher: vorher, bis: bis })); } catch (e) { /* ohne Speicher gilt nur die Wartezeit hier */ }
    const eintrag = { id: id, vorher: vorher, bis: bis, zeitgeber: 0 };
    standWartet = eintrag;
    eintrag.zeitgeber = setInterval(function () {
      const jetzt = standLesen();
      if ((jetzt && kdStandSchluessel(jetzt) !== vorher) || Date.now() >= bis) {
        // Der Speicher kann fehlen (Privatmodus o. ä.): dann direkt quittieren.
        let da = false;
        try { da = !!sessionStorage.getItem(STAND_SPEICHER); } catch (e) { /* nein */ }
        if (da) standAbschluss(id);
        else { clearInterval(eintrag.zeitgeber); standWartet = null; quittiere(id, null, null, kdStandSatz(jetzt)); }
      }
    }, STAND_TAKT_MS);
  }
  // Nach einem Seitenwechsel: Hat das vorige Inhaltsskript einen Befehl offen gelassen, hier zu Ende bringen.
  function standWeiter() {
    let eintrag = null;
    try { eintrag = JSON.parse(sessionStorage.getItem(STAND_SPEICHER) || 'null'); } catch (e) { return; }
    if (!eintrag || typeof eintrag.bis !== 'number') return;
    // Liegen geblieben (Seite beim Warten geschlossen): Die Frist ist um, die Bridge hat längst aufgegeben.
    if (eintrag.bis <= Date.now()) { try { sessionStorage.removeItem(STAND_SPEICHER); } catch (e) { /* weiter */ } return; }
    const bis = Math.min(eintrag.bis, Date.now() + STAND_WARTEN_MS);
    standWarten(eintrag.id, eintrag.vorher, bis);
  }
  function ausfuehren(b) {
    const arg = b.argumente || {};
    if (b.name === 'seite_zeigen' && arg.reiter !== undefined && arg.seite !== 'anzeige') {
      quittiere(b.id, 'Reiter gibt es nur in der Anzeige.');
    } else if (b.name === 'seite_zeigen' && arg.seite === 'anzeige') {
      const z = kdAnzeigeZiel(arg.reiter);
      if (z.fehler) quittiere(b.id, z.fehler);
      else quittiere(b.id, null, function () { location.href = z.adresse || RUHE + '?seite=anzeige'; });
    } else if (b.name === 'seite_zeigen' && SEITEN.includes(arg.seite)) {
      quittiere(b.id, null, function () { location.href = RUHE + (arg.seite === 'heute' ? '' : '?seite=' + arg.seite); });
    } else if (b.name === 'app_oeffnen' && typeof arg.name === 'string' && Object.hasOwn(APPS, arg.name)) {
      const ziel = APPS[arg.name];
      quittiere(b.id, null, function () {
        const u = new URL(ziel);
        if (u.host !== location.host) location.href = ziel;
        // Nur für Rezepte: Ist schon eine Seite von mise-en-place offen (Koch-Ansicht, Übersicht), führt
        // „öffne Rezepte“ zur Auswahl. Bei Spotify bleibt es dabei, nichts zu tun (sonst ginge eine
        // offene Suche verloren).
        else if (arg.name === 'rezepte' && location.pathname.replace(/\/$/, '') !== u.pathname.replace(/\/$/, '')) location.href = ziel;
      });
    } else if (b.name === 'rezept_oeffnen') {
      if (typeof arg.recipe_id !== 'string' || !REZEPT_ID.test(arg.recipe_id)) quittiere(b.id, 'Das ist keine gültige Rezept-ID.');
      else quittiere(b.id, null, function () { location.href = uebersichtAdresse(arg.recipe_id); });
    } else if (b.name === 'rezepte_suchen') {
      const begriff = typeof arg.begriff === 'string' ? arg.begriff.trim() : '';
      if (!begriff || begriff.length > SUCHE_MAX) quittiere(b.id, 'Der Suchbegriff fehlt oder ist zu lang.');
      else if (location.host === KOCH_ANSICHT.host && AUSWAHL_PFAD.test(location.pathname)) {
        // Schon in der Rezeptauswahl: Begriff direkt einsetzen und das Ergebnis melden.
        const ziel = suchfeld();
        if (!ziel) quittiere(b.id, 'Das Suchfeld ist auf der Seite nicht da.');
        else { setzeWert(ziel, begriff); quittiere(b.id, null); }
      } else {
        // Sonst zur Auswahl navigieren, ohne zu quittieren (#144): Die Quittung kommt von der neuen Seite,
        // sobald das Feld gefüllt ist. suchfeldFuellen() liest dafür Befehls-ID und Begriff aus dem Hash.
        location.href = APPS.rezepte + SUCHE_HASH + (typeof b.id === 'number' ? b.id + '&' : '') + encodeURIComponent(begriff);
      }
    } else if (b.name === 'rezeptschritt' && schrittTasten()) {
      const stand = standLesen();
      const sprung = arg.nummer !== undefined || arg.anzahl !== undefined || arg.reiter !== undefined;
      if (sprung) {
        // Sprung zu Schritt n, um k Schritte (#142) oder zu einem Reiter (ki-telefon#71): Grenzen aus dem Stand der Seite prüfen, dann per postMessage.
        const s = kdSprung(stand, arg, !!document.querySelector('[data-kd-stand]'));
        if (s.fehler) quittiere(b.id, s.fehler);
        else if (kdSchonDa(stand, s)) quittiere(b.id, null, null, kdStandSatz(stand));  // schon da
        else {
          standWarten(b.id, kdStandSchluessel(stand), Date.now() + STAND_WARTEN_MS);
          window.postMessage(Object.assign({ quelle: 'kd-rueckweg' }, s.nachricht), location.origin);
        }
      } else {
        const tasten = schrittTasten();
        const taste = Object.hasOwn(tasten, arg.richtung) ? tasten[arg.richtung] : undefined;
        if (!taste) quittiere(b.id, Object.hasOwn(SCHRITT_TASTE, arg.richtung) ? 'Hier geht es nur vor.' : 'Unbekannte Richtung: ' + arg.richtung);
        else if (AUSWAHL_PFAD.test(location.pathname)) {
          // Rezeptauswahl: kein Stand, wie bisher zuerst quittieren.
          quittiere(b.id, null, function () { window.dispatchEvent(new KeyboardEvent('keydown', { key: taste, bubbles: true })); });
        } else if (kdTasteOhneWirkung(stand, arg.richtung)) {
          quittiere(b.id, null, null, kdStandSatz(stand));  // letzter Schritt: nichts zu warten
        } else {
          standWarten(b.id, kdStandSchluessel(stand), Date.now() + STAND_WARTEN_MS);
          window.dispatchEvent(new KeyboardEvent('keydown', { key: taste, bubbles: true }));
        }
      }
    } else if (b.name === 'blaettern') {
      // Seiten blättern gilt nur auf der Kiosk-Seite; im Rezept ist rezeptschritt zuständig (rundfunk#238).
      quittiere(b.id, schrittTasten() ? 'Rezept offen' : 'App offen');
    } else {
      quittiere(b.id, b.name === 'rezeptschritt' ? 'Es ist kein Rezept offen.' : 'Das geht in dieser App nicht: ' + b.name);
    }
  }
  function frage() {
    if (document.hidden) return;
    try {
      chrome.runtime.sendMessage({ art: 'lage' }, function (lage) {
        if (chrome.runtime.lastError || !lage) { leiste.dataset.verbunden = 'nein'; leiste.dataset.weckwort = 'nein'; music.refresh(); return; }
        leiste.dataset.zustand = lage.zustand;
        leiste.dataset.verbunden = lage.verbunden ? 'ja' : 'nein';
        leiste.dataset.weckwort = lage.weckwort ? 'ja' : 'nein';
        // lage.wort zählt die erkannten Wörter; ein neuer Stand lässt den Punkt kurz wachsen.
        if (typeof lage.wort === 'number') {
          if (letztesWort !== null && lage.wort !== letztesWort) {
            leiste.classList.add('gehoert');
            clearTimeout(gehoertZeitgeber);
            gehoertZeitgeber = setTimeout(function () { leiste.classList.remove('gehoert'); }, 700);
          }
          letztesWort = lage.wort;
        }
        regler.zeige(lage.lautstaerke);
        music.update(lage.musik);
        camille.update(lage.camille, lage.zustand);
        timerWeitergeben(lage.timer);
        if (lage.befehl) ausfuehren(lage.befehl);
        diktatLage(!!lage.diktat);
      });
    } catch (e) { leiste.dataset.verbunden = 'nein'; leiste.dataset.weckwort = 'nein'; music.refresh(); }
  }
  schatten.querySelector('.mic').addEventListener('click', function () { melde('/tipp').then(frage); });
  function pageFont() {  // the recipe page's own typeface
    const page = document.querySelector('[data-kd-root] > div');
    return page ? getComputedStyle(page).fontFamily : '';
  }
  const music = kdMusicButton({
    bar: leiste,
    button: schatten.querySelector('.music'),
    note: schatten.querySelector('.music-note'),
    recipeId: function () { return kdMusicRecipeId(location); },
    send: function (id) { return melde('/musik', { id: id }); },
    font: pageFont,
  });
  setInterval(music.refresh, 250);
  const camilleHost = document.createElement('div');
  camilleHost.id = 'kuechen-camille';
  const camilleRoot = camilleHost.attachShadow({ mode: 'closed' });
  camilleRoot.innerHTML = '<style>' + KD_CAMILLE_CSS + '</style>' + KD_CAMILLE_HTML(function (name) { return chrome.runtime.getURL(name); });
  document.documentElement.append(camilleHost);
  const camille = kdCamille({
    root: camilleRoot,
    loc: location,
    page: function () {
      const s = standLesen();
      return { reiter: !!s && s.reiterliste.length > 0, eng: !!document.querySelector('[data-testid="kd-fertig"]') };
    },
    send: function (action) { return melde('/camille', { aktion: action }).then(function (answer) { frage(); return answer; }); },
    leave: function () { location.href = KD_CAMILLE_PAGE; },
    font: pageFont,
  });
  setInterval(camille.refresh, 250);
  document.addEventListener('click', function (e) {
    if (e.isTrusted && e.target.closest && e.target.closest('[data-testid="kd-fertig"]')) camille.cooked();
  }, true);
  regler.start(schatten, melde);
  frage();
  setInterval(frage, 1000);


  // --- Timer in der Koch-Ansicht (kuechen-display#49) --------------------------------------------------------
  // Nur auf Seiten von mise-en-place. Die Seite stellt einen Timer, indem sie per window.postMessage
  // { quelle: 'kd-seite', art: 'timer_stellen', id, name?, sekunden } an sich selbst schickt; die Leiste prüft den
  // Auftrag (stand.js, kdTimerAuftrag) und reicht ihn über den Hintergrund an POST /timer des Küchen-Dienstes weiter.
  // Zurück an die Seite gehen Nachrichten mit quelle 'kd-rueckweg':
  //   { art: 'bereit', timer: true }                    die Erweiterung ist da (beim Laden und auf { art: 'hallo' } der Seite)
  //   { art: 'timer', timer: [{id, name, rest_s, dauer_s, klingelt, text}] }   der Stand aus /lage, bei jeder Änderung
  //   { art: 'timer_antwort', id, ok, fehler? }         Ergebnis eines Auftrags
  // Die Seite zeigt ihren Knopf „18 min starten“ erst nach 'bereit'; auf dem Mac im Browser kommt es nie.
  let timerGemeldet = null;
  function anSeite(nachricht) {
    window.postMessage(Object.assign({ quelle: 'kd-rueckweg' }, nachricht), location.origin);
  }
  function timerWeitergeben(liste) {
    if (location.host !== KOCH_ANSICHT.host || !Array.isArray(liste)) return;
    // Der Stand ändert sich einmal pro Minute (Text), in der letzten Minute jede Sekunde: nur dann melden.
    const schluessel = JSON.stringify(liste.map(function (t) { return [t.id, t.text, t.klingelt]; }));
    if (schluessel === timerGemeldet) return;
    timerGemeldet = schluessel;
    anSeite({ art: 'timer', timer: liste });
  }
  if (location.host === KOCH_ANSICHT.host) {
    addEventListener('message', function (e) {
      // Nur die eigene Seite (kein Frame, keine fremde Herkunft) und nur echte Seitennachrichten.
      if (e.source !== window || e.origin !== location.origin || !e.data) return;
      if (e.data.quelle === 'kd-seite' && e.data.art === 'hallo') { anSeite({ art: 'bereit', timer: true }); timerGemeldet = null; return; }
      const auftrag = kdTimerAuftrag(e.data);
      if (!auftrag) return;
      const id = e.data.id;
      if (auftrag.fehler) return anSeite({ art: 'timer_antwort', id: id, ok: false, fehler: auftrag.fehler });
      melde('/timer', auftrag.daten).then(function (a) {
        anSeite({ art: 'timer_antwort', id: id, ok: !!a.ok, fehler: a.ok ? undefined : (a.daten && a.daten.fehler) || 'Der Timer ging nicht.' });
      });
    });
    anSeite({ art: 'bereit', timer: true });
  }

  // --- Ist ein Rezept offen? (#89) -------------------------------------------------------------
  // Der Küchen-Dienst hört nur dann auf „Weiter“ und „Zurück“, wenn hier ein Rezept offen ist, also
  // genau auf den Seiten, für die schrittTasten() Tasten kennt. Gemeldet wird alle 2 s, solange eins
  // offen ist, und einmal danach. Anders als frage() läuft das auch bei document.hidden: Bei dunklem
  // Display ist nicht gemessen, ob die Seite als verborgen gilt; der Dienst hält ein beim Einschlafen
  // offenes Rezept dann selbst fest (pi/dienst/weckwort.py, Rezept).
  let rezeptGemeldet = false, rezeptWarnung = false;
  function meldeRezept() {
    const offen = !!schrittTasten();
    if (!offen && !rezeptGemeldet) return;
    rezeptGemeldet = offen;
    // Dazu, was offen ist (rundfunk#246): id und Portionen aus der Adresse, Stand von der Seite.
    // Elektra fragt das mit offenes_rezept ab. Fehlt etwas, fehlt nur das Feld.
    const daten = { offen: offen };
    const info = offen ? kdRezeptInfo(location.pathname, location.search) : null;
    if (info) {
      daten.id = info.id;
      if (info.portionen) daten.portionen = info.portionen;
      const satz = kdStandSatz(standLesen());
      if (satz) daten.stand = satz;
    }
    melde('/rezept', daten).then(function (a) {
      if (!a.ok && !rezeptWarnung) {
        rezeptWarnung = true;
        console.warn('Küchen-Display: Rezept-Meldung fürs Weckwort ging nicht:', a.daten.fehler || a);
      }
    });
  }
  setInterval(meldeRezept, 2000);
  meldeRezept();
  addEventListener('pagehide', function () { if (rezeptGemeldet) melde('/rezept', { offen: false }); });

  // --- Läuft ein Video? (#48) -----------------------------------------------------------------
  // Das Display geht nach Ruhe aus, außer ein Video läuft. Die Leiste meldet dem Küchen-Dienst alle
  // 5 s, was die <video>-Elemente der Seite tun; ob es ein „laufendes Video“ ist, entscheidet der
  // Dienst (pi/dienst/wach.py). Gemeldet wird nur, solange eins spielt, und einmal danach, damit der
  // Dienst nicht bis zur Frist wartet. Videos in eingebetteten Frames und in Shadow-DOM sieht das nicht.
  let videoGemeldet = false, videoWarnung = false;
  function videoFakten() {
    const fenster = innerWidth * innerHeight;
    return Array.from(document.querySelectorAll('video')).map(function (v) {
      const r = v.getBoundingClientRect();
      const breite = Math.max(0, Math.min(r.right, innerWidth) - Math.max(r.left, 0));
      const hoehe = Math.max(0, Math.min(r.bottom, innerHeight) - Math.max(r.top, 0));
      return {
        spielt: !v.paused && !v.ended && v.readyState >= 3,
        bild: v.videoWidth > 0 && v.videoHeight > 0,
        schleife: v.loop,
        flaeche: fenster > 0 ? (breite * hoehe) / fenster : 0,
      };
    });
  }
  function meldeVideo() {
    const fakten = videoFakten();
    const spielt = fakten.some(function (f) { return f.spielt; });
    if (!spielt && !videoGemeldet) return;
    videoGemeldet = spielt;
    melde('/video', { videos: fakten }).then(function (a) {
      if (!a.ok && !videoWarnung) {
        videoWarnung = true;
        console.warn('Küchen-Display: Video-Meldung ans Schlafen ging nicht:', a.daten.fehler || a);
      }
    });
  }
  setInterval(meldeVideo, 5000);

  // --- Diktat ins Suchfeld (#70), ohne Elektra ------------------------------------------------
  // Hat ein Textfeld den Fokus (Spotify: „Was möchtest du wiedergeben?“), erscheint darunter ein
  // Knopf „Sprechen“. Der Küchen-Dienst nimmt auf und schickt den Ton an die OpenAI-Transkription;
  // der Text ersetzt den Inhalt des Feldes.
  const diktatWirt = document.createElement('div');
  diktatWirt.id = 'kuechen-diktat';
  const ds = diktatWirt.attachShadow({ mode: 'closed' });
  ds.innerHTML = `
    <style>
      :host { all: initial; position: fixed; z-index: 2147483647; display: none; }
      :host(.an) { display: block; }
      button { all: unset; box-sizing: border-box; min-height: 48px; max-width: 520px; white-space: normal !important; padding: 0 20px 0 14px; display: flex; gap: 10px;
               align-items: center; border-radius: 24px; cursor: pointer; -webkit-tap-highlight-color: transparent;
               font: 700 17px/1 SpotifyMixUI, CircularSp, sans-serif; color: #fff; white-space: nowrap;
               background: rgba(36,40,48,.9); backdrop-filter: blur(20px) saturate(1.3);
               border: 1px solid rgba(255,255,255,.16); box-shadow: 0 6px 22px rgba(0,0,0,.45);
               transition: background .2s, color .2s; }
      svg { width: 24px; height: 24px; flex: none; }
      button[data-stand="hoert"] { background: rgb(243,154,43); color: #1d1206; animation: hoeren 1.2s ease-in-out infinite; }
      button[data-stand="denkt"] { color: rgba(255,255,255,.7); }
      button[data-stand="fehler"] { background: rgba(120,30,30,.92); }
      @keyframes hoeren { 50% { box-shadow: 0 0 0 8px rgba(243,154,43,.25), 0 6px 22px rgba(0,0,0,.45); } }
    </style>
    <button data-stand="bereit" aria-label="Suchbegriff sprechen">
      <svg viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"><rect x="24" y="10" width="16" height="28" rx="8"/><path d="M16 32a16 16 0 0 0 32 0M32 48v8M24 56h16"/></svg>
      <span>Sprechen</span>
    </button>`;
  document.documentElement.append(diktatWirt);
  const knopf = ds.querySelector('button'), schrift = ds.querySelector('span');
  const BEREIT = 'Sprechen';
  let feld = null, stand = 'bereit';

  function textfeld(el) {
    return !!el && ((el.tagName === 'INPUT' && ['text', 'search', ''].includes(el.type)) || el.tagName === 'TEXTAREA');
  }
  // Der eigene Mikrofon-Knopf der Seite für das fokussierte Feld (data-kd-diktat, nur auf mise-en-place).
  function seitenKnopf() {
    if (location.host !== KOCH_ANSICHT.host || !feld || !feld.id) return null;
    return document.querySelector('[data-kd-diktat="' + CSS.escape(feld.id) + '"]');
  }
  function platzieren() {
    if (!feld) return;
    const sk = seitenKnopf();
    if (sk) {
      // In die Suchzeile, links neben den Knopf der Seite und senkrecht mittig zu ihm: kein Treffer wird verdeckt.
      const k = sk.getBoundingClientRect();
      diktatWirt.style.top = (k.top + k.height / 2) + 'px';
      diktatWirt.style.right = (innerWidth - k.left + 12) + 'px';
      diktatWirt.style.transform = 'translateY(-50%)';
      return;
    }
    const r = feld.getBoundingClientRect();
    diktatWirt.style.top = (r.bottom + 10) + 'px';
    diktatWirt.style.right = Math.max(8, innerWidth - r.right) + 'px';
    diktatWirt.style.transform = '';
  }
  // Hat die Seite einen eigenen Knopf, zeigt die Erweiterung ihren nur als Anzeige (Moment, Hört zu,
  // Erkenne, Fehler), im Stand „bereit“ nicht. Sonst (Spotify) bleibt das Einblenden bei focusin/focusout.
  function aktualisieren() {
    if (!seitenKnopf()) return;
    diktatWirt.classList.toggle('an', stand !== 'bereit');
    platzieren();
  }
  function setze(s, text) { stand = s; knopf.dataset.stand = s; schrift.textContent = text; aktualisieren(); }
  document.addEventListener('focusin', function (e) {
    const el = e.composedPath()[0];
    if (!textfeld(el)) return;
    feld = el;
    platzieren();
    diktatWirt.classList.add('an');
    aktualisieren();
  }, true);
  document.addEventListener('focusout', function () {
    setTimeout(function () {
      if (stand === 'bereit' && !textfeld(document.activeElement)) diktatWirt.classList.remove('an');
      aktualisieren();
    }, 200);
  }, true);
  addEventListener('resize', platzieren);
  addEventListener('scroll', platzieren, true);
  // Der Fokus soll im Feld bleiben, sonst klappt Spotify die Suche zu. Touch kommt als Maus an.
  knopf.addEventListener('mousedown', function (e) { e.preventDefault(); });
  knopf.addEventListener('pointerdown', function (e) { e.preventDefault(); });
  knopf.addEventListener('click', function () {
    if (stand === 'bereit') starten();
    else if (stand === 'hoert') stoppen();
  });
  // Seiten mit eigenem Mikrofon-Knopf markieren ihn mit data-kd-diktat="<id des Textfelds>". Ein Tipp
  // darauf (ohne das Feld zu fokussieren) startet das Diktat sofort, ohne dass man den eingeblendeten Knopf „Sprechen“ drücken muss;
  // der zweite Tipp beendet es. Gilt nur auf der eigenen Seite (mise-en-place, KOCH_ANSICHT.host) und
  // nur für echte Tipps: Sonst könnte jede Seite per el.click() das Mikrofon starten und mitlesen.
  function diktatKnopfDerSeite(e) {
    if (!e.isTrusted || location.host !== KOCH_ANSICHT.host) return null;
    return e.composedPath().find(function (el) {
      return el.nodeType === 1 && el.hasAttribute('data-kd-diktat');
    });
  }
  // Der Tipp soll keinen Fokus verschieben (weder weg vom Feld noch auf den Knopf).
  document.addEventListener('mousedown', function (e) { if (diktatKnopfDerSeite(e)) e.preventDefault(); }, true);
  document.addEventListener('click', function (e) {
    const el = diktatKnopfDerSeite(e);
    if (!el) return;
    try {
      const ziel = document.getElementById(el.getAttribute('data-kd-diktat'));
      if (!textfeld(ziel)) return;  // dann fokussiert die Seite selbst
      // Nicht fokussieren: Der Fokus holt die Bildschirmtastatur hoch (Display, 17.11.2026: Fensterhöhe 484
      // statt 800). Anzeige und Einsetzen brauchen ihn nicht. Auch der Klick der Seite selbst (mise-en-place
      // fokussiert dort das Feld) darf nicht ankommen, sonst steht die Tastatur doch; das gilt auch in den
      // Ständen „denkt“ und „fehler“, in denen ein Tipp sonst nichts tut.
      e.stopPropagation();
      if (stand !== 'bereit' && stand !== 'hoert') return;
      feld = ziel;
      aktualisieren();
      if (stand === 'bereit') starten(el.getAttribute('data-kd-diktat-satz') === 'ganz');
      else stoppen();
    } catch (err) { console.warn('Küchen-Display: Diktat-Knopf der Seite:', err); }
  }, true);
  function fehler(text) {
    setze('fehler', text);
    setTimeout(function () { setze('bereit', BEREIT); }, 8000);
  }
  // ganzerSatz: Der Knopf trägt data-kd-diktat-satz="ganz"; der Dienst kürzt dann nicht auf einen Suchbegriff.
  function starten(ganzerSatz) {
    setze('denkt', 'Moment …');
    melde('/diktat/start').then(function (a) {
      if (!a.ok) return fehler(a.daten.fehler || 'Diktat geht gerade nicht.');
      setze('hoert', 'Hört zu …');
      // Der Dienst beendet die Aufnahme selbst nach einer Pause (oder auf Tipp) und antwortet
      // dann erst mit dem Text.
      hoertSeit = Date.now();
      melde('/diktat/ergebnis', ganzerSatz ? { id: a.daten.id, satz: 'ganz' } : { id: a.daten.id }).then(function (e) {
        if (!e.ok) return fehler(e.daten.fehler || 'Die Spracherkennung ging nicht.');
        einsetzen(e.daten.text || '');
        setze('bereit', BEREIT);
      });
    });
  }
  function stoppen() {
    setze('denkt', 'Erkenne …');
    melde('/diktat/stopp');
  }
  // Aus /lage: Hat der Dienst die Aufnahme beendet, läuft die Erkennung.
  // Eine /lage-Antwort, die vor dem Start abgeschickt wurde, sagt noch „läuft nicht“: erst nach
  // anderthalb Sekunden glauben.
  let hoertSeit = 0;
  diktatLage = function (laeuft) {
    if (stand === 'hoert' && !laeuft && Date.now() - hoertSeit > 1500) setze('denkt', 'Erkenne …');
  };
  function einsetzen(text) {
    text = text.trim().replace(/[.!?]+$/, '');
    if (!text) return;
    if (!feld || !feld.isConnected) {
      // Spotify hat die Suche inzwischen zugemacht: über die Such-Adresse statt ins Leere.
      if (location.host === 'open.spotify.com') location.href = 'https://open.spotify.com/search/' + encodeURIComponent(text);
      return;
    }
    // Auf dem Weg über den Seitenknopf nicht fokussieren (Bildschirmtastatur); sonst (Spotify) wie bisher.
    if (!seitenKnopf()) feld.focus();
    setzeWert(feld, text);
  }
  // Über den Setter des Prototyps, damit React (Spotify) die Änderung als Eingabe bemerkt. Das Diktat
  // und rezepte_suchen (#141) setzen Text auf diesem Weg.
  function setzeWert(ziel, text) {
    const proto = ziel.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, 'value').set.call(ziel, text);
    ziel.dispatchEvent(new Event('input', { bubbles: true }));
  }
  // Das Suchfeld der Rezeptauswahl: das Feld, auf das der Diktat-Knopf der Seite zeigt (data-kd-diktat).
  function suchfeld() {
    const knopf = document.querySelector('[data-kd-diktat]');
    const ziel = knopf && document.getElementById(knopf.getAttribute('data-kd-diktat'));
    return textfeld(ziel) ? ziel : null;
  }
  // rezepte_suchen von einer anderen Seite aus: Das Inhaltsskript startet nach der Navigation neu und
  // findet im Hash „#kd-suche=<Befehls-ID>&<Begriff>“ (ID und Begriff URL-kodiert; ohne ID nur der Begriff).
  // Den Hash liest nur die Erweiterung; die Seite ignoriert ihn. Er wird sofort entfernt, damit ein
  // Neuladen weder noch einmal sucht noch noch einmal quittiert. Die Quittung kommt erst jetzt (#144):
  // mit Erfolg nach dem Füllen, mit Fehler, wenn das Feld nicht kommt. Die Seite baut ihr Feld womöglich
  // erst nach document_end auf: bis zu 6 s alle 200 ms nachsehen. Die Bridge wartet 8 s (rundfunk:
  // REZEPTE_SUCHEN_FRIST_S); die Wartezeit hier muss darunter bleiben, sonst kommt der Fehler zu spät.
  const SUCHFELD_WARTEN_MS = 6000;
  const SUCHFELD_TAKT_MS = 200;
  function suchHashLesen(hash) {
    let rest = hash.slice(SUCHE_HASH.length);
    let id = null;
    const m = /^(\d{1,12})&(.*)$/s.exec(rest);
    if (m) { id = Number(m[1]); rest = m[2]; }
    let begriff = '';
    try { begriff = decodeURIComponent(rest).trim().slice(0, SUCHE_MAX); } catch (e) { /* kaputter Hash: kein Begriff */ }
    return { id: id, begriff: begriff };
  }
  function suchfeldFuellen() {
    if (location.host !== KOCH_ANSICHT.host || !location.hash.startsWith(SUCHE_HASH)) return;
    const gelesen = suchHashLesen(location.hash);
    const id = gelesen.id, begriff = gelesen.begriff;
    history.replaceState(null, '', location.pathname + location.search);
    function fertig(fehler) {
      if (id !== null) quittiere(id, fehler);
      else if (fehler) console.warn('Küchen-Display: ' + fehler);
    }
    if (!begriff) return fertig('Der Suchbegriff fehlt oder ist zu lang.');
    if (!AUSWAHL_PFAD.test(location.pathname)) return fertig('Die Rezeptauswahl ist nicht aufgegangen.');
    let versuche = 0;
    const zeitgeber = setInterval(function () {
      const ziel = suchfeld();
      if (ziel) { clearInterval(zeitgeber); setzeWert(ziel, begriff); fertig(null); }
      else if (++versuche * SUCHFELD_TAKT_MS >= SUCHFELD_WARTEN_MS) { clearInterval(zeitgeber); fertig('Das Suchfeld ist auf der Seite nicht da.'); }
    }, SUCHFELD_TAKT_MS);
  }
  suchfeldFuellen();
  standWeiter();
})();
