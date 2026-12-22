// Building blocks: CC0 surfaces and models from Poly Haven, rooms, doors, bed linen, grass, people. Metres, Z is up (same numbers as the Blender version).
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { staticFile } from "remotion";
import { mulberry, surf, type Lamp, type Surf, type V3 } from "./engine";

const DIR = "under-the-bed-three/";
export const V = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);
export const rad = (d: number) => (d * Math.PI) / 180;
export const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const ease = (t: number, a: number, b: number) => { const x = clamp((t - a) / (b - a)); return x * x * (3 - 2 * x); };
export const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
export const mix = (a: V3, b: V3, k: number): V3 => [lerp(a[0], b[0], k), lerp(a[1], b[1], k), lerp(a[2], b[2], k)];

// ---------- gradient noise, about -1..1 ----------
const PERM = (() => { const r = mulberry(1234), p = Array.from({ length: 256 }, (_, i) => i); for (let i = 255; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [p[i], p[j]] = [p[j], p[i]]; } return [...p, ...p]; })();
const grad = (h: number, x: number, y: number, z: number) => { h &= 15; const u = h < 8 ? x : y, v = h < 4 ? y : h === 12 || h === 14 ? x : z; return (h & 1 ? -u : u) + (h & 2 ? -v : v); };
export const noise = (x: number, y = 0, z = 0) => {
  const X = Math.floor(x), Y = Math.floor(y), Z = Math.floor(z); x -= X; y -= Y; z -= Z; const f = (t: number) => t * t * t * (t * (t * 6 - 15) + 10), u = f(x), v = f(y), w = f(z), a = PERM[X & 255] + (Y & 255), b = PERM[(X + 1) & 255] + (Y & 255), g = (q: number, dz: number) => PERM[q + ((Z + dz) & 255)];
  const A = PERM[a] ?? 0, AB = PERM[a + 1] ?? 0, B = PERM[b] ?? 0, BB = PERM[b + 1] ?? 0; const l = (dz: number) => lerp(lerp(grad(g(A, dz), x, y, z - dz), grad(g(B, dz), x - 1, y, z - dz), u), lerp(grad(g(AB, dz), x, y - 1, z - dz), grad(g(BB, dz), x - 1, y - 1, z - dz), u), v); return lerp(l(0), l(1), w);
};
/** hand-held drift: slow sway plus a small tremor */
export const wobble = (t: number, seed: number, amp: number, sp = 1) => amp * (noise(t * 0.55 * sp + 0.31, seed * 1.37 + 0.5, 0.2) + 0.35 * noise(t * 1.7 * sp, seed * 1.37 + 0.5, 9.3) + 0.08 * noise(t * 6.5 * sp, seed * 1.37 + 0.5, 4.7));

// ---------- textures ----------
const cache = new Map<string, Promise<THREE.Texture>>();
export const tex = (url: string, srgb: boolean, flipY = true, repeat = true) => {
  const k = url + srgb + flipY; let p = cache.get(k); if (p) return p;
  p = new THREE.TextureLoader().loadAsync(staticFile(DIR + url)).then((t) => {
    t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.flipY = flipY; t.anisotropy = 4; if (repeat) t.wrapS = t.wrapT = THREE.RepeatWrapping; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter;
    if (srgb) t.userData.avg = average(t.image as CanvasImageSource); return t;
  }); cache.set(k, p); return p;
};
const average = (im: CanvasImageSource): V3 => { const c = document.createElement("canvas"); c.width = c.height = 24; const x = c.getContext("2d", { willReadFrequently: true })!; x.drawImage(im, 0, 0, 24, 24); const d = x.getImageData(0, 0, 24, 24).data, s = [0, 0, 0]; let w = 0; for (let i = 0; i < d.length; i += 4) { const a = d[i + 3] / 255; w += a; for (let k = 0; k < 3; k++) s[k] += a * Math.pow(d[i + k] / 255, 2.2); } return [s[0] / Math.max(1e-3, w), s[1] / Math.max(1e-3, w), s[2] / Math.max(1e-3, w)]; };

/** Poly Haven surface, projected from three sides in metres. `scale` = metres per tile */
export const surface = async (slug: string, scale: number, o: Surf = {}) => {
  const [map, normalMap, roughMap] = await Promise.all([tex(`ph/${slug}/diff.jpg`, true), tex(`ph/${slug}/nor.jpg`, false), tex(`ph/${slug}/rough.jpg`, false)]);
  return surf({ map, normalMap, roughMap, triplanar: true, scale, ...o });
};
export const plain = (color: V3, rough = 0.5, metal = 0, o: Surf = {}) => surf({ color, rough, metal, ...o });

// ---------- shapes ----------
export class Set3 {
  root = new THREE.Group(); lamps: Lamp[] = [];
  add<T extends THREE.Object3D>(o: T, parent?: THREE.Object3D) { (parent ?? this.root).add(o); return o; }
  box(size: V3, loc: V3, m: THREE.Material, bevel = 0.004, rot: V3 = [0, 0, 0], parent?: THREE.Object3D) {
    const r = Math.min(bevel, Math.min(...size) / 2.05); const g = r > 0 ? new RoundedBoxGeometry(size[0], size[1], size[2], 3, r) : new THREE.BoxGeometry(...size); const o = new THREE.Mesh(g, m); o.position.set(...loc); o.rotation.set(rot[0], rot[1], rot[2], "ZYX"); return this.add(o, parent);
  }
  cyl(r: number, d: number, loc: V3, m: THREE.Material, rot: V3 = [0, 0, 0], parent?: THREE.Object3D, r2 = r, seg = 48) { const b = Math.min(r, r2, d) * 0.18; const g = new THREE.LatheGeometry([[0.0001, -d / 2], [r - b, -d / 2], [r - b * 0.3, -d / 2 + b * 0.3], [r, -d / 2 + b], [r2, d / 2 - b], [r2 - b * 0.3, d / 2 - b * 0.3], [r2 - b, d / 2], [0.0001, d / 2]].map((p) => new THREE.Vector2(p[0], p[1])), seg); g.rotateX(Math.PI / 2); const o = new THREE.Mesh(g, m); o.position.set(...loc); o.rotation.set(rot[0], rot[1], rot[2], "ZYX"); return this.add(o, parent); }
  mesh(g: THREE.BufferGeometry, m: THREE.Material, parent?: THREE.Object3D) { return this.add(new THREE.Mesh(g, m), parent); }
  /** `power` in watts like a Blender area lamp */
  area(pos: V3, size: number, power: number, color: V3, look: V3, o: Partial<Lamp> = {}) { const l: Lamp = { pos: V(...pos), look: V(...look), size, power, color, ...o }; this.lamps.push(l); return l; }
  async model(name: string, loc: V3, rz = 0, scale = 1, o: Surf & { only?: string } = {}, parent?: THREE.Object3D) { const g = await gltf(name, o); g.position.set(...loc); g.rotation.z = rz; g.scale.setScalar(scale); return this.add(g, parent); }
}
const models = new Map<string, Promise<THREE.Group>>();
const gltf = async (name: string, o: Surf & { only?: string }) => {
  if (!models.has(name)) models.set(name, new GLTFLoader().loadAsync(staticFile(`${DIR}ph/${name}/${name}.gltf`)).then((g) => g.scene)); const src = await models.get(name)!; const { only, ...so } = o;
  const c = src.clone(true); c.updateMatrixWorld(true); const groups = new Map<THREE.Material, THREE.BufferGeometry[]>();
  c.traverse((x) => { const m = x as THREE.Mesh; if (!m.isMesh || (only && !m.name.includes(only))) return; const g = m.geometry.clone().applyMatrix4(m.matrixWorld); for (const k of Object.keys(g.attributes)) if (!["position", "normal", "uv"].includes(k)) g.deleteAttribute(k); const k = m.material as THREE.Material; groups.set(k, [...(groups.get(k) ?? []), g.index ? g.toNonIndexed() : g]); });
  const out = new THREE.Group(), turn = new THREE.Group(); turn.rotation.x = Math.PI / 2; out.add(turn);
  for (const [k, gs] of groups) {
    const s = k as THREE.MeshStandardMaterial; for (const t of [s.map, s.normalMap, s.roughnessMap]) if (t) { t.anisotropy = 4; } if (s.map && !s.map.userData.avg) s.map.userData.avg = average(s.map.image as CanvasImageSource);
    const glass = /glass/i.test(s.name), clear = glass || s.transparent || (s as THREE.MeshPhysicalMaterial).transmission > 0; turn.add(new THREE.Mesh(gs.length > 1 ? mergeGeometries(gs) : gs[0], surf({ map: s.map, normalMap: s.normalMap, armMap: s.roughnessMap, color: [s.color.r, s.color.g, s.color.b], rough: 1, metal: s.metalnessMap ? 1 : s.metalness, bump: 1, alphaTest: s.alphaTest > 0 || (s.transparent && !!s.map), ...(clear && (glass || !s.map) ? { map: null, armMap: null, normalMap: null, alphaTest: false, metal: 0, color: [0.02, 0.02, 0.02] as V3, alpha: 0.10, rough: 0.05, cast: false } : {}), ...(/cardboard/.test(name) ? { sat: 0.72, color: [0.98, 0.90, 0.82] as V3 } : {}), ...so })));
  }
  return out;
};
export const grid = (nx: number, ny: number, f: (u: number, v: number) => V3, uvs?: (u: number, v: number) => [number, number]) => {
  const p = new Float32Array((nx + 1) * (ny + 1) * 3), uv = new Float32Array((nx + 1) * (ny + 1) * 2), ix: number[] = []; let k = 0;
  for (let j = 0; j <= ny; j++) for (let i = 0; i <= nx; i++, k++) { const q = f(i / nx, j / ny); p.set(q, k * 3); uv.set(uvs ? uvs(i / nx, j / ny) : [i / nx, j / ny], k * 2); if (i < nx && j < ny) ix.push(k, k + 1, k + nx + 2, k, k + nx + 2, k + nx + 1); }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(p, 3)); g.setAttribute("uv", new THREE.BufferAttribute(uv, 2)); g.setIndex(ix); g.computeVertexNormals(); return g;
};
/** hanging edge of a sheet: folds that start at the mattress and open towards an uneven hem with a sewn seam */
export const drape = (x0: number, x1: number, y: number, z0: number, z1: number, seed: number, depth = 0.02, nx = 420, nz = 70) => grid(nx, nz, (u, t) => {
  const x = lerp(x0, x1, u), hem = z0 + 0.035 * noise(x * 1.7, seed, 0.3), z = lerp(z1, hem, t); const a = noise(x * 5 + seed, t * 0.5, 1.2) + 0.45 * noise(x * 13, t * 1.2, seed) + 0.16 * noise(x * 31, t * 2.4, seed + 3); const seam = t > 0.955 ? 0.0022 : 0; const cr = 0.0010 * noise(x * 40, t * 9, seed) + 0.0035 * noise(x * 9 + t * 3, t * 5, seed + 5);
  return [x + 0.01 * noise(x * 4, t * 3, 5.1), y + depth * a * (0.2 + t) + cr - seam * Math.sign(depth), z];
}, (u, t) => [(x1 - x0) * u, t * Math.abs(z1 - z0)]);
/** slept-in blanket: long soft folds, small creases, rounded edges */
export const cover = (x0: number, x1: number, y0: number, y1: number, z: number, seed = 2) => grid(260, 260, (u, w) => {
  const x = lerp(x0, x1, u), y = lerp(y0, y1, w), e = Math.min(u, 1 - u, w, 1 - w) * 14, r = Math.sqrt(Math.max(0, 1 - (1 - Math.min(1, e)) ** 2)), q = noise(x * 1.6, y * 1.6, seed); const h = Math.abs(noise(x * 2.6 + q, y * 4.5 + 2 * q, seed + 3)), h2 = Math.abs(noise(x * 7 + 2 * q, y * 6, seed + 7)), h3 = Math.abs(noise(x * 15 + 3 * q, y * 13 + q, seed + 11));
  return [x, y, z + 0.055 * r + r * (0.050 * (1 - h * 2.0) + 0.008 * (1 - 2 * h2) + 0.0018 * (1 - 2 * h3)) + 0.02 * q];
});
export const pillow = (s: V3 = [0.62, 0.42, 0.17], seed = 5) => { const side = (sg: number) => grid(90, 90, (u, w) => { const a = 2 * u - 1, b = 2 * w - 1, e = Math.max(0, (1 - a * a) * (1 - b * b)) ** 0.42; const q = 0.1 * noise(a * 2.2, b * 2.2, seed + sg) + 0.025 * noise(a * 6, b * 6, sg + seed) + 0.035 * Math.max(0, 0.4 - e) * noise(a * 14, b * 14, seed); return [(sg * a * s[0]) / 2 * (1 - 0.06 * b * b), (b * s[1]) / 2 * (1 - 0.06 * a * a), (sg * s[2]) / 2 * e * (1 + q)]; }); return mergeGeometries([side(1), side(-1)]); };
/** loose hairs and lint balls on a floor that nobody sweeps */
export const fluff = (n: number, x: [number, number], y: [number, number], seed = 1, z = 0.001) => {
  const R = mulberry(seed), un = (a: number, b: number) => a + (b - a) * R(), gs = (s: number) => s * Math.sqrt(-2 * Math.log(R() + 1e-9)) * Math.cos(6.2832 * R()); const p: number[] = [], nn: number[] = [];
  const strand = (q: V3, ln: number, up: number, w: number) => { let a = un(0, 6.3), prev: V3 = [...q]; const k = 9; for (let i = 0; i < k; i++) { a += un(-0.9, 0.9); const nx: V3 = [prev[0] + (Math.cos(a) * ln) / k, prev[1] + (Math.sin(a) * ln) / k, Math.max(z, prev[2] + (un(-up, up) * ln) / k)]; const sx = -Math.sin(a) * w, sy = Math.cos(a) * w; for (const [c, sg, h] of [[prev, -1, 0], [nx, -1, 0], [nx, 1, 0], [prev, -1, 0], [nx, 1, 0], [prev, 1, 0]] as [V3, number, number][]) { p.push(c[0] + sg * sx, c[1] + sg * sy, c[2] + h); nn.push(0, 0, 1); } for (const [c, up1] of [[prev, 0], [nx, 0], [nx, 1], [prev, 0], [nx, 1], [prev, 1]] as [V3, number][]) { p.push(c[0], c[1], c[2] + up1 * w * 2); nn.push(-Math.sin(a), Math.cos(a), 0.3); } prev = nx; } };
  for (let i = 0; i < n; i++) strand([un(...x), un(...y), z], un(0.01, 0.07), 0.15, 0.00012);
  for (let i = 0; i < n / 14; i++) { const c = [un(...x), un(...y)], r = un(0.003, 0.009); for (let k = 0; k < 60; k++) strand([c[0] + gs(r), c[1] + gs(r), z + Math.abs(gs(r * 0.7))], un(0.005, 0.018), 0.8, 0.00009); }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(p, 3)); g.setAttribute("normal", new THREE.Float32BufferAttribute(nn, 3)); return g;
};
export const blades = (x: [number, number], y: [number, number], n: number, seed = 3, big = 1) => {
  const R = mulberry(seed), un = (a: number, b: number) => a + (b - a) * R(), gs = (s: number) => s * Math.sqrt(-2 * Math.log(R() + 1e-9)) * Math.cos(6.2832 * R()); const p = new Float32Array(n * 5 * 3), nn = new Float32Array(n * 5 * 3), c = new Float32Array(n * 5 * 3), ix = new Uint32Array(n * 9);
  for (let k = 0; k < n; k++) {
    const a = un(...x), b = un(...y), pt = noise(a * 2, b * 2, 1.1), h = big * un(0.025, 0.075) * (0.7 + 0.6 * pt), g = un(0, 6.283), w = big * un(0.0014, 0.0028), dx = Math.cos(g) * w, dy = Math.sin(g) * w, lx = big * gs(0.024), ly = big * gs(0.024), i = k * 5;
    p.set([a - dx, b - dy, 0, a + dx, b + dy, 0, a + dx * 0.7 + lx * 0.4, b + dy * 0.7 + ly * 0.4, h * 0.6, a - dx * 0.7 + lx * 0.4, b - dy * 0.7 + ly * 0.4, h * 0.6, a + lx, b + ly, h * 0.92], i * 3); const N = V(-Math.sin(g), Math.cos(g), 0.55).normalize(); const v = 0.65 + 0.7 * R() + 0.5 * pt, dry = R() < 0.16 ? 1 : 0;
    for (let j = 0; j < 5; j++) { nn.set([N.x, N.y, N.z], (i + j) * 3); const q = (j < 2 ? 0.45 : j < 4 ? 0.85 : 1.15) * v; c.set(dry ? [0.16 * q, 0.13 * q, 0.06 * q] : [0.052 * q, 0.092 * q, 0.026 * q], (i + j) * 3); } ix.set([i, i + 1, i + 2, i, i + 2, i + 3, i + 3, i + 2, i + 4], k * 9);
  }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(p, 3)); g.setAttribute("normal", new THREE.BufferAttribute(nn, 3)); g.setAttribute("vcol", new THREE.BufferAttribute(c, 3)); g.setIndex(new THREE.BufferAttribute(ix, 1)); return g;
};
export const leaves = (x0: number, x1: number, y0: number, y1: number, h: number, n: number, seed = 8) => {
  const R = mulberry(seed), un = (a: number, b: number) => a + (b - a) * R(), gs = (s: number) => s * Math.sqrt(-2 * Math.log(R() + 1e-9)) * Math.cos(6.2832 * R()); const p: number[] = [], nn: number[] = [], c: number[] = [], ix: number[] = []; const E = new THREE.Euler(), M = new THREE.Matrix4();
  for (let k = 0; k < n; k++) { const q = R(), a = V(un(x0, x1), un(y0, y1), un(0, h)); if (q < 0.6) a.y = y0; else if (q < 0.9) a.z = h; else a.x = R() < 0.5 ? x0 : x1; const j = noise(a.x * 2.2, a.y * 2.2, a.z * 2.2); a.add(V(gs(0.035), gs(0.04) - 0.07 * j, gs(0.03) + 0.07 * j)); M.makeRotationFromEuler(E.set(un(0, 6.3), un(0, 6.3), un(0, 6.3))); const s = un(0.012, 0.026), i = p.length / 3, N = V(0, 0, 1).applyMatrix4(M), v = 0.5 + R();
    for (const z of [[-1, 0, 0], [0, 0.55, 0.1], [1, 0, 0], [0, -0.55, 0.1]] as V3[]) { const w = V(...z).multiplyScalar(s).applyMatrix4(M).add(a); p.push(w.x, w.y, w.z); nn.push(N.x, N.y, N.z); c.push(0.035 * v, 0.066 * v, 0.02 * v); } ix.push(i, i + 1, i + 2, i, i + 2, i + 3); }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(p, 3)); g.setAttribute("normal", new THREE.Float32BufferAttribute(nn, 3)); g.setAttribute("vcol", new THREE.Float32BufferAttribute(c, 3)); g.setIndex(ix); return g;
};
export const leafMat = () => { const m = surf({ rough: 0.42, trans: 0.7, transColor: [0.09, 0.12, 0.02], spec: 0.5 }); m.defines.VCOL_ = 1; return m; };

// ---------- people ----------
interface PartJ { name: string; tex: Record<string, string>; verts: number; frames: number; tris: number; lo: V3; span: V3; uv: number; index: number; pos: number; nor: number }
export interface Person { group: THREE.Group; meta: Record<string, unknown>; frames: number; /** x = frame number, may lie between two frames */ pose: (x: number, loop?: boolean) => void; parts: Record<string, THREE.Mesh>; world: (name: string) => number[] }
const files = new Map<string, Promise<{ j: { parts: PartJ[]; meta: Record<string, unknown> }; b: ArrayBuffer }>>();
export type Dress = (name: string, t: Record<string, string>) => Surf | null;
export const person = async (name: string, dress?: Dress): Promise<Person> => {
  if (!files.has(name)) files.set(name, Promise.all([fetch(staticFile(`${DIR}people/${name}.json`)).then((r) => r.json()), fetch(staticFile(`${DIR}people/${name}.bin`)).then((r) => r.arrayBuffer())]).then(([j, b]) => ({ j, b }))); const { j, b } = await files.get(name)!;
  const group = new THREE.Group(), parts: Record<string, THREE.Mesh> = {}, jobs: { g: THREE.BufferGeometry; P: THREE.BufferAttribute[]; N: THREE.BufferAttribute[]; m: THREE.ShaderMaterial }[] = [];
  for (const p of j.parts) {
    const g = new THREE.BufferGeometry(); g.setAttribute("uv", new THREE.BufferAttribute(new Float32Array(b, p.uv, p.verts * 2), 2)); g.setIndex(new THREE.BufferAttribute(new Uint32Array(b, p.index, p.tris * 3), 1)); const P: THREE.BufferAttribute[] = [], N: THREE.BufferAttribute[] = [], n3 = p.verts * 3;
    for (let f = 0; f < p.frames; f++) { const q = new Uint16Array(b, p.pos + f * n3 * 2, n3), o = new Float32Array(n3); for (let i = 0; i < n3; i++) o[i] = p.lo[i % 3] + (q[i] / 65535) * p.span[i % 3]; P.push(new THREE.BufferAttribute(o, 3)); N.push(new THREE.BufferAttribute(new Int16Array(b, p.nor + f * n3 * 2, n3), 3, true)); }
    const s = dress?.(p.name, p.tex) ?? (await wear(p.name, p.tex)); if (!s) continue; const m = surf(s); m.defines.ANIM_ = 1; g.setAttribute("position", P[0]); g.setAttribute("posB", P[0]); g.setAttribute("normal", N[0]); g.setAttribute("norB", N[0]); g.userData.lod = coarse(P[0].array as Float32Array, g.index!.array as Uint32Array, 0.011); const me = new THREE.Mesh(g, m); parts[p.name] = me; group.add(me); jobs.push({ g, P, N, m });
  }
  const frames = Math.max(...j.parts.map((p) => p.frames));
  const pose = (x: number, loop = false) => { for (const { g, P, N, m } of jobs) { const F = P.length; const y = loop ? ((x % F) + F) % F : clamp(x, 0, F - 1); const a = Math.floor(y) % F, c = loop ? (a + 1) % F : Math.min(F - 1, a + 1); g.setAttribute("position", P[a]); g.setAttribute("normal", N[a]); g.setAttribute("posB", P[c]); g.setAttribute("norB", N[c]); m.uniforms.uMix.value = y - Math.floor(y); } };
  return { group, meta: j.meta, frames, pose, parts, world: (k) => j.meta[k] as number[] };
};
/** fewer triangles for soft shadows: corners in the same small cube become one */
function coarse(p: Float32Array, ix: Uint32Array, s: number) {
  const first = new Map<number, number>(), to = new Uint32Array(p.length / 3); for (let i = 0; i < to.length; i++) { const k = (Math.floor(p[i * 3] / s) + 512) * 1048576 + (Math.floor(p[i * 3 + 1] / s) + 512) * 1024 + Math.floor(p[i * 3 + 2] / s) + 512; const f = first.get(k); if (f === undefined) { first.set(k, i); to[i] = i; } else to[i] = f; }
  const o: number[] = []; for (let i = 0; i < ix.length; i += 3) { const a = to[ix[i]], b = to[ix[i + 1]], c = to[ix[i + 2]]; if (a !== b && b !== c && a !== c) o.push(a, b, c); } return new THREE.BufferAttribute(new Uint32Array(o), 1);
}
const T = (f: string, srgb: boolean) => tex(`people/tex/${f.replace(/\.png$/, srgb ? ".webp" : ".jpg")}`, srgb);
/** default clothes and skin */
export const wear = async (name: string, t: Record<string, string>, o: Surf = {}): Promise<Surf | null> => {
  const map = t.diffuse ? await T(t.diffuse, true) : null, normalMap = t.normal ? await T(t.normal, false) : null, aoMap = t.ao ? await T(t.ao, false) : null;
  if (/short0|hair/.test(name)) return { map, normalMap, rough: 0.42, alphaTest: true, spec: 0.7, color: [0.55, 0.5, 0.48], ...o };
  if (/eyebrow|eyelash/.test(name)) return { map, rough: 0.6, alphaTest: true, ...o };
  if (/low-poly|eyes/.test(name)) return { map, rough: 0.08, clearcoat: 1, ...o };
  if (/shoes/.test(name)) return { map, normalMap, rough: 0.45, sat: 0.2, color: [0.35, 0.35, 0.35], ...o };
  if (/suit/.test(name)) { const his = /^(him|man|fig)_male/.test(name); const w = await tex("ph/denim_fabric_03/nor.jpg", false); return { map, normalMap, aoMap, rough: 0.86, sheen: 0.35, detail: w, detailScale: 9, detailAmt: 0.35, bump: 1.15, spec: 0.35, ...(his ? { sat: 0.22, color: [0.34, 0.35, 0.35] as V3 } : {}), ...o }; }
  if (map) return { map, rough: 0.46, sss: 1, spec: 0.42, detail: await tex("ph/painted_plaster_wall/nor.jpg", false), detailScale: 14, detailAmt: 0.10, ...o }; // skin
  return null;
};
