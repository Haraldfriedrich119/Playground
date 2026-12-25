"""floor-8: the 42 shots of the film, cut to the voice. blender -b -P blender/floor8_shots.py -- <shot> <out dir> <pct> <samples> [frames]
Sets live in floor_8.py, lengths and word times in cues8.json (public/floor-8/cues.json, written by scripts/floor8_timing.py). Cloud only."""
import json, math, os, random, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh, numpy as np
from mathutils import Euler, Matrix, Vector, noise
import people as P, hallway_light as HL, floor_8 as F
from floor_8 import *

FPS = HL.FPS; V = Vector; CU = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cues8.json")))
def N(s): return round(CU[s]["dur"] * FPS) + 4
def w(s, word, i=0): return [t for k, t in CU[s]["words"].items() if k.split("@")[0] == word][i]
HL.HANDS["press"] = (((2, 6, 4), (62, 78, 40), (66, 80, 42), (66, 76, 40)), ((.70, .30, .60), (.90, .0, .42), (.95, -.20, .24)), 0)

# ---------- helpers ----------
def world(col=(0, 0, 0), s=1.): b = bpy.context.scene.world.node_tree.nodes["Background"]; b.inputs[0].default_value = (*col, 1); b.inputs[1].default_value = s
def fr(n, step=1): return range(-1, n + 1, step)
def linear(o):
    a = o.animation_data and o.animation_data.action
    if a:
        for c in HL.fcurves(a):
            for q in c.keyframe_points: q.interpolation = "LINEAR"
def show(objs, t0, t1=1e9):
    """Visible only from t0 to t1."""
    for o in objs:
        for q in [o, *o.children_recursive]:
            for f, h in ((-1, t0 > 0), (max(0, round(t0 * FPS)), False), (min(99999, round(t1 * FPS)), True)): q.hide_render = h; q.keyframe_insert("hide_render", frame=f)
            for c in HL.fcurves(q.animation_data.action):
                for k in c.keyframe_points: k.interpolation = "CONSTANT"
def val(sock, seq):
    """seq = [(seconds, value)], straight lines between."""
    for t, x in seq: sock.default_value = x; sock.keyframe_insert("default_value", frame=t * FPS)
    for c in HL.fcurves(sock.id_data.animation_data.action):
        for k in c.keyframe_points: k.interpolation = "LINEAR"
def nums(E, seq):
    """Floor display: seq = [(seconds, "8"), ...]."""
    for q in list(E["num"].children_recursive) + [E["num"]]: bpy.data.objects.remove(q)
    for i, (t, s) in enumerate(seq): g = digits(s, .088, (.045, -.0185, OH + .115)); show([g], t, seq[i + 1][0] if i + 1 < len(seq) else 1e3)
def lcd(seq):
    """Load display: seq = [(seconds, "59 kg", "130 lb"), ...]."""
    a, b = bpy.data.objects["lcd_a"], bpy.data.objects["lcd_b"]
    for i, (t, kg, lb) in enumerate(seq):
        o = []
        for s, x in ((a, lb), (b, kg)): q = s.copy(); q.data = s.data.copy(); q.data.body = x; link(q); o.append(q)
        show(o, t, seq[i + 1][0] if i + 1 < len(seq) else 1e3)
    a.hide_render = b.hide_render = True
def lamp(E, n, fn, step=1):
    """Light of the car: fn(t) = factor."""
    e = E["tube"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]; e0 = e.default_value; L0 = [l.data.energy for l in E["lights"]]
    for f in fr(n, step):
        k = max(.002, fn(f / FPS)); e.default_value = e0 * k; e.keyframe_insert("default_value", frame=f)
        for l, q in zip(E["lights"], L0): l.data.energy = q * k; l.data.keyframe_insert("energy", frame=f)
def dips(*ts, d=.09, low=.12):
    """Light goes down for a moment (never more than two or three times a second)."""
    return lambda t: 1 - (1 - low) * max([max(0, 1 - abs(t - x) / d) for x in ts] or [0])
def jolt(t, t0, a, k=7., w_=26.): return 0. if t < t0 else a * math.exp(-(t - t0) * k) * math.cos((t - t0) * w_)
def buttons_dead(t=None):
    b = bpy.data.materials["b_txt7"].node_tree.nodes["Principled BSDF"]; e, c = b.inputs["Emission Strength"], b.inputs["Base Color"]
    if t is None: e.default_value = 0.; c.default_value = (.045, .030, .022, 1)
    else: val(e, [(0, 6.), (t, 6.), (t + .08, 0.)]); val(c, [(0, (1, .3, .06, 1)), (t, (1, .3, .06, 1)), (t + .08, (.045, .030, .022, 1))])
def yellow(name="slv", m=None, fat=.017):
    """Our sleeve is the raincoat."""
    m = m or bpy.data.materials.get("ycoat") or raincoat()
    for o in list(bpy.data.objects):
        if o.name.startswith("slv") and not o.get("done"):
            o.data.materials.clear(); o.data.materials.append(m); o["done"] = 1; o.name = "own_" + o.name
            if "off" in o.modifiers: o.modifiers["off"].strength = fat; o.modifiers["folds"].strength = .020
            if o.type == "MESH": 
                [setattr(p, "material_index", 0) for p in o.data.polygons]; z = o.modifiers.new("fine", "SUBSURF"); z.levels = 0; z.render_levels = 1; tx = bpy.data.textures.new("crease", "CLOUDS"); tx.noise_type = "HARD_NOISE"; tx.noise_scale = .050; tx.noise_depth = 3; z = o.modifiers.new("crease", "DISPLACE"); z.texture = tx; z.texture_coords = "LOCAL"; z.strength = -.020; z.mid_level = .35
            elif o.type == "CURVE":
                for p in o.data.splines[0].points: p.radius += fat - .006
                o.data.resolution_u = 24; o.data.bevel_resolution = 12; bpy.context.view_layer.update(); me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); q = link(bpy.data.objects.new("own_slv_mesh", me)); q["done"] = 1; q.parent = o.parent; q.matrix_parent_inverse = o.matrix_parent_inverse.copy(); q.matrix_basis = o.matrix_basis.copy(); me.materials.clear(); me.materials.append(m); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); bpy.data.objects.remove(o)
                z = q.modifiers.new("fine", "SUBSURF"); z.levels = 0; z.render_levels = 1; tx = bpy.data.textures.new("crease2", "CLOUDS"); tx.noise_type = "HARD_NOISE"; tx.noise_scale = .075; tx.noise_depth = 3; z = q.modifiers.new("crease", "DISPLACE"); z.texture = tx; z.texture_coords = "LOCAL"; z.strength = -.024; z.mid_level = .35
def my_arm(name, reach, palm, pose, hand=None, upper=1.6): r, c, ax = arm(name, reach, palm, pose, hand, upper); yellow(); return r, c, ax
def move(o, n, fn):
    """fn(t) → (location, rotation or None)"""
    for f in fr(n):
        p, q = fn(f / FPS); o.location = p; o.keyframe_insert("location", frame=f)
        if q is not None: o.rotation_mode = "XYZ"; o.rotation_euler = q; o.keyframe_insert("rotation_euler", frame=f)
def pose_key(r, f, pre):
    for b in r.pose.bones:
        if b.name.startswith(pre): b.keyframe_insert("rotation_quaternion" if b.rotation_mode == "QUATERNION" else "rotation_euler", frame=f)
def pose_reset(r, pre):
    for b in r.pose.bones:
        if b.name.startswith(pre): b.matrix_basis.identity()
    bpy.context.view_layer.update()
def animate(r, n, pose, pre, coat=None, make=None, step=3):
    """pose(t) poses the rig; the coat is lofted again around every pose and blended."""
    if coat: coat.shape_key_add(name="Basis")
    for f in range(0, n + step, step):
        pose_reset(r, pre); pose(f / FPS); bpy.context.view_layer.update(); pose_key(r, f, pre)
        if coat:
            q = make(); c = np.empty(len(q.data.vertices) * 3, np.float32); q.data.vertices.foreach_get("co", c); k = coat.shape_key_add(name=f"k{f}"); k.data.foreach_set("co", c); bpy.data.objects.remove(q)
            for g, x in ((f - step, 0.), (f, 1.), (f + step, 0.)): k.value = x; k.keyframe_insert("value", frame=g)
    if coat:
        for c in HL.fcurves(coat.data.shape_keys.animation_data.action):
            for k in c.keyframe_points: k.interpolation = "LINEAR"
def to_coll(objs, name):
    c = bpy.data.collections.new(name)
    for o in objs:
        for u in list(o.users_collection): u.objects.unlink(o)
        c.objects.link(o)
    return c
def new_since(before): return [o for o in bpy.data.objects if o not in before]
def ball_keys(M):
    """Two keys on a ring, around the origin."""
    a, b = her_key(M, 1.), her_key(M, .9); a.rotation_euler = (0, .35, 0); b.rotation_euler = (.5, -.45, 1.2); m = bpy.data.materials["keysteel"]; bpy.ops.mesh.primitive_torus_add(major_radius=.015, minor_radius=.0012, major_segments=48, minor_segments=10, location=(0, 0, .018), rotation=(math.pi / 2, .3, 0)); q = bpy.context.object; q.data.materials.append(m); return group("bunch", [a, b, q])
HEAVY = ("118 kg", "260 lb")   # from the dip until it gets off at Frank's floor (load3)
def closed_car(floor="8", light=1., load=("59 kg", "130 lb"), n=0, opened=0., note=True, dead=True, **k):
    M = M8(); E = elevator(M, floor, load, opened, n, note, light, **k); dead and buttons_dead(); box("top", (2 * W + .5, .30, .60), (0, .10, H + .315), M["gap"], 0)
    for o in bpy.data.objects:
        if o.type == "FONT" and o.parent and o.parent.name.startswith("note"): o.visible_shadow = False
    return M, E

# ---------- HOOK, NOTE ----------
def hook():
    n = N("hook"); t8 = w("hook", "stopped") + .12; M, E = closed_car("7", dead=False, n=n); nums(E, [(0, "7"), (t8, "8")]); me_reflected(); film(n, exposure=.35); world(); lamp(E, n, dips(t8 + .10, t8 + .62, d=.12, low=.25))
    shoot(n, lambda t: V((0, -1.50 + .22 * ease(t, .2, t8 + .3), 1.55 + jolt(t, t8, .030))), lambda t: V((.02, 0, 1.70 + .34 * ease(t, .3, t8) + jolt(t, t8, .05))), lens=lambda t: 20 + 13 * ease(t, .2, t8 + .4), seed=3, fstop=8)
def dead():
    """The finger on the button. Nothing happens."""
    n = N("dead"); tb = w("dead", "buttons"); M, E = closed_car("8", dead=False, n=n); buttons_dead(tb + .5); film(n, exposure=.45); world(); at = V((.618 + .040, -.0245, 1.24 - .10 + .066)); r, c, ax = my_arm("my", (-.06, .92, .10), (-.35, .1, -1), "press", (.0, 1., .02)); X = r.matrix_world; tip = X @ r.pose.bones["finger2-3.R"].tail; r0 = r.location + at - tip
    hits = [tb + .10, tb + .52, tb + .82]; move(r, n, lambda t: (r0 + V((.10, -.34, -.22)) * (1 - ease(t, tb - .45, tb - .02)) + V((0, -.028, .004)) * (1 - max([max(0., 1 - abs(t - h) / .13) for h in hits])) * ease(t, tb - .1, tb) + V((.12, -.40, -.30)) * ease(t, tb + 1.0, tb + 1.4), None))
    shoot(n, lambda t: mix((.05, -1.10, 1.52), (.40, -.60, 1.44), ease(t, .1, tb)), lambda t: mix((.1, 0, 1.45), (.630, 0, 1.24), ease(t, 0, tb)), lens=26, seed=31, fstop=4.5, focus=lambda t: 1.1 - .45 * ease(t, .1, tb))
def lcd_shot(name, seq, light=.75, flick=(), push=.10, ex=.45, shake=None):
    n = N(name); M, E = closed_car("8" if name == "load" else "88", light, n=n); nums(E, [(0, {"load": "8", "load2": "88", "load3": "72"}[name])]); lcd(seq); film(n, exposure=ex); world(); flick and lamp(E, n, dips(*flick, d=.10, low=.3)); D = CU[name]["dur"]
    shoot(n, lambda t: mix((.40, -.62, 1.55), (.555, -.62 + 3.0 * push, 1.505), ease(t, 0, D)) + V((0, 0, shake(t) if shake else 0)), lambda t: (.618, 0, 1.478), lens=33, seed=33, fstop=4, focus=lambda t: .62 - 2.8 * push * ease(t, 0, D))
def load(): lcd_shot("load", [(0, "59 kg", "130 lb")], push=.10)
def note1():
    n = N("note1"); M, E = closed_car("8", n=n); me_reflected(); film(n, exposure=.45); world(); t = w("note1", "note"); shoot(n, lambda s: mix((.12, -1.25, 1.55), (-.44, -.62, 1.55), ease(s, .1, t + 1.0)), lambda s: mix((.30, 0, 1.45), (-.622, 0, 1.525), ease(s, 0, t + .1)), lens=lambda s: 24 + 5 * ease(s, .2, t + 1), seed=35, fstop=5, focus=lambda s: 1.35 - .70 * ease(s, .1, t + .8))
def rules():
    n = N("rules"); M, E = closed_car("8", n=n); film(n, exposure=.45); world(); a, b, c = w("rules", "1"), w("rules", "2"), w("rules", "3"); Z = lambda t: 1.605 - .032 * ease(t, a - .4, a + .1) - .030 * ease(t, b - .3, b + .2) - .040 * ease(t, c - .3, c + .3)
    shoot(n, lambda t: (-.600 + .016 * ease(t, a, c + 2), -.362 + .030 * ease(t, 0, c), Z(t) - .006), lambda t: (-.621, 0, Z(t) - .010), lens=33, amp=.5, seed=37, fstop=5.6, focus=lambda t: .357 - .030 * ease(t, 0, c))
def rule4(name="rule4", flick=()):
    n = N(name); M, E = closed_car("8" if name == "rule4" else "96", n=n, light=1. if name == "rule4" else .8); film(n, exposure=.45); world(); D = CU[name]["dur"]; flick and lamp(E, n, lambda t: dips(*flick, d=.16, low=.1)(t))
    if name == "rule4": shoot(n, lambda t: (-.582, -.385 + .040 * ease(t, .2, 3), 1.50 - .055 * ease(t, 0, 1.6)), lambda t: (-.607, 0, 1.485 - .055 * ease(t, 0, 1.4)), lens=33, amp=.5, seed=39, fstop=5.6, focus=lambda t: .380 - .040 * ease(t, .2, 3))
    else: shoot(n, lambda t: mix((-.50, -.36, 1.40), (-.580, -.312, 1.430), ease(t, 0, D)), lambda t: (-.604, 0, 1.436), lens=36, amp=.6, seed=41, fstop=4, focus=lambda t: .375 - .065 * ease(t, 0, D))
def end1(): rule4("end1", (w("end1", "somebody") - .15,))

# ---------- WATER ----------
def sheet8(n, touch=None, y=.205):
    """The standing water: breathes, and rings run out from a finger."""
    k = 150; x0, z1 = OW + .02, OH + .02; v = [(-x0 + 2 * x0 * i / k, z1 * j / k, 0) for j in range(k + 1) for i in range(k + 1)]; f = [(j * (k + 1) + i, j * (k + 1) + i + 1, (j + 1) * (k + 1) + i + 1, (j + 1) * (k + 1) + i) for j in range(k) for i in range(k)]
    o0 = water_sheet(); m = o0.data.materials[0]; bpy.data.objects.remove(o0); me = bpy.data.meshes.new("sheet"); me.from_pydata(v, [], f); me.polygons.foreach_set("use_smooth", [True] * len(f)); me.materials.append(m); o = link(bpy.data.objects.new("sheet", me)); o.location.y = y; o.rotation_euler.x = math.pi / 2
    for sc_, st, sp in ((.42, .030, .30), (.13, .007, .16)): tx = bpy.data.textures.new("swell", "CLOUDS"); tx.noise_scale = sc_; tx.noise_depth = 1; e = link(bpy.data.objects.new("swell", None)); d = o.modifiers.new("d", "DISPLACE"); d.texture = tx; d.texture_coords = "OBJECT"; d.texture_coords_object = e; d.strength = st; d.mid_level = .5; d.direction = "Z"; move(e, n, lambda t, sp=sp: (V((.1 * t, sp * t, sp * t)), None))
    if touch:
        for t0, h in ((touch[0], .016), (touch[0] + .5, .007)): q = o.modifiers.new("wave", "WAVE"); q.use_normal = False; q.start_position_x, q.start_position_y = touch[1], touch[2]; q.time_offset = t0 * FPS; q.height = h; q.width = .085; q.narrowness = 26; q.speed = .021 * 24 / FPS; q.damping_time = 26; q.falloff_radius = 1.0
    return o
def shoe():
    """One of somebody's shoes."""
    before = set(bpy.data.objects); stand("sh", (0, 0, 0), 0, **{**FOLK[0], "hair": None}); bpy.context.view_layer.update(); s = next(o for o in new_since(before) if o.name.startswith("sh_shoes")); dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(s.evaluated_get(dg), depsgraph=dg); me.transform(s.matrix_world); wipe(new_since(before)); import bmesh; bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.x < 0 or v.co.z > .085], context="VERTS"); c = sum((v.co for v in bm.verts), V()) / len(bm.verts); [setattr(v, "co", v.co - c) for v in bm.verts]; bm.to_mesh(me); return link(bpy.data.objects.new("shoe", me))
def float_(o, n, p0, vel, r0, spin):
    move(o, n, lambda t: (V(p0) + V(vel) * t + V((.03 * math.sin(t * 1.1 + p0[0] * 9), 0, .035 * math.sin(t * .9 + p0[1] * 5))), Euler([a + b * t + .08 * math.sin(t * .8 + i) for i, (a, b) in enumerate(zip(r0, spin))])))
def water_set(name, opened=1., touch=None, light=.55, umb=((.20, 2.35, 1.50), (-.03, 0, .01)), sh=None, ex=.55, **k):
    n = N(name); M, E = closed_car("8", light, n=n, opened=opened); H = corridor(M, 13., power=1., warm=(1., .66, .36)); bpy.data.objects["h_ceil"].visible_shadow = False; sheet8(n, touch); murk(13., .055, (.24, .74, .80), .055)
    for i, y in enumerate((1.6, 4.0, 6.6, 9.4)): caustic((.1 * (-1) ** i, y, 4.4), (.1, y + .2, 0), 1250, 1.05, i * 7.3, n=n, scale=22.)
    if umb: float_(umbrella(s=.86), n, *umb, (math.radians(-16), math.radians(38), .2), (.05, -.09, .22)); q = area("u_back", (.3, 4.2, 2.2), .5, 28, (.6, 1., 1.), (.2, 2.5, 1.5)); q.visible_camera = q.visible_transmission = q.visible_glossy = False
    for nm, p, vel, r, sp, s in (("painted_wooden_chair_01", (-.42, 3.5, 1.35), (.02, -.02, .02), (2.2, .5, .7), (.06, .05, .10), 1.), ("vintage_suitcase", (-.40, 1.70, .58), (.012, -.01, .01), (.5, .55, .6), (.03, -.04, .05), .85)): float_(model(nm, scale=s), n, p, vel, r, sp)
    if sh: float_(shoe(), n, *sh, (.4, .5, .8), (.35, .2, .5))
    sp = specks(900, (-.95, .95), (.4, 7), (.05, 2.4), seed=4); move(sp, n, lambda t: (V((.03 * math.sin(t * .5), -.05 * t, .012 * t)), None)); film(n, exposure=ex); world(); return n, M, E, H
SWIM = ("upperarm", "lowerarm", "upperleg", "lowerleg", "foot", "neck", "head", "spine", "wrist")
def swimmer8(loc):
    r = swimmer(loc); b = bpy.data.materials["itskin"].node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.012, .014, .014, 1); b.inputs["Roughness"].default_value = .85; b.inputs["Specular IOR Level"].default_value = .12; long_hair(r, "it", .62, 380, back=.35, col=(.004, .005, .005)); return r
def swim(r, n, path, rate=1.0, grab=None):
    """path(t) → (location, heading). Arms pull through the water, the body winds."""
    def pose(t):
        a = 6.283 * rate * t
        for q, s in (("L", 0.), ("R", math.pi)):
            x = 1 if q == "L" else -1; k = a + s; up = .5 + .5 * math.cos(k); g = grab(t) if grab else 0.; A = V((x * (.26 + .30 * (1 - up)), -.10 - .55 * max(0, math.sin(k)), -1 + 2.0 * up)); B = V((x * (.05 + .15 * (1 - up)), -.35, -.6 + 1.6 * up)); A = A.lerp(V((x * .22, -.10, 1.)), g); B = B.lerp(V((x * .02, -.12, 1.)), g); P.point(r, f"upperarm01.{q}", A); P.point(r, f"lowerarm01.{q}", B); l = .28 * math.sin(2 * a + s); P.point(r, f"upperleg01.{q}", (x * .06, l, -1)); P.point(r, f"lowerleg01.{q}", (x * .03, l + .22, -1)); P.point(r, f"foot.{q}", (0, .25, -1))
        P.bend(r, "spine03", (0, 0, 1), 10 * math.sin(a)); P.bend(r, "neck01", (1, 0, 0), -38)
    animate(r, n, pose, SWIM, step=2)
    for f in fr(n): p, h = path(f / FPS); t = f / FPS; key(r, f, location=V(p), rotation_euler=Euler((math.radians(82), math.radians(9 * math.sin(6.283 * rate * t)), math.radians(h))))
def bell(t, a, b): return ease(t, a, b)
def open1():
    t0 = w("open1", "doors"); n, M, E, H = water_set("open1", lambda t: ease(t, t0 - .15, t0 + 1.5), umb=((.24, 2.75, 1.45), (-.02, 0, .01))); me_reflected(); shoot(n, lambda t: (0, -1.52 + .42 * ease(t, t0 + 1.0, CU["open1"]["dur"]), 1.54), lambda t: V((0, 1, 1.52)).lerp(V((0, 3, 1.62)), ease(t, w("open1", "right") - .3, w("open1", "right") + .8)), lens=20, seed=5, fstop=7, focus=lambda t: 1.6 + 2.2 * ease(t, t0, t0 + 1.4))
def water2():
    tt = w("water2", "touch") + .10; at = V((.10, .197, 1.40)); n, M, E, H = water_set("water2", touch=(tt, at.x, at.z), umb=((.34, 3.1, 1.60), (-.02, 0, .01))); r, c, ax = my_arm("my", (-.14, .92, .16), (-.35, -.1, -1), "reach", (-.08, 1., .14)); tip = r.matrix_world @ r.pose.bones["finger3-3.R"].tail; r0 = r.location + at - tip
    move(r, n, lambda t: (r0 + V((.16, -.44, -.36)) * (1 - ease(t, tt - 1.0, tt - .05)) + V((0, .045, .0)) * ease(t, tt, tt + .5) + V((.02, -.10, .02)) * ease(t, tt + 1.1, tt + 1.4), None)); shoot(n, lambda t: mix((0, -1.05, 1.54), (-.06, -.52, 1.53), ease(t, 0, tt)), lambda t: mix((0, 2, 1.45), (.07, .3, 1.40), ease(t, tt - 1.1, tt - .1)), lens=23, seed=43, fstop=4, focus=lambda t: 1.9 - 1.15 * ease(t, tt - 1.0, tt - .1))
def water3():
    u = w("water3", "umbrella"); n, M, E, H = water_set("water3", umb=((.62, 1.05, 1.38), (-.34, .02, .03)), sh=((.52, .72, 1.18), (-.20, .0, .03))); shoot(n, lambda t: (-.02, -.72, 1.52), lambda t: mix((.12, 1.2, 1.45), (-.02, .9, 1.32), ease(t, .3, 2.2)), lens=23, seed=45, fstop=5, focus=lambda t: 1.65)
def water4():
    s0, s1 = w("water4", "something"), w("water4", "sees"); n, M, E, H = water_set("water4", umb=None); [hg.keyframe_delete if False else setattr(hg, "rotation_euler", Euler((0, 0, math.radians(92)))) for sx, y, rt, hg in H["doors"] if sx > 0 and abs(y - 7.1) < .1]; r = swimmer8((2.6, 8.7, 1.5))
    def path(t):
        a = ease(t, s0 - .5, s1 + .5); b = ease(t, s1 - .2, s1 + 1.7); q = V((3.1, 9.2, 1.45)).lerp(V((.35, 6.75, 1.45)), a); return V((q.x - .30 * b, q.y - 1.0 * b, 1.45 + .08 * math.sin(t * 1.4))), -48 * (1 - ease(t, s1 - .7, s1 + .5))
    swim(r, n, path, .75); shoot(n, lambda t: (0, -1.02 + .18 * ease(t, 0, 3), 1.53), lambda t: mix((0, 4, 1.45), (.05, 7, 1.50), ease(t, 0, s0)), lens=lambda t: 22 + 14 * ease(t, s0 - .3, s0 + 1.2) + 5 * ease(t, s1, s1 + .5), seed=47, fstop=7, focus=lambda t: 6.0)
def water5():
    c1, c2 = w("water5", "close"), w("water5", "close", 1); D = CU["water5"]["dur"]; hit = c2 + .55; n, M, E, H = water_set("water5", lambda t: 1 - ease(t, c1 - .1, hit - .02), umb=None); r = swimmer8((0, 5.6, 1.45)); go = lambda t: min(1., max(0., t / hit)) ** 2.3
    swim(r, n, lambda t: (V((.04 * math.sin(t * 5), 6.0 - 2.15 * go(t), 1.46 + .02 * math.sin(t * 7))), 0), 1.7, lambda t: ease(t, hit - .45, hit - .15)); lamp(E, n, dips(hit + .10, hit + .62, d=.12, low=.2))
    shoot(n, lambda t: V((0, -.98 - .26 * ease(t, hit - .5, hit + .15) + jolt(t, hit, .035), 1.53 + jolt(t, hit, .02))), lambda t: V((0, 3, 1.48 + jolt(t, hit, .10))), lens=26, seed=49, fstop=6, focus=lambda t: 5.0 - 2.9 * go(t), amp=1.4); show([o for o in bpy.data.objects if o == r or o.parent == r or o.name.startswith("it")], -1, hit)

# ---------- the floors in between ----------
def snow():
    n = N("snow"); M, E = closed_car("12", .5, n=n, opened=lambda t: .55 + .45 * ease(t, 0, .8)); corridor(M, 12., power=.55, warm=(1., .62, .32)); wh = plain("snow", (.50, .55, .63), .75); b = wh.node_tree.nodes["Principled BSDF"]; b.inputs["Subsurface Weight"].default_value = .25; b.inputs["Subsurface Radius"].default_value = (.02, .03, .05); k, L = 420, 7.; nx = 180; v = []; st = [(.13 * (-1) ** i + .10 * math.sin(i * .8), .62 + .60 * i) for i in range(17)]
    for j in range(k + 1):
        for i in range(nx + 1):
            x, y = -.98 + 1.96 * i / nx, .27 + 11.6 * (j / k) ** 1.6; e = abs(x) / .98; z = .13 + .20 * e ** 3 + .16 * noise.noise((x * 1.5, y * .8, 2)) + .045 * noise.noise((x * 5, y * 4, 5)) + .010 * noise.noise((x * 17, y * 15, 9))
            for sx, sy in st:   # somebody walked away from here
                if abs(y - sy) < .4: d = math.hypot((x - sx) / .060, (y - sy) / .155); z -= .085 * (1 - ease(d, .75, 1.15)) - .022 * math.exp(-((d - 1.35) / .22) ** 2)
            v.append((x, y, max(.012, z)))
    me = bpy.data.meshes.new("drift"); me.from_pydata(v, [], [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(k) for i in range(nx)]); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.materials.append(wh); link(bpy.data.objects.new("drift", me))
    for sx in (-1, 1):
        for y in (1.15, 2.75, 4.35, 5.95): bpy.ops.mesh.primitive_uv_sphere_add(radius=.055, segments=24, ring_count=12, location=(sx * .885, y, 1.815)); q = bpy.context.object; q.scale = (1, 1, .45); q.data.materials.append(wh)
        box("ledge", (.05, 11, .03), (sx * .965, 5.9, 1.00), wh, .012)
    fl = plain("flake", (.95, .97, 1.), .6, 0, .35)
    for i, (cnt, v0, r_) in enumerate(((5200, 1.05, (.004, .011)), (3600, .75, (.003, .008)), (700, 1.35, (.003, .007)))): s = specks(cnt, (-1.2, 1.2), ((.3, 9), (.3, 11), (.25, 2.2))[i], (.1, 5.5), r_, 20 + i, fl); move(s, n, lambda t, v0=v0, i=i: (V((.10 * math.sin(t * 1.3 + i), 0, -v0 * t)), None))
    for y in (1.6, 4.6, 7.6): a = area("cold", (0, y, 2.46), .5, 7, (.62, .78, 1.), (.5, y + 1.2, 0)); a.visible_camera = False
    m = murk(12., .035, (.75, .85, 1.), .0); film(n, exposure=.55); world(); shoot(n, lambda t: (0, -1.28 + .72 * ease(t, .2, 2.9), 1.54), lambda t: (0, 4, 1.36 - .55 * ease(t, .9, 2.8)), lens=21, seed=51, fstop=5.6, focus=lambda t: 3.6)
def upside():
    n = N("upside"); M, E = closed_car("26", .45, n=n, opened=lambda t: .4 + .6 * ease(t, 0, .9)); before = set(bpy.data.objects); corridor(M, 11., power=.9, warm=(1., .58, .26)); r = stand("hang", (.12, 3.5, 0), .12, **FOLK[0]); area("hanglight", (-.45, 2.35, 1.75), .5, 16, (1., .74, .48), (.12, 3.5, 1.3)).visible_camera = False; ts = w("upside", "standing")
    def pose(t): P.bend(r, "neck01", (0, 0, 1), 58 - 66 * ease(t, ts, ts + .5)); P.bend(r, "head", (1, 0, 0), 14 * ease(t, ts + .2, ts + .7))
    animate(r, n, pose, ("neck", "head"), step=2); [bpy.data.objects.remove(o) for o in new_since(before) if o.name.startswith("h_front")]; e = link(bpy.data.objects.new("flip", None))
    for o in new_since(before):
        if o.parent is None and o != e: o.parent = e
    e.rotation_euler = (0, math.pi, 0); e.location.z = 2.5
    for x in (-1, 1): box("fr", (.98 - OW - .09, .02, 2.5), (x * (.98 + OW + .09) / 2, .255, 1.25), M["paper"], 0)
    film(n, exposure=.6); world(); shoot(n, lambda t: (0, -1.25 + .35 * ease(t, .6, ts + 1), 1.50), lambda t: (.03, 4, 1.45 + .20 * ease(t, 1.2, ts)), roll=0, lens=lambda t: 20 + 13 * ease(t, ts - .8, ts + .6), seed=11, fstop=5.6, focus=lambda t: 4.3)

# ---------- SHAFT ----------
def shaft_set(n, opened=1., man=False, light=.40):
    M, E = closed_car("51", light, n=n, opened=opened, note=True); cols = [((.80, .92, 1.), 1.), ((1., .72, .40), 1.), ((.86, 1., .90), .9), ((1., .60, .28), .8), ((.70, .86, 1.), 1.2)]
    C = [cell(M, i, guy("f%d" % i, ((-.18, .10, .22, 0, -.1)[i], (.85, 1.0, .8, .9, .75)[i], .02), (0, math.pi, .5, -.6, 2.6)[i], FOLK[i]), *cols[i]) for i in range(5)]; R = random.Random(8)
    for a in range(-12, 13):
        for b in range(-16, 13):
            for c in range(0, 13):
                x, z, y = a * 4.3 + R.uniform(-1.1, 1.1) + (c % 2) * 2.1, b * 4.7 + R.uniform(-1.6, 1.6), 8 + c * 6.5 + R.uniform(-1.5, 1.5)
                if R.random() < .42 or (c < 2 and abs(x) < 2.3 and abs(z) < 3.4): continue
                o = copy_of(C[R.randrange(5)], (x, y, z), R.choice((0, 0, 0, .35, -.35, .8, -.8, math.pi)))
                if R.random() < .22 and c > 0:
                    v = R.choice((-1, 1)) * R.uniform(.5, 1.4)
                    for f in (-1, n + 1): o.location.z = z + v * f / FPS; o.keyframe_insert("location", frame=f)
                    linear(o)
    co = cell(M, 5, None, (1., .80, .55), 1.15); X0 = V((.45, 7.2, -.55)); copy_of(co, X0, -.06); r = stand("man", X0 + V((.02, .62, .02)), .10, **FOLK[4]); bpy.context.view_layer.update()
    for o in bpy.data.objects:
        if o.name.startswith("man"):
            for s in getattr(o, "material_slots", []):
                if s.material and not s.material.get("fogged"): fog(s.material); s.material["fogged"] = 1
    film(n, exposure=1.15); world((.010, .016, .024)); return M, E, r, X0
MANB = ("upperarm", "lowerarm", "upperleg", "lowerleg", "foot", "spine", "neck", "head")
def man_pose(r, wave=0., t=0., gait=None, fall=0., look=0.):
    s = math.sin(t * 7.5); A, B = V((.12, .02, -1)).lerp(V((.62, -.22, .42)), wave), V((.04, -.16, -1)).lerp(V((.12 + .34 * s, -.12, 1.)), wave); A, B = A.lerp(V((.9, -.2, .5)), fall), B.lerp(V((.5, -.3, .8)), fall); P.point(r, "upperarm01.L", (.12, .02 - .3 * fall, -1 + 1.4 * fall)); P.point(r, "lowerarm01.L", (.05, -.16, -1 + 1.5 * fall)); P.point(r, "upperarm01.R", (-A.x, A.y, A.z)); P.point(r, "lowerarm01.R", (-B.x, B.y, B.z))
    for q, p, x in (("L", 0., 1), ("R", math.pi, -1)):
        g = 0. if gait is None else math.sin(gait + p); k = 0. if gait is None else max(0., math.cos(gait + p)); P.point(r, f"upperleg01.{q}", (x * .04, -.42 * g - .1 * fall, -1)); P.point(r, f"lowerleg01.{q}", (x * .02, -.42 * g + .75 * k + .03, -1)); P.point(r, f"foot.{q}", (x * .12, -.95, -.30))
    look and P.bend(r, "neck01", (1, 0, 0), look)
def shaft1():
    n = N("shaft1"); f0, h0, e0 = w("shaft1", "floor"), w("shaft1", "just"), w("shaft1", "somebody"); D = CU["shaft1"]["dur"]; M, E, r, X0 = shaft_set(n, lambda t: ease(t, 0, 1.2)); pose = lambda t: man_pose(r, 0.); pose(0)
    shoot(n, lambda t: (0, -1.45 + 1.18 * ease(t, .5, f0 + .6), 1.56 - .04 * ease(t, .6, f0)), lambda t: mix(mix((0, 4, 1.3), (.05, .95, -3.2), ease(t, .5, f0 + .2)), (.1, 8, 1.9 + .9 * ease(t, h0 + 1.2, D)), ease(t, h0 - .35, h0 + 1.5)), lens=20, seed=6, fstop=11, focus=lambda t: 9.)
def shaft2():
    n = N("shaft2"); tw, ts, tl = w("shaft2", "waves"), w("shaft2", "steps"), w("shaft2", "light"); M, E, r, X0 = shaft_set(n); p0 = r.location.copy(); edge = ts + .62
    animate(r, n, lambda t: man_pose(r, ease(t, tw - .5, tw) * (1 - ease(t, ts - .5, ts - .1)), t, None if t < ts - .15 else 6.283 * .85 * (t - ts + .15), ease(t, edge, edge + .35)), MANB, step=2)
    for f in fr(n): t = f / FPS; fl = max(0., t - edge); key(r, f, location=p0 + V((0, -.98 * min(1., max(0., (t - ts + .15) / .85)), -4.9 * fl * fl)), rotation_euler=Euler((.55 * min(1.2, fl), 0, .10)))
    for m in ("cl5", "cn5"): e = bpy.data.materials[m].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]; x = e.default_value; val(e, [(0, x), (tl + .16, x), (tl + .20, x * .1), (tl + .30, x * .55), (tl + .36, 0.)])
    down = lambda t: ease(t, edge + .10, edge + .75) * (1 - ease(t, tl - .5, tl - .05)); shoot(n, lambda t: (0, -.42 + .10 * ease(t, 0, ts), 1.55), lambda t: V((.45, 7.2, .62)) + V((0, 0, -3.4)) * down(t), lens=lambda t: 30 + 12 * ease(t, .1, tw + 1.2) - 10 * ease(t, edge, edge + .5) + 6 * ease(t, tl - .4, tl), seed=53, fstop=11, focus=lambda t: 7.8)
def shaft3():
    n = N("shaft3"); t1 = w("shaft3", "staying"); M, E, r, X0 = shaft_set(n, lambda t: 1 - ease(t, .5, t1 + .7)); wipe([o for o in bpy.data.objects if o.name.startswith("man")]); [setattr(bpy.data.materials[m].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"], "default_value", 0.) for m in ("cl5", "cn5")]
    me_reflected(); shoot(n, lambda t: (0, -.40 - .95 * ease(t, .05, 1.3), 1.55), lambda t: mix((.3, 7, .9), (-.10, 1, 1.52), ease(t, 0, 1.4)), lens=21, seed=55, fstop=9, focus=lambda t: 7. - 5.4 * ease(t, .6, t1 + .4))

# ---------- DARK ----------
def prints8(M, st, times, n, y1=11., hw=.98, car=False):
    """Carpet (or the car's floor) in which bare, too long footprints appear one after the other at the given times."""
    x0, y0, r = (-hw, .24, .0058) if not car else (-.36, -1.15, .0045); nx, ny = int(2 * abs(x0) / r), int((5.2 if not car else 1.12) / r); xs, ys = x0 + r * np.arange(nx + 1), y0 + r * np.arange(ny + 1); X, Y = np.meshgrid(xs, ys); X, Y = X.ravel(), Y.ravel(); Z = np.array([.0009 * noise.noise((x * 60, y * 60, 0)) for x, y in zip(X, Y)]) if not car else np.full(len(X), .0012)
    def foot(px, py):
        px, py = px / 1.25, py / 1.25; e = lambda cx, cy, a, b: 1 - ((px - cx) / a) ** 2 - ((py - cy) / b) ** 2; d = np.maximum.reduce([e(0, .036, .034, .042), e(-.015, .112, .022, .085), e(.001, .188, .050, .040)] + [e(.040 - .0205 * i, .268 - .006 * i - .0035 * i * i, .0120 - .0013 * i, .036 - .0035 * i) for i in range(5)]); return np.clip(d, 0, 1)
    f = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(ny) for i in range(nx)]; me = bpy.data.meshes.new("pf"); me.from_pydata(np.stack([X, Y, Z], 1).tolist(), [], f); me.polygons.foreach_set("use_smooth", [True] * len(f)); o = link(bpy.data.objects.new("pf", me)); o.shape_key_add(name="Basis")
    if car: m = plain("wet", (.006, .005, .005), .15)
    else: m = surface("dirty_carpet", .7, 1., tint=(.85, .10, .07), world=True)
    nt, _, b = nodes(m); tot = None
    for i, ((sx, sy, side), t) in enumerate(zip(st, times)):
        k = np.clip(foot((X - sx) * -side, sy - Y) * 3.2, 0, 1)
        at = me.attributes.new(f"p{i}", "FLOAT", "POINT"); at.data.foreach_set("value", k.astype(np.float32))
        if not car:
            q = o.shape_key_add(name=f"p{i}"); q.data.foreach_set("co", np.stack([X, Y, Z - .009 * k], 1).astype(np.float32).ravel())
            for tt, x in ((-1, 0. if t > 0 else 1.), (t, 0. if t > 0 else 1.), (t + .16, 1.)): q.value = x; q.keyframe_insert("value", frame=tt * FPS)
        an = nd(nt, "Attribute"); an.attribute_name = f"p{i}"; mu = nd(nt, "Math", op="MULTIPLY"); nt.links.new(an.outputs["Fac"], mu.inputs[0]); val(mu.inputs[1], [(-1, 0. if t > 0 else 1.), (t, 0. if t > 0 else 1.), (t + .16, 1.)])
        if tot is None: tot = mu.outputs[0]
        else: ad = nd(nt, "Math", op="MAXIMUM"); nt.links.new(tot, ad.inputs[0]); nt.links.new(mu.outputs[0], ad.inputs[1]); tot = ad.outputs[0]
    if car: no = nd(nt, "TexNoise", Scale=70., Detail=5.); g = nd(nt, "NewGeometry"); nt.links.new(g.outputs["Position"], no.inputs["Vector"]); mu = nd(nt, "Math", op="MULTIPLY"); nt.links.new(tot, mu.inputs[0]); nt.links.new(ramp(nt, no.outputs[0], .25, .45, .78, 1.), mu.inputs[1]); nt.links.new(mu.outputs[0], b.inputs["Alpha"])
    else:
        for inp, vl in (("Base Color", (.006, .005, .005, 1)), ("Roughness", .22)): old = b.inputs[inp].links[0].from_socket; c = inp == "Base Color"; mx = nd(nt, "Mix", dt="RGBA" if c else "FLOAT"); nt.links.new(tot, mx.inputs[0]); i, o_ = (6, 2) if c else (2, 0); nt.links.new(old, mx.inputs[i]); mx.inputs[i + 1].default_value = vl; nt.links.new(mx.outputs[o_], b.inputs[inp])
        box("h_floor2", (2 * hw, y1 - y0 - 5.2, .02), (0, (y1 + y0 + 5.2) / 2, -.012), M["carpet"], 0)
    me.materials.append(m); return o
STEPS = [(.13 * (-1) ** i + .03 * math.sin(i * 2.1), .56 + .56 * i, (-1) ** i) for i in range(8)]   # 0 = right in front of us
def dark_set(n, opened=1., light=lambda t: .012, times=None, up=None):
    M, E = closed_car("88", 1., n=n, opened=opened, note=True); before = set(bpy.data.objects); corridor(M, 11., power=.05, warm=(1., .45, .18)); [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.name.startswith("h_floor")]; lamp(E, n, light); prints8(M, STEPS if times else [], times or [], n) if times else box("h_floor3", (1.96, 10.8, .02), (0, 5.64, -.012), M["carpet"], 0)
    for nm, p, s, e, c, l in (("end", (.35, 7.2, .60), .25, 190, (1., .42, .16), (0, 1.2, 0)), ("low", (-.75, 3.6, .42), .12, 13, (1., .50, .22), (.1, 1.2, 0)), ("spill", (0, -.1, 2.0), .5, 12, (1., .26, .09), (0, 1.5, 0))): a = area(nm, p, s, e, c, l); a.visible_camera = False; a.visible_glossy = nm == "end"
    film(n, exposure=1.05); world(); return M, E, before
def dark1():
    n = N("dark1"); d0, dk = w("dark1", "doors"), w("dark1", "dark"); M, E, _ = dark_set(n, lambda t: ease(t, d0, d0 + 1.2), lambda t: 1. if t < dk - .05 else .55 if .08 < t - dk < .16 else .012); sc = bpy.context.scene
    for t, x in ((0, .40), (dk - .1, .40), (dk + 1.6, 1.05)): sc.view_settings.exposure = x; sc.view_settings.keyframe_insert("exposure", frame=t * FPS)
    shoot(n, lambda t: (0, -1.45 + .35 * ease(t, dk + .5, CU["dark1"]["dur"]), 1.53), lambda t: (0, 3, 1.38 - .10 * ease(t, dk + 1, dk + 3)), lens=21, seed=57, fstop=4.5, focus=lambda t: 3.8)
def dark2():
    n = N("dark2"); f0, no, cl, st = w("dark2", "footprints"), w("dark2", "nobody"), w("dark2", "closer"), w("dark2", "stop"); T = [st + .55, st - .30, cl + .60, cl - .15, no + .85, no + .05, f0 - .1, 0.]; T[7] = -1
    M, E, _ = dark_set(n, times=T); shoot(n, lambda t: (0, -1.02 + .30 * ease(t, .1, f0 + .4) - .12 * ease(t, st - .2, st + .8), 1.50), lambda t: mix(mix((0, 3.4, .9), (0, 3.2, .05), ease(t, 0, f0 - .1)), (.03, .95, .02), ease(t, no, st + .3)), lens=lambda t: 25 - 3 * ease(t, no, st), seed=13, fstop=5, focus=lambda t: 4.6 - 2.5 * ease(t, no, st + .3))
def dip():
    n = N("dip"); d0, s0, c0 = w("dip", "dips"), w("dip", "stepped"), w("dip", "close"); M, E, before = dark_set(n, lambda t: 1 - ease(t, c0 - .35, c0 + .75), times=[-1] * 8); hall = [o for o in new_since(before) if o.name.startswith(("h_", "pf", "s_", "sconce", "door_set", "end", "low")) and o.parent is None]; e = link(bpy.data.objects.new("floorup", None)); k = lambda t: ease(t, d0 - .10, d0 + .22)
    for o in hall: o.parent = e
    move(e, n, lambda t: (V((0, 0, .055 * k(t) + jolt(t, d0 + .2, .010, 5, 15))), None)); prints8(M, [(.12, -.10, 1), (-.13, -.52, -1)], [d0 - .02, s0 + .05], n, car=True)
    a = area("inside", (0, -.75, 2.1), .5, 5, (1., .40, .16), (0, -.4, 0)); a.visible_camera = a.visible_glossy = False; shoot(n, lambda t: (0, -1.22 - .12 * ease(t, s0 - .2, s0 + .5), 1.50 - .030 * k(t)), lambda t: (0, .10 - .25 * ease(t, d0 + .3, s0 + .2) + .9 * ease(t, c0 - .3, c0 + .6), .05 + 1.0 * ease(t, c0 - .2, c0 + .7)), roll=0, lens=21, seed=59, fstop=5, focus=lambda t: 1.75)
def load2():
    t = w("load2", "260"); s = [("59 kg", "130 lb"), ("71 kg", "157 lb"), ("88 kg", "194 lb"), ("104 kg", "229 lb"), ("118 kg", "260 lb")]; lcd_shot("load2", [(0 if i == 0 else t - .55 + .13 * i, *x) for i, x in enumerate(s)], .35, push=.12, ex=.7)

# ---------- OTHERS ----------
RAISE = ((.42, -.42, -.80), (.16, -.30, 1.)); D8 = 1.75
HANG = ((.30, -.02, -1), (.17, -.14, -1))   # both arms down, a little away from the coat
def her_arm(k, rest=None):
    """Right arm of the woman, 0 = down, 1 = raised."""
    D_, U = [V(x) for x in rest or DOWN], [V(x) for x in RAISE]; s = math.sin(k * math.pi); return D_[0].lerp(U[0], k) + V((.06, 0, 0)) * s, D_[1].lerp(U[1], k) + V((.12, -.75, 0)) * s
def wear(r, name, m, n=0, k=None):
    """The simulated coat on its figure. k(t) = 0..1 picks the state of the movement."""
    z = np.load(os.path.join(ROOT, "blender/assets", f"coat8_{name}.npz")); v, f = z["v"], z["f"]; me = bpy.data.meshes.new("coat"); me.from_pydata(v[0].tolist(), [], [tuple(int(i) for i in dict.fromkeys(q)) for q in f]); me.polygons.foreach_set("use_smooth", [True] * len(f)); me.materials.append(m); o = link(bpy.data.objects.new(r.name.replace("_rig", "") + "_coat8", me)); o.parent = r
    if k:
        o.shape_key_add(name="Basis"); K = []; F_ = len(v) - 1
        for i in range(1, F_ + 1): q = o.shape_key_add(name=f"k{i}"); q.data.foreach_set("co", v[i].astype(np.float32).ravel()); K.append(q)
        last = None
        for g in fr(n):
            x = min(F_, max(0., k(g / FPS) * F_)); i0 = int(x); on = {j: 1 - abs(x - j) for j in (i0, i0 + 1) if 1 <= j <= F_}
            for j in set(on) | set(last or ()) | (set(range(1, F_ + 1)) if last is None else set()): K[j - 1].value = max(0., on.get(j, 0.)); K[j - 1].keyframe_insert("value", frame=g)
            for j in on:
                if last is not None and j not in last: K[j - 1].value = 0.; K[j - 1].keyframe_insert("value", frame=g - 1)
            last = on
        for c in HL.fcurves(me.shape_keys.animation_data.action):
            for q in c.keyframe_points: q.interpolation = "LINEAR"
    b = o.modifiers.new("sub", "SUBSURF"); b.levels = 0; b.render_levels = 1; q = o.modifiers.new("s", "SOLIDIFY"); q.thickness = .003; q.offset = 1; return o
def on_bone(o, r, bone="head"):
    """Hangs `o` on a bone exactly where it is. Setting matrix_world loses the shear of an unevenly scaled figure: hair sat centimetres behind the skull."""
    o.parent = r; o.parent_type = "BONE"; o.parent_bone = bone; bpy.context.view_layer.update(); b = r.pose.bones[bone]; o.matrix_basis = Matrix(); o.matrix_parent_inverse = (r.matrix_world @ b.matrix @ Matrix.Translation((0, b.length, 0))).inverted(); bpy.context.view_layer.update(); print("INFO on bone", o.name, "off by", round(max(abs(o.matrix_world[i][j] - (i == j)) for i in range(4) for j in range(4)), 5), flush=True)
def long_hair(r, name, L=.42, cnt=420, back=0., col=(.006, .005, .005), seed=2, r0=.0011):
    """Wet hair that hangs over head and face. back > 0: it streams behind a swimmer."""
    bpy.context.view_layer.update(); W_, B = r.matrix_world, r.pose.bones; h0, h1 = W_ @ B["head"].head, W_ @ B["head"].tail; up = (h1 - h0).normalized(); R3 = W_.to_3x3().normalized(); sd = (R3 @ V((1, 0, 0))).normalized(); sd = (sd - up * sd.dot(up)).normalized(); bk = up.cross(sd); bk = bk if bk.dot(R3 @ V((0, 1, 0))) > 0 else -bk; S = (h1 - h0).length; c = h0.lerp(h1, .60); R = random.Random(seed); cu = bpy.data.curves.new(name + "_hair", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r0; cu.bevel_resolution = 1; G = V((0, 0, -1))
    for _ in range(cnt):
        th, ph = math.acos(R.uniform(.05, 1.)), R.uniform(-math.pi, math.pi); d = sd * math.sin(th) * math.sin(ph) + bk * math.sin(th) * math.cos(ph) + up * math.cos(th); p = c + sd * d.dot(sd) * S * .37 + bk * d.dot(bk) * S * .46 + up * d.dot(up) * S * .46; k = 14; s = cu.splines.new("NURBS"); s.points.add(k - 1); s.use_endpoint_u = True; s.order_u = 3; ln = L * R.uniform(.55, 1.15); ck = R.randrange(26); a = V((noise.noise((ck, 1, 0)), noise.noise((ck, 2, 0)), noise.noise((ck, 3, 0)))) * .35; dr = (d * .9 + bk * .2).normalized()
        for i in range(k):
            u = i / (k - 1); s.points[i].co = (*p, 1); s.points[i].radius = 1.15 - .75 * u; flow = (-up * 1. + bk * .35) if back else G; dr = (dr * .55 + flow * .55 + a * .30 * u + V((noise.noise((p.x * 9, p.y * 9, ck)), noise.noise((p.x * 9, p.z * 9, ck + 5)), noise.noise((p.y * 9, p.z * 9, ck + 9)))) * (.16 + .5 * back)).normalized(); p = p + dr * ln / (k - 1); q = p - c; m_ = V((q.dot(sd) / (S * .39), q.dot(bk) / (S * .48), q.dot(up) / (S * .52)))
            if m_.length < 1: p = c + q / max(.05, m_.length)
    m = bpy.data.materials.get("hair8") or plain("hair8", col, .32); cu.materials.append(m); o = link(bpy.data.objects.new(name + "_hair", cu)); on_bone(o, r); return o
def narrow(r):
    for q, x in (("L", 1), ("R", -1)): P.point(r, f"upperleg01.{q}", (-x * .085, -.02, -1)); P.point(r, f"lowerleg01.{q}", (-x * .035, .05, -1)); P.point(r, f"foot.{q}", (x * .10, -.95, -.30))
def her(name, loc, rz, L=DOWN, R=DOWN, hem=.40, n=0, k=None, coat="her"):
    """The narrator: yellow raincoat, hood up."""
    r = stand(name, loc, rz, L, R, **{**ME, "hair": None}); m = bpy.data.materials.get("ycoat") or raincoat(); narrow(r); under_coat(name, r); b_ = bpy.data.objects.get(name); b_ and P.keep_only([b_], r, [g.name for g in b_.vertex_groups if g.name in r.data.bones and not g.name.startswith(F.COVER + ("upperleg", "lowerleg", "foot", "toe"))]); wear(r, coat, m, n, k); return r
F.her = her
def tall_body(name):
    b, r = P.human(name, gender=.9, age=.7, muscle=.25, weight=.06, height=1., skin="middleage_caucasian_male", clothes=(), eyes=False)
    for q, t in (("L", 1), ("R", -1)): P.point(r, f"upperleg01.{q}", (t * .03, 0, -1)); P.point(r, f"lowerleg01.{q}", (0, .02, -1))
    skin = plain("thingskin", (.075, .072, .068), .5); nt, _, bs = nodes(skin); n = nd(nt, "TexNoise", Scale=38., Detail=8.); bp = nd(nt, "Bump", Strength=.5, Distance=.004); nt.links.new(n.outputs[0], bp.inputs["Height"]); nt.links.new(bp.outputs[0], bs.inputs["Normal"]); b.data.materials.clear(); b.data.materials.append(skin); [setattr(p, "material_index", 0) for p in b.data.polygons]; r.scale = (.86 * 1.02, .92 * 1.02, 1.02); bpy.context.view_layer.update(); return b, r
def others_set(n, opened=1., light=.30, ex=.6, flick=None):
    M, E = closed_car("93", light, HEAVY, n=n, opened=opened, note=True); before = set(bpy.data.objects); sh, d = M["steel"], D8
    for s in (-1, 1): box("k", (.02, d, H), (s * W, .26 + d / 2, H / 2), sh, 0); box("k", (W - OW, .07, H), (s * (W + OW) / 2, .26 + d - .05, H / 2), M["steel2"], .003); bar("k", (s * (W - .062), .36, .93), (s * (W - .062), .1 + d, .93), .017, M["rail"], 24); box("k", (.022, d, .17), (s * (W - .012), .26 + d / 2, .085), M["steel2"], 0)
    tb = plain("ktube", (.74, .92, .95), .5, 0, 2.6); box("k", (2 * W, d, .02), (0, .26 + d / 2, -.01), M["rubber"], 0); box("k", (2 * W, d, .02), (0, .26 + d / 2, H + .01), M["ceil"], 0); box("k", (2 * W, .07, H - OH), (0, .26 + d - .05, (H + OH) / 2), M["steel2"], .003); box("k", (1.0, .62, .01), (0, .26 + d * .52, H - .006), tb, 0); kids = new_since(before); kc = bpy.data.collections.new("kar"); freeze(kids, "karmesh", kc); wipe(kids); L = []
    for i in range(14): copy_of(kc, (0, i * d, 0)); l = area("kl", (0, .26 + d * .52 + i * d, H - .05), .9, 11, (.84, .95, 1.), (0, .26 + d * .52 + i * d, 0), .5); l.visible_camera = l.visible_glossy = False; L.append(l)
    if flick:
        e = tb.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
        for f in fr(n):
            k = max(.003, flick(f / FPS)); e.default_value = 2.6 * k; e.keyframe_insert("default_value", frame=f)
            for l in L: l.data.energy = 11 * k; l.data.keyframe_insert("energy", frame=f)
        lamp(E, n, flick)
    film(n, exposure=ex); world(); return M, E
def everyone(objs, name): c = to_coll(objs, name); [copy_of(c, (0, i * D8, 0)) for i in range(14)]; return c
HERAT = V((-.14, 1.30, 0))
def her8(name="w", R=HANG, n=0, k=None):
    b = set(bpy.data.objects); r = her(name, HERAT, math.pi, HANG, R, n=n, k=k, coat="hers")
    for o in bpy.data.objects:   # the socks of the shoe model came through the jeans
        if o.name.startswith(name) and "shoes" in o.name and o.type == "MESH":
            z0 = min(v.co.z for v in o.data.vertices); g = o.vertex_groups.new(name="_low"); g.add([v.index for v in o.data.vertices if v.co.z < z0 + .085], 1., "REPLACE"); m_ = o.modifiers.new("low", "MASK"); m_.vertex_group = "_low"; o.modifiers.move(len(o.modifiers) - 1, 0); print("INFO shoe", o.name, round(z0, 3), len(o.data.vertices), flush=True)
    return r, b
def oth1():
    n = N("oth1"); d0, e0, wo, co = w("oth1", "doors"), w("oth1", "elevator"), w("oth1", "woman"), w("oth1", "coat"); M, E = others_set(n, lambda t: ease(t, d0 - .05, d0 + 1.3)); r, b = her8(); everyone(new_since(b), "her"); me_reflected(); shoot(n, lambda t: mix((0, -1.42, 1.56), (-.12, -.72, 1.55), ease(t, e0, co + .6)), lambda t: mix((0, 2, 1.45), (-.12, 2, 1.32), ease(t, d0 + 1., wo)), lens=lambda t: 21 + 9 * ease(t, wo - .4, co + .5), seed=7, fstop=8, focus=lambda t: 1.7 + 1.0 * ease(t, d0, e0) - .45 * ease(t, e0, co))
def oth2():
    n = N("oth2"); a, s = w("oth2", "raise"), w("oth2", "raises"); M, E = others_set(n); lift = lambda t: ease(t, a + .10, a + 1.05); r, b = her8(n=n, k=lambda t: lift(t - .10))
    late = lambda t: lift(t - .10)
    def pose(t): k = late(t); A, B = her_arm(k, HANG); P.point(r, "upperarm01.R", (-A.x, A.y, A.z)); P.point(r, "lowerarm01.R", (-B.x, B.y, B.z)); HL.relax(r, "R", .8 - .55 * k)
    animate(r, n, pose, ("upperarm01.R", "lowerarm01.R", "finger1-1.R", "finger1-2.R", "finger1-3.R", "finger2", "finger3", "finger4", "finger5"), step=2); everyone(new_since(b), "her")
    q, c, ax = my_arm("my", (.02, .38, .92), (-.05, 1, -.10), "reach", (.0, .16, 1.), 1.4); hand_to(q, c, V((.075, -.36, 1.50))); q0 = q.location.copy(); move(q, n, lambda t: (q0 + V((.10, -.10, -.62)) * (1 - lift(t)), None)); shoot(n, lambda t: (-.10, -.95, 1.55), lambda t: (-.02, 2, 1.42), lens=23, seed=61, fstop=6, focus=lambda t: 2.3 - .5 * ease(t, a, a + .5) + .5 * ease(t, a + 1., s))
THB = ("spine", "neck", "head", "upperarm", "lowerarm", "finger", "clavicle", "shoulder")
def thing_pose(r, k, reach=0.):
    P.bend(r, "spine04", (1, 0, 0), 4 + 19 * k); P.bend(r, "spine02", (1, 0, 0), 4 + 19 * k); P.bend(r, "neck01", (1, 0, 0), 14 + 12 * k); P.bend(r, "head", (1, 0, 0), 8 - 12 * k)
    for q, t in (("L", 1), ("R", -1)):
        A, B = V((.14, -.06, -1)), V((.03, -.10, -1))
        if reach < 0: A, B = A.lerp(V((.20, .34, -1)), -reach), B.lerp(V((.06, .16, -1)), -reach)   # bends down with the arms held back
        elif q == "L": A, B = A.lerp(V((.20, -.75, -.60)), reach), B.lerp(V((-.10, -1., .02)), reach)
        P.point(r, f"upperarm01.{q}", (t * A.x, A.y, A.z)); P.point(r, f"lowerarm01.{q}", (t * B.x, B.y, B.z)); relax(r, q, .45)
def tall_one(n, loc, rz, k, coat="tall", wet=False):
    """The thing, alive: k(t) = 0 upright … 1 bent down over somebody. coat "tall" reaches out while it bends, "tallb" keeps its arms back."""
    b0 = set(bpy.data.objects); b, r = tall_body("tall")
    if coat == "tallb":   # 2.28 m: a little shorter, so that the bent head stays under the ceiling (k from .2 on), and stained skin
        r.scale *= .935; nt = b.data.materials[0].node_tree; bs = nt.nodes["Principled BSDF"]; q = nd(nt, "TexNoise", Scale=17., Detail=9., Distortion=1.1); c_ = ramp(nt, q.outputs[0], .36, .66, .028, .105); nt.links.new(c_, bs.inputs["Base Color"])
    r.location = loc; r.rotation_euler.z = rz; m = bpy.data.materials.get("tcoat") or named(cloth("t", (.022, .019, .018), .0), "tcoat"); thing_pose(r, 0); bpy.context.view_layer.update(); wet or long_hair(r, "tall")
    if wet:   # thin wet hair on the real skull, hangs down in every pose
        pose_reset(r, THB); thing_pose(r, 1., -1.); Re = (r.matrix_world @ r.pose.bones["head"].matrix).to_3x3().normalized(); pose_reset(r, THB); thing_pose(r, 0); bpy.context.view_layer.update(); R0_ = (r.matrix_world @ r.pose.bones["head"].matrix).to_3x3().normalized(); g1 = (R0_ @ Re.inverted() @ V((0, 0, -1))).normalized()
        B_ = r.pose.bones["head"]; h0, h1 = r.matrix_world @ B_.head, r.matrix_world @ B_.tail; R3 = r.matrix_world.to_3x3().normalized(); fw = (R3 @ V((0, -1, 0))).normalized(); sd = (R3 @ V((1, 0, 0))).normalized(); up = V((0, 0, 1)); e = b.evaluated_get(bpy.context.evaluated_depsgraph_get()); X = [e.matrix_world @ v.co for v in e.data.vertices]; tp = max(x.z for x in X); hd = [x for x in X if x.z > tp - .09]; c = V((sum(x.x for x in hd) / len(hd), sum(x.y for x in hd) / len(hd), tp - .10))
        def side(p, g, w_):   # a curtain on both sides, the face stays visible
            x = (p - c).dot(sd); f_ = (.036 + .040 * w_) * max(0., min(1., (.060 - (p - c).dot(u2)) / .085))
            return p + sd * (g * f_ - x) if (p - c).dot(f2) > .03 and abs(x) < f_ else p
        hm = bpy.data.materials.get("hair8") or plain("hair8", (.006, .005, .005), .34); u2 = (h1 - h0).normalized(); f2 = (fw - u2 * fw.dot(u2)).normalized(); grow = lambda d: d.dot(u2) > -.42 and (d.dot(f2) < .10 or d.dot(u2) > .06 + .62 * d.dot(f2) + .10 * noise.noise(d * 9))
        H_ = [strands(q, b, c, up, fw, sd, grow, 1500, (.30, .62), .00075, hm, seed=11, face=side, fall=g_, lift=(.002, .010), stiff=.55) for q, g_ in (("tall_hair", V((0, 0, -1))), ("tall_hang", g1))]; o, X, F_ = H_[0]; h2 = H_[1][0]
        o.shape_key_add(name="Basis"); K_ = o.shape_key_add(name="hang"); pt = [q.co for sp in h2.data.splines for q in sp.points]; assert len(pt) == len(K_.data)
        for a_, b_ in zip(K_.data, pt): a_.co = b_[:3]
        bpy.data.objects.remove(h2)
        for f_ in fr(n): K_.value = min(1., max(0., k(f_ / FPS))); K_.keyframe_insert("value", frame=f_)
        cap = [f for f in F_ if min(X[i].z for i in f) > c.z - .06 and grow((sum((X[i] for i in f), V()) / len(f) - c).normalized())]; me_ = bpy.data.meshes.new("tall_cap"); me_.from_pydata([x + (x - c).normalized() * .0015 for x in X], [], cap); me_.materials.append(plain("scalp8", (.010, .009, .009), .95)); q_ = link(bpy.data.objects.new("scalp8", me_))
        for x in (o, q_): on_bone(x, r)
    animate(r, n, lambda t: thing_pose(r, k(t), -ease(k(t), 0, 1) if coat == "tallb" else ease(k(t), .25, 1.)), THB, step=2); C0 = F.COVER; F.COVER = tuple("lowerarm01" if x == "lowerarm" else x for x in C0); under_coat("tall", r, ("upperleg", "lowerleg", "foot", "toe")); F.COVER = C0; wear(r, coat, m, n, k); return r, new_since(b0)
def oth3():
    # place measured with touch8(): closest it ever gets to her is 2.5 cm
    n = N("oth3"); b0, t0, d0 = w("oth3", "behind"), w("oth3", "standing"), w("oth3", "bends"); M, E = others_set(n, flick=dips(t0 - .25, d=.22, low=.0)); r, b = her8(R=RAISE, k=lambda t: 1.); everyone(new_since(b), "her"); q, objs = tall_one(n, (HERAT.x + .35, HERAT.y - .45, 0), math.pi + .60, lambda t: .2 + .8 * ease(t, d0 - .1, d0 + 1.7), "tallb"); show([o for o in objs if o.parent is None or o.type != "EMPTY"], t0 - .25); everyone(objs, "tall")
    shoot(n, lambda t: mix((-.10, -.95, 1.55), (-.24, -.98, 1.55), ease(t, t0, d0)), lambda t: mix((-.02, 2, 1.42), (.04, 2, 1.50), ease(t, t0, t0 + .6)), lens=lambda t: 23 + 5 * ease(t, d0, d0 + 1.8), seed=61, fstop=7, focus=lambda t: 2.2)
def strands(name, obj, c, up, fw, sd, keep, cnt, L, r0, m, seed=5, part=True, face=None, cloth=None, fall=None, lift=(.002, .007), stiff=.62):
    """Hair rooted on the real skull of `obj` (rays from outside), lying on it, never inside it nor through the cloth. keep(d) = where it grows."""
    from mathutils.bvhtree import BVHTree; e = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()); X = [e.matrix_world @ v.co for v in e.data.vertices]; T = BVHTree.FromPolygons(X, [tuple(p.vertices) for p in e.data.polygons]); R = random.Random(seed); cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r0; cu.bevel_resolution = 1; n_ = 0; fall = fall or V((0, 0, -1))
    for _ in range(cnt * 12):
        d = V((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0, 1))).normalized()
        if n_ >= cnt: break
        if not keep(d): continue
        p, nor, _i, _d = T.ray_cast(c + d * .4, -d)
        if p is None: continue
        n_ += 1; g = 1. if (p - c).dot(sd) > R.uniform(-.004, .004) else -1.; k = 18; ln = R.uniform(*L); q_ = cu.splines.new("NURBS"); q_.points.add(k - 1); q_.use_endpoint_u = True; q_.order_u = 3; ck = R.randrange(60); w_ = R.uniform(0, 1); li = R.uniform(*lift); v_ = (sd * g + up * .1 - fw * .25).normalized() if part else (fw * .7 + sd * d.dot(sd) * .8 + up * .1).normalized()
        for i in range(k):
            u = i / (k - 1); q_.points[i].co = (*p, 1); q_.points[i].radius = 1.1 - .7 * u; v_ = (v_ * stiff + fall * .45 + V((noise.noise((p.z * 14, ck, 1)), noise.noise((p.z * 14, ck, 5)), 0)) * .16).normalized(); p = p + v_ * ln / (k - 1)
            for _j in range(2):
                a, nor, _i, _d = T.find_nearest(p)
                if a is not None and (p - a).dot(nor) < li: p = a + nor * li
            if face: p = face(p, g, w_)
            if cloth:
                d_ = p - c; l_ = d_.length; h_ = cloth.ray_cast(c, d_ / max(l_, 1e-6), l_ + .006)
                if h_[0] is not None: p = c + d_ / l_ * max(.02, h_[3] - .006)
    cu.materials.append(m); o = link(bpy.data.objects.new(name, cu)); print("INFO", name, n_, flush=True); return o, X, [tuple(p.vertices) for p in e.data.polygons]
def in_mirror(r):
    """The narrator seen clearly: a real raincoat (rolled hems, button strip, snaps, pockets, cords), hood close to the hair."""
    from mathutils.bvhtree import BVHTree; o = bpy.data.objects["me_coat8"]; b0 = set(bpy.data.objects); bm = bmesh.new(); bm.from_mesh(o.data)
    for _ in range(10):
        new = {v: (v.co * 2 + sum((e.other_vert(v).co for e in v.link_edges if e.is_boundary), V())) / (2 + sum(e.is_boundary for e in v.link_edges)) for v in bm.verts if v.is_boundary}
        for v, c in new.items(): v.co = c
    bm.to_mesh(o.data); bpy.context.view_layer.update(); loops = []; left = {e for e in bm.edges if e.is_boundary}   # open edges: hood, sleeves, hem
    while left:
        e = left.pop(); ring = [e.verts[0], e.verts[1]]
        while True:
            nx = next((q for q in ring[-1].link_edges if q in left), None)
            if nx is None: break
            left.discard(nx); ring.append(nx.other_vert(ring[-1]))
        if len(ring) > 20: loops.append([o.matrix_world @ v.co for v in (ring[:-1] if ring[0] == ring[-1] else ring)])
    bm.free(); loops.sort(key=lambda l: -sum(x.z for x in l) / len(l)); coat = bpy.data.materials["ycoat"]; dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg); CX = [e.matrix_world @ v.co for v in e.data.vertices]; CT = BVHTree.FromPolygons(CX, [tuple(p.vertices) for p in e.data.polygons]); UP, SD, FW = V((0, 0, 1)), V((1, 0, 0)), V((0, 1, 0)); x0 = r.matrix_world.translation.x
    def line(name, P_, rad, m, cyc=False, res=3):
        cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = rad; cu.bevel_resolution = res; q = cu.splines.new("NURBS"); q.points.add(len(P_) - 1); [setattr(a, "co", (*b, 1)) for a, b in zip(q.points, P_)]; q.use_cyclic_u = cyc; q.use_endpoint_u = not cyc; q.order_u = 4; cu.materials.append(m); return link(bpy.data.objects.new(name, cu))
    for i, l in enumerate(loops): line("me_hem", l[::2], .0036 if i == 0 else .0028, coat, True); print("INFO edge", i, len(l), [tuple(round(f(x[a] for x in l), 3) for a in range(3)) for f in (min, max)], flush=True)
    hit = lambda x, z: CT.ray_cast(V((x, r.matrix_world.translation.y + .6, z)), V((0, -1, 0)))
    def patch(name, xs, zs, off, th, m, sm=10):
        """A piece of cloth sewn onto the front of the coat."""
        Y = np.array([[(lambda h: h.y if h is not None else np.nan)(hit(x, z)[0]) for x in xs] for z in zs]); Y = np.where(np.isnan(Y), np.nanmean(Y), Y); k = np.exp(-.5 * (np.arange(-2 * sm, 2 * sm + 1) / sm) ** 2); k /= k.sum(); S_ = np.apply_along_axis(lambda v: np.convolve(np.pad(v, 2 * sm, mode="edge"), k, "valid"), 0, Y); Y = np.maximum(S_, Y - .0004); Y = (np.apply_along_axis(lambda v: np.convolve(np.pad(v, 3, mode="edge"), np.ones(7) / 7, "valid"), 1, Y) + .0012 if len(xs) > 10 else Y) + off; W_ = len(xs); me = bpy.data.meshes.new(name); me.from_pydata([(x, Y[i, j], z) for i, z in enumerate(zs) for j, x in enumerate(xs)], [], [(i * W_ + j, i * W_ + j + 1, (i + 1) * W_ + j + 1, (i + 1) * W_ + j) for i in range(len(zs) - 1) for j in range(W_ - 1)]); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.materials.append(m); q = link(bpy.data.objects.new(name, me)); a = q.modifiers.new("s", "SOLIDIFY"); a.thickness = th; a.offset = 0; a = q.modifiers.new("b", "BEVEL"); a.width = th * .35; a.segments = 2; a.limit_method = "ANGLE"; return q, Y
    seam = plain("seam", (.20, .092, .010), .7); rim = loops[0]; lo = min(rim, key=lambda x: x.z); z1 = lo.z - .012; z0 = min((x for x in loops[-1] if x.y > r.matrix_world.translation.y), key=lambda x: abs(x.x - x0)).z + .004; zs = np.arange(z0, z1, .005); xs = np.linspace(x0 - .024, x0 + .024, 9); _, Y = patch("me_placket", xs, zs, .0030, .0024, coat)
    for j in (1, -2): line("me_seam", [V((xs[j], Y[i, j] + .0016, zs[i])) for i in range(2, len(zs) - 2, 3)], .0006, seam)
    snap = plain("snap", (.10, .085, .06), .32, 1.)
    for z in np.arange(z1 - .035, z0 + .03, -.125): i = int(np.argmin(abs(zs - z))); cyl("me_snap", .0082, .004, (x0, Y[i, 4] + .0028, zs[i]), snap, (math.pi / 2, 0, 0), 40, .0012); cyl("me_snap", .0034, .0024, (x0, Y[i, 4] + .0052, zs[i]), snap, (math.pi / 2, 0, 0), 24, .0008)
    for s_ in (-1, 1):
        px = np.linspace(x0 + s_ * .042, x0 + s_ * .142, 15); patch("me_pocket", px, np.arange(.66, .80, .006), .0024, .0020, coat, 9); fz = np.arange(.775, .835, .005); _, Yf = patch("me_flap", np.linspace(px[0] - s_ * .004, px[-1] + s_ * .004, 15), fz, .0060, .0024, coat, 5); cyl("me_snap", .0070, .004, (float(px[7]), Yf[2, 7] + .0028, float(fz[2])), snap, (math.pi / 2, 0, 0), 40, .0012)
        # cord out of the hood edge, with its stopper
        a = min(rim, key=lambda x: (x - V((x0 + s_ * .034, lo.y, lo.z))).length); C = [a + V((0, -.006, .002)), a + V((s_ * .001, .008, -.006))]; ln = .15 + .03 * (s_ > 0); cx = a.x
        for i in range(1, 15): z = a.z - .008 - ln * i / 14; h = hit(cx + s_ * .006 * math.sin(i * .5), z)[0]; C.append(V((cx + s_ * .006 * math.sin(i * .5), (h.y if h is not None else a.y) + .0065, z)))
        cord = bpy.data.materials.get("cord8") or plain("cord8", (.018, .016, .014), .8); line("me_cord", C, .0024, cord); e_ = C[-4]; cyl("me_stop", .0068, .020, tuple(e_ + V((0, .002, 0))), cord, (0, 0, 0), 32, .003); cyl("me_tip", .0033, .016, tuple(C[-1]), snap, (0, 0, 0), 20, .001)
    top_ = max(CX, key=lambda x: x.z); ys = np.arange(max(rim, key=lambda x: x.z).y - .004, top_.y - .13, -.006); L_ = [CT.ray_cast(V((x0, float(y), 1.9)), V((0, 0, -1)))[0] for y in ys]; L_ = [x + UP * .0008 for x in L_ if x is not None and x.z > lo.z + .03]; len(L_) > 6 and line("me_seam", L_, .0012, coat)
    W_, B = r.matrix_world, r.pose.bones; h0, h1 = W_ @ B["head"].head, W_ @ B["head"].tail; up = (h1 - h0).normalized(); body = bpy.data.objects["me"]; eb = body.evaluated_get(dg); X = [eb.matrix_world @ v.co for v in eb.data.vertices]; top = max(x.z for x in X); hd = [x for x in X if x.z > top - .08]; c = V((sum(x.x for x in hd) / len(hd), sum(x.y for x in hd) / len(hd), top - .105)); eye = c.z
    def scalp(d): return d.dot(up) > -.45 and (d.dot(FW) < .05 or d.dot(up) > .22 + .55 * d.dot(FW))   # hairline: high over the forehead, down to the neck behind
    def face(p, g, w_):
        x = (p - c).dot(SD); f_ = .050 + .012 * w_
        return p + SD * (g * f_ - x) if (p - c).dot(FW) > .02 and p.z < eye + .030 and abs(x) < f_ else p   # the face stays free
    m = plain("mehair", (.030, .015, .008), .42); h, X, F_ = strands("me_hair", body, c, up, FW, SD, scalp, 4200, (.15, .27), .00075, m, face=face, cloth=CT, lift=(.0045, .009)); cap = [f for f in F_ if scalp((sum((X[i] for i in f), V()) / len(f) - c).normalized()) and min(X[i].z for i in f) > c.z - .08]; me_ = bpy.data.meshes.new("me_cap"); me_.from_pydata([x + (x - c).normalized() * .0035 for x in X], [], cap); me_.materials.append(m); link(bpy.data.objects.new("me_cap", me_))
    for x in new_since(b0): x.visible_camera = x.visible_diffuse = False; x.visible_shadow = x.name.startswith(("me_placket", "me_flap", "me_pocket", "me_cord", "me_hem"))
    bpy.context.view_layer.update(); return rim
def mirror_doors(r=.028):
    """The closed doors as a mirror: polished, only a trace of wear left."""
    for m in ("steel_door", "steel8"):
        nt = bpy.data.materials[m].node_tree; q = nt.nodes["Principled BSDF"].inputs; a = q["Roughness"]; mu = nt.nodes.new("ShaderNodeMath"); mu.operation = "MULTIPLY_ADD"; mu.inputs[1].default_value = .05; mu.inputs[2].default_value = r - .014
        if a.links: nt.links.new(a.links[0].from_socket, mu.inputs[0])
        else: mu.inputs[0].default_value = a.default_value
        nt.links.new(mu.outputs[0], a); q["Anisotropic"].default_value = 0.; [nt.links.remove(l) for l in list(q["Normal"].links)]
def touch8():
    """Check, no picture worth keeping: how far is the tall one from her, for many places it could stand? Everything relative to her, both looking at the doors."""
    global CU; from mathutils.kdtree import KDTree; n = 9; b0 = set(bpy.data.objects); q, objs = tall_one(n, (0, 0, 0), math.pi, lambda t: t * FPS / 8, "tallb"); sc = bpy.context.scene
    def verts(os_):
        o_ = []; dg = bpy.context.evaluated_depsgraph_get()
        for o in os_:
            if o.type not in ("MESH", "CURVE"): continue
            e = o.evaluated_get(dg); me = e.to_mesh(); v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", v); W4 = np.array(e.matrix_world); o_.append((o.name, v.reshape(-1, 3) @ W4[:3, :3].T + W4[:3, 3])); e.to_mesh_clear()
        return o_
    T = []
    for f in range(9): sc.frame_set(f); bpy.context.view_layer.update(); T.append(verts([o for o in objs if o.type != "EMPTY"]))
    for f in (0, 4, 8): print("INFO tall", f, [(k, v.min(0).round(2).tolist(), v.max(0).round(2).tolist()) for k, v in T[f]], flush=True)
    for tag, R in (("raised", RAISE), ("down", HANG)):
        b1 = set(bpy.data.objects); r = her("h_" + tag, (0, 0, 0), math.pi, HANG, R, n=1, k=(lambda t: 1.) if R is RAISE else None, coat="hers"); sc.frame_set(0); bpy.context.view_layer.update(); A = np.concatenate([v for _, v in verts(new_since(b1))]); lo, hi = A.min(0) - .06, A.max(0) + .06; kd = KDTree(len(A)); [kd.insert(x, i) for i, x in enumerate(A.tolist())]; kd.balance(); print("INFO her", tag, len(A), lo.round(2), hi.round(2), flush=True); res = []
        for rz in (0., .15, .3, .45, .6, .8):
            c, s_ = math.cos(rz), math.sin(rz); Rm = np.array([[c, -s_, 0], [s_, c, 0], [0, 0, 1]])
            for dx in np.arange(.30, .66, .05):
                for dy in np.arange(-.80, -.29, .07):
                    row = []; wall = 0.
                    for f in range(9):
                        m = 9.
                        for k, v in T[f]:
                            if "hair" in k: continue
                            p = v @ Rm.T + np.array([dx, dy, 0]); wall = max(wall, float(p[:, 0].max())); g = p[((p > lo) & (p < hi)).all(1)]
                            for x in g[:: 1 + len(g) // 1500].tolist(): m = min(m, kd.find(x)[2])
                        row.append(round(m, 3) if m < 9 else 9)
                    res.append((min(row), rz, round(float(dx), 2), round(float(dy), 2), round(wall, 2), row))
        for x in sorted(res, key=lambda x: -x[0]): x[0] > .012 and print("INFO", tag, *x, flush=True)
        [bpy.data.objects.remove(o) for o in new_since(b1)]
def no_face(r, tall, n, t0, t1):
    """Her face in the mirror: skin without eyes, nose and mouth. From t0 to t1 the tall one breathes it in: it is sucked tight over the hollows of a silent scream, pale threads run up to its mouth. No wound, no blood."""
    from mathutils.bvhtree import BVHTree; sc = bpy.context.scene; sc.frame_set(n); bpy.context.view_layer.update(); B = tall.pose.bones["head"]; Wt = tall.matrix_world; a, b_ = Wt @ B.head, Wt @ B.tail; q0 = (Wt.to_3x3().normalized() @ (B.matrix.to_3x3() @ tall.data.bones["head"].matrix_local.to_3x3().inverted() @ V((0, -1, 0)))).normalized(); mouth = a.lerp(b_, .18) + q0 * .115; sc.frame_set(0); bpy.context.view_layer.update()
    o = bpy.data.objects["me"]; dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg); me = bpy.data.meshes.new_from_object(e, depsgraph=dg); me.transform(o.matrix_world); h = link(bpy.data.objects.new("me_head", me)); o.hide_render = True
    for x in bpy.data.objects:
        if x.name.startswith(("me_low-poly", "me_eyebrow", "me_eyelash")): x.hide_render = True
    X = [v.co.copy() for v in me.vertices]; T = BVHTree.FromPolygons(X, [tuple(p.vertices) for p in me.polygons]); top = max(x.z for x in X); hd = [x for x in X if x.z > top - .08]; c = V((sum(x.x for x in hd) / len(hd), sum(x.y for x in hd) / len(hd), top - .135)); up, sd, fw = V((0, 0, 1)), V((1, 0, 0)), V((0, 1, 0)); A0, P0, PC = math.radians(90), math.radians(65), math.radians(8); NX, NY = 310, 250
    TH, PH = np.meshgrid(np.linspace(-A0, A0, NX), np.linspace(PC - P0, PC + P0, NY)); D3 = np.stack([np.sin(TH) * np.cos(PH), np.cos(TH) * np.cos(PH), np.sin(PH)], -1); R0 = np.full(TH.shape, np.nan)
    for i in range(NY):
        for j in range(NX):
            d = V(D3[i, j]); h_ = T.ray_cast(c + d * .4, -d)[0]
            if h_ is not None: R0[i, j] = (h_ - c).length
    R0 = np.where(np.isnan(R0), np.nanmedian(R0), R0); RC = R0
    def blur(Z, s):
        k = np.exp(-.5 * (np.arange(-3 * s, 3 * s + 1) / s) ** 2); k /= k.sum(); pad = 3 * s
        for ax in (0, 1): Z = np.apply_along_axis(lambda v: np.convolve(np.pad(v, pad, mode="edge"), k, "valid"), ax, Z)
        return Z
    ss = lambda x, a_, b2: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a_) / (b2 - a_), 0, 1)); E = np.sqrt((TH / A0) ** 2 + ((PH - PC) / P0) ** 2); M = (1 - ss(E, .66, .95)) * (1 - ss(PH, .56, .80)); soft, flat = blur(RC, 12), blur(RC, 40); dip = lambda a_, b_2, sa, sb: np.exp(-(((TH - a_) / sa) ** 2 + ((PH - b_2) / sb) ** 2) ** 1.4)
    rho = np.sqrt(TH ** 2 + (PH / 1.15) ** 2); veil = soft * .14 + flat * .86; pull = np.sin(TH * 34 + 1.6 * np.sin(PH * 5 + 1) + 2.2 * np.sin(TH * 7)) * ss(PH, -.45, .35) * (1 - ss(abs(TH), .45, .8))
    drain = flat - .004 + .0007 * pull   # the skin is sucked flat onto a skull that screams
    caves = .020 * (dip(-.43, .20, .27, .22) + dip(.43, .20, .27, .22)) + .034 * dip(0, -.56, .25, .28)   # straight back, not towards the middle of the head: that lifted the lower lip over the open mouth
    pts = lambda Z, H=np.zeros(TH.shape): (np.array(c) + D3 * ((R0 + .0005) * (1 - M) + Z * M)[..., None] - np.stack([H * 0, H, H * 0], -1)).reshape(-1, 3); idx = np.arange(NX * NY).reshape(NY, NX); F4 = [(int(idx[i, j]), int(idx[i, j + 1]), int(idx[i + 1, j + 1]), int(idx[i + 1, j])) for i in range(NY - 1) for j in range(NX - 1) if E[i, j] < .99]
    mm = bpy.data.meshes.new("me_blank"); mm.from_pydata(pts(veil).tolist(), [], F4); mm.polygons.foreach_set("use_smooth", [True] * len(F4)); f = link(bpy.data.objects.new("me_blank", mm)); m = plain("noface", (.50, .345, .27), .46); nt = m.node_tree; bs = nt.nodes["Principled BSDF"]; bs.inputs["Subsurface Weight"].default_value = .18; bs.inputs["Subsurface Radius"].default_value = (.012, .005, .003); tn = nd(nt, "TexNoise", Scale=900., Detail=3.); tc = nd(nt, "TexCoord"); nt.links.new(tc.outputs["Object"], tn.inputs["Vector"]); bp = nd(nt, "Bump", Strength=.10, Distance=.0006); nt.links.new(tn.outputs[0], bp.inputs["Height"]); nt.links.new(bp.outputs[0], bs.inputs["Normal"]); mm.materials.append(m); me.materials.clear(); me.materials.append(m); me.polygons.foreach_set("material_index", [0] * len(me.polygons)); at = mm.attributes.new("hollow", "FLOAT", "POINT"); at.data.foreach_set("value", ss(dip(-.43, .19, .27, .22) + dip(.43, .19, .27, .22) + dip(0, -.57, .26, .30), .10, .70).astype(np.float32).ravel()); ra = nd(nt, "Attribute"); ra.attribute_name = "hollow"; dk = nd(nt, "Math", op="MULTIPLY", i1=0.); nt.links.new(ra.outputs["Fac"], dk.inputs[0]); mx = nd(nt, "Mix", dt="RGBA"); mx.inputs[6].default_value = (.50, .345, .27, 1); mx.inputs[7].default_value = (.004, .002, .002, 1); nt.links.new(dk.outputs[0], mx.inputs[0]); nt.links.new(mx.outputs[2], bs.inputs["Base Color"])
    f.shape_key_add(name="Basis"); K = f.shape_key_add(name="drain"); K.data.foreach_set("co", pts(drain, caves).astype(np.float32).ravel()); g = lambda t: .12 + .88 * ease(t, t0, t1)
    for fr_ in fr(n): K.value = g(fr_ / FPS); K.keyframe_insert("value", frame=fr_); dk.inputs[1].default_value = .97 * ease(fr_ / FPS, t0, t1); dk.inputs[1].keyframe_insert("default_value", frame=fr_)
    bm = bmesh.new(); bm.from_mesh(me); cut = []   # the real face goes, from ear to ear and from the hairline to the chin
    for p in bm.faces:
        q = p.calc_center_median() - c; l = q.length; th, ph = math.atan2(q.x, q.y), math.asin(max(-1, min(1, q.z / max(l, 1e-6))))
        if (th / A0) ** 2 + ((ph - PC) / P0) ** 2 < .90 ** 2 and q.y > -.02: cut.append(p)
    bmesh.ops.delete(bm, geom=cut, context="FACES"); bm.to_mesh(me); bm.free(); bpy.context.view_layer.update()
    for x in bpy.data.objects:   # teeth, tongue and eyes of the model stay out of the hollows
        if x.type == "MESH" and x.name.startswith("me_") and x.name not in ("me_head", "me_blank", "me_cap") and not x.name.startswith(("me_coat", "me_snap", "me_placket", "me_stop", "me_tip")):
            q = sum((x.matrix_world @ V(b9) for b9 in x.bound_box), V()) / 8; near = (q - c).length < .10; x.hide_render = x.hide_render or near; print("INFO part", x.name, tuple(round(y, 3) for y in q), "hidden" if x.hide_render else "", flush=True)
    R = random.Random(21); cu = bpy.data.curves.new("me_threads", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 1.; cu.bevel_resolution = 1; cu.bevel_factor_mapping_end = "SPLINE"; Q = pts(drain, caves).reshape(NY, NX, 3); rim = c + fw * .150 + up * .205
    for _ in range(30):
        u_, v_ = R.choice(((-.43, .20), (.43, .20), (-.43, .20), (.43, .20), (0, -.56))); a9 = R.uniform(0, 6.283); i = int(np.argmin(abs(PH[:, 0] - v_ - .22 * math.sin(a9)))); j = int(np.argmin(abs(TH[0] - u_ - .22 * math.cos(a9))))   # out of the two hollows and the mouth
        p = V(Q[i, j]); s1, s2 = R.uniform(-1, 1), R.uniform(-1, 1); C = (p, p + fw * R.uniform(.05, .08) + up * .02 + sd * .02 * s1, rim + sd * (.075 * s1) + fw * .03 * s2, mouth + q0 * .10 + sd * .03 * s2, mouth + V((R.gauss(0, .008), R.gauss(0, .008), R.gauss(0, .006)))); k = 34; sp = cu.splines.new("NURBS"); sp.points.add(k - 1); sp.use_endpoint_u = True; sp.order_u = 3; w0 = R.uniform(.00022, .00050) if R.random() < .85 else R.uniform(.0006, .0009); ck = R.randrange(40)
        for i in range(k):
            x = i / (k - 1); L_ = list(C)
            while len(L_) > 1: L_ = [L_[j_].lerp(L_[j_ + 1], x) for j_ in range(len(L_) - 1)]
            z = L_[0] + V((noise.noise((x * 3.2, ck, 1)), noise.noise((x * 3.2, ck, 5)), noise.noise((x * 3.2, ck, 9)))) * .055 * math.sin(math.pi * x); sp.points[i].co = (*z, 1); sp.points[i].radius = w0 * (.35 + .65 * math.sin(math.pi * min(1, x * 1.05 + .12)))
    tm_ = bpy.data.materials.new("threads"); tm_.use_nodes = True; nt = tm_.node_tree; nt.nodes.clear(); out = nd(nt, "OutputMaterial"); tr = nd(nt, "BsdfTransparent"); em = nd(nt, "Emission", Color=(.95, .74, .62, 1), Strength=.20); mx = nd(nt, "MixShader"); tc = nd(nt, "TexCoord"); mp = nd(nt, "Mapping"); nt.links.new(tc.outputs["Object"], mp.inputs[0]); no = nd(nt, "TexNoise", Scale=26., Detail=2.); nt.links.new(mp.outputs[0], no.inputs["Vector"]); nt.links.new(ramp(nt, no.outputs[0], .34, .62, .10, .75), mx.inputs[0]); nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(em.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], out.inputs[0])
    for t in (0, n / FPS): mp.inputs["Location"].default_value = (0, 0, -.30 * t); mp.inputs["Location"].keyframe_insert("default_value", frame=t * FPS)
    linear(nt); cu.materials.append(tm_); w_ = link(bpy.data.objects.new("me_threads", cu))
    for fr_ in fr(n): cu.bevel_factor_end = ease(fr_ / FPS, t0 - .1, t1 - .2); cu.keyframe_insert("bevel_factor_end", frame=fr_)
    a_ = area("facelight", tuple(c + fw * .42 + sd * .26 - up * .16), .12, .45, (.80, .92, 1.), tuple(c), .12); a_.visible_camera = a_.visible_glossy = False   # faint, from the side: shows how the skin caves in
    for x in (h, f, w_): x.visible_camera = x.visible_shadow = x.visible_diffuse = False
    print("INFO noface", tuple(round(x, 3) for x in c), "mouth", tuple(round(x, 3) for x in mouth), "face r", R0.min().round(3), R0.max().round(3), "cut", len(cut), flush=True)
def oth4():
    """We only see it in the steel: yellow is us, black stands right behind us."""
    n = N("oth4"); br = w("oth4", "breathe"); M, E = closed_car("93", .62, HEAVY, n=n); me = her("me", (-.16, -.88, 0), math.pi, L=HANG, R=HANG, coat="herm"); [setattr(o, a, False) for o in bpy.data.objects if o.name.startswith("me") and o.type == "MESH" for a in ("visible_camera", "visible_shadow", "visible_diffuse")]; in_mirror(me); r, objs = tall_one(n, (.21, -1.35, 0), math.pi + .80, lambda t: .2 + .78 * ease(t, .5, br + 1.4), "tallb", wet=True)
    for o in objs:
        if o.type in ("MESH", "CURVE"): o.visible_camera = o.visible_shadow = o.visible_diffuse = False
    no_face(me, r, n, br + .45, br + 1.75); mirror_doors(.012)
    lamp(E, n, lambda t: 1 - .45 * ease(t, br - .2, br + .9)); film(n, exposure=.60); world(); shoot(n, lambda t: (-.155, -.92 + .10 * ease(t, 0, br + 1), 1.55), lambda t: mix((-.02, 0, 1.52), (-.075, .85, 1.50), ease(t, .2, br + 1.5)), lens=lambda t: 29 + 16 * ease(t, .2, br + 1.6), amp=.55, seed=63, fstop=11, focus=lambda t: 1.80)

# ---------- FRANK ----------
def frank_set(n, opened=1., at=lambda t: V((.12, 1.95, 0)), gait=lambda t: None, light=.35, ex=.45, beam=lambda t: 1., torch_up=1., num="72", L=((.34, -.60, -.55), (-.02, -1., .06)), R_=((.10, -.72, -.10), (-.22, -.80, .62))):
    M, E = closed_car(num, light, HEAVY, n=n, opened=opened, note=True); corridor(M, 12., power=.34, warm=(1., .55, .24)); r = stand("frank", (0, 0, 0), .06, L, R_, cap=True, **FOLK[0]); bpy.context.view_layer.update();
    for o in r.children:
        if o.name.startswith(("Cylinder", "capbadge")): o.location.z -= .020; o.location.y += .004
    bpy.context.view_layer.update(); b0 = set(bpy.data.objects)
    c = sum((r.matrix_world @ r.pose.bones[f"finger{i}-1.R"].head for i in range(2, 6)), V()) / 4; d = (V((0, -3.1, 1.66)) - c).normalized().lerp(V((-.1, -.5, -1)).normalized(), 1 - torch_up).normalized(); q = tuple(d.to_track_quat("Z", "Y").to_euler()); bk = plain("torchbody", (.02, .02, .022), .35, .3); cyl("torch", .017, .17, tuple(c - d * .02), bk, q); cyl("torchhead", .029, .055, tuple(c + d * .085), bk, q); lens = plain("torchlens", (1., .93, .80), .4, 0, 420.); cyl("torchlens", .025, .004, tuple(c + d * .114), lens, q, bevel=0)
    s = bpy.data.lights.new("beam", "SPOT"); s.energy = 520; s.color = (1., .92, .78); s.spot_size = .9; s.spot_blend = .8; s.shadow_soft_size = .02; o = link(bpy.data.objects.new("beam", s)); o.location = c + d * .13; o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler(); bpy.context.view_layer.update()
    for x in new_since(b0): x.parent = r; x.matrix_parent_inverse = r.matrix_world.inverted()
    e = lens.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    for f in fr(n): t = f / FPS; k = beam(t); s.energy = 520 * k; s.keyframe_insert("energy", frame=f); e.default_value = 420 * k; e.keyframe_insert("default_value", frame=f); g = gait(t); key(r, f, location=at(t) + V((.010 * math.sin(t * 2.1), 0, 0 if g is None else -.014 * abs(math.sin(g)))), rotation_euler=Euler((0, 0, .06 + .03 * math.sin(t * 1.7))))
    def legs(t):
        g = gait(t)
        for q_, p, x in (("L", 0., 1), ("R", math.pi, -1)): a, k = (0., 0.) if g is None else (math.sin(g + p), max(0., math.cos(g + p))); P.point(r, f"upperleg01.{q_}", (x * .035, -.36 * a, -1)); P.point(r, f"lowerleg01.{q_}", (x * .01, -.36 * a + .6 * k + .03, -1)); P.point(r, f"foot.{q_}", (x * .12, -.95, -.30))
    animate(r, n, legs, ("upperleg", "lowerleg", "foot"), step=2); murk(12., .070, (1., .92, .82), .0); film(n, exposure=ex); world(); return M, E, r
def frank1():
    n = N("frank1"); f0 = w("frank1", "frank"); M, E, r = frank_set(n, lambda t: ease(t, 0, 1.1), lambda t: V((.12, 3.9 - 1.5 * ease(t, f0 - .3, f0 + 1.9), 0)), lambda t: 6.283 * .8 * t if f0 - .3 < t < f0 + 1.7 else None, beam=lambda t: .02 + .98 * ease(t, f0 - .25, f0)); shoot(n, lambda t: (0, -1.40 + .20 * ease(t, .4, 2), 1.55), lambda t: (.05, 2.2, 1.45), lens=21, seed=23, fstop=4.5, focus=lambda t: 4.4)
def frank2():
    n = N("frank2"); g0, i0 = w("frank2", "get"), w("frank2", "i"); M, E, r = frank_set(n, at=lambda t: V((.12, 2.4 - 1.05 * ease(t, g0 - .4, g0 + 1.3), 0)), gait=lambda t: 6.283 * .85 * t if g0 - .4 < t < g0 + 1.2 else None); lk = lambda t: ease(t, i0 - .1, i0 + .4); shoot(n, lambda t: (0, -1.12 - .22 * ease(t, g0, g0 + 1.2), 1.55), lambda t: V((.05, 1.6, 1.42)), lens=lambda t: 22 + 3 * lk(t), seed=25, fstop=4.5, focus=lambda t: 3.2 - .8 * ease(t, g0, g0 + 1.3))
def grip(r, s, T, want=(0, 0, -1), pole=(0, .35, -1), curl=1.):
    """Own arm of a figure: puts the grip of hand s on the world point T, palm towards `want`, curl 0 = open, 1 = closed."""
    X = r.matrix_world; inv = X.inverted(); T = inv @ V(T); R3 = inv.to_3x3(); want = (R3 @ V(want)).normalized(); pole = (R3 @ V(pole)).normalized(); pb = r.pose.bones; b = lambda n: pb[f"{n}.{s}"]; sg = 1 if s == "R" else -1; ang, thumb, spread = HL.HANDS["hook"]
    PRE_ = tuple(f"{n}.{s}" for n in ("upperarm01", "upperarm02", "lowerarm01", "lowerarm02", "wrist")) + tuple(f"finger{i}-{j}.{s}" for i in range(1, 6) for j in (1, 2, 3)); W_ = T.copy()
    def frame(): f = (b("finger3-1").head - b("wrist").head).normalized(); a = b("finger2-1").head - b("finger5-1").head; a = (a - f * a.dot(f)).normalized(); return f, a, a.cross(f) * sg
    for it in range(4):
        pose_reset(r, PRE_); S = b("upperarm01").head.copy(); la = (b("lowerarm01").head - S).length; lb = (b("wrist").head - b("lowerarm01").head).length; d = W_ - S; L = min(d.length, (la + lb) * .985); d.normalize(); x = (la * la - lb * lb + L * L) / (2 * L); h = math.sqrt(max(0., la * la - x * x)); q = (pole - d * pole.dot(d)).normalized(); el = S + d * x + q * h; P.point(r, f"upperarm01.{s}", el - S); P.point(r, f"lowerarm01.{s}", S + d * L - b("lowerarm01").head); fd = (b("wrist").head - b("lowerarm01").head).normalized()
        c = frame()[0]; ax = c.cross(fd); ax.length > 1e-4 and P.bend(r, f"wrist.{s}", ax.normalized(), math.degrees(c.angle(fd)))
        f, a, m = frame(); w_ = (want - f * want.dot(f)).normalized(); roll = math.degrees(math.atan2(m.cross(w_).dot(f), m.dot(w_)))
        for bn, k in (("lowerarm01", .35), ("lowerarm02", .45)): P.bend(r, f"{bn}.{s}", fd, roll * k)
        f, a, m = frame(); w_ = (want - f * want.dot(f)).normalized(); P.bend(r, f"wrist.{s}", f, math.degrees(math.atan2(m.cross(w_).dot(f), m.dot(w_)))); f, a, m = frame()
        for i in range(2, 6):
            z = math.radians(spread * (3.2 - i) / 1.8); g = (f * math.cos(z) + a * math.sin(z)).normalized(); c = 0.
            for j in (1, 2, 3): c += ang[i - 2][j - 1] * (.25 + .75 * curl); P.point(r, f"finger{i}-{j}.{s}", Matrix.Rotation(math.radians(c * sg), 3, a) @ g)
        for j in (1, 2, 3): v = thumb[j - 1]; P.point(r, f"finger1-{j}.{s}", f * v[0] + a * v[1] + m * v[2])
        at = (b("finger2-1").head + b("finger3-1").head + b("finger4-1").head) / 3 + m * .014; W_ += T - at
    return PRE_, (X.to_3x3() @ (T - at)).length
def frank3():
    n = N("frank3"); b0, g0, p0 = w("frank3", "buzzing"), w("frank3", "grabs"), w("frank3", "pull"); s0, s1 = g0 - 1.15, g0 - .15; Y = lambda t: 1.15 - .73 * ease(t, s0, s1) + .10 * ease(t, p0, p0 + .3)
    M, E, r = frank_set(n, at=lambda t: V((.05, Y(t), 0)), gait=lambda t: 6.283 * (1.15 - Y(t)) / 1.2 + math.pi / 2 if s0 < t < s1 else None, light=.5, ex=.42, beam=lambda t: .42 - .30 * ease(t, s0, s1), L=DOWN, R_=((.12, -.40, -.75), (-.05, -.95, .15)))
    q, c, ax = my_arm("my", (-.30, .86, .16), (-.4, -.1, -1), "relax", (-.22, .95, .05)); hand_to(q, c, V((.03, -.07, 1.21))); q0 = q.location.copy(); bpy.context.view_layer.update(); f1, f2 = q.matrix_world @ q.pose.bones["lowerarm01.R"].head, q.matrix_world @ q.pose.bones["wrist.R"].head; spot = f1.lerp(f2, .76) + V((0, 0, .056))
    pull = lambda t: V((0, .10, -.02)) * ease(t, g0 + .10, g0 + .45) * (1 - ease(t, p0 - .05, p0 + .08)); yank = lambda t: V((.10, -.62, -.10)) * ease(t, p0, p0 + .22); up = lambda t: 1 - ease(t, b0 + .2, g0 - .35)
    move(q, n, lambda t: (q0 + V((.10, -.45, -.40)) * up(t) + pull(t) + yank(t), None)); sc = bpy.context.scene; far = []
    def reach(t):
        sc.frame_set(round(t * FPS)); k = ease(t, s0 + .35, g0 - .16); o = V((.16, .34, -.26)).lerp(V((.02, .16, .16)), k); T = spot + o * (1 - ease(t, g0 - .16, g0 + .04)) + pull(t) + V((.04, .16, .06)) * ease(t, p0, p0 + .25); T.y = max(T.y, Y(t) - .62); far.append(round(grip(r, "L", T, curl=ease(t, g0 - .04, g0 + .10) * (1 - .8 * ease(t, p0, p0 + .15)))[1], 3))
    animate(r, n, reach, tuple(f"{b}.L" for b in ("upperarm01", "upperarm02", "lowerarm01", "lowerarm02", "wrist")) + tuple(f"finger{i}-{j}.L" for i in range(1, 6) for j in (1, 2, 3)), step=2); print("HAND frank misses by", far[::4], flush=True)
    shoot(n, lambda t: V((-.02, -1.02 + .17 * ease(t, s0, g0), 1.56)) + pull(t) * .5 + V((0, -.24, 0)) * ease(t, p0, p0 + .3), lambda t: mix((.05, 1.0, 1.45), (.07, .10, 1.32), ease(t, g0 - .55, g0 - .05)) + V((0, .4, .14)) * ease(t, p0 + .1, p0 + .5), lens=23, amp=1.5, seed=27, fstop=5, focus=lambda t: 2.1 - 1.35 * ease(t, g0 - .5, g0) + .75 * ease(t, p0 + .1, p0 + .5))
def frank4():
    n = N("frank4"); c0, s0, l0 = w("frank4", "close"), w("frank4", "screaming"), w("frank4", "lifts"); M, E, r = frank_set(n, lambda t: 1 - ease(t, c0 - .45, c0 + .75), lambda t: V((.10, 1.35 - .42 * ease(t, 0, c0 + .5), 0)), lambda t: 6.283 * t if t < c0 + .4 else None, light=.5); hits = [s0 + .05, s0 + .42, s0 + .80]; J = lambda t: sum(jolt(t, h, .008, 14, 60) for h in hits); me_reflected(y=-1.4); lamp(E, n, lambda t: 1 - .3 * ease(t, l0 - .1, l0 + .1) * (1 - ease(t, l0 + .3, l0 + .6)))
    shoot(n, lambda t: V((0, -1.30 + J(t), 1.55 - .035 * ease(t, l0 - .05, l0 + .2) * (1 - ease(t, l0 + .3, l0 + .8)))), lambda t: V((.03, 1, 1.46 + 3 * J(t) + .22 * ease(t, l0 - .3, l0 + .4))), lens=22, seed=29, fstop=5, focus=lambda t: 2.4 - 1.0 * ease(t, c0, c0 + .7))
def load3(): t = w("load3", "130"); lcd_shot("load3", [(0, "118 kg", "260 lb"), (max(.10, t - .02), "91 kg", "201 lb"), (t + .12, "59 kg", "130 lb")], .85, push=.08)

# ---------- TURN ----------
def phone_shot(name, img, n=None, ex=.5, bright=1.25, up=None):
    n = n or N(name); M, E = closed_car("72" if name != "vm" else "8", .8, n=n); me_reflected(y=-1.2); film(n, exposure=ex); world(); return n, phone_hand(n, img, V((0, -1.36, 1.55)), bright, up)
def phone_hand(n, img, eye, bright=1.25, up=None):
    r, c, ax = my_arm("my", (-.30, .72, .42), (-.07, -.45, .16), "phone", (-.25, .35, .9), .25); at = eye + V((.035, .335, -.105)); r0 = hand_to(r, c, at); bpy.context.view_layer.update(); ph = phone(img, 1., strength=bright); ph.scale = (1.10, 1.06, 1.); bpy.data.materials["screen"].node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = .10; p0 = hold_phone(r, at, ax, ph, eye) + ax[1] * .010; bpy.context.view_layer.update(); top = p0 + ph.matrix_world.to_3x3() @ V((.013, .061, .008)); up = up or (lambda t: ease(t, .05, .6))
    for f in fr(n): o = V((.05, -.10, -.32)) * (1 - up(f / FPS)); key(r, f, location=r0 + o); key(ph, f, location=p0 + o)
    return p0 + V((0, 0, .012)), top
def calls(): n, (p, top) = phone_shot("calls", "s8_calls.png"); m = w("calls", "missed"); shoot(n, lambda t: mix((0, -1.36, 1.55), (.012, -1.325, 1.54), ease(t, .4, m + 1)), lambda t: mix((.05, -.2, 1.42), p, ease(t, 0, .5)), lens=lambda t: 26 + 4 * ease(t, .4, m), amp=.6, seed=65, fstop=5)
def nosig(): n, (p, top) = phone_shot("nosig", "s8_calls.png", up=lambda t: 1.); s = w("nosig", "signal"); shoot(n, lambda t: mix((.012, -1.325, 1.54), (.030, -1.235, 1.535), ease(t, 0, s + .3)), lambda t: mix(p, top, ease(t, 0, s)), lens=lambda t: 30 + 14 * ease(t, 0, s + .2) - 12 * ease(t, s + 1.2, s + 2), amp=.45, seed=66, fstop=6)
def turn1():
    """The same hallway, as it really was: he is scared for us, and it walks away behind him."""
    n = N("turn1"); D = CU["turn1"]["dur"]; r2, f0 = w("turn1", "real"), w("turn1", "frank"); M, E, r = frank_set(n, at=lambda t: V((.22, 1.75, 0)), torch_up=.0, beam=lambda t: .55, ex=.75, light=.45, L=((.20, -.35, -.80), (-.10, -.85, .20)), R_=((.12, -.25, -.90), (-.05, -.80, -.45))); [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.name.startswith("h_floor")]; prints8(M, [(.10 * (-1) ** i - .26, .30 + .42 * i, (-1) ** i) for i in range(9)], [-1] * 9, n); murks = [o for o in bpy.data.objects if o.name.startswith("murk")]; [bpy.data.objects.remove(o) for o in murks]
    q, objs = tall_one(n, (-.30, 0, 0), math.pi, lambda t: .10); z = [o for o in objs if o.parent is None]; e = link(bpy.data.objects.new("walker", None)); [setattr(o, "parent", e) for o in z]; move(e, n, lambda t: (V((0, 2.75 + .55 * t, .012 * abs(math.sin(t * 3.4)))), None)); a = area("face", (-.35, .35, 1.75), .5, 14, (1., .72, .48), (.2, 1.7, 1.55)); a.visible_camera = a.visible_glossy = False
    shoot(n, lambda t: (0, -1.05 + .16 * ease(t, 0, D), 1.55), lambda t: mix((.12, 2, 1.40), (-.05, 2.6, 1.42), ease(t, r2, D)), lens=lambda t: 23 + 6 * ease(t, 0, D), seed=67, fstop=6, focus=lambda t: 2.8 + .8 * ease(t, r2 + .4, f0 + .6))
def turn2():
    """The note again. Its fingers fit the marks."""
    n = N("turn2"); D = CU["turn2"]["dur"]; th, so, ins = w("turn2", "thing"), w("turn2", "so"), w("turn2", "instead"); a, b = th - .32, so - .10; M, E = closed_car("8", .9, n=n); fl = dips(a, b, d=.18, low=0.); lamp(E, n, lambda t: fl(t) * (.55 if a < t < b else .9)); film(n, exposure=.5); world(); bone = dict(gender=1., age=.75, muscle=.25, weight=.05, height=1., skin="middleage_caucasian_male", clothes=())
    r, c, ax = arm("tb", (-1, .16, .16), (.05, 1, .05), "reach", (-1, .10, .02), 1.2, who=bone); r.scale = (1.06, 1.06, 1.06); sk = F.plain("clawskin", (.050, .046, .043), .42); [(o.data.materials.clear(), o.data.materials.append(sk), [setattr(p, "material_index", 0) for p in o.data.polygons]) for o in bpy.data.objects if o.name.startswith("tb") and o.type == "MESH"]; yellow(m=named(cloth("t", (.040, .034, .032), .05), "tcoat2"), fat=.014); bpy.context.view_layer.update()
    [setattr(r.pose.bones[f"finger{i}-1.R"], "scale", (.80, 1.42, .80)) for i in range(2, 6)]; bpy.context.view_layer.update(); nt, _, bs = nodes(sk); nn = nd(nt, "TexNoise", Scale=55., Detail=8.); bp = nd(nt, "Bump", Strength=.6, Distance=.002); nt.links.new(nn.outputs[0], bp.inputs["Height"]); nt.links.new(bp.outputs[0], bs.inputs["Normal"])
    tips = [r.matrix_world @ r.pose.bones[f"finger{i}-3.R"].tail for i in (2, 3, 4)]; mk = [V((-.622 + x, -.014, 1.52 + z)) for x, z in ((.075, -.018), (.079, .009), (.074, .033))]; r0 = r.location + sum(mk, V()) / 3 - sum(tips, V()) / 3; r0.y = r.location.y + min(-.012 - t.y for t in tips); move(r, n, lambda t: (r0 + V((.012, 0, 0)) * math.sin(t * 1.3), None)); show([o for o in bpy.data.objects if o.name.startswith(("tb", "own_"))], a, b)
    shoot(n, lambda t: mix((-.42, -.62, 1.55), (-.565, -.300, 1.535), ease(t, 0, D)), lambda t: mix((-.622, 0, 1.52), (-.570, 0, 1.528), ease(t, a, D)), lens=lambda t: 29 + 7 * ease(t, 0, D), amp=.7, seed=69, fstop=5, focus=lambda t: .66 - .33 * ease(t, 0, D))

# ---------- FALL ----------
def drop():
    n = N("drop"); d0, k0, s7 = w("drop", "drops"), w("drop", "keys"), w("drop", "7"); c = [w("drop", x) for x in ("51", "26", "12")]; seq = [(0, "72"), (d0 + .15, "68"), (d0 + .30, "60")] + [(c[0], "51"), (c[0] + .3, "44"), (c[0] + .55, "35"), (c[1], "26"), (c[1] + .4, "19"), (c[2], "12"), (c[2] + .5, "11"), (c[2] + 1.0, "10"), (c[2] + 1.6, "9"), (s7 - .45, "8"), (s7, "7")]; M, E = closed_car("72", .85, n=n, note=False, up=False); nums(E, sorted(seq)); lamp(E, n, dips(d0 + .05, d0 + .75, c[1] - .1, c[2] - .1, s7 - .02, d=.13, low=.12)); g = lambda t: ease(t, d0, d0 + 1.0); land = lambda t: ease(t, s7 - .02, s7 + .10)
    k = ball_keys(M); k.scale = (1.35,) * 3; move(k, n, lambda t: (mix((.16, -.98, .95), (.030, -1.135, 1.560), ease(t, d0 + .1, k0 + .5)) + V((.01 * math.sin(t * 2), 0, .012 * math.sin(t * 1.7) - 1.3 * land(t))), Euler((.4 + .55 * t, .3 * math.sin(t * 1.3), .6 + .45 * t)))); ph = phone("s8_calls.png", 1., strength=.9); ph.rotation_mode = "XYZ"; move(ph, n, lambda t: (mix((-.35, -.75, .9), (-.24, -.62, 1.80), ease(t, d0 + .2, k0 + 1.4)) - V((0, 0, 1.6)) * land(t), Euler((1.1 + .5 * t, .2 + .35 * t, .3 * t)))); no = note_paper((0, 0, 0)); move(no, n, lambda t: (mix((-.622, -.02, 1.52), (.34, -.45, 1.72), ease(t, d0, k0 + 1.6)) - V((0, 0, 1.4)) * land(t), Euler((.6 * t, .4 * t + .3 * math.sin(t), .5 * t))))
    me_reflected(); film(n, exposure=.40); world(); sh = lambda t: .0035 * g(t) * (1 - land(t)); shoot(n, lambda t: V((sh(t) * math.sin(t * 61), -1.45 + sh(t) * math.cos(t * 47), 1.55 + .085 * g(t) * (1 - land(t)) + sh(t) * math.sin(t * 53) - .13 * land(t) + .10 * ease(t, s7 + .15, s7 + .6))), lambda t: V((.02, 0, 1.95 - .30 * ease(t, k0 - .6, k0 + .1) + .30 * ease(t, s7 - .6, s7 - .1) - .25 * land(t) + .2 * ease(t, s7 + .15, s7 + .6))), roll=0, lens=21, amp=1.6, seed=71, fstop=4.5, focus=lambda t: 1.6 - 1.29 * ease(t, k0 - .5, k0 + .1) + 1.29 * ease(t, s7 - .7, s7 - .2))
def door():
    n = N("door"); r0 = w("door", "run"); d0, al = w("door", "doors"), w("door", "almost"); LL = 6.6; M, E = closed_car("7", .8, n=n, opened=lambda t: ease(t, d0, d0 + 1.2), note=False); corridor(M, LL, power=.85, warm=(1., .66, .38), n0=701); [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.name.startswith("h_end")]; HL.wall_door(dict(M, wall=M["paper"], white=M["white"]), LL, -.98, .98, 0, H=2.5, W=.86, m=M["paper"], sk=False); door_set(dict(white=M["white"], brass=M["brass"]), (0, LL, 0), 0, 0, W=.86, paint=plain("mydoor", (.030, .075, .085), .28)); t = text("707", .070, (0, LL - .012, 1.62), (math.pi / 2, 0, 0), M["brass"], "CENTER"); t.data.extrude = .002; box("behind", (1.2, .02, 2.3), (0, LL + .3, 1.1), M["gap"], 0)
    m = surface("dirty_carpet", .35, 1.4, tint=(.75, .55, .30), world=True); box("mat", (.74, .44, .018), (0, LL - .42, .009), m, .006); x = text("HOME", .15, (0, LL - .475, .0195), (0, 0, 0), M["gap"], "CENTER"); model("rubber_boots", (-.72, LL - .28, 0), .2, .85); model("potted_plant_02", (.70, LL - .42, 0), .8, .72); D = CU["door"]["dur"]; go = lambda s: max(0., s - r0 + .05); film(n, exposure=.45); world()
    shoot(n, lambda s: V((0, -1.45 + .55 * ease(s, d0 + .8, al) - .10 * ease(s, al, al + .8) + min(5.9, 1.9 * go(s) + 3.3 * go(s) ** 2), 1.55)), lambda s: mix((0, LL, 1.30), (0, LL - .3, .55), ease(s, w("door", "doormat") - .3, w("door", "doormat") + .1) * (1 - ease(s, w("door", "door") - .1, w("door", "door") + .3))) if s < al else V((0, LL + 1, 1.22)), lens=lambda s: 22 + 7 * ease(s, d0 + .8, al) - 7 * ease(s, r0 - .1, r0 + .3), walk=lambda s: ease(s, r0 - .1, r0 + .1) * 1.8, seed=73, fstop=7, focus=lambda s: max(1., 7.6 - 5.5 * ease(s, r0, D)))

# ---------- HOME ----------
def lock():
    n = N("lock"); t = w("lock", "lock"); film(n, exposure=.9); M = HL.mats(); H_ = HL.hall(M, locked=False); HL.lock_hand(n, H_["turn"], t + .05, t + .42, 0, 90, off=.7); yellow(); shoot(n, lambda s: HL.C_POS, lambda s: HL.C_LOOK, 30, -1, amp=.7, seed=75, fstop=5.6)
def home_set(n, sink=lambda t: 0., cells=True):
    """Her flat without the elevator in front of it. The city outside can sink."""
    M = M8(); before = set(bpy.data.objects); keep = F.elevator; F.elevator = lambda *a, **k: None; sh = F.shoot; F.shoot = lambda *a, **k: None; ct = F.city; towers = []; F.city = lambda M_: towers.extend(ct(M_))
    try: F.home(n)
    finally: F.elevator, F.shoot, F.city = keep, sh, ct
    e = link(bpy.data.objects.new("citymove", None)); R = random.Random(4)
    for i, o in enumerate(towers):
        if o.name.startswith("tower") or R.random() < .55: o.parent = e
    move(e, n, lambda t: (V((0, 0, -sink(t))), None)); steam(n, (.12, 2.32, HL.TB + .10 if hasattr(HL, "TB") else F.TB + .10)); film(n, exposure=.95)
    for o in bpy.data.objects:
        if o.name.startswith("ceilfill"): o.visible_glossy = False
        if o.name.startswith("wm") and o.dimensions.x > o.dimensions.z: o.scale.y *= .86
    return M
def steam(n, at):
    """Two thin curls over the coffee."""
    m = bpy.data.materials.new("steam"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); out = nd(nt, "OutputMaterial"); tr = nd(nt, "BsdfTransparent"); em = nd(nt, "Emission", Color=(1., .86, .70, 1), Strength=.55); mx = nd(nt, "MixShader"); tc = nd(nt, "TexCoord"); mp = nd(nt, "Mapping"); mp.inputs["Scale"].default_value = (3.2, 1., 1.3); nt.links.new(tc.outputs["UV"], mp.inputs[0]); no = nd(nt, "TexNoise", Scale=2.4, Detail=3., Distortion=1.2); nt.links.new(mp.outputs[0], no.inputs["Vector"]); s = nd(nt, "SeparateXYZ"); nt.links.new(tc.outputs["UV"], s.inputs[0]); a = ramp(nt, no.outputs[0], .50, .72, 0., .34)
    def sub(x, a_, b_): return ramp(nt, x, a_, b_)
    for f in (sub(s.outputs[0], 0., .35), sub(s.outputs[0], 1., .65), sub(s.outputs[1], 0., .12), sub(s.outputs[1], 1., .35)): q = nd(nt, "Math", op="MULTIPLY"); nt.links.new(a, q.inputs[0]); nt.links.new(f, q.inputs[1]); a = q.outputs[0]
    nt.links.new(a, mx.inputs[0]); nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(em.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], out.inputs[0])
    for t in (0, n / FPS): mp.inputs["Location"].default_value = (0, -.42 * t, .25 * t); mp.inputs["Location"].keyframe_insert("default_value", frame=t * FPS)
    linear(nt)
    for r in (0., 1.2): bpy.ops.mesh.primitive_plane_add(size=1, location=(at[0], at[1], at[2] + .10), rotation=(math.pi / 2, 0, r)); o = bpy.context.object; o.scale = (.10, .22, 1); o.data.materials.append(m); o.visible_shadow = False
def home1():
    n = N("home1"); D = CU["home1"]["dur"]; co, pl, cf, hm = w("home1", "couch"), w("home1", "plants"), w("home1", "coffee's"), w("home1", "home"); home_set(n); shoot(n, lambda t: mix(mix((0, .55, 1.55), (0, 1.15, 1.52), ease(t, 0, cf)), (.04, 1.62, 1.30), ease(t, cf - .3, cf + .6)) + V((0, -.35, .22)) * ease(t, hm - .2, hm + 1), lambda t: mix(mix(mix((0, 4, 1.0), (.75, 3.4, .75), ease(t, pl - .3, pl + .1)), (.12, 2.32, .40), ease(t, cf - .4, cf + .15)), (0, 4.2, 1.15), ease(t, hm - .3, hm + .5)), lens=lambda t: 21 + 9 * ease(t, cf - .3, cf + .5) - 8 * ease(t, hm - .3, hm + .7), walk=.4, seed=77, fstop=5.6, focus=lambda t: 3.2 - 2.0 * ease(t, cf - .3, cf + .3) + 2.2 * ease(t, hm - .3, hm + .4))
def vm(): n = N("vm"); home_set(n); eye = V((0, 1.25, 1.52)); p, top = phone_hand(n, "s8_vm.png", eye, 1.1); shoot(n, lambda t: eye, lambda t: mix((0, 4, .9), p, ease(t, 0, .45)), lens=30, amp=.6, seed=79, fstop=3.5)
def sit(n, t0, t1, at=(.30, 3.62), r=(.21, .19), deep=.060):
    """The seat gives way, as if somebody sat down there."""
    for o in [q for q in bpy.data.objects if q.type == "MESH" and q.name.startswith("sofa_02")]:
        W_ = o.matrix_world; bm = bmesh.new(); bm.from_mesh(o.data); near = lambda c: abs(c.x - at[0]) < .5 and abs(c.y - at[1]) < .5 and .15 < c.z < .60; bmesh.ops.subdivide_edges(bm, edges=[g for g in bm.edges if all(near(W_ @ v.co) for v in g.verts)], cuts=1, use_grid_fill=True); bm.to_mesh(o.data); o.shape_key_add(name="Basis"); k = o.shape_key_add(name="sat"); R3 = W_.to_3x3().inverted(); cnt = 0
        for v in o.data.vertices:
            c = W_ @ v.co; g = math.exp(-((c.x - at[0]) / r[0]) ** 2 - ((c.y - at[1]) / r[1]) ** 2) * ease(c.z, .20, .36) * (1 - ease(c.z, .52, .62))
            if g > .02: k.data[v.index].co = v.co + R3 @ V((0, 0, -deep * g)); cnt += 1
        print("INFO seat", o.name, len(o.data.vertices), "moved", cnt, "top", round(max((W_ @ v.co).z for v in o.data.vertices), 2), flush=True)
        for f in fr(n): t = f / FPS; k.value = ease(t, t0, t1) * (1 + .06 * math.sin(t * 1.9)); k.keyframe_insert("value", frame=f)
def couch():
    n = N("couch"); D = CU["couch"]["dur"]; l0 = w("couch", "look"); home_set(n); bpy.context.view_layer.update(); sit(n, w("couch", "couch") - .3, w("couch", "couch") + 1.5); shoot(n, lambda t: mix((0, 1.15, 1.50), (.10, 2.12, 1.14), ease(t, .6, D)), lambda t: (.14 * ease(t, 2.5, l0), 3.8, .62 - .10 * ease(t, 2.5, l0)), lens=lambda t: 24 + 12 * ease(t, .4, D), amp=.6, seed=81, fstop=4.5, focus=lambda t: 2.7 - .9 * ease(t, .6, D))
def end2():
    n = N("end2"); D = CU["end2"]["dur"]; s0, u0 = w("end2", "sinking"), w("end2", "going"); home_set(n, lambda t: 1.1 * t + .55 * max(0., t - s0) ** 2); shoot(n, lambda t: mix((.05, 2.75, 1.52), (.0, 4.05, 1.50), ease(t, .1, u0)), lambda t: mix((0, 8, 1.45), (0, 12, .4), ease(t, s0, u0)) + V((0, 0, 1.6)) * ease(t, u0 - .2, D), lens=lambda t: 24 - 3 * ease(t, 1, u0), seed=83, fstop=8, focus=lambda t: 6.)
def end3():
    """Her own front door, from inside. Over it, a number."""
    n = N("end3"); D = CU["end3"]["dur"]; e0 = w("end3", "8"); lt = w("end3", "little"); film(n, exposure=.85); M = HL.mats(); H_ = HL.hall(M, locked=True); z = 2.24; s2 = brushed("steel_door", (.56, .57, .59), .30, .45); box("d_frame", (.44, .030, .185), (0, -.135, z), s2, .005); box("d_glass", (.39, .004, .142), (0, -.152, z), plain("dglass", (.006, .005, .005), .08), .002); off = digits(" ", .098, (.0, -.156, z)); show([off], 0, e0); on = digits("8", .098, (.0, -.156, z)); show([on], e0)
    g = bpy.data.lights.new("numglow", "AREA"); g.shape = "RECTANGLE"; g.size = .3; g.size_y = .1; g.color = (1., .24, .04); o = link(bpy.data.objects.new("numglow", g)); o.location = (0, -.18, z); o.rotation_euler = (-math.pi / 2, 0, 0); o.visible_camera = o.visible_glossy = False; g2 = area("glowdown", (0, -.22, z - .10), .2, 0., (1., .24, .04), (0, -1.0, 0)); g2.visible_camera = g2.visible_glossy = False
    for f in fr(n): t = f / FPS; k = 0. if t < e0 else 1.; g.energy = 3. * k; g.keyframe_insert("energy", frame=f); g2.data.energy = 3.2 * k; g2.data.keyframe_insert("energy", frame=f)
    HL.lamp_curve(H_, n, lambda t: 1. if t < e0 - .42 else .0) if False else HL.lamp_curve(H_, n, lambda t: 1 - ease(t, e0 - .55, e0 - .20)); shoot(n, lambda t: (0, -2.35 + .75 * ease(t, .2, e0 + 1), 1.55), lambda t: (0, 0, 1.25 + .85 * ease(t, .2, lt + .6)), lens=lambda t: 24 + 9 * ease(t, .2, e0 + 1), amp=.7, seed=85, fstop=6, focus=lambda t: 2.3 - .6 * ease(t, .2, e0 + 1))

if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]; reset(); sc = cycles(pct=int(a[2]), samples=int(a[3]), blur=True); globals()[a[0]](); spec = a[4] if len(a) > 4 else "all"; end = sc.frame_end
    if spec == "all": fr_ = list(range(0, end + 1))
    elif spec[0] == "c": fr_ = sorted({round(end * (i + .5) / int(spec[1:])) for i in range(int(spec[1:]))})   # c3 = three pictures, spread over the shot
    else: fr_ = [int(x) for x in spec.split(",")] if "-" not in spec else list(range(int(spec.split("-")[0]), int(spec.split("-")[1]) + 1))
    os.makedirs(a[1], exist_ok=True)
    for f in [min(f, end) for f in fr_]:
        out = os.path.join(os.path.abspath(a[1]), f"{f:04d}.png")
        if os.path.exists(out): continue
        t0 = time.time(); sc.frame_set(f); sc.render.filepath = out; bpy.ops.render.render(write_still=True); print(f"FRAME {f} {time.time() - t0:.0f}s", flush=True)
