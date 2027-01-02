// Camille's own page on the kiosk (draft: docs/entwuerfe/camille-seite.html, contract: pi/dienst/camille.py).
// The conversation runs on the phone; this page only shows the state the bridge reports and sends taps.
// The rules are pure functions, tested with node (camille.test.js).
(function (aussen) {
  const ALIVE_MS = 60 * 1000;  // motion after opening, without a conversation
  const GOODBYE_MS = 7000;     // "Bis bald" has to be readable
  const TEXT_MS = 8000;        // a sentence about a failure, as in pi/dienst/camille.py
  const MOODS = ['zuhoeren', 'nachdenken', 'sprechen'];

  // What the page shows. lesson: state from the bridge, mood: what the device does ("zustand"),
  // connected: is the bridge there, text: sentence about a failure or ''.
  function view(lesson, mood, connected, text) {
    const v = { zustand: 'bereit', titel: 'Camille', zeile: 'Hat Zeit für dich', mikro: 'zu', los: '', pause: false, ende: false };
    if (lesson === 'verbindet' || (lesson === 'laeuft' && !MOODS.includes(mood))) {
      v.zustand = 'verbindet'; v.titel = 'Camille kommt'; v.zeile = 'Einen Moment'; v.ende = true;
    } else if (lesson === 'laeuft') {
      v.zustand = mood; v.pause = true; v.ende = true;
      // While she thinks the microphone stays open, so that a sentence can be finished.
      v.mikro = mood === 'sprechen' ? 'zu' : 'offen';
      v.titel = { zuhoeren: 'Camille hört zu', nachdenken: 'Camille überlegt', sprechen: 'Camille spricht' }[mood];
      v.zeile = v.mikro === 'offen' ? 'Mikrofon offen' : 'Mikrofon zu';
    } else if (lesson === 'pause') {
      v.zustand = 'pause'; v.titel = 'Pause'; v.zeile = 'Mikrofon zu'; v.los = 'Weiter reden'; v.ende = true;
    } else {
      v.los = 'Französisch reden';
      if (!connected) v.zeile = 'Gerade nicht erreichbar';
    }
    if (text) v.zeile = text;
    return v;
  }
  // A tap on Camille herself: start, pause, go on. While she is being fetched it does nothing.
  function tapAction(lesson) {
    if (lesson === 'laeuft') return 'pause';
    return lesson === 'verbindet' ? null : 'sprechen';
  }
  function talks(lesson) { return lesson === 'verbindet' || lesson === 'laeuft'; }
  // before: the state so far, null right after loading the page.
  // open: bring her page up. farewell: she waves goodbye.
  function change(before, now, text) {
    return {
      open: talks(now) && !talks(before),
      farewell: now === 'aus' && !text && (before === 'laeuft' || before === 'pause'),
    };
  }
  // Is it dark outside in Stuttgart? Good to about a quarter of an hour, enough for a picture.
  function isDark(date) {
    const day = (date - new Date(date.getFullYear(), 0, 0)) / 86400000;
    const length = 12.2 + 3.9 * Math.sin(2 * Math.PI * (day - 80) / 365);
    const noon = 12 - date.getTimezoneOffset() / 60 - 9.2 / 15;
    const hour = date.getHours() + date.getMinutes() / 60;
    return Math.abs(hour - noon) > length / 2;
  }

  // deps: screen (#scr), send(action) -> Promise of fetch's response, toApps(), stopAlarm()
  function page(deps) {
    const scr = deps.screen, root = scr.querySelector('.camille');
    const $ = function (name) { return root.querySelector(name); };
    const figure = $('.c-figur'), body = $('.leib'), start = $('.c-los'), pause = $('.c-pause'), end = $('.c-ende'), reading = $('.c-text');
    let open = false, lesson = null, mood = 'aus', connected = false, text = '';
    let waving = false, talking = false, goodbye = false, nods = 0, loaded = false;
    const timers = {};
    function later(name, ms, run) { clearTimeout(timers[name]); timers[name] = setTimeout(run, ms); }
    function stop() { for (let i = 0; i < arguments.length; i++) clearTimeout(timers[arguments[i]]); }

    function draw() {
      const v = view(lesson, mood, connected, text);
      const before = root.dataset.zustand;
      scr.dataset.lektion = talks(lesson) ? 'an' : 'aus';
      root.dataset.zustand = v.zustand;
      root.dataset.mikro = v.mikro;
      if (v.zustand !== 'sprechen') root.dataset.mund = 'zu';
      if (!waving) root.dataset.bild = v.zustand === 'nachdenken' ? 'nachdenken' : 'zu';
      $('.c-titel').textContent = goodbye ? 'Bis bald' : v.titel;
      $('.c-zeile').textContent = goodbye ? 'Die Auswertung kommt per Mail' : v.zeile;
      start.hidden = !v.los;
      start.textContent = v.los;
      pause.hidden = !v.pause;
      end.hidden = !v.ende;
      reading.hidden = !(v.pause || v.zustand === 'pause');
      figure.setAttribute('aria-label', v.los || (v.pause ? 'Pause machen' : 'Camille'));
      if (!open) return;
      if (talks(lesson)) { stop('still'); root.classList.add('lebt'); }
      else if (talking && !waving) root.classList.remove('lebt');
      talking = talks(lesson);
      if (v.zustand !== before) { stop('nod'); if (v.zustand === 'zuhoeren') later('nod', 4600, nod); }
    }
    function wave(word, after) {
      waving = true;
      $('.sagt').textContent = word;
      root.dataset.bild = 'zu'; void root.offsetWidth; root.dataset.bild = 'gruss';
      later('wave', 2400, function () { waving = false; draw(); if (after) after(); });
    }
    function nod() {
      body.classList.remove('nickt'); void body.offsetWidth; body.classList.add('nickt');
      if (++nods % 2 === 0) { root.dataset.lid = 'froh'; later('lid', 1100, function () { root.dataset.lid = 'auf'; }); }
      later('nod', 4600, nod);
    }
    body.addEventListener('animationend', function (e) { if (e.animationName === 'c-nicken') body.classList.remove('nickt'); });
    function blink() {
      if (root.classList.contains('lebt') && root.dataset.lid === 'auf') {
        root.dataset.lid = 'zu';
        later('lid', 130, function () { root.dataset.lid = 'auf'; });
      }
      later('blink', 2600 + Math.random() * 3200, blink);
    }
    function light() {
      root.dataset.licht = isDark(new Date()) ? 'abend' : 'tag';
      later('light', 10 * 60 * 1000, light);
    }

    function show() {
      if (open) return;
      if (!loaded) { root.querySelectorAll('img[data-src]').forEach(function (i) { i.src = i.dataset.src; }); loaded = true; }
      open = true;
      scr.dataset.camille = 'offen';
      root.dataset.text = 'aus'; reading.setAttribute('aria-pressed', 'false');
      root.dataset.lid = 'auf';
      root.classList.add('lebt');
      later('still', ALIVE_MS, function () { root.classList.remove('lebt'); });
      figure.classList.remove('kommt'); void figure.offsetWidth; figure.classList.add('kommt');
      light(); blink(); draw();
      // No greeting on top of a lesson that is already going on: she says hello herself.
      if (!talks(lesson) && lesson !== 'pause') later('wave', 900, function () { if (!talks(lesson)) wave('Salut !'); });
    }
    // Whoever leaves her page in a conversation gets a pause: no open microphone that nobody sees.
    function hide() {
      if (!open) return;
      if (talks(lesson)) act('pause');
      open = false; waving = false; goodbye = false;
      Object.keys(timers).forEach(function (t) { clearTimeout(timers[t]); });
      text = '';
      root.classList.remove('lebt');
      scr.dataset.camille = 'zu';
      draw();
    }
    function failed(sentence) {
      text = sentence;
      later('text', TEXT_MS, function () { text = ''; draw(); });
      draw();
    }
    function act(action) {
      if (!action) return;
      stop('wave', 'goodbye'); waving = false; goodbye = false;
      stop('text'); text = ''; draw();
      deps.send(action).then(function (answer) {
        if (answer.ok) return;
        return answer.json().then(function (j) { failed(j.fehler || 'Camille kann gerade nicht'); });
      }).catch(function () { failed('Camille kann gerade nicht'); });
    }

    figure.addEventListener('click', function () { act(tapAction(lesson)); });
    start.addEventListener('click', function () { act('sprechen'); });
    pause.addEventListener('click', function () { act('pause'); });
    end.addEventListener('click', function () { act('beenden'); });
    reading.addEventListener('click', function () {
      const on = root.dataset.text !== 'an';
      root.dataset.text = on ? 'an' : 'aus';
      reading.setAttribute('aria-pressed', String(on));
    });
    $('.zurueck').addEventListener('click', function () { deps.toApps(); });
    $('.c-alarm').addEventListener('click', function () { deps.stopAlarm(); });
    const filou = $('.filou-tipp');
    filou.addEventListener('click', function () {
      filou.classList.add('wach');
      later('filou', 1300, function () { filou.classList.remove('wach'); });
    });
    draw();

    return {
      show: show,
      hide: hide,
      isOpen: function () { return open; },
      // The page stays as long as a lesson is open, also in the pause.
      holds: function () { return open && (talks(lesson) || lesson === 'pause'); },
      // The whole state from the bridge.
      lesson: function (message) {
        const c = change(lesson, message.zustand, message.text);
        lesson = message.zustand;
        $('.mitlesen').textContent = message.satz || '';
        if (message.text) failed(message.text);
        if (talks(lesson)) goodbye = false;
        if (c.open) show();
        if (c.farewell && open) {
          goodbye = true;
          later('goodbye', GOODBYE_MS, function () { goodbye = false; draw(); });
          root.classList.add('lebt');
          wave('À bientôt !', function () { root.classList.remove('lebt'); });
        }
        draw();
      },
      mood: function (value) { mood = value; draw(); },
      connected: function (value) { connected = value; draw(); },
      mouth: function (value) { if (root.dataset.zustand === 'sprechen') root.dataset.mund = value; },
      // A timer is ringing and its card is hidden behind this page. name: its name, '' for none.
      alarm: function (name) {
        const b = $('.c-alarm');
        b.hidden = !name;
        b.textContent = name ? name + ' fertig · Aus' : '';
      },
    };
  }
  aussen.Camille = { view: view, tapAction: tapAction, change: change, isDark: isDark, page: page };
  if (typeof module !== 'undefined') module.exports = aussen.Camille;
})(typeof window === 'undefined' ? {} : window);
