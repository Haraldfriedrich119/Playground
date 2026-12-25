"""floor-8: sews the two coats as real cloth on the figures and lets them fall, then moves the wearer.
blender -b -P blender/floor8_coat.py -- her|tall|tallb   → blender/assets/coat8_<name>.npz (v: [state, vertex, xyz] in the space of the figure, f: quads). Cloud only.
her: state 0 = arms down, last = right arm raised.   tall: state 0 = upright, last = bent down over somebody (tallb: with the arms held back)."""
import math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh, numpy as np
from mathutils import Matrix, Vector, noise
import people as P
from floor8_shots import *

def tube_solid(rings, n=72):
    """rings = [(centre, axis x, axis y, rx, ry)] → closed body"""
    v, f = [], []
    for c, ax, ay, rx, ry in rings: v += [c + ax * rx * math.cos(6.28318 * i / n) + ay * ry * math.sin(6.28318 * i / n) for i in range(n)]
    for j in range(len(rings) - 1): f += [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for i in range(n)]
    f += [tuple(reversed(range(n))), tuple(range((len(rings) - 1) * n, len(rings) * n))]; me = bpy.data.meshes.new("s"); me.from_pydata([tuple(x) for x in v], [], f); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); return link(bpy.data.objects.new("s", me))
def smooth_rings(K, m=14):
    """Catmull-Rom through the rings."""
    o = []; cr = lambda a, b, c, d, u: .5 * ((2 * b) + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3)
    for i in range(len(K) - 1):
        g = [K[max(0, min(len(K) - 1, i + e))] for e in (-1, 0, 1, 2)]
        for q in range(m): u = q / m; o.append(tuple(cr(*[x[k] for x in g], u) for k in range(5)))
    return o + [K[-1]]
def sew(r, hem, wide, hooded, torn, voxel=.0095, sleeve=1., snug=False):
    """Loose coat around the figure as it stands now (arms away from the body). → object with an open hem, open sleeves"""
    bpy.context.view_layer.update(); W_, B = r.matrix_world, r.pose.bones; hp = lambda n: W_ @ B[n].head; S = W_.to_scale().z; R3 = W_.to_3x3().normalized(); fr = (R3 @ V((0, -1, 0))).normalized(); sd = (R3 @ V((1, 0, 0))).normalized(); Z = V((0, 0, 1))
    aL, aR = hp("upperarm01.L"), hp("upperarm01.R"); sh = (aL - aR).length / 2; hips, waist, chest, neck, head = hp("spine05"), hp("spine03"), hp("spine01"), hp("neck01"), hp("head"); top = W_ @ B["head"].tail; mid = (aL + aR) / 2; base = V((hips.x, hips.y, hem - .03)); q = wide * S
    K = [(base + fr * .02, sd, fr, .305 * q, .245 * q), (base.lerp(hips, .5) + fr * .02, sd, fr, .270 * q, .220 * q), (hips + fr * .02, sd, fr, .236 * q, .196 * q), (waist + fr * .035, sd, fr, .212 * q, .176 * q), (chest + fr * .03, sd, fr, max(sh * 1.06, .200 * S), .168 * S), (mid + fr * .008 + Z * .012, sd, fr, sh * .98, .120 * S), (mid.lerp(neck, .6) + Z * .035, sd, fr, .105 * S, .100 * S), (neck + Z * .055 + fr * .01, sd, fr, .078 * S, .082 * S)]
    parts = [tube_solid(smooth_rings(K))]
    for s in "LR":
        P0, P1, P2 = hp(f"upperarm01.{s}"), hp(f"lowerarm01.{s}"), hp(f"wrist.{s}"); inn = (mid - P0).normalized(); C = [(P0 + inn * .10, .070), (P0, .092), (P0.lerp(P1, .5), .088), (P1, .080), (P1.lerp(P2, .5), .076), (P1.lerp(P2, 1.03 * sleeve), .072)]; rg = []
        for i, (c, ra) in enumerate(C): d = (C[min(i + 1, 5)][0] - C[max(i - 1, 0)][0]).normalized(); ax = d.cross(fr).normalized(); ra *= .84 if snug else 1.; rg.append((c, ax, d.cross(ax).normalized(), ra * S, ra * S))
        parts.append(tube_solid(smooth_rings(rg, 10), 48))
    if hooded:
        up = (top - head).normalized(); bk = -fr; c = head.lerp(top, .55) + bk * .030; bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=64, ring_count=40); h = bpy.context.object
        if snug:   # hood that sits on the hair: about 2 cm of air around the skull, a little point at the back, the front edge pulled forward over the forehead
            c = V((head.x, head.y, top.z - .090)) + bk * .012
            for v_ in h.data.vertices: x, y, z = v_.co; v_.co = c + sd * x * (.102 - .010 * max(0., y)) + bk * y * (.128 + (.022 * max(0., z) if y > 0 else .004)) + up * z * (.132 if z > 0 else .165); v_.co += (v_.co - c).normalized() * noise.noise((x * 2.1, y * 2.1 + 3, z * 2.8)) * .004
        for v_ in ([] if snug else h.data.vertices): x, y, z = v_.co; pk = max(0., y) ** 2 * max(0., z + .25); v_.co = c + sd * x * (.128 - .030 * pk) + bk * y * (.158 + .055 * pk) + up * z * (.182 if z > 0 else .20); v_.co += (v_.co - c).normalized() * (noise.noise((x * 2.4, y * 2.4 + 3, z * 3.6)) * .006 + .006 * math.sin(math.atan2(y, x) * 11 + 3 * z) * max(0., .35 - z) * (y > -.35))
        parts.append(h); parts.append(tube_solid(smooth_rings([(neck - Z * .015 + bk * .01, sd, fr, .150, .122), (neck + Z * .045 + bk * .012, sd, fr, .112, .112), (neck + Z * .10 + bk * .014, sd, fr, .098, .116)] if snug else [(neck - Z * .015 + bk * .01, sd, fr, .185, .135), (neck + Z * .045 + bk * .015, sd, fr, .150, .132), (neck + Z * .10 + bk * .02, sd, fr, .128, .138)])))
    bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in parts]; bpy.context.view_layer.objects.active = parts[0]; bpy.ops.object.join(); o = bpy.context.object; o.name = "coat8"; m = o.modifiers.new("r", "REMESH"); m.mode = "VOXEL"; m.voxel_size = voxel; m = o.modifiers.new("s", "SMOOTH"); m.factor = .5; m.iterations = 7; bpy.ops.object.convert(target="MESH"); o = bpy.context.object
    bm = bmesh.new(); bm.from_mesh(o.data); W2 = [(W_ @ B[f"wrist.{s}"].head, (W_ @ B[f"wrist.{s}"].head - W_ @ B[f"lowerarm01.{s}"].head).normalized()) for s in "LR"]; cut = []; hc = head.lerp(top, .50)
    for f in bm.faces:
        c = f.calc_center_median(); a = math.atan2((c - hips).dot(fr), (c - hips).dot(sd)); tear = torn * (max(0, noise.noise((a * 3.1, 2.7, 0))) * .9 + max(0, noise.noise((a * 11, 9.1, 0))) * .7 + max(0, noise.noise((a * 27, 5.1, 0))) * .35)
        if c.z < hem + tear and (V((c.x, c.y, 0)) - V((hips.x, hips.y, 0))).length < .55 * S: cut.append(f); continue
        if any((c - w_).dot(d) > -.012 and (c - w_).length < (.10 if snug else .16) for w_, d in W2): cut.append(f); continue
        if snug: d = c - V((head.x, head.y, top.z - .110)); (d.dot(fr) > .020 and (d.dot(sd) / .070) ** 2 + (d.z / (.088 if d.z > 0 else .110)) ** 2 < 1) and cut.append(f); continue
        if hooded: d = c - hc; (d.dot(fr) > .075 and abs(d.dot(sd)) < .088 and abs(d.z + .01) < .125) and cut.append(f)
    bmesh.ops.delete(bm, geom=list(set(cut)), context="FACES"); g = [x for x in bm.verts if not x.link_faces]; bmesh.ops.delete(bm, geom=g, context="VERTS"); bm.to_mesh(o.data); print("COAT", len(o.data.vertices), "vertices, S", round(S, 2), flush=True); return o
def skin(r, o, hooded, arm=.10, rad=.16):
    """Hangs the sewn coat on the bones, bound in the pose it was sewn in. → goal weight per vertex"""
    bpy.context.view_layer.update(); W_ = r.matrix_world; inv = W_.inverted(); B, D_ = r.pose.bones, r.data.bones; n = len(o.data.vertices); w = {}; X = np.empty(n * 3); o.data.vertices.foreach_get("co", X); X = X.reshape(-1, 3); st = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1)); hp = lambda q: np.array(W_ @ B[q].head); free = np.ones(n); goal = np.full(n, .012); S = W_.to_scale().z
    for q in "LR":
        a, m, z = hp(f"upperarm01.{q}"), hp(f"lowerarm01.{q}"), hp(f"wrist.{q}"); u = (m - a) / np.linalg.norm(m - a); l = (z - m) / np.linalg.norm(z - m); x = (X - a) @ u; r1 = np.linalg.norm(X - a - x[:, None] * u, axis=1); y = (X - m) @ l; r2 = np.linalg.norm(X - m - np.maximum(y, 0)[:, None] * l, axis=1); near = np.where(y > 0, r2, r1) < rad * S; arm_ = st(x, -.05 * S, .11 * S) * near * (((X - np.array(W_ @ B["spine03"].head)) @ (u * [1, 1, 0])) > .02); fo = st(y, -.055 * S, .055 * S); w[f"upperarm01.{q}"] = arm_ * (1 - fo); w[f"lowerarm01.{q}"] = arm_ * fo; free -= arm_; goal = np.maximum(goal, arm_ * arm); goal[(y > np.linalg.norm(z - m) * .86) & near] = .85
    zs = [(b, hp(b)[2]) for b in ("spine05", "spine04", "spine03", "spine02", "spine01", "neck01", "head")]; free = np.clip(free, 0, 1); Z = X[:, 2]
    for i, (b, z) in enumerate(zs): lo = st(Z, zs[i - 1][1], z) if i else np.ones(n); hi = 1 - st(Z, z, zs[i + 1][1]) if i < len(zs) - 1 else np.ones(n); w[b] = free * lo * hi
    goal = np.maximum(goal, .16 * st(Z, hp("spine01")[2], hp("neck01")[2]) * free)
    if hooded: goal = np.maximum(goal, .34 * st(Z, hp("neck01")[2], hp("head")[2] + .03)); bm = bmesh.new(); bm.from_mesh(o.data); [goal.__setitem__(v_.index, .92) for v_ in bm.verts if v_.is_boundary and v_.co.z > hp("neck01")[2]]
    tot = sum(w.values()); M = np.zeros((n, 4, 4)); L = {b: np.array(B[b].matrix @ D_[b].matrix_local.inverted()) for b in w}
    for b, k in w.items(): k /= np.maximum(tot, 1e-6); M += k[:, None, None] * L[b]
    I = np.array(inv); P4 = np.c_[X, np.ones(n)] @ I.T; Y = np.einsum("nij,nj->ni", np.linalg.inv(M), P4)[:, :3]; W4 = np.array(W_); o.data.vertices.foreach_set("co", (Y @ W4[:3, :3].T + W4[:3, 3]).astype(np.float32).ravel()); o.data.update()
    for b, k in w.items(): g = o.vertex_groups.new(name=b); [g.add([int(i)], float(k[i]), "REPLACE") for i in np.nonzero(k > .001)[0]]
    g = o.vertex_groups.new(name="pin"); [g.add([i], float(goal[i]), "REPLACE") for i in range(n)]; m = o.modifiers.new("arm", "ARMATURE"); m.object = r; bpy.context.view_layer.update(); e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); q = np.empty(n * 3, np.float32); e.data.vertices.foreach_get("co", q); print("COAT bound, off by", np.abs(q.reshape(-1, 3) - X).max().round(4), "m; held", (goal > .05).mean().round(2), flush=True)
def cloth_sim(r, name, o, pose, states, settle, hooded, stiff=1., slow=1, rub=5, arm=.10, rad=.16):
    """pose(k): k -1..0 = arms sink to rest, 0..1 = the movement. → [states, vertex, xyz] in the space of the figure"""
    skin(r, o, hooded, arm, rad); sc = bpy.context.scene; sc.frame_start = 1; T0 = 24; T1 = T0 + settle; T2 = T1 + slow * (states - 1); sc.frame_end = T2
    for f in range(1, T2 + 1, 2):
        k = -1 + min(1., (f - 1) / T0) if f <= T1 else (f - T1) / (T2 - T1); pose_reset(r, PRE); pose(ease(k, -1, 0) - 1 if k < 0 else k); pose_key(r, f, PRE)
    for q in bpy.data.objects:
        if q != o and q.type == "MESH" and (q.name == name or q.name.startswith(name + "_")): m = q.modifiers.new("col", "COLLISION"); q.collision.thickness_outer = .008; q.collision.thickness_inner = .1; q.collision.cloth_friction = rub
    sc.frame_set(1)
    m = o.modifiers.new("cloth", "CLOTH"); s = m.settings; s.quality = 9; s.mass = .28; s.air_damping = 1.2; s.tension_stiffness = 22 * stiff; s.compression_stiffness = 14 * stiff; s.shear_stiffness = 7 * stiff; s.bending_stiffness = .55 * stiff; s.tension_damping = 6; s.compression_damping = 6; c = m.collision_settings; c.use_collision = True; c.distance_min = .007; c.collision_quality = 4
    s.vertex_group_mass = "pin"; s.pin_stiffness = 1.
    m.point_cache.frame_start = 1; m.point_cache.frame_end = T2; out = []; t0 = time.time(); inv = np.array(r.matrix_world.inverted())
    for f in range(1, T2 + 1):
        sc.frame_set(f)
        if f >= T1 and (f - T1) % slow == 0: e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); a = np.empty(len(e.data.vertices) * 3, np.float32); e.data.vertices.foreach_get("co", a); a = a.reshape(-1, 3); out.append((a @ inv[:3, :3].T + inv[:3, 3]).astype(np.float32))
        if f % 20 == 0: print("SIM", f, f"{time.time() - t0:.0f}s", flush=True)
    return np.stack(out)
def save(name, o, v):
    f = np.array([tuple(p.vertices) if len(p.vertices) == 4 else (*p.vertices, p.vertices[-1]) for p in o.data.polygons], np.int32); p = os.path.join(ROOT, "blender/assets", f"coat8_{name}.npz"); np.savez_compressed(p, v=v.astype(np.float16) if False else np.round(v, 4), f=f); d = np.linalg.norm(v[-1] - v[0], axis=1); print("SAVED", p, v.shape, f"{os.path.getsize(p) / 1e6:.1f} MB; box", v[0].min(0).round(2), v[0].max(0).round(2), "moved", d.max().round(2), "| middle of the hem rides up", np.median((v[-1] - v[0])[(v[0][:, 2] < v[0][:, 2].min() + .25) & (abs(v[0][:, 0]) < .12)][:, 2]).round(3), "m", flush=True)

if __name__ == "__main__":
    who = sys.argv[sys.argv.index("--") + 1]; reset()
    if who in ("herm", "hers"):   # for the mirror: arms stay down a little away from the body, fine cloth, hood close to the hair
        PRE = ("upperarm01", "lowerarm01"); r = stand("w", (0, 0, 0), 0, DOWN, DOWN, **{**ME, "hair": None}); narrow(r); b = bpy.data.objects["w"]; OUTA = (V((.62, .0, -1)), V((.56, -.08, -1))); ARM = ("lowerarm", "wrist", "finger", "metacarpal")
        P.keep_only([b], r, [g.name for g in b.vertex_groups if g.name in r.data.bones and not g.name.startswith(ARM)])   # no hands while it falls: they caught the skirt and pulled it up
        def pose(k):
            for q, t in (("L", 1), ("R", -1)): A, B = her_arm(max(0., k) if q == "R" else 0., HANG); k_ = max(0., -k); A, B = A.lerp(OUTA[0], k_), B.lerp(OUTA[1], k_); P.point(r, f"upperarm01.{q}", (t * A.x, A.y, A.z)); P.point(r, f"lowerarm01.{q}", (t * B.x, B.y, B.z))
        pose(-1); o = sew(r, .36, .92, True, 0., .0078, snug=True); v = cloth_sim(r, "w", o, pose, 2 if who == "herm" else 31, 60, True, 1.1, slow=2, rub=1, arm=.20, rad=.105); v = v[-1:] if who == "herm" else v   # hers: 0 = arms down … 30 = right arm raised
        ed = {}   # clean open edges in every state
        for e in o.data.edges: ed[tuple(e.vertices)] = 0
        for f in o.data.polygons:
            for a in f.edge_keys: ed[a if a in ed else a[::-1]] += 1
        B2 = np.array([a for a, c in ed.items() if c == 1]); cn = np.bincount(B2.ravel(), minlength=v.shape[1])[None, :, None]
        for _ in range(8 if who == "hers" else 0): m = np.zeros_like(v); np.add.at(m, (slice(None), B2[:, 0]), v[:, B2[:, 1]]); np.add.at(m, (slice(None), B2[:, 1]), v[:, B2[:, 0]]); v = np.where(cn > 0, (2 * v + m) / (2 + cn), v)
        save(who, o, v.astype(np.float32))
    elif who == "her":
        PRE = ("upperarm01", "lowerarm01"); r = stand("w", (0, 0, 0), 0, DOWN, DOWN, **{**ME, "hair": None}); narrow(r); OUTA = (V((1.0, .02, -.42)), V((1.0, -.12, -.46)))   # far out: closer to the body the sleeves grew together with the hem and pulled it up
        def pose(k):
            for q, t in (("L", 1), ("R", -1)):
                A, B = her_arm(1 - max(0, k) if q == "R" else 0.)   # simulated backwards (raised first, then down): the other way round the hand is inside the skirt and pulls it up
                if k < 0: A, B = A.lerp(OUTA[0], -k), B.lerp(OUTA[1], -k)
                P.point(r, f"upperarm01.{q}", (t * A.x, A.y, A.z)); P.point(r, f"lowerarm01.{q}", (t * B.x, B.y, B.z))
        pose(-1); o = sew(r, .36, 1.06, True, 0.); save("her", o, cloth_sim(r, "w", o, pose, 31, 46, True, slow=2, rub=1)[::-1])
    else:
        PRE = THB; b, r = tall_body("tall"); OUTA = (V((.55, -.04, -.85)), V((.45, -.10, -.90)))
        def pose(k):
            thing_pose(r, max(0, k), -ease(k, 0, 1) if who == "tallb" else ease(k, .25, 1.))
            if k < 0:
                for q, t in (("L", 1), ("R", -1)): A, B = V((.14, -.06, -1)).lerp(OUTA[0], -k), V((.03, -.10, -1)).lerp(OUTA[1], -k); P.point(r, f"upperarm01.{q}", (t * A.x, A.y, A.z)); P.point(r, f"lowerarm01.{q}", (t * B.x, B.y, B.z))
        pose(-1); o = sew(r, .05, 1.10, False, .55, .0115, .93); save(who, o, cloth_sim(r, "tall", o, pose, 41, 50, False, .8))
