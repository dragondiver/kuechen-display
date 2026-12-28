// Stand der Koch-Ansicht von mise-en-place (kuechen-display#142): Lesen, in einen Satz fassen und
// Sprungziele prüfen. Reine Funktionen ohne DOM-Zugriff (außer kdStandLesen), damit sie sich mit
// node testen lassen (stand.test.js). Als Inhaltsskript wird die Datei vor rueckweg.js geladen.
//
// Vertrag (Issue #142): Ein Element mit data-kd-stand trägt
//   data-kd-ansicht   „uebersicht“ oder „schritt“
//   data-kd-schritt   Nummer im offenen Reiter, ab 1
//   data-kd-schritte  Zahl der Schritte im offenen Reiter
//   data-kd-seite, data-kd-seiten   Unterseite des Schritts, ab 1
//   data-kd-reiter    Name des offenen Reiters, leer bei nur einem Reiter
//   data-kd-reiterliste  JSON [{"name":"Ganzes Hähnchen","schritte":3},…], nur wenn Reiter gezeigt werden
// Auf der Übersicht sind ansicht und schritte gesetzt (Schritte des ersten Reiters) und bei Reitern
// data-kd-reiter (Name des ersten Reiters) und die Reiterliste (kuechen-display, ki-telefon#71).

function kdZahl(text) {
  const n = Number(text);
  return text !== undefined && text !== '' && Number.isInteger(n) && n >= 0 ? n : null;
}

// Liest die Reiterliste: nur Einträge mit Namen und Schrittzahl ab 1. Kaputtes JSON oder ein anderer
// Aufbau ergibt keine Liste (leeres Feld), nie einen Absturz.
function kdReiterliste(text) {
  if (!text) return [];
  let roh;
  try { roh = JSON.parse(text); } catch (e) { return []; }
  if (!Array.isArray(roh)) return [];
  const liste = [];
  for (const r of roh) {
    if (!r || typeof r.name !== 'string' || !r.name.trim() || !Number.isInteger(r.schritte) || r.schritte < 1) return [];
    liste.push({ name: r.name.trim(), schritte: r.schritte });
  }
  return liste;
}

// Liest den Stand aus dem Element (oder null, wenn es fehlt oder keine bekannte Ansicht meldet).
function kdStandLesen(wurzel) {
  const el = wurzel.querySelector('[data-kd-stand]');
  if (!el) return null;
  const d = el.dataset;
  if (d.kdAnsicht !== 'uebersicht' && d.kdAnsicht !== 'schritt') return null;
  // Im Ladezustand ist das Element schon da, aber ohne Schritte (Übersicht) oder mit 0 (Koch-Ansicht):
  // Das ist noch kein Stand, das Warten läuft weiter.
  const schritte = kdZahl(d.kdSchritte);
  if (!schritte) return null;
  return {
    ansicht: d.kdAnsicht,
    schritt: kdZahl(d.kdSchritt),
    schritte: schritte,
    seite: kdZahl(d.kdSeite),
    seiten: kdZahl(d.kdSeiten),
    reiter: d.kdReiter || '',
    reiterliste: kdReiterliste(d.kdReiterliste),
  };
}

// Ein kurzer Schlüssel, an dem man eine Änderung des Stands erkennt.
function kdStandSchluessel(s) {
  return s ? [s.ansicht, s.schritt, s.schritte, s.seite, s.seiten, s.reiter].join('|') : '';
}

// „Übersicht“, „Schritt 3 von 6“, „Schritt 3 von 6, Seite 2 von 2“, „Reiter Dressing, Schritt 2 von 4“.
// Fehlt etwas Nötiges, gibt es keinen Satz (null): Dann fehlt auch das Feld in der Quittung.
function kdStandSatz(s) {
  if (!s) return null;
  if (s.ansicht === 'uebersicht') return 'Übersicht';
  if (s.schritt === null || s.schritte === null) return null;
  let satz = 'Schritt ' + s.schritt + ' von ' + s.schritte;
  if (s.seiten !== null && s.seiten > 1 && s.seite !== null) satz += ', Seite ' + s.seite + ' von ' + s.seiten;
  if (s.reiter) satz = 'Reiter ' + s.reiter + ', ' + satz;
  return satz;
}

// Normalform eines Reiternamens für den Vergleich: ohne Groß/Klein, Leerraum getrimmt und zusammengezogen.
function kdName(text) {
  return String(text).trim().replace(/\s+/g, ' ').toLowerCase();
}

function kdNamen(liste) {
  return liste.map(function (r) { return r.name; }).join(', ');
}

// Bildet den Reiternamen (Text, wie ihn die Bridge weiterreicht) auf eine Reiternummer ab, ab 1.
// Erst ein genauer Treffer, dann ein Treffer am Wortanfang eines Reiternamens („Pommes“ → „Pommes Spezial“).
// Ergebnis: { nummer, name } oder { fehler }.
function kdReiterNummer(liste, name) {
  const gesucht = kdName(name);
  const anzeige = String(name).trim();
  if (!liste || !liste.length) return { fehler: 'Dieses Rezept hat keine Reiter.' };
  if (!gesucht) return { fehler: 'Der Reitername fehlt. Reiter: ' + kdNamen(liste) + '.' };
  const treffer = function (passt) {
    const t = [];
    liste.forEach(function (r, i) { if (passt(kdName(r.name))) t.push({ nummer: i + 1, name: r.name }); });
    return t;
  };
  let t = treffer(function (n) { return n === gesucht; });
  if (!t.length) t = treffer(function (n) { return n.startsWith(gesucht) || n.indexOf(' ' + gesucht) !== -1; });
  if (t.length === 1) return t[0];
  if (t.length > 1) return { fehler: anzeige + ' passt auf mehrere Reiter: ' + t.map(function (x) { return x.name; }).join(', ') + '.' };
  return { fehler: 'Einen Reiter ' + anzeige + ' gibt es hier nicht. Reiter: ' + kdNamen(liste) + '.' };
}

// „Dieser Reiter hat nur 3 Schritte.“, mit Reiterliste „Der Reiter Ganzes Hähnchen hat nur 3 Schritte.
// Weitere Reiter: Pommes Spezial.“ name/schritte: der gemeinte Reiter.
function kdZuWeit(s, name, schritte) {
  const zahl = schritte + (schritte === 1 ? ' Schritt.' : ' Schritte.');
  if (!name || !s.reiterliste || !s.reiterliste.length) return 'Dieser Reiter hat nur ' + zahl;
  name = name.trim();
  const weitere = s.reiterliste.filter(function (r) { return kdName(r.name) !== kdName(name); });
  return 'Der Reiter ' + name + ' hat nur ' + zahl + (weitere.length ? ' Weitere Reiter: ' + kdNamen(weitere) + '.' : '');
}

// Prüft einen Sprung gegen die Grenzen des Reiters. a: { nummer, anzahl, richtung, reiter } aus dem Befehl.
// Ergebnis: { fehler } oder { ziel, nachricht: { befehl: 'schritt', nummer } | { befehl: 'um', anzahl } |
//   { befehl: 'reiter', reiter, nummer? } }; bei einem Reiter-Sprung zusätzlich reiterName (ziel ist dann
//   die Schrittnummer oder null, wenn nur der Reiter wechselt).
// Auf der Übersicht zählt die Schrittnummer ab 0 (die Übersicht selbst): „vor 3“ öffnet Schritt 3.
// elementDa: Das Element data-kd-stand steht auf der Seite, auch wenn sein Stand noch nicht fertig ist.
function kdSprung(s, a, elementDa) {
  if (!s && elementDa) return { fehler: 'Die Seite lädt noch, versuch es gleich noch mal.' };
  if (!s || s.schritte === null) return { fehler: 'Hier gibt es keine Schritte.' };
  const ganz = function (n) { return Number.isInteger(n) && n >= 1; };
  const mitNummer = a.nummer !== undefined && a.nummer !== null;
  const mitAnzahl = a.anzahl !== undefined && a.anzahl !== null;
  const mitReiter = a.reiter !== undefined && a.reiter !== null && a.reiter !== '';
  if (mitReiter) {
    if (typeof a.reiter !== 'string') return { fehler: 'Der Reitername muss ein Text sein.' };
    if (mitAnzahl) return { fehler: 'Reiter und Anzahl gehen nicht zusammen.' };
    const r = kdReiterNummer(s.reiterliste, a.reiter);
    if (r.fehler) return { fehler: r.fehler };
    if (!mitNummer) return { ziel: null, reiterName: r.name, nachricht: { befehl: 'reiter', reiter: r.nummer } };
    if (!ganz(a.nummer)) return { fehler: 'Die Schrittnummer muss eine ganze Zahl ab 1 sein.' };
    const schritte = s.reiterliste[r.nummer - 1].schritte;
    if (a.nummer > schritte) return { fehler: kdZuWeit(s, r.name, schritte) };
    return { ziel: a.nummer, reiterName: r.name, nachricht: { befehl: 'reiter', reiter: r.nummer, nummer: a.nummer } };
  }
  if (mitNummer && mitAnzahl) return { fehler: 'Nummer und Anzahl gehen nicht zusammen.' };
  let ziel, nachricht;
  if (mitNummer) {
    if (!ganz(a.nummer)) return { fehler: 'Die Schrittnummer muss eine ganze Zahl ab 1 sein.' };
    ziel = a.nummer;
    nachricht = { befehl: 'schritt', nummer: ziel };
  } else {
    if (!ganz(a.anzahl)) return { fehler: 'Die Anzahl muss eine ganze Zahl ab 1 sein.' };
    if (a.richtung !== 'vor' && a.richtung !== 'zurueck') return { fehler: 'Unbekannte Richtung: ' + a.richtung };
    if (a.richtung === 'zurueck' && s.ansicht === 'uebersicht') return { fehler: 'Hier geht es nur vor.' };
    const von = s.ansicht === 'uebersicht' ? 0 : s.schritt;
    if (von === null) return { fehler: 'Hier gibt es keine Schritte.' };
    const delta = a.richtung === 'vor' ? a.anzahl : -a.anzahl;
    ziel = von + delta;
    nachricht = { befehl: 'um', anzahl: delta };
  }
  if (ziel > s.schritte) return { fehler: kdZuWeit(s, s.reiter, s.schritte) };
  if (ziel < 1) return { fehler: 'So weit zurück geht es nicht, du bist bei Schritt ' + s.schritt + '.' };
  return { ziel: ziel, nachricht: nachricht };
}

// Steht die Seite schon dort, wohin der Sprung führt? Dann gibt es nichts zu warten, die Quittung kommt gleich.
function kdSchonDa(s, sprung) {
  if (!s || s.ansicht !== 'schritt') return false;
  if (sprung.reiterName !== undefined) {
    if (kdName(s.reiter) !== kdName(sprung.reiterName)) return false;
    // Nur der Reiter, ohne Schritt: Die Seite setzt die Unterseite auf 1 zurück (wie ein Klick auf den Reiter).
    // Ohne Angabe zur Unterseite (seite null) gibt es keine, dann ist es schon da.
    if (sprung.ziel === null) return s.seite === null || s.seite === 1;
    return s.schritt === sprung.ziel && s.seite === 1;
  }
  return s.schritt === sprung.ziel && s.seite === 1;
}

// Kann die Pfeiltaste den Stand sicher nicht mehr ändern? „vor“ auf der letzten Seite des letzten Schritts
// des offenen Reiters (`schritte` zählt nur den offenen Reiter). Das gilt mit und ohne Reiter: mise-en-place
// springt am Reiterende nie weiter, auch nicht in den nächsten Reiter.
// „zurück“ führt immer irgendwohin (bis zur Übersicht), also wird dort nie verkürzt.
function kdTasteOhneWirkung(s, richtung) {
  if (!s || richtung !== 'vor' || s.ansicht !== 'schritt') return false;
  if (s.schritt === null || s.schritte === null || s.schritt !== s.schritte) return false;
  return s.seiten === null || s.seiten <= 1 || s.seite === s.seiten;
}

// Welches Rezept ist offen (rundfunk#246)? Aus der Adresse der Seite: Koch-Ansicht
// /<locale>/kd/recipes/<id> und Übersicht /<locale>/kd/recipes/<id>/overview. Die Portionen stehen in
// ?servings=N (Koch-Ansicht), sonst null. Ergebnis { id, portionen } oder null (Rezeptauswahl, andere Seite,
// unbrauchbare id). Die Regeln für id und Portionen decken sich mit der Bridge (server.py).
function kdRezeptInfo(pfad, suche) {
  const m = /^\/[a-z]{2}(?:-[A-Za-z]+)?\/kd\/recipes\/([^/]+?)(?:\/overview)?\/?$/.exec(pfad);
  if (!m || !/^[A-Za-z0-9_-]{1,64}$/.test(m[1])) return null;
  const wert = new URLSearchParams(suche || '').get('servings');
  const n = wert !== null && /^[0-9]{1,3}$/.test(wert) ? Number(wert) : 0;
  return { id: m[1], portionen: n >= 1 ? n : null };
}

// Timer aus der Koch-Ansicht (kuechen-display#49). Die Seite schickt per postMessage
// { quelle: 'kd-seite', art: 'timer_stellen', id, name?, sekunden }; hier wird geprüft, was zum Dienst
// weitergeht. Dieselben Grenzen wie POST /timer (pi/dienst/timer.py, stellen_pruefen): ganze Sekunden von
// 1 bis 86400, Name höchstens 40 Zeichen. Ergebnis { daten } oder { fehler }.
const KD_TIMER_MAX_S = 24 * 3600;
const KD_TIMER_NAME_MAX = 40;
function kdTimerAuftrag(nachricht) {
  if (!nachricht || typeof nachricht !== 'object' || nachricht.quelle !== 'kd-seite' || nachricht.art !== 'timer_stellen') return null;
  const s = nachricht.sekunden;
  if (!Number.isInteger(s) || s < 1 || s > KD_TIMER_MAX_S) return { fehler: 'Die Dauer muss von 1 Sekunde bis 24 Stunden gehen.' };
  const daten = { sekunden: s };
  if (nachricht.name !== undefined && nachricht.name !== null) {
    if (typeof nachricht.name !== 'string') return { fehler: 'Der Name muss Text sein.' };
    const name = nachricht.name.split(/\s+/).filter(Boolean).join(' ').slice(0, KD_TIMER_NAME_MAX).trim();
    if (name) daten.name = name;
  }
  return { daten: daten };
}

// Elektra opens the Anzeige while an app is in front (kuechen-display#179). Einkauf and News go straight to their
// address (the same as data-adresse in pi/kiosk/index.html, checked by test_kacheln.py); without a tab or with
// Ergebnis the way leads back to the kiosk page with the view open. Result: { adresse } (null = kiosk page)
// or { fehler }.
const KD_ANZEIGE_ADRESSEN = {
  ergebnis: null,
  einkauf: 'https://mise-en-place.fhuber.com/de/shopping',
  news: 'https://www.tagesschau.de/',
};
function kdAnzeigeZiel(reiter) {
  if (reiter === undefined) return { adresse: null };
  if (typeof reiter !== 'string' || !Object.hasOwn(KD_ANZEIGE_ADRESSEN, reiter)) return { fehler: 'Diesen Reiter gibt es nicht.' };
  return { adresse: KD_ANZEIGE_ADRESSEN[reiter] };
}

if (typeof module !== 'undefined') module.exports = { kdAnzeigeZiel,  kdRezeptInfo, kdReiterNummer, kdSchonDa, kdStandLesen, kdStandSchluessel, kdStandSatz, kdSprung, kdTasteOhneWirkung, kdTimerAuftrag };
