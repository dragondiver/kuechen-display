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
// Auf der Übersicht sind nur ansicht und schritte gesetzt (Schritte des ersten Reiters).

function kdZahl(text) {
  const n = Number(text);
  return text !== undefined && text !== '' && Number.isInteger(n) && n >= 0 ? n : null;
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

// Prüft einen Sprung gegen die Grenzen des Reiters. a: { nummer, anzahl, richtung } aus dem Befehl.
// Ergebnis: { fehler } oder { ziel, nachricht: { befehl: 'schritt', nummer } | { befehl: 'um', anzahl } }.
// Auf der Übersicht zählt die Schrittnummer ab 0 (die Übersicht selbst): „vor 3“ öffnet Schritt 3.
// elementDa: Das Element data-kd-stand steht auf der Seite, auch wenn sein Stand noch nicht fertig ist.
function kdSprung(s, a, elementDa) {
  if (!s && elementDa) return { fehler: 'Die Seite lädt noch, versuch es gleich noch mal.' };
  if (!s || s.schritte === null) return { fehler: 'Hier gibt es keine Schritte.' };
  const ganz = function (n) { return Number.isInteger(n) && n >= 1; };
  const mitNummer = a.nummer !== undefined && a.nummer !== null;
  const mitAnzahl = a.anzahl !== undefined && a.anzahl !== null;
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
  if (ziel > s.schritte) return { fehler: 'Dieser Reiter hat nur ' + s.schritte + (s.schritte === 1 ? ' Schritt.' : ' Schritte.') };
  if (ziel < 1) return { fehler: 'So weit zurück geht es nicht, du bist bei Schritt ' + s.schritt + '.' };
  return { ziel: ziel, nachricht: nachricht };
}

// Kann die Pfeiltaste den Stand sicher nicht mehr ändern? „vor“ auf der letzten Seite des letzten Schritts,
// und nur ohne Reiter: Mit Reitern weiß die Erweiterung nicht, ob nach dem letzten Schritt noch ein Reiter kommt.
// „zurück“ führt immer irgendwohin (bis zur Übersicht), also wird dort nie verkürzt.
function kdTasteOhneWirkung(s, richtung) {
  if (!s || richtung !== 'vor' || s.ansicht !== 'schritt' || s.reiter) return false;
  if (s.schritt === null || s.schritte === null || s.schritt !== s.schritte) return false;
  return s.seiten === null || s.seiten <= 1 || s.seite === s.seiten;
}

if (typeof module !== 'undefined') module.exports = { kdStandLesen, kdStandSchluessel, kdStandSatz, kdSprung, kdTasteOhneWirkung };
