// GLSL of the renderer (see engine.ts)
export const MAX_L = 8, MAX_V = 4;
export const FULL_VERT = "out vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }";

export const MAIN_VERT = /* glsl */ `
#ifdef ANIM_
in vec3 posB; in vec3 norB;
#endif
#ifdef VCOL_
in vec3 vcol; out vec3 vCol;
#endif
uniform float uMix; invariant gl_Position; out vec3 vP, vN, vO, vON; out vec2 vT; flat out mat3 vM;
void main(){
  vec3 p = position, n = normal;
  #ifdef ANIM_
  p = mix(p, posB, uMix); n = mix(n, norB, uMix);
  #endif
  #ifdef VCOL_
  vCol = vcol;
  #endif
  vM = mat3(modelMatrix); vO = p; vON = n; vT = uv; vec4 w = modelMatrix * vec4(p, 1.); vP = w.xyz; vN = normalize(mat3(modelMatrix) * n); gl_Position = projectionMatrix * viewMatrix * w;
}`;

const COMMON = /* glsl */ `
precision highp float; precision highp int; precision highp sampler2D;
uint pcg(uint v){ uint s = v * 747796405u + 2891336453u; uint w = ((s >> ((s >> 28u) + 4u)) ^ s) * 277803737u; return (w >> 22u) ^ w; }
float hash1(uvec2 p, uint k){ return float(pcg(p.x + pcg(p.y + pcg(k)))) / 4294967295.; }
float h3(vec3 p){ uvec3 q = uvec3(ivec3(floor(p)) + 32768); return float(pcg(q.x + pcg(q.y + pcg(q.z)))) / 4294967295.; }
float vnoise(vec3 p){ vec3 f = fract(p), i = floor(p); f = f * f * (3. - 2. * f);
  return mix(mix(mix(h3(i), h3(i + vec3(1,0,0)), f.x), mix(h3(i + vec3(0,1,0)), h3(i + vec3(1,1,0)), f.x), f.y), mix(mix(h3(i + vec3(0,0,1)), h3(i + vec3(1,0,1)), f.x), mix(h3(i + vec3(0,1,1)), h3(i + vec3(1,1,1)), f.x), f.y), f.z); }
float fbm(vec3 p){ return .5 * vnoise(p) + .25 * vnoise(p * 2.03 + 7.) + .15 * vnoise(p * 4.1 + 3.) + .1 * vnoise(p * 8.3 + 1.); }
`;
const SURF_U = /* glsl */ `
uniform vec3 uColor, uEmi, uTransCol, uEye, uAmb, uProbe, uBoxA, uBoxB; uniform sampler2D uMap, uNor, uRoughMap, uArm, uAO, uEmap, uDetail; uniform float uSS, uEnvMax, uSat, uDetailScale, uDetailAmt, uObj, uTime, uPass, uHaze; uniform vec4 uP, uQ, uR, uS;
in vec3 vP, vN, vO, vON; in vec2 vT; flat in mat3 vM;
#ifdef VCOL_
in vec3 vCol;
#endif
float rn(uint k){ return fract(hash1(uvec2(gl_FragCoord.xy), k) + uPass * (k % 2u == 0u ? .61803399 : .75487767)); }
`;
const ALPHA = /* glsl */ `
  float al = uP.w;
  #ifdef USE_ATEST_
  al *= texture(uMap, vT).a;
  #endif
  if (al < .999 && al < rn(91u) + .001) discard;
`;
export const DEPTH_FRAG = COMMON + SURF_U + /* glsl */ `
out vec4 o;
void main(){
  ${ALPHA}
  #if defined(MODE_) && MODE_ == 2
  if (vP.z > uS.x || vP.z < uS.y) discard;
  #endif
  o = vec4(distance(vP, cameraPosition), 0., 0., 1.);
}`;

export const MAIN_FRAG = COMMON + SURF_U + /* glsl */ `
const float PI = 3.14159265;
uniform mat4 uLm[${MAX_L + MAX_V}]; uniform vec4 uLp[${MAX_L + MAX_V}], uLd[${MAX_L + MAX_V}], uLc[${MAX_L + MAX_V}], uLt[${MAX_L + MAX_V}]; uniform vec4 uLx[${MAX_L}], uLy[${MAX_L}], uL0[${MAX_L}], uLw[${MAX_L + MAX_V}]; uniform int uNL, uNV; uniform sampler2D uSh; uniform float uShRes, uEnvOn; uniform samplerCube uEnv;
out vec4 o;

/** 1 = lit; also returns how much material lies between lamp and point */
vec3 gG; // flat normal of the triangle
float shadow(int k, vec3 p, vec3 n, float d, float jit, out float thick){
  vec3 r0 = vec3(uLm[k][0][0], uLm[k][1][0], uLm[k][2][0]), r1 = vec3(uLm[k][0][1], uLm[k][1][1], uLm[k][2][1]); float tx = 2. / (length(r0) * uLt[k].z * float(textureSize(uSh, 0).x)); // width of one shadow pixel at 1 m
  #ifdef SSS_
  float off = .0010 + d * max(.0012, tx * .8); // round, soft skin: step a good pixel away from the surface
  #else
  float off = .0010 + d * .0012;
  #endif
  thick = 0.; vec3 q = p + n * off; vec4 c = uLm[k] * vec4(q, 1.); if (c.w <= 0.) return 0.; vec2 u = c.xy / c.w * .5 + .5; if (u.x <= .002 || u.y <= .002 || u.x >= .998 || u.y >= .998) return 0.;
  ivec2 sz = textureSize(uSh, 0); float px = uLt[k].z * float(sz.x); float a = rn(20u + uint(k)) * 6.2832, r = sqrt(rn(40u + uint(k))) * jit; vec2 t = u * px + r * vec2(cos(a), sin(a)); t = clamp(t, vec2(.5), vec2(px - .5));
  // how far away would this flat surface be, seen through exactly that shadow pixel? No speckles at grazing light, no leaks through gaps
  vec2 nd = (floor(t) + .5) / px * 2. - 1.; vec3 rd = normalize(uLd[k].xyz + r0 * (nd.x / dot(r0, r0)) + r1 * (nd.y / dot(r1, r1)));
  float D = distance(q, uLp[k].xyz), dn = dot(rd, gG), De = abs(dn) > 1e-3 ? dot(q - uLp[k].xyz, gG) / dn : D; De = clamp(De, D * .955, D * 1.06);
  float z = texelFetch(uSh, ivec2(uLt[k].xy * vec2(sz) + t), 0).r; thick = max(0., De - z); return De < z + .0012 + D * max(.0018, tx * (k < ${MAX_L} ? .35 : 1.)) ? 1. : 0.;
}
/** closed door: light from behind it may only pass where its straight line crosses the gap at the bottom (plane y, gap height, half width) */
float gate(int k, vec3 p){ vec4 w = uLw[k]; float ly = uLp[k].y; if (p.y >= w.x || ly <= w.x) return 1.; vec3 c = mix(p, uLp[k].xyz, (w.x - p.y) / (ly - p.y)); return c.z < w.y && abs(c.x) < w.z ? 1. : 0.; }
/** a lamp has no hard edge: it fades towards the rim of its picture */
float cone(int k, vec3 p){ vec4 c = uLm[k] * vec4(p, 1.); return c.w <= 0. ? 0. : gate(k, p) - gate(k, p) * smoothstep(.45, 1., length(c.xy) / c.w); }
float ggx(float nh, float a2){ float d = nh * nh * (a2 - 1.) + 1.; return a2 / (PI * d * d); }
float vis(float nl, float nv, float a2){ return .5 / (nl * sqrt(nv * nv * (1. - a2) + a2) + nv * sqrt(nl * nl * (1. - a2) + a2) + 1e-5); }

void main(){ // no discard here: with it the software GPU shades hidden surfaces too; the depth pass has already cut the holes
  vec3 V = normalize(uEye - vP), G = cross(dFdx(vP), dFdy(vP)); float gl2 = dot(G, G); vec3 N = dot(vN, vN) > 1e-12 ? normalize(vN) : V; G = gl2 > 1e-24 ? G / sqrt(gl2) : N; if (dot(G, V) < 0.) G = -G; gG = G; if (dot(N, G) < 0.) N = -N; vec3 Ns = N;
  vec3 alb = uColor; float rough = uP.x, metal = uP.y, ao = 1.; vec3 tn = vec3(0., 0., 1.), T, B;
  #ifdef VCOL_
  alb *= vCol;
  #endif
  #ifdef TRIPLANAR_
    #ifdef WORLD_
    vec3 Q = vP, W = pow(abs(vN), vec3(6.));
    #else
    vec3 Q = vO, W = pow(abs(vON), vec3(6.));
    #endif
    W /= W.x + W.y + W.z; float rt = rn(5u); vec3 qx = dFdx(Q) * uQ.w * uSS, qy = dFdy(Q) * uQ.w * uSS; Q *= uQ.w; vec2 u, ux, uy;
    if (rt < W.x) { u = Q.yz; ux = qx.yz; uy = qy.yz; T = vec3(0,1,0); B = vec3(0,0,1); } else if (rt < W.x + W.y) { u = Q.xz; ux = qx.xz; uy = qy.xz; T = vec3(1,0,0); B = vec3(0,0,1); } else {
    #ifdef TURN_
    u = Q.yx; ux = qx.yx; uy = qy.yx; T = vec3(0,1,0); B = vec3(1,0,0);
    #else
    u = Q.xy; ux = qx.xy; uy = qy.xy; T = vec3(1,0,0); B = vec3(0,1,0);
    #endif
    }
    #ifndef WORLD_
    u += uObj * vec2(3.7, 5.3); T = normalize(vM * T); B = normalize(vM * B);
    #endif
    #define TX(s) textureGrad(s, u, ux, uy)
  #else
    vec2 u = vT; vec3 dp1 = dFdx(vP), dp2 = dFdy(vP); vec2 d1 = dFdx(u), d2 = dFdy(u); vec3 p2 = cross(dp2, N), p1 = cross(N, dp1); T = p2 * d1.x + p1 * d2.x; B = p2 * d1.y + p1 * d2.y; float iv = inversesqrt(max(max(dot(T, T), dot(B, B)), 1e-20)); T *= iv; B *= iv;
    float tb = log2(uSS);
    #define TX(s) texture(s, u, tb)
  #endif
  #ifdef USE_MAP_
  alb *= TX(uMap).rgb;
  #ifdef SAT_
  alb = max(vec3(0.), mix(vec3(dot(alb, vec3(.2126, .7152, .0722))), alb, uSat));
  #endif
  #endif
  #ifdef USE_NOR_
  tn = TX(uNor).xyz * 2. - 1.; N = normalize(N + (T * tn.x + B * tn.y) * uP.z);
  #endif
  #ifdef USE_ROUGH_
  rough *= TX(uRoughMap).g;
  #endif
  #ifdef USE_ARM_
  { vec3 q = TX(uArm).rgb; ao = q.r; rough *= q.g; metal *= q.b; }
  #endif
  #ifdef USE_AO_
  ao = TX(uAO).r;
  #endif
  #ifdef DETAIL_
  { vec3 W2 = pow(abs(vON), vec3(6.)); W2 /= W2.x + W2.y + W2.z; float r2 = rn(6u); vec3 qx = dFdx(vO) * uDetailScale * uSS, qy = dFdy(vO) * uDetailScale * uSS, q = vO * uDetailScale; vec2 a, b, c; if (r2 < W2.x) { a = q.yz; b = qx.yz; c = qy.yz; } else if (r2 < W2.x + W2.y) { a = q.xz; b = qx.xz; c = qy.xz; } else { a = q.xy; b = qx.xy; c = qy.xy; }
    vec3 dn = textureGrad(uDetail, a, b, c).xyz * 2. - 1.; vec3 X = normalize(cross(N, vec3(.13, .37, .91))), Y = cross(N, X); N = normalize(N + (X * dn.x + Y * dn.y) * uDetailAmt); alb *= 1. - .35 * uDetailAmt * (1. - dn.z); }
  #endif
  #ifdef FOLDS_
  { float s = uS.z, e = .004; vec3 q = vO * s; q += .55 * vec3(vnoise(q * .8), vnoise(q * .8 + 9.), 0.); vec3 st = vec3(1., 2.6, 1.); float f0 = 1. - abs(2. * vnoise(q * st) - 1.), fx = 1. - abs(2. * vnoise((q + vec3(e * s, 0, 0)) * st) - 1.), fy = 1. - abs(2. * vnoise((q + vec3(0, e * s, 0)) * st) - 1.), fz = 1. - abs(2. * vnoise((q + vec3(0, 0, e * s)) * st) - 1.);
    vec3 g = vec3(fx - f0, fy - f0, fz - f0) / e * .004 * uS.y; g = vM * g; N = normalize(N - (g - N * dot(g, N))); }
  #endif
  if (uR.w > 0.) alb *= 1. + uR.w * (fbm(vO * 5. + uObj * 31.) - .5) * 2.;
  #ifdef DUST_
  { float k = smoothstep(.38, .72, fbm(vP * vec3(7.))) * uR.x * smoothstep(.4, .9, vN.z); k *= .55 + .45 * vnoise(vP * 420.); alb = mix(alb, vec3(.30, .285, .26), k); rough = mix(rough, .97, k); }
  #endif
  if (uR.z > 0.) { float k = uR.z * smoothstep(.42, .58, fbm(vP * 1.7)); rough = mix(rough, .09, k); alb *= 1. - .45 * k; N = normalize(mix(N, Ns, k * .9)); }
  if (dot(N, V) < .02) N = normalize(N + V * (.02 - dot(N, V)));
  rough = clamp(rough, .035, 1.); float nv = max(dot(N, V), .02), a = rough * rough, a2 = max(a * a, 1e-5); vec3 F0 = mix(vec3(.08 * uR.y), alb, metal), dif = alb * (1. - metal); vec3 col = vec3(0.), spc = vec3(0.);
  float smo = 1. - smoothstep(.12, .24, rough); // smooth things mirror the lamp shape, rough things get a highlight
  vec3 dL = vec3(0.);
  // random mirror direction (GGX) for this picture and pixel
  float r1 = rn(60u), r2 = rn(61u), ct = sqrt((1. - r1) / (1. + (a2 - 1.) * r1)), st = sqrt(max(0., 1. - ct * ct)), ph = 6.28318 * r2; vec3 X = normalize(abs(N.z) < .9 ? cross(N, vec3(0,0,1)) : cross(N, vec3(1,0,0))), Y = cross(N, X), Hr = X * (st * cos(ph)) + Y * (st * sin(ph)) + N * ct, R = reflect(-V, Hr); if (dot(R, G) < 0.) R = reflect(R, G);
  vec3 Fr = F0 + (1. - F0) * pow(1. - max(0., dot(V, Hr)), 5.) * (1. - rough * .7);
  for (int k = 0; k < ${MAX_L}; k++) {
    if (k >= uNL) break; vec3 l = uLp[k].xyz - vP; float d = length(l); l /= d; float cl = dot(-l, uLd[k].xyz), nl = dot(N, l), th; if (cl <= 0. && smo < .01) continue;
    #ifdef SSS_
    float s = shadow(k, vP, Ns, d, 2.2, th); float nw = dot(normalize(mix(N, Ns, .65)), l); vec3 wr = vec3(.42, .20, .12) * uQ.x; vec3 e = clamp((vec3(nl, nl, nl) * vec3(.25, .6, .8) + nw * vec3(.75, .4, .2) + wr) / ((1. + wr) * (1. + wr)), 0., 1.);
    vec3 E = uLc[k].rgb * max(0., cl) / max(d * d, 1e-4) * uLd[k].w * cone(k, vP); dL += E * e * mix(vec3(s), vec3(1.), exp(-th * vec3(260., 700., 1100.)) * uQ.x * .9); dL += E * exp(-(th + .002) * vec3(95., 330., 520.)) * uQ.x * .30 * max(0., .35 - nl) * (1. - s);
    #else
    if (nl <= 0. && uQ.z <= 0.) { if (smo < .01) continue; }
    float s = shadow(k, vP, dot(Ns, l) > 0. ? Ns : -Ns, d, 1.6, th); vec3 E = uLc[k].rgb * max(0., cl) / max(d * d, 1e-4) * cone(k, vP); dL += E * max(0., nl) * s * uLd[k].w;
      #ifdef TRANS_
      dL += uTransCol / max(alb, vec3(.02)) * E * max(0., -nl) * s * uQ.z * uLd[k].w;
      #endif
    #endif
    float sp = uLp[k].w; if (sp < 0.) sp = metal > .5 ? -sp : 0.; // below 0 = a glint that only metal shows
    if (sp > 0. && s > 0.) {
      vec3 h = normalize(l + V); float nh = max(0., dot(N, h)), vh = max(0., dot(V, h)); vec3 F = F0 + (1. - F0) * pow(1. - vh, 5.);
      if (nl > 0.) spc += F * min(ggx(nh, a2) * vis(nl, nv, a2), 40.) * nl * E * sp * (1. - smo);
      if (smo > 0.) { float dn = dot(R, uLd[k].xyz); if (dn < 0.) { float t = dot(uL0[k].xyz - vP, uLd[k].xyz) / dn; if (t > 0.) { vec3 h2 = vP + R * t - uL0[k].xyz; float x = dot(h2, uLx[k].xyz) / uLx[k].w, y = dot(h2, uLy[k].xyz) / uLy[k].w; if (abs(x) < 1. && abs(y) < 1.) spc += Fr * uLc[k].rgb / (4. * uLx[k].w * uLy[k].w) * smo * sp * ao; } } }
      #ifdef CLEAR_
      { float c2 = .0025; spc += (.04 + .96 * pow(1. - vh, 5.)) * min(ggx(max(0., dot(Ns, h)), c2) * vis(max(nl, .01), nv, c2), 30.) * max(nl, 0.) * E * uS.w; }
      #endif
    }
  }
  vec3 ind = uAmb * (.55 + .45 * N.z) * ao;
  for (int j = 0; j < ${MAX_V}; j++) {
    if (j >= uNV) break; int k = ${MAX_L} + j; vec3 l = uLp[k].xyz - vP; float d = length(l); l /= d; float cl = dot(-l, uLd[k].xyz), nl = dot(N, l), th;
    #ifdef TRANS_
    float nt = max(0., nl) + max(0., -nl) * uQ.z;
    #else
    float nt = max(0., nl);
    #endif
    #ifdef SSS_
    nt = max(0., (nl + .25) / 1.5625);
    #endif
    if (cl <= 0. || nt <= 0.) continue; vec4 cq = uLm[k] * vec4(vP, 1.); vec2 ce = abs(cq.xy / max(cq.w, 1e-4)); float s = shadow(k, vP, Ns, d, 1.8, th) * gate(k, vP) * (1. - smoothstep(.72, .97, max(ce.x, ce.y))); ind += uLc[k].rgb * cl * nt * s / max(d * d, .035);
  }
  dL += ind * ao;
  #ifdef SHEEN_
  { float f = pow(1. - nv, 3.); dL *= 1. + uQ.y * f * 1.6; }
  #endif
  col = dif * dL + spc;
  if (uEnvOn > .5) { // small bright gaps in the probe picture would sparkle
    vec3 q = R, A = (uBoxA - vP) / q, C = (uBoxB - vP) / q, M = max(A, C); float t = max(.05, min(M.x, min(M.y, M.z))); vec3 dr = vP + q * t - uProbe; vec3 ev = textureLod(uEnv, dr, 1. + 4. * rough).rgb; ev = min(ev, vec3(uEnvMax)); float loc = dot(ind, vec3(.33)) ; col += Fr * ev * mix(1., .5, rough) * ao * (metal > .5 ? 1. : clamp(.15 + loc / (loc + .02), 0., 1.)); }
  #ifdef USE_EMAP_
  col += uEmi * texture(uEmap, vT, log2(uSS)).rgb;
  #else
  col += uEmi;
  #endif
  o = vec4(col, 1.);
}`;

export const BLUR_FRAG = /* glsl */ `precision highp float; in vec2 vUv; out vec4 o; uniform sampler2D uA; uniform vec2 uDir; uniform float uN;
void main(){ vec3 c = vec3(0.); float w = 0.; for (int i = -6; i <= 6; i++) { float k = exp(-float(i * i) / 14.); c += min(texture(uA, vUv + uDir * float(i)).rgb / uN, vec3(24.)) * k; w += k; } o = vec4(c / w, 1.); }`;

export const POST_FRAG = COMMON + /* glsl */ `
in vec2 vUv; out vec4 o; uniform sampler2D uA, uB0, uB1, uB2, uB3, uB4; uniform float uExp, uBloom, uFrame; uniform vec2 uRes; uniform vec4 uGrade; uniform vec3 uTint;
vec3 agx(vec3 v){
  const mat3 I = mat3(.842479062253094, .0423282422610123, .0423756549057051, .0784335999999992, .878468636469772, .0784336, .0792237451477643, .0791661274605434, .879142973793104);
  const mat3 O = mat3(1.19687900512017, -.0528968517574562, -.0529716355144438, -.0980208811401368, 1.15190312990417, -.0980434501171241, -.0990297440797205, -.0989611768448433, 1.15107367264116);
  v = I * v; v = clamp(log2(max(v, 1e-10)), -12.47393, 4.026069); v = (v + 12.47393) / 16.5; vec3 x = v, x2 = x * x, x4 = x2 * x2; v = 15.5 * x4 * x2 - 40.14 * x4 * x + 31.96 * x4 - 6.868 * x2 * x + .4298 * x2 + .1191 * x - .00232;
  v = pow(max(v, 0.), vec3(uGrade.x)); float l = dot(v, vec3(.2126, .7152, .0722)); v = l + uGrade.y * (v - l); return clamp(O * v, 0., 1.); // stays in display gamma 2.2
}
vec3 lens(vec2 u){ vec2 d = u - .5; float k = dot(d, d) * .0045; return vec3(texture(uA, u + d * k).r, texture(uA, u).g, texture(uA, u - d * k).b); }
void main(){
  vec3 c = lens(vUv); vec3 b = texture(uB0, vUv).rgb * .30 + texture(uB1, vUv).rgb * .25 + texture(uB2, vUv).rgb * .20 + texture(uB3, vUv).rgb * .14 + texture(uB4, vUv).rgb * .11; c = mix(c, b * vec3(1.05, 1., .97), uBloom);
  vec2 d = (vUv - .5) * vec2(uRes.x / uRes.y * 1.25, 1.); c *= 1. / pow(1. + dot(d, d) * .95, 2.); c *= uExp * uTint; c = agx(c);
  uint f = uint(uFrame) + 17u; vec2 p = vUv * uRes, q = p / max(1., uRes.x / 720.); vec2 g0 = floor(q), gf = fract(q); gf = gf * gf * (3. - 2. * gf); float g = 0., g2 = 0.; for (int y = 0; y < 2; y++) for (int x = 0; x < 2; x++) { vec2 z = g0 + vec2(x, y); float w = (x == 0 ? 1. - gf.x : gf.x) * (y == 0 ? 1. - gf.y : gf.y); g += w * (hash1(uvec2(z), f * 3u) + hash1(uvec2(z), f * 3u + 1u) - 1.); g2 += w * (hash1(uvec2(z), f * 3u + 2u) - .5); }
  float l = dot(c, vec3(.3, .6, .1)); c += (g + vec3(.35, -.1, -.35) * g2) * .040 * (.35 + 1.3 * sqrt(max(l, 0.)) * (1. - l)); c += (hash1(uvec2(p), f + 99u) - .5) / 255.; o = vec4(clamp(c, 0., 1.), 1.);
}`;
