"""CC0 people (MPFB / MakeHuman) for the Three.js version of under-the-bed: posed and animated in Blender (no rendering), written as
plain vertex data. Runs on a cloud runner:  blender -b -P people_export.py -- <out dir> [asset,asset]
Every asset = <name>.json + <name>.bin. A part holds uv, index and F frames of position + normal (int16), so the web page only blends frames."""
import json, math, os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import people as P
a = sys.argv[sys.argv.index("--") + 1:]; OUT = a[0]; ONLY = a[1].split(",") if len(a) > 1 else None
os.makedirs(OUT, exist_ok=True); os.makedirs(OUT + "/tex", exist_ok=True)

def reset():
    for c in (bpy.data.objects, bpy.data.meshes, bpy.data.armatures, bpy.data.materials):
        for x in list(c): c.remove(x)

def textures(o):
    """image files behind the mesh, by role"""
    t = {}
    for s in o.material_slots:
        if not s.material or not s.material.use_nodes: continue
        st = [s.material.node_tree]; seen = set()
        while st:
            nt = st.pop()
            if nt.name in seen: continue
            seen.add(nt.name)
            for n in nt.nodes:
                if n.type == "GROUP" and n.node_tree: st.append(n.node_tree)
                if n.type == "TEX_IMAGE" and n.image and n.image.filepath:
                    f = bpy.path.abspath(n.image.filepath); b = os.path.basename(f)
                    if b.startswith("sss") or any(x in b for x in ("_spec", "_bump", "_rough", "_mask")): continue   # helper maps, not the colour
                    k = "normal" if "normal" in b else "ao" if "_ao" in b else "diffuse"
                    if os.path.exists(f): t[k] = b; shutil.copy(f, f"{OUT}/tex/{b}")
    return t

def grab(o):
    """→ positions, normals per vertex, triangles, uv per corner (figure standing in the room)"""
    dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg); me = e.to_mesh(); n = len(me.vertices); M = np.array(e.matrix_world)
    co = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", co); no = np.empty(n * 3, np.float32); me.vertex_normals.foreach_get("vector", no)
    me.calc_loop_triangles(); t = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get("loops", t)
    lv = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", lv); uv = np.zeros(len(me.loops) * 2, np.float32)
    if me.uv_layers.active: me.uv_layers.active.uv.foreach_get("vector", uv)
    e.to_mesh_clear(); co = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]; no = no.reshape(-1, 3) @ np.linalg.inv(M[:3, :3]); no /= np.maximum(1e-9, np.linalg.norm(no, axis=1))[:, None]
    return co.astype(np.float32), no.astype(np.float32), t, lv, uv.reshape(-1, 2)

class Asset:
    def __init__(s, name): s.name = name; s.parts = {}; s.meta = {}
    def frame(s, objs, extra=()):
        bpy.context.view_layer.update()
        for o in objs:
            co, no, t, lv, uv = grab(o)
            if len(t) == 0: continue
            p = s.parts.get(o.name)
            if not p:
                q = np.concatenate([lv[:, None].astype(np.float64), np.round(uv * 16384)], 1); u, ix, inv = np.unique(q, axis=0, return_index=True, return_inverse=True); inv = inv.reshape(-1)
                p = s.parts[o.name] = dict(tex=textures(o), v=lv[ix], uv=uv[ix], idx=inv[t], pos=[], nor=[])
            p["pos"].append(co[p["v"]]); p["nor"].append(no[p["v"]])
        for name, co, no, uv, tri in extra:   # generated parts
            p = s.parts.setdefault(name, dict(tex={}, uv=uv, idx=tri, pos=[], nor=[])); p["pos"].append(co); p["nor"].append(no)
    def save(s):
        b = bytearray(); J = []
        for k, p in s.parts.items():
            pos = np.stack(p["pos"]); nor = np.stack(p["nor"]); lo = pos.min((0, 1)); sp = np.maximum(1e-6, pos.max((0, 1)) - lo); F, n = pos.shape[:2]
            q = np.round((pos - lo) / sp * 65535).astype(np.uint16); m = np.round(np.clip(nor, -1, 1) * 32767).astype(np.int16); d = dict(name=k, tex=p["tex"], verts=int(n), frames=int(F), tris=int(len(p["idx"]) // 3), lo=lo.tolist(), span=sp.tolist())
            for key, arr in (("uv", p["uv"].astype(np.float32)), ("index", p["idx"].astype(np.uint32)), ("pos", q), ("nor", m)):
                while len(b) % 4: b.append(0)
                d[key] = len(b); b += arr.tobytes()
            J.append(d); print("PART", s.name, k, n, "verts", F, "frames", "box", lo.round(2), (lo + sp).round(2), p["tex"])
        open(f"{OUT}/{s.name}.bin", "wb").write(b); json.dump(dict(parts=J, meta=s.meta), open(f"{OUT}/{s.name}.json", "w")); print("ASSET", s.name, len(b) // 1024, "KB", s.meta)

def meshes(prefix): return [o for o in bpy.data.objects if o.name.startswith(prefix) and o.type == "MESH"]
def level(objs, n):
    for o in objs:
        for m in o.modifiers:
            if m.type == "SUBSURF": m.levels = m.render_levels = n
def subdiv(objs, n):
    for o in objs:
        if not any(m.type == "SUBSURF" for m in o.modifiers): o.modifiers.new("sub2", "SUBSURF")
    level(objs, n)
def floor0(rig, objs):
    bpy.context.view_layer.update(); z = min(grab(o)[0][:, 2].min() for o in objs); rig.location.z -= z; bpy.context.view_layer.update()

HER = dict(gender=0., age=.42, muscle=.4, weight=.4, height=.5, skin="young_caucasian_female")
HIM = dict(age=.62, muscle=.42, weight=.38, height=.52, skin="middleage_caucasian_male", clothes=("male_casualsuit01",))
ARM = ["upperarm01.R", "upperarm02.R", "lowerarm01.R", "lowerarm02.R", "wrist.R"] + [f"metacarpal{i}.R" for i in range(1, 5)] + [f"finger{i}-{j}.R" for i in range(1, 6) for j in range(1, 4)]
def meshonly(b, r, A): P.keep_only(b, r, A)

def man_lying():
    """Curled up on his side, back to the camera (-Y), head to the left (-X). frame 0 = breathed out, 1 = in, 2 = in, head lifted a little."""
    b, r = P.human("man", **{**HIM, "clothes": ("male_casualsuit01",)}, hair="short02"); A = Asset("man_lying")
    for s, w in (("spine05", 6), ("spine04", 9), ("spine03", 10), ("spine02", 10), ("spine01", 8), ("neck01", 5), ("neck02", 6), ("head", 8)): P.bend(r, s, (1, 0, 0), w)
    for s, k in (("L", 1), ("R", -1)):
        up = s == "R"
        P.point(r, f"upperleg01.{s}", (.30 if up else .04, -.90 if up else -.95, .02 if up else .20)); P.point(r, f"lowerleg01.{s}", (.10 if up else .0, .42 if up else .58, -.88)); P.point(r, f"foot.{s}", (.12 if up else 0, -.45, -.88))
        P.point(r, f"upperarm01.{s}", (k * .16, -.75, -.62)); P.point(r, f"lowerarm01.{s}", (-k * .30, -.62, .72))
    r.matrix_world = Matrix.Rotation(math.radians(-90), 4, "Y") @ Matrix.Rotation(math.radians(180), 4, "Z") @ Matrix.Rotation(math.radians(-10), 4, "Z")
    objs = meshes("man"); level(objs, 1); subdiv(objs, 1); floor0(r, objs); A.frame(objs)
    for bn, w in (("spine03", 1.), ("spine02", 1.1)): r.pose.bones[bn].scale = (1 + .030 * .6 * w, 1, 1 + .030 * 1.5 * w)
    A.frame(objs); A.save()

def her_reach():
    """Her right arm reaching along +Y at floor height; shoulder in the origin. Frames: 0 relaxed reach, 1 fingers spread for the grip, 2 closed around the phone."""
    b, r = P.human("her", **HER, clothes=("female_casualsuit01",), eyes=False); A = Asset("her_reach"); W = Matrix.Rotation(math.radians(-90), 4, "X") @ Matrix.Rotation(math.radians(180), 4, "Z"); inv = W.to_3x3().inverted()
    d = inv @ Vector((-.27, 1, -.06)).normalized(); up = inv @ Vector((0, 0, 1)); pb = r.pose.bones
    P.point(r, "upperarm01.R", d); P.point(r, "lowerarm01.R", d - up * .06)
    across = lambda: (pb["finger5-1.R"].head - pb["finger2-1.R"].head).normalized(); want = d.cross(up).normalized()
    ang = math.degrees(math.atan2(across().cross(want).dot(d), across().dot(want)))
    for bn, k in (("upperarm02.R", .15), ("lowerarm01.R", .25), ("lowerarm02.R", .35), ("wrist.R", .25)): P.bend(r, bn, d, ang * k)
    P.bend(r, "wrist.R", want, 10)   # the back of the hand rises, the fingers fall to the floor
    base = {p.name: p.matrix_basis.copy() for p in pb}; objs = meshes("her"); level(objs, 2); subdiv(objs, 2); P.keep_only(objs, r, ARM + ["shoulder01.R", "clavicle.R"])
    r.matrix_world = W; bpy.context.view_layer.update(); r.location = -(r.matrix_world @ pb["upperarm01.R"].head); ax = across()
    for curl, thumb in (((6, 12, 9), 0), ((3, 6, 4), -10), ((14, 26, 22), 16)):
        for p in pb: p.matrix_basis = base[p.name].copy()
        bpy.context.view_layer.update()
        for i in range(2, 6):
            for j in (1, 2, 3): P.bend(r, f"finger{i}-{j}.R", ax, -(curl[j - 1] + 1.6 * (i - 2)))
            P.bend(r, f"finger{i}-1.R", up, (3.5 - i) * -2.2)
        for j in (1, 2): P.bend(r, f"finger1-{j}.R", d, thumb * .6)
        A.frame(objs)
    A.meta = {f"f{i}": list(r.matrix_world @ pb[f"finger{i}-3.R"].tail) for i in range(1, 6)}; A.meta["palm"] = list(r.matrix_world @ pb["wrist.R"].tail); A.save()

def fist(name, shoulder, reach, grips, who, thumb=(-12, -24, -34, -16), tilt=46, sub=2, ua=(.25, 1.)):
    """Right arm, hand closed around something. The first grip defines `c` (centre of the fist) and `ax` (through the fist, thumb side)."""
    b, r = P.human("him", **who, eyes=False); A = Asset(name); W = Matrix.Rotation(math.radians(180), 4, "Z"); inv = W.to_3x3().inverted(); d = inv @ Vector(reach).normalized(); up = inv @ Vector((0, 0, 1)); pb = r.pose.bones
    P.point(r, "upperarm01.R", d * ua[0] - up * ua[1]); P.point(r, "lowerarm01.R", d); P.point(r, "wrist.R", d)
    across = lambda: (pb["finger5-1.R"].head - pb["finger2-1.R"].head).normalized(); want = -up; ang = math.degrees(math.atan2(across().cross(want).dot(d), across().dot(want)))
    for bn, k in (("lowerarm01.R", .3), ("lowerarm02.R", .4), ("wrist.R", .3)): P.bend(r, bn, d, ang * k)
    P.bend(r, "wrist.R", d.cross(up).normalized(), -tilt); ax = across(); side = d.cross(up).normalized(); base = {p.name: p.matrix_basis.copy() for p in pb}
    objs = meshes("him"); level(objs, sub); subdiv(objs, sub); r.matrix_world = W; bpy.context.view_layer.update(); r.location = Vector(shoulder) - r.matrix_world @ pb["upperarm01.R"].head
    P.keep_only(objs, r, ARM + ["shoulder01.R", "clavicle.R"]); w = lambda n: r.matrix_world @ pb[n].tail
    for n, g in enumerate(grips):
        for p in pb: p.matrix_basis = base[p.name].copy()
        bpy.context.view_layer.update()
        for i in range(2, 6):
            for j, k in ((1, 62), (2, 88), (3, 52)): P.bend(r, f"finger{i}-{j}.R", ax, -k * g * (1 - .04 * (i - 2)))
        for j in (1, 2, 3): P.bend(r, f"finger1-{j}.R", d, thumb[j - 1] * (1 if g > .3 else .2))
        P.bend(r, "finger1-1.R", side, thumb[3]); A.frame(objs)
        if n == 0:
            c = sum((w(f"finger{i}-{j}.R") for i in (2, 3, 4, 5) for j in (1, 2)), Vector()) / 8; e = lambda i: (w(f"finger{i}-1.R") + w(f"finger{i}-2.R")) / 2
            A.meta = dict(c=list(c), ax=list((e(2) - e(5)).normalized()), tips={f"f{i}": list(w(f"finger{i}-3.R")) for i in range(1, 6)}, wrist=list(r.matrix_world @ pb["wrist.R"].head), palm=list(w("metacarpal2.R")))
    A.save()

def gait(p, A=25., B=20.):
    """Leg phase 0..1 (0 = heel strike) → thigh, knee, foot pitch in degrees"""
    ip = lambda x, xs, ys: float(np.interp(x, xs, ys)); p %= 1
    th = A - (A + B) * p / .6 if p < .6 else -B + (A + B) * (1 - math.cos(math.pi * (p - .6) / .4)) / 2
    return th, ip(p, (0, .12, .35, .5, .6, .74, .9, 1), (4, 15, 6, 14, 34, 62, 22, 4)), ip(p, (0, .08, .4, .6, .78, 1), (-16, 0, 0, 52, 14, -16))
def legs(r, p, A=25., B=20.):
    for s, k, o in (("L", 1, 0.), ("R", -1, .5)):
        th, kn, ft = gait(p + o, A, B); a, b, f = math.radians(th), math.radians(th - kn), math.radians(17 + ft)
        P.point(r, f"upperleg01.{s}", (k * .04, -math.sin(a), -math.cos(a))); P.point(r, f"lowerleg01.{s}", (k * .01, -math.sin(b), -math.cos(b))); P.point(r, f"foot.{s}", (k * .12, -math.cos(f), -math.sin(f)))
BODY = lambda r: [p.name for p in r.pose.bones if not any(x in p.name for x in ("head", "neck", "jaw", "eye", "oris", "orbi", "levator", "temporalis", "special", "risorius", "tongue"))]

LIMB = lambda n: any(k in n for k in ("upperarm", "lowerarm", "wrist", "metacarpal", "finger", "upperleg", "lowerleg", "foot", "toe"))   # skin that no clothes cover

def her_sit():
    """Her own body seen from her eyes: sits on the edge of the bed, faces +Y, hips above the origin."""
    b, r = P.human("legs", **HER, clothes=("female_casualsuit01",), eyes=False); A = Asset("her_sit")
    for s, k in (("L", 1), ("R", -1)):
        P.point(r, f"upperleg01.{s}", (k * .13, -.98, -.06)); P.point(r, f"lowerleg01.{s}", (k * .03, -.10 - .06 * k, -1)); P.point(r, f"foot.{s}", (k * .12, -.95, -.32)); P.point(r, f"upperarm01.{s}", (k * .16, .10, -1)); P.point(r, f"lowerarm01.{s}", (k * .10, -.75, -.55))
    objs = meshes("legs"); level(objs, 1); subdiv(objs, 1); keep = [n for n in BODY(r) if n not in ARM and "shoulder01.R" not in n]; P.keep_only([o for o in objs if o is not b], r, keep); P.keep_only([b], r, [n for n in keep if LIMB(n)]); r.rotation_euler.z = math.pi; bpy.context.view_layer.update()
    h = r.matrix_world @ r.pose.bones["upperleg01.L"].head; r.location = -Vector((0, h.y, h.z)); A.frame(objs); A.meta = dict(neck=list(r.matrix_world @ r.pose.bones["neck01"].head)); A.save()

def her_walk(F=24):
    """One stride (two steps) seen from her own eyes; faces +Y, ground on z=0."""
    b, r = P.human("legs", **HER, clothes=("female_casualsuit01",), eyes=False); A = Asset("her_walk"); objs = meshes("legs"); subdiv(objs, 1); level(objs, 1); P.keep_only([o for o in objs if o is not b], r, BODY(r)); P.keep_only([b], r, [n for n in BODY(r) if LIMB(n)]); r.rotation_euler.z = math.pi; arm = {}
    for f in range(F):
        p = f / F; legs(r, p, 32, 27)
        for s, k, o in (("L", 1, .5), ("R", -1, 0.)):
            q = math.radians(28 * math.cos(2 * math.pi * (p + o))); P.point(r, f"upperarm01.{s}", (k * .22, -math.sin(q), -math.cos(q))); P.point(r, f"lowerarm01.{s}", (k * .05, -math.sin(q + 1.15), -math.cos(q + 1.15)))
        r.location = (0, 0, 0); floor0(r, objs); A.frame(objs); arm[f] = r.location.z
    A.meta = dict(neck=list(r.matrix_world @ r.pose.bones["neck01"].head), stride=1.4); A.save()

def cap(r, body, hz):
    """Peaked police cap, follows the head bone."""
    N = 72; pr = [(.097, 0), (.0985, .004), (.099, .034), (.101, .037), (.120, .058), (.131, .070), (.133, .076), (.128, .083), (.10, .089), (.05, .092), (.0005, .093)]
    t = np.linspace(0, 2 * math.pi, N, endpoint=False); v = []
    for q, z in pr: v += [(q * math.cos(x) * .84, q * math.sin(x) * 1.07, z + max(0, z - .036) * .55 * -math.sin(x)) for x in t]
    tri = [(j * N + i, j * N + (i + 1) % N, (j + 1) * N + (i + 1) % N, (j + 1) * N + i) for j in range(len(pr) - 1) for i in range(N)]
    vis, vt = [], []; M = 40
    for j in range(7):
        for i in range(M + 1): x = -math.pi / 2 + (i / M - .5) * 2.5; w = math.cos((i / M - .5) * math.pi) ** .55; q = .0975 + .062 * w * j / 6; vis.append((q * math.cos(x) * .84, q * math.sin(x) * 1.07, .006 - .034 * (j / 6) ** 1.3 * w))
    vt = [(j * (M + 1) + i, j * (M + 1) + i + 1, (j + 1) * (M + 1) + i + 1, (j + 1) * (M + 1) + i) for j in range(6) for i in range(M)]
    return (np.array(v), np.array(tri)), (np.array(vis), np.array(vt))
def tris(q): return np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]).reshape(-1)
def normals(v, t):
    f = t.reshape(-1, 3); n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]); o = np.zeros_like(v)
    for i in range(3): np.add.at(o, f[:, i], n)
    return o / np.maximum(1e-12, np.linalg.norm(o, axis=1))[:, None]

def vest_mask(shirt):
    """faces of the shirt that a stab vest covers: torso without sleeves, from the belt to the collar"""
    me = shirt.data; g = {x.index: x.name for x in shirt.vertex_groups}; arm = np.array([sum(q.weight for q in v.groups if any(k in g[q.group] for k in ("arm0", "wrist", "finger"))) for v in me.vertices]); z = np.array([(shirt.matrix_world @ v.co).z for v in me.vertices]); H = z.max()
    ok = (arm < .32) & (z > H - .52) & (z < H - .045); return ok
def vest(shirt, ok, keep, off=.020):
    """keep = dict that holds the triangles of the first frame: Blender splits quads differently from pose to pose"""
    co, no, t, lv, uv = grab(shirt); f = lv[t].reshape(-1, 3); f = keep.setdefault("f", f[ok[f].all(1)])
    n = normals(co.astype(np.float64), f.reshape(-1)); s = n.copy()
    for _ in range(6):   # a stiff vest has no wrinkles
        acc = np.zeros_like(s); cnt = np.zeros(len(s))
        for i, j in ((0, 1), (1, 2), (2, 0)): np.add.at(acc, f[:, i], s[f[:, j]]); np.add.at(acc, f[:, j], s[f[:, i]]); np.add.at(cnt, f[:, i], 1); np.add.at(cnt, f[:, j], 1)
        s = s * .4 + .6 * acc / np.maximum(1, cnt)[:, None]
    n = s / np.maximum(1e-9, np.linalg.norm(s, axis=1))[:, None]; use = np.unique(f); mp = -np.ones(len(co), int); mp[use] = np.arange(len(use)); p = co[use].astype(np.float64); q = p.copy(); ff = mp[f]
    for _ in range(10):
        acc = np.zeros_like(q); cnt = np.zeros(len(q))
        for i, j in ((0, 1), (1, 2), (2, 0)): np.add.at(acc, ff[:, i], q[ff[:, j]]); np.add.at(acc, ff[:, j], q[ff[:, i]]); np.add.at(cnt, ff[:, i], 1); np.add.at(cnt, ff[:, j], 1)
        q = q * .5 + .5 * acc / np.maximum(1, cnt)[:, None]
    out = q + n[use] * off; ed = {}
    for x in ff:
        for i in range(3): e = (x[i], x[(i + 1) % 3]); ed[e] = 1
    rim = [e for e in ed if (e[1], e[0]) not in ed]; m = len(out); inn = p - n[use] * .004
    v = np.concatenate([out, out, inn]); rt = [(b + m, a + m, a + 2 * m) for a, b in rim] + [(b + m, a + 2 * m, b + 2 * m) for a, b in rim]; tt = np.concatenate([ff, np.array(rt)]).reshape(-1)
    uv2 = np.stack([v[:, 0] - v[:, 0].mean(), v[:, 2]], 1); return v.astype(np.float32), normals(v, tt).astype(np.float32), uv2.astype(np.float32), tt

COP = dict(age=.55, muscle=.6, weight=.55, height=.62, skin="middleage_caucasian_male", clothes=("male_casualsuit01", "shoes04"), hair="short01")
def figure(name, who, F=16, A=25., B=20., walk=True, cop=False, arms=None, head=0., sub=0, bones=None):
    b, r = P.human("fig", **who); As = Asset(name); objs = meshes("fig"); subdiv(objs, sub); level(objs, sub); shirt = next((o for o in objs if "casualsuit" in o.name), None); pb = r.pose.bones; ex = []
    if cop:
        ok = vest_mask(shirt); keep = {}; body = grab(b)[0]; hd = pb["head"]; HM = (r.matrix_world @ hd.matrix).copy(); hv = body[body[:, 2] > body[:, 2].max() - .10]; top = body[:, 2].max(); cy = (hv[:, 1].min() + hv[:, 1].max()) / 2; O = Vector((0, cy, top - .062)); T = HM.inverted() @ Matrix.Translation(O) @ Matrix.Rotation(math.radians(4), 4, "X"); parts = cap(r, b, top)
    if head: [P.bend(r, k, (1, 0, 0), head * w) for k, w in (("neck01", .3), ("neck02", .3), ("head", .4))]
    for k, ax, w in (bones or ()): P.bend(r, k, ax, w)
    b0 = {p.name: p.matrix_basis.copy() for p in pb}
    for f in range(F):
        for p in pb: p.matrix_basis = b0[p.name].copy()
        bpy.context.view_layer.update(); p = f / F
        if walk: legs(r, p, A, B)
        else:
            for s, k in (("L", 1), ("R", -1)): P.point(r, f"upperleg01.{s}", (k * .05, .01, -1)); P.point(r, f"lowerleg01.{s}", (k * .02, .04, -1)); P.point(r, f"foot.{s}", (k * .16, -.95, -.30))
        for s, k, o in (("L", 1, .5), ("R", -1, 0.)):
            if arms and s in arms: u, l = arms[s]; sw = .03 * math.cos(2 * math.pi * p); P.point(r, f"upperarm01.{s}", (k * u[0], u[1] + sw, u[2])); P.point(r, f"lowerarm01.{s}", (k * l[0], l[1] + sw, l[2]))
            else: q = math.radians(18 * math.cos(2 * math.pi * (p + o))) if walk else .03; P.point(r, f"upperarm01.{s}", (k * .13, -math.sin(q), -math.cos(q))); P.point(r, f"lowerarm01.{s}", (k * .04, -math.sin(q + .22), -math.cos(q + .22)))
        if f == 0:   # relaxed fingers: bent once, the same pose for every frame
            for s, k in (("L", 1), ("R", -1)):
                for i in range(2, 6):
                    for j, w in ((1, 16), (2, 26), (3, 16)): P.bend(r, f"finger{i}-{j}.{s}", (0, 1, 0), k * (w + 3 * (i - 2)))
            fing = {q.name: q.matrix_basis.copy() for q in pb if q.name.startswith("finger")}
        else:
            for n, q in fing.items(): pb[n].matrix_basis = q
        r.location = (0, 0, 0); floor0(r, objs); ex = []
        if cop:
            level([shirt], 0); bpy.context.view_layer.update(); v, n, uv, t = vest(shirt, ok, keep); level([shirt], sub); bpy.context.view_layer.update(); ex.append(("vest", v, n, uv, t)); M = np.array(r.matrix_world @ pb["head"].matrix @ T)
            for nm, (cv, ct) in zip(("cap", "visor"), parts): w = (cv @ M[:3, :3].T + M[:3, 3]).astype(np.float32); tt = tris(ct); nn = normals(w, tt); ex.append((nm, w, nn.astype(np.float32), cv[:, :2].astype(np.float32), tt))
            if f == 0: As.meta["cap"] = M.tolist()
        As.frame(objs, ex)
    As.meta["stride"] = .85 * (math.sin(math.radians(A)) + math.sin(math.radians(B))) / .6; As.save()

H = ((.42, -.12, -.85), (.80, -.42, .05))
JOBS = dict(
    man_lying=man_lying, her_reach=her_reach, her_sit=her_sit, her_walk=her_walk,
    his_knife=lambda: fist("his_knife", (.25, -1.10, 1.36), (-.20, 1, .10), (1.,), HIM),
    her_mail=lambda: fist("her_mail", (.20, -4.4, 1.30), (-.55, 1, .16), (.55,), {**HER, "clothes": ("female_casualsuit01",)}, ua=(1., .9)),
    her_phone=lambda: fist("her_phone", (.25, .17, 1.45), (-.52, .66, .42), (.5, .12), {**HER, "clothes": ("female_casualsuit01",)}),
    her_lock=lambda: fist("her_lock", (.25, -1.10, 1.30), (-1.7, 1, -.16), (.62, .42), {**HER, "clothes": ("female_casualsuit01",)}, ua=(1., .6)),
    shade=lambda: figure("shade", {**HIM, "clothes": ("male_casualsuit01", "shoes04"), "hair": "short02"}, F=20, A=20, B=16),
    man_walk=lambda: figure("man_walk", {**HIM, "clothes": ("male_casualsuit01", "shoes04"), "hair": "short02"}, F=16, A=15, B=12, arms=dict(L=((.12, .42, -.9), (-.42, .42, -.80)), R=((.12, .42, -.9), (-.42, .42, -.80))), head=40),
    cop1=lambda: figure("cop1", COP, F=16, A=15, B=12, cop=True, arms=dict(L=((.12, .10, -.98), (.22, .02, -.60)))),
    cop2=lambda: figure("cop2", {**COP, "height": .56, "skin": "middleage_african_male"}, F=16, A=15, B=12, cop=True, arms=dict(R=((.12, .10, -.98), (.22, .02, -.60)))),
    officer=lambda: figure("officer", {**COP, "skin": "old_caucasian_male", "age": .70, "hair": "short01"}, F=1, walk=False, cop=True, sub=1, head=12, arms=dict(L=((.16, .05, -1), (-.10, -.75, -.45)), R=((.14, .06, -1), (.0, -.12, -1)))),
)
for k, f in JOBS.items():
    if ONLY and k not in ONLY: continue
    reset(); f()
