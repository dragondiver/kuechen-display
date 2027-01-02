// Fester Zoom pro Seite (kuechen-display#10, Festlegung 15.11.2026: Spotify 125 %).
// Bei 125 % sind Schrift und Knöpfe für den Finger groß genug, der Aufbau des Players bleibt.
// Bei 150 % rutschte die Abspielleiste aus dem 1280 × 800-Bild.
// Chromium speichert den Wert zusätzlich im Profil (per Host); hier steht er, damit er im Repo
// nachvollziehbar ist und nach einem neuen Profil wiederkommt.
const ZOOM = { 'open.spotify.com': 1.25 };

chrome.tabs.onUpdated.addListener(function (tabId, info, tab) {
  if (info.status !== 'complete' || !tab.url) return;
  let host;
  try { host = new URL(tab.url).hostname; } catch (e) { return; }
  if (!Object.hasOwn(ZOOM, host)) return;
  chrome.tabs.getZoom(tabId, function (jetzt) {
    if (Math.abs(jetzt - ZOOM[host]) > 0.01) chrome.tabs.setZoom(tabId, ZOOM[host]);
  });
});

// Brücke zum Küchen-Dienst für rueckweg.js (#70). Die Leiste läuft in der Seite der App (https oder das Home-Assistant-Dashboard) und
// darf http://localhost nicht selbst abfragen; der Hintergrund darf es über host_permissions.
const DIENST = 'http://localhost:8080';
const ERLAUBT = ['/tipp', '/quittung', '/diktat/start', '/diktat/stopp', '/diktat/ergebnis', '/video', '/rezept', '/lautstaerke', '/timer', '/musik', '/camille'];
// Hierher schreiben nur eigene Inhaltsskripte; Webseiten und fremde Erweiterungen kämen nur über
// externally_connectable bzw. onMessageExternal, und die gibt es nicht. Erlaubt sind nur die Pfade in ERLAUBT.
chrome.runtime.onMessage.addListener(function (nachricht, absender, antwort) {
  if (nachricht.art === 'lage') {
    // Der Dienst verlangt den Header auch hier (#120). Mit host_permissions für den Dienst läuft das
    // ohne Vorabfrage; der Dienst kennt kein OPTIONS.
    fetch(DIENST + '/lage', { cache: 'no-store', headers: { 'X-Kuechen': '1' } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(antwort, function () { antwort(null); });
    return true;
  }
  if (nachricht.art === 'melde' && !ERLAUBT.includes(nachricht.pfad)) {
    antwort({ ok: false, daten: { fehler: 'Pfad nicht erlaubt: ' + nachricht.pfad } });
    return;
  }
  if (nachricht.art === 'melde') {
    fetch(DIENST + nachricht.pfad, {
      // text/plain statt application/json: eine einfache Anfrage ohne OPTIONS-Vorabfrage, die der
      // Küchen-Dienst nicht beantworten könnte. Ob Chromium aus der Erweiterung vorab fragen würde, ist
      // nicht geprüft. Der Dienst liest JSON unabhängig vom Inhaltstyp.
      method: 'POST', headers: { 'Content-Type': 'text/plain', 'X-Kuechen': '1' },
      body: JSON.stringify(nachricht.daten || {}),
    }).then(function (r) {
      const json = (r.headers.get('Content-Type') || '').includes('json');
      return (json ? r.json() : Promise.resolve({})).then(function (daten) { antwort({ ok: r.ok, daten: daten }); });
    }).catch(function (e) { antwort({ ok: false, daten: { fehler: 'Dienst nicht erreicht: ' + e.message } }); });
    return true;
  }
});
