"""hallway-light: Reddit horror as a photoreal POV film. blender -b -P blender/hallway_light.py -- <shot> <out dir> <pct> <samples> [frames]
Plan: videos/hallway-light/storyboard.md. The front door is y=0, the hall runs to y=-4.9, x to the right when facing the door. Never run on the Mac."""
import math, os, random, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Euler, Matrix, Vector, noise
import people as P
from pov_kit import *

FPS = int(os.environ.get("FPS", 24))
# length of every shot in seconds, cut to the voice
DUR = dict(lock1=2.55, lock2=2.50, alone=1.90, bags=2.80, dark1=7.40, tucked=5.35, open1=4.15, note=5.25, trash=1.35, photo=2.60, asleep=2.45, charger=7.10, compare=4.95, laundry=2.05, wedge=3.60, gap=8.65, four=24.40, open2=2.45, chair=3.25, search=2.90, sleepwalk=1.85, smith=6.25, inner=3.30, lockjob=1.40, glow=3.00, newkey=3.75, wrist=8.25, locked=13.85, dark2=2.60, remember=8.85, inner2=1.85, trips=6.80, inside=3.95, only=8.80, last=5.35)
def N(shot): return round(DUR.get(shot, .1) * FPS) + 4   # four spare frames for the cut
HER = dict(gender=0., age=.42, muscle=.4, weight=.4, height=.5, skin="young_caucasian_female", clothes=())
COP = dict(age=.55, muscle=.6, weight=.55, height=.62, skin="middleage_caucasian_male", clothes=("male_worksuit01", "shoes04"), hair="short04")
HIM = dict(age=.6, muscle=.55, weight=.55, height=.72, skin="middleage_caucasian_male", clothes=("male_casualsuit05", "shoes04"), hair="short02")

# ---------- copied from under_the_bed.py ----------
# Fingers as (knuckle, middle, end) joint angles from index to little finger; thumb as directions in the hand: along the fingers, to the thumb side, out of the palm.
HANDS = dict(
    pinch=(((48, 62, 30), (58, 74, 40), (62, 78, 42), (62, 76, 40)), ((.74, .30, .60), (.92, .02, .38), (.97, -.14, .16)), 0),   # key or lock turn between thumb and the side of the index finger
    hook=(((38, 58, 34), (42, 62, 36), (44, 62, 36), (46, 58, 34)), ((.80, .42, .42), (.90, .10, .42), (.90, -.10, .42)), 3),       # over a lever or the back of a chair
    phone=(((4, 12, 14), (4, 12, 16), (5, 14, 18), (8, 18, 24)), ((.50, .74, .45), (.60, .34, .72), (.66, -.30, .69)), 4),
    empty=(((20, 34, 18), (26, 40, 22), (32, 44, 24), (36, 46, 24)), ((.62, .66, .42), (.82, .32, .47), (.90, .10, .42)), 6),       # still curved around a phone that is gone
    relax=(((26, 38, 22), (36, 46, 26), (44, 50, 28), (50, 50, 28)), ((.78, .42, .46), (.90, .14, .42), (.93, .0, .36)), 1),
    hold=(((52, 64, 34), (56, 68, 36), (60, 68, 36), (62, 64, 34)), ((.72, .34, .60), (.84, -.10, .52), (.86, -.34, .36)), 0),       # loosely closed
    reach=(((4, 16, 8), (8, 20, 10), (13, 24, 12), (17, 26, 14)), ((.66, .70, .26), (.84, .46, .28), (.93, .26, .24)), 9))
def arm(name, reach, palm, pose="relax", hand=None, upper=.25, who=None, sleeve=True, elbow=None):
    """A right arm. reach = direction of the forearm, palm = where the palm faces, hand = direction of the hand (never more than 32 degrees off the forearm). → (rig, contact point, frame of the hand)"""
    b, r = P.human(name, **(who or HER), eyes=False); ang, thumb, spread = HANDS[pose]
    A = ["upperarm01.R", "upperarm02.R", "lowerarm01.R", "lowerarm02.R", "wrist.R"] + [f"metacarpal{i}.R" for i in range(1, 5)] + [f"finger{i}-{j}.R" for i in range(1, 6) for j in range(1, 4)]
    W = Matrix.Rotation(math.radians(180), 4, "Z"); inv = W.to_3x3().inverted(); pb = r.pose.bones; d = inv @ Vector(reach).normalized(); up = inv @ Vector((0, 0, 1)); h = inv @ Vector(hand or reach).normalized(); want = inv @ Vector(palm)
    if d.angle(h) > math.radians(32): h = d.slerp(h, math.radians(32) / d.angle(h))
    P.point(r, "upperarm01.R", inv @ Vector(elbow) if elbow else d * upper - up); P.point(r, "lowerarm01.R", d)
    along = lambda: (pb["finger3-1.R"].head - pb["wrist.R"].head).normalized()
    def straight():
        c = along(); x = c.cross(h)
        if x.length > 1e-4: P.bend(r, "wrist.R", x.normalized(), math.degrees(c.angle(h)))
    def frame():
        f = along(); a = pb["finger2-1.R"].head - pb["finger5-1.R"].head; a = (a - f * a.dot(f)).normalized(); return f, a, a.cross(f)   # fingers, thumb side, out of the palm
    def off():
        f, a, m = frame(); w = (want - f * want.dot(f)).normalized(); return math.degrees(math.atan2(m.cross(w).dot(f), m.dot(w)))
    straight(); roll = off()
    for bn, k in (("lowerarm01.R", .35), ("lowerarm02.R", .45)): P.bend(r, bn, d, roll * k)
    straight(); P.bend(r, "wrist.R", along(), off()); f, a, m = frame()
    print(f"HAND {name} {pose}: wrist {math.degrees(d.angle(f)):.0f} deg, forearm turned {roll:.0f}, left over {off():.0f}", flush=True)
    for i in range(2, 6):
        s = math.radians(spread * (3.2 - i) / 1.8); g = (f * math.cos(s) + a * math.sin(s)).normalized(); c = 0.
        for j in (1, 2, 3): c += ang[i - 2][j - 1]; P.point(r, f"finger{i}-{j}.R", Matrix.Rotation(math.radians(c), 3, a) @ g)
    for j in (1, 2, 3): v = thumb[j - 1]; P.point(r, f"finger1-{j}.R", f * v[0] + a * v[1] + m * v[2])
    r.matrix_world = W; bpy.context.view_layer.update(); P.keep_only([o for o in bpy.data.objects if o.name.startswith(name) and o.type == "MESH"], r, A); X = r.matrix_world; q = lambda i, j, k=1.: X @ pb[f"finger{i}-{j}.R"].head.lerp(pb[f"finger{i}-{j}.R"].tail, k); R = X.to_3x3(); fr = (R @ f, R @ a, R @ m)
    c = dict(pinch=lambda: (q(1, 3, .75) + q(2, 2, .55)) / 2, hook=lambda: (q(2, 1) + q(3, 1) + q(4, 1)) / 3 + fr[2] * .014, phone=lambda: q(3, 1, .25) + fr[2] * .024).get(pose, lambda: q(3, 1, .5))()
    if sleeve:
        s = sleeve_on(b, name, .76 if sleeve is True else sleeve); a0 = X @ pb["upperarm01.R"].head; a1 = X @ pb["upperarm02.R"].tail; v = (a0 - a1).normalized(); pts = [a1.lerp(a0, .12), a1.lerp(a0, .62), a0 + v * .03, a0 + v * .20, a0 + v * .55]; o = tube("slv_end", pts, 1., s.data.materials[0])   # on to the shoulder behind the eyes
        for w, k in zip(o.data.splines[0].points, (.050, .061, .066, .070, .076)): w.radius = k
        bpy.context.view_layer.update(); o.parent = r; o.matrix_parent_inverse = r.matrix_world.inverted()
    return r, c, fr
def sleeve_on(b, name, end=.76, side="R", m=None, folds=.012):
    """A grey knitted sleeve, made from the arm itself, with folds. It ends a hand's width before the wrist."""
    s = b.copy(); s.data = b.data.copy(); s.name = "slv_" + name; link(s); rig = b.parent or next(m.object for m in b.modifiers if m.type == "ARMATURE"); e, w = rig.data.bones["lowerarm01." + side].head_local, rig.data.bones["wrist." + side].head_local; ax = w - e; L = ax.length; ax.normalize()
    gi = {s.vertex_groups[n].index for n in (q + side for q in ("upperarm01.", "upperarm02.", "lowerarm01.", "lowerarm02.")) if n in s.vertex_groups}; vs, cuff = [], []
    for v in s.data.vertices:
        if sum(g.weight for g in v.groups if g.group in gi) > .5:
            u = (v.co - e).dot(ax) / L
            if u < end: vs.append(v.index)
            if end - .14 < u < end: cuff.append(v.index)
    g = s.vertex_groups.new(name="_slv"); g.add(vs, 1., "REPLACE"); km = s.modifiers.get("keep") or s.modifiers.new("keep", "MASK"); km.vertex_group = "_slv"; s.modifiers.move(s.modifiers.find("keep"), 0)
    if len(vs) < 20: raise SystemExit("sleeve: no skin found")
    tx = bpy.data.textures.new("folds", "CLOUDS"); tx.noise_scale = .055; tx.noise_depth = 2
    for nm, st, mid, tt in (("off", .0075, 0., None), ("folds", folds, .45, tx)):
        d = s.modifiers.new(nm, "DISPLACE"); d.strength = st; d.mid_level = mid
        if tt: d.texture = tt; d.texture_coords = "LOCAL"
    so = s.modifiers.new("thick", "SOLIDIFY"); so.thickness = .003; so.offset = 1
    if m: s.data.materials.clear(); s.data.materials.append(m); [setattr(pl, "material_index", 0) for pl in s.data.polygons]; return s
    m = plain("knit", (.21, .22, .25), .92); Q = m.node_tree; n = Q.nodes; tc = n.new("ShaderNodeTexCoord"); wv = n.new("ShaderNodeTexWave"); wv.inputs["Scale"].default_value = 95; wv.inputs["Distortion"].default_value = 1.2; no = n.new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 420; mx = n.new("ShaderNodeMath"); bp = n.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = .55; bp.inputs["Distance"].default_value = .0012
    for x, y in ((tc.outputs["Object"], wv.inputs["Vector"]), (tc.outputs["Object"], no.inputs["Vector"]), (wv.outputs["Fac"], mx.inputs[0]), (no.outputs["Fac"], mx.inputs[1]), (mx.outputs[0], bp.inputs["Height"]), (bp.outputs[0], n["Principled BSDF"].inputs["Normal"])): Q.links.new(x, y)
    s.data.materials.clear(); s.data.materials.append(m)
    for pl in s.data.polygons: pl.material_index = 0
    return s
def turn_hand(r, base, q, f, deg, off):
    """Turn the whole arm around the axis into the door through q, then move it."""
    x = Matrix.Translation(Vector(off)) @ Matrix.Translation(q) @ Matrix.Rotation(math.radians(deg), 4, "Y") @ Matrix.Translation(-q) @ base; r.rotation_mode = "QUATERNION"; r.location, r.rotation_quaternion = x.to_translation(), x.to_quaternion(); r.keyframe_insert("location", frame=f); r.keyframe_insert("rotation_quaternion", frame=f)
def film(n, fps=FPS, exposure=1.2, shutter=.5):
    sc = bpy.context.scene; sc.render.fps = fps; sc.frame_start, sc.frame_end = 0, n - 1; sc.view_settings.exposure = exposure; sc.render.motion_blur_shutter = shutter; return sc
def shoot(n, pos, look, lens=22, roll=0., fps=FPS, amp=1., walk=0., seed=1, fstop=5.6, focus=None):
    """Eyes, not a camera: pos(t), look(t) plus drift, breathing and steps. → camera"""
    cam = camera(pos(0), look(0), 24, roll, fstop, 1.); ln = lens if callable(lens) else (lambda t: lens)
    for f in range(-1, n + 1):
        t = f / fps; w = walk(t) if callable(walk) else walk; st = t * 6.283 * 1.75
        p = Vector(pos(t)) + amp * Vector((wobble(t, seed, .012), wobble(t, seed + 1, .010), wobble(t, seed + 2, .008) + .004 * math.sin(t * 6.283 / 2.6))) + w * Vector((.014 * math.sin(st / 2), 0, .019 * abs(math.sin(st / 2)) - .01))
        l = Vector(look(t)) + amp * Vector((wobble(t, seed + 3, .03), wobble(t, seed + 4, .02), wobble(t, seed + 5, .03)))
        cam.location = p; cam.rotation_euler = ((l - p).to_track_quat("-Z", "Y") @ Euler((0, 0, math.radians(roll + amp * wobble(t, seed + 6, 1.5) + w * .7 * math.sin(st / 2)))).to_quaternion()).to_euler("XYZ", cam.rotation_euler)
        cam.data.dof.focus_distance = focus(t) if callable(focus) else focus or (l - p).length; cam.data.lens = ln(t)
        for q, d in ((cam, "location"), (cam, "rotation_euler"), (cam.data.dof, "focus_distance"), (cam.data, "lens")): q.keyframe_insert(d, frame=f)
    return cam
def key(o, f, **k):
    for d, v in k.items(): setattr(o, d, v); o.keyframe_insert(d, frame=f)
def mix(a, b, k): return Vector(a).lerp(Vector(b), k)

def door_set(M, loc, rz=0., opened=0., W=.82, H=2.02, gap=.012, paint=None, side=.003):
    """Panel door with frame. The room side is -Y, it swings to +Y, hinge on the left (-X). The lock turns on the +Y side."""
    rt = link(bpy.data.objects.new("door_set", None)); hg = link(bpy.data.objects.new("hinge", None)); fr, lf = [], []; w = M["white"]; lw = paint or w
    for x in (-1, 1): fr += [box("jamb", (.045, .15, H), (x * (W / 2 + .0225), .05, H / 2), w, .003)] + [box("casing", (.07, .018, H + .02), (x * (W / 2 + .05), y, (H + .02) / 2), w, .005) for y in (-.008, .128)]
    fr += [box("head", (W + .09, .15, .045), (0, .05, H + .0225), w, .003)] + [box("casing_t", (W + .17, .020, .07), (0, y, H + .0555), w, .005) for y in (-.009, .129)]
    lf.append(box("leaf", (W - 2 * side, .038, H - gap - .003), (0, .03, gap + (H - gap - .003) / 2), lw, .003)); s = (W - .27) / .55
    for y in (.008, .052):
        for z0, z1 in ((.20, .86), (1.06, 1.86)):
            for x in (-1, 1): lf.append(box("mo", (.022, .012, z1 - z0), (x * .27 * s, y, (z0 + z1) / 2), lw, .005))
            for z in (z0, z1): lf.append(box("mo", (.54 * s + .022, .0125, .022), (0, y, z), lw, .005))
    hx = W / 2 - .075
    for y, sg in ((.008, -1), (.052, 1)):
        lf += [box("plate", (.04, .007, .21), (hx, y, 1.0), M["brass"], .003), box("lever", (.125, .017, .02), (hx - .052, y + sg * .05, 1.04), M["brass"], .007)]
        bpy.ops.mesh.primitive_cylinder_add(radius=.010, depth=.05, location=(hx, y + sg * .025, 1.04), rotation=(math.pi / 2, 0, 0)); o = bpy.context.object; o.data.materials.append(M["brass"]); lf.append(o)
    k = box("turn", (.011, .020, .036), (hx, .064, .945), M["brass"], .004); lf.append(k)
    hg.location = (-W / 2, .03, 0); bpy.context.view_layer.update()
    for o in lf: o.parent = hg; o.matrix_parent_inverse = hg.matrix_world.inverted()
    for o in fr + [hg]: o.parent = rt
    hg.rotation_euler.z = math.radians(opened); rt.location = loc; rt.rotation_euler.z = rz; bpy.context.view_layer.update(); return rt, hg, k

def wall_door(M, y, x0, x1, xd, H=2.6, W=.82, m=None, sk=True):
    """Wall along X from y to y+.12 with a door opening at xd."""
    m = m or M["wall"]; a, b = xd - W / 2 - .045, xd + W / 2 + .045
    box("wl", (a - x0, .12, H), ((a + x0) / 2, y + .06, H / 2), m, 0); box("wr", (x1 - b, .12, H), ((x1 + b) / 2, y + .06, H / 2), m, 0); box("wt", (b - a, .12, H - 2.065), (xd, y + .06, (H + 2.065) / 2), m, 0)
    for u, v in ((x0, a - .045), (b + .045, x1)):
        if sk and v - u > .02: box("sk", (v - u, .016, .08), ((u + v) / 2, y - .008, .04), M["white"], .004)

def cover(x0, x1, y0, y1, z, m, seed=2.):
    """A slept-in blanket: long soft folds, rounded edges."""
    k = 170; v, f = [], []
    for j in range(k + 1):
        for i in range(k + 1):
            u, w = i / k, j / k; x, y = x0 + (x1 - x0) * u, y0 + (y1 - y0) * w; e = min(u, 1 - u, w, 1 - w) * 14; r = math.sqrt(max(0, 1 - (1 - min(1, e)) ** 2))
            q = noise.noise((x * 1.6, y * 1.6, seed)); h = abs(noise.noise((x * 2.6 + q, y * 4.5 + 2 * q, seed + 3))); h2 = abs(noise.noise((x * 7 + 2 * q, y * 6, seed + 7)))
            v.append((x, y, z + .055 * r + r * (.055 * (1 - h * 2.2) + .014 * (1 - 2 * h2)) + .02 * q))
    for j in range(k):
        for i in range(k): a = j * (k + 1) + i; f.append((a, a + 1, a + k + 2, a + k + 1))
    me = bpy.data.meshes.new("cover"); me.from_pydata(v, [], f); me.polygons.foreach_set("use_smooth", [True] * len(f)); me.materials.append(m); return link(bpy.data.objects.new("cover", me))

def pillow(loc, m, rz=0., s=(.62, .42, .17)):
    k = 60; v, f = [], []
    for sg in (1, -1):
        for j in range(k + 1):
            for i in range(k + 1):
                a, b = 2 * i / k - 1, 2 * j / k - 1; e = max(0, (1 - a * a) * (1 - b * b)) ** .42; q = .10 * noise.noise((a * 2.2, b * 2.2, 5 + sg)) + .05 * noise.noise((a * 6, b * 6, sg))
                v.append((a * s[0] / 2 * (1 - .06 * b * b), b * s[1] / 2 * (1 - .06 * a * a), sg * s[2] / 2 * e * (1 + q)))
    n = (k + 1) ** 2
    for j in range(k):
        for i in range(k): a = j * (k + 1) + i; f += [(a, a + 1, a + k + 2, a + k + 1), (n + a, n + a + k + 1, n + a + k + 2, n + a + 1)]
    me = bpy.data.meshes.new("pillow"); me.from_pydata(v, [], f); me.polygons.foreach_set("use_smooth", [True] * len(f)); me.materials.append(m); o = link(bpy.data.objects.new("pillow", me)); o.location = loc; o.rotation_euler.z = rz; return o

def relax(r, s, k=1.):
    """Fingers curl a little, as they do on every living hand."""
    pb = r.pose.bones; ax = (pb[f"finger5-1.{s}"].head - pb[f"finger2-1.{s}"].head).normalized(); q = -1 if s == "R" else 1
    for i in range(2, 6):
        for j, a in ((1, 16 + 4 * i), (2, 28), (3, 16)): P.bend(r, f"finger{i}-{j}.{s}", ax, q * a * k)

DOWN = ((.10, .03, -1), (.03, -.16, -1))
def stand(name, loc, rz, L=DOWN, R=DOWN, cap=False, **k):
    """Standing figure. L / R = directions of upper and lower arm, x outwards."""
    b, r = P.human(name, **k)
    for s, q, a in (("L", 1, L), ("R", -1, R)): P.point(r, f"upperarm01.{s}", (q * a[0][0], a[0][1], a[0][2])); P.point(r, f"lowerarm01.{s}", (q * a[1][0], a[1][1], a[1][2])); P.point(r, f"upperleg01.{s}", (q * .035, 0, -1)); P.point(r, f"lowerleg01.{s}", (q * .01, .03, -1)); P.point(r, f"foot.{s}", (q * .12, -.95, -.30)); relax(r, s, .8)
    if cap:
        navy = plain("capcloth", (.012, .015, .03), .7); hd = r.pose.bones["head"].tail; z = max((v.co.z for v in b.data.vertices), default=1.8)
        bpy.ops.mesh.primitive_cylinder_add(radius=.098, depth=.055, location=(0, hd.y - .015, z - .035), vertices=64); c1 = bpy.context.object; c1.scale = (.86, 1.06, 1); bpy.ops.mesh.primitive_cylinder_add(radius=.135, depth=.032, location=(0, hd.y - .02, z + .010), rotation=(math.radians(8), 0, 0), vertices=64); c2 = bpy.context.object; bpy.ops.mesh.primitive_cylinder_add(radius=.088, depth=.006, location=(0, hd.y - .085, z - .058), rotation=(math.radians(22), 0, 0), vertices=64); c3 = bpy.context.object; bd = box("capbadge", (.030, .008, .036), (0, hd.y - .122, z - .030), plain("silver", (.75, .75, .78), .25, 1.), .006)
        for c, m in ((c1, navy), (c2, navy), (c3, plain("peak", (.01, .01, .012), .15)), (bd, None)):
            if m: c.data.materials.append(m); v = c.modifiers.new("b", "BEVEL"); v.width = .008 if c != c3 else .002; v.segments = 3; v.limit_method = "ANGLE"
            c.parent = r
    r.location = loc; r.rotation_euler.z = rz; bpy.context.view_layer.update(); return r

def black_shoes():
    for m in bpy.data.materials:
        if "shoes" in m.name.lower() and m.use_nodes:
            q = m.node_tree.nodes.get("Principled BSDF")
            if q: [m.node_tree.links.remove(l) for l in list(q.inputs["Base Color"].links)]; q.inputs["Base Color"].default_value = (.004, .004, .005, 1); q.inputs["Roughness"].default_value = .7
def navy_clothes():
    for m in bpy.data.materials:
        if "worksuit" in m.name.lower() and m.use_nodes:
            q = m.node_tree.nodes.get("Principled BSDF")
            if q: [m.node_tree.links.remove(l) for l in list(q.inputs["Base Color"].links)]; q.inputs["Base Color"].default_value = (.012, .016, .032, 1)

# ---------- the flat ----------
LAMP = Vector((-.505, -4.4, 2.0)); MARK = -1.15; EYE = 1.55; GROUND = -8.7
def mats():
    return dict(floor=surface("laminate_floor_02", 1.6, .25, tint=(.80, .74, .68), world=True), wall=surface("painted_plaster_wall", 2.2, .5, tint=(.92, .92, .88), world=True), white=plain("trim", (.66, .64, .60), .38), brass=plain("brass", (.62, .44, .18), .24, 1.),
        steel=plain("steel", (.60, .61, .62), .22, 1.), ceil=plain("ceil", (.72, .71, .68), .9), front=plain("frontdoor", (.62, .57, .48), .42), stair=surface("white_plaster_02", 1.8, .6, tint=(1.25, 1.25, 1.16), world=True), band=plain("band", (.30, .38, .34), .28), stone=surface("terrazzo_tiles", 1.2, .4, tint=(.46, .46, .44), world=True),
        dark=plain("darkmetal", (.03, .03, .032), .4, .8), black=plain("blackplastic", (.012, .012, .014), .4), wood=surface("laminate_floor_03", .9, .3, tint=(.62, .52, .42), world=False))
def cyl(name, r, d, loc, m, rot=(0, 0, 0), v=48, bevel=.0008):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d, location=loc, rotation=rot, vertices=v); o = bpy.context.object; o.name = name; o.data.materials.append(m); o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
    b = o.modifiers.new("b", "BEVEL"); b.width = min(bevel, r * .4, d * .4); b.segments = 2; b.limit_method = "ANGLE"; o.modifiers.new("n", "WEIGHTED_NORMAL"); return o
def bar(name, a, b, r, m, v=24):
    a, b = Vector(a), Vector(b); return cyl(name, r, (b - a).length, (a + b) / 2, m, (b - a).to_track_quat("Z", "Y").to_euler(), v)
def tube(name, pts, r, m, closed=False):
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r; cu.bevel_resolution = 4; s = cu.splines.new("NURBS"); s.points.add(len(pts) - 1); s.use_cyclic_u = closed; s.use_endpoint_u = not closed; s.order_u = 4
    for p, q in zip(s.points, pts): p.co = (*q, 1)
    cu.materials.append(m); return link(bpy.data.objects.new(name, cu))
def text(body, size, loc, rot, m, align="LEFT", name="text"):
    cu = bpy.data.curves.new(name, "FONT"); cu.body = body; cu.size = size; cu.align_x = align; cu.materials.append(m); o = link(bpy.data.objects.new(name, cu)); o.location = loc; o.rotation_euler = rot; return o
def group(name, objs, loc=(0, 0, 0), rot=(0, 0, 0)):
    """Parent parts that were built around the origin, then move them together."""
    rt = link(bpy.data.objects.new(name, None)); bpy.context.view_layer.update()
    for o in objs: o.parent = rt
    rt.location = loc; rt.rotation_euler = rot; return rt
def wall_y(M, x, s, y0, y1, H=2.6, m=None, z0=0., sk=True):
    """Wall along Y; x = its visible face, s = side on which the thickness lies."""
    box("wy", (.12, y1 - y0, H - z0), (x + s * .06, (y0 + y1) / 2, (H + z0) / 2), m or M["wall"], 0)
    if sk and z0 == 0: box("sy", (.016, y1 - y0, .08), (x - s * .008, (y0 + y1) / 2, .04), M["white"], .004)
def coat(y, m, seed, half=.215, z0=.78, x=-1.03):
    """A coat on a hanger: shoulders, folds, open hem."""
    n, k = 96, 40; v, f = [], []
    for j in range(k + 1):
        t = j / k; z = 1.66 - (1.66 - z0) * t; w = half * (.34 + .66 * min(1, t / .07) ** .5) * (1 + .10 * t); d = .040 + .045 * min(1, t / .25) + .02 * t
        for i in range(n):
            a = 6.2832 * i / n; q = noise.noise((math.cos(a) * 2.1 + seed, math.sin(a) * 2.1, t * .7)); fo = 1 + (.10 + .28 * t) * q + .10 * t * math.sin(9 * a + seed * 3)
            v.append((x + w * math.copysign(abs(math.cos(a)) ** .8, math.cos(a)), y + d * math.sin(a) * fo, z - .05 * abs(math.cos(a)) ** 1.5 * (1 - t)))
    for j in range(k):
        for i in range(n): a, b = j * n + i, j * n + (i + 1) % n; f.append((a, b, b + n, a + n))
    me = bpy.data.meshes.new("coat"); me.from_pydata(v, [], f); me.polygons.foreach_set("use_smooth", [True] * len(f)); me.materials.append(m); o = link(bpy.data.objects.new("coat", me)); s = o.modifiers.new("s", "SOLIDIFY"); s.thickness = .006
    for sg in (-1, 1):   # sleeves
        p = [Vector((x + sg * half * .93, y, 1.55)), Vector((x + sg * half * 1.12, y + .01, 1.35)), Vector((x + sg * half * 1.10, y + .015, 1.12)), Vector((x + sg * half * 1.02, y + .03, .93))]; tube("sleeve", p, .050, m)
    tube("hook", [(x, y, 1.64), (x, y, 1.70), (x + .012, y, 1.735), (x + .004, y, 1.752), (x - .014, y, 1.742)], .0018, bpy.data.materials["steel"]); return o
def closet(M, gap=0., slide=None, n=0):
    """Built-in closet in the left wall, y -2.6..-1.6, two sliding panels. The panel next to the front door opens by `gap` metres (slide(t) = moving)."""
    pa = plain("panel", (.50, .47, .41), .45); ins = plain("closet_in", (.30, .28, .25), .8); x = -.64
    box("c_back", (.02, 1.04, 2.3), (x - .64, -2.1, 1.15), ins, 0); box("c_top", (.66, 1.04, .02), (x - .33, -2.1, 2.27), ins, 0); box("c_floor", (.66, 1.04, .02), (x - .33, -2.1, .02), ins, 0)
    for y in (-2.61, -1.59): box("c_side", (.66, .02, 2.3), (x - .33, y, 1.15), ins, 0)
    wall_y(M, x, -1, -2.62, -1.58, z0=2.26, sk=False)
    for y in (-2.61, -1.59): box("c_frame", (.13, .035, 2.26), (x - .055, y, 1.13), M["white"], .003)
    box("c_rail_t", (.12, 1.04, .045), (x - .055, -2.1, 2.235), M["white"], .003); box("c_rail_b", (.10, 1.04, .018), (x - .055, -2.1, .009), M["steel"], .002)
    P_ = []
    for i, (y, dx) in enumerate(((-1.855, -.022), (-2.345, -.064))):
        a = [box("panel", (.024, .515, 2.185), (x + dx, y, 1.115), pa, .003)] + [box("p_edge", (.030, .022, 2.185), (x + dx, y + s * .247, 1.115), M["white"], .003) for s in (-1, 1)] + [box("p_grip", (.006, .030, .16), (x + dx + .013, y + (.19 if i == 0 else -.19), 1.02), M["dark"], .008)]; P_.append(group("panel%d" % i, a))
    bar("c_pole", (x - .39, -2.6, 1.74), (x - .39, -1.6, 1.74), .014, M["steel"])
    cl = [surface("denim_fabric_03", .3, 1., tint=(.25, .27, .34), world=True), surface("cotton_jersey", .3, 1., tint=(.30, .24, .19), world=True), surface("rough_linen", .3, 1., tint=(.12, .13, .14), world=True), surface("cotton_jersey", .3, 1., tint=(.36, .16, .14), world=True)]
    for i, y in enumerate((-2.52, -2.42, -2.31, -2.20)): coat(y, cl[i % 4], i * 3.7 + 1, .185 + .008 * (i % 3), (.72, .95, .80, 1.0)[i])
    P_[0].location.y = -gap
    if slide:
        for f in range(-1, n + 1): key(P_[0], f, location=Vector((0, -slide(f / FPS), 0)))
    return P_
def deadbolt(M, hg, locked, new=False, x=-.375, z=1.23, y=-.05):
    """Lock on the inside of the front door. Old: long brass turn, upright = open, level = locked. New: steel, only a keyhole. → turn (or None)"""
    o = []; bpy.context.view_layer.update()
    if new:
        o += [box("nl_plate", (.056, .010, .150), (x, y - .005, z), M["steel"], .006), cyl("nl_cyl", .0165, .018, (x, y - .013, z), M["steel"], (math.pi / 2, 0, 0)), cyl("nl_core", .0095, .0195, (x, y - .0131, z), plain("core", (.62, .50, .26), .25, 1.), (math.pi / 2, 0, 0))]
        o.append(box("nl_slot", (.0024, .004, .0125), (x, y - .0215, z), plain("slot", (.002, .002, .002), .9), 0)); [o.append(cyl("nl_screw", .0045, .003, (x, y - .0108, z + s * .058), M["dark"], (math.pi / 2, 0, 0))) for s in (-1, 1)]; t = None
        o.append(box("old_mark", (.074, .0012, .074), (x, y - .0006, z), plain("oldpaint", (.44, .40, .33), .7), .0005))
    else:
        o += [cyl("db_rose", .034, .012, (x, y - .006, z), M["brass"], (math.pi / 2, 0, 0), bevel=.003), cyl("db_neck", .012, .026, (x, y - .020, z), M["brass"], (math.pi / 2, 0, 0))]; t = link(bpy.data.objects.new("turn", None)); t.location = (x, y - .036, z); bpy.context.view_layer.update()
        a = [box("db_turn", (.015, .013, .088), (0, 0, 0), M["brass"], .006), cyl("db_hub", .014, .014, (0, .001, 0), M["brass"], (math.pi / 2, 0, 0), bevel=.003)]
        for q in a: q.parent = t
        t.rotation_euler.y = math.radians(90 if locked else 0); o.append(t)
    bpy.context.view_layer.update()
    for q in o: q.parent = hg; q.matrix_parent_inverse = hg.matrix_world.inverted()
    return t
def stairwell(M, power=1.):
    """Landing behind the front door (y > 0): two neighbours, stairs down straight ahead, a flight up next to it."""
    A, B, D = -1.35, 2.75, 1.45; W = M["stair"]
    box("land", (B - A, D + .13, .2), ((A + B) / 2, (D - .13) / 2, -.101), M["stone"], .004); box("l_ceil", (B - A, 6.2, .1), ((A + B) / 2, 3.0, 2.75), M["ceil"], 0)
    def wall(x0, x1, y, s, z0=-3, z1=2.7): box("lw", (x1 - x0, .1, z1 - z0), ((x0 + x1) / 2, y + s * .05, (z0 + z1) / 2), W, 0)
    def side(x, s): box("lws", (.1, 6.2, 5.7), (x + s * .05, 3.0, -.15), W, 0); box("lbs", (.006, 6.2, 1.25), (x - s * .003, 3.0, .625), M["band"], 0)
    side(A, -1); side(B, 1); [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.name == "lbs"]; [box("lbs2", (.006, b - a, 1.25), (A + .003, (a + b) / 2, .625), M["band"], 0) for a, b in ((0, .20), (1.24, 6.1))]; wall(A, B, 5.6, 1); box("lbb", (B - A, .006, 2.6), ((A + B) / 2, 5.597, -.05), M["band"], 0)
    for x0, x1 in ((A, -.55), (.55, 1.25), (2.25, B)): box("lwf", (x1 - x0, .02, 2.75), ((x0 + x1) / 2, .012, 1.37), W, 0); box("lbf", (x1 - x0, .006, 1.25), ((x0 + x1) / 2, .025, .625), M["band"], 0)
    for x0, x1 in ((-.55, .55), (1.25, 2.25)): box("lwt", (x1 - x0, .02, .62), ((x0 + x1) / 2, .012, 2.42), W, 0)
    door_set(M, (1.75, 0, 0), math.pi, 0, W=.90, paint=plain("nb1", (.20, .12, .075), .4)); door_set(M, (A + .013, .72, 0), math.pi / 2, 0, W=.86, paint=plain("nb2", (.16, .17, .19), .4))
    text("8", .075, (1.75, -.0085, 1.67), (math.pi / 2, 0, math.pi), M["brass"], "CENTER")
    for i in range(9):   # down
        box("step", (1.25, .30, .17), (-.05, D + .15 + .29 * i, -.085 - .175 * (i + 1)), M["stone"], .006)
    for i in range(9): box("stepu", (1.25, .30, .17), (1.75, D + .15 + .29 * i, .09 + .175 * i), M["stone"], .006)
    for x, z, s in ((-.05, -.98, -1), (1.75, .72, 1)): box("slab", (1.25, 3.1, .16), (x, D + 1.42, z), W, 0, (s * math.atan(.175 / .29), 0, 0))
    box("half", (2.5, 1.7, .2), (-.1, 4.85, -1.85), M["stone"], .004); rail = [(.68, D + .02, .95), (.68, D + 2.7, -.68)]; bar("rail", *rail, .022, M["wood"])
    for i in range(12): t = i / 11; p = Vector(rail[0]).lerp(Vector(rail[1]), t); bar("bal", p - Vector((0, 0, .02)), p - Vector((0, 0, 1.05)), .008, M["dark"], 12)
    box("mat", (.68, .40, .014), (0, .30, .006), surface("dirty_carpet", .5, 1., tint=(.40, .34, .28)), .005); tu = box("tube", (1.2, .05, .04), (.9, .75, 2.66), plain("tubeglow", (.80, .93, 1.), .5, 0, 6 * power), .01); tu.visible_shadow = False
    area("tubelight", (.9, .75, 2.62), 1.2, 52 * power, (.80, .93, 1), (.9, .75, 0), size_y=.06).visible_camera = False; area("tubelight2", (.4, 3.6, 2.6), .9, 26 * power, (.80, .93, 1), (.4, 3.4, -1), size_y=.06).visible_camera = False
def note(x, y, rz, M, tilt=0.):
    """The sheet the building manager taped to every door."""
    pa = plain("paper", (.80, .79, .75), .8); ink = plain("ink", (.015, .015, .02), .7); a = [box("sheet", (.21, .0008, .297), (0, 0, 0), pa, 0)]; k = (math.pi / 2, 0, math.pi)
    a.append(text("TO ALL RESIDENTS", .0205, (.090, .0009, .105), k, ink)); a.append(text("Someone has been\ntrying doors at night.\n\nPlease keep your\ndoor locked.", .0195, (.090, .0009, .062), k, ink)); a.append(text("The management", .0125, (.090, .0009, -.115), k, ink))
    tp = plain("tape", (.62, .56, .40), .25)
    for s in (-1, 1): a.append(box("tape", (.045, .0012, .018), (s * .092, .0006, .143), tp, 0, (0, s * .7, 0)))
    return group("note", a, (x, y, 1.30), (0, tilt, rz))
def hall(M, door=0., locked=True, new=False, gap=0., slide=None, kitchen=0., stairs=True, chair=None, n=0, lamp=1., bed=True):
    """Everything between the front door and the bedroom door. → dict"""
    box("floor", (1.5, 5.0, .02), (0, -2.53, -.01), M["floor"], 0); box("sill_d", (.90, .13, .016), (0, -.035, -.004), M["steel"], .003); box("ceil", (1.5, 5.1, .1), (0, -2.45, 2.65), M["ceil"], 0)
    wall_door(M, -.12, -.64, .64, 0, W=.90, sk=False); rt, hg, tn = door_set(M, (0, 0, 0), math.pi, door, W=.90, paint=M["front"], gap=.016, side=.0055)
    for o in bpy.data.objects:
        if o.name == "turn" or o.name.startswith("turn."): bpy.data.objects.remove(o); break
    h = hg.rotation_euler.z; hg.rotation_euler.z = 0; bpy.context.view_layer.update(); turn = deadbolt(M, hg, locked, new); e = cyl("peep", .010, .05, (0, -.03, 1.50), M["brass"], (math.pi / 2, 0, 0)); bpy.context.view_layer.update(); e.parent = hg; e.matrix_parent_inverse = hg.matrix_world.inverted(); e = cyl("peep2", .0062, .002, (0, -.0555, 1.50), plain("peeplens", (.006, .007, .010), .05), (math.pi / 2, 0, 0), 48, .0004); bpy.context.view_layer.update(); e.parent = hg; e.matrix_parent_inverse = hg.matrix_world.inverted(); e = text("7", .075, (0, -.0085, 1.67), (math.pi / 2, 0, math.pi), M["brass"], "CENTER"); e.parent = hg; e.matrix_parent_inverse = hg.matrix_world.inverted(); hg.rotation_euler.z = h
    wall_y(M, -.64, -1, -1.58, 0); wall_y(M, -.64, -1, -4.95, -2.62); panels = closet(M, gap, slide, n)
    wall_y(M, .64, 1, -3.555, 0); wall_y(M, .64, 1, -4.95, -4.445); wall_y(M, .64, 1, -4.445, -3.555, z0=2.065, sk=False); _, kh, _ = door_set(M, (.64, -4.0, 0), -math.pi / 2, kitchen, W=.80)
    if bed: wall_door(M, -5.02, -.64, .64, 0, sk=False); door_set(M, (0, -4.9, 0), math.pi, 0, gap=.03)
    # lamp with motion sensor
    white = plain("lampbase", (.75, .74, .70), .4); gl = plain("lampglass", (1, .85, .66), .5, 0, 9); y, z = LAMP.y, LAMP.z
    cyl("l_base", .078, .03, (-.625, y, z), white, (0, math.pi / 2, 0), 64, .006); bpy.ops.mesh.primitive_uv_sphere_add(radius=.066, segments=64, ring_count=32, location=(-.585, y, z)); d = bpy.context.object; d.name = "l_dome"; d.scale = (.8, 1, 1); d.data.polygons.foreach_set("use_smooth", [True] * len(d.data.polygons)); d.data.materials.append(gl); d.visible_shadow = False
    box("l_sensor", (.034, .040, .034), (-.62, y, z - .105), white, .008); bpy.ops.mesh.primitive_uv_sphere_add(radius=.012, segments=24, ring_count=12, location=(-.602, y, z - .108)); bpy.context.object.data.materials.append(plain("lens", (.55, .55, .55), .2))
    l = bpy.data.lights.new("halllamp", "POINT"); l.energy = 78 * lamp; l.color = (1, .85, .66); l.shadow_soft_size = .028; lo = link(bpy.data.objects.new("halllamp", l)); lo.location = LAMP
    gl.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 9 * lamp
    fr = model("hanging_picture_frame_01", (.622, -2.55, 1.50), -math.pi / 2, .62)
    bpy.context.view_layer.update(); q = [o.matrix_world @ Vector(c) for o in [fr, *fr.children_recursive] if o.type == "MESH" for c in o.bound_box]; a, b = [Vector([g(v[i] for v in q) for i in range(3)]) for g in (min, max)]; hy, hz, my, mz = (b.y - a.y) * .29, (b.z - a.z) * .30, (a.y + b.y) / 2, (a.z + b.z) / 2; px = a.x + .004
    box("print", (.001, 2 * hy, 2 * hz), (px, my, mz), plain("pr0", (.62, .55, .44), .8), 0); box("print2", (.001, 2 * hy, .62 * hz), (px - .0008, my, mz - .69 * hz), plain("pr1", (.10, .17, .19), .8), 0); box("print3", (.001, 2 * hy, .30 * hz), (px - .0008, my, mz - .23 * hz), plain("pr2", (.30, .33, .28), .8), 0); cyl("print4", .30 * hy, .001, (px - .0008, my + .3 * hy, mz + .42 * hz), plain("pr3", (.60, .24, .10), .8), (0, math.pi / 2, 0), 48, 0)
    if stairs: stairwell(M)
    return dict(hinge=hg, turn=turn, panels=panels, lamp=l, glass=gl, kitchen=kh)
def lamp_curve(H, n, on, dark=0.):
    """on(t) → 0..1. `dark`: how far the eyes open up when the light is gone (exposure stops)."""
    e = H["glass"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]; sc = bpy.context.scene; x0 = sc.view_settings.exposure; k = 0.
    for f in range(-1, n + 1):
        v = on(f / FPS); H["lamp"].energy = 78 * v; H["lamp"].keyframe_insert("energy", frame=f); e.default_value = 9 * v; e.keyframe_insert("default_value", frame=f)
        if dark: k = 0. if v > .5 else min(1, k + 1 / (1.6 * FPS)); sc.view_settings.exposure = x0 + dark * k * k * (3 - 2 * k); sc.view_settings.keyframe_insert("exposure", frame=f)
    if dark:
        for fc in fcurves(sc.animation_data.action):   # the light goes out hard, the eyes follow slowly
            for q in fc.keyframe_points: q.interpolation = "LINEAR"
def fcurves(a): return getattr(a, "fcurves", None) or a.layers[0].strips[0].channelbags[0].fcurves
def shadow_only(name):
    for o in bpy.data.objects:
        if o.name.startswith(name) and o.type == "MESH": o.visible_camera = o.visible_glossy = o.visible_transmission = False
def herself(y=MARK, x=.02):
    """Her body for the shadow on the door. The camera sits in her head and does not see it."""
    r = stand("shade", (x, y - .02, 0), math.pi, **{**HER, "clothes": ("female_casualsuit01",), "hair": "long01"}); shadow_only("shade"); return r
def hand_to(r, c, target): r.location += Vector(target) - c; return r.location.copy()
def her_key(M, s=1.):
    """House key around the origin: bow at the top (+Z), blade down."""
    m = plain("keysteel", (.40, .38, .33), .42, 1.); bpy.ops.mesh.primitive_torus_add(major_radius=.0095, minor_radius=.0028, major_segments=48, minor_segments=12, location=(0, 0, 0), rotation=(math.pi / 2, 0, 0)); a = [bpy.context.object]; a[0].data.materials.append(m); a[0].scale = (1.15, 1, .72)
    a += [box("k_neck", (.009, .0026, .010), (0, 0, -.0145), m, .0008), box("k_blade", (.0072, .0022, .032), (0, 0, -.034), m, .0006)] + [box("k_tooth", (.0030, .0020, .0030 + .0012 * (i % 3)), (.0044, 0, -.024 - .0055 * i), m, .0003, (0, .5 * (-1) ** i, 0)) for i in range(5)]
    g = group("key", a); g.scale = (s,) * 3; return g
def lace(r, name, bone="wrist.R", up=.030):
    """A shoelace tied round the wrist, on the real outline of the arm. → (curve object, point below the wrist, axis of the forearm)"""
    bpy.context.view_layer.update(); pb = r.pose.bones; A = r.matrix_world @ pb[bone].head; ax = ((r.matrix_world @ pb["lowerarm01.R"].head) - A).normalized(); C = A + ax * up; dg = bpy.context.evaluated_depsgraph_get(); pts = []
    for o in bpy.data.objects:
        if o.name == name or o.name.startswith(name + "."):
            if o.type != "MESH": continue
            e = o.evaluated_get(dg); me = e.to_mesh(); pts += [q for q in (e.matrix_world @ v.co for v in me.vertices) if abs((q - C).dot(ax)) < .012 and (q - C).length < .06]; e.to_mesh_clear()
    if len(pts) < 8: raise SystemExit(f"lace: only {len(pts)} skin points at the wrist")
    c = sum(pts, Vector()) / len(pts); c -= ax * (c - C).dot(ax); u = ax.cross(Vector((0, 0, 1))).normalized(); w = u.cross(ax).normalized(); ring = []
    for i in range(20):
        a = 6.2832 * i / 20; d = u * math.cos(a) + w * math.sin(a); rr = max(((q - c - ax * (q - c).dot(ax)).dot(d) for q in pts)); ring.append(c + d * (rr + .0016) + ax * .0012 * math.sin(3 * a))
    m = bpy.data.materials.get("shoelace") or plain("shoelace", (.62, .60, .56), .9); low = min(ring, key=lambda p: p.z); o = [tube("lace", ring, .0021, m, True)]
    o.append(tube("lace2", [p + ax * .0046 for p in ring], .0021, m, True)); return o, low, ax
def key_on_wrist(M, r, name, L=.055, s=1.15):
    """Key hanging from the shoelace. → objects that move with the arm"""
    o, low, ax = lace(r, name); m = bpy.data.materials["shoelace"]; k = her_key(M, s); e = low + Vector((.002, 0, -L)); k.location = e - Vector((0, 0, .006)); k.rotation_euler = (0, 0, .55)
    o += [tube("hang1", [low, low + Vector((.004, .002, -L * .5)), e], .0016, m), tube("hang2", [low + ax * .004, low + Vector((-.004, -.002, -L * .5)), e], .0016, m), k]
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.0052, segments=16, ring_count=10, location=low); q = bpy.context.object; q.scale = (1.2, .9, .8); q.data.materials.append(m); o.append(q)
    for i, d in enumerate(((.022, .010, -.020), (-.018, .012, -.024))): o.append(tube("end", [low, low + Vector(d) * .5 + Vector((0, .004, .004)), low + Vector(d)], .0017, m))
    return [r] + o
def carry(objs, base, f, off):
    for q, a in zip(objs, base): q.location = a + off; q.keyframe_insert("location", frame=f)
def phone(img, sx=1., cable=False, strength=1.2):
    """Phone around the origin, screen facing +Z, top = +Y. sx = width of the picture that fits. → root"""
    a = [box("ph_body", (.0715, .147, .0078), (0, 0, .0039), plain("ph_case", (.02, .02, .022), .35), .0035)]; bpy.ops.mesh.primitive_plane_add(size=1); s = bpy.context.object; s.name = "ph_screen"; s.scale = (.0665, .142, 1); s.location = (0, 0, .0081)
    m = bpy.data.materials.new("screen"); m.use_nodes = True; Q = m.node_tree.nodes; b = Q["Principled BSDF"]; b.inputs["Base Color"].default_value = (0, 0, 0, 1); b.inputs["Roughness"].default_value = .08
    if img:
        t = Q.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(os.path.join(ROOT, "blender/assets", img)); t.extension = "EXTEND"; mp = Q.new("ShaderNodeMapping"); mp.name = "zoom"; tc = Q.new("ShaderNodeTexCoord"); mp.inputs["Scale"].default_value = (sx, 1, 1); mp.inputs["Location"].default_value = ((1 - sx) / 2, 0, 0)
        for x, y in ((tc.outputs["UV"], mp.inputs[0]), (mp.outputs[0], t.inputs[0]), (t.outputs[0], b.inputs["Emission Color"])): m.node_tree.links.new(x, y)
        b.inputs["Emission Strength"].default_value = strength
        g = area("ph_glow", (0, 0, .012), .062, .12, (1, .88, .70), size_y=.135); g.rotation_euler = (math.pi, 0, 0); g.visible_camera = False; a.append(g)
    s.data.materials.append(m); a.append(s)
    if cable: a.append(box("plug", (.011, .024, .0062), (0, -.084, .0039), plain("plugw", (.70, .70, .69), .4), .002)); a.append(tube("cable", [(0, -.095, .004), (0, -.13, .003), (.05, -.19, .002), (.16, -.20, .002), (.24, -.12, .002), (.30, .04, -.02), (.32, .10, -.20)], .0017, bpy.data.materials["plugw"]))
    return group("phone", a)
def lids(cam, n, shut):
    """Eyelids: shut(t) 0 = open, 1 = closed. Two soft dark edges right in front of the lens."""
    m = plain("lid", (.004, .002, .002), 1.); L = []
    for s in (1, -1): o = box("lid", (.2, .06, .001), (0, 0, 0), m, 0); o.parent = cam; L.append((o, s))
    for f in range(-1, n + 1):
        k = shut(f / FPS)
        for o, s in L: key(o, f, location=Vector((0, s * (.030 + .0135 * (1 - k) * (1.0 if s > 0 else .8) - .0005), -.012)))
def torch(name, energy=320):
    l = bpy.data.lights.new(name, "SPOT"); l.energy = energy; l.color = (.90, .95, 1); l.spot_size = math.radians(24); l.spot_blend = .55; l.shadow_soft_size = .02; return link(bpy.data.objects.new(name, l))
def aim(o, f, pos, look): o.location = pos; o.rotation_euler = (Vector(look) - Vector(pos)).to_track_quat("-Z", "Y").to_euler("XYZ", o.rotation_euler); o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_euler", frame=f)
def step(o, n, a, b, t0, t1, **k):
    for f in range(-1, n + 1): key(o, f, rotation_euler=Euler((0, math.radians(a + (b - a) * ease(f / FPS, t0, t1)), 0)))

# ---------- the other rooms ----------
def coat_hooks(M):
    """What everybody has behind the door: one pair of shoes."""
    model("rubber_boots", (.47, -1.55, 0), -math.pi / 2, .62)
def glass_pane(size, loc, k=.105):
    m = bpy.data.materials.new("pane"); m.use_nodes = True; Q, L = m.node_tree.nodes, m.node_tree.links; o = Q["Material Output"]; tr = Q.new("ShaderNodeBsdfTransparent"); gl = Q.new("ShaderNodeBsdfGlossy"); gl.inputs["Roughness"].default_value = .0; mx = Q.new("ShaderNodeMixShader"); mx.inputs[0].default_value = k
    L.new(tr.outputs[0], mx.inputs[1]); L.new(gl.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], o.inputs["Surface"]); return box("pane", size, loc, m, 0)
S = 8.0; WX = 4.4; WY = (-5.35, -3.95); WZ = (.80, 2.28)
def kitchen_room(M, light=0., chairs=4, day=None, sky=True):
    """x .76..4.4, y -6.0..-2.6. Table with four chairs near the door, window opposite the door."""
    T = surface("square_tiles_03", 1.1, .4, tint=(.62, .58, .52), world=True); X0, X1, Y0, Y1 = .76, WX, -6.0, -2.6; W = M["wall"]
    box("kf", (X1 - X0 + .2, Y1 - Y0, .02), ((X0 + X1) / 2 + .0, (Y0 + Y1) / 2, -.0095), T, 0); box("kc", (X1 - X0 + .3, Y1 - Y0, .1), ((X0 + X1) / 2, (Y0 + Y1) / 2, 2.66), M["ceil"], 0)
    for y, s in ((Y0, -1), (Y1, 1)): box("kw", (X1 - X0 + .3, .1, 2.65), ((X0 + X1) / 2, y + s * .05, 1.32), W, 0); box("ks", (X1 - X0, .016, .08), ((X0 + X1) / 2, y - s * .008, .04), M["white"], .004)
    for a, b in ((Y0, -4.445), (-3.555, Y1)): box("kwi", (.012, b - a, 2.65), (X0 + .004, (a + b) / 2, 1.32), W, 0)
    box("kwt", (.012, .9, .6), (X0 + .004, -4, 2.36), W, 0)
    for a, b, c, d in ((Y0, WY[0], 0, 2.65), (WY[1], Y1, 0, 2.65), (WY[0], WY[1], 0, WZ[0]), (WY[0], WY[1], WZ[1], 2.65)): box("kww", (.28, b - a, d - c), (X1 + .14, (a + b) / 2, (c + d) / 2), W, 0)
    f = M["white"]; ym = (WY[0] + WY[1]) / 2; h = WZ[1] - WZ[0]; w = WY[1] - WY[0]
    for y in WY: box("wf", (.06, .07, h), (X1 + .13, y - .035 * (1 if y == WY[1] else -1), WZ[0] + h / 2), f, .006)
    for z in WZ: box("wf", (.06, w, .07), (X1 + .13, ym, z - .035 * (1 if z == WZ[1] else -1)), f, .006)
    box("sill", (.36, w + .16, .03), (X1 + .02, ym, WZ[0] - .002), f, .006); glass_pane((.004, w - .12, h - .12), (X1 + .13, ym, WZ[0] + h / 2))
    box("latch_p", (.010, .032, .075), (X1 + .096, WY[1] - .035, 1.52), M["steel"], .004); box("latch", (.016, .020, .115), (X1 + .070, WY[1] - .035, 1.475), M["steel"], .006); bar("latch_n", (X1 + .096, WY[1] - .035, 1.525), (X1 + .066, WY[1] - .035, 1.525), .008, M["steel"])
    t = model("dining_table", (2.25, -4.95, 0), math.pi / 2); t.scale = (.60, .62, .86); ch = []
    for x, y, r in ((1.63, -5.27, 90), (1.63, -4.63, 90), (2.87, -5.27, -90), (2.87, -4.63, -90))[:chairs]: ch.append(model("dining_chair_02", (x, y, 0), math.radians(r)))
    [box("cab", (.60, .54, .74), (1.95 + .61 * i, -2.88, .47), M["white"], .003) and box("cabd", (.594, .018, .73), (1.95 + .61 * i, -3.158, .47), plain("cabfront", (.42, .47, .44), .4), .004) and box("cabg", (.14, .018, .012), (1.95 + .61 * i, -3.176, .78), M["steel"], .004) for i in range(4)]; box("top", (2.5, .58, .035), (2.87, -2.90, .858), surface("laminate_floor_03", .8, .2, tint=(.55, .42, .30)), .004); box("plinth", (2.42, .46, .10), (2.87, -2.84, .05), M["black"], 0); model("vintage_electric_kettle", (2.5, -2.92, .876), .6, .85); model("wooden_cutting_board", (3.2, -2.90, .878), .2, .8)
    box("fridge", (.60, .62, 1.72), (1.25, -2.93, .87), plain("fridge", (.74, .74, .72), .28), .02); box("fr_line", (.602, .012, .008), (1.25, -3.243, 1.18), M["black"], 0); box("fr_grip", (.02, .035, .34), (1.02, -3.262, 1.40), M["steel"], .006); model("wall_clock", (2.2, -2.63, 1.95), 0, .8)
    if light: area("klamp", (2.25, -4.9, 2.5), .3, light, (1, .80, .56), (2.25, -4.9, 0))
    if day: area("daywin", (WX + .02, ym, 1.6), w - .1, day, (.80, .89, 1), (1.6, -4.6, .7), size_y=h - .1).visible_camera = False; bpy.data.objects["daywin"].visible_glossy = False; area("dayfill", (2.4, -4.3, 2.55), 1.8, day * .35, (.86, .92, 1), (2.4, -4.3, 0)).visible_camera = False
    if day: b = area("dayback", (2.7, -4.6, 1.9), 1.1, day * .30, (.90, .95, 1), (X1, ym, .85)); b.visible_camera = b.visible_glossy = False
    if day and sky: box("sky", (.02, 9, 8), (X1 + 3.2, ym, 1.6), plain("skyglow", (.70, .78, .88), 1., 0, 1.6), 0)
    return ch
def van(M, x, y, rz=0., col=(.72, .73, .74)):
    """White van, 5 m. Seen from the third floor."""
    p = plain("vanpaint", col, .25); g = plain("vanglass", (.008, .01, .013), .06); k = M["black"]; a = [box("v_cargo", (3.25, 1.92, 1.72), (-.80, 0, 1.30), p, .10), box("v_low", (4.95, 1.94, .55), (0, 0, .62), p, .10), box("v_cab", (1.05, 1.80, 1.30), (1.15, 0, 1.38), p, .20), box("v_hood", (.95, 1.76, .34), (1.95, 0, .98), p, .14)]
    a += [box("v_ws", (.03, 1.56, .86), (1.79, 0, 1.52), g, .02, (0, math.radians(-34), 0)), box("v_bump", (.16, 1.9, .24), (2.46, 0, .50), k, .05), box("v_bumpr", (.12, 1.9, .20), (-2.48, 0, .48), k, .04)]
    for s in (-1, 1): a.append(box("v_sg", (.72, .02, .52), (1.12, s * .905, 1.62), g, .03)); a.append(box("v_mir", (.10, .20, .24), (1.62, s * 1.06, 1.45), k, .04)); [a.append(cyl("v_wh", .33, .22, (q, s * .86, .33), k, (math.pi / 2, 0, 0), bevel=.03)) for q in (-1.55, 1.62)]; a.append(box("v_hl", (.10, .26, .14), (2.40, s * .72, .86), plain("headl", (.7, .7, .68), .1), .03))
    for i in (-1, 0, 1): a.append(box("v_rib", (2.9, .03, .015), (-.8, i * .55, 2.165), p, .005))
    a += [box("v_open", (1.05, .03, 1.42), (-.25, 0.955, 1.28), plain("v_in", (.10, .085, .07), .8), .01), box("v_slide", (1.10, .05, 1.48), (-1.38, 1.02, 1.28), p, .03)]
    for i in range(3): a.append(box("v_shelf", (.95, .035, .03), (-.25, .975, .82 + .38 * i), M["steel"], .003)); [a.append(box("v_box", (.16 + .05 * (j % 2), .05, .13 + .03 * ((i + j) % 3)), (-.60 + .24 * j, .985, .92 + .38 * i), plain("vb", ((.35, .06, .04), (.05, .12, .25), (.28, .26, .22), (.30, .20, .04))[(i + j) % 4], .5), .006)) for j in range(4)]
    l = area("v_lamp", (-.25, 1.35, 2.02), .25, 9, (1, .90, .72), (-.25, 1.1, .9)); a.append(l); return group("van", a, (x, y, GROUND), (0, 0, rz))
def car(M, x, y, rz, col):
    p = plain("car", col, .22); g = plain("carglass", (.008, .01, .013), .06); k = M["black"]; a = [box("c_body", (4.2, 1.76, .55), (0, 0, .60), p, .16), box("c_cab", (2.05, 1.52, .50), (-.25, 0, 1.08), g, .20), box("c_roof", (1.45, 1.40, .06), (-.28, 0, 1.335), p, .03)] + [cyl("c_wh", .31, .20, (q, s * .80, .31), k, (math.pi / 2, 0, 0), bevel=.03) for q in (-1.32, 1.32) for s in (-1, 1)]; return group("car", a, (x, y, GROUND), (0, 0, rz))
def street(M, day):
    """Three floors below the kitchen window. The road runs along Y."""
    asp = surface("asphalt_02", 3., .8, tint=(.55, .55, .58), world=True); pav = surface("square_tiles_03", 2.2, .5, tint=(.40, .39, .37), world=True); br = surface("red_brick_03", 1.8, .9, tint=(.58, .52, .48), world=True); G = GROUND; x0 = WX + .28
    box("lawn2", (8, 70, .16), (x0 + 4, 0, G), surface("leafy_grass", 1.8, 1., tint=(.40, .44, .34), world=True), 0); box("road", (7.2, 70, .1), (x0 + S + 6.2, 0, G - .05), asp, 0); box("pav1", (2.6, 70, .22), (x0 + S + 1.3, 0, G + .01), pav, .02); box("pav2", (3.0, 70, .22), (x0 + S + 11.3, 0, G + .01), pav, .02); box("front2", (.4, 60, 15), (x0 + S + 13., 0, G + 7.5), br, 0); ln = plain("line", (.55, .55, .52), .7)
    for i in range(-9, 9): box("dash", (.12, 1.5, .004), (x0 + S + 6.2, i * 3.6, G + .003), ln, 0)
    dk = plain("win_dark", (.012, .014, .018), .08); fr = plain("win_frame", (.50, .49, .46), .5); R = random.Random(5)
    for fl in range(5):
        for i in range(-9, 9):
            y, z = i * 2.6 + .6, G + 1.9 + fl * 3.0; lit = not day and R.random() < .13; c = R.choice(((1, .66, .36), (1, .76, .50), (.80, .86, 1))); m = plain("win_lit", c, .5, 0, .10 + .12 * R.random()) if lit else dk; box("w2", (.06, 1.15, 1.6), (x0 + S + 12.79, y, z), m, .01); box("w2f", (.08, 1.35, .08), (x0 + S + 12.76, y, z - .84), fr, .01); box("w2m", (.09, .05, 1.6), (x0 + S + 12.75, y, z), fr, .005); box("w2l", (.08, 1.35, .10), (x0 + S + 12.77, y, z + .85), fr, .01)
    car(M, x0 + S + 3.65, 4.5, math.pi / 2, (.04, .05, .07)); car(M, x0 + S + 3.65, -13.6, math.pi / 2, (.22, .03, .03)); model("covered_car", (x0 + S + 8.8, -7.4, GROUND), math.pi); car(M, x0 + S + 8.8, 2.2, -math.pi / 2, (.03, .07, .05)); wd = bpy.context.scene.world.node_tree.nodes["Background"]
    for y, s in ((-9.8, 1), (3.4, 1)): model("street_lamp_01", (x0 + S + 2.2, y, G + .12), math.pi / 2, 1.35)
    if day: wd.inputs[0].default_value = (.62, .68, .76, 1); wd.inputs[1].default_value = .9
    else:
        wd.inputs[0].default_value = (.10, .14, .24, 1); wd.inputs[1].default_value = .32
        for y in (-9.8, 3.4): area("sodium", (x0 + S + 2.9, y, G + 5.1), .35, 620, (1, .62, .30), (x0 + S + 4, y, G))
BX0, BX1, BY0, BY1, BT = .30, 1.66, -8.52, -6.50, .47; NS = Vector((-.09, -7.56, .455))
def bedroom(M, light, clock=None, blanket="tucked", hall_=True):
    """She sleeps here. light = 'night' | 'lamp' | 'dawn' | 'day'. The bed is only ever seen from the pillow."""
    W = surface("painted_plaster_wall", 2.2, .5, tint=(.50, .57, .64), world=True); X0, X1, Y0, Y1 = -1.6, 1.75, -8.6, -5.02
    box("bf", (X1 - X0, Y1 - Y0 + .02, .02), ((X0 + X1) / 2, (Y0 + Y1) / 2, -.0101), M["floor"], 0); box("bc", (X1 - X0 + .2, Y1 - Y0 + .2, .1), ((X0 + X1) / 2, (Y0 + Y1) / 2, 2.66), M["ceil"], 0)
    for x, s in ((X0, -1), (X1, 1)): box("bw", (.1, Y1 - Y0 + .1, 2.65), (x + s * .05, (Y0 + Y1) / 2, 1.32), W, 0); box("bs", (.016, Y1 - Y0, .08), (x - s * .008, (Y0 + Y1) / 2, .04), M["white"], .004)
    box("bb", (X1 - X0 + .2, .1, 2.65), ((X0 + X1) / 2, Y0 - .05, 1.32), W, 0); a, b = -.455, .455
    for x0, x1 in ((X0, a), (b, X1)): box("bwd", (x1 - x0, .012, 2.65), ((x0 + x1) / 2, Y1 - .004, 1.32), W, 0)
    box("bwt", (b - a, .012, .56), (0, Y1 - .004, 2.37), W, 0)
    for u, v in ((X0, -.50), (.50, X1)): box("bsk", (v - u, .016, .08), ((u + v) / 2, Y1 - .016, .04), M["white"], .004)
    for x in (-1, 1): box("stop", (.012, .02, 2.02), (x * .404, Y1 + .062, 1.01), M["white"], .002)
    box("stop_t", (.82, .02, .012), (0, Y1 + .062, 2.014), M["white"], .002)
    L = surface("rough_linen", .30, .7, tint=(1.0, .80, .62), world=True); D = surface("rough_linen", .26, 1., tint=(.46, .43, .42), world=True)
    box("mattress", (BX1 - BX0, BY1 - BY0, .22), ((BX0 + BX1) / 2, (BY0 + BY1) / 2, BT - .11), L, .05); box("bedbase", (BX1 - BX0 - .04, BY1 - BY0 - .04, .16), ((BX0 + BX1) / 2 + .02, (BY0 + BY1) / 2, .17), M["wood"], .01); pillow((.74, -8.26, BT + .09), L, 0, (.66, .46, .18))
    if blanket: tucked(M, D, L, .74, blanket)
    model("painted_wooden_nightstand", (NS.x, NS.y - .02, 0), 0).scale = (.80, .80, NS.z / .616)
    cu = surface("cotton_jersey", .4, 1., tint=(.10, .13, .19), world=True); c = drape("curtain", -7.75, -5.75, 1.50, .02, 2.35, cu, 7., .045); c.rotation_euler.z = math.pi / 2; cn = cu.node_tree.nodes["Principled BSDF"]; cn.inputs["Emission Color"].default_value = (.30, .42, .62, 1); gn = cu.node_tree.nodes.new("ShaderNodeNewGeometry"); sx = cu.node_tree.nodes.new("ShaderNodeSeparateXYZ"); mr = cu.node_tree.nodes.new("ShaderNodeMapRange"); ab = cu.node_tree.nodes.new("ShaderNodeMath"); ab.operation = "ABSOLUTE"; e0 = dict(day=.22, dawn=.06).get(light, 0)
    for u, v in ((gn.outputs["Normal"], sx.inputs[0]), (sx.outputs["Y"], ab.inputs[0]), (ab.outputs[0], mr.inputs["Value"]), (mr.outputs[0], cn.inputs["Emission Strength"])): cu.node_tree.links.new(u, v)
    mr.inputs["From Max"].default_value = .85; mr.inputs["To Min"].default_value = e0; mr.inputs["To Max"].default_value = .15 * e0   # daylight through the cloth, folds stay dark
    bar("crod", (-1.50, -7.85, 2.38), (-1.50, -5.65, 2.38), .012, M["dark"])
    if light == "day": area("day", (-.90, -6.75, 1.35), 1.7, 30, (.78, .87, 1), (.6, -7.2, .6), size_y=1.9).visible_camera = False; area("day2", (.1, -6.6, 2.55), 1.6, 9, (.92, .93, 1), (.2, -6.8, 0)).visible_camera = False
    if light == "dawn": area("day", (-1.40, -6.75, 1.35), 1.9, 5.5, (.66, .78, 1), (.6, -6.2, .8), size_y=1.9).visible_camera = False
    if light == "night": area("moon", (-1.40, -6.75, 1.5), 1.6, .55, (.52, .66, 1), (.4, -5.4, 1.), size_y=1.6).visible_camera = False
    if light == "night": area("bedfill", (.05, -8.45, 1.7), .5, 1.3, (.60, .74, 1), (.0, -7.5, .4)).visible_camera = False
    if light == "lamp": area("moon", (-1.40, -6.75, 1.5), 1.6, .8, (.52, .66, 1), (.4, -5.4, 1.), size_y=1.6).visible_camera = False
    if clock:
        box("shelf", (.34, .24, .32), (-.66, -5.16, .16), M["wood"], .006); box("ck", (.205, .07, .092), (-.66, -5.17, .367), M["black"], .010, (0, 0, .22)); face = Vector((-.66 + .0355 * math.sin(.22), -5.17 - .0355 * math.cos(.22), .3445)); ck = []
        for t0, s in clock: o = text(s, .066, face, (math.pi / 2, 0, .22), plain("led", (1, .16, .07), .5, 0, 3.2), "CENTER", "clock"); ck.append((t0, o))
        area("ckglow", face + Vector((.01, -.05, .03)), .10, .035, (1, .16, .07), face + Vector((.1, -1, -.2))).visible_camera = False; return ck
def clock_keys(ck, n):
    for i, (t0, o) in enumerate(ck):
        e = ck[i + 1][0] if i + 1 < len(ck) else 1e9
        for f in range(-1, n + 1): o.hide_render = not (t0 <= f / FPS < e); o.keyframe_insert("hide_render", frame=f)
def tucked(M, D, L, xc, mode):
    """Smooth blanket with her body under it, tucked in on both sides. mode 'tucked' = edge at the chest, 'chin' = higher up."""
    y0 = -7.93 if mode == "tucked" else -8.02; y1 = BY1 + .03; nx, ny = 200, 240; v, f = [], []; side = .20; w = BX1 - BX0; tot = w + 2 * side
    def top(x, y):
        q = (y - y0) / (y1 - y0); leg = 1 - .12 * ease(q, .35, .6); b = (.150 - .035 * ease(q, .10, .40) - .03 * ease(q, .5, .85) + .070 * ease(q, .84, .92) * (1 - ease(q, .95, 1.0))) * (1 - ease(q, .965, 1.)); s = .245 * leg
        d = abs(x - xc); g = math.exp(-(d / s) ** 2.2); tight = max(0, 1 - max(0, d - s) / .42)
        return BT + .022 + b * max(g, .42 * tight * tight) + .0022 * noise.noise((x * 5, y * 3, 2)) + .0035 * abs(noise.noise((x * 2 + y * 3, y * 9, 7))) * tight
    for j in range(ny + 1):
        y = y0 + (y1 - y0) * j / ny
        for i in range(nx + 1):
            s = tot * i / nx - side; u = min(max(s, 0), w); x = BX0 + u; z = top(x, y); r = .03
            if s < 0: x -= .010 + .006 * noise.noise((y * 6, 3, s * 5)); z = z + s
            if s > w: x += .010; z = z - (s - w)
            v.append((x, y, z))
    for j in range(ny):
        for i in range(nx): a = j * (nx + 1) + i; f.append((a, a + 1, a + nx + 2, a + nx + 1))
    me = bpy.data.meshes.new("blanket"); me.from_pydata(v, [], f); me.polygons.foreach_set("use_smooth", [True] * len(f)); me.materials.append(D); o = link(bpy.data.objects.new("blanket", me)); s = o.modifiers.new("sm", "SMOOTH"); s.factor = .5; s.iterations = 3; s = o.modifiers.new("s", "SOLIDIFY"); s.thickness = .016; s.offset = 1
    v, f = [], []; k = 16; W_ = .24   # the sheet is folded over the edge, dead straight
    for j in range(k + 1):
        t = j / k; y = y0 - .012 + W_ * t if t > .12 else y0 - .012 - .004 * math.sin(t / .12 * 3.14)
        for i in range(nx + 1): s = tot * i / nx - side; u = min(max(s, 0), w); x = BX0 + u + (-.012 if s < 0 else .012 if s > w else 0); z = top(BX0 + u, max(y, y0)) + (s if s < 0 else -(s - w) if s > w else 0) + .026 - .012 * (1 if t < .06 else 0); v.append((x, y, z))
    for j in range(k):
        for i in range(nx): a = j * (nx + 1) + i; f.append((a, a + 1, a + nx + 2, a + nx + 1))
    me = bpy.data.meshes.new("fold"); me.from_pydata(v, [], f); me.polygons.foreach_set("use_smooth", [True] * len(f)); me.materials.append(L); o = link(bpy.data.objects.new("fold", me)); s = o.modifiers.new("s", "SOLIDIFY"); s.thickness = .005; return o
def hold_phone(r, c, fr, ph, eye):
    """The phone lies on the fingers, screen away from the palm. → base location"""
    f, a, m = fr; up = (f * math.cos(.16) + a * math.sin(.16)).normalized(); ph.rotation_mode = "QUATERNION"; ph.rotation_quaternion = Matrix((up.cross(m), up, m)).transposed().to_quaternion(); ph.location = c - a * .004 + up * .012 + m * .002; return ph.location.copy()

# ---------- the shots ----------
Vx = Vector
def lock_hand(n, turn, t0, t1, a, b, off=.8, x=.026):
    """Her right hand comes in, turns the long brass turn, leaves."""
    r, c, _ = arm("her", (-.46, .80, .24), (-1, -.25, -.15), "pinch", (-.16, 1, .10), 1.6); bpy.context.view_layer.update(); q = turn.matrix_world.translation.copy(); hand_to(r, c, q + Vx((0, -.012, 0))); bpy.context.view_layer.update(); B = r.matrix_world.copy()
    for f in range(-1, n + 1):
        t = f / FPS; k = ease(t, t0, t1); key(turn, f, rotation_euler=Euler((0, math.radians(a + (b - a) * k), 0)))
        turn_hand(r, B, q, f, (-20 + 46 * k) * (1 if b > a else -1), Vx((.07, -.16, -.10)) * (1 - ease(t, t0 - .55, t0 - .05)) + Vx((.16, -.46, -.62)) * ease(t, t1 + .12, t1 + off + .12))
    return r
LOCK1 = (.78, 1.15)
C_POS, C_LOOK = Vx((-.20, -.62, 1.47)), Vx((-.335, -.04, 1.20))
def lock1(n=N("lock1")):
    """Upright, a hand, level. This picture teaches the whole film."""
    film(n, exposure=.9); M = mats(); H = hall(M, locked=False); lock_hand(n, H["turn"], *LOCK1, 0, 90); shoot(n, lambda t: C_POS, lambda t: C_LOOK, 30, -1, amp=.55, seed=11, fstop=5.6)
def lock2(n=N("lock2")):
    film(n, exposure=.85); M = mats(); hall(M, locked=False); shoot(n, lambda t: C_POS, lambda t: C_LOOK, 30, -1, amp=.35, seed=11, fstop=5.6)
def alone(n=N("alone")):
    film(n, exposure=1.); M = mats(); hall(M); coat_hooks(M); shoot(n, lambda t: (.12, -4.78 + .05 * t, 1.57), lambda t: (-.04, 0, 1.02), 20, 0, amp=.7, seed=12)
def bags(n=N("bags")):
    """Back to the open door for the second bag. Nobody mentions it."""
    film(n, exposure=1.); M = mats(); hall(M, door=88, locked=False, kitchen=95); coat_hooks(M); go = lambda t: .95 * t
    shoot(n, lambda t: (.30 - .22 * ease(t, 0, 1.6), -4.05 + go(t), 1.58), lambda t: mix((.05, -1.2, 1.0), (.0, .9, .98), ease(t, .1, 1.2)), 22, 1, walk=1., seed=13)
def mark_cam(n, look=None, amp=.6, seed=14, back=None):
    """Mark A. The same camera in dark1, dark2, inside, only and last."""
    P0 = Vx((.02, MARK, EYE)); L0 = P0 + Vx((-.02, math.cos(math.radians(14)), -math.sin(math.radians(14)))) * 1.18
    return shoot(n, lambda t: P0 + (back(t) if back else Vx()), look or (lambda t: L0), 20, 0, amp=amp, seed=seed, fstop=5.6, focus=lambda t: 1.15)
A_LOOK = Vx((.02, MARK, EYE)) + Vx((-.02, math.cos(math.radians(14)), -math.sin(math.radians(14)))) * 1.18
T1 = (.35, .75, 1.7, 4.3)   # turn from, to, stands still, light off
def dark1(n=N("dark1")):
    """She locks, steps back, stands. Her shadow is alone on the door. The light goes off."""
    film(n, exposure=.75); M = mats(); H = hall(M, locked=False); lock_hand(n, H["turn"], T1[0], T1[1], 0, 90, .5); leaks(); s = herself(); s0 = s.location.copy(); bk = lambda t: Vx((-.02, .62, 0)) * (1 - ease(t, T1[1] + .20, T1[2]))
    for f in range(-1, n + 1): key(s, f, location=s0 + bk(f / FPS))
    lamp_curve(H, n, lambda t: 1. if t < T1[3] else 0., 2.2); mark_cam(n, lambda t: mix((-.30, 0, 1.18), A_LOOK, ease(t, T1[1] + .1, T1[2])), back=bk)
def tuck_cam(n, t0, t1, end, seed, lens=22, look0=(.5, -7.0, 2.4)):
    return shoot(n, lambda t: mix((.72, -8.14, .80), (.73, -8.10, 1.00), ease(t, t0, t1)), lambda t: mix(look0, end, ease(t, t0, t1)), lens, 2, amp=.6, seed=seed, fstop=5.6)
def tucked1(n=N("tucked")):
    film(n, exposure=.9); M = mats(); hall(M, stairs=False, lamp=0); bedroom(M, "day", [(0, "8:10")]); c = tuck_cam(n, .9, 2.9, (.66, -6.9, .52), 15); lids(c, n, lambda t: 1 - ease(t, .10, .55) + .9 * (ease(t, .75, .85) - ease(t, .85, 1.0)))
def open1(n=N("open1")):
    """Down the hall in the morning. The light comes on by itself. The turn stands upright."""
    film(n, exposure=.95); M = mats(); H = hall(M, locked=False); coat_hooks(M); lamp_curve(H, n, lambda t: 1. if t > .35 else 0.); go = lambda t: 3.95 * ease(t, .15, 3.2) ** 1.05
    shoot(n, lambda t: mix((.10, -4.72 + go(t), 1.58), (-.12, -.80, 1.50), ease(t, 2.0, 3.3)), lambda t: mix((-.05, -.4, 1.05), (-.345, 0, 1.20), ease(t, 1.2, 2.8)), lambda t: 21 + 6 * ease(t, 2.0, 3.6), 0, walk=lambda t: 1 - ease(t, 2.6, 3.3), seed=16)
def notes(M):
    note(0, -.0092, 0, M, .02); note(1.75, -.0092, 0, M, -.03); note(-1.35 + .0035, .72, -math.pi / 2, M, .01)
def note_shot(n=N("note")):
    """A sheet of paper on every door."""
    film(n, exposure=1.05); M = mats(); hall(M, stairs=True); notes(M); model("trashbag", (-.42, .62, 0), .4, .8)
    shoot(n, lambda t: mix((1.45, 1.22, 1.58), (.10, .72, 1.56), ease(t, 1.5, 3.4)), lambda t: mix(mix((1.75, 0, 1.36), (-1.2, .35, 1.30), ease(t, .7, 1.9)), (0, 0, 1.33), ease(t, 1.9, 3.1)), lambda t: 23 + 6 * ease(t, 2.6, 4.), 0, walk=lambda t: ease(t, 1.4, 1.8) - ease(t, 3.0, 3.5), seed=17)
def up_the_stairs(n, seed, basket=False):
    film(n, exposure=1.05); M = mats(); hall(M, door=86, locked=False, stairs=True); notes(M) if False else None; coat_hooks(M); sp = 1.05; y = lambda t: 3.05 - sp * t * .95; z = lambda t: min(0, -.175 * (y(t) - 1.45) / .29)
    if basket:
        b = model("wicker_basket_01", (0, 0, 0), math.pi / 2 * 0, 1.25); c = [cover(-.20, .20, -.15, .15, .06, surface("cotton_jersey", .3, 1., tint=q, world=False), s) for q, s in (((.62, .60, .56), 3.), ((.20, .28, .38), 8.))]; c[1].scale = (.7, .7, .8); c[1].location = (.05, .03, .055); g = link(bpy.data.objects.new("load", None))
        for o in [b] + c: o.parent = g
        for f in range(-1, n + 1): t = f / FPS; key(g, f, location=Vx((.03 + wobble(t, 91, .008), y(t) - .42, z(t) + .98 + .012 * abs(math.sin(t * 5.5)))), rotation_euler=Euler((-.10, 0, .04 + wobble(t, 92, .03))))
    shoot(n, lambda t: (-.03, y(t), z(t) + 1.57), lambda t: (0, y(t) - 2.6, z(t) * .55 + 1.12 - (.12 if basket else 0)), 21, 1 if basket else -1, walk=1.15, seed=seed)
def trash(n=N("trash")): up_the_stairs(n, 18)
def laundry(n=N("laundry")): up_the_stairs(n, 26, True)
PHOTO = (Vx((.25, -3.30, 1.42)), Vx((-.36, 0, 1.12)))   # phone lens for the lock photo
def lockphoto(n=1):
    """The picture on her phone. Rendered once, saved as blender/assets/hall_photo.jpg. The closet stands open a hand's width."""
    sc = film(4, exposure=.8); M = mats(); hall(M, gap=.17); coat_hooks(M); sc.render.resolution_x = 900; camera(*PHOTO, 22, .8, 11, 3.3)
def photo(n=N("photo")):
    """She locks the door, steps back and takes a picture of the lock. The closet is on it."""
    film(n, exposure=.95); M = mats(); H = hall(M, locked=True, gap=.17); coat_hooks(M); r, c, ax = arm("her", (-.30, .72, .42), (-.07, -.45, .16), "phone", (-.25, .35, .9)); r0 = hand_to(r, c, (.13, -3.10, 1.36)); bpy.context.view_layer.update(); ph = phone("hall_photo.jpg", 1., strength=1.); p0 = hold_phone(r, Vx((.13, -3.10, 1.36)), ax, ph, (.06, -3.55, 1.52))
    for f in range(-1, n + 1): t = f / FPS; w = Vx((wobble(t, 81, .008), wobble(t, 82, .006), wobble(t, 83, .008))) - Vx((-.10, .16, .34)) * (1 - ease(t, 1.1, 1.9)); key(r, f, location=r0 + w); key(ph, f, location=p0 + w)
    fl = area("flash", (.0, -3.0, 1.45), .05, 0, (1, 1, 1), (-.2, 0, 1.2))
    shoot(n, lambda t: (.02, -1.15 - 2.40 * ease(t, .1, 1.7), 1.56), lambda t: mix((-.3, 0, 1.18), (.0, 0, 1.16), ease(t, .3, 1.4)), 23, 0, walk=lambda t: 1 - ease(t, 1.3, 1.8), seed=19, focus=lambda t: 3.0 - 2.5 * ease(t, 1.7, 2.3))
def in_bed_phone(n, M, seed, img="hall_photo.jpg"):
    eye = Vx((.72, -8.14, .82)); at = Vx((.70, -7.80, .98)); r, c, ax = arm("her", (-.48, .50, .62), (.02, -.34, -.16), "phone", (-.30, .10, .95), 2.); r0 = hand_to(r, c, at); bpy.context.view_layer.update(); ph = phone(img, 1., strength=1.3); p0 = hold_phone(r, at, ax, ph, eye); bpy.data.objects["ph_glow"].data.energy = .16; return eye, r, r0, ph, p0
def asleep(n=N("asleep")):
    """The photo on the screen. The hand gets heavy, the eyes close."""
    film(n, exposure=1.5); M = mats(); hall(M, stairs=False, lamp=0); bedroom(M, "lamp"); eye, r, r0, ph, p0 = in_bed_phone(n, M, 20)
    for f in range(-1, n + 1): t = f / FPS; w = Vx((wobble(t, 84, .006), wobble(t, 85, .005), wobble(t, 86, .006) - .045 * ease(t, .8, 1.4) + .035 * ease(t, 1.4, 1.6) - .16 * ease(t, 1.9, 2.8))); key(r, f, location=r0 + w); key(ph, f, location=p0 + w)
    c = shoot(n, lambda t: eye, lambda t: Vx((.70, -7.80, 1.0)) - Vx((0, 0, .05)) * ease(t, 1.4, 2.6), 27, 3, amp=.5, seed=20, fstop=5.6); lids(c, n, lambda t: .55 * (ease(t, .7, 1.2) - ease(t, 1.35, 1.6)) + ease(t, 1.55, 2.4))
def charger(n=N("charger")):
    """Empty hand. The phone lies on its cable, exactly parallel to the edge. The blanket reaches her chin."""
    film(n, exposure=.9); M = mats(); hall(M, stairs=False, lamp=0); bedroom(M, "day", None, "chin"); r, c, ax = arm("her", (-.55, .78, .22), (-.25, -.55, .80), "empty", (-.45, .85, .35), 3.); r0 = hand_to(r, c, (.44, -7.60, .70)); [key(r, f, location=r0 + Vx((.58, -.50, .13)) * ease(f / FPS, 1.0, 1.6)) for f in range(-1, n + 1)]; ph = phone(None, cable=True); ph.location = NS + Vx((.06, .03, .001))
    c = shoot(n, lambda t: mix(mix((.70, -8.13, .86), (.64, -8.12, .98), ease(t, 1.2, 2.1)), (.73, -8.10, 1.0), ease(t, 4.2, 5.2)), lambda t: mix(mix((.46, -7.58, .66), (.0, -7.52, .44), ease(t, 1.2, 1.9)), (.66, -7.0, .56), ease(t, 4.1, 5.1)), lambda t: 28 - 5 * ease(t, 4.1, 5.2), 2, amp=.6, seed=21); lids(c, n, lambda t: 1 - ease(t, .05, .4))
ZOOM = (.502, .512, .13)   # where the lock is in the photo (u, v from the lower left) and the width of the zoomed part
def compare(n=N("compare")):
    """Phone next to the lock. Level on the screen, upright on the door."""
    film(n, exposure=.85); M = mats(); hall(M, locked=False); at = Vx((-.155, -.36, 1.20)); eye = Vx((-.10, -.80, 1.43)); r, c, ax = arm("her", (-.45, .70, .42), (.05, -.44, .23), "phone", (-.30, .45, .85)); r0 = hand_to(r, c, at); bpy.context.view_layer.update(); ph = phone("hall_photo.jpg", 1.); p0 = hold_phone(r, at, ax, ph, eye); mp = bpy.data.materials["screen"].node_tree.nodes["zoom"]
    for f in range(-1, n + 1):
        t = f / FPS; w = Vx((wobble(t, 87, .006), wobble(t, 88, .005), wobble(t, 89, .006))) + Vx((.10, -.05, -.22)) * (1 - ease(t, .1, .9)); key(r, f, location=r0 + w); key(ph, f, location=p0 + w); k = ease(t, 1.5, 2.5); s = sv = 1 + (ZOOM[2] - 1) * k; mp.inputs["Scale"].default_value = (s, sv, 1); mp.inputs["Location"].default_value = (mix((0, 0, 0), (ZOOM[0] - ZOOM[2] / 2, ZOOM[1] - ZOOM[2] / 2, 0), k)); [mp.inputs[i].keyframe_insert("default_value", frame=f) for i in ("Scale", "Location")]
    shoot(n, lambda t: eye, lambda t: mix((-.22, -.1, 1.20), (-.30, -.05, 1.20), ease(t, 3.2, 3.9)), 27, -1, amp=.5, seed=22, fstop=2.8, focus=lambda t: .46 + .34 * ease(t, 3.1, 3.6))
def call(n=N("call")):
    """At the shut window, the street three floors down."""
    film(n, exposure=.35); M = mats(); hall(M, stairs=False, lamp=0, kitchen=95); kitchen_room(M, day=20, sky=False); street(M, True)
    shoot(n, lambda t: mix((3.98, -4.62, 1.57), (4.30, -4.58, 1.57), ease(t, .8, 2.2)), lambda t: mix((4.52, -4.02, 1.46), (16., -5.2, GROUND + 4.5), ease(t, 1.0, 2.3)), 24, 0, amp=.7, seed=23, focus=lambda t: .8 + 9 * ease(t, 1.1, 2.1))
def wedge(n=N("wedge")):
    """The chair goes under the handle. One pull: it holds."""
    film(n, exposure=.85); M = mats(); H = hall(M, locked=True, kitchen=95, chair=True); ch = model("dining_chair_02", (0, 0, 0), 0, 1.04); a, ra, _ = None, None, None; r, c, ax = arm("her", (-.55, .76, -.30), (0, -.15, -1), "hook", (-.30, .95, -.18), elbow=(-.50, .72, -.50), sleeve=.60); r0 = hand_to(r, c, (-.10, -.62, 1.02)); px = -.30
    for f in range(-1, n + 1):
        t = f / FPS - .55; k = ease(t, .25, 1.25); g = math.radians(-17 * k); y = -.80 + .37 * k; jam = .012 * math.sin(max(0, t - 1.35) * 30) * math.exp(-max(0, t - 1.35) * 9) if t > 1.35 else 0; pull = .012 * (ease(t, 2.55, 2.7) - ease(t, 2.8, 2.95)); R = Euler((g, 0, 0)).to_matrix(); piv = Vx((0, .26, 0)); key(ch, f, rotation_euler=Euler((g, 0, 0)), location=Vx((px, y, 0)) - R @ piv + piv * 0 + Vx((0, 0, jam)))
        top = Vx((px, y, 0)) + R @ (Vx((.13, .24, 1.00)) - piv); lv = Vx((-.300, -.100, 1.053)); at = mix(top, lv, ease(t, 1.75, 2.3)) + Vx((0, -.10, .06)) * (ease(t, 1.7, 2.0) - ease(t, 2.0, 2.3)); key(r, f, location=r0 + at - Vx((-.10, -.62, 1.02)) + Vx((0, -pull, 0)))
        key(H["hinge"], f, rotation_euler=Euler((0, 0, math.radians(.35 * (pull / .012)))))
    shoot(n, lambda t: mix((.0, -1.46, 1.60), (-.02, -1.04, 1.58), ease(t, .85, 2.05)), lambda t: mix((-.20, -.55, .90), (-.26, -.05, 1.02), ease(t, 1.45, 2.55)), 24, 0, amp=.8, seed=24)
D_EYE, D_LOOK = Vx((.262, -7.92, .575)), Vx((-.13, -5.02, .20))
def gap_cam(n, look=None, amp=.35, seed=30, crawl=0.):
    return shoot(n, lambda t: D_EYE + Vx((-.012, .10, -.003)) * crawl, look or (lambda t: D_LOOK), 35, 5, amp=amp, seed=seed, fstop=4, focus=lambda t: 2.85)
def gap_set(M, light, clock, **k):
    H = hall(M, stairs=False, **k); ck = bedroom(M, light, clock, "tucked"); return H, ck
def gap(n=N("gap")):
    """1:00. 2:00. Black under the door."""
    film(n, exposure=2.5); M = mats(); _, ck = gap_set(M, "night", [(0, "1:00"), (GAP2, "2:00")], lamp=0); clock_keys(ck, n); gap_cam(n)
GAP2 = 6.6
# at 4 o'clock: light on, her look at the phone, he stands at her door, leaves, moves the chair, opens the lock, light off
F4 = dict(on=1.0, hand=3.3, back=7.4, stand=8.6, leave=11.7, scrape=13.0, click=20.75, off=22.5)
def four(n=N("four")):
    """One take. Everything happens in three centimetres of light."""
    film(n, exposure=2.5); M = mats(); H, ck = gap_set(M, "night", [(0, "4:00")]); him = stand("him", (-.10, -4.71, 0), 0, **HIM); black_shoes(); h0 = him.location.copy() - Vx((0, 0, .014)); ph = phone(None); ph.location = NS + Vx((.10, -.02, .001)); ph.rotation_euler.z = -.25
    r, c, ax = arm("her", (-.90, .46, .0), (0, 0, -1), "reach", (-.95, .35, -.02), 2.); r0 = hand_to(r, c, (.40, -7.86, .40)); F = F4
    for f in range(-1, n + 1):
        t = f / FPS; k = ease(t, F["stand"] - .5, F["stand"]) * (1 - ease(t, F["leave"], F["leave"] + .5)); key(him, f, location=h0 + Vx((.0 + .45 * (1 - k), .12 * (1 - k) + 2.2 * (t < F["stand"] - .5 or t > F["leave"] + .5), 0)))
        key(r, f, location=r0 + Vx((-.27, .235, .135)) * (ease(t, F["hand"] + .3, F["hand"] + 1.6) - ease(t, F["back"] - .9, F["back"] - .1)) + Vx((0, 0, .0015 * math.sin(t * 2.2) * (1 - ease(t, F["stand"] - .4, F["stand"])))))
    lamp_curve(H, n, lambda t: 1. if F["on"] <= t < F["off"] else 0.); e = lambda t: ease(t, F["hand"], F["hand"] + .5) - ease(t, F["back"] - .5, F["back"])
    gap_cam(n, lambda t: mix(D_LOOK, (.02, -7.55, .43), e(t)), seed=30)
def sunrise(n=N("sunrise")):
    film(n, exposure=1.7); M = mats(); H, ck = gap_set(M, "dawn", [(0, "7:20")], lamp=0); area("kday", (.62, -4.0, 1.2), .8, 2.2, (.66, .78, 1), (-.6, -4.2, .4), size_y=1.8); gap_cam(n, amp=.45, seed=31)
def open2(n=N("open2")):
    """No chair in front of the door."""
    film(n, exposure=.95); M = mats(); H = hall(M, locked=False, kitchen=95); kitchen_room(M, day=30); coat_hooks(M); lamp_curve(H, n, lambda t: 1. if t > .15 else 0.)
    shoot(n, lambda t: (.10, -4.6 + 2.0 * ease(t, 0, 2.1), 1.58), lambda t: mix((-.05, 0, .95), (-.20, 0, 1.12), ease(t, .25, 1.2)), lambda t: 22 + 5 * ease(t, .4, 1.5), 0, walk=1., seed=32)
def chair(n=N("chair")):
    """Four chairs. All pushed in."""
    film(n, exposure=.75); M = mats(); hall(M, stairs=False, kitchen=95); kitchen_room(M, day=55); shoot(n, lambda t: mix((.62, -3.92, 1.57), (.98, -3.98, 1.55), ease(t, 0, 1.2)), lambda t: mix((1.6, -4.2, 1.2), (2.20, -4.92, .66), ease(t, .1, 1.1)), 19, 0, amp=.7, walk=lambda t: 1 - ease(t, .7, 1.2), seed=33)
def bone(r, b): return r.matrix_world @ r.pose.bones[b].tail
def cop(name, loc, rz, L=DOWN, R=DOWN):
    """An officer in navy with black gloves. Always framed below the chin."""
    c = stand(name, loc, rz, L, R, **dict(COP, hair=None)); navy_clothes(); gl = plain("glove_" + name, (.016, .016, .018), .78); b = bpy.data.objects[name]
    for s in b.material_slots: s.material = gl
    cl = plain("copsleeve_" + name, (.012, .016, .032), .82)
    for sd in "LR": sleeve_on(b, name + sd, .93, sd, cl, .016)
    return c
def search(n=N("search")):
    """Torches. An officer slides the closet open: coats, nobody. No faces."""
    film(n, exposure=.8); M = mats(); so = lambda t: .50 * ease(t, 1.35, 2.2); hall(M, door=86, locked=False, kitchen=95, slide=so, n=n)
    r = cop("copa", (-.02, -1.86, 0), -math.pi / 2, R=((.02, -.60, -.80), (.02, -.93, -.36))); r.location += Vx((-.585, -1.665, 1.03)) - bone(r, "finger3-3.R"); r0 = r.location.copy(); a, b = torch("t1", 20), torch("t2", 30)
    for f in range(-1, n + 1):
        t = f / FPS; o = 1 - ease(t, .5, 1.25); key(r, f, location=r0 + Vx((.16, .05, .0)) * o + Vx((0, -so(t), 0)) + Vx((.30, -.25, 0)) * ease(t, 2.5, 3.4))
        aim(a, f, (.42, -1.25, 1.42), mix((-.62, -1.75, 1.2), (-1.0, -2.15, 1.15 + .25 * math.sin(t * 1.3)), ease(t, 1.5, 2.6)) + Vx((0, wobble(t, 95, .12), wobble(t, 96, .12)))); aim(b, f, (.1, .9, 1.4), Vx((-.35 + .5 * math.sin(t * 1.1), -3.4, 1.0 + .5 * math.sin(t * .8 + 1))))
    shoot(n, lambda t: mix((.34, -1.10, 1.52), (.22, -1.22, 1.52), ease(t, 1.8, 3.6)), lambda t: mix((-.62, -1.70, 1.00), (-.80, -1.95, 1.10), ease(t, 1.5, 2.8)), lambda t: 29 - 3 * ease(t, 2.0, 3.5), 0, amp=1., seed=34)
def sleepwalk(n=N("sleepwalk")):
    """The second officer writes it down."""
    film(n, exposure=.8); M = mats(); hall(M, door=86, locked=False, kitchen=95, slide=lambda t: .5, n=n); r = cop("copb", (.10, -2.10, 0), math.pi, L=((.10, -.28, -.95), (-.42, -.88, .12)), R=((.16, -.22, -.95), (-.50, -.84, .16)))
    page = plain("nbpaper", (.62, .60, .53), .8); ink = plain("nbink", (.05, .06, .15), .7); nb = group("notebook", [box("nb", (.100, .012, .150), (0, 0, 0), plain("nbcover", (.02, .02, .025), .5), .003), box("nbp", (.095, .004, .145), (0, -.007, 0), page, .001)] + [box("ln", ((.075, .068, .072, .05, .075)[i % 5], .0005, .0016), (-.002 * (i % 3), -.0092, .055 - .013 * i), ink, 0) for i in range(6)])
    pl, pr = bone(r, "finger3-1.L"), bone(r, "finger2-2.R"); n0 = pl + Vx((.030, .035, .028)); nb.rotation_mode = "XYZ"; nb.rotation_euler = Matrix(((1, 0, 0), (0, -.17, .985), (0, -.985, -.17))).to_euler(); pen = cyl("pen", .0042, .135, (0, 0, 0), plain("penm", (.02, .03, .10), .25)); tip = n0 + Vx((.012, .012, .014)); pd = (pr + Vx((0, 0, .02)) - tip).normalized(); pen.rotation_euler = pd.to_track_quat("Z", "Y").to_euler(); p0 = tip + pd * .0675; b = torch("t2", 30); s0 = r.location.copy(); fill = area("fill", (.25, -.75, 2.0), .5, 9, (.85, .94, 1), (.1, -2.1, 1.1)); fill.visible_camera = False
    bpy.context.view_layer.update(); hit = bpy.context.scene.ray_cast(bpy.context.evaluated_depsgraph_get(), Vx((-.005, -1.5, 1.375)), Vx((0, -1, 0)))
    if hit[0]: sv = plain("silver", (.62, .60, .52), .32, 1.); h0 = hit[1] + Vx((0, .003, 0))
    if hit[0]:
        bs = [cyl("badge", .021, .005, h0, sv, (math.pi / 2, 0, 0), 8, .0012), cyl("badge2", .0145, .0075, h0, plain("badgeblue", (.02, .04, .12), .4), (math.pi / 2, 0, 0), 48, .001), cyl("badge3", .0075, .0105, h0, sv, (math.pi / 2, 0, 0), 6, .001), box("badge4", (.030, .004, .008), h0 - Vx((0, 0, .025)), sv, .0015)]; bpy.context.view_layer.update()
        for bd in bs: bd.parent = r; bd.matrix_parent_inverse = r.matrix_world.inverted()
    for f in range(-1, n + 1):
        t = f / FPS; w = Vx((wobble(t, 93, .004), wobble(t, 92, .004), wobble(t, 94, .004))); k = 1 - ease(t, 1.35, 1.6); key(r, f, location=s0 + w); key(nb, f, location=n0 + w); key(pen, f, location=p0 + w + Vx((.003 * math.sin(t * 21) + .010 * math.sin(t * 3), .003 * math.cos(t * 17), 0)) * k + Vx((0, 0, .012)) * (1 - k)); aim(b, f, (.1, .9, 1.4), Vx((-.45 + .3 * math.sin(t * 1.1), -3.4, 1.0 + .3 * math.sin(t * .8 + 1))))
    shoot(n, (lambda t: (.12, -1.08, 1.53)), lambda t: mix((.10, -1.80, 1.12), (.10, -1.82, 1.15), ease(t, 1.5, 2.6)), 36, 0, amp=1., seed=35, focus=.75)
def smith(n=N("smith")):
    """The locksmith bends over the old lock with a small light. From behind, no face."""
    film(n, exposure=.85); M = mats(); hall(M, locked=False); coat_hooks(M); s = stand("smith", (.20, -.62, 0), math.pi, ((.16, -.55, -.82), (.62, -.78, .02)), ((.10, -.25, -.95), (-.25, -.85, .10)), age=.55, muscle=.55, weight=.6, height=.55, skin="middleage_caucasian_male", clothes=("male_worksuit01", "shoes04"), hair="short04")
    for a, b in (("spine03", 9), ("spine02", 9), ("neck02", 16)): P.bend(s, a, (1, 0, 0), b)
    bpy.context.view_layer.update(); s.location += Vx((-.285, -.215, 1.150)) - bone(s, "finger2-2.L"); bpy.context.view_layer.update(); s0 = s.location.copy(); h = bone(s, "finger2-2.L"); print("SMITH feet at", round(s0.z, 3), "x", round(s0.x, 3), "y", round(s0.y, 3), flush=True)
    d = (Vx((-.375, -.06, 1.23)) - h).normalized(); pen = cyl("penlight", .0065, .115, h + d * .015, plain("penblack", (.02, .02, .022), .35, .4), (0, 0, 0), 48, .0015); pen.rotation_euler = d.to_track_quat("Z", "Y").to_euler(); p0 = pen.location.copy(); l = torch("tpen", 5); l.data.spot_size = math.radians(50)
    for f in range(-1, n + 1):
        t = f / FPS; w = Vx((wobble(t, 71, .006), wobble(t, 72, .004), wobble(t, 73, .005))); key(s, f, location=s0 + w); key(pen, f, location=p0 + w); aim(l, f, h + d * .08 + w, Vx((-.375, -.06, 1.23)) + w * 2)
    shoot(n, lambda t: mix((-.22, -1.62, 1.58), (-.30, -1.16, 1.50), ease(t, .3, 4.6)), lambda t: mix((-.16, -.2, 1.22), (-.33, -.05, 1.20), ease(t, .6, 4.6)), lambda t: 25 + 5 * ease(t, .6, 4.6), 0, amp=.7, seed=45)
INNER = (2.62, 3.0)
def inner(n=N("inner")):
    """The turn, the way she sees it every night. Then her own hand on it: it fits."""
    film(n, exposure=.9); M = mats(); H = hall(M, locked=False); lock_hand(n, H["turn"], *INNER, 0, 90); shoot(n, lambda t: mix(C_POS, (-.24, -.50, 1.42), ease(t, 0, 3.2)), lambda t: mix(C_LOOK, (-.35, -.04, 1.215), ease(t, 0, 3.2)), 30, -1, amp=.4, seed=46, fstop=5.6)
def toolbox(M, loc, rz):
    return model("metal_toolbox", loc, rz, 1.1)
def toolbox_own(M, loc, rz):
    red = plain("toolred", (.42, .035, .025), .32, .2); k = M["black"]; st = M["steel"]; a = [box("tb", (.46, .22, .17), (0, 0, .09), red, .008), box("tl1", (.45, .115, .055), (0, .175, .235), red, .006, (.10, 0, 0)), box("tl2", (.45, .115, .055), (0, -.175, .235), red, .006, (-.10, 0, 0)), box("tin1", (.43, .10, .004), (0, .175, .258), k, 0, (.10, 0, 0)), box("tin2", (.43, .10, .004), (0, -.175, .258), k, 0, (-.10, 0, 0)), box("tin3", (.43, .20, .004), (0, 0, .172), k, 0)] + [bar("tarm", (x, s * .10, .12), (x, s * .17, .22), .004, st) for x in (-.232, .232) for s in (-1, 1)]
    for i in range(5): a.append(bar("tool", (-.17 + .07 * i, -.21, .275), (-.13 + .07 * i, -.14, .272), .0065, plain("grip", ((.8, .45, .02), (.05, .2, .5), (.6, .05, .04))[i % 3], .4))); a.append(bar("tool2", (-.13 + .07 * i, -.14, .272), (-.115 + .07 * i, -.115, .271), .0025, st))
    a += [bar("wrench", (-.15, .03, .184), (.12, -.02, .184), .008, st), bar("hammer", (-.12, -.06, .186), (.15, -.05, .186), .010, M["wood"]), box("hhead", (.03, .10, .028), (.155, -.05, .190), st, .004)]; return group("toolbox", a, loc, (0, 0, rz))
def lockjob(n=N("lockjob")):
    """The door stands wide open, tools on the floor. Nobody there."""
    film(n, exposure=1.); M = mats(); hall(M, door=84, new=True, kitchen=95); toolbox(M, (-.22, -.85, 0), .25); o = [cyl("ol1", .034, .012, (0, 0, .006), M["brass"]), cyl("ol2", .012, .026, (0, 0, .020), M["brass"]), box("ol3", (.088, .015, .013), (0, 0, .036), M["brass"], .006)]; group("oldlock", o, (.16, -1.18, 0), (0, 0, .7)); bar("sd", (.05, -1.32, .012), (.17, -1.38, .012), .011, plain("sdg", (.8, .45, .02), .4)); bar("sd2", (.17, -1.38, .010), (.29, -1.44, .006), .0032, M["steel"]); box("cloth", (.62, .5, .006), (-.12, -1.0, .003), surface("rough_linen", .3, 1., tint=(.42, .40, .36), world=True), .002, (0, 0, .15))
    shoot(n, lambda t: (.12, -3.55 + .1 * t, 1.57), lambda t: (.0, -.2, .86), 22, 0, amp=.8, seed=35)
REFL = float(os.environ.get("REFL", 1.45))
def glow(n=N("glow")):
    """The van, three floors down. In the glass the hall light comes on behind her."""
    film(n, exposure=1.9); M = mats(); H = hall(M, stairs=False, door=84, kitchen=97, new=True, chair=True); kitchen_room(M); street(M, False); x0 = WX + .28; van(M, x0 + S + 3.7, -4.9, math.pi / 2); s = stand("smith", (x0 + S + 2.2, -5.05, GROUND + .12), math.pi / 2, ((.12, -.55, -.80), (.05, -.95, -.1)), ((.12, -.45, -.85), (.05, -.95, .05)), age=.55, muscle=.55, weight=.6, height=.55, skin="middleage_caucasian_male", clothes=("male_worksuit01", "shoes04"), hair="short04"); s0 = s.location.copy()
    for a, b in (("spine03", 10), ("spine02", 10), ("neck02", 12)): P.bend(s, a, (1, 0, 0), b)
    for f in range(-1, n + 1): t = f / FPS; key(s, f, location=s0 + Vx((.05 * ease(t, .5, 1.6) - .06 * ease(t, 3., 4.4), .16 * ease(t, .6, 2.) - .10 * ease(t, 3.4, 4.8), 0)), rotation_euler=Euler((0, 0, math.pi / 2 + .25 * (ease(t, .4, 1.4) - ease(t, 2.8, 4.)))))
    lamp_curve(H, n, lambda t: 1. if t >= REFL else 0.); shoot(n, lambda t: (4.12, -4.98, 1.60), lambda t: (12.0, -5.05, -2.95), 24, 0, amp=.4, seed=36, fstop=5.6, focus=lambda t: 11.)
def newkey(n=N("newkey")):
    """The new lock has no turn. Only a keyhole, and one key."""
    film(n, exposure=.85); M = mats(); hall(M, new=True); q = Vx((-.375, -.071, 1.23)); r, c, ax = arm("her", (-.46, .80, .24), (-1, -.25, -.15), "pinch", (-.16, 1, .10), 1.6); k = her_key(M, 1.25); r0 = hand_to(r, c, q + Vx((0, -.004, 0))); eye = Vx((-.14, -.60, 1.44))
    for f in range(-1, n + 1):
        t = f / FPS; tw = 90 * (ease(t, .5, .85) + ease(t, 1.15, 1.5) - ease(t, 1.55, 1.78) - ease(t, 1.78, 2.0)); out = ease(t, 2.05, 2.5); up = ease(t, 2.4, 3.2); off = Vx((0, -.06, 0)) * out + (Vx((-.17, -.27, 1.335)) - q - Vx((0, -.06, 0))) * up
        key(k, f, location=q + Vx((0, .004, 0)) + off, rotation_euler=Euler((math.radians(-90 + 50 * up), math.radians(0), 0))); key(r, f, location=r0 + off + Vx((.004 * math.sin(math.radians(tw)), 0, 0)))
    shoot(n, lambda t: eye, lambda t: mix((-.35, -.05, 1.21), (-.19, -.27, 1.315), ease(t, 2.4, 3.2)), 31, -1, amp=.45, seed=37, fstop=4, focus=lambda t: .58 - .26 * ease(t, 2.4, 3.1))
def wrist(n=N("wrist")):
    """The key on her wrist. Then morning: blanket up to the chin, the key is still there. She looks at the key."""
    film(n, exposure=.95); M = mats(); hall(M, stairs=False, lamp=0); bedroom(M, "day", None, "chin"); mo = [bpy.data.objects[x] for x in ("day", "day2")]; nl = area("bedside", (-.25, -7.9, 1.0), .16, 9, (1, .70, .42), (.7, -7.8, .8)); r, c, ax = arm("her", (-.38, .62, .58), (-.45, -.55, .55), "relax", (-.40, .60, .68), 1.5); at = Vx((.70, -7.74, 1.06)); hand_to(r, c, at); O = key_on_wrist(M, r, "her"); B = [o.location.copy() for o in O]; C = WR
    for f in range(-1, n + 1):
        t = f / FPS; w = Vx((wobble(t, 97, .005), wobble(t, 98, .004), wobble(t, 99, .005))); dn = ease(t, C - .5, C) * (1 - ease(t, C + .75, C + 1.6)); carry(O, B, f, w + Vx((.46, -.20, -.04)) * dn)
        for o in mo: o.data.energy = (34 if o.name == "day" else 9) * (t >= C); o.data.keyframe_insert("energy", frame=f)
        nl.data.energy = 9 * (t < C); nl.data.keyframe_insert("energy", frame=f)
    c = shoot(n, lambda t: (.72, -8.13, .90 + .08 * ease(t, C + .2, C + 1.2)), lambda t: mix((.70, -7.74, 1.0), mix((.68, -7.0, .60), (.70, -7.74, 1.02), ease(t, C + .85, C + 1.6)), float(t >= C)), lambda t: 26 - 3 * (t >= C) + 4 * ease(t, C + 1.1, C + 2.1), 2, amp=.55, seed=38, focus=lambda t: .40 if t < C or t > C + 1.2 else 1.2); lids(c, n, lambda t: ease(t, C - .55, C - .08) - ease(t, C + .12, C + .6))
WR = 4.55
def key_arm(M, at=Vx((.115, -.655, 1.345)), name="her"):
    """Mark A, new lock: the raised hand with the key on the wrist. It must not move. → objects"""
    r, c, ax = arm(name, (-.30, .62, .42), (-.85, -.35, .10), "hold", (-.34, .66, .36)); hand_to(r, c, at); return key_on_wrist(M, r, name, .050, 1.2)
def locked(n=N("locked")):
    """She walks, the light comes on, the door does not open. Forehead on the wood. Then back to mark A."""
    film(n, exposure=.85); M = mats(); H = hall(M, new=True); coat_hooks(M); lamp_curve(H, n, lambda t: 1. if t > LK[0] else 0.); a, b, c0 = LK[1:]; go = lambda t: .45 + 3.33 * ease(t, .1, a) ** 1.03
    eye = lambda t: mix(mix((.08, -4.72 + go(t), 1.57), (.0, -.245, 1.52), ease(t, b, b + .9)), (.02, MARK, EYE), ease(t, c0, c0 + .8)); E = eye(a)
    r, c, ax = arm("her", (-.70, .68, -.20), (0, -.1, -1), "hook", (-.36, .92, -.14), elbow=(-.66, .60, -.42), sleeve=.60); hand_to(r, c, (-.300, -.100, 1.053)); O = key_on_wrist(M, r, "her"); B = [o.location.copy() for o in O]; O2 = key_arm(M, name="hr2"); B2 = [o.location.copy() for o in O2]; s = herself(); s0 = s.location - Vx((.02, MARK, 0))
    for f in range(-1, n + 1):
        t = f / FPS; pr = ease(t, a + .1, a + .3) - ease(t, a + .75, a + .95); e = eye(t); key(s, f, location=s0 + Vx((e.x, e.y - .02, 0)))
        carry(O, B, f, (e - E) * (t < a) + Vx((.22, -.30, -.50)) * (1 - ease(t, a - .55, a)) + Vx((0, -.004 * math.sin(t * 40) * pr, -.018 * pr)) + Vx((.35, -.45, -.55)) * ease(t, b - .3, b + .4)); carry(O2, B2, f, (e - Vx((.02, MARK, EYE))) + Vx((.12, -.15, -.65)) * (1 - ease(t, c0 + .1, c0 + .85)))
    shoot(n, eye, lambda t: mix(mix(mix(mix((-.05, -.3, 1.05), (-.30, 0, 1.12), ease(t, .8, a - .2)), (-.22, -.16, 1.03), ease(t, 4.9, 5.7) - ease(t, 6.7, 7.6)), (.0, .3, 1.36), ease(t, b, b + .9)), A_LOOK, ease(t, c0, c0 + .8)), 21, 0, walk=lambda t: 1 - ease(t, a - .5, a), seed=39, focus=lambda t: max(.22, -.05 - eye(t).y))
LK = (1.2, 2.45, 9.7, 12.75)   # light on, hand on the lever, forehead, step back
def leaks(k=1.):
    """Stairwell light on the edges of the shut front door: a line below, thin lines at the sides."""
    for nm, loc, sx, sy, look, e in (("leak", (0, .42, .10), .86, .10, (0, -.3, .0), 8), ("leakl", (-.62, .30, 1.0), .05, 1.9, (-.40, -.10, 1.0), 12), ("leakr", (.62, .30, 1.0), .05, 1.9, (.40, -.10, 1.0), 10), ("leakt", (0, .30, 2.22), .8, .05, (0, -.10, 1.98), 8)):
        o = area(nm, loc, sx, e * k, (.80, .93, 1), look, size_y=sy); o.visible_camera = False
def on_mark(n, exposure=.75, him=False):
    film(n, exposure=exposure); M = mats(); H = hall(M, new=True, gap=.0, slide=(lambda t: .78 * ease(t, .65, 1.15)) if him else None, n=n); herself(); key_arm(M); leaks(); return M, H
def dark2(n=N("dark2")):
    M, H = on_mark(n); lamp_curve(H, n, lambda t: 1. if t < D2 else 0., 2.2); mark_cam(n, amp=.25, seed=40)
D2 = 1.3
def inside(n=round((DUR["remember"] + DUR["trips"] + DUR["inside"]) * FPS) + 4):
    """Only the outline of the door. One take under remember, trips and inside; the flashes are cut into it (scripts/hall_film.py)."""
    M, H = on_mark(n, .75 + 2.2); lamp_curve(H, n, lambda t: 0.); mark_cam(n, amp=.22, seed=41)
def only(n=N("only")):
    """Only her eyes move: keyhole, key."""
    M, H = on_mark(n, .75 + 2.2); lamp_curve(H, n, lambda t: 0.); g = area("glint", (.08, -.86, 1.13), .05, .012, (.80, .93, 1), (.20, -.69, 1.22)); g.visible_camera = False
    mark_cam(n, lambda t: mix(mix(A_LOOK, (-.30, 0, 1.18), ease(t, 3.0, 3.8)), (.13, -.65, 1.24), ease(t, 5.5, 6.3)), amp=.22, seed=42)
L3 = (.7, 1.2, 3.8)   # closet rail, light, second shadow
def last(n=N("last")):
    """The light comes on. She didn't move."""
    M, H = on_mark(n, .75 + 2.2, True); h = stand("him", (-1.02, -1.86, 0), math.pi, **HIM); shadow_only("him"); h0 = h.location.copy(); sc = bpy.context.scene
    for f in range(-1, n + 1):
        t = f / FPS; k = ease(t, L3[2] - .55, L3[2] + .75); key(h, f, location=h0 + Vx((.60 * k, .11 * k, .006 * math.sin(k * 9) * (1 - k)))); sc.view_settings.exposure = .75 + 2.2 * (1 - ease(t, L3[1] - .001, L3[1] + .30)) if t >= L3[1] else 2.95; sc.view_settings.keyframe_insert("exposure", frame=f)
    lamp_curve(H, n, lambda t: 1. if t >= L3[1] else 0.); mark_cam(n, amp=.12, seed=43)
SHOT = dict(tucked=tucked1, note=note_shot)

if __name__ == "__main__":
    # <shot> <out dir> <pct> <samples> [frames: "all" | "0-164" | "10,60", optionally ":<part>/<parts>"]
    a = sys.argv[sys.argv.index("--") + 1:]; reset(); sc = cycles(pct=int(a[2]), samples=int(a[3]), blur=True); (SHOT.get(a[0]) or globals()[a[0]])(); sc.render.motion_blur_shutter *= FPS / 24
    spec, _, part = (a[4] if len(a) > 4 else "all").partition(":"); fr = list(range(sc.frame_start, sc.frame_end + 1)) if spec == "all" else [int(x) for x in spec.split(",")] if "-" not in spec else list(range(int(spec.split("-")[0]), int(spec.split("-")[1]) + 1))
    if spec != "all": fr = [min(f, sc.frame_end) for f in fr]
    if part: fr = fr[int(part.split("/")[0])::int(part.split("/")[1])]
    os.makedirs(a[1], exist_ok=True)
    for f in fr:
        out = os.path.join(os.path.abspath(a[1]), f"{f:04d}.png")
        if os.path.exists(out): continue
        t0 = time.time(); sc.frame_set(f); sc.render.filepath = out; bpy.ops.render.render(write_still=True); print(f"FRAME {f} {time.time() - t0:.0f}s", flush=True)
