// Realistic renderer for headless Chrome without a GPU: distributed rasterising.
// Every film frame is the average of N complete pictures. Picture i has its own moment inside the shutter (real motion blur),
// its own point on the lens (real depth of field), its own point on every lamp (real soft shadows and lamp-shaped highlights),
// its own bounce lights (instant radiosity = indirect light with shadows) and its own random mirror direction (real rough gloss).
import * as THREE from "three";
import { FULL_VERT, MAIN_FRAG, MAIN_VERT, POST_FRAG, BLUR_FRAG, DEPTH_FRAG, MAX_L, MAX_V } from "./shaders";

export type V3 = [number, number, number];
export interface Lamp {
  pos: THREE.Vector3; look?: THREE.Vector3; size: number; sizeY?: number; power: number; color: V3; up?: THREE.Vector3;
  /** moves / flickers: called for every sub-moment */
  update?: (t: number, l: Lamp) => void; spec?: number; diff?: number; cone?: number; bounce?: number; peak?: number; moves?: boolean; /** closed door at y: on the near side only the light below height z gets through */ behind?: [number, number]; res?: number; far?: number; disk?: boolean;
}
export interface View { pos: V3 | THREE.Vector3; look: V3 | THREE.Vector3; lens: number; roll: number; fstop: number; focus: number }
export interface Shot {
  root: THREE.Object3D; lamps: Lamp[]; ambient: V3; exposure: number; shutter?: number;
  update?: (t: number) => void; view: (t: number) => View; probe?: V3; vpls?: number; bloom?: number; seed?: number; haze?: number;
  grade?: { contrast?: number; sat?: number; tint?: V3 };
}
const hal = (i: number, b: number) => { let f = 1, r = 0; while (i > 0) { f /= b; r += f * (i % b); i = Math.floor(i / b); } return r; };
export const mulberry = (a: number) => () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };

export interface Surf {
  color?: V3; map?: THREE.Texture | null; normalMap?: THREE.Texture | null; roughMap?: THREE.Texture | null; armMap?: THREE.Texture | null; aoMap?: THREE.Texture | null;
  rough?: number; metal?: number; bump?: number; emissive?: V3; emissiveMap?: THREE.Texture | null; alpha?: number; alphaTest?: boolean;
  /** 1 = light goes under the skin */ sss?: number; sheen?: number; trans?: number; transColor?: V3; side?: THREE.Side; triplanar?: boolean; scale?: number;
  dust?: number; detail?: THREE.Texture | null; detailScale?: number; detailAmt?: number; world?: boolean; spec?: number; wet?: number; cast?: boolean; vary?: number; mode?: number; clipZ?: number; folds?: number; foldScale?: number; clearcoat?: number;
  /** texture runs along Y instead of X */ turn?: boolean; /** 0 = grey, 1 = as photographed */ sat?: number;
}
let uid = 1;
const DUMMY = (() => { const t = new THREE.DataTexture(new Uint8Array([255, 255, 255, 255]), 1, 1); t.needsUpdate = true; return t; })();

/** one über-material; features are switched with defines, so unused texture reads cost nothing */
export const surf = (s: Surf): THREE.ShaderMaterial => {
  const d: Record<string, number | string> = {};
  if (s.map) d.USE_MAP_ = 1; if (s.normalMap) d.USE_NOR_ = 1; if (s.roughMap) d.USE_ROUGH_ = 1; if (s.armMap) d.USE_ARM_ = 1; if (s.aoMap) d.USE_AO_ = 1; if (s.emissiveMap) d.USE_EMAP_ = 1;
  if (s.alphaTest) d.USE_ATEST_ = 1; if (s.sss) d.SSS_ = 1; if (s.trans) d.TRANS_ = 1; if (s.triplanar) d.TRIPLANAR_ = 1; if (s.dust) d.DUST_ = 1; if (s.detail) d.DETAIL_ = 1; if (s.world) d.WORLD_ = 1; if (s.sheen) d.SHEEN_ = 1; if (s.folds) d.FOLDS_ = 1; if (s.mode) d.MODE_ = s.mode; if (s.clearcoat) d.CLEAR_ = 1; if (s.turn) d.TURN_ = 1; if (s.sat !== undefined) d.SAT_ = 1;
  const m = new THREE.ShaderMaterial({
    vertexShader: MAIN_VERT, fragmentShader: MAIN_FRAG, glslVersion: THREE.GLSL3, side: s.side ?? THREE.DoubleSide, defines: d,
    uniforms: {
      uColor: { value: new THREE.Vector3(...(s.color ?? [1, 1, 1])) }, uMap: { value: s.map ?? DUMMY }, uNor: { value: s.normalMap ?? DUMMY }, uRoughMap: { value: s.roughMap ?? DUMMY }, uArm: { value: s.armMap ?? DUMMY }, uAO: { value: s.aoMap ?? DUMMY }, uEmap: { value: s.emissiveMap ?? DUMMY },
      uDetail: { value: s.detail ?? DUMMY }, uDetailScale: { value: s.detailScale ?? 10 }, uDetailAmt: { value: s.detailAmt ?? 1 }, uSat: { value: s.sat ?? 1 },
      uP: { value: new THREE.Vector4(s.rough ?? 1, s.metal ?? 0, s.bump ?? 1, s.alpha ?? 1) }, uQ: { value: new THREE.Vector4(s.sss ?? 0, s.sheen ?? 0, s.trans ?? 0, 1 / (s.scale ?? 1)) }, uR: { value: new THREE.Vector4(s.dust ?? 0, s.spec ?? 0.5, s.wet ?? 0, s.vary ?? 0) }, uS: { value: new THREE.Vector4(s.clipZ ?? 1e3, s.folds ?? 0, s.foldScale ?? 1, s.clearcoat ?? 0) },
      uEmi: { value: new THREE.Vector3(...(s.emissive ?? [0, 0, 0])) }, uTransCol: { value: new THREE.Vector3(...(s.transColor ?? s.color ?? [1, 1, 1])) },
      uMix: { value: 0 }, uObj: { value: uid++ * 0.137 % 1 },
    },
  });
  m.userData.surf = s; m.userData.cast = s.cast !== false; return m;
};

interface VPL { p: THREE.Vector3; n: THREE.Vector3; c: V3; lamp: number }
interface Tri { a: Float32Array; col: V3[]; mat: Uint16Array; count: number }

export class PovRenderer {
  /** every picture is drawn at ss x the size with a wandering raster; together they give the sharp full-size frame */ ss: number; private pw: number; private ph: number;
  gl: THREE.WebGLRenderer; w: number; h: number; samples: number;
  private accum: THREE.WebGLRenderTarget[]; private pass: THREE.WebGLRenderTarget; private bl: THREE.WebGLRenderTarget[]; private shadows: THREE.WebGLRenderTarget; private env: THREE.WebGLCubeRenderTarget; private envReady = false;
  private sharp: THREE.WebGLRenderTarget; private envT: THREE.WebGLCubeRenderTarget; private cp: THREE.ShaderMaterial; private quad: THREE.Mesh; private qs = new THREE.Scene(); private qc = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1); private add: THREE.ShaderMaterial; private post: THREE.ShaderMaterial; private blur: THREE.ShaderMaterial; private depthMats = new Map<THREE.Material, THREE.ShaderMaterial>();
  private scene = new THREE.Scene(); private cam = new THREE.PerspectiveCamera(50, 1, 0.012, 80); private lc = new THREE.PerspectiveCamera(90, 1, 0.01, 40); shot: Shot | null = null; private tris: Tri | null = null; private vplCache: VPL[] | null = null;
  private U: Record<string, THREE.IUniform>; res: number; stats: Record<string, number> = {};
  constructor(canvas: HTMLCanvasElement, w: number, h: number, samples: number, res = 1024, ss = 0.5) {
    this.ss = ss; this.pw = Math.max(2, Math.round(w * ss)); this.ph = Math.max(2, Math.round(h * ss)); this.w = w; this.h = h; this.samples = samples; this.res = res;
    const gl = new THREE.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: "high-performance" }); this.gl = gl;
    gl.setPixelRatio(1); gl.setSize(w, h, false); gl.autoClear = false; gl.outputColorSpace = THREE.LinearSRGBColorSpace; gl.toneMapping = THREE.NoToneMapping; gl.info.autoReset = false; gl.getContext().getExtension("EXT_color_buffer_float"); gl.getContext().getExtension("OES_texture_float_linear");
    const f = { type: THREE.HalfFloatType, format: THREE.RGBAFormat, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false } as const;
    this.pass = new THREE.WebGLRenderTarget(this.pw, this.ph, { ...f, depthBuffer: true, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }); this.accum = [0, 1].map(() => new THREE.WebGLRenderTarget(w, h, { ...f, count: 2, type: THREE.FloatType, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }));
    this.bl = [2, 2, 4, 4, 8, 8, 16, 16, 32, 32].map((k) => new THREE.WebGLRenderTarget(Math.ceil(w / k), Math.ceil(h / k), f));
    // all shadow maps of one picture live in one array texture: layer = lamp or bounce light
    this.shadows = new THREE.WebGLRenderTarget(res * 4, res * 3, { type: THREE.FloatType, format: THREE.RedFormat, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, depthBuffer: true });
    this.sharp = new THREE.WebGLRenderTarget(w, h, f); this.envT = new THREE.WebGLCubeRenderTarget(128, { type: THREE.HalfFloatType });
    this.env = new THREE.WebGLCubeRenderTarget(128, { type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter });
    const z3 = () => new THREE.Vector3(), z4 = () => new THREE.Vector4();
    this.U = {
      uLm: { value: Array.from({ length: MAX_L + MAX_V }, () => new THREE.Matrix4()) }, uLp: { value: Array.from({ length: MAX_L + MAX_V }, z4) }, uLd: { value: Array.from({ length: MAX_L + MAX_V }, z4) }, uLc: { value: Array.from({ length: MAX_L + MAX_V }, z4) }, uLt: { value: Array.from({ length: MAX_L + MAX_V }, z4) }, uNL: { value: 0 }, uNV: { value: 0 },
      uSh: { value: this.shadows.texture }, uShRes: { value: res }, uAmb: { value: z3() }, uRnd: { value: z4() }, uEnv: { value: this.env.texture }, uEnvOn: { value: 0 }, uProbe: { value: z3() }, uBoxA: { value: z3() }, uBoxB: { value: z3() }, uEye: { value: z3() }, uLx: { value: Array.from({ length: MAX_L }, z4) }, uLy: { value: Array.from({ length: MAX_L }, z4) }, uL0: { value: Array.from({ length: MAX_L }, z4) }, uLw: { value: Array.from({ length: MAX_L + MAX_V }, z4) }, uEnvMax: { value: 2 }, uSS: { value: ss }, uTime: { value: 0 }, uPass: { value: 0 }, uHaze: { value: 0 },
    };
    const quadMat = (frag: string, u: Record<string, THREE.IUniform>, blending: THREE.Blending = THREE.NoBlending) => new THREE.ShaderMaterial({ vertexShader: FULL_VERT, fragmentShader: frag, glslVersion: THREE.GLSL3, uniforms: u, depthTest: false, depthWrite: false, blending });
    // Two sums. Soft light: mean of ALL passes (o2). Fine detail: only from passes whose raster hits this pixel (o). With one sum the lamps of
    // "its" passes made neighbouring pixels brighter and darker in a regular dot pattern.
    this.add = quadMat(`precision highp float; in vec2 vUv; layout(location = 0) out vec4 o; layout(location = 1) out vec4 o2; uniform sampler2D uA, uA2, uB; uniform float uClamp; uniform vec2 uOut, uPx, uJ;
void main(){
  vec2 k = uPx / uOut, q = vUv * uPx - uJ, i = floor(q), f = q - i - .5; float m1 = -1., m2 = -1., n1 = 1e9, n2 = 1e9; // brightest and darkest two of the nine
  for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) { float l = dot(texelFetch(uB, ivec2(clamp(i + vec2(x, y), vec2(0.), uPx - 1.)), 0).rgb, vec3(.3, .6, .1)); if (!(l < 1e9)) continue; l = clamp(l, 0., uClamp); if (l > m1) { m2 = m1; m1 = l; } else m2 = max(m2, l); if (l < n1) { n2 = n1; n1 = l; } else n2 = min(n2, l); }
  float hi = max(m2, 0.) * 1.6 + .01, lo = n2 < 1e8 ? n2 * .55 : 0.; vec3 b = vec3(0.), lq = vec3(0.), lc = vec3(0.); float wq = 0., wc = 0., ok = 0.;
  for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
    vec2 z = vec2(x, y); vec3 c = texelFetch(uB, ivec2(clamp(i + z, vec2(0.), uPx - 1.)), 0).rgb; if (!(dot(c, vec3(1.)) < 1e9)) continue; /* an invalid number must not become white */
    c = clamp(c, vec3(0.), vec3(uClamp)); float l = dot(c, vec3(.3, .6, .1)); if (l > hi) c *= hi / l; else if (l < lo) c = l > 1e-5 ? c * min(lo / l, 4.) : vec3(lo); /* a single stray pixel */ vec2 e = z - f; float g = exp(-dot(e, e) * 1.1), h = exp(-dot(z, z) * 1.1); lq += c * g; wq += g; lc += c * h; wc += h; if (x == 0 && y == 0) { b = c; ok = 1.; }
  }
  vec2 d = f / k; float w = ok * (exp(-dot(d, d) * .85) + 1e-5); lq /= max(wq, 1e-6); lc /= max(wc, 1e-6);
  ivec2 p = ivec2(gl_FragCoord.xy); o = texelFetch(uA, p, 0) + vec4((b - lc) * w, w); o2 = texelFetch(uA2, p, 0) + (wq > 0. ? vec4(lq, 1.) : vec4(0.));
}`, { uA: { value: null }, uA2: { value: null }, uB: { value: null }, uClamp: { value: 12 }, uOut: { value: new THREE.Vector2(w, h) }, uPx: { value: new THREE.Vector2(this.pw, this.ph) }, uJ: { value: new THREE.Vector2() } });
    this.cp = quadMat("precision highp float; in vec2 vUv; out vec4 o; uniform samplerCube uC; uniform int uF; uniform float uW; void main(){ vec2 u = vUv * 2. - 1.; vec3 d = uF == 0 ? vec3(1., -u.y, -u.x) : uF == 1 ? vec3(-1., -u.y, u.x) : uF == 2 ? vec3(u.x, 1., u.y) : uF == 3 ? vec3(u.x, -1., -u.y) : uF == 4 ? vec3(u.x, -u.y, 1.) : vec3(-u.x, -u.y, -1.); o = vec4(min(texture(uC, d).rgb, vec3(40.)) * uW, 1.); }", { uC: { value: this.envT.texture }, uF: { value: 0 }, uW: { value: 1 } }, THREE.CustomBlending);
    this.cp.blendSrc = THREE.OneFactor; this.cp.blendDst = THREE.OneFactor; this.cp.blendEquation = THREE.AddEquation;
    this.blur = quadMat(BLUR_FRAG, { uA: { value: null }, uB: { value: null }, uDir: { value: new THREE.Vector2() }, uMode: { value: 0 }, uN: { value: 1 } });
    this.post = quadMat(POST_FRAG, { uA: { value: null }, uB0: { value: null }, uB1: { value: null }, uB2: { value: null }, uB3: { value: null }, uB4: { value: null }, uN: { value: 1 }, uExp: { value: 1 }, uBloom: { value: 0.05 }, uFrame: { value: 0 }, uRes: { value: new THREE.Vector2(w, h) }, uGrade: { value: new THREE.Vector4(1, 1, 0, 0) }, uTint: { value: new THREE.Vector3(1, 1, 1) } });
    this.quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), this.add); this.quad.frustumCulled = false; this.qs.add(this.quad);
  }
  private full(m: THREE.Material, rt: THREE.WebGLRenderTarget | null) { this.quad.material = m; this.gl.setRenderTarget(rt); this.gl.render(this.qs, this.qc); }

  private rs?: THREE.ShaderMaterial;
  private resolve(A: number, n: number) { this.rs ??= new THREE.ShaderMaterial({ vertexShader: FULL_VERT, fragmentShader: "precision highp float; in vec2 vUv; out vec4 o; uniform sampler2D uA, uA2; uniform float uN; void main(){ vec4 a = texture(uA, vUv), l = texture(uA2, vUv); o = vec4(max(l.rgb / max(l.a, 1e-6) + a.rgb / max(a.a, 1e-6), vec3(0.)), 1.); }", glslVersion: THREE.GLSL3, uniforms: { uA: { value: null }, uA2: { value: null }, uN: { value: 1 } }, depthTest: false, depthWrite: false }); this.rs.uniforms.uA.value = this.accum[A].textures[0]; this.rs.uniforms.uA2.value = this.accum[A].textures[1]; this.rs.uniforms.uN.value = n; this.full(this.rs, this.sharp); }

  setShot(s: Shot) {
    this.shot = s; this.scene.clear(); this.scene.add(s.root); s.root.updateMatrixWorld(true); this.envReady = false; this.vplCache = null;
    s.root.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh) return; m.frustumCulled = false; for (const x of Array.isArray(m.material) ? m.material : [m.material]) Object.assign((x as THREE.ShaderMaterial).uniforms, this.U); });
    s.update?.(0); s.root.updateMatrixWorld(true); this.collect(); this.bounds();
  }
  private bounds() { const b = new THREE.Box3(); const t = this.tris!; const v = new THREE.Vector3(); for (let i = 0; i < t.count * 9; i += 9) if (!t.mat[i / 9 + 0] || true) { v.set(t.a[i], t.a[i + 1], t.a[i + 2]); b.expandByPoint(v); } this.U.uBoxA.value.copy(b.min); this.U.uBoxB.value.copy(b.max); }

  /** triangles of the scene in world space, for the bounce rays */
  private collect() {
    const ms: THREE.Mesh[] = []; let n = 0;
    this.shot!.root.traverse((o) => { const m = o as THREE.Mesh; if (m.isMesh && m.visible && !m.userData.noBounce && (m.material as THREE.Material).userData.cast) { ms.push(m); n += (m.geometry.index ? m.geometry.index.count : m.geometry.attributes.position.count) / 3; } });
    const a = new Float32Array(n * 9), mat = new Uint16Array(n), col: V3[] = []; let k = 0; const v = new THREE.Vector3();
    ms.forEach((m, mi) => {
      const s = (m.material as THREE.ShaderMaterial).userData.surf as Surf; const av: V3 = (s.map?.userData.avg as V3) ?? [1, 1, 1], c = s.color ?? [1, 1, 1]; col.push([av[0] * c[0], av[1] * c[1], av[2] * c[2]]);
      const g = m.geometry, p = g.attributes.position, ix = g.index, cnt = ix ? ix.count : p.count;
      for (let i = 0; i < cnt; i++) { v.fromBufferAttribute(p, ix ? ix.getX(i) : i).applyMatrix4(m.matrixWorld); a[k * 9 + (i % 3) * 3] = v.x; a[k * 9 + (i % 3) * 3 + 1] = v.y; a[k * 9 + (i % 3) * 3 + 2] = v.z; if (i % 3 === 2) { mat[k] = mi; k++; } }
    });
    this.tris = { a, col, mat, count: n };
  }
  private ray(o: THREE.Vector3, d: THREE.Vector3) {
    const { a, count, mat, col } = this.tris!; let best = 1e9, bi = -1; const ox = o.x, oy = o.y, oz = o.z, dx = d.x, dy = d.y, dz = d.z;
    for (let i = 0; i < count; i++) {
      const j = i * 9, ax = a[j], ay = a[j + 1], az = a[j + 2], e1x = a[j + 3] - ax, e1y = a[j + 4] - ay, e1z = a[j + 5] - az, e2x = a[j + 6] - ax, e2y = a[j + 7] - ay, e2z = a[j + 8] - az;
      const px = dy * e2z - dz * e2y, py = dz * e2x - dx * e2z, pz = dx * e2y - dy * e2x, det = e1x * px + e1y * py + e1z * pz; if (det > -1e-12 && det < 1e-12) continue; const inv = 1 / det;
      const tx = ox - ax, ty = oy - ay, tz = oz - az, u = (tx * px + ty * py + tz * pz) * inv; if (u < 0 || u > 1) continue; const qx = ty * e1z - tz * e1y, qy = tz * e1x - tx * e1z, qz = tx * e1y - ty * e1x, v = (dx * qx + dy * qy + dz * qz) * inv; if (v < 0 || u + v > 1) continue;
      const t = (e2x * qx + e2y * qy + e2z * qz) * inv; if (t > 1e-4 && t < best) { best = t; bi = i; }
    }
    if (bi < 0) return null; const j = bi * 9, n = new THREE.Vector3(a[j + 3] - a[j], a[j + 4] - a[j + 1], a[j + 5] - a[j + 2]).cross(new THREE.Vector3(a[j + 6] - a[j], a[j + 7] - a[j + 1], a[j + 8] - a[j + 2])).normalize(); if (n.dot(d) > 0) n.negate();
    return { p: o.clone().addScaledVector(d, best), n, c: col[mat[bi]] };
  }
  private basis(l: Lamp) { const z = (l.look ?? l.pos.clone().add(new THREE.Vector3(0, 0, -1))).clone().sub(l.pos).normalize(); const u = l.up ?? (Math.abs(z.z) > 0.95 ? new THREE.Vector3(0, 1, 0) : new THREE.Vector3(0, 0, 1)); const x = z.clone().cross(u).normalize(), y = x.clone().cross(z).normalize(); return { x, y, z }; }
  private lampPoint(l: Lamp, a: number, b: number) { const { x, y } = this.basis(l); const w = l.size, h = l.sizeY ?? l.size; if (l.disk) { const r = Math.sqrt(a), q = b * 6.2832; return l.pos.clone().addScaledVector(x, r * Math.cos(q) * w / 2).addScaledVector(y, r * Math.sin(q) * h / 2); } return l.pos.clone().addScaledVector(x, (a - 0.5) * w).addScaledVector(y, (b - 0.5) * h); }

  /** walk light paths from the lamps; every hit becomes a small lamp (2 bounces) */
  private bounce(n: number): VPL[] {
    const L = this.shot!.lamps, W = L.map((l) => (l.peak ?? l.power) * (l.color[0] + l.color[1] + l.color[2]) * (l.bounce ?? 1)); const S = W.reduce((a, b) => a + b, 0) || 1; const out: VPL[] = [];
    L.forEach((l, li) => {
      const k = Math.max(W[li] > 0.02 * S ? 3 : 0, Math.round((n / 1.6) * W[li] / S)); const { x, y, z } = this.basis(l);
      for (let i = 0; i < k; i++) {
        const e = i + 1 + li * 97, r = Math.sqrt((i + 0.5) / k), q = 6.28318 * hal(e, 2); let d = x.clone().multiplyScalar(r * Math.cos(q)).addScaledVector(y, r * Math.sin(q)).addScaledVector(z, Math.sqrt(Math.max(0, 1 - r * r))).normalize(); let h = this.ray(this.lampPoint(l, hal(e, 3), hal(e, 5)), d); if (!h) continue;
        // lamp of radiant power P: every ray carries P / k; a matt patch sends it on with its colour
        const g0 = l.bounce ?? 1; let c: V3 = [l.color[0] * h.c[0] * g0, l.color[1] * h.c[1] * g0, l.color[2] * h.c[2] * g0]; const f = 1 / k; out.push({ p: h.p, n: h.n, c: [c[0] * f, c[1] * f, c[2] * f], lamp: li });
        if (i % 5 < 3) { const u = Math.abs(h.n.z) > 0.9 ? new THREE.Vector3(1, 0, 0) : new THREE.Vector3(0, 0, 1), X = h.n.clone().cross(u).normalize(), Y = X.clone().cross(h.n), r2 = Math.sqrt(hal(e, 7)), q2 = 6.28318 * hal(e, 11); d = X.multiplyScalar(r2 * Math.cos(q2)).addScaledVector(Y, r2 * Math.sin(q2)).addScaledVector(h.n, Math.sqrt(1 - r2 * r2)); const g = this.ray(h.p.clone().addScaledVector(h.n, 1e-3), d.normalize()); if (g) { c = [c[0] * g.c[0], c[1] * g.c[1], c[2] * g.c[2]]; const f2 = f / 0.6; out.push({ p: g.p, n: g.n, c: [c[0] * f2, c[1] * f2, c[2] * f2], lamp: li }); } }
      }
    });
    const R = mulberry(7); for (let i = out.length - 1; i > 0; i--) { const j = Math.floor(R() * (i + 1)); [out[i], out[j]] = [out[j], out[i]]; } return out;
  }
  private depthOf(m: THREE.ShaderMaterial) {
    let d = this.depthMats.get(m); if (d) return d; const D = { ...m.defines, DEPTH_: 1 };
    d = new THREE.ShaderMaterial({ vertexShader: MAIN_VERT, fragmentShader: DEPTH_FRAG, glslVersion: THREE.GLSL3, uniforms: m.uniforms, defines: D, side: THREE.DoubleSide }); this.depthMats.set(m, d); return d;
  }
  private meshes() { const o: THREE.Mesh[] = []; this.shot!.root.traverse((x) => { if ((x as THREE.Mesh).isMesh) o.push(x as THREE.Mesh); }); return o; }

  private shadowMap(slot: number, p: THREE.Vector3, dir: THREE.Vector3, fov: number, far: number, px: number) {
    const c = this.lc, res = this.res; c.fov = fov; c.near = 0.012; c.far = far; c.up.set(0, 0, 1); if (Math.abs(dir.z) > 0.97) c.up.set(0, 1, 0); c.position.copy(p); c.lookAt(p.clone().add(dir)); c.updateMatrixWorld(true); c.updateProjectionMatrix();
    const x = (slot % 4) * res, y = Math.floor(slot / 4) * res; this.shadows.viewport.set(x, y, px, px); this.shadows.scissor.set(x, y, px, px); this.shadows.scissorTest = true; this.gl.setRenderTarget(this.shadows); this.gl.setClearColor(0xffffff, 1); this.gl.clear(true, true, false); this.gl.render(this.scene, c);
    (this.U.uLm.value as THREE.Matrix4[])[slot].multiplyMatrices(c.projectionMatrix, c.matrixWorldInverse); (this.U.uLt.value as THREE.Vector4[])[slot].set(x / (res * 4), y / (res * 3), px / (res * 4), px / (res * 3));
  }
  /** lamps + bounce lights for sub-picture i of n */
  private lights(i: number, n: number, vp: VPL[], perPass: number) {
    const s = this.shot!, U = this.U, L = s.lamps.filter((l) => l.power > 1e-5).slice(0, MAX_L); const ms = this.meshes(); const keep = ms.map((m) => m.material);
    ms.forEach((m) => { m.material = this.depthOf(m.material as THREE.ShaderMaterial); m.userData.v0 = m.visible; if (!(keep[ms.indexOf(m)] as THREE.Material).userData.cast) m.visible = false; });
    const thick = ms.filter((m) => m.userData.noVpl && m.visible); const p4 = U.uLp.value as THREE.Vector4[], d4 = U.uLd.value as THREE.Vector4[], c4 = U.uLc.value as THREE.Vector4[];
    L.forEach((l, k) => {
      const a = (hal(i + 1, 2) + hal(k + 1, 5)) % 1, b = (hal(i + 1, 3) + hal(k + 1, 7)) % 1; const p = this.lampPoint(l, a, b), { x, y, z } = this.basis(l); (U.uLx.value as THREE.Vector4[])[k].set(x.x, x.y, x.z, l.size / 2); (U.uLy.value as THREE.Vector4[])[k].set(y.x, y.y, y.z, (l.sizeY ?? l.size) / 2); (U.uL0.value as THREE.Vector4[])[k].set(l.pos.x, l.pos.y, l.pos.z, 0); this.shadowMap(k, p, z, l.cone ?? 140, l.far ?? 30, l.res ?? this.res);
      p4[k].set(p.x, p.y, p.z, l.spec ?? 1); d4[k].set(z.x, z.y, z.z, l.diff ?? 1); (U.uLw.value as THREE.Vector4[])[k].set(l.behind?.[0] ?? -1e4, l.behind?.[1] ?? 1e4, 0.41, 0); const e = l.power / Math.PI; c4[k].set(l.color[0] * e, l.color[1] * e, l.color[2] * e, l.far ?? 30);
    });
    thick.forEach((m) => { m.visible = false; }); const lod = ms.filter((m) => m.geometry.userData.lod); lod.forEach((m) => { m.userData.ix = m.geometry.index; m.geometry.setIndex(m.geometry.userData.lod); }); let q = 0; if (vp.length) for (let j = 0; j < perPass; j++) {
      const v = vp[(i * perPass + j) % vp.length], k = MAX_L + q, l = s.lamps[v.lamp]; if (l.power <= 1e-5) continue; const p = v.p.clone().addScaledVector(v.n, 0.012); this.shadowMap(k, p, v.n, 152, 30, Math.min(this.res, 512));
      const use = Math.min(n * perPass, 1e9), e = l.power / Math.PI * (vp.length / perPass) * (Math.ceil(use / vp.length) * vp.length === use ? 1 : 1); p4[k].set(p.x, p.y, p.z, 0); (U.uLw.value as THREE.Vector4[])[k].set(l.behind?.[0] ?? -1e4, l.behind?.[1] ?? 1e4, 0.41, 0); d4[k].set(v.n.x, v.n.y, v.n.z, 1); c4[k].set(v.c[0] * e, v.c[1] * e, v.c[2] * e, 30); q++;
    }
    lod.forEach((m) => m.geometry.setIndex(m.userData.ix)); U.uNL.value = L.length; U.uNV.value = q; ms.forEach((m, k) => { m.material = keep[k]; m.visible = m.userData.v0; });
  }
  /** small cube picture of the room, seen by metal, glass and polished floors */
  private bakeEnv(vp: VPL[]) {
    const s = this.shot!, p = s.probe; if (!p) { this.U.uEnvOn.value = 0; this.envReady = true; return; }
    const N = 10, cc = new THREE.CubeCamera(0.03, 40, this.envT); this.U.uProbe.value.set(...p); this.U.uEnvOn.value = 0; this.U.uEye.value.set(...p); cc.position.set(...p); cc.updateMatrixWorld(true);
    for (let f = 0; f < 6; f++) { this.gl.setRenderTarget(this.env, f); this.gl.setClearColor(0x000000, 1); this.gl.clear(); }
    for (let i = 0; i < N; i++) { this.U.uPass.value = i; this.lights(i, N, vp, MAX_V); this.gl.setClearColor(0x000000, 1); this.gl.autoClear = true; cc.update(this.gl, this.scene); this.gl.autoClear = false; this.quad.material = this.cp; this.cp.uniforms.uW.value = 1 / N; for (let f = 0; f < 6; f++) { this.cp.uniforms.uF.value = f; this.gl.setRenderTarget(this.env, f); this.gl.render(this.qs, this.qc); } }
    this.U.uEnvOn.value = 1; this.envReady = true;
  }
  private prof: Record<string, number> = {}; profile = false; private tick0 = 0;
  /** real time per stage (waits for the software GPU), only for measuring */
  private tick(k: string) { if (!this.profile) return; const g = this.gl.getContext(), px = new Float32Array(4); this.gl.setRenderTarget(this.accum[0]); g.readPixels(0, 0, 1, 1, g.RGBA, g.FLOAT, px); const n = performance.now(); if (k) this.prof[k] = Math.round((this.prof[k] ?? 0) + n - this.tick0); this.tick0 = n; }
  /** depth first, then every pixel is shaded exactly once */
  private primary(c: THREE.Camera) {
    const ms = this.meshes(), keep = ms.map((m) => m.material as THREE.ShaderMaterial); ms.forEach((m, i) => { m.material = this.depthOf(keep[i]); }); this.gl.render(this.scene, c);
    ms.forEach((m, i) => { m.material = keep[i]; keep[i].depthFunc = THREE.EqualDepth; keep[i].depthWrite = false; }); this.gl.render(this.scene, c); keep.forEach((k) => { k.depthFunc = THREE.LessEqualDepth; k.depthWrite = true; });
  }
  /** what does shading cost? every variant switches one part off (3 pictures each) */
  bench(time: number) {
    const s = this.shot!, ms = this.meshes().map((m) => m.material as THREE.ShaderMaterial), out: Record<string, number> = {}, n = 3; this.profile = true; const run = (k: string, on: () => void, zero = false) => { on(); this.nol = zero; const N = this.samples; this.samples = 1; this.render(time, 0, 24); this.samples = n; this.prof = {}; this.render(time, 0, 24); this.samples = N; out[k] = Math.round((this.prof.picture ?? 0) / n); this.nol = false; };
    const defs = ms.map((m) => ({ ...m.defines })), rs = ms.map((m) => m.uniforms.uR.value.clone()); const dx = (ks: string[]) => ms.forEach((m) => { for (const k of ks) delete m.defines[k]; m.needsUpdate = true; }); void s;
    run("all", () => {}); run("no lights", () => {}, true); run("no env", () => { this.U.uEnvOn.value = 0; }); run("+ no aniso", () => { for (const m of ms) for (const u of Object.values(m.uniforms)) { const t = u.value as THREE.Texture; if (t?.isTexture && t.anisotropy > 1) { t.anisotropy = 1; t.needsUpdate = true; } } }); run("+ no noise", () => { dx(["DUST_", "FOLDS_"]); ms.forEach((m) => m.uniforms.uR.value.set(0, 0.5, 0, 0)); }); run("+ no detail", () => dx(["DETAIL_"])); run("+ no normal map", () => dx(["USE_NOR_"])); run("+ no lights either", () => {}, true); void defs; void rs; return out;
  }
  private nol = false;
  /** @returns ms */
  render(time: number, frame: number, fps: number) {
    const T0 = performance.now(), s = this.shot!, gl = this.gl, N = this.samples, sh = (s.shutter ?? 0.5) / fps; gl.info.reset();
    const upd = (t: number) => { s.update?.(t); s.root.updateMatrixWorld(true); for (const l of s.lamps) l.update?.(t, l); };
    upd(time); const nv = s.vpls ?? 64; if (!this.vplCache || s.lamps.some((l) => l.moves && (l.bounce ?? 1) > 0)) this.vplCache = this.bounce(nv);
    const vp = this.vplCache, per = Math.max(1, Math.min(MAX_V, Math.ceil(vp.length / N))); this.U.uAmb.value.set(...s.ambient); this.U.uHaze.value = s.haze ?? 0;
    this.prof = {}; this.tick(""); if (!this.envReady) this.bakeEnv(vp); this.tick("env");
    gl.setClearColor(0x000000, 0); for (const a of this.accum) { gl.setRenderTarget(a); gl.clear(); }
    // use every bounce light equally often
    let A = 0; const loops = Math.max(1, Math.floor((N * per) / Math.max(1, vp.length))), use = vp.length ? vp.slice(0, Math.min(vp.length, N * per)) : vp; void loops;
    for (let i = 0; i < N; i++) {
      const t = time + ((i + 0.5) / N - 0.5) * sh; upd(t); this.tick(""); this.lights(i, N, use, per); this.tick("lights"); const v = s.view(t), c = this.cam, P = new THREE.Vector3(...(v.pos as V3)), Q = new THREE.Vector3(...(v.look as V3));
      const z = Q.clone().sub(P).normalize(), x = z.clone().cross(new THREE.Vector3(0, 0, 1)).normalize(), y = x.clone().cross(z), ro = (v.roll * Math.PI) / 180, X = x.clone().multiplyScalar(Math.cos(ro)).addScaledVector(y, Math.sin(ro)), Y = y.clone().multiplyScalar(Math.cos(ro)).addScaledVector(x, -Math.sin(ro));
      const r = Math.sqrt(hal(i + 1, 5)), q = 6.28318 * hal(i + 1, 7), ap = (v.lens / 1000 / v.fstop) / 2, lx = r * Math.cos(q) * ap, ly = r * Math.sin(q) * ap; const fov = 2 * Math.atan(18 / v.lens), hh = Math.tan(fov / 2) * c.near, hw = (hh * this.w) / this.h, k = c.near / v.focus;
      const j0 = hal(i + 1, 2) - 0.5, j1 = hal(i + 1, 3) - 0.5, jx = (j0 * 2 * hw) / this.pw, jy = (j1 * 2 * hh) / this.ph; this.add.uniforms.uJ.value.set(j0, j1);
      c.position.copy(P).addScaledVector(X, lx).addScaledVector(Y, ly); c.matrixAutoUpdate = false; c.matrix.makeBasis(X, Y, z.clone().negate()).setPosition(c.position); c.matrixWorld.copy(c.matrix); c.matrixWorldNeedsUpdate = false; c.matrixWorldInverse.copy(c.matrixWorld).invert();
      c.projectionMatrix.makePerspective(-hw - lx * k + jx, hw - lx * k + jx, hh - ly * k + jy, -hh - ly * k + jy, c.near, c.far); c.projectionMatrixInverse.copy(c.projectionMatrix).invert();
      this.U.uEye.value.copy(c.position); this.U.uRnd.value.set(hal(i + 1, 2), hal(i + 1, 3), hal(i + 1, 5), hal(i + 1, 7)); this.U.uTime.value = t; this.U.uPass.value = i; gl.setRenderTarget(this.pass); gl.setClearColor(0x000000, 1); gl.clear(); if (this.nol) { this.U.uNL.value = 0; this.U.uNV.value = 0; } this.primary(c); this.tick("picture");
      this.add.uniforms.uA.value = this.accum[A].textures[0]; this.add.uniforms.uA2.value = this.accum[A].textures[1]; this.add.uniforms.uB.value = this.pass.texture; this.add.uniforms.uClamp.value = 14 / 2 ** s.exposure; this.full(this.add, this.accum[1 - A]); A = 1 - A;
    }
    const b = this.blur.uniforms; this.resolve(A, N); let src: THREE.Texture = this.sharp.texture; for (let k = 0; k < 5; k++) { const a = this.bl[k * 2], d = this.bl[k * 2 + 1]; b.uA.value = src; b.uDir.value.set(1 / a.width, 0); this.full(this.blur, a); b.uA.value = a.texture; b.uDir.value.set(0, 1 / a.height); this.full(this.blur, d); src = d.texture; }
    const o = this.post.uniforms; o.uA.value = this.sharp.texture; [0, 1, 2, 3, 4].forEach((k) => { o[`uB${k}`].value = this.bl[k * 2 + 1].texture; }); o.uExp.value = 2 ** s.exposure; o.uBloom.value = s.bloom ?? 0.06; o.uFrame.value = frame; o.uGrade.value.set(s.grade?.contrast ?? 1.32, s.grade?.sat ?? 1.12, 0, 0); o.uTint.value.set(...(s.grade?.tint ?? [1, 1, 1]));
    this.full(this.post, null); const px = new Uint8Array(4); gl.getContext().readPixels(0, 0, 1, 1, gl.getContext().RGBA, gl.getContext().UNSIGNED_BYTE, px); // waits until the picture is finished
    this.stats = { ms: Math.round(performance.now() - T0), calls: gl.info.render.calls, tris: gl.info.render.triangles, vpls: vp.length, ...this.prof }; return this.stats.ms;
  }
  dispose() { this.gl.dispose(); }
}
