// Four Species - the 3D viewer. It plays a replay.json written by engine.py
// (or, later, a live battle). It never decides anything: it only shows ticks and events.
import * as THREE from './vendor/three.module.js';
import { humanRifleman, tidekinFish, synthHover, xenoGrey } from './models.js';

/* ------------------------------------------------------------------ replay data -> the shape the view reads */
const W = 32, H = 22;
const SEA = 0, SAND = 1, GRASS = 2, WATER = 3, ROCK = 4, TREE = 5;
const CODE = { '~': SEA, s: SAND, g: GRASS, w: WATER, r: ROCK, t: TREE };
const SPECIES = [
  { key: 'human', name: 'Human', color: '#ffc94a', hit: 'rifle' },
  { key: 'tidekin', name: 'Tidekin', color: '#3fd8ff', hit: 'bolt' },
  { key: 'synth', name: 'Synth', color: '#ff6b3d', hit: 'laser' },
  { key: 'xeno', name: 'Xeno', color: '#a8ff3e', hit: 'orb' },
];
const PU = [
  { key: 'attack', name: 'Attack +3', color: '#ff3d6e' },
  { key: 'defense', name: 'Defense +3', color: '#8fc8ff' },
  { key: 'heal', name: 'Heal +25', color: '#ff9be0' },
];
const PU_INDEX = { attack: 0, defense: 1, heal: 2 };
const ABILITY_NAME = { shield: 'Shield', medkit: 'Medkit', grenade: 'Grenade', tide: 'Tide', whirlpool: 'Whirlpool', ink: 'Ink',
  scan: 'Scan', overclock: 'Overclock', repair: 'Repair', cloak: 'Cloak', teleport: 'Teleport', blast: 'Mind blast' };

function mulberry32(a) {
  return function () {
    a |= 0; a = a + 0x6D2B79F5 | 0;
    let t = Math.imul(a ^ a >>> 15, 1 | a);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}
const lerp = (a, b, t) => a + (b - a) * t;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const ease = t => t * t * (3 - 2 * t);

// Plays a replay written by engine.py one tick at a time. It looks like the old stand-in Sim,
// so the 3D code did not have to change much. A live battle can push() ticks as they arrive.
class Replay {
  constructor(data) {
    this.data = data;
    this.map = new Uint8Array(W * H);
    data.tiles.forEach((row, y) => [...row].forEach((ch, x) => { this.map[y * W + x] = CODE[ch]; }));
    this.units = data.units.map(u => ({
      id: u.id, species: u.species, name: u.name, cls: u.cls || u.name, owner: u.owner, reserve: !!u.reserve, ability: u.ability,
      x: u.x, y: u.y, hp: u.hp, max: u.max_hp, atk: u.attack, def: u.defense, range: u.range, vision: u.vision,
      alive: true, kills: 0, flags: 0, buffUntil: -1, buffAtk: 0, buffDef: 0, shieldUntil: -1, said: 'just created', radio: '',
    }));
    this.counts = SPECIES.map((_, r) => this.units.filter(u => u.species === r).length);
    this.powerups = data.powerups.map(p => ({ id: p.id, kind: PU_INDEX[p.kind], x: p.x, y: p.y }));
    this.tick = 0; this.next = 0; this.winner = null;
    this.vis = SPECIES.map(() => new Uint8Array(W * H));
    this.seen = SPECIES.map(() => new Uint8Array(W * H));
    this.updateVision();
  }
  get done() { return this.winner != null; }
  get waiting() { return this.next >= this.data.ticks.length; }
  push(frame) { this.data.ticks.push(frame); }
  at(x, y) { return x < 0 || y < 0 || x >= W || y >= H ? SEA : this.map[y * W + x]; }
  updateVision() {
    this.vis.forEach(v => v.fill(0));
    for (const u of this.units) if (u.alive) {
      const R = u.flags & 16 ? 1 : u.vision;
      for (let y = Math.max(0, u.y - R); y <= Math.min(H - 1, u.y + R); y++)
        for (let x = Math.max(0, u.x - R); x <= Math.min(W - 1, u.x + R); x++)
          if ((x - u.x) ** 2 + (y - u.y) ** 2 <= R * R + 1) { this.vis[u.species][y * W + x] = 1; this.seen[u.species][y * W + x] = 1; }
    }
  }
  step() {
    if (this.waiting || this.done) return [];
    const fr = this.data.ticks[this.next++], ev = [];
    this.tick = fr.t; this.borderInfo = fr.border || null;
    for (const e of fr.ev) {
      const u = this.units[e.u];
      switch (e.e) {
        case 'move': case 'teleport': case 'pull':
          ev.push({ type: e.e, u: e.u, fx: u.x, fy: u.y, x: e.x, y: e.y }); u.x = e.x; u.y = e.y; break;
        case 'attack': ev.push({ type: 'attack', u: e.u, t: e.t, kind: SPECIES[u.species].hit, dmg: e.dmg }); break;
        case 'hurt': ev.push(e.cause === 'drain' ? { type: 'drain', u: e.u } : { type: 'hurt', u: e.u, dmg: e.dmg, cause: e.cause, by: e.by }); break;
        case 'heal': ev.push({ type: 'heal', u: e.u, hp: e.hp, cause: e.cause }); break;
        case 'death':
          u.alive = false; u.hp = 0;
          if (e.by != null && e.by !== e.u) this.units[e.by].kills++;
          ev.push({ type: 'death', u: e.u, by: e.by }); break;
        case 'pickup': {
          const i = this.powerups.findIndex(p => p.id === e.p);
          if (i >= 0) this.powerups.splice(i, 1);
          ev.push({ type: 'pickup', u: e.u, p: e.p, kind: PU_INDEX[e.kind] }); break;
        }
        case 'spawn': this.powerups.push({ id: e.p, kind: PU_INDEX[e.kind], x: e.x, y: e.y }); ev.push({ type: 'spawn', p: e.p }); break;
        case 'use': ev.push({ type: 'use', u: e.u, name: e.name, t: e.t }); break;
        case 'tile': this.map[e.y * W + e.x] = CODE[e.k]; ev.push({ type: 'tile', x: e.x, y: e.y }); break;
        case 'win': this.winner = e.species; ev.push({ type: 'win', species: e.species }); break;
      }
    }
    const alive = new Set();
    for (const [id, x, y, hp, fl] of fr.u) {
      const u = this.units[id]; alive.add(id);
      u.x = x; u.y = y; u.hp = hp; u.flags = fl;
      u.shieldUntil = fl & 1 ? this.tick : -1;
      u.buffUntil = fl & 6 ? this.tick + 1 : -1; u.buffAtk = fl & 2 ? 3 : 0; u.buffDef = fl & 4 ? 3 : 0;
    }
    for (const u of this.units) if (u.alive && !alive.has(u.id)) u.alive = false;
    for (const [id, text] of Object.entries(fr.said || {})) this.units[+id].said = text;
    for (const u of this.units) u.radio = '';
    for (const [r, name, msg] of fr.radio || []) { const u = this.units.find(q => q.species === r && q.name === name); if (u) u.radio = msg; }
    this.updateVision();
    return ev;
  }
}

/* ------------------------------------------------------------------ 3D view */
const canvas = document.getElementById('scene');
let renderer;
try {
  renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: /shot/.test(location.search) });
} catch (err) {   // no WebGL (old laptop, graphics switched off): say so instead of a blank page
  showLoad('This browser cannot show 3D (WebGL is off or not supported). Try Chrome or Firefox, or update the ' +
           'graphics driver. Your battle still ran: the report in Thonny shows how your warrior did.');
  throw err;
}
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 200);
{
  const c = document.createElement('canvas'); c.width = 4; c.height = 256;
  const g = c.getContext('2d'), gr = g.createLinearGradient(0, 0, 0, 256);
  gr.addColorStop(0, '#173a6b'); gr.addColorStop(0.55, '#4f8fc0'); gr.addColorStop(1, '#f3c98b');
  g.fillStyle = gr; g.fillRect(0, 0, 4, 256);
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace; scene.background = tex;
}
scene.fog = new THREE.Fog('#a9c2d6', 38, 95);
scene.add(new THREE.HemisphereLight('#cfe6ff', '#4a5a3a', 1.35));
const sun = new THREE.DirectionalLight('#fff1d6', 2.6);
sun.position.set(14, 26, 9); sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -22, right: 22, top: 18, bottom: -18, near: 1, far: 70 });
sun.shadow.bias = -0.0006; sun.shadow.normalBias = 0.02;
scene.add(sun, sun.target);

const wx = x => x - W / 2 + 0.5, wz = y => y - H / 2 + 0.5;
const TOP = { [SAND]: 0.25, [GRASS]: 0.42, [WATER]: -0.22, [ROCK]: 0.42, [TREE]: 0.42 };
const STAND = k => k === WATER ? -0.02 : TOP[k] ?? 0.42;
const M = (color, o = {}) => new THREE.MeshStandardMaterial({ color, roughness: 0.65, metalness: 0, flatShading: true, ...o });
const glowTex = (() => {
  const c = document.createElement('canvas'); c.width = c.height = 64;
  const g = c.getContext('2d'), gr = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(0.35, 'rgba(255,255,255,.45)'); gr.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = gr; g.fillRect(0, 0, 64, 64); return new THREE.CanvasTexture(c);
})();
const ADD = o => ({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, ...o });

// ocean: one animated low-poly sheet under and around the island
const oceanGeo = new THREE.PlaneGeometry(150, 150, 110, 110); oceanGeo.rotateX(-Math.PI / 2);
const ocean = new THREE.Mesh(oceanGeo, M('#1f93b8', { roughness: 0.25, metalness: 0.05, transparent: true, opacity: 0.8 }));
ocean.receiveShadow = true; scene.add(ocean);
const seabed = new THREE.Mesh(new THREE.PlaneGeometry(150, 150).rotateX(-Math.PI / 2), M('#0d3c5c'));
seabed.position.y = -1.6; scene.add(seabed);
const oceanBase = Float32Array.from(oceanGeo.attributes.position.array);

let world = null;   // everything that belongs to one map
function buildWorld(sim) {
  if (world) { scene.remove(world.group); world.group.traverse(o => { o.geometry?.dispose?.(); }); }
  const group = new THREE.Group(), r = mulberry32(42), map = sim.map;
  const land = [];
  for (let i = 0; i < W * H; i++) if (map[i] !== SEA) land.push(i);
  const tiles = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), M('#ffffff', { roughness: 0.9 }), land.length);
  const base = [], m4 = new THREE.Matrix4(), col = new THREE.Color(), index = new Map(), jitter = [];
  land.forEach((i, n) => {
    index.set(i, n); jitter.push([(r() - 0.5) * 0.02, (r() - 0.5) * 0.06]);
    base.push(new THREE.Color()); shapeTile(tiles, base, jitter, i, n, map[i]);
  });
  tiles.receiveShadow = true; group.add(tiles);
  const decor = (geo, mat, list, fn) => {
    if (!list.length) return;
    const im = new THREE.InstancedMesh(geo, mat, list.length);
    list.forEach((i, n) => { fn(i, m4); im.setMatrixAt(n, m4); });
    im.castShadow = im.receiveShadow = true; group.add(im);
  };
  const rocks = land.filter(i => map[i] === ROCK), trees = land.filter(i => map[i] === TREE);
  const q = new THREE.Quaternion(), e = new THREE.Euler(), s = new THREE.Vector3(), p = new THREE.Vector3();
  decor(new THREE.DodecahedronGeometry(0.36, 0), M('#9097a2', { roughness: 0.95 }), rocks, (i, m) => {
    q.setFromEuler(e.set(r() * 0.5, r() * 6.3, r() * 0.5)); s.set(1.1 + r() * 0.4, 0.6 + r() * 0.9, 1.1 + r() * 0.4);
    m.compose(p.set(wx(i % W) + (r() - 0.5) * 0.15, 0.4 + 0.2 * s.y, wz((i / W) | 0)), q, s);
  });
  const tree = (geo, mat, y0, sc) => decor(geo, mat, trees, (i, m) => {
    const rr = mulberry32(i)(); q.setFromEuler(e.set(0, rr * 6.3, 0)); s.setScalar(sc * (0.85 + rr * 0.35));
    m.compose(p.set(wx(i % W) + (rr - 0.5) * 0.2, 0.42 + y0 * s.y, wz((i / W) | 0) + (rr - 0.5) * 0.2), q, s);
  });
  tree(new THREE.CylinderGeometry(0.06, 0.09, 0.4, 6), M('#7a5434'), 0.2, 1);
  tree(new THREE.ConeGeometry(0.4, 0.7, 7), M('#2f7d3b'), 0.7, 1);
  tree(new THREE.ConeGeometry(0.3, 0.55, 7), M('#3c9446'), 1.05, 1);
  // faint grid on the land, so the rules stay visible
  const pts = [];
  for (let x = 0; x <= W; x++) pts.push(new THREE.Vector3(x - W / 2, 0.435, -H / 2), new THREE.Vector3(x - W / 2, 0.435, H / 2));
  for (let y = 0; y <= H; y++) pts.push(new THREE.Vector3(-W / 2, 0.435, y - H / 2), new THREE.Vector3(W / 2, 0.435, y - H / 2));
  const grid = new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(pts),
    new THREE.LineBasicMaterial({ color: '#ffffff', transparent: true, opacity: 0.07, depthWrite: false }));
  group.add(grid);
  scene.add(group);
  world = { group, tiles, land, base, index, jitter };
}
function shapeTile(tiles, base, jitter, i, n, k) {
  const x = i % W, y = (i / W) | 0, top = TOP[k], bottom = -1.7, m4 = new THREE.Matrix4();
  m4.makeScale(1, top - bottom, 1).setPosition(wx(x), (top + bottom) / 2, wz(y));
  tiles.setMatrixAt(n, m4);
  const c = k === SAND ? '#e9d08f' : k === WATER ? '#3aa3a0' : '#74b649';
  base[n].set(c).offsetHSL(jitter[n][0], 0, jitter[n][1] - ((x + y) % 2) * 0.025);
  tiles.setColorAt(n, base[n]);
}
function setTile(x, y) {
  const i = y * W + x, n = world.index.get(i);
  if (n == null) return;
  shapeTile(world.tiles, world.base, world.jitter, i, n, sim.map[i]);
  world.tiles.instanceMatrix.needsUpdate = true; world.tiles.instanceColor.needsUpdate = true;
  burst(new THREE.Vector3(wx(x), 0.2, wz(y)), '#bff6ff', 24, 1.6, 2.2, 0.8);
}

/* ---------- the four species: the designs chosen from models.js (H1, T1, S1, X1) */
const BUILD = [humanRifleman, tidekinFish, synthHover, xenoGrey];

/* ---------- particles, projectiles, floating text */
const NP = 900, pGeo = new THREE.BufferGeometry(), pPos = new Float32Array(NP * 3), pCol = new Float32Array(NP * 3);
pGeo.setAttribute('position', new THREE.BufferAttribute(pPos, 3)); pGeo.setAttribute('color', new THREE.BufferAttribute(pCol, 3));
const parts = new THREE.Points(pGeo, new THREE.PointsMaterial({ size: 0.16, map: glowTex, vertexColors: true, ...ADD() }));
parts.frustumCulled = false; scene.add(parts);
const pv = Array.from({ length: NP }, () => ({ life: 0, max: 1, vx: 0, vy: 0, vz: 0, g: 0, c: new THREE.Color() }));
let pNext = 0;
function burst(pos, color, n = 20, speed = 2, up = 1.5, life = 0.8, g = 4) {
  const c = new THREE.Color(color);
  for (let i = 0; i < n; i++) {
    const k = pNext = (pNext + 1) % NP, p = pv[k], a = Math.random() * 6.283, s = speed * (0.3 + Math.random());
    p.life = p.max = life * (0.6 + Math.random() * 0.6); p.vx = Math.cos(a) * s; p.vz = Math.sin(a) * s; p.vy = up * (0.4 + Math.random()); p.g = g;
    p.c.copy(c); pPos[k * 3] = pos.x; pPos[k * 3 + 1] = pos.y; pPos[k * 3 + 2] = pos.z;
  }
}
function updateParticles(dt) {
  for (let k = 0; k < NP; k++) {
    const p = pv[k];
    if (p.life <= 0) { pCol[k * 3] = pCol[k * 3 + 1] = pCol[k * 3 + 2] = 0; continue; }
    p.life -= dt; p.vy -= p.g * dt;
    pPos[k * 3] += p.vx * dt; pPos[k * 3 + 1] += p.vy * dt; pPos[k * 3 + 2] += p.vz * dt;
    const f = Math.max(0, p.life / p.max);
    pCol[k * 3] = p.c.r * f; pCol[k * 3 + 1] = p.c.g * f; pCol[k * 3 + 2] = p.c.b * f;
  }
  pGeo.attributes.position.needsUpdate = pGeo.attributes.color.needsUpdate = true;
}
const fx = [];   // short-lived effects: {t0, dur, update(f), end()}
function effect(dur, update, end) { fx.push({ t0: clock, dur, update, end }); }
const labelsEl = document.getElementById('labels');
function floatText(pos, text, color) {
  const el = document.createElement('div'); el.className = 'dmg'; el.textContent = text; el.style.color = color;
  labelsEl.appendChild(el); const p = pos.clone();
  effect(950, f => { place(el, p.x, p.y + f * 0.9, p.z, f > 0.7 ? 1 - (f - 0.7) / 0.3 : 1); }, () => el.remove());
}
const tmpV = new THREE.Vector3();
function place(el, x, y, z, opacity = 1) {
  tmpV.set(x, y, z).project(camera);
  if (tmpV.z > 1 || Math.abs(tmpV.x) > 1.1 || Math.abs(tmpV.y) > 1.1) { el.style.opacity = 0; return false; }
  const sx = (tmpV.x * 0.5 + 0.5) * innerWidth, sy = (-tmpV.y * 0.5 + 0.5) * innerHeight;
  el.style.transform = `translate(${sx.toFixed(1)}px,${sy.toFixed(1)}px) translate(-50%,-100%)`; el.style.opacity = opacity;
  return true;
}

/* ---------- view state */
let sim, view = {}, puView = {}, clock = 0, last = performance.now(), paused = false, speed = 1, tickAt = 0, fog = -1;
let camMode = 'auto', follow = null, hot = [];
const tickMs = () => 900 / speed;
const fmt = (u, s = u.name) => `<b style="color:${SPECIES[u.species].color}">${esc(s)}</b>`;
const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

function unitWorld(u, x = u.x, y = u.y) { return new THREE.Vector3(wx(x), STAND(sim.at(x, y)), wz(y)); }

const RESERVE_GREY = '#9aa3a8';

function makeUnitView(u) {
  // a Reserve bot (fills an empty place) is grey, with only its ring in the species colour
  const R = SPECIES[u.species], col = u.reserve ? RESERVE_GREY : R.color, b = BUILD[u.species](col);
  const root = new THREE.Group(); root.add(b.g); b.g.scale.setScalar(1.3);
  const mats = new Set();
  b.g.traverse(o => { if (o.isMesh) { o.material = o.material.clone(); mats.add(o.material); o.userData.uid = u.id; } });
  const ring = new THREE.Mesh(new THREE.RingGeometry(0.3, 0.4, 28).rotateX(-Math.PI / 2),
    new THREE.MeshBasicMaterial({ color: R.color, transparent: true, opacity: 0.85, depthWrite: false }));
  ring.position.y = 0.02; root.add(ring);
  const aura = new THREE.Mesh(new THREE.TorusGeometry(0.42, 0.025, 6, 30).rotateX(Math.PI / 2), new THREE.MeshBasicMaterial({ ...ADD({ opacity: 0.9 }) }));
  aura.visible = false; root.add(aura);
  const bubble = new THREE.Mesh(new THREE.SphereGeometry(0.55, 18, 12), new THREE.MeshBasicMaterial({ color: '#ffd86b', ...ADD({ opacity: 0.18 }) }));
  bubble.position.y = 0.4; bubble.visible = false; root.add(bubble);
  const ink = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: '#2a1840', transparent: true, opacity: 0.95, depthWrite: false })); ink.scale.set(0.9, 0.6, 1); ink.visible = false; root.add(ink);
  const hit = new THREE.Mesh(new THREE.CylinderGeometry(0.4, 0.4, 1.1, 8), new THREE.MeshBasicMaterial({ visible: false }));
  hit.position.y = 0.5; hit.userData.uid = u.id; root.add(hit);
  const p = unitWorld(u); root.position.copy(p);
  root.rotation.y = u.species < 2 ? 0.8 : -2.3;
  scene.add(root);
  const label = document.createElement('div'); label.className = 'lbl';
  label.innerHTML = `<b style="color:${col}">${esc(u.name)}${u.reserve ? ' <em>bot</em>' : ''}</b><i><s style="background:${col}"></s></i>`;
  labelsEl.appendChild(label);
  return { u, root, b, mats: [...mats], ring, aura, bubble, ink, hit, label, bar: label.querySelector('s'),
    from: p.clone(), to: p.clone(), m0: -1e9, m1: -1e9, yaw: root.rotation.y, atk0: -1e9, atkDir: null, hit0: -1e9, dead0: 0, seed: Math.random() * 10 };
}
function makePowerupView(p) {
  const c = PU[p.kind].color, g = new THREE.Group();
  const geo = [new THREE.OctahedronGeometry(0.2), new THREE.IcosahedronGeometry(0.18), new THREE.TorusKnotGeometry(0.1, 0.04, 40, 6)][p.kind];
  const gem = new THREE.Mesh(geo, M('#ffffff', { emissive: c, emissiveIntensity: 1.6, roughness: 0.2 })); gem.castShadow = true;
  const halo = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: c, ...ADD({ opacity: 0.8 }) })); halo.scale.setScalar(1.2);
  const beam = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.2, 2.4, 12, 1, true), new THREE.MeshBasicMaterial({ color: c, ...ADD({ opacity: 0.16, side: THREE.DoubleSide }) }));
  beam.position.y = 1.2; g.add(gem, halo, beam);
  g.position.set(wx(p.x), STAND(sim.at(p.x, p.y)) + 0.45, wz(p.y)); scene.add(g);
  return { p, g, gem, beam, born: clock };
}

let replayData = null;
function reset() {
  for (const v of Object.values(view)) { scene.remove(v.root); v.label.remove(); }
  for (const v of Object.values(puView)) scene.remove(v.g);
  view = {}; puView = {}; hot = []; follow = null;
  sim = new Replay(JSON.parse(JSON.stringify(replayData)));
  buildSpeciesCards();
  buildWorld(sim);
  for (const u of sim.units) view[u.id] = makeUnitView(u);
  for (const p of sim.powerups) puView[p.id] = makePowerupView(p);
  document.getElementById('feedlist').innerHTML = '';
  tickAt = clock + 1200; document.getElementById('win').classList.remove('show');
  drawSpecies(); applyFog(); drawMinimapBase(); showCard();
}

/* ---------- reacting to one tick's events */
function hitFX(v, t, kind) {
  const color = SPECIES[v.u.species].color, a = v.root.position.clone().add(new THREE.Vector3(0, 0.45, 0));
  const tv = view[t], b = tv.root.position.clone().add(new THREE.Vector3(0, 0.45, 0));
  const T = tickMs();
  v.atk0 = clock; v.atkDir = b.clone().sub(a).setY(0).normalize();
  v.yawTarget = Math.atan2(v.atkDir.x, v.atkDir.z);
  const impact = () => { tv.hit0 = clock; burst(b, kind === 'claw' || kind === 'orb' ? '#a8ff3e' : kind === 'bolt' ? '#bff6ff' : '#ffd9a0', 14, 1.6, 1.2, 0.5); };
  if (kind === 'rifle') {
    const from = v.b.muzzle ? v.b.muzzle.getWorldPosition(new THREE.Vector3()) : a;
    const flash = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: '#ffe2a0', ...ADD() }));
    const len = from.distanceTo(b), tracer = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.018, 1, 5), new THREE.MeshBasicMaterial({ color: '#fff1b8', ...ADD({ opacity: 1 }) }));
    tracer.position.copy(from).lerp(b, 0.5); tracer.scale.y = len; tracer.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), b.clone().sub(from).normalize());
    setTimer(T * 0.1, () => { flash.position.copy(v.b.muzzle ? v.b.muzzle.getWorldPosition(new THREE.Vector3()) : from); flash.scale.setScalar(0.6); scene.add(flash, tracer); impact(); });
    effect(T * 0.35, f => { const k = f < 0.28 ? 0 : (f - 0.28) / 0.72; flash.material.opacity = 1 - k; tracer.material.opacity = 1 - k; },
      () => { scene.remove(flash, tracer); tracer.geometry.dispose(); });
  } else if (kind === 'orb') {
    const from = v.b.muzzle ? v.b.muzzle.getWorldPosition(new THREE.Vector3()) : a;
    const ball = new THREE.Mesh(new THREE.SphereGeometry(0.08, 10, 8), M('#a8ff3e', { emissive: '#a8ff3e', emissiveIntensity: 2 }));
    const halo = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: '#a8ff3e', ...ADD() })); halo.scale.setScalar(0.6); ball.add(halo);
    scene.add(ball);
    effect(T * 0.3, f => { ball.position.copy(from).lerp(b, f); if (Math.random() < 0.6) burst(ball.position, '#a8ff3e', 1, 0.2, 0.2, 0.3, 0); },
      () => { scene.remove(ball); impact(); burst(b, '#a8ff3e', 16, 1.6, 1.2, 0.6); });
  } else if (kind === 'slash' || kind === 'claw') {
    const arc = new THREE.Mesh(new THREE.TorusGeometry(0.38, 0.035, 4, 18, Math.PI * 0.9),
      new THREE.MeshBasicMaterial({ color: kind === 'slash' ? '#fff3c4' : '#d6ff9a', ...ADD({ opacity: 1 }) }));
    arc.position.copy(a.clone().addScaledVector(v.atkDir, 0.35)); arc.rotation.set(Math.PI / 2, 0, v.yawTarget + Math.PI * 0.55);
    scene.add(arc);
    effect(T * 0.45, f => { arc.rotation.z = v.yawTarget + Math.PI * (0.55 - f * 1.1); arc.material.opacity = 1 - f; }, () => { scene.remove(arc); arc.geometry.dispose(); });
    setTimer(T * 0.22, impact);
  } else if (kind === 'laser') {
    const len = a.distanceTo(b), beam = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, 1, 6), new THREE.MeshBasicMaterial({ color: '#ffb08a', ...ADD({ opacity: 1 }) }));
    beam.position.copy(a).lerp(b, 0.5); beam.scale.y = len; beam.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), b.clone().sub(a).normalize());
    setTimer(T * 0.12, () => { scene.add(beam); impact(); burst(a, '#ff6b3d', 6, 0.8, 0.5, 0.3, 0); });
    effect(T * 0.5, f => { beam.material.opacity = f < 0.25 ? 0 : 1 - (f - 0.25) / 0.75; beam.scale.x = beam.scale.z = 1 + f; }, () => { scene.remove(beam); beam.geometry.dispose(); });
  } else {
    const ball = new THREE.Mesh(new THREE.SphereGeometry(0.09, 10, 8), M('#ffffff', { emissive: '#3fd8ff', emissiveIntensity: 2 }));
    const halo = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: '#3fd8ff', ...ADD() })); halo.scale.setScalar(0.6); ball.add(halo);
    scene.add(ball);
    effect(T * 0.4, f => { ball.position.copy(a).lerp(b, f); ball.position.y += Math.sin(f * Math.PI) * 0.6; if (Math.random() < 0.5) burst(ball.position, '#3fd8ff', 1, 0.2, 0.2, 0.35, 0); },
      () => { scene.remove(ball); impact(); burst(b, '#3fd8ff', 16, 1.8, 1.4, 0.6); });
  }
  return T * 0.3;
}
const timers = [];
function setTimer(ms, fn) { timers.push([clock + ms, fn]); }

function lobFX(from, to, color, dur, onLand) {
  const ball = new THREE.Mesh(new THREE.SphereGeometry(0.1, 10, 8), M('#ffffff', { emissive: color, emissiveIntensity: 2 }));
  const halo = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color, ...ADD() })); halo.scale.setScalar(0.7); ball.add(halo);
  scene.add(ball);
  effect(dur, f => { ball.position.copy(from).lerp(to, f); ball.position.y += Math.sin(f * Math.PI) * 1.4; if (Math.random() < 0.5) burst(ball.position, color, 1, 0.2, 0.2, 0.35, 0); },
    () => { scene.remove(ball); onLand?.(); });
}
function ringFX(pos, color, size, dur, rise = 0) {
  const ring = new THREE.Mesh(new THREE.TorusGeometry(1, 0.05, 6, 48).rotateX(Math.PI / 2), new THREE.MeshBasicMaterial({ color, ...ADD({ opacity: 1 }) }));
  ring.position.copy(pos); scene.add(ring);
  effect(dur, f => { ring.scale.setScalar(0.2 + f * size); ring.material.opacity = 1 - f; ring.position.y = pos.y + f * rise; }, () => scene.remove(ring));
}
const HURT_COLOR = { grenade: '#ffb347', whirlpool: '#7fe8ff', blast: '#c9a8ff' };
const HEAL_SHOW = { medkit: 1, repair: 1, 'power-up': 1 };

function onEvents(ev) {
  const T = tickMs(), feed = document.getElementById('feedlist');
  const log = html => { const d = document.createElement('div'); d.innerHTML = html; feed.prepend(d); while (feed.children.length > 7) feed.lastChild.remove(); };
  const up = (v, h = 0.45) => v.root.position.clone().add(new THREE.Vector3(0, h, 0));
  for (const e of ev) {
    const v = view[e.u];
    if (e.type === 'move' || e.type === 'pull') {
      v.from = v.root.position.clone(); v.to = unitWorld(sim.units[e.u], e.x, e.y); v.m0 = clock; v.m1 = clock + T * (e.type === 'pull' ? 0.4 : 0.78); v.jump = 0;
      if (e.type === 'move') v.yawTarget = Math.atan2(e.x - e.fx, e.y - e.fy);
      else ringFX(v.to.clone().setY(v.to.y + 0.1), '#7fe8ff', 1.2, 700);
    } else if (e.type === 'teleport') {
      const to = unitWorld(sim.units[e.u], e.x, e.y);
      burst(up(v, 0.6), '#c9a8ff', 22, 1.2, 1.2, 0.5); ringFX(v.root.position.clone().setY(v.root.position.y + 0.05), '#c9a8ff', 1.1, 400);
      v.yawTarget = Math.atan2(e.x - e.fx, e.y - e.fy);
      setTimer(T * 0.25, () => { v.from = to.clone(); v.to = to.clone(); v.m0 = v.m1 = clock; v.jump = 0; v.root.position.copy(to);
        burst(to.clone().setY(to.y + 0.6), '#c9a8ff', 22, 1.2, 1.2, 0.5); ringFX(to.clone().setY(to.y + 0.05), '#c9a8ff', 1.4, 500); });
    } else if (e.type === 'attack') {
      const at = hitFX(v, e.t, e.kind);
      setTimer(at, () => floatText(up(view[e.t], 1), '-' + e.dmg, '#ffffff'));
      hot.push({ until: sim.tick + 4, p: v.root.position.clone() });
    } else if (e.type === 'hurt') {
      const delay = e.cause === 'grenade' ? T * 0.5 : e.cause === 'blast' ? T * 0.3 : T * 0.2;
      setTimer(delay, () => { v.hit0 = clock; floatText(up(v, 1), '-' + e.dmg, HURT_COLOR[e.cause] || '#ffffff'); });
      hot.push({ until: sim.tick + 4, p: v.root.position.clone() });
    } else if (e.type === 'heal') {
      if (HEAL_SHOW[e.cause]) { floatText(up(v, 1), '+' + e.hp, '#8dffb4'); burst(up(v, 0.3), '#8dffb4', 18, 0.6, 1.8, 1, -0.8); }
      else burst(up(v, 0.3), e.cause === 'water' ? '#bff6ff' : '#d6ff9a', 4, 0.3, 1.4, 0.8, -0.6);
    } else if (e.type === 'death') {
      const by = e.by != null ? sim.units[e.by] : null;
      setTimer(T * 0.35, () => { v.dead0 = clock; burst(up(v, 0.5), SPECIES[v.u.species].color, 40, 2.4, 2.4, 1.1); });
      log(by ? `${fmt(by)} defeated ${fmt(v.u)}` : `${fmt(v.u)} fell to the mind drain`);
      if (follow === e.u) setTimer(2500, () => { if (follow === e.u) { follow = null; showCard(); } });
    } else if (e.type === 'pickup') {
      const pvw = puView[e.p];
      if (pvw) { burst(pvw.g.position, PU[e.kind].color, 30, 1.5, 3, 0.9, 2); scene.remove(pvw.g); delete puView[e.p]; }
      log(`${fmt(v.u)} took ${PU[e.kind].name}`);
    } else if (e.type === 'spawn') {
      const p = sim.powerups.find(q => q.id === e.p); if (p) puView[p.id] = makePowerupView(p);
    } else if (e.type === 'tile') {
      setTile(e.x, e.y);
    } else if (e.type === 'use') {
      const tv = typeof e.t === 'number' ? view[e.t] : null;
      const cell = Array.isArray(e.t) ? new THREE.Vector3(wx(e.t[0]), STAND(sim.at(e.t[0], e.t[1])) + 0.3, wz(e.t[1])) : null;
      if (tv && tv !== v) { const d = tv.root.position.clone().sub(v.root.position); v.yawTarget = Math.atan2(d.x, d.z); }
      if (e.name === 'scan') ringFX(up(v, 0.1), '#ff8a5c', 9, 1100);
      else if (e.name === 'shield') ringFX(up(v, 0.4), '#ffd86b', 1.2, 500);
      else if (e.name === 'medkit') { const p = up(tv || v, 0.6); lobFX(up(v, 0.6), p, '#8dffb4', T * 0.3); }
      else if (e.name === 'grenade') lobFX(up(v, 0.6), cell, '#ffb347', T * 0.5, () => { burst(cell, '#ffb347', 50, 3, 2.6, 0.9); burst(cell, '#5a5a5a', 30, 1.2, 2, 1.4, 1); ringFX(cell, '#ffd08a', 2.2, 500); });
      else if (e.name === 'tide') ringFX(cell, '#7fe8ff', 1.3, 600);
      else if (e.name === 'whirlpool' && tv) { ringFX(up(tv, 0.1), '#7fe8ff', 1.1, 800, 0.6); ringFX(up(tv, 0.3), '#3fd8ff', 0.8, 800, 0.4); }
      else if (e.name === 'ink' && tv) lobFX(up(v, 0.6), up(tv, 0.6), '#30214a', T * 0.35, () => burst(up(tv, 0.7), '#5b3f8c', 30, 1, 1, 1.2, 0));
      else if (e.name === 'overclock') { burst(up(v, 0.5), '#ff3b1f', 30, 2, 1.5, 0.6); ringFX(up(v, 0.2), '#ff3b1f', 1.5, 500); }
      else if (e.name === 'repair') burst(up(v, 0.5), '#ffd0a0', 30, 0.8, 1.5, 1, -0.4);
      else if (e.name === 'cloak') { burst(up(v, 0.6), '#c9a8ff', 26, 1.0, 1.2, 0.8); ringFX(up(v, 0.05), '#c9a8ff', 1.2, 600); }
      else if (e.name === 'blast' && tv) lobFX(up(v, 0.9), up(tv, 0.9), '#c9a8ff', T * 0.3, () => { burst(up(tv, 0.9), '#c9a8ff', 20, 1.4, 1, 0.6); ringFX(up(tv, 0.9), '#c9a8ff', 0.9, 400); });
      if (e.name !== 'teleport') log(`${fmt(v.u)} used ${ABILITY_NAME[e.name] || esc(e.name)}${tv && tv !== v ? ' on ' + fmt(tv.u) : ''}`);
    } else if (e.type === 'drain') {
      setTimer(T * 0.3, () => burst(up(v, 0.9), '#c9a8ff', 6, 0.4, 1.2, 0.7, -0.5));
    } else if (e.type === 'win') {
      const wt = document.getElementById('wint'), wp = document.getElementById('winp');
      if (e.species < 0) { wt.textContent = 'Draw'; wt.style.color = '#fff'; wp.textContent = `Tick ${sim.tick}. Nobody is left.`; }
      else {
        const R = SPECIES[e.species], best = [...sim.units].sort((a, b) => b.kills - a.kills)[0];
        wt.textContent = `${R.name} win`; wt.style.color = R.color;
        wp.textContent = `Tick ${sim.tick}. Most defeats: ${best.name} (${best.kills}).`;
      }
      setTimer(T, () => document.getElementById('win').classList.add('show'));
    }
  }
  hot = hot.filter(h => h.until > sim.tick);
  drawSpecies(); applyFog(); showCard();
}

/* ---------- HUD */
const ICON = [
  '<path d="M5 20c0-8 5.4-13.5 12-13.5S29 12 29 20z" fill="currentColor" opacity=".9"/><rect x="2.5" y="19" width="29" height="3.6" rx="1.8" fill="currentColor"/><path d="M8 13.5c2.5-3 5.5-4.4 9-4.4" stroke="#0b1220" stroke-width="1.8" fill="none" stroke-linecap="round" opacity=".55"/><path d="M10 26l7 3.5 7-3.5" stroke="currentColor" stroke-width="2.6" fill="none" stroke-linecap="round" stroke-linejoin="round"/>',
  '<path d="M4 20c4-5 8-5 12 0s8 5 12 0M4 27c4-5 8-5 12 0s8 5 12 0" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round"/><path d="M17 3v13M11 5v6c0 3 12 3 12 0V5" fill="none" stroke="currentColor" stroke-width="2.4"/>',
  '<path d="M17 3l12 7v14l-12 7-12-7V10z" fill="currentColor" opacity=".9"/><rect x="11" y="14" width="12" height="5" rx="1" fill="#0b1220"/>',
  '<path d="M17 4c8 0 13 6 13 13-5 6-9 9-13 13-4-4-8-7-13-13C4 10 9 4 17 4z" fill="currentColor" opacity=".9"/><ellipse cx="12" cy="16" rx="3" ry="4.5" fill="#0b1220"/><ellipse cx="22" cy="16" rx="3" ry="4.5" fill="#0b1220"/>',
];
const speciesEl = document.getElementById('species');
function buildSpeciesCards() {
  speciesEl.innerHTML = SPECIES.map((R, i) => `<div class="species panel" id="species${i}" style="color:${R.color}"><svg viewBox="0 0 34 34" aria-hidden="true">${ICON[i]}</svg><b>${R.name}</b><span class="n"><strong>0</strong> of ${sim.counts[i]} standing</span><span class="bar"><i style="background:${R.color}"></i></span></div>`).join('');
}
function drawSpecies() {
  SPECIES.forEach((R, i) => {
    const us = sim.units.filter(u => u.species === i), alive = us.filter(u => u.alive);
    const hp = alive.reduce((s, u) => s + u.hp, 0), max = us.reduce((s, u) => s + u.max, 0);
    const el = document.getElementById('species' + i);
    el.querySelector('strong').textContent = alive.length;
    el.querySelector('.bar i').style.width = (max ? 100 * hp / max : 0).toFixed(1) + '%';
    el.classList.toggle('out', !alive.length && us.length > 0);
  });
  document.getElementById('tick').textContent = sim.tick;
}
function showCard() {
  const el = document.getElementById('card');
  if (follow == null) { el.classList.remove('show'); return; }
  const u = sim.units[follow], R = SPECIES[u.species], T = sim.tick;
  let atk = u.atk + (u.flags & 2 ? 3 : 0); if (u.flags & 32) atk *= 2;
  const def = u.def + (u.flags & 4 ? 3 : 0) + (u.flags & 1 ? 4 : 0);
  const state = [[1, 'shield'], [2, 'attack power-up'], [4, 'defense power-up'], [8, 'cloaked'], [16, 'blinded by ink'], [32, 'overclocked'], [64, 'stunned'], [128, 'drained']]
    .filter(([b]) => u.flags & b).map(([, t]) => t).join(', ');
  el.innerHTML = `<h2>Following</h2><div class="nm" style="color:${u.reserve ? RESERVE_GREY : R.color}">${esc(u.name)}</div>
    <div class="rc">${u.reserve ? `Reserve bot (${R.name}): fills an empty place` : `class ${esc(u.cls)}(${R.name})${u.owner && u.owner !== 'bot' ? ' &middot; ' + esc(u.owner) : ''}`}</div>
    <div class="hp"><i style="width:${(100 * u.hp / u.max).toFixed(0)}%;background:${R.color}"></i></div>
    <dl><dt>Health</dt><dd>${u.hp} / ${u.max}</dd><dt>Attack</dt><dd>${atk}${atk > u.atk ? ' (power-up)' : ''}</dd>
    <dt>Defense</dt><dd>${def}${def > u.def ? ' (boosted)' : ''}</dd><dt>Range</dt><dd>${u.range}</dd><dt>Vision</dt><dd>${u.vision}</dd><dt>Defeats</dt><dd>${u.kills}</dd><dt>Ability</dt><dd>${esc(u.ability)}</dd>${state ? `<dt>Now</dt><dd>${state}</dd>` : ''}</dl>
    <code>tick ${T}, decide() returned:<br>${u.alive ? esc(u.said) : 'defeated'}${u.radio ? '<br>said: "' + esc(u.radio) + '"' : ''}</code><small>Esc or Auto camera to stop following.</small>`;
  el.classList.add('show');
}

/* ---------- fog of war: what one species can see */
function applyFog() {
  if (!world) return;
  const c = new THREE.Color();
  world.land.forEach((i, n) => {
    const f = fog < 0 ? 1 : sim.vis[fog][i] ? 1 : sim.seen[fog][i] ? 0.42 : 0.14;
    c.copy(world.base[n]).multiplyScalar(f); world.tiles.setColorAt(n, c);
  });
  world.tiles.instanceColor.needsUpdate = true;
  for (const v of Object.values(view)) v.hiddenByFog = fog >= 0 && v.u.species !== fog && (!sim.vis[fog][v.u.y * W + v.u.x] || (v.u.flags & 8));
  for (const p of Object.values(puView)) p.g.visible = fog < 0 || !!sim.seen[fog][p.p.y * W + p.p.x];
}

/* ---------- minimap */
const mini = document.getElementById('minimap'), mg = mini.getContext('2d'), CS = 7;
let miniBase = null;
function drawMinimapBase() {
  const c = document.createElement('canvas'); c.width = W * CS; c.height = H * CS; const g = c.getContext('2d');
  g.fillStyle = '#1a6f92'; g.fillRect(0, 0, c.width, c.height);
  const col = { [SAND]: '#d9c07f', [GRASS]: '#5f9e3d', [WATER]: '#3aa3a0', [ROCK]: '#8b919c', [TREE]: '#2f6e35' };
  for (let i = 0; i < W * H; i++) if (sim.map[i] !== SEA) { g.fillStyle = col[sim.map[i]]; g.fillRect((i % W) * CS, ((i / W) | 0) * CS, CS, CS); }
  miniBase = c;
}
function drawMinimap() {
  mg.clearRect(0, 0, mini.width, mini.height); mg.drawImage(miniBase, 0, 0);
  if (fog >= 0) for (let i = 0; i < W * H; i++) if (!sim.vis[fog][i]) {
    mg.fillStyle = sim.seen[fog][i] ? 'rgba(5,10,20,.45)' : 'rgba(5,10,20,.8)'; mg.fillRect((i % W) * CS, ((i / W) | 0) * CS, CS, CS);
  }
  for (const p of Object.values(puView)) if (p.g.visible) { mg.fillStyle = PU[p.p.kind].color; mg.fillRect(p.p.x * CS + 2, p.p.y * CS + 2, 3, 3); }
  for (const v of Object.values(view)) if (v.u.alive && !v.hiddenByFog) {
    const x = (v.root.position.x + W / 2) * CS, y = (v.root.position.z + H / 2) * CS;
    mg.fillStyle = SPECIES[v.u.species].color; mg.beginPath(); mg.arc(x, y, follow === v.u.id ? 4 : 2.6, 0, 6.3); mg.fill();
    if (follow === v.u.id) { mg.strokeStyle = '#fff'; mg.lineWidth = 1.5; mg.stroke(); }
  }
  drawBorderMini();
  mg.strokeStyle = 'rgba(255,255,255,.8)'; mg.lineWidth = 1.5; mg.beginPath();
  mg.arc((cam.target.x + W / 2) * CS, (cam.target.z + H / 2) * CS, cam.dist * 0.45 * CS / 2, 0, 6.3); mg.stroke();
}

/* ---------- camera: auto director, free orbit, follow */
const cam = { target: new THREE.Vector3(0, 0, 1), dist: 30, yaw: 0.5, pitch: 0.92, goal: new THREE.Vector3(), goalDist: 26 };
function updateCamera(dt) {
  if (camMode === 'auto' && follow == null) {
    const alive = Object.values(view).filter(v => v.u.alive);
    let pts = hot.map(h => h.p);
    if (pts.length < 2) pts = alive.map(v => v.root.position);
    if (pts.length) {
      const c = pts.reduce((s, p) => s.add(p), new THREE.Vector3()).multiplyScalar(1 / pts.length);
      const spread = Math.sqrt(pts.reduce((s, p) => s + p.distanceToSquared(c), 0) / pts.length);
      cam.goal.set(c.x, 0.3, c.z); cam.goalDist = clamp(spread * 1.9 + 10, 13, 32);
    }
    cam.yaw += dt * 0.045;
  }
  if (follow != null) { const v = view[follow]; cam.goal.copy(v.root.position); cam.goalDist = Math.min(cam.goalDist, 9); }
  if (camMode === 'auto' || follow != null) {
    const k = 1 - Math.exp(-dt * 1.6);
    cam.target.lerp(cam.goal, k); cam.dist = lerp(cam.dist, cam.goalDist, k);
  }
  const cp = Math.cos(cam.pitch);
  camera.position.set(cam.target.x + cam.dist * cp * Math.sin(cam.yaw), cam.target.y + cam.dist * Math.sin(cam.pitch), cam.target.z + cam.dist * cp * Math.cos(cam.yaw));
  camera.lookAt(cam.target);
}
let drag = null;
canvas.addEventListener('pointerdown', e => { drag = { x: e.clientX, y: e.clientY, sx: e.clientX, sy: e.clientY, pan: e.button === 2 || e.shiftKey }; canvas.setPointerCapture(e.pointerId); canvas.classList.add('drag'); });
canvas.addEventListener('pointermove', e => {
  if (!drag) return;
  const dx = e.clientX - drag.x, dy = e.clientY - drag.y; drag.x = e.clientX; drag.y = e.clientY;
  if (Math.abs(e.clientX - drag.sx) + Math.abs(e.clientY - drag.sy) < 5) return;
  setCam('free');
  if (drag.pan) {
    const s = cam.dist * 0.0016, f = new THREE.Vector3(Math.sin(cam.yaw), 0, Math.cos(cam.yaw)), r = new THREE.Vector3(f.z, 0, -f.x);
    cam.target.addScaledVector(r, -dx * s).addScaledVector(f, -dy * s);
    cam.target.x = clamp(cam.target.x, -W / 2, W / 2); cam.target.z = clamp(cam.target.z, -H / 2, H / 2);
  } else { cam.yaw -= dx * 0.006; cam.pitch = clamp(cam.pitch + dy * 0.005, 0.35, 1.45); }
});
canvas.addEventListener('pointerup', e => {
  canvas.classList.remove('drag');
  if (drag && Math.abs(e.clientX - drag.sx) + Math.abs(e.clientY - drag.sy) < 5) pick(e);
  drag = null;
});
canvas.addEventListener('contextmenu', e => e.preventDefault());
canvas.addEventListener('wheel', e => { e.preventDefault(); if (follow == null) setCam('free'); cam.dist = clamp(cam.dist * Math.exp(e.deltaY * 0.001), 5, 45); cam.goalDist = cam.dist; }, { passive: false });
const ray = new THREE.Raycaster();
function pick(e) {
  ray.setFromCamera(new THREE.Vector2(e.clientX / innerWidth * 2 - 1, -e.clientY / innerHeight * 2 + 1), camera);
  const hits = ray.intersectObjects(Object.values(view).filter(v => v.u.alive && !v.hiddenByFog).map(v => v.hit), false);
  if (hits.length) { follow = hits[0].object.userData.uid; cam.goalDist = 8; showCard(); }
}
mini.addEventListener('click', e => {
  const r = mini.getBoundingClientRect();
  setCam('free'); cam.target.set((e.clientX - r.left) / r.width * W - W / 2, 0.3, (e.clientY - r.top) / r.height * H - H / 2);
});
function setCam(m) {
  camMode = m; if (m === 'auto') { follow = null; showCard(); }
  document.querySelectorAll('#cam button').forEach(b => b.classList.toggle('on', b.dataset.c === m));
}

/* ---------- controls */
const playBtn = document.getElementById('play');
function setPaused(p) { paused = p; playBtn.firstChild.textContent = p ? 'Play' : 'Pause'; }
playBtn.onclick = () => setPaused(!paused);
document.querySelectorAll('#speed button').forEach(b => b.onclick = () => setSpeed(+b.dataset.s));
function setSpeed(s) { speed = s; document.querySelectorAll('#speed button').forEach(x => x.classList.toggle('on', +x.dataset.s === s)); }
document.querySelectorAll('#cam button').forEach(b => b.onclick = () => setCam(b.dataset.c));
document.querySelectorAll('#fog button').forEach(b => b.onclick = () => {
  fog = +b.dataset.f; document.querySelectorAll('#fog button').forEach(x => x.classList.toggle('on', x === b)); applyFog();
});
document.querySelectorAll('#fog button[data-f]').forEach(b => { if (b.dataset.f >= 0) b.title = 'What the ' + SPECIES[b.dataset.f].name + ' species can see'; });
let low = false;
document.getElementById('qual').onclick = e => {
  low = !low; e.currentTarget.textContent = low ? 'Low quality' : 'High quality';
  renderer.shadowMap.enabled = !low; renderer.setPixelRatio(low ? 1 : Math.min(devicePixelRatio, 2));
  scene.traverse(o => { if (o.material) o.material.needsUpdate = true; });
  document.body.classList.toggle('low', low); resize();
};
document.getElementById('again').onclick = () => { if (replayData) reset(); };
const picker = document.getElementById('picker');
document.getElementById('open').onclick = () => picker.click();
picker.onchange = () => { if (picker.files[0]) openFile(picker.files[0]); picker.value = ''; };
addEventListener('dragover', e => e.preventDefault());
addEventListener('drop', e => { e.preventDefault(); if (e.dataTransfer.files[0]) openFile(e.dataTransfer.files[0]); });
function openFile(f) {
  f.text().then(t => start(JSON.parse(t))).catch(err => showLoad('This file is not a replay: ' + err.message));
}
addEventListener('keydown', e => {
  if (e.target.tagName === 'INPUT') return;
  if (e.code === 'Space') { e.preventDefault(); setPaused(!paused); }
  if (e.key === '1' || e.key === '2' || e.key === '4') setSpeed(+e.key);
  if (e.key === 'Escape') setCam('auto');
});
function resize() { renderer.setSize(innerWidth, innerHeight, false); camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); }
addEventListener('resize', resize);

/* ---------- frame loop */
const up = new THREE.Vector3(0, 1, 0);
function animateUnits(t) {
  for (const v of Object.values(view)) {
    const { u, root, b } = v;
    if (!u.alive && v.dead0 && clock - v.dead0 > 1600) { root.visible = false; v.label.style.opacity = 0; continue; }
    root.visible = !v.hiddenByFog;
    // movement between cells
    const f = clamp((clock - v.m0) / Math.max(1, v.m1 - v.m0), 0, 1), moving = f < 1;
    root.position.lerpVectors(v.from, v.to, ease(f));
    if (moving && v.jump) root.position.y += Math.sin(f * Math.PI) * v.jump;
    else if (moving && !b.hover && !b.swims) root.position.y += Math.sin(f * Math.PI) * 0.05;
    if (v.yawTarget != null) { let d = v.yawTarget - v.yaw; d = Math.atan2(Math.sin(d), Math.cos(d)); v.yaw += d * Math.min(1, 0.18 * (speed + 1)); root.rotation.y = v.yaw; }
    // legs, idle, hover
    const w = t * 0.001 * (moving ? 14 : 2) + v.seed;
    b.legs.forEach((l, i) => { const ph = l.userData.phase ?? i; l.rotation.x = moving ? Math.sin(w + ph * Math.PI) * 0.6 : 0; if (l.userData.phase != null) l.rotation.y = moving ? Math.sin(w + ph * Math.PI) * 0.35 : 0; });
    if (b.hover) { b.hover.position.y = 0.06 + Math.sin(t * 0.003 + v.seed) * 0.04; b.tip.material.emissiveIntensity = Math.sin(t * 0.006 + v.seed) > 0.3 ? 3 : 0.4; }
    if (b.swims) { const inWater = sim.at(u.x, u.y) === WATER; b.g.position.y = inWater ? Math.sin(t * 0.004 + v.seed) * 0.03 : 0; }
    if (b.bodyP) b.bodyP.position.y = Math.sin(t * 0.005 + v.seed) * 0.012;
    // attack: lunge and swing
    const a = clamp((clock - v.atk0) / (tickMs() * 0.45), 0, 1);
    if (a < 1) {
      const s = Math.sin(a * Math.PI), melee = u.range === 1 && !b.muzzle;
      b.g.position.z = melee ? s * 0.25 : -s * 0.08;
      if (b.arm) b.arm.rotation.x = melee ? -s * 1.6 : -s * 0.25;
    } else { b.g.position.z = 0; if (b.arm) b.arm.rotation.x = 0; }
    // being hit: flash and shake
    const h = clamp((clock - v.hit0) / 260, 0, 1);
    for (const m of v.mats) { if (m.userData.e == null) { m.userData.e = m.emissive.clone(); m.userData.ei = m.emissiveIntensity; }
      if (h < 1) { m.emissive.setRGB(1, 1, 1); m.emissiveIntensity = (1 - h) * 1.4; } else if (m.userData.flashed !== false) { m.emissive.copy(m.userData.e); m.emissiveIntensity = m.userData.ei; } }
    b.g.position.x = h < 1 ? Math.sin(h * 40) * 0.04 * (1 - h) : 0;
    // death: fall, sink
    if (!u.alive && v.dead0) {
      const d = clamp((clock - v.dead0) / 600, 0, 1), s = clamp((clock - v.dead0 - 700) / 900, 0, 1);
      b.g.rotation.x = -ease(d) * 1.45; b.g.position.y = -s * 0.7; v.ring.material.opacity = 0.85 * (1 - d);
    }
    // power-up aura and shield bubble
    const T = sim.tick;
    v.aura.visible = u.alive && (u.buffUntil > T || !!(u.flags & 32));
    if (v.aura.visible) { v.aura.material.color.set(u.flags & 32 ? '#ff3b1f' : u.buffAtk ? PU[0].color : PU[1].color); v.aura.position.y = 0.1 + (Math.sin(t * (u.flags & 32 ? 0.02 : 0.006)) + 1) * 0.15; }
    const cloak = u.alive && (u.flags & 8) ? 0.18 : 1;      // cloak: the alien fades to a faint shimmer
    v.fade = lerp(v.fade == null ? 1 : v.fade, cloak, 0.12);
    for (const m of v.mats) { m.transparent = v.fade < 0.99; m.opacity = v.fade; }
    v.ink.visible = u.alive && !!(u.flags & 16); if (v.ink.visible) { v.ink.position.y = b.height * 1.3 + 0.1 + Math.sin(t * 0.004) * 0.05; v.ink.material.rotation = t * 0.001; }
    if (u.alive && (u.flags & 64) && Math.random() < 0.15) burst(root.position.clone().add(new THREE.Vector3(0, b.height, 0)), '#ffe066', 3, 0.8, 1, 0.3, 2);
    v.bubble.visible = u.alive && u.shieldUntil >= T;
    if (v.bubble.visible) v.bubble.scale.setScalar(1 + Math.sin(t * 0.008) * 0.04);
    // label
    if (root.visible && u.alive) {
      v.bar.style.width = (100 * u.hp / u.max).toFixed(0) + '%';
      v.label.classList.toggle('me', follow === u.id);
      v.label.classList.toggle('far', cam.dist > 19 && follow !== u.id);
      place(v.label, root.position.x, root.position.y + b.height * 1.3 + 0.2, root.position.z, cam.dist > 36 ? 0 : 1);
    } else if (!u.alive && v.dead0 && clock - v.dead0 < 400) place(v.label, root.position.x, root.position.y + b.height * 1.3 + 0.2, root.position.z, 1 - (clock - v.dead0) / 400);
    else v.label.style.opacity = 0;
  }
  for (const p of Object.values(puView)) {
    p.gem.rotation.y = t * 0.002; p.gem.position.y = Math.sin(t * 0.003 + p.p.x) * 0.08;
    const g = clamp((clock - p.born) / 600, 0, 1); p.g.scale.setScalar(ease(g)); p.beam.material.opacity = 0.1 + Math.sin(t * 0.004 + p.p.y) * 0.05;
  }
}
function animateOcean(t) {
  const a = oceanGeo.attributes.position.array, s = t * 0.001;
  for (let i = 0; i < a.length; i += 3) {
    const x = oceanBase[i], z = oceanBase[i + 2];
    a[i + 1] = 0.1 + Math.sin(x * 0.55 + s * 1.1) * 0.05 + Math.sin(z * 0.7 + s * 1.5 + x * 0.2) * 0.04;
  }
  oceanGeo.attributes.position.needsUpdate = true;
}
function frame(now) {
  const dt = Math.min(0.1, (now - last) / 1000); last = now;
  if (!paused) {
    clock += dt * 1000;
    if (sim && !sim.done && !sim.waiting && clock >= tickAt) { tickAt = clock + tickMs(); onEvents(sim.step()); }
    for (let i = timers.length - 1; i >= 0; i--) if (timers[i][0] <= clock) { const fn = timers[i][1]; timers.splice(i, 1); fn(); }
    for (let i = fx.length - 1; i >= 0; i--) { const e = fx[i], f = clamp((clock - e.t0) / e.dur, 0, 1); e.update(f); if (f >= 1) { e.end?.(); fx.splice(i, 1); } }
    updateParticles(dt);
  }
  animateOcean(now);
  if (sim) { updateCamera(dt); animateUnits(now); }
  sun.position.set(cam.target.x + 14, 26, cam.target.z + 9); sun.target.position.copy(cam.target);
  if (sim) updateBorder(now);
  renderer.render(scene, camera);
  if (sim) drawMinimap();
  if (!recording) requestAnimationFrame(frame);
}

resize();
const qs = new URLSearchParams(location.search);
// opened from the class battles page (tournament.py): a way back to it
if ((qs.get('replay') || '').startsWith('battles/')) {
  const back = document.createElement('a'); back.href = 'battles/battles.html'; back.textContent = '\u2190 All battles';
  back.className = 'backlink'; document.querySelector('#again').parentNode.prepend(back);
}
function showLoad(text) {
  let el = document.getElementById('load');
  if (!el) { el = document.createElement('div'); el.id = 'load'; document.body.appendChild(el); }
  el.textContent = text;
}
function start(data) {
  if (!data || !data.tiles || !data.units) { showLoad('This file is not a replay.'); return; }
  replayData = data; reset();
  document.getElementById('load')?.remove();
}
if (qs.get('speed')) setSpeed(+qs.get('speed'));
if (qs.get('fog')) document.querySelector(`#fog button[data-f="${qs.get('fog')}"]`)?.click();
const src = qs.get('replay') || 'replay.json';
fetch(src).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }).then(start)
  .catch(() => showLoad('No replay to show yet. Run arena.py, or press Open replay and pick a replay .json file.'));
window.__arena = { SPECIES, sim: () => sim, view: () => view, setCam, start,
  follow: id => { follow = id; cam.goalDist = 8; showCard(); },
  skip: n => { for (let i = 0; i < n && !sim.done && !sim.waiting; i++) onEvents(sim.step()); } };
// ?record: no live loop; a recorder calls __arena.advance(ms) once per video frame.
const recording = qs.has('record');
let fakeNow = 0;
window.__arena.advance = ms => { fakeNow += ms; frame(fakeNow); };
if (recording) { last = 0; document.body.classList.add('recording'); } else requestAnimationFrame(frame);

/* ---------- the border (added by army_lab.py) */
const borderGroup = new THREE.Group(); scene.add(borderGroup);
const wallMat = new THREE.MeshBasicMaterial({ color: '#ff2a4a', transparent: true, opacity: 0.35, depthWrite: false, side: THREE.DoubleSide });
const nextMat = new THREE.MeshBasicMaterial({ color: '#ffa000', transparent: true, opacity: 0.9, depthWrite: false });
const redMat = new THREE.MeshBasicMaterial({ color: '#ff1030', transparent: true, opacity: 0.32, depthWrite: false });
const walls = [0, 1, 2, 3].map(() => new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), wallMat));
const lines = [0, 1, 2, 3].map(() => new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), nextMat));
const reds = [0, 1, 2, 3].map(() => new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), redMat));
borderGroup.add(...walls, ...lines, ...reds);
const borderNow = [0, 0, W - 1, H - 1];
const borderNote = document.createElement('div');
borderNote.style.cssText = 'position:fixed;top:74px;left:50%;transform:translateX(-50%);padding:5px 14px;border-radius:8px;' +
  'background:rgba(120,0,20,.78);color:#fff;font:600 14px system-ui,sans-serif;z-index:5;pointer-events:none;display:none';
document.body.appendChild(borderNote);
function box(m, x0, z0, x1, z1, y0, y1) {
  m.visible = x1 > x0 + 0.01 && z1 > z0 + 0.01;
  m.position.set((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2); m.scale.set(Math.max(x1 - x0, 0.01), y1 - y0, Math.max(z1 - z0, 0.01));
}
function updateBorder(now) {
  const b = sim && sim.borderInfo;
  if (!b) { borderGroup.visible = false; borderNote.style.display = 'none'; return; }
  const [zone, next, left] = b;
  for (let i = 0; i < 4; i++) borderNow[i] += (zone[i] - borderNow[i]) * 0.08;      // slide smoothly
  const full = zone[0] === 0 && zone[1] === 0 && zone[2] === W - 1 && zone[3] === H - 1;
  borderGroup.visible = !full || !!left;
  const L = wx(borderNow[0]) - 0.5, T = wz(borderNow[1]) - 0.5, Rr = wx(borderNow[2]) + 0.5, B = wz(borderNow[3]) + 0.5;
  const X0 = wx(0) - 0.5, Z0 = wz(0) - 0.5, X1 = wx(W - 1) + 0.5, Z1 = wz(H - 1) + 0.5, t = 0.06;
  wallMat.opacity = full ? 0 : 0.28 + 0.12 * Math.sin(now / 300);
  box(walls[0], L, T - t, Rr, T + t, -0.3, 2.6); box(walls[1], L, B - t, Rr, B + t, -0.3, 2.6);
  box(walls[2], L - t, T, L + t, B, -0.3, 2.6); box(walls[3], Rr - t, T, Rr + t, B, -0.3, 2.6);
  box(reds[0], X0, Z0, X1, T, 0.44, 0.47); box(reds[1], X0, B, X1, Z1, 0.44, 0.47);
  box(reds[2], X0, T, L, B, 0.44, 0.47); box(reds[3], Rr, T, X1, B, 0.44, 0.47);
  if (full) reds.forEach(m => { m.visible = false; });
  const show = left && (next[0] !== zone[0] || next[1] !== zone[1]);
  const nL = wx(next[0]) - 0.5, nT = wz(next[1]) - 0.5, nR = wx(next[2]) + 0.5, nB = wz(next[3]) + 0.5, s = 0.04;
  box(lines[0], nL, nT - s, nR, nT + s, 0.5, 0.56); box(lines[1], nL, nB - s, nR, nB + s, 0.5, 0.56);
  box(lines[2], nL - s, nT, nL + s, nB, 0.5, 0.56); box(lines[3], nR - s, nT, nR + s, nB, 0.5, 0.56);
  lines.forEach(m => { m.visible = m.visible && !!show; });
  borderNote.style.display = 'block';
  borderNote.textContent = full ? `Border starts in ${left} ticks` : left ? `Border shrinks in ${left} ticks` : 'Border: final size';
}
function drawBorderMini() {
  const b = sim && sim.borderInfo; if (!b) return;
  const [z, n, left] = b;
  if (!(z[0] === 0 && z[1] === 0 && z[2] === W - 1 && z[3] === H - 1)) {
    mg.fillStyle = 'rgba(255,20,50,.3)';
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++)
      if (x < z[0] || x > z[2] || y < z[1] || y > z[3]) mg.fillRect(x * CS, y * CS, CS, CS);
    mg.strokeStyle = '#ff1744'; mg.lineWidth = 2; mg.strokeRect(z[0] * CS, z[1] * CS, (z[2] - z[0] + 1) * CS, (z[3] - z[1] + 1) * CS);
  }
  if (left) { mg.strokeStyle = '#ffa000'; mg.lineWidth = 1; mg.setLineDash([3, 2]);
    mg.strokeRect(n[0] * CS, n[1] * CS, (n[2] - n[0] + 1) * CS, (n[3] - n[1] + 1) * CS); mg.setLineDash([]); }
}
