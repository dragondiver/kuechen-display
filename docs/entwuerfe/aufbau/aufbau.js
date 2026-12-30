/* Zeichnet die Animation. Jedes Bild hängt nur von der Zeit T ab, deshalb lässt sich beliebig spulen. */
(function () {
"use strict";
const $ = s => document.querySelector(s);
const D = window.KD_AUFBAU, S = window.KD_SCHRITTE;
const klemm = (v, a, b) => Math.max(a, Math.min(b, v));
const weich = t => { t = klemm(t, 0, 1); return t * t * (3 - 2 * t); };
const anteil = (u, a, b) => klemm((u - a) / (b - a), 0, 1);
const ruhig = matchMedia("(prefers-reduced-motion: reduce)").matches;
const STAND = { fertig: "Gedruckt", fest: "Festgelegt", plan: "Vorschlag", offen: "Noch offen" };
const FILAMENT = { probe: 0x2b2d30, elfenbein: 0xe9e2cf, holz: 0xffffff, rot: 0xc8321f, innen: 0x34373a, weiss_front: 0xf1eee6, grau: 0x7e8488, orange: 0xd9571c, diffusor: 0xf4e6cc };

/* ---------- Zeitachse ---------- */
let ende = 0;
S.forEach(s => { s.von = ende; ende += s.dauer; if (s.art === "druck" && !s.blick) s.blick = [-34, 29, 760, 0, 0, 45]; });
const regler = $("#t"); regler.max = ende;
const kapitel = [];
S.forEach((s, i) => { if (s.kapitel) kapitel.push({ name: s.kapitel, von: s.von, erster: i }); s.k = kapitel.length - 1; });
kapitel.forEach((k, i) => k.bis = i + 1 < kapitel.length ? kapitel[i + 1].von : ende);
S.forEach(s => { if (!s.von) return; const i = document.createElement("i"); i.style.left = s.von / ende * 100 + "%"; if (s.kapitel) i.className = "kap"; $("#striche").append(i); });
kapitel.forEach(k => {
  const b = k.knopf = document.createElement("button"); b.type = "button"; b.textContent = k.name; b.title = k.name;
  b.style.left = k.von / ende * 100 + "%"; b.style.width = `calc(${(k.bis - k.von) / ende * 100}% - 8px)`;
  b.onclick = () => springe(k.erster); if (!k.von) b.className = "erstes"; $("#kapitel").append(b);
});
S.forEach((s, i) => {
  if (s.kapitel) { const h = document.createElement("h3"); h.textContent = s.kapitel; $("#liste").append(h); }
  const b = s.knopf = document.createElement("button"); b.type = "button"; b.append(s.titel);
  const sp = document.createElement("span"); sp.className = s.stand; sp.textContent = s.standtext || STAND[s.stand]; b.append(sp);
  b.onclick = () => springe(i); $("#liste").append(b);
});
const verweis = n => { const a = document.createElement("a"); a.href = "https://github.com/dragondiver/kuechen-display/issues/" + n; a.textContent = "Issue " + n; return a; };
window.KD_OFFEN.forEach(([titel, text, n]) => {
  const li = document.createElement("li"), b = document.createElement("b"), p = document.createElement("span");
  b.textContent = titel; p.append(text + " ", verweis(n)); li.append(b, p); $("#offen").append(li);
});
function tafel(s) {
  const box = $("#jetzt"); box.textContent = "";
  const st = document.createElement("div"); st.className = "stand " + s.stand; st.textContent = s.standtext || STAND[s.stand];
  const h = document.createElement("h2"); h.textContent = s.titel;
  const p = document.createElement("p"); p.textContent = s.text;
  const ul = document.createElement("ul"), zeilen = (s.punkte || []).slice();
  if (s.art === "druck") {
    const pl = D.platten[s.platte], z = v => String(v).replace(".", ",");
    const g = pl.teile.reduce((a, t) => t.mass[0] * t.mass[1] > a[0] * a[1] ? t.mass : a, [0, 0]);
    zeilen.push(`${pl.teile.length > 1 ? "Größtes Teil" : "Teil"} ${z(Math.round(g[0]))} × ${z(Math.round(g[1]))} mm, Druckhöhe ${z(pl.hoehe)} mm, ${Math.round(pl.hoehe / .2)} Schichten zu 0,2 mm`);
  }
  zeilen.forEach(t => { const li = document.createElement("li"); li.textContent = t; ul.append(li); });
  if (s.quelle) { const li = document.createElement("li"); s.quelle.forEach((n, i) => { if (i) li.append(", "); li.append(verweis(n)); }); ul.append(li); }
  box.append(st, h, p, ul);
}

/* ---------- Szene ---------- */
if (!window.THREE || !D) { $("#meldung").textContent = "Das 3D-Modell konnte nicht geladen werden."; return; }
THREE.ColorManagement.legacyMode = false; // Hex-Farben sind sRGB
let renderer;
try { renderer = new THREE.WebGLRenderer({ canvas: $("#gl"), antialias: true, alpha: true }); }
catch (e) { $("#meldung").textContent = "Dieser Browser kann das 3D-Modell nicht darstellen (WebGL fehlt)."; return; }
renderer.outputEncoding = THREE.sRGBEncoding; renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = .92;
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap; renderer.localClippingEnabled = true;
const szene = new THREE.Scene(), kamera = new THREE.PerspectiveCamera(28, 1, 10, 12000);
const pm = new THREE.PMREMGenerator(renderer); szene.environment = pm.fromScene(new THREE.RoomEnvironment(), .04).texture; pm.dispose();
const sonne = new THREE.DirectionalLight(0xfff1de, 1.25); sonne.castShadow = true; sonne.shadow.mapSize.set(2048, 2048); sonne.shadow.bias = -.0006; sonne.shadow.normalBias = .6; szene.add(sonne, sonne.target);
/* CAD hat z nach oben, three.js y */
const welt = new THREE.Group(); welt.rotation.x = -Math.PI / 2; szene.add(welt);
const M4 = THREE.Matrix4, V3 = THREE.Vector3;
const verschub = (x, y, z) => new M4().makeTranslation(x, y, z);

function holzTextur() {
  const k = document.createElement("canvas"); k.width = 1024; k.height = 512; const x = k.getContext("2d");
  x.fillStyle = "#ab7c50"; x.fillRect(0, 0, 1024, 512);
  let s = 7; const z = () => (s = s * 16807 % 2147483647) / 2147483647;
  for (let i = 0; i < 620; i++) {
    const y = z() * 512; x.strokeStyle = `hsla(${22 + z() * 10},42%,${z() < .5 ? 30 : 66}%,${.04 + z() * .1})`; x.lineWidth = .5 + z() * 1.5;
    x.beginPath(); x.moveTo(0, y); for (let u = 0; u <= 1024; u += 64) x.lineTo(u, y + Math.sin(u / 170 + i) * 3 + Math.sin(u / 63 + i * 2)); x.stroke();
  }
  const t = new THREE.CanvasTexture(k); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.encoding = THREE.sRGBEncoding; t.anisotropy = 8; return t;
}
const holz = holzTextur();
const STOFF = {
  weiss_front: [0xf1eee6, .62], holz: [0xffffff, .78], innen: [0x34373a, .8], rot: [0xc8321f, .55], grau: [0x7e8488, .7], orange: [0xd9571c, .7], diffusor: [0xe3b590, .6], probe: [0x2b2d30, .7], elfenbein: [0xe9e2cf, .8],
  glas: [0x07090b, .12], schwarz: [0x17191b, .6], platine_blau: [0x17489a, .5], platine_gruen: [0x17703f, .5], platine_schwarz: [0x202326, .5], chip: [0x101214, .5], weiss: [0xece9e2, .6], gruen: [0x3b9a58, .6],
  messing: [0xd0a24a, .35, .85], silber: [0xc4c8cb, .35, .85], stahl: [0xa9afb4, .3, .9], linse: [0x0a1020, .08, .3], led: [0xffa040, .4], zelle: [0x2f7fb5, .45], acryl: [0x2a2e31, .2], gummi: [0x16171a, .95], membran: [0xf6f6f4, .8], epdm: [0x24262a, .95]
};
function stoff(name) {
  const [f, r, m] = STOFF[name] || [0x888888, .6];
  const s = new THREE.MeshStandardMaterial({ color: f, roughness: r, metalness: m || 0, envMapIntensity: m ? .9 : .5 }); if (name === "holz") s.map = holz; s.userData = { name, farbe: f }; return s;
}
const roh = Uint8Array.from(atob(window.KD_NETZE), c => c.charCodeAt(0)).buffer; window.KD_NETZE = null;
const teile = {}; // Name -> { o, stoffe, mitte }
const schnitt = new THREE.Plane(new V3(0, -1, 0), 1e6);
for (const name in D.teile) {
  const o = new THREE.Group(); o.matrixAutoUpdate = false; o.visible = false; welt.add(o);
  const stoffe = [], deckel = [];
  D.teile[name].netze.forEach(([st, nv, ni, ab]) => {
    const p = new Int16Array(roh, ab, nv * 3), nb = ab + nv * 6 + (nv * 6 % 4 ? 2 : 0), n = new Int8Array(roh, nb, nv * 4), f = new Uint32Array(roh, nb + nv * 4, ni);
    const g = new THREE.BufferGeometry(), pos = new Float32Array(nv * 3), nor = new Float32Array(nv * 3), uv = new Float32Array(nv * 2);
    for (let i = 0; i < nv; i++) {
      const x = pos[3 * i] = p[3 * i] / 100, y = pos[3 * i + 1] = p[3 * i + 1] / 100, z = pos[3 * i + 2] = p[3 * i + 2] / 100;
      const a = Math.abs(nor[3 * i] = n[4 * i] / 127), b = Math.abs(nor[3 * i + 1] = n[4 * i + 1] / 127), c = Math.abs(nor[3 * i + 2] = n[4 * i + 2] / 127);
      const q = a > b && a > c ? [y, z] : c > b ? [x, y] : [x, z]; uv[2 * i] = q[0] / 260; uv[2 * i + 1] = q[1] / 130;
    }
    g.setAttribute("position", new THREE.BufferAttribute(pos, 3)); g.setAttribute("normal", new THREE.BufferAttribute(nor, 3)); g.setAttribute("uv", new THREE.BufferAttribute(uv, 2)); g.setIndex(new THREE.BufferAttribute(f, 1));
    const m = stoff(st), me = new THREE.Mesh(g, m); me.castShadow = me.receiveShadow = true; o.add(me); stoffe.push(m);
    /* Rückseiten einfarbig: sieht beim Drucken aus wie die gefüllte Schicht */
    const dm = new THREE.MeshBasicMaterial({ side: THREE.BackSide, clippingPlanes: [schnitt] }), de = new THREE.Mesh(g, dm); de.visible = false; o.add(de); deckel.push(de);
  });
  teile[name] = { o, stoffe, deckel, mitte: new V3(...D.teile[name].mitte), deck: 1 };
}
const quader = (w, d, h, x, y, z, f, r, ziel, m) => { const o = new THREE.Mesh(new THREE.BoxGeometry(w, d, h), new THREE.MeshStandardMaterial({ color: f, roughness: r == null ? .6 : r, metalness: m || 0, envMapIntensity: .5 })); o.position.set(x, y, z); o.castShadow = o.receiveShadow = true; ziel.add(o); return o; };

/* Tischfläche nur als Schatten */
const tisch = new THREE.Mesh(new THREE.PlaneGeometry(9000, 9000), new THREE.ShadowMaterial({ opacity: .28 })); tisch.receiveShadow = true; welt.add(tisch);

/* Bildschirm */
const TH = 75 * Math.PI / 180, C = Math.cos(TH), SI = Math.sin(TH);
const anFront = (x, s, t) => new V3(x, -52.5 + s * C + t * SI, s * SI - t * C);
function bildTextur() {
  const k = document.createElement("canvas"); k.width = 1280; k.height = 800; const x = k.getContext("2d");
  const g = x.createLinearGradient(0, 0, 0, 800); g.addColorStop(0, "#2f5d78"); g.addColorStop(.55, "#c98a5e"); g.addColorStop(1, "#30363a"); x.fillStyle = g; x.fillRect(0, 0, 1280, 800);
  x.fillStyle = "#273038"; x.beginPath(); x.moveTo(0, 560); x.bezierCurveTo(260, 470, 460, 600, 700, 530); x.bezierCurveTo(930, 460, 1100, 560, 1280, 500); x.lineTo(1280, 800); x.lineTo(0, 800); x.fill();
  x.fillStyle = "#ffe2b0"; x.beginPath(); x.arc(1010, 330, 54, 0, 7); x.fill();
  x.fillStyle = "#fff"; x.font = "300 220px 'Schibsted Grotesk', 'Helvetica Neue', sans-serif"; x.fillText("16:45", 84, 280);
  x.font = "400 48px 'Schibsted Grotesk', 'Helvetica Neue', sans-serif"; x.fillText("Dienstag, 22. Dezember", 96, 366);
  [0, 1, 2].forEach(i => { x.fillStyle = "rgba(255,255,255,.16)"; x.fillRect(90 + i * 372, 560, 344, 170); });
  const t = new THREE.CanvasTexture(k); t.encoding = THREE.sRGBEncoding; t.anisotropy = 8; return t;
}
const schirmStoff = new THREE.MeshBasicMaterial({ map: bildTextur(), transparent: true, opacity: 0, toneMapped: false });
{
  const g = new THREE.BufferGeometry(), e = [[-86.41, -54.12], [86.41, -54.12], [86.41, 54.12], [-86.41, 54.12]].map(([u, v]) => anFront(-16.3 + u, 69 + v, .94));
  g.setFromPoints(e); g.setAttribute("uv", new THREE.Float32BufferAttribute([0, 0, 1, 0, 1, 1, 0, 1], 2)); g.setIndex([0, 1, 2, 0, 2, 3]);
  teile.display.o.add(new THREE.Mesh(g, schirmStoff));
}
/* Skala: dunkle Striche in den Rillen des Diffusors, dazu der Zeiger */
const strichStoff = new THREE.MeshBasicMaterial({ color: 0x5a4a3e, toneMapped: false });
const zeigerStoff = new THREE.MeshBasicMaterial({ color: 0xd2400f, transparent: true, opacity: 0, toneMapped: false });
{
  const [sx, ss] = D.skala, feld = (x0, x1, s, halb, t, stoff) => {
    const g = new THREE.BufferGeometry(); g.setFromPoints([[x0, -halb], [x1, -halb], [x1, halb], [x0, halb]].map(([u, w]) => anFront(sx + u, s + w, t)));
    g.setIndex([0, 1, 2, 0, 2, 3]); teile.diffusor.o.add(new THREE.Mesh(g, stoff));
  };
  for (let n = 0; n < 10; n++) feld(-4.3, (n % 3 ? 2.8 : 4.6) - 4.3, ss - 27 + n * 6, .25, .36, strichStoff);
  feld(-4.2, 4.2, ss + 10.5, .5, .34, zeigerStoff);
}
if (document.fonts) document.fonts.load("300 200px 'Schibsted Grotesk'").then(() => { schirmStoff.map = bildTextur(); schirmStoff.needsUpdate = true; zeichne(); }, () => {});

/* Drucker, dem A1 nachempfunden: Bett fährt in y, Kopf in x, Balken in z */
const drucker = new THREE.Group(); welt.add(drucker);
quader(300, 330, 34, 0, 10, -62, 0xb9bfc2, .5, drucker); quader(70, 390, 26, 0, 10, -36, 0x3a3f43, .6, drucker);
[-1, 1].forEach(s => { quader(26, 40, 440, s * 205, 62, 141, 0xc6cbce, .45, drucker); quader(110, 60, 30, s * 165, 62, -64, 0xb9bfc2, .5, drucker); });
quader(436, 30, 22, 0, 62, 366, 0xc6cbce, .45, drucker);
const bett = new THREE.Group(), balken = new THREE.Group(), kopf = new THREE.Group(); drucker.add(bett, balken); balken.add(kopf);
quader(262, 262, 8, 0, 0, -12, 0x2a2d30, .7, bett);
{
  const k = document.createElement("canvas"); k.width = k.height = 1024; const x = k.getContext("2d"); x.fillStyle = "#8d7442"; x.fillRect(0, 0, 1024, 1024);
  for (let i = 0; i < 26000; i++) { x.fillStyle = `rgba(${Math.random() < .5 ? "40,28,8" : "255,226,150"},.12)`; x.fillRect(Math.random() * 1024, Math.random() * 1024, 2, 2); }
  x.strokeStyle = "rgba(30,20,5,.28)"; x.lineWidth = 1.5; for (let i = 0; i <= 256; i += 32) { x.beginPath(); x.moveTo(i * 4, 0); x.lineTo(i * 4, 1024); x.moveTo(0, i * 4); x.lineTo(1024, i * 4); x.stroke(); }
  const t = new THREE.CanvasTexture(k); t.encoding = THREE.sRGBEncoding; t.anisotropy = 8;
  const o = new THREE.Mesh(new THREE.BoxGeometry(256, 256, 8), new THREE.MeshStandardMaterial({ map: t, roughness: .75, metalness: .25, envMapIntensity: .5 })); o.position.z = -4; o.receiveShadow = true; bett.add(o);
}
quader(400, 22, 24, 0, 44, 58, 0x8f979c, .4, balken);
quader(46, 40, 62, 0, 14, 52, 0xe4e6e6, .45, kopf); quader(47, 8, 26, 0, -7, 58, 0x33383c, .5, kopf);
{ const d = new THREE.Mesh(new THREE.ConeGeometry(7, 14, 20), new THREE.MeshStandardMaterial({ color: 0xd0a24a, roughness: .35, metalness: .85 })); d.rotation.x = -Math.PI / 2; d.position.z = 7.4; kopf.add(d); quader(18, 18, 9, 0, 0, 17, 0x6c7378, .5, kopf); }

/* Arbeitsmatte */
const matte = quader(1, 1, 2, 0, 0, -1.1, 0x35565a, .95, welt); matte.castShadow = false;

/* Kabel in Gerätekoordinaten, Wege nur angedeutet */
const kabel = new THREE.Group(); kabel.matrixAutoUpdate = false; welt.add(kabel);
const [kx, ky, kz] = D.kern, dm = (-105.86 + 78.7) / 2, KABEL = [];
function strang(punkte, r, f, breit) {
  const kurve = new THREE.CatmullRomCurve3(punkte, false, "centripetal"), g = new THREE.BufferGeometry(), N = 60, pos = [], idx = [];
  if (breit) { // Flachband: quer liegt immer breit[0..2]
    const b = new V3(...breit).multiplyScalar(r / 2);
    for (let i = 0; i <= N; i++) { const p = kurve.getPointAt(i / N); pos.push(p.x - b.x, p.y - b.y, p.z - b.z, p.x + b.x, p.y + b.y, p.z + b.z); if (i) { const a = 2 * i - 2; idx.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); } }
    g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
  }
  const geo = breit ? g : new THREE.TubeGeometry(kurve, N, r, 8), o = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: f, roughness: .55, side: THREE.DoubleSide })); o.castShadow = true; kabel.add(o);
  KABEL.push({ geo, voll: geo.index.count, laenge: kurve.getLength() });
}
const v = (x, y, z) => new V3(x, y, z);
strang([anFront(dm - 49.5, 69, 12), anFront(dm - 45, 92, 17), v(-46, -16, 104), v(-34, 2, 99), v(-28, 6, 82)], 11, 0xb5642d, [1, 0, 0]);
strang([anFront(-16.3, 127, 12), anFront(-16.3, 116, 16), v(-14, -9, 101), v(-8, -3, 98), v(-6, -2, 82)], 11, 0xb5642d, [1, 0, 0]);
strang([v(-15.6, 25, 140.3), v(-15.6, 32, 140), v(-22, 36, 128), v(-48, 32, 100), v(kx - 1.6, ky, kz + 34), v(kx - 1.6, ky, kz + 18)], 12.85, 0xdcdcd8, [.35, .94, 0]);
strang([v(-86, 6, 60), v(-66, 4, 58), v(-61, 2, 54), v(kx - 5, ky - 18, kz)], 1.2, 0xc0301f);
strang([v(86, 6, 60), v(62, -4, 74), v(52, -6, 101), v(-20, -4, 101), v(-52, -2, 98), v(-61, 0, 60), v(kx - 5, ky - 19, kz - 3)], 1.2, 0x202225);
strang([v(kx - 3, ky + 17, kz), v(-63, 42, 60), v(-60, 43, 92), v(-20, 40, 101), v(40, 34, 104), v(54, 22, 98), v(44, 12, 86)], 2, 0x16181a);
strang([anFront(dm - 44, 28, 13), v(-60, -24, 60), v(-52, -14, 98), v(-38, 36, 88), v(-34, 43, 82)], 1.1, 0xe0b52c);
strang([v(SPALTE(), anFront(93, 47, 16).y, anFront(93, 47, 16).z), v(70, -14, 66), v(56, -8, 100), v(10, 42, 98), v(-10, 43, 82)], 1.5, 0x5a7f9c);
strang([v(61, 17, 25), v(61, 8, 29), v(58, 6, 44), v(56, 22, 57), v(52, 36, 59.5), v(45, 37.5, 59.5)], 2, 0xe8e8e4);
function SPALTE() { return 93; }

/* Küche */
const kueche = new THREE.Group(); welt.add(kueche);
quader(2700, 1000, 40, -640, -280, -23.5, 0xb9b2a5, .55, kueche); quader(2620, 920, 500, -640, -280, -293, 0x7d8688, .8, kueche);
quader(900, 520, 5, -867.5, -388, -1, 0x0c0e10, .12, kueche);
[[-1110, -260, 90], [-1110, -520, 75], [-867, -390, 120], [-625, -260, 75], [-625, -520, 90]].forEach(([x, y, r]) => { const o = new THREE.Mesh(new THREE.RingGeometry(r - 2, r, 64), new THREE.MeshBasicMaterial({ color: 0x9aa3a8 })); o.position.set(x, y, 2); kueche.add(o); });
const faecher = new THREE.Mesh(new THREE.CircleGeometry(1500, 64, -Math.PI / 2 - 51 * Math.PI / 180, 102 * Math.PI / 180), new THREE.MeshBasicMaterial({ color: 0xffb257, transparent: true, opacity: .0, side: THREE.DoubleSide, depthWrite: false })); faecher.position.set(-16, -22, 134); kueche.add(faecher);
const strahlen = [41, 54].map((g, i) => { const w = g * Math.PI / 180, l = 1300, o = new THREE.Line(new THREE.BufferGeometry().setFromPoints([v(-16, -22, 134), v(-16 - Math.sin(w) * l, -22 - Math.cos(w) * l, 134)]), new THREE.LineBasicMaterial({ color: i ? 0x9a2a08 : 0x17693f })); kueche.add(o); return o; });
{ const o = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3([v(61, 50, 29), v(66, 90, 24), v(120, 140, -.5), v(330, 200, -.5), v(700, 215, -.5)]), 60, 2.4, 8), new THREE.MeshStandardMaterial({ color: 0x2a2d30, roughness: .7 })); o.castShadow = true; kueche.add(o); }

/* ---------- Wege aus der geprüften Montageliste ---------- */
const WEG = {}, GRUPPE = { front: "front", oben: "oben", seite_l: "seite_l", seite_r: "seite_r", chassis: "chassis", rueckdeckel: "rueckdeckel" }, FUEGT = {};
D.schritte.forEach(([ziel, zug]) => {
  if (ziel[0] === "+") { const [q, z] = ziel.slice(1).split(">"); FUEGT[q] = { ziel: z, weg: zug }; }
  else zug.forEach(([n, w]) => { WEG[n] = w; GRUPPE[n] = ziel; });
});
/* Ein Weg ist ein Versatz [x, y, z] oder eine Folge von Stationen [x, y, z, Grad], gekippt um D.dreh */
const station = ([x, y, z, grad = 0]) => { const m = verschub(x, y, z); if (grad) m.multiply(verschub(0, ...D.dreh)).multiply(new M4().makeRotationX(grad * Math.PI / 180)).multiply(verschub(0, -D.dreh[0], -D.dreh[1])); return m; };
function unterwegs(weg, p) {
  const st = Array.isArray(weg[0]) ? [...weg, [0, 0, 0, 0]] : [weg, [0, 0, 0]], l = st.slice(1).map((b, i) => Math.max(20, Math.hypot(...[0, 1, 2].map(k => b[k] - st[i][k])) + 5 * Math.abs((b[3] || 0) - (st[i][3] || 0))));
  let w = p * l.reduce((a, b) => a + b, 0), i = 0; while (i < l.length - 1 && w > l[i]) w -= l[i++];
  const t = Math.min(1, w / l[i]); return station(st[i].map((a, k) => a + ((st[i + 1][k] || 0) - a) * t));
}
const ANKUNFT = {}; // Teil oder +Gruppe -> [Schritt, von, bis]
S.forEach((s, i) => (s.zuege || []).forEach(([n, a, b]) => ANKUNFT[n] = [i, a, b]));
const kabelSchritt = S.findIndex(s => s.kabel);

const lage = (platte, name, x, y) => { const t = D.platten[platte].teile.find(t => t.teil === name), m = new M4().fromArray(t.m); m.elements[12] += x; m.elements[13] += y; return m; };
const LIEGT = { front: lage("front", "front", 0, 0), oben: lage("holz2", "oben", 0, -74), seite_l: lage("holz1", "seite_l", -32, 0), seite_r: lage("holz1", "seite_r", 32, 0), chassis: lage("chassis", "chassis", 0, 0), rueckdeckel: lage("holz2", "rueckdeckel", 0, 42) };
const TISCH = { front: lage("front", "front", -128, 0), oben: lage("holz2", "oben", -128, -74 - 122), seite_l: lage("holz1", "seite_l", 58 + 52, 0), seite_r: lage("holz1", "seite_r", 170 - 58, 0), chassis: lage("chassis", "chassis", 111, -120), rueckdeckel: lage("holz2", "rueckdeckel", -128, 42 + 160) };
const STEHT = verschub(0, 0, 4);
function zwischen(a, b, t, bogen) {
  const pa = new V3(), qa = new THREE.Quaternion(), sa = new V3(), pb = new V3(), qb = new THREE.Quaternion(), sb = new V3(); a.decompose(pa, qa, sa); b.decompose(pb, qb, sb);
  const m = new V3(0, 0, 72), ma = m.clone().applyMatrix4(a), mb = m.clone().applyMatrix4(b), q = qa.slerp(qb, t), mm = ma.lerp(mb, t); mm.z += Math.sin(Math.PI * t) * bogen;
  return new M4().compose(mm.sub(m.clone().applyQuaternion(q)), q, new V3(1, 1, 1));
}
const ZERLEGT = { front: [0, -170, 0], knopf_lautstaerke: [0, -250, 0], knopf_einaus: [0, -250, 0], display: [0, -110, 0], halter: [0, -55, 0], kamera: [0, -85, 25], diffusor: [0, -140, 0], ledstreifen: [0, -118, 0], drehgeber: [0, -125, 0], taster: [0, -125, 0], statusled: [0, -125, 0],
  seite_l: [-170, 0, 0], lautsprecher_l: [-120, 0, 0], kammer_l: [-62, 0, 0], seite_r: [170, 0, 0], lautsprecher_r: [120, 0, 0], kammer_r: [62, 0, 0], oben: [0, 0, 150], membranen: [0, 0, 124], dichtungen: [0, 0, 112], mikrofonleiste: [0, 0, 92], buegel: [0, 0, 62],
  boden: [0, 0, -95], sockel: [0, 0, -125], fuesse: [0, 0, -140], chassis: [0, 130, 0], stapel: [0, 130, 18], kernplatine: [-45, 130, 0], rueckdeckel: [0, 250, 0], rueckstoff: [0, 234, 0], usbbuchse: [0, 218, 0], usbklammer: [0, 196, 0] };
const HUELLE = new Set(["front", "seite_l", "seite_r", "oben", "rueckdeckel", "boden", "kammer_l", "kammer_r"]);

/* ---------- Zustand zur Zeit T ---------- */
let T = 0, laeuft = false, tempo = 1, roentgen = false, schritt = -1;
const dreh = { az: 0, el: 0, zoom: 1 };
const deckkraft = (t, a) => { if (t.deck === a) return; t.deck = a; t.stoffe.forEach(m => { m.transparent = a < 1; m.opacity = a; m.depthWrite = a > .5; m.needsUpdate = true; }); t.o.children.forEach(c => { if (c.castShadow !== undefined && c.material !== schirmStoff && c.material !== zeigerStoff && c.material !== strichStoff) c.castShadow = a > .5; }); };
function zeige(n, m, a = 1) { const t = teile[n]; t.o.visible = a > .01; t.o.matrix.copy(m); deckkraft(t, a); }
function faerbe(t, f) { t.stoffe.forEach(m => { const druck = f && m.userData.name !== "messing"; m.color.setHex(druck ? FILAMENT[f] : m.userData.farbe); const k = f ? f === "holz" : m.userData.name === "holz"; if (!!m.map !== k) { m.map = k ? holz : null; m.needsUpdate = true; } }); }
let schnittAn = null;
function schneide(an) { if (schnittAn === an) return; schnittAn = an; for (const n in teile) { const t = teile[n]; t.stoffe.forEach(m => { m.clippingPlanes = an ? [schnitt] : null; m.clipShadows = an; m.needsUpdate = true; }); t.deckel.forEach(d => d.visible = an); } }

let marken = [];
function neuerSchritt(i) {
  schritt = i; const s = S[i]; tafel(s);
  S.forEach((x, j) => x.knopf.classList.toggle("an", j === i)); kapitel.forEach((k, j) => k.knopf.classList.toggle("an", j === s.k));
  const li = $("#liste"); if (li.scrollHeight > li.clientHeight + 4) { const o = s.knopf.offsetTop - li.offsetTop; if (o < li.scrollTop + 40 || o > li.scrollTop + li.clientHeight - 70) li.scrollTop = o - li.clientHeight / 2; }
  dreh.az = dreh.el = 0; dreh.zoom = 1;
  $("#marken").textContent = "";
  marken = (s.art === "kueche" ? [["Herdmitte, 41°", v(-867, -1000, 134)], ["linkes Ende, 54°", v(-1180, -870, 134)], ["Küchen-Display", v(0, 0, 175)], ["Esstisch", v(-300, 330, 0)]] : (s.marken || []).map(([n, t]) => [t, n])).map(([t, ort]) => { const el = document.createElement("span"); el.textContent = t; $("#marken").append(el); return { el, ort }; });
  schneide(s.art === "druck");
  for (const n in teile) faerbe(teile[n], s.art === "druck" ? s.farbe : null);
}

function stelle(s, i, u) {
  for (const n in teile) teile[n].o.visible = false;
  drucker.visible = s.art === "druck"; matte.visible = s.art === "bau"; kabel.visible = false; kueche.visible = s.art === "kueche";
  tisch.visible = s.art !== "kueche"; tisch.position.z = s.art === "druck" ? -80 : s.art === "zerlegt" ? -130 : 0;
  let an = 0;
  if (s.art === "druck") {
    const pl = D.platten[s.platte], h = weich(anteil(u, .06, .86)) * .35 + anteil(u, .06, .86) * .65, z = pl.hoehe * h, ab = weich(anteil(u, .86, .97));
    const nr = Math.floor(h * 13 * pl.teile.length) % pl.teile.length, t = pl.teile[nr], druckt = u > .06 && u < .86 && !ruhig;
    const mx = (pl.teile[nr].m[12] || 0), w = h * 95;
    const kopfX = druckt ? mitteX(t) + Math.sin(w * 2.1) * t.mass[0] * .42 : mx * 0 - 150 * (u >= .86 ? ab : 1 - weich(anteil(u, 0, .06)));
    const bettY = druckt ? klemm(-(mitteY(t) + Math.sin(w * 1.27) * t.mass[1] * .38), -105, 105) : u >= .86 ? -70 * ab : 0;
    balken.position.z = z + 1 + ab * 90; kopf.position.x = kopfX; bett.position.y = bettY;
    schnitt.constant = u >= .9 ? 1e6 : z + .02;
    if (u > .06) pl.teile.forEach(t => { const m = new M4().fromArray(t.m); zeige(t.teil, verschub(0, bettY, 0).multiply(m)); teile[t.teil].deckel.forEach(d => d.material.color.setHex(s.farbe === "holz" ? 0x9a6c43 : FILAMENT[s.farbe]).multiplyScalar(.82)); });
  } else if (s.art === "zerlegt") {
    for (const n in ZERLEGT) zeige(n, verschub(...ZERLEGT[n]));
    ["front", "oben", "chassis", "rueckdeckel"].forEach(h => zeige("eins_" + h, verschub(...ZERLEGT[h]))); zeige("eins_rueckdeckel_usb", verschub(...ZERLEGT.rueckdeckel)); ["l", "r"].forEach(q => ["unten", "kammer"].forEach(k => zeige(`eins_seite_${q}_${k}`, verschub(...ZERLEGT["seite_" + q]))));
  } else {
    const fertig = s.art !== "bau", basis = g => fertig ? STEHT : s.anordnung === "tisch" ? TISCH[g] : s.aufrichten ? zwischen(LIEGT[g], STEHT, weich(anteil(u, ...s.aufrichten)), 60) : LIEGT[g];
    for (const n in GRUPPE) {
      const a = ANKUNFT[n]; if (a && a[0] > i) continue;
      let g = GRUPPE[n], da = 1; const m = new M4();
      if (a && a[0] === i) { da = u < a[1] ? 0 : Math.min(1, (u - a[1]) / .04); m.multiply(unterwegs(WEG[n], weich(anteil(u, a[1], a[2])))); }
      /* Baugruppen stecken ineinander: Seite in der Haube, Haube auf der Front */
      for (let f, fa; (f = FUEGT[g]) && (fa = ANKUNFT["+" + g])[0] <= i; g = f.ziel)
        if (fa[0] === i) { da = Math.min(da, u < fa[1] ? 0 : Math.min(1, (u - fa[1]) / .04)); m.premultiply(unterwegs(f.weg, weich(anteil(u, fa[1], fa[2])))); }
      if (!fertig && !s.zeigt.includes(g)) continue;
      if (s.ghost && s.ghost.includes(n)) da = Math.min(da, 1 - .86 * weich(anteil(u, 0, .08)));
      if (roentgen && HUELLE.has(n)) da = Math.min(da, .14);
      zeige(n, basis(g).clone().multiply(m), da);
    }
    if (fertig || i >= kabelSchritt && s.zeigt.includes("front")) {
      kabel.visible = true; kabel.matrix.copy(basis("front"));
      const w = s.kabel ? anteil(u, ...s.kabel) * (KABEL.length - 1) : KABEL.length;
      /* das letzte Kabel hängt am Rückdeckel und kommt erst mit ihm */
      const [ri, , rb] = ANKUNFT["+rueckdeckel"], zu = fertig || i > ri || i === ri && u >= rb;
      KABEL.forEach((k, j) => k.geo.setDrawRange(0, j === KABEL.length - 1 && !zu ? 0 : Math.floor(k.voll * weich(w - j) / 6) * 6));
    }
    if (s.art === "fertig") an = weich(anteil(u, .12, .4)); if (s.art === "kueche") an = 1;
    const gross = s.anordnung === "tisch" ? [560, 460, 0, 18] : s.zeigt && s.zeigt[0] === "front" ? [430, 330, 0, 0] : [360, 250, 0, 0]; matte.scale.set(gross[0], gross[1], 1); matte.position.x = gross[2]; matte.position.y = gross[3];
  }
  schirmStoff.opacity = an; zeigerStoff.opacity = an; teile.diffusor.stoffe[0].emissive.setHex(0xff8a3c); teile.diffusor.stoffe[0].emissiveIntensity = an * .22;
  teile.statusled.stoffe.forEach(m => { m.emissive.setHex(m.userData.name === "led" ? 0xff6a10 : 0); m.emissiveIntensity = an * 1.6; });
  if (s.art === "kueche") { const f = weich(anteil(u, .15, .5)); faecher.material.opacity = .3 * f; faecher.scale.setScalar(.05 + .95 * f); strahlen.forEach(l => l.visible = u > .5); }
}
const mitteX = t => { const m = teile[t.teil].mitte.clone().applyMatrix4(new M4().fromArray(t.m)); return m.x; };
const mitteY = t => { const m = teile[t.teil].mitte.clone().applyMatrix4(new M4().fromArray(t.m)); return m.y; };

const auge = new V3(), ziel = new V3(), p3 = new V3();
let seiten = 1.4;
function zeichne() {
  let i = S.length - 1; while (i && S[i].von > T + 1e-6) i--;
  const s = S[i], u = klemm((T - s.von) / s.dauer, 0, 1);
  if (i !== schritt) neuerSchritt(i);
  stelle(s, i, u);
  /* Kamerafahrt vom vorigen Schritt her, über den kürzeren Weg */
  const a = (i ? S[i - 1] : s).blick, b = s.blick, k = ruhig ? 1 : weich(anteil(u, 0, Math.min(.35, 1.6 / s.dauer)));
  const daz = ((b[0] - a[0]) % 360 + 540) % 360 - 180, w = [0, 1, 2, 3, 4, 5].map(j => j ? a[j] + (b[j] - a[j]) * k : a[0] + daz * k);
  if (s.art === "fertig" && !ruhig) w[0] += (u - .5) * 22 * k;
  const az = (w[0] + dreh.az) * Math.PI / 180, el = klemm(w[1] + dreh.el, -12, 88) * Math.PI / 180, d = w[2] * dreh.zoom * Math.max(1, 1.28 / seiten);
  ziel.set(w[3], w[5], -w[4]); auge.set(Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el)).multiplyScalar(d).add(ziel);
  kamera.position.copy(auge); kamera.lookAt(ziel);
  const r = s.art === "kueche" ? 1500 : s.art === "zerlegt" ? 480 : 380; sonne.target.position.copy(ziel); sonne.position.copy(ziel).add(p3.set(-.55 * r, 1.5 * r, .8 * r));
  const sc = sonne.shadow.camera; if (sc.right !== r) { sc.left = sc.bottom = -r; sc.right = sc.top = r; sc.near = 1; sc.far = r * 4.5; sc.updateProjectionMatrix(); }
  renderer.render(szene, kamera);
  const bw = buehne.clientWidth, bh = buehne.clientHeight, belegt = [];
  marken.forEach(m => {
    let sicht = true;
    if (typeof m.ort === "string") { const t = teile[m.ort]; sicht = t.o.visible && t.deck > .5; p3.copy(t.mitte).applyMatrix4(t.o.matrix); } else p3.copy(m.ort);
    welt.localToWorld(p3); p3.project(kamera);
    const mb = m.el.offsetWidth, x = klemm((p3.x * .5 + .5) * bw - mb / 2, 8, bw - mb - 8); let y = klemm((-p3.y * .5 + .5) * bh - 12, 70, bh - 70);
    if (sicht) { belegt.forEach(q => { if (Math.abs(q.y - y) < 27 && x < q.x + q.b + 6 && q.x < x + mb + 6) y = q.y + 28; }); belegt.push({ x, y, b: mb }); }
    m.el.style.transform = `translate(${Math.round(x)}px,${Math.round(y)}px)`; m.el.style.visibility = sicht ? "visible" : "hidden";
  });
  regler.value = T; regler.setAttribute("aria-valuetext", s.titel);
}

/* ---------- Bedienung ---------- */
const buehne = $("#buehne"); let letzte = 0, wartet = false;
const bitte = () => { if (!wartet && !laeuft) { wartet = true; requestAnimationFrame(() => { wartet = false; zeichne(); }); } };
function bild(jetzt) { if (!laeuft) return; T += Math.min(.1, (jetzt - letzte) / 1000) * tempo; letzte = jetzt; if (T >= ende) { T = ende; spiele(false); } zeichne(); if (laeuft) requestAnimationFrame(bild); }
function spiele(an) {
  if (an && T >= ende - .01) T = 0; const neu = an && !laeuft; laeuft = an;
  $("#spielform").setAttribute("d", an ? "M3.500 2h4v14h-4zM10.500 2h4v14h-4z" : "M4 1.500v15L16.500 9z"); $("#spiel").setAttribute("aria-label", an ? "Anhalten" : "Abspielen");
  if (neu) { letzte = performance.now(); requestAnimationFrame(bild); }
}
/* Angehalten springt die Anzeige ans Ende des Schritts, sonst sähe man nur ein leeres Bett */
function springe(i) { i = klemm(i, 0, S.length - 1); T = laeuft ? S[i].von + .001 : S[i].von + S[i].dauer * .97; if (!laeuft) bitte(); }
$("#spiel").onclick = () => { if (!laeuft && T > 0 && T < ende - .1 && (T - S[schritt].von) / S[schritt].dauer > .96) T = S[schritt].von; spiele(!laeuft); };
$("#vor").onclick = () => springe(schritt - 1); $("#nach").onclick = () => springe(schritt + 1);
regler.addEventListener("input", () => { spiele(false); T = +regler.value; bitte(); });
regler.addEventListener("keydown", e => { const r = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1 }[e.key]; if (r) { e.preventDefault(); springe(schritt + r); } });
$("#tempo").onclick = e => { tempo = { 1: 2, 2: 4, 4: 1 }[tempo]; e.currentTarget.textContent = tempo + "×"; };
$("#roentgen").onclick = e => { roentgen = !roentgen; e.currentTarget.setAttribute("aria-pressed", roentgen); bitte(); };
$("#blick").onclick = () => { dreh.az = dreh.el = 0; dreh.zoom = 1; bitte(); };
addEventListener("keydown", e => { if (/INPUT|BUTTON|A/.test(e.target.tagName)) return; if (e.key === " ") { e.preventDefault(); $("#spiel").click(); } else if (e.key === "ArrowRight") springe(schritt + 1); else if (e.key === "ArrowLeft") springe(schritt - 1); });
const cv = $("#gl"), finger = new Map(); let spanne = 0;
const weite = () => { const [a, b] = [...finger.values()]; return Math.hypot(a.x - b.x, a.y - b.y); };
cv.addEventListener("pointerdown", e => { finger.set(e.pointerId, { x: e.clientX, y: e.clientY }); cv.setPointerCapture(e.pointerId); if (finger.size === 2) spanne = weite(); });
cv.addEventListener("pointermove", e => {
  const f = finger.get(e.pointerId); if (!f) return; const dx = e.clientX - f.x, dy = e.clientY - f.y; f.x = e.clientX; f.y = e.clientY;
  if (finger.size === 2) { const w = weite(); if (spanne && w) dreh.zoom = klemm(dreh.zoom * spanne / w, .3, 2.5); spanne = w; } else { dreh.az -= dx * .4; dreh.el += dy * .3; }
  bitte();
});
["pointerup", "pointercancel"].forEach(n => cv.addEventListener(n, e => finger.delete(e.pointerId)));
cv.addEventListener("wheel", e => { e.preventDefault(); dreh.zoom = klemm(dreh.zoom * Math.exp(e.deltaY * .0012), .3, 2.5); bitte(); }, { passive: false });
const groesse = () => { const w = buehne.clientWidth, h = buehne.clientHeight; if (!w || !h) return; renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2)); renderer.setSize(w, h, false); seiten = kamera.aspect = w / h; kamera.updateProjectionMatrix(); zeichne(); };
$("#meldung").hidden = true;
const beobachter = new ResizeObserver(groesse); beobachter.observe(buehne); groesse();
window.KD_PRUEF = { zeit: t => { spiele(false); T = t; zeichne(); }, schritte: S, kabel: KABEL.map(k => Math.round(k.laenge)), ende };
})();
