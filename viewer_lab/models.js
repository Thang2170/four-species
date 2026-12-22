// Four Species - warrior models, built from simple shapes (no outside model files, no licences).
// Every builder returns { g, legs, arm, height, ...extras } so the viewer can animate any of them:
//   legs: pivots that swing when walking      arm: pivot that moves on attack
//   hover: bobs up and down                   tip: blinking light
//   bodyP: breathes                           swims: bobs in water
//   wobble: squashes like jelly               tail: sways
//   muzzle: where shots start (gun models)    shot: 'rifle' | 'laser' | ... attack look
import * as THREE from './vendor/three.module.js';

export const M = (color, o = {}) => new THREE.MeshStandardMaterial({ color, roughness: 0.65, metalness: 0, flatShading: true, ...o });
function part(parent, geo, mat, x, y, z, o = {}) {
  const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z);
  if (o.rx) m.rotation.x = o.rx; if (o.ry) m.rotation.y = o.ry; if (o.rz) m.rotation.z = o.rz;
  if (o.s) m.scale.set(...o.s);
  m.castShadow = true; parent.add(m); return m;
}
function pivot(parent, x, y, z) { const g = new THREE.Group(); g.position.set(x, y, z); parent.add(g); return g; }
const box = (w, h, d) => new THREE.BoxGeometry(w, h, d);
const ball = (r, a = 10, b = 8, ...rest) => new THREE.SphereGeometry(r, a, b, ...rest);
const cyl = (r1, r2, h, n = 8) => new THREE.CylinderGeometry(r1, r2, h, n);
const cone = (r, h, n = 6) => new THREE.ConeGeometry(r, h, n);
const glow = (c, i = 2.4) => M(c, { emissive: c, emissiveIntensity: i * 0.6 });

function legsPair(g, mat, boot, w = 0.1, h = 0.26, x = 0.08) {
  return [-x, x].map(px => {
    const p = pivot(g, px, h, 0);
    part(p, box(w, h * 0.78, w * 1.1), mat, 0, -h * 0.39, 0);
    if (boot) part(p, box(w * 1.1, h * 0.24, w * 1.5), boot, 0, -h * 0.88, 0.02);
    return p;
  });
}
function rifle(parent, c, z0 = 0.16) {
  const gun = M('#2a2d31', { metalness: 0.5, roughness: 0.4 });
  part(parent, box(0.05, 0.07, 0.34), gun, 0, -0.02, z0);
  part(parent, cyl(0.014, 0.014, 0.2, 6), gun, 0, 0, z0 + 0.26, { rx: Math.PI / 2 });
  part(parent, box(0.035, 0.1, 0.05), gun, 0, -0.09, z0 + 0.04, { rx: 0.25 });
  part(parent, box(0.04, 0.06, 0.12), gun, 0, -0.04, z0 - 0.2);
  part(parent, box(0.03, 0.025, 0.06), M(c), 0, 0.03, z0 + 0.05);
  const muzzle = pivot(parent, 0, 0, z0 + 0.37);
  return muzzle;
}

/* ================================================================ HUMAN */

// H1 Rifleman: modern infantry, helmet, vest with pouches, backpack, rifle.
export function humanRifleman(c) {
  const g = new THREE.Group(), cloth = M('#5f6b47'), vest = M('#3e4731'), boot = M('#2b2622'), skin = M('#d9a77c');
  const legs = legsPair(g, cloth, boot);
  part(g, box(0.28, 0.27, 0.17), cloth, 0, 0.4, 0);
  part(g, box(0.3, 0.21, 0.2), vest, 0, 0.42, 0);
  [-0.08, 0, 0.08].forEach(x => part(g, box(0.06, 0.07, 0.04), vest, x, 0.37, 0.11));
  part(g, box(0.07, 0.05, 0.015), M(c), 0.08, 0.48, 0.105);
  part(g, box(0.22, 0.24, 0.1), M('#4a5238'), 0, 0.44, -0.14);
  part(g, ball(0.085), skin, 0, 0.62, 0.01);
  part(g, ball(0.11, 12, 8, 0, Math.PI * 2, 0, Math.PI / 2), cloth, 0, 0.64, 0, { s: [1, 0.85, 1.08] });
  part(g, cyl(0.115, 0.12, 0.02, 12), cloth, 0, 0.645, 0);
  const sleeve = M(c);
  part(g, cyl(0.045, 0.045, 0.05, 8), sleeve, -0.18, 0.47, 0);
  const arm = pivot(g, 0.17, 0.5, 0.02);
  part(arm, box(0.07, 0.18, 0.07), cloth, 0, -0.08, 0.04, { rx: -0.9 });
  const muzzle = rifle(arm, c, 0.12);
  part(g, box(0.07, 0.16, 0.07), cloth, -0.16, 0.42, 0.1, { rx: -1.1, rz: 0.4 });
  return { g, legs, arm, muzzle, shot: 'rifle', height: 0.78 };
}

// H2 Riot trooper: heavy armor, dark visor helmet, big shield, short gun.
export function humanTrooper(c) {
  const g = new THREE.Group(), armor = M('#5d6977', { metalness: 0.3, roughness: 0.5 }), dark = M('#2c323a'), team = M(c);
  const legs = legsPair(g, armor, dark, 0.11);
  part(g, box(0.32, 0.3, 0.2), armor, 0, 0.41, 0);
  [-0.19, 0.19].forEach(x => part(g, ball(0.08, 8, 6), armor, x, 0.53, 0, { s: [1, 0.7, 1] }));
  part(g, box(0.2, 0.05, 0.02), team, 0, 0.5, 0.105);
  part(g, ball(0.12, 12, 10), armor, 0, 0.66, 0);
  part(g, ball(0.105, 12, 8, -Math.PI / 2, Math.PI, 0.9, 1.1), M('#0d1218', { metalness: 0.9, roughness: 0.1 }), 0, 0.655, 0.025);
  part(g, box(0.02, 0.06, 0.18), team, 0, 0.79, -0.01);
  const shield = pivot(g, -0.22, 0.4, 0.12);
  part(shield, box(0.035, 0.46, 0.3), M('#9fc3dd', { transparent: true, opacity: 0.55, metalness: 0.2, roughness: 0.15 }), 0, 0, 0, { ry: 0.25 });
  part(shield, box(0.04, 0.06, 0.28), team, 0.005, 0.12, 0, { ry: 0.25 });
  const arm = pivot(g, 0.19, 0.5, 0.02);
  part(arm, box(0.08, 0.18, 0.08), armor, 0, -0.08, 0.04, { rx: -0.9 });
  const gun = M('#2a2d31', { metalness: 0.5 });
  part(arm, box(0.05, 0.08, 0.22), gun, 0, -0.03, 0.17);
  part(arm, box(0.03, 0.1, 0.04), gun, 0, -0.1, 0.12);
  const muzzle = pivot(arm, 0, -0.02, 0.3);
  return { g, legs, arm, muzzle, shot: 'rifle', height: 0.85 };
}

// H3 Exo-suit marine: near-future power armor, glowing visor, heavy gun.
export function humanExo(c) {
  const g = new THREE.Group(), plate = M('#d9dde3', { metalness: 0.35, roughness: 0.45 }), joint = M('#2c3138'), team = M(c);
  const legs = [-0.09, 0.09].map(x => {
    const p = pivot(g, x, 0.28, 0);
    part(p, box(0.12, 0.13, 0.13), plate, 0, -0.06, 0);
    part(p, box(0.09, 0.08, 0.09), joint, 0, -0.15, 0);
    part(p, box(0.13, 0.1, 0.18), plate, 0, -0.23, 0.02);
    return p;
  });
  part(g, box(0.34, 0.3, 0.22), plate, 0, 0.43, 0);
  part(g, box(0.24, 0.12, 0.05), team, 0, 0.46, 0.11);
  part(g, box(0.26, 0.2, 0.12), joint, 0, 0.46, -0.16);
  [-0.06, 0.06].forEach(x => part(g, cyl(0.03, 0.04, 0.08, 8), glow(c, 1.5), x, 0.34, -0.22, { rx: Math.PI / 2 }));
  [-0.22, 0.22].forEach(x => part(g, box(0.14, 0.1, 0.18), plate, x, 0.56, 0));
  part(g, box(0.18, 0.16, 0.17), plate, 0, 0.67, 0);
  part(g, box(0.15, 0.035, 0.01), glow(c, 2.6), 0, 0.68, 0.087);
  part(g, box(0.06, 0.04, 0.06), joint, 0.11, 0.73, 0.04);
  const tip = part(g, ball(0.018, 6, 4), glow('#ffffff', 2), 0.11, 0.73, 0.075);
  const arm = pivot(g, 0.22, 0.48, 0);
  const gun = M('#3a3f47', { metalness: 0.6, roughness: 0.3 });
  part(arm, box(0.1, 0.1, 0.34), gun, 0, -0.04, 0.12);
  part(arm, cyl(0.025, 0.025, 0.12, 8), gun, 0.02, -0.02, 0.33, { rx: Math.PI / 2 });
  part(arm, cyl(0.025, 0.025, 0.12, 8), gun, -0.02, -0.06, 0.33, { rx: Math.PI / 2 });
  part(arm, box(0.104, 0.02, 0.1), team, 0, 0.01, 0.05);
  const muzzle = pivot(arm, 0, -0.04, 0.4);
  return { g, legs, arm, muzzle, tip, shot: 'rifle', height: 0.85 };
}

/* ================================================================ TIDEKIN */

// T1 Fish-folk (the current one): fins, glowing eyes, trident.
export function tidekinFish(c) {
  const g = new THREE.Group(), skin = M('#1fae9f'), belly = M('#9fe9d6'), fin = M(c, { emissive: c, emissiveIntensity: 0.25 });
  const eye = glow(c, 2.2), metal = M('#d9c47a', { metalness: 0.7, roughness: 0.3 });
  const legs = legsPair(g, M('#147e78'), null, 0.1, 0.24);
  part(g, new THREE.CapsuleGeometry(0.15, 0.2, 4, 10), skin, 0, 0.42, 0);
  part(g, ball(0.12), belly, 0, 0.4, 0.07, { s: [1, 1.2, 0.6] });
  part(g, ball(0.13, 12, 10), skin, 0, 0.7, 0.03, { s: [1, 0.9, 1.25] });
  part(g, cone(0.11, 0.3, 4), fin, 0, 0.84, -0.06, { s: [0.25, 1, 1], rx: -0.5 });
  part(g, cone(0.06, 0.2, 4), fin, -0.15, 0.7, -0.02, { s: [0.3, 1, 1], rz: 1.1 });
  part(g, cone(0.06, 0.2, 4), fin, 0.15, 0.7, -0.02, { s: [0.3, 1, 1], rz: -1.1 });
  [-0.06, 0.06].forEach(x => part(g, ball(0.035, 8, 6), eye, x, 0.73, 0.17));
  const arm = pivot(g, 0.2, 0.5, 0);
  part(arm, box(0.07, 0.2, 0.07), skin, 0, -0.08, 0);
  part(arm, cyl(0.014, 0.014, 0.8, 6), metal, 0, 0.05, 0.08);
  [-0.05, 0, 0.05].forEach(x => part(arm, cone(0.018, 0.12, 5), metal, x, 0.5, 0.08));
  part(arm, box(0.12, 0.02, 0.02), metal, 0, 0.44, 0.08);
  return { g, legs, arm, height: 0.92, swims: true };
}

// T2 Shark-folk: sleek grey-blue, white belly, dorsal fin, tail, harpoon gun.
export function tidekinShark(c) {
  const g = new THREE.Group(), skin = M('#5b7f99'), belly = M('#e8f1f4'), dark = M('#3c5a70');
  const legs = legsPair(g, dark, null, 0.1, 0.24);
  part(g, ball(0.17, 12, 10), skin, 0, 0.43, 0, { s: [1, 1.3, 1] });
  part(g, ball(0.13, 10, 8), belly, 0, 0.4, 0.07, { s: [1, 1.3, 0.6] });
  part(g, cone(0.13, 0.34, 8), skin, 0, 0.66, 0.08, { rx: 1.2 });
  part(g, cone(0.1, 0.18, 8), belly, 0, 0.6, 0.12, { rx: 1.4 });
  [-0.07, 0.07].forEach(x => part(g, ball(0.025, 6, 4), glow(c, 2), x, 0.7, 0.16));
  part(g, box(0.1, 0.012, 0.004), M('#222'), 0, 0.6, 0.235);
  part(g, cone(0.12, 0.28, 3), M(c, { emissive: c, emissiveIntensity: 0.2 }), 0, 0.72, -0.12, { s: [0.2, 1, 1.4], rx: -0.4 });
  const tail = pivot(g, 0, 0.3, -0.15);
  part(tail, cone(0.07, 0.26, 4), skin, 0, 0, -0.12, { rx: -Math.PI / 2 - 0.3, s: [0.4, 1, 1] });
  part(tail, cone(0.1, 0.14, 3), dark, 0, 0.02, -0.28, { rx: -1.2, s: [0.2, 1, 1.5] });
  const arm = pivot(g, 0.2, 0.5, 0);
  part(arm, box(0.08, 0.2, 0.08), skin, 0, -0.08, 0.04, { rx: -0.9 });
  const metal = M('#c9b37a', { metalness: 0.7, roughness: 0.3 });
  part(arm, cyl(0.02, 0.03, 0.4, 6), M('#2e3a44'), 0, -0.03, 0.2, { rx: Math.PI / 2 });
  part(arm, cone(0.035, 0.1, 4), metal, 0, -0.03, 0.44, { rx: Math.PI / 2 });
  const muzzle = pivot(arm, 0, -0.03, 0.46);
  return { g, legs, arm, tail, muzzle, height: 0.85, swims: true };
}

// T3 Turtle guardian: big shell with a team-colour rim, beak, flippers, spear.
export function tidekinTurtle(c) {
  const g = new THREE.Group(), skin = M('#7aa65a'), shell = M('#6b4f2a'), plate = M('#8a6b3a'), team = M(c, { emissive: c, emissiveIntensity: 0.3 });
  const legs = [-0.1, 0.1].map(x => { const p = pivot(g, x, 0.2, 0); part(p, cyl(0.06, 0.07, 0.2, 8), skin, 0, -0.1, 0); return p; });
  part(g, ball(0.2, 12, 10), M('#d9c27a'), 0, 0.38, 0.05, { s: [0.9, 1.1, 0.5] });
  part(g, ball(0.25, 8, 6, 0, Math.PI * 2, 0, Math.PI / 2), shell, 0, 0.3, -0.05, { rx: -Math.PI / 2, s: [1, 1, 1.2] });
  part(g, new THREE.TorusGeometry(0.25, 0.025, 6, 16), team, 0, 0.3, -0.05, { s: [1, 1.2, 1] });
  [[0, 0.38], [-0.1, 0.25], [0.1, 0.25], [0, 0.18]].forEach(([x, y]) => part(g, cyl(0.06, 0.06, 0.02, 6), plate, x, y, -0.25, { rx: Math.PI / 2 }));
  part(g, ball(0.1, 10, 8), skin, 0, 0.62, 0.1, { s: [1, 0.9, 1.2] });
  part(g, cone(0.05, 0.08, 4), M('#c9b16a'), 0, 0.6, 0.22, { rx: Math.PI / 2 });
  [-0.05, 0.05].forEach(x => part(g, ball(0.02, 6, 4), glow(c, 2), x, 0.66, 0.19));
  part(g, box(0.06, 0.18, 0.12), skin, -0.22, 0.4, 0.05, { rz: 0.6, s: [1, 1, 1] });
  const arm = pivot(g, 0.21, 0.45, 0.05);
  part(arm, box(0.06, 0.18, 0.1), skin, 0, -0.06, 0, { rz: -0.3 });
  part(arm, cyl(0.014, 0.014, 0.8, 6), M('#e8dcc0'), 0.02, 0.05, 0.08);
  part(arm, cone(0.035, 0.14, 4), M('#7fe8ff', { emissive: '#3fd8ff', emissiveIntensity: 0.8 }), 0.02, 0.52, 0.08);
  return { g, legs, arm, height: 0.8, swims: true };
}

/* ================================================================ SYNTH */

// S1 Hover drone (the current one): boxy chassis, visor, antenna, glowing ring.
export function synthHover(c) {
  const g = new THREE.Group(), body = M('#2c313b', { metalness: 0.6, roughness: 0.35 }), plate = M('#7d8796', { metalness: 0.5, roughness: 0.4 });
  const lit = glow(c, 2.5);
  const hover = pivot(g, 0, 0, 0);
  part(hover, new THREE.TorusGeometry(0.17, 0.035, 8, 22), lit, 0, 0.14, 0, { rx: Math.PI / 2 });
  part(hover, box(0.36, 0.28, 0.32), body, 0, 0.42, 0);
  part(hover, box(0.38, 0.05, 0.34), plate, 0, 0.58, 0);
  part(hover, box(0.28, 0.06, 0.02), lit, 0, 0.47, 0.165);
  part(hover, ball(0.1, 10, 6, 0, Math.PI * 2, 0, Math.PI / 2), plate, 0, 0.6, 0);
  part(hover, cyl(0.01, 0.01, 0.2, 4), plate, 0.06, 0.75, -0.04);
  const tip = part(hover, ball(0.03, 8, 6), lit, 0.06, 0.86, -0.04);
  part(hover, cyl(0.06, 0.07, 0.12, 8), body, 0, 0.27, 0);
  const arm = pivot(hover, 0.24, 0.42, 0);
  part(arm, cyl(0.05, 0.06, 0.3, 8), plate, 0, 0, 0.08, { rx: Math.PI / 2 });
  part(arm, cyl(0.03, 0.03, 0.02, 8), lit, 0, 0, 0.235, { rx: Math.PI / 2 });
  const a2 = pivot(hover, -0.24, 0.42, 0);
  part(a2, cyl(0.05, 0.06, 0.3, 8), plate, 0, 0, 0.08, { rx: Math.PI / 2 });
  const muzzle = pivot(arm, 0, 0, 0.25);
  return { g, legs: [], arm, hover, tip, muzzle, shot: 'laser', height: 0.9 };
}

// S2 Wheeled robot: three wheels and an arm, like the LeKiwi robots from Week 12.
export function synthWheeled(c) {
  const g = new THREE.Group(), white = M('#e9ecef', { roughness: 0.4 }), dark = M('#26292e', { metalness: 0.4 }), lit = glow(c, 2.4);
  const wheels = [];
  for (let i = 0; i < 3; i++) {
    const a = i * Math.PI * 2 / 3 + Math.PI / 6, p = pivot(g, Math.sin(a) * 0.17, 0.08, Math.cos(a) * 0.17);
    p.rotation.y = a;
    part(p, cyl(0.08, 0.08, 0.05, 12), dark, 0, 0, 0, { rz: Math.PI / 2 });
    part(p, cyl(0.03, 0.03, 0.055, 8), lit, 0, 0, 0, { rz: Math.PI / 2 });
    wheels.push(p);
  }
  part(g, cyl(0.22, 0.22, 0.08, 6), white, 0, 0.16, 0);
  part(g, cyl(0.225, 0.225, 0.015, 6), M(c), 0, 0.2, 0);
  part(g, cyl(0.06, 0.08, 0.26, 8), dark, 0, 0.33, -0.04);
  part(g, box(0.2, 0.12, 0.12), white, 0, 0.5, -0.04);
  part(g, box(0.16, 0.04, 0.01), lit, 0, 0.51, 0.025);
  part(g, cyl(0.01, 0.01, 0.14, 4), dark, -0.07, 0.62, -0.06);
  const tip = part(g, ball(0.022, 6, 4), lit, -0.07, 0.7, -0.06);
  const arm = pivot(g, 0.1, 0.24, 0.08);
  const seg = pivot(arm, 0, 0, 0); seg.rotation.x = -0.5;
  part(seg, box(0.05, 0.22, 0.05), white, 0, 0.11, 0);
  const el = pivot(seg, 0, 0.22, 0); el.rotation.x = 1.6;
  part(el, box(0.045, 0.2, 0.045), white, 0, 0.1, 0);
  part(el, cyl(0.025, 0.03, 0.06, 8), dark, 0, 0.22, 0);
  part(el, cyl(0.015, 0.015, 0.02, 8), lit, 0, 0.26, 0);
  const muzzle = pivot(el, 0, 0.27, 0);
  return { g, legs: [], wheels, arm, tip, muzzle, shot: 'laser', height: 0.75 };
}

// S3 Walker mech: two bent legs, cockpit body, two cannons, glowing visor.
export function synthMech(c) {
  const g = new THREE.Group(), hull = M('#4a5160', { metalness: 0.5, roughness: 0.4 }), dark = M('#1f232a', { metalness: 0.5 }), lit = glow(c, 2.5);
  const legs = [-0.12, 0.12].map(x => {
    const p = pivot(g, x, 0.36, 0);
    part(p, box(0.07, 0.2, 0.07), dark, 0, -0.08, 0.05, { rx: -0.5 });
    part(p, box(0.06, 0.2, 0.06), hull, 0, -0.22, 0.02, { rx: 0.45 });
    part(p, box(0.12, 0.04, 0.18), dark, 0, -0.34, 0.04);
    return p;
  });
  const bodyP = pivot(g, 0, 0, 0);
  part(bodyP, box(0.36, 0.2, 0.3), hull, 0, 0.46, 0);
  part(bodyP, box(0.3, 0.07, 0.02), lit, 0, 0.48, 0.155);
  part(bodyP, box(0.38, 0.04, 0.32), M(c), 0, 0.57, 0);
  [-0.08, 0.08].forEach(x => part(bodyP, cyl(0.03, 0.03, 0.06, 6), dark, x, 0.4, -0.17, { rx: Math.PI / 2 }));
  const tip = part(bodyP, ball(0.02, 6, 4), lit, 0.14, 0.6, -0.1);
  const arm = pivot(bodyP, 0.23, 0.46, 0);
  part(arm, box(0.08, 0.1, 0.12), dark, 0, 0, 0);
  part(arm, cyl(0.035, 0.04, 0.28, 8), hull, 0, 0, 0.16, { rx: Math.PI / 2 });
  const a2 = pivot(bodyP, -0.23, 0.46, 0);
  part(a2, box(0.08, 0.1, 0.12), dark, 0, 0, 0);
  part(a2, cyl(0.035, 0.04, 0.28, 8), hull, 0, 0, 0.16, { rx: Math.PI / 2 });
  const muzzle = pivot(arm, 0, 0, 0.31);
  return { g, legs, arm, bodyP, tip, muzzle, shot: 'laser', height: 0.7 };
}

/* ================================================================ XENO */

// X1 Grey: the classic alien. Thin body, big head, huge black eyes, glowing orb.
export function xenoGrey(c) {
  const g = new THREE.Group(), skin = M('#a9b3ad', { roughness: 0.5 }), suit = M('#2b2f3a', { roughness: 0.4, metalness: 0.3 });
  const eyes = M('#07080a', { roughness: 0.15, metalness: 0.1 }), shine = M('#ffffff', { emissive: '#ffffff', emissiveIntensity: 1 });
  const legs = [-0.06, 0.06].map(x => { const p = pivot(g, x, 0.28, 0); part(p, cyl(0.03, 0.025, 0.28, 6), suit, 0, -0.14, 0); return p; });
  part(g, new THREE.CapsuleGeometry(0.1, 0.16, 4, 10), suit, 0, 0.42, 0);
  part(g, box(0.02, 0.18, 0.005), glow(c, 2), 0, 0.42, 0.1);
  part(g, cyl(0.03, 0.04, 0.08, 6), skin, 0, 0.58, 0);
  part(g, ball(0.16, 14, 12), skin, 0, 0.72, 0.01, { s: [1, 1.15, 1.05] });
  part(g, ball(0.09, 12, 10), skin, 0, 0.62, 0.05, { s: [0.7, 0.8, 0.8] });
  [-1, 1].forEach(s => { part(g, ball(0.07, 12, 10), eyes, s * 0.07, 0.71, 0.135, { s: [0.75, 1.3, 0.55], rz: s * 0.45 }); part(g, ball(0.012, 6, 4), shine, s * 0.06, 0.74, 0.17); });
  part(g, cyl(0.022, 0.018, 0.22, 6), skin, -0.15, 0.45, 0.02, { rz: 0.15 });
  const arm = pivot(g, 0.14, 0.53, 0);
  part(arm, cyl(0.022, 0.018, 0.22, 6), skin, 0, -0.1, 0.05, { rx: -0.6 });
  part(arm, ball(0.06, 12, 10), glow(c, 2.6), 0, -0.18, 0.15);
  const muzzle = pivot(arm, 0, -0.18, 0.15);
  return { g, legs, arm, muzzle, shot: 'orb', height: 0.9 };
}

// X2 Blob: a jelly alien with a glowing core and eyes on stalks. It wobbles instead of walking.
export function xenoBlob(c) {
  const g = new THREE.Group();
  const wobble = pivot(g, 0, 0, 0);
  const jelly = M(c, { transparent: true, opacity: 0.55, roughness: 0.15, metalness: 0, emissive: c, emissiveIntensity: 0.2, flatShading: false });
  part(wobble, ball(0.28, 18, 14), jelly, 0, 0.26, 0, { s: [1, 0.85, 1] });
  part(wobble, ball(0.1, 12, 10), glow('#ffffff', 2.8), 0, 0.26, 0);
  part(wobble, ball(0.22, 12, 10), M('#3c6b1a', { transparent: true, opacity: 0.35 }), 0, 0.2, 0, { s: [1.2, 0.4, 1.2] });
  const stalks = [];
  [[-0.1, 0.03], [0.1, 0.03], [0, -0.05]].forEach(([x, z], i) => {
    const p = pivot(wobble, x, 0.45, z);
    part(p, cyl(0.015, 0.02, 0.18, 6), jelly, 0, 0.09, 0);
    part(p, ball(0.045, 10, 8), M('#ffffff'), 0, 0.2, 0);
    part(p, ball(0.022, 8, 6), M('#101010'), 0, 0.2, 0.035);
    p.rotation.z = x * 2; p.userData.phase = i; stalks.push(p);
  });
  const arm = pivot(wobble, 0.2, 0.25, 0.1);
  part(arm, ball(0.07, 10, 8), jelly, 0, 0, 0.05, { s: [0.8, 0.8, 1.6] });
  const muzzle = pivot(arm, 0, 0, 0.15);
  return { g, legs: [], arm, wobble, stalks, muzzle, shot: 'acid', height: 0.68 };
}

// X3 Reptile hunter: a lizard-like warrior with a crest, a tail, glowing eyes and arm blades.
export function xenoReptile(c) {
  const g = new THREE.Group(), scale = M('#3f5a3a', { roughness: 0.55 }), belly = M('#a8b07a'), dark = M('#24301f'), lit = glow(c, 2.4);
  const legs = [-0.09, 0.09].map(x => {
    const p = pivot(g, x, 0.3, -0.02);
    part(p, box(0.08, 0.16, 0.09), scale, 0, -0.06, 0.03, { rx: -0.4 });
    part(p, box(0.06, 0.16, 0.06), scale, 0, -0.19, -0.01, { rx: 0.5 });
    part(p, box(0.08, 0.04, 0.14), dark, 0, -0.28, 0.03);
    return p;
  });
  const bodyP = pivot(g, 0, 0, 0);
  part(bodyP, ball(0.16, 12, 10), scale, 0, 0.44, 0, { s: [1, 1.2, 0.9], rx: 0.25 });
  part(bodyP, ball(0.12, 10, 8), belly, 0, 0.42, 0.06, { s: [0.9, 1.2, 0.6], rx: 0.25 });
  part(bodyP, ball(0.1, 12, 10), scale, 0, 0.66, 0.08, { s: [0.9, 0.85, 1.3] });
  part(bodyP, box(0.12, 0.05, 0.12), belly, 0, 0.62, 0.17);
  [-0.045, 0.045].forEach(x => part(bodyP, ball(0.022, 8, 6), lit, x, 0.69, 0.17));
  [0, 1, 2, 3].forEach(i => part(bodyP, cone(0.03, 0.12 - i * 0.015, 4), M(c, { emissive: c, emissiveIntensity: 0.5 }), 0, 0.76 - i * 0.07, 0.04 - i * 0.07, { rx: -0.7 }));
  const tail = pivot(g, 0, 0.32, -0.12);
  part(tail, cone(0.07, 0.4, 6), scale, 0, -0.03, -0.18, { rx: -Math.PI / 2 - 0.25 });
  [-1, 1].forEach(s => {
    const p = s > 0 ? pivot(bodyP, 0.19, 0.5, 0.02) : pivot(bodyP, -0.19, 0.5, 0.02);
    part(p, box(0.06, 0.2, 0.06), scale, 0, -0.08, 0.04, { rx: -0.7 });
    part(p, cone(0.025, 0.24, 3), M('#e9ffd0', { emissive: c, emissiveIntensity: 0.9, metalness: 0.4 }), s * 0.03, -0.12, 0.2, { rx: Math.PI / 2 });
    if (s > 0) g.userData.arm = p;
  });
  return { g, legs, arm: g.userData.arm, bodyP, tail, height: 0.85 };
}

export const OPTIONS = {
  human: [['H1', 'Rifleman', humanRifleman, 'Modern infantry: helmet, vest with pouches, backpack, rifle.'],
          ['H2', 'Riot trooper', humanTrooper, 'Heavy armor, dark visor, big shield (fits the Shield ability).'],
          ['H3', 'Exo-suit marine', humanExo, 'Near-future power armor with a glowing visor and a heavy gun.']],
  tidekin: [['T1', 'Fish-folk', tidekinFish, 'The current one: fins, glowing eyes, trident.'],
            ['T2', 'Shark-folk', tidekinShark, 'Sleek shark warrior with a dorsal fin, tail and harpoon gun.'],
            ['T3', 'Turtle guardian', tidekinTurtle, 'Big shell with a team-colour rim, beak, flippers, glowing spear.']],
  synth: [['S1', 'Hover drone', synthHover, 'The current one: floating chassis, visor, antenna.'],
          ['S2', 'Wheeled robot', synthWheeled, 'Three wheels and an arm, like the LeKiwi robots from Week 12.'],
          ['S3', 'Walker mech', synthMech, 'Two bent legs, cockpit body, twin cannons.']],
  xeno: [['X1', 'Grey', xenoGrey, 'The classic alien: thin body, big head, black eyes, energy orb.'],
         ['X2', 'Blob', xenoBlob, 'A jelly alien with a glowing core and eyes on stalks. It wobbles.'],
         ['X3', 'Reptile hunter', xenoReptile, 'Lizard-like warrior with a crest, tail, glowing eyes, arm blades.']],
};
