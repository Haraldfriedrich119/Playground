// Things of the flat that several shots share
import * as THREE from "three";
import { ConvexGeometry } from "three/examples/jsm/geometries/ConvexGeometry.js";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { surf, type Lamp, type Shot, type View, type V3 } from "./engine";
import { V, blades, cover, drape, fluff, leafMat, leaves, mix, person, pillow, plain, rad, Set3, surface, tex, wobble, type Person } from "./kit";
void ConvexGeometry; void mix;

export const FPS = 24;
export const DUR = { first: 3.45, boxes: 4.4, front: 2.65, mail: 1.55, sit: 4.65, hook: 5.65, close: 6.55, pick: 5.25, talk: 4.3, walk: 2.45, lock: 1.75, shower: 1.9, bath: 4.6, window: 1.55, escape: 2.1, street: 6.6, police: 2.7, officer: 5.75, door: 5.65 };
export type ShotName = keyof typeof DUR;
export const BED = 0.53;
export const MOON: V3 = [0.55, 0.68, 1], WARM: V3 = [1, 0.8, 0.56], TUNG: V3 = [1, 0.7, 0.42], SODIUM: V3 = [1, 0.66, 0.34], SCREEN: V3 = [0.74, 0.85, 1];

export interface Mats { floor: THREE.Material; wall: THREE.Material; white: THREE.Material; brass: THREE.Material; linen: THREE.Material; wood: THREE.Material; ceil: THREE.Material; dark: THREE.Material }
export const mats = async (): Promise<Mats> => {
  const [floor, wall, linen, wood, pn] = await Promise.all([surface("laminate_floor_02", 1.6, { bump: 0.8, rough: 0.85, turn: true }), surface("painted_plaster_wall", 2.2, { color: [0.84, 0.82, 0.78], bump: 0.7, world: true }), surface("rough_linen", 0.35, { color: [0.78, 0.8, 0.86], bump: 0.8, sheen: 0.6, rough: 1 }), surface("laminate_floor_03", 0.9, { color: [0.5, 0.52, 0.55], bump: 0.8 }), tex("ph/painted_plaster_wall/nor.jpg", false)]);
  return { floor, wall, linen, wood, white: surf({ color: [0.62, 0.6, 0.56], rough: 0.4, detail: pn, detailScale: 3.5, detailAmt: 0.10, vary: 0.05 }), brass: plain([0.42, 0.42, 0.42], 0.3, 1), ceil: surf({ color: [0.72, 0.71, 0.68], rough: 0.92, detail: pn, detailScale: 0.8, detailAmt: 0.3 }), dark: plain([0.02, 0.02, 0.02], 0.5) };
};

/** eyes, not a camera: pos(t) and look(t) plus drift, breathing and steps */
export const eyes = (o: { pos: (t: number) => V3; look: (t: number) => V3; lens?: number | ((t: number) => number); roll?: number; amp?: number; walk?: number | ((t: number) => number); seed?: number; fstop?: number; focus?: number | ((t: number) => number); step?: number }) => (t: number): View => {
  const { amp = 1, seed = 1, roll = 0 } = o, w = typeof o.walk === "function" ? o.walk(t) : o.walk ?? 0, st = t * 6.283 * (o.step ?? 1.75); const p = V(...o.pos(t)), l = V(...o.look(t));
  p.add(V(wobble(t, seed, 0.012), wobble(t, seed + 1, 0.01), wobble(t, seed + 2, 0.008) + 0.004 * Math.sin((t * 6.283) / 2.6)).multiplyScalar(amp)).add(V(0.014 * Math.sin(st / 2), 0, 0.019 * Math.abs(Math.sin(st / 2)) - 0.01).multiplyScalar(w));
  l.add(V(wobble(t, seed + 3, 0.03), wobble(t, seed + 4, 0.02), wobble(t, seed + 5, 0.03)).multiplyScalar(amp)); const f = typeof o.focus === "function" ? o.focus(t) : o.focus;
  return { pos: p, look: l, lens: typeof o.lens === "function" ? o.lens(t) : o.lens ?? 22, roll: roll + amp * wobble(t, seed + 6, 1.5) + w * 0.7 * Math.sin(st / 2), fstop: o.fstop ?? 5.6, focus: f ?? l.distanceTo(p) };
};
export const shot = (S: Set3, o: Omit<Shot, "root" | "lamps" | "ambient"> & { ambient?: V3 }): Shot => ({ root: S.root, lamps: S.lamps, ambient: [0.01, 0.014, 0.022].map((x) => x * 0.35) as V3, ...o });

// ---------- phone ----------
const rrect = (w: number, h: number, r: number) => { const s = new THREE.Shape(); const x = -w / 2, y = -h / 2; s.moveTo(x + r, y); s.lineTo(x + w - r, y); s.absarc(x + w - r, y + r, r, -Math.PI / 2, 0, false); s.lineTo(x + w, y + h - r); s.absarc(x + w - r, y + h - r, r, 0, Math.PI / 2, false); s.lineTo(x + r, y + h); s.absarc(x + r, y + h - r, r, Math.PI / 2, Math.PI, false); s.lineTo(x, y + r); s.absarc(x + r, y + r, r, Math.PI, Math.PI * 1.5, false); return s; };
export const phone = async (S: Set3, glow = 1.5) => {
  const g = new THREE.Group(); S.add(g); const W = 0.0715, H = 0.147, D = 0.0078; const body = new THREE.ExtrudeGeometry(rrect(W - 0.0024, H - 0.0024, 0.0095), { depth: D - 0.0024, bevelEnabled: true, bevelThickness: 0.0012, bevelSize: 0.0012, bevelSegments: 4, curveSegments: 14 }); body.translate(0, 0, 0.0012); S.mesh(body, plain([0.055, 0.057, 0.062], 0.3, 0.85), g);
  const glass = new THREE.ShapeGeometry(rrect(W - 0.0022, H - 0.0022, 0.009), 14); glass.translate(0, 0, D + 0.0001); S.mesh(glass, plain([0.004, 0.004, 0.005], 0.07), g);
  const sg = new THREE.ShapeGeometry(rrect(0.0665, 0.142, 0.0075), 14); const p = sg.attributes.position, uv = new Float32Array(p.count * 2); for (let i = 0; i < p.count; i++) uv.set([p.getX(i) / 0.0665 + 0.5, p.getY(i) / 0.142 + 0.5], i * 2); sg.setAttribute("uv", new THREE.BufferAttribute(uv, 2)); sg.translate(0, 0, D + 0.0003);
  const em = surf({ color: [0.004, 0.004, 0.005], rough: 0.07, emissive: [1.3, 1.3, 1.3], emissiveMap: await tex("call_screen.png", true, true, false) }); S.mesh(sg, em, g);
  const l = S.area([0, 0, 1], 0.062, glow, SCREEN, [0, 0, 2], { sizeY: 0.135, moves: true, peak: glow, cone: 150, spec: 1, update: (_, q) => { q.pos.set(0, 0, 0.012).applyMatrix4(g.matrixWorld); q.look!.set(0, 0, 1).applyMatrix4(g.matrixWorld); q.up!.set(0, 1, 0).transformDirection(g.matrixWorld); } }); l.up = V(0, 1, 0);
  return { g, lamp: l, bright: (k: number) => { l.power = glow * k; em.uniforms.uEmi.value.setScalar(1.3 * k); } };
};

// ---------- doors and walls ----------
export const doorSet = (S: Set3, M: Mats, o: { loc?: V3; rz?: number; open?: number; W?: number; H?: number; gap?: number; paint?: THREE.Material; stop?: boolean } = {}) => {
  const { loc = [0, 0, 0], rz = 0, open = 0, W = 0.82, H = 2.02, gap = 0.012 } = o, w = M.white, lw = o.paint ?? w; const rt = new THREE.Group(), hg = new THREE.Group(); S.add(rt); rt.add(hg); hg.position.set(-W / 2, 0.03, 0); const leaf = new THREE.Group(); leaf.position.set(W / 2, -0.03, 0); hg.add(leaf);
  for (const x of [-1, 1]) { S.box([0.045, 0.15, H], [x * (W / 2 + 0.0225), 0.05, H / 2], w, 0.003, undefined, rt); for (const y of [-0.008, 0.128]) S.box([0.07, 0.018, H + 0.02], [x * (W / 2 + 0.05), y, (H + 0.02) / 2], w, 0.005, undefined, rt); if (o.stop) S.box([0.016, 0.036, H], [x * (W / 2 - 0.008), 0.064, H / 2], w, 0.002, undefined, rt); }
  for (const x of [-1, 1]) S.box([0.006, 0.030, H], [x * (W / 2 + 0.0005), 0.031, H / 2], M.dark, 0, undefined, rt); // rubber seal: no light through the gap
  S.box([W + 0.09, 0.15, 0.045], [0, 0.05, H + 0.0225], w, 0.003, undefined, rt); for (const y of [-0.009, 0.129]) S.box([W + 0.17, 0.02, 0.07], [0, y, H + 0.0555], w, 0.005, undefined, rt);
  S.box([W - 0.006, 0.038, H - gap - 0.003], [0, 0.03, gap + (H - gap - 0.003) / 2], lw, 0.003, undefined, leaf); const s = (W - 0.27) / 0.55;
  for (const y of [0.008, 0.052]) for (const [z0, z1] of [[0.2, 0.86], [1.06, 1.86]]) for (const [d, e] of [[0, 0.0125], [0.017, 0.007]]) { for (const x of [-1, 1]) S.box([0.018, e, z1 - z0 - 2 * d], [x * (0.27 * s - d), y, (z0 + z1) / 2], lw, 0.0045, undefined, leaf); for (const z of [z0 + d, z1 - d]) S.box([0.54 * s + 0.018 - 2 * d, e + 0.0004, 0.018], [0, y, z], lw, 0.0045, undefined, leaf); }
  const hx = W / 2 - 0.075; for (const [y, sg] of [[0.008, -1], [0.052, 1]]) { S.box([0.04, 0.007, 0.21], [hx, y, 1.0], M.brass, 0.003, undefined, leaf); S.cyl(0.0095, 0.05, [hx, y + sg * 0.025, 1.04], M.brass, [Math.PI / 2, 0, 0], leaf); S.cyl(0.0095, 0.125, [hx - 0.05, y + sg * 0.05, 1.04], M.brass, [0, Math.PI / 2, 0], leaf); S.cyl(0.011, 0.004, [hx, y + sg * 0.005, 0.94], M.brass, [Math.PI / 2, 0, 0], leaf); S.box([0.0022, 0.0045, 0.010], [hx, y + sg * 0.0065, 0.938], M.dark, 0, undefined, leaf); for (const z of [0.908, 1.092]) S.cyl(0.0035, 0.0025, [hx, y + sg * 0.0042, z], M.brass, [Math.PI / 2, 0, 0], leaf); }
  const turn = new THREE.Group(); turn.position.set(hx, 0.064, 0.945); leaf.add(turn); S.box([0.011, 0.02, 0.036], [0, 0, 0], M.brass, 0.004, undefined, turn); S.cyl(0.013, 0.006, [0, -0.008, 0], M.brass, [Math.PI / 2, 0, 0], turn);
  for (const z of [0.25, 1.75]) S.cyl(0.007, 0.09, [-W / 2 + 0.002, 0.004, z], M.brass, [0, 0, 0], leaf);
  hg.rotation.z = rad(open); rt.position.set(...loc); rt.rotation.z = rz; rt.updateMatrixWorld(true); return { rt, hg, turn, leaf };
};
export const wallDoor = (S: Set3, M: Mats, y: number, x0: number, x1: number, xd: number, o: { H?: number; W?: number; m?: THREE.Material; sk?: boolean } = {}) => {
  const { H = 2.6, W = 0.82, m = M.wall, sk = true } = o, a = xd - W / 2 - 0.045, b = xd + W / 2 + 0.045; S.box([a - x0, 0.12, H], [(a + x0) / 2, y + 0.06, H / 2], m, 0); S.box([x1 - b, 0.12, H], [(x1 + b) / 2, y + 0.06, H / 2], m, 0); S.box([b - a, 0.12, H - 2.065], [xd, y + 0.06, (H + 2.065) / 2], m, 0);
  for (const [u, v] of [[x0, a - 0.045], [b + 0.045, x1]]) if (sk && v - u > 0.02) S.box([v - u, 0.016, 0.08], [(u + v) / 2, y - 0.008, 0.04], M.white, 0.004);
};

// ---------- bedroom, seen from the floor ----------
export const bedroom = async (S: Set3, M: Mats, dust = 0.5) => {
  const [under, wall, wood, linen, matt, slat] = await Promise.all([surface("laminate_floor_02", 1.6, { turn: true, bump: 0.8, dust, color: [0.9, 0.88, 0.86] }), surface("painted_plaster_wall", 2.2, { color: [0.86, 0.84, 0.8], bump: 0.7 }), surface("laminate_floor_03", 0.9, { color: [0.5, 0.48, 0.45], bump: 0.9, dust: 0.3, vary: 0.25 }), surface("rough_linen", 0.35, { color: [0.78, 0.8, 0.86], bump: 0.9, sheen: 0.6, trans: 0.16, transColor: [0.55, 0.56, 0.6] }), surface("waffle_pique_cotton", 0.2, { color: [0.42, 0.48, 0.56], sat: 0.08, bump: 1 }), surface("laminate_floor_03", 0.9, { turn: true, color: [0.52, 0.49, 0.45], bump: 0.9, dust: 0.3, vary: 0.3 })]);
  S.box([6, 6, 0.02], [0, -1.5, -0.0102], under, 0); S.box([6, 0.1, 2.6], [0, 1.55, 1.3], wall, 0); S.box([0.1, 6, 2.6], [-1.65, -1.4, 1.3], wall, 0); S.box([6, 0.016, 0.07], [0, 1.492, 0.035], M.white, 0.004); S.box([0.016, 6, 0.07], [-1.592, -1.4, 0.035], M.white, 0.004);
  for (const x of [-1, 1]) for (const y of [0.05, 1.4]) S.box([0.07, 0.07, BED], [x, y, BED / 2], wood, 0.006); for (const y of [0.03, 1.42]) S.box([2.06, 0.028, 0.15], [0, y, BED + 0.05], wood, 0.005); for (const x of [-1.02, 1.02]) S.box([0.028, 1.4, 0.15], [x, 0.72, BED + 0.05], wood, 0.005); S.box([2, 0.05, 0.04], [0, 0.72, BED], wood, 0.003);
  for (let i = 0; i < 15; i++) S.box([0.075, 1.36, 0.016], [-0.94 + i * 0.134, 0.72, BED + 0.035 + 0.002 * (i % 3)], slat, 0.003, [0, 0, 0.004 * (((i * 7) % 5) - 2)]);
  S.box([2, 1.36, 0.2], [0, 0.72, BED + 0.152], matt, 0.05); S.mesh(drape(-1, 1.02, -0.005, BED - 0.085, BED + 0.27, 3.1, 0.026), linen); const fl = S.mesh(fluff(1000, [-1, 1], [-0.15, 1.45], 4), plain([0.42, 0.4, 0.38], 0.95, 0, { cast: true })); fl.userData.noBounce = fl.userData.noVpl = true; return { wood, linen };
};
export const clutter = async (S: Set3) => {
  const crump = (() => { const g = new THREE.PlaneGeometry(0.075, 0.15, 24, 48), p = g.attributes.position; for (let i = 0; i < p.count; i++) { const x = p.getX(i), y = p.getY(i); p.setZ(i, 0.0035 + 0.006 * Math.abs(Math.sin(x * 30 + y * 22)) * Math.abs(y) * 9 * 0.4 + 0.0025 * Math.abs(wobble(x * 60, 3, 1) + wobble(y * 40, 8, 1))); } g.computeVertexNormals(); return g; })();
  const c = document.createElement("canvas"); c.width = 300; c.height = 600; const x = c.getContext("2d")!; x.fillStyle = "#eceae2"; x.fillRect(0, 0, 300, 600); x.fillStyle = "#333"; x.font = "bold 30px monospace"; x.fillText("FRESH MARKET", 42, 60); x.font = "19px monospace"; ["BREAD       2.49", "MILK 1L     1.29", "LIGHT BULB  3.99", "TAPE        1.79", "PASTA       0.99", "SOAP        2.19", "----------------", "TOTAL      12.74", "CASH       20.00", "CHANGE      7.26"].forEach((s, i) => x.fillText(s, 52, 130 + i * 34)); for (let i = 0; i < 60; i++) x.fillRect(50 + i * 3.4, 500, (i * 7) % 3 + 0.6, 50); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; t.userData.avg = [0.7, 0.7, 0.66];
  const r = S.mesh(crump, surf({ map: t, rough: 0.7, trans: 0.3 })); r.position.set(-0.115, 0.02, 0); r.rotation.z = 0.5; S.cyl(0.0036, 0.138, [0.16, -0.1, 0.0038], plain([0.02, 0.03, 0.09], 0.22), [Math.PI / 2, 0, -0.5]); S.cyl(0.0039, 0.03, [0.129, -0.156, 0.0041], plain([0.6, 0.6, 0.62], 0.25, 1), [Math.PI / 2, 0, -0.5]);
  const tie = S.mesh(new THREE.TorusGeometry(0.021, 0.0024, 14, 90), plain([0.05, 0.02, 0.03], 0.9, 0, { sheen: 1 })); tie.position.set(-0.03, -0.09, 0.0026); tie.scale.set(1, 0.86, 1); S.cyl(0.0115, 0.0018, [-0.17, 0.18, 0.0012], plain([0.72, 0.58, 0.36], 0.3, 1));
};
export const lyingMan = async (S: Set3, loc: V3) => { const m = await person("man_lying"); m.group.position.set(...loc); S.add(m.group); return m; };
/** ribcage: in 40 %, out 60 % of 3.9 s */
export const breath = (t: number, period = 3.9) => { const x = ((((t / period) % 1) + 1) % 1); return x < 0.4 ? Math.sin((Math.PI * x) / 0.8) : Math.cos((Math.PI * (x - 0.4)) / 1.2); };

// ---------- knife ----------
/** 20 cm chef's knife, origin in the middle of the handle, blade along +Y, edge down (-Z) */
export const knife = async (S: Set3) => {
  const g = new THREE.Group(); S.add(g); const L = 0.2, H = 0.044, nx = 90, nz = 22; const top = (u: number) => 0.012 - 0.022 * Math.max(0, (u - 0.45) / 0.55) ** 2.2, bot = (u: number) => 0.012 - H + (H - 0.022) * Math.max(0, (u - 0.3) / 0.7) ** 2.6;
  const side = (s: number) => { const p: number[] = [], uv: number[] = [], ix: number[] = []; for (let i = 0; i <= nx; i++) for (let j = 0; j <= nz; j++) { const u = i / nx, k = j / nz, z = top(u) + (bot(u) - top(u)) * k, th = 0.0011 * (1 - 0.35 * u) * (k < 0.86 ? 1 - k * 0.62 : (0.467 * (1 - k)) / 0.14 + 0.02); p.push(s * th, L * u + 0.062, z); uv.push(u * 4, k); if (i < nx && j < nz) { const a = i * (nz + 1) + j, b = a + nz + 1; ix.push(a, b, b + 1, a, b + 1, a + 1); } } const q = new THREE.BufferGeometry(); q.setAttribute("position", new THREE.Float32BufferAttribute(p, 3)); q.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2)); q.setIndex(ix); q.computeVertexNormals(); return q; };
  const c = document.createElement("canvas"); c.width = 1024; c.height = 256; const x = c.getContext("2d")!; x.fillStyle = "#b4b4b4"; x.fillRect(0, 0, 1024, 256); for (let i = 0; i < 5200; i++) { const a = ((i * 7919) % 1000) / 1000, b = ((i * 104729) % 1000) / 1000, d = ((i * 1299709) % 1000) / 1000; const v = 120 + 110 * d; x.strokeStyle = `rgba(${v},${v},${v},.30)`; x.lineWidth = 0.7; x.beginPath(); x.moveTo(a * 1024, b * 256); x.lineTo(a * 1024 + 5, b * 256 + 24 + 30 * d); x.stroke(); } for (let i = 0; i < 26; i++) { x.strokeStyle = "rgba(255,255,255,.35)"; x.lineWidth = 0.8; const a = ((i * 7919) % 997) / 997, b = ((i * 104729) % 991) / 991; x.beginPath(); x.moveTo(a * 1024, b * 256); x.lineTo(a * 1024 + 130 * b, b * 256 + 26 * a); x.stroke(); } const rt = new THREE.CanvasTexture(c); rt.wrapS = THREE.RepeatWrapping; rt.anisotropy = 4;
  const steel = surf({ color: [0.62, 0.63, 0.65], rough: 0.36, metal: 1, roughMap: rt }); S.mesh(side(-1), steel, g); S.mesh(side(1), steel, g); const st = plain([0.6, 0.61, 0.63], 0.22, 1), hm = plain([0.02, 0.018, 0.017], 0.4, 0, { vary: 0.2 });
  S.box([0.0175, 0.118, 0.027], [0, 0, -0.004], hm, 0.0075, undefined, g); S.box([0.0025, 0.12, 0.0275], [0, 0, -0.004], st, 0.001, undefined, g); S.box([0.0155, 0.012, 0.0285], [0, 0.06, -0.004], st, 0.004, undefined, g); for (const y of [-0.035, 0, 0.035]) S.cyl(0.0032, 0.0182, [0, y, -0.004], st, [0, Math.PI / 2, 0], g); return g;
};

// ---------- people of the night ----------
export const place = (S: Set3, p: Person, loc: V3, rz = 0) => { p.group.position.set(...loc); p.group.rotation.z = rz; S.add(p.group); return p; };
export const hedge = (S: Set3, x0: number, x1: number, y0: number, y1: number, h: number, n: number, z = 0, seed = 8) => { S.box([x1 - x0 - 0.1, y1 - y0 - 0.1, h - 0.06], [(x0 + x1) / 2, (y0 + y1) / 2, z + (h - 0.06) / 2], plain([0.008, 0.012, 0.006], 0.9), 0.05); const l = S.mesh(leaves(x0, x1, y0, y1, h, n, seed), leafMat()); l.position.z = z; l.userData.noBounce = l.userData.noVpl = true; return l; };
export const grass = (S: Set3, x: [number, number], y: [number, number], n: number, seed = 3, big = 1, z = 0) => { const l = S.mesh(blades(x, y, n, seed, big), leafMat()); l.position.z = z; l.userData.noBounce = l.userData.noVpl = true; return l; };
export const letters = async (S: Set3, c: THREE.Vector3) => { const g = new THREE.Group(); S.add(g); const [a, b] = await Promise.all([tex("letter0.png", true, true, false), tex("letter1.png", true, true, false)]); for (let i = 0; i < 3; i++) { const q = S.mesh(new THREE.PlaneGeometry(0.22, 0.11, 24, 12), surf({ map: i % 2 ? b : a, rough: 0.75, trans: 0.2 }), g); const p = q.geometry.attributes.position; for (let k = 0; k < p.count; k++) p.setZ(k, 0.006 * Math.cos(p.getX(k) * 9 + i) + 0.001); q.geometry.computeVertexNormals(); q.position.set(c.x - 0.055 - 0.008 * i, c.y + 0.015 * i, c.z + 0.012 + 0.003 * i); q.rotation.set(rad(24), rad(-12), rad(12 + 7 * i), "ZYX"); const e = S.box([0.22, 0.11, 0.0016], [0, 0, -0.001], plain([0.7, 0.68, 0.63], 0.8), 0, undefined, q); e.visible = false; } return g; };
export const strobe = (S: Set3, spots: number[][], look: V3, power: number) => spots.map((p, i) => S.area(p as V3, 0.22, power, [0.05, 0.16, 1], look, { peak: power, update: (t, l) => { const k = (((t * 1.2 - 0.5 * i) % 1) + 1) % 1; /* same as Blender: 2.4 soft flashes a second; 7 hard ones are a risk for photosensitive viewers */ l.power = power * (0.012 + (k < 0.42 ? 0.85 * Math.sin((Math.PI * k) / 0.42) ** 2 : 0)); } }));
export const vestTexture = (m: THREE.Mesh) => {
  const uv = m.geometry.attributes.uv as THREE.BufferAttribute; let a = 9, b = -9, c0 = 9, d = -9; for (let i = 0; i < uv.count; i++) { a = Math.min(a, uv.getX(i)); b = Math.max(b, uv.getX(i)); c0 = Math.min(c0, uv.getY(i)); d = Math.max(d, uv.getY(i)); } const n = new Float32Array(uv.count * 2); for (let i = 0; i < uv.count; i++) n.set([(uv.getX(i) - a) / (b - a), (uv.getY(i) - c0) / (d - c0)], i * 2); m.geometry.setAttribute("uv", new THREE.BufferAttribute(n, 2));
  const px = 1600, W = Math.round((b - a) * px), H = Math.round((d - c0) * px), c = document.createElement("canvas"); c.width = W; c.height = H; const x = c.getContext("2d")!; x.fillStyle = "#17181b"; x.fillRect(0, 0, W, H); x.strokeStyle = "#0c0d0f"; x.lineWidth = 3; for (let i = 0; i < 7; i++) { const y = H * (0.42 + i * 0.075); x.strokeRect(W * 0.12, y, W * 0.76, 22); } x.strokeStyle = "#050506"; x.lineWidth = 7; x.beginPath(); x.moveTo(W / 2, 0); x.lineTo(W / 2, H); x.stroke(); x.fillStyle = "#101a33"; x.fillRect(W * 0.53, H * 0.20, W * 0.24, H * 0.085); x.fillStyle = "#d9dde2"; x.font = `bold ${Math.round(H * 0.062)}px Arial`; x.textAlign = "center"; x.fillText("POLICE", W * 0.65, H * 0.264, W * 0.22); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; t.userData.avg = [0.01, 0.01, 0.012]; return t;
};
/** floor lamp with a cloth shade; the bulb shines out at the top and the bottom, the shade itself glows */
export const floorLamp = (S: Set3, x: number, y: number, h = 1.52, k = 1) => {
  const met = plain([0.04, 0.04, 0.042], 0.35, 0.8), warm: V3 = [1, 0.74, 0.46]; S.cyl(0.012, h, [x, y, h / 2], met); S.cyl(0.14, 0.022, [x, y, 0.011], met);
  const g = new THREE.CylinderGeometry(0.14, 0.2, 0.26, 96, 1, true); g.rotateX(Math.PI / 2); const s = S.mesh(g, plain([0.6, 0.53, 0.42], 0.95, 0, { emissive: [2.6 * k, 1.75 * k, 0.95 * k] })); s.position.set(x, y, h);
  S.area([x, y, h + 0.01], 0.08, 20 * k, warm, [x, y, 0], { spec: 0 }); S.area([x, y, h + 0.03], 0.08, 15 * k, warm, [x, y, 3], { spec: 0 }); S.area([x, y - 0.23, h], 0.26, 5 * k, warm, [x, y - 2, h - 0.5], { spec: 0 });
};
export const lampOff = (l: Lamp) => { l.power = 0; };
export const bedding = (S: Set3, linen: THREE.Material) => { S.mesh(cover(-1, 1, 0, 1.42, BED + 0.235), linen); const a = S.mesh(pillow(), linen); a.position.set(-0.68, 0.62, BED + 0.36); a.rotation.z = 1.5; const b = S.mesh(pillow([0.62, 0.42, 0.17], 9), linen); b.position.set(-0.62, 1.1, BED + 0.37); b.rotation.z = 1.62; };
export { mergeGeometries };
