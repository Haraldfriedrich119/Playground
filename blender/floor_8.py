"""floor-8: POV horror in an elevator, photoreal (Cycles). blender -b -P blender/floor_8.py -- <shot> <out dir> <pct> <samples> [frames]
Plan: videos/floor-8/brief.md. The elevator's doors are at y=0, we stand at y=-1.5 and look along +Y; hallways and the shaft start at y=.22. Cloud only (scripts/pg_floor8.sh), never on the Mac."""
import math, os, random, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Euler, Matrix, Vector, noise
import people as P
import hallway_light as HL
from hallway_light import *

ME = dict(gender=0., age=.42, muscle=.4, weight=.4, height=.5, skin="young_caucasian_female", clothes=("female_casualsuit01", "shoes01"), hair="long01")
W, H, D, OW, OH = .80, 2.28, 1.72, .45, 2.06      # elevator: half width, height, depth; half width and height of the door opening
FONT = os.path.join(ROOT, "blender", "assets", "fonts8")

# ---------- materials ----------
def nodes(m): return m.node_tree, m.node_tree.nodes, m.node_tree.nodes["Principled BSDF"]
def nd(nt, kind, **inp):
    n = nt.nodes.new("ShaderNode" + kind)
    for k, v in inp.items():
        if k in ("op",): n.operation = v
        elif k in ("dt",): n.data_type = v
        elif k in ("bt",): n.blend_type = v
        elif k.startswith("i") and k[1:].isdigit(): n.inputs[int(k[1:])].default_value = v
        else: n.inputs[k].default_value = v
    return n
def ramp(nt, src, a, b, lo=0., hi=1.):
    r = nd(nt, "MapRange", i1=a, i2=b, i3=lo, i4=hi); nt.links.new(src, r.inputs[0]); return r.outputs[0]
def brushed(name, col=(.50, .51, .53), rough=.30, dirt=.55, vert=True, seed=0.):
    """Old brushed steel: vertical grain, finger smears, grime at the bottom, a few long scratches."""
    m = plain(name, col, rough, 1.); nt, _, b = nodes(m); L = nt.links; g = nd(nt, "NewGeometry"); pos = g.outputs["Position"]
    def noi(scale, det=4., s=0.):
        mp = nd(nt, "Mapping"); mp.inputs["Scale"].default_value = scale; mp.inputs["Location"].default_value = (seed + s, s, 0); L.new(pos, mp.inputs[0]); n = nd(nt, "TexNoise", Scale=1., Detail=det); L.new(mp.outputs[0], n.inputs["Vector"]); return n.outputs[0]
    grain = noi((420, 420, 3.5) if vert else (3.5, 420, 420), 3.); smear = noi((3.2, 3.2, 2.2), 7., 4.); scr = noi((38, 38, 1.1) if vert else (1.1, 38, 38), 2., 9.)
    z = nd(nt, "SeparateXYZ"); L.new(pos, z.inputs[0]); low = ramp(nt, z.outputs[2], .75, 0., 0., 1.)
    mu = nd(nt, "Math", op="MULTIPLY"); L.new(low, mu.inputs[0]); L.new(ramp(nt, noi((9, 9, 6), 9., 2.), .30, .72), mu.inputs[1]); ad = nd(nt, "Math", op="MULTIPLY_ADD", i1=.45, i2=0.); L.new(ramp(nt, smear, .52, .78), ad.inputs[0]); s = nd(nt, "Math", op="ADD"); s.use_clamp = True; L.new(mu.outputs[0], s.inputs[0]); L.new(ad.outputs[0], s.inputs[1])
    k = nd(nt, "Math", op="MULTIPLY", i1=dirt); L.new(s.outputs[0], k.inputs[0])
    mx = nd(nt, "Mix", dt="RGBA"); L.new(k.outputs[0], mx.inputs[0]); mx.inputs[6].default_value = (*col, 1); mx.inputs[7].default_value = (.085, .070, .052, 1); L.new(mx.outputs[2], b.inputs["Base Color"])
    r1 = nd(nt, "Math", op="MULTIPLY_ADD", i1=.22, i2=rough - .10); L.new(grain, r1.inputs[0]); r2 = nd(nt, "Math", op="MULTIPLY_ADD", i1=.42); L.new(k.outputs[0], r2.inputs[0]); L.new(r1.outputs[0], r2.inputs[2]); L.new(r2.outputs[0], b.inputs["Roughness"])
    hgt = nd(nt, "Math", op="MULTIPLY_ADD", i1=.5); L.new(grain, hgt.inputs[0]); L.new(ramp(nt, scr, .70, .74, 0., -1.6), hgt.inputs[2]); bp = nd(nt, "Bump", Strength=.16, Distance=.0012); L.new(hgt.outputs[0], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"]); return m
def wallpaper(name="wallpaper", a=(.020, .060, .050), b_=(.034, .092, .074), gold=(.30, .20, .07)):
    """Dark green, narrow stripes, an old gold ornament, water stains."""
    m = plain(name, a, .62); nt, _, b = nodes(m); L = nt.links; g = nd(nt, "NewGeometry"); sp = nd(nt, "SeparateXYZ"); L.new(g.outputs["Position"], sp.inputs[0])
    ad = nd(nt, "Math", op="ADD"); L.new(sp.outputs[0], ad.inputs[0]); L.new(sp.outputs[1], ad.inputs[1]); u = ad.outputs[0]; v = sp.outputs[2]
    def wave(src, k, ph=0.): q = nd(nt, "Math", op="MULTIPLY_ADD", i1=k, i2=ph); L.new(src, q.inputs[0]); s = nd(nt, "Math", op="SINE"); L.new(q.outputs[0], s.inputs[0]); return s.outputs[0]
    def op(o, x, y): q = nd(nt, "Math", op=o); L.new(x, q.inputs[0]); L.new(y, q.inputs[1]); return q.outputs[0]
    st = ramp(nt, wave(u, 52.36), -.12, .12); mx = nd(nt, "Mix", dt="RGBA"); L.new(st, mx.inputs[0]); mx.inputs[6].default_value = (*a, 1); mx.inputs[7].default_value = (*b_, 1)
    orn = op("MULTIPLY", wave(u, 52.36, .8), wave(v, 39.27)); fine = op("MULTIPLY", wave(u, 157.08), wave(v, 117.8)); o2 = op("ADD", orn, op("MULTIPLY", fine, orn)); k = ramp(nt, o2, .62, .78)
    m2 = nd(nt, "Mix", dt="RGBA"); L.new(k, m2.inputs[0]); L.new(mx.outputs[2], m2.inputs[6]); m2.inputs[7].default_value = (*gold, 1)
    n = nd(nt, "TexNoise", Scale=1.3, Detail=9.); L.new(g.outputs["Position"], n.inputs["Vector"]); m3 = nd(nt, "Mix", dt="RGBA"); m3.blend_type = "MULTIPLY"; L.new(ramp(nt, n.outputs[0], .48, .70, 0., .75), m3.inputs[0]); L.new(m2.outputs[2], m3.inputs[6]); m3.inputs[7].default_value = (.34, .27, .18, 1); L.new(m3.outputs[2], b.inputs["Base Color"])
    L.new(ramp(nt, k, 0., 1., .62, .30), b.inputs["Roughness"]); bp = nd(nt, "Bump", Strength=.25, Distance=.0015); L.new(k, bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"]); return m
def fog(m, k=.02, col=(.010, .016, .024)):
    """Distance haze inside the material: no noise, no volume."""
    nt = m.node_tree; out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output); src = out.inputs[0].links[0].from_socket; c = nd(nt, "CameraData"); q = nd(nt, "Math", op="MULTIPLY", i1=-k); nt.links.new(c.outputs["View Distance"], q.inputs[0]); e = nd(nt, "Math", op="EXPONENT"); nt.links.new(q.outputs[0], e.inputs[0])
    lp = nd(nt, "LightPath"); inv = nd(nt, "Math", op="SUBTRACT", i0=1.); nt.links.new(e.outputs[0], inv.inputs[1]); mu = nd(nt, "Math", op="MULTIPLY"); nt.links.new(inv.outputs[0], mu.inputs[0]); nt.links.new(lp.outputs["Is Camera Ray"], mu.inputs[1]); em = nd(nt, "Emission", Color=(*col, 1)); mx = nd(nt, "MixShader"); nt.links.new(mu.outputs[0], mx.inputs[0]); nt.links.new(src, mx.inputs[1]); nt.links.new(em.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], out.inputs[0]); return m
def M8():
    return dict(steel=brushed("steel8", (.60, .61, .62), .34, .5), steel2=brushed("steel_door", (.56, .57, .59), .30, .45, seed=7.), rail=plain("rail", (.62, .62, .63), .16, 1.), dark=plain("dark8", (.012, .012, .013), .45), gap=plain("gap", (.004, .004, .004), .9), rubber=surface("terrazzo_tiles", 1.2, .15, tint=(.42, .40, .37), world=True), ceil=plain("ceil8", (.45, .45, .44), .55),
        white=plain("woodtrim", (.055, .026, .013), .30), brass=plain("brass", (.55, .36, .13), .28, 1.), carpet=surface("dirty_carpet", .7, 1., tint=(.62, .075, .055), world=True), paper=wallpaper(), wood=surface("laminate_floor_03", 1.1, .25, tint=(.30, .15, .085), world=True), plaster=surface("painted_plaster_wall", 2.2, .5, tint=(.50, .47, .40), world=True), door=plain("door8", (.075, .030, .015), .26), dstone=surface("painted_plaster_wall", 1.6, .8, tint=(.17, .18, .19), world=True))

# ---------- numbers ----------
SEG = {"0": "abcdef", "1": "bc", "2": "abdeg", "3": "abcdg", "4": "bcfg", "5": "acdfg", "6": "acdefg", "7": "abc", "8": "abcdefg", "9": "abcdfg", "-": "g"}
def digits(s, h, loc, col=(1., .22, .03), e=9., yaw=0.):
    """Seven-segment number facing -Y, centred on loc."""
    on = plain("segon" + s, col, .4, 0., e); off = bpy.data.materials.get("segoff") or plain("segoff", (.028, .010, .006), .4); w, t, o = h * .50, h * .095, []; st = h * .74
    for i, c in enumerate(s):
        x = (i - (len(s) - 1) / 2) * st
        for k, (dx, dz, v) in dict(a=(0, .5, 0), b=(.5, .25, 1), c=(.5, -.25, 1), d=(0, -.5, 0), e=(-.5, -.25, 1), f=(-.5, .25, 1), g=(0, 0, 0)).items():
            o.append(box("seg", (t if v else w - t * .7, .001, h / 2 - t * .7) if v else (w - t * .7, .001, t), (x + dx * w + dz * h * .10, -.0005 if k in SEG.get(c, "") else 0, dz * h), on if k in SEG.get(c, "") else off, 0, (0, math.radians(6), 0) if v else (0, 0, 0)))
    return group("num" + s, o, loc, (0, 0, yaw))
def arrow(loc, s, up=True, e=9.):
    m = bpy.data.materials.get("arrow") or plain("arrow", (1., .22, .03), .4, 0., e); v = [(-.5, 0, -.3), (.5, 0, -.3), (0, 0, .5)]; me = bpy.data.meshes.new("arrow"); me.from_pydata(v, [], [(0, 1, 2)]); me.materials.append(m); o = link(bpy.data.objects.new("arrow", me)); o.scale = (s, s, s if up else -s); o.location = loc; return o
def font(n): return bpy.data.fonts.load(os.path.join(FONT, n), check_existing=True)

# ---------- the elevator ----------
def note_paper(loc, rz=0., tilt=0., s=1.):
    """The four rules. 1-3 typed, 4 by hand. Three fingers of black smudge at the edge."""
    pa = plain("paper8", (.70, .66, .55), .85); nt, _, b = nodes(pa); t = nd(nt, "TexNoise", Scale=26., Detail=8.); tc = nd(nt, "TexCoord"); nt.links.new(tc.outputs["Object"], t.inputs["Vector"]); mx = nd(nt, "Mix", dt="RGBA"); nt.links.new(ramp(nt, t.outputs[0], .42, .75, 0., .8), mx.inputs[0]); mx.inputs[6].default_value = (.72, .68, .57, 1); mx.inputs[7].default_value = (.44, .35, .22, 1); nt.links.new(mx.outputs[2], b.inputs["Base Color"])
    k = 24; v, f = [], []; w, h = .100, .142
    for j in range(k + 1):
        for i in range(k + 1): x, z = -w + 2 * w * i / k, -h + 2 * h * j / k; e = max(0, (abs(x) / w - .72)) * max(0, (-z / h - .55)); v.append((x, -.0012 - .11 * e - .0016 * noise.noise((x * 14, z * 14, 3)) - .001, z))
    for j in range(k):
        for i in range(k): a = j * (k + 1) + i; f.append((a, a + 1, a + k + 2, a + k + 1))
    me = bpy.data.meshes.new("paper"); me.from_pydata(v, [], f); me.materials.append(pa); o = [link(bpy.data.objects.new("paper", me))]; ink = plain("ink", (.010, .010, .012), .6); pen = plain("pen", (.012, .022, .11), .5); fr = (math.pi / 2, 0, 0)
    def ln(s_, size, x, z, fo, m, r=0.): q = text(s_, size, (x, -.0042, z), (math.pi / 2, r, 0), m); q.data.font = font(fo); q.data.space_line = 1.12; o.append(q)
    ln("IF IT GOES PAST 7:", .0160, -.086, .108, "SpecialElite.ttf", ink)
    ln("1. STAY INSIDE.\n\n2. IF IT'S DARK,\n   DON'T MAKE A SOUND.\n\n3. IF SOMEBODY YOU KNOW\n   TELLS YOU TO GET OUT,\n   THAT'S NOT THEM.", .0125, -.086, .078, "SpecialElite.ttf", ink)
    ln("4. it will show you\n    your home. that's NOT\n    your home", .0225, -.088, -.068, "ReenieBeanie.ttf", pen, math.radians(-3))
    tp = plain("tape8", (.62, .56, .36), .25); tp.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = .55; o += [box("tape", (.060, .0004, .020), (x, -.005, .138), tp, 0, (0, r, 0)) for x, r in ((-.082, .75), (.082, -.7))]
    sm = plain("smudge", (.004, .004, .004), .9); nt, _, b = nodes(sm); tc = nd(nt, "TexCoord"); t = nd(nt, "TexNoise", Scale=140., Detail=5.); nt.links.new(tc.outputs["Object"], t.inputs["Vector"]); ln_ = nd(nt, "VectorMath"); ln_.operation = "LENGTH"; nt.links.new(tc.outputs["Object"], ln_.inputs[0]); t.inputs["Scale"].default_value = 2.6; t.inputs["Detail"].default_value = 9.; rg = nd(nt, "TexWave", Scale=2.6, Distortion=3.2, Detail=2.); rg.wave_type = "RINGS"; nt.links.new(tc.outputs["Object"], rg.inputs["Vector"])
    e_ = ramp(nt, ln_.outputs["Value"], 1., .45); q_ = ramp(nt, t.outputs[0], .34, .60, .15, 1.); w_ = ramp(nt, rg.outputs["Fac"], .25, .60, .35, 1.); m1 = nd(nt, "Math", op="MULTIPLY"); m2_ = nd(nt, "Math", op="MULTIPLY"); nt.links.new(e_, m1.inputs[0]); nt.links.new(q_, m1.inputs[1]); nt.links.new(m1.outputs[0], m2_.inputs[0]); nt.links.new(w_, m2_.inputs[1]); nt.links.new(m2_.outputs[0], b.inputs["Alpha"])
    for i, (x, z, r) in enumerate(((.072, .036, .3), (.077, .012, .15), (.074, -.014, -.05))): bpy.ops.mesh.primitive_circle_add(vertices=40, radius=1, fill_type="NGON", location=(x, -.0040 - .0002 * i, z), rotation=(math.pi / 2, r, 0)); q = bpy.context.object; q.scale = (.021, .0085, 1); q.data.materials.append(sm); o.append(q)
    g = group("note", o, loc, (0, tilt, rz)); g.scale = (s,) * 3; return g
def button(x, z, n, lit=False):
    st = bpy.data.materials["rail"]; r = .0165; bk = bpy.data.materials["dark8"]; o = [cyl("b_ring", r + .005, .006, (x, -.0145, z), bk, (math.pi / 2, 0, 0)), cyl("b_cap", r, .009, (x, -.0165, z), st, (math.pi / 2, 0, 0), 48, .002)]
    t = text(n, .018, (x, -.0214, z - .0062), (math.pi / 2, 0, 0), plain("b_txt" + n, (1, .30, .06), .4, 0, 6.) if lit else bk, "CENTER"); o.append(t)
    if lit: bpy.ops.mesh.primitive_torus_add(major_radius=r + .003, minor_radius=.0016, location=(x, -.0185, z), rotation=(math.pi / 2, 0, 0)); q = bpy.context.object; q.data.materials.append(bpy.data.materials["b_txt" + n]); o.append(q)
    return o
def panel8(M, load=("59 kg", "130 lb"), x=.618, z=1.24):
    o = [box("pl", (.205, .010, .78), (x, -.007, z), M["steel2"], .004), box("pl_gap", (.217, .004, .792), (x, -.002, z), M["gap"], .002)]
    for sx in (-1, 1):
        for sz in (-1, 1): o.append(cyl("screw", .0052, .004, (x + sx * .088, -.013, z + sz * .372), M["rail"], (math.pi / 2, 0, 0), 24)); o.append(box("slot", (.007, .001, .0014), (x + sx * .088, -.0152, z + sz * .372), M["gap"], 0, (0, .4 * sx + sz, 0)))
    for i in range(7): o += button(x + (-.040 if i % 2 == 0 else .040), z - .10 + .066 * (i // 2), str(i + 1), i == 6)
    red = plain("alarm", (.55, .03, .02), .35); o.append(cyl("alarm", .019, .012, (x + .040, -.018, z - .10 + .198), red, (math.pi / 2, 0, 0), 48, .003)); o.append(cyl("key8", .012, .008, (x, -.015, z - .19), M["rail"], (math.pi / 2, 0, 0), 48, .002)); o.append(box("keyslot", (.0022, .002, .012), (x, -.0195, z - .19), M["gap"], 0))
    for i in range(7):
        for j in range(5): o.append(cyl("hole", .0026, .001, (x + (i - 3) * .0115, -.0126, z - .27 + (j - 2) * .0115), M["gap"], (math.pi / 2, 0, 0), 12, 0))
    o += [box("lcd_f", (.168, .008, .110), (x, -.012, z + .245), M["dark"], .005), box("lcd", (.146, .002, .088), (x, -.0165, z + .245), plain("lcdglass", (.004, .010, .008), .12), .001)]
    g = plain("lcdtxt", (.22, 1., .52), .4, 0, 5.); t1 = text(load[1], .036, (x, -.0182, z + .252), (math.pi / 2, 0, 0), g, "CENTER", "lcd_a"); t2 = text(load[0], .023, (x, -.0182, z + .214), (math.pi / 2, 0, 0), g, "CENTER", "lcd_b"); return o + [t1, t2]
def elevator(M, floor="8", load=("59 kg", "130 lb"), opened=0., n=0, note=True, light=1., up=True, back=True, col=(.86, .95, 1.)):
    """The car we stand in. opened = 0..1 or function of time. → dict"""
    st = M["steel"]; yb = -D
    box("e_floor", (2 * W + .1, D + .02, .04), (0, yb / 2, -.02), M["rubber"], 0)
    for sx in (-1, 1):
        for i in range(3):
            y = -.03 - (i + .5) * (D - .04) / 3; box("e_pan", (.014, (D - .04) / 3 - .010, 1.02), (sx * (W - .004), y, 1.62), st, .003); box("e_pan", (.014, (D - .04) / 3 - .010, .84), (sx * (W - .004), y, .62), st, .003)
        box("e_wall", (.03, D + .1, H), (sx * (W + .02), yb / 2, H / 2), M["gap"], 0); box("e_kick", (.022, D - .02, .17), (sx * (W - .008), yb / 2, .085), M["steel2"], .004)
        bar("e_rail", (sx * (W - .062), yb + .12, .93), (sx * (W - .062), -.14, .93), .017, M["rail"], 32)
        for y in (yb + .20, yb / 2, -.22): bar("e_mount", (sx * (W - .062), y, .93), (sx * (W - .006), y, .93), .009, M["rail"]); cyl("e_ros", .024, .008, (sx * (W - .012), y, .93), M["rail"], (0, math.pi / 2, 0), 32, .002)
        # front return and landing frame
        w = W - OW; box("e_ret", (w, .11, OH), (sx * (OW + w / 2), .055, OH / 2), st, .004); box("e_jam", (.09, .06, OH + .06), (sx * (OW + .045), .235, OH / 2 + .03), M["steel2"], .004)
    if back:
        for i in range(3): box("e_back", (2 * W / 3 - .010, .014, 1.9), ((i - 1) * 2 * W / 3, yb + .010, 1.18), st, .003)
        box("e_backw", (2 * W + .1, .03, H), (0, yb - .012, H / 2), M["gap"], 0); bar("e_rail", (-W + .12, yb + .06, .93), (W - .12, yb + .06, .93), .017, M["rail"], 32)
    box("e_head", (2 * W, .11, H - OH), (0, .055, (H + OH) / 2), st, .004); box("e_headj", (2 * OW + .18, .06, .09), (0, .235, OH + .045), M["steel2"], .004)
    box("e_sill", (2 * OW + .12, .23, .03), (0, .118, -.016), M["rail"], .002)
    for y in (.045, .060, .075, .145, .160, .175): box("e_groove", (2 * OW + .1, .007, .003), (0, y, .0002), M["gap"], 0)
    # ceiling: frame, two light panels behind a grid
    box("e_ceil", (2 * W, D, .03), (0, yb / 2, H + .03), M["ceil"], 0); lm = plain("tube8", col, .5, 0, 3.4 * light); lights = []
    for y in (yb * .29, yb * .73):
        box("e_lp", (1.06, .50, .006), (0, y, H + .004), lm, 0)
        for i in range(12): box("e_grid", (.0035, .50, .022), (-.53 + i * 1.06 / 11, y, H - .008), M["rail"], 0)
        for i in range(6): box("e_grid", (1.06, .0035, .022), (0, y - .25 + i * .1, H - .008), M["rail"], 0)
        a = area("e_light", (0, y, H - .03), 1.0, 44 * light, col, (0, y, 0), .46); a.data.shape = "RECTANGLE"; a.visible_camera = a.visible_glossy = False; lights.append(a)
    # floor number over the door
    dp = [box("d_frame", (.40, .016, .165), (0, -.006, OH + .115), M["steel2"], .005), box("d_glass", (.36, .004, .128), (0, -.0155, OH + .115), plain("dglass", (.006, .005, .005), .08), .002)]
    num = digits(floor, .088, (.045, -.0185, OH + .115)); ar = arrow((-.115, -.0185, OH + .112), .052, up); gl = bpy.data.lights.new("numglow", "AREA"); gl.shape = "RECTANGLE"; gl.size = .3; gl.size_y = .1; gl.energy = 1.6; gl.color = (1., .24, .04); go = link(bpy.data.objects.new("numglow", gl)); go.location = (0, -.03, OH + .115); go.rotation_euler = (math.pi / 2, 0, math.pi); go.visible_camera = go.visible_glossy = False; go.rotation_euler = (-math.pi / 2, 0, 0)
    panel8(M, load)
    if note: note_paper((-.622, -.004, 1.52), 0, math.radians(-2.5))
    box("cert", (.15, .008, .20), (-W + .012, -.42, 1.62), M["dark"], .003, (0, 0, math.pi / 2)); box("cert_p", (.13, .002, .18), (-W + .018, -.42, 1.62), plain("cert_p", (.50, .50, .46), .35), 0, (0, 0, math.pi / 2))
    # doors: car door in front, landing door behind
    dr = []
    for sx in (-1, 1):
        a = [box("cd", (OW + .012, .028, OH - .012), (sx * (OW + .012) / 2, .060, OH / 2 + .002), M["steel2"], .002)]
        a += [box("ld", (OW + .012, .028, OH - .012), (sx * (OW + .012) / 2, .160, OH / 2 + .002), M["steel2"], .002), box("seam", (.004, .031, OH - .02), (sx * .0025, .060, OH / 2), M["gap"], 0)]; dr.append((sx, group("doors%d" % sx, a)))
    for sx, g in dr:
        if callable(opened):
            for f in range(-1, n + 1): key(g, f, location=Vector((sx * OW * .985 * opened(f / FPS), 0, 0)))
        else: g.location.x = sx * OW * .985 * opened
    return dict(lights=lights, tube=lm, num=num, doors=dr, arrow=ar, glow=gl)
def me_reflected(y=-1.42, x=0.):
    """Her body: only its blurred reflection in the steel."""
    r = her("me", (x, y, 0), math.pi)
    for o in bpy.data.objects:
        if o.name.startswith("me") and o.type == "MESH": o.visible_camera = o.visible_shadow = o.visible_diffuse = False
    return r

# ---------- the hallway behind the doors ----------
def corridor(M, L=13., lamps=True, power=1., warm=(1., .62, .30), doors=True, h=2.5, hw=.98, n0=801):
    """Old hotel hallway: red carpet, wood below, green wallpaper above, brass lamps. From y=.26 to y=L. → dict(lights, doors)"""
    y0 = .265; box("h_floor", (2 * hw, L - .22, .02), (0, (L + .22) / 2, -.012), M["carpet"], 0); box("h_ceil", (2 * hw, L - .22, .06), (0, (L + .22) / 2, h + .03), M["plaster"], 0); Ds = [(sx, y) for sx in (-1, 1) for y in ((2.3, 5.5, 8.7) if sx < 0 else (3.9, 7.1, 10.3)) if y < L - 1] if doors else []; out = []
    for i, x in enumerate((-1, 1)): box("h_front", (hw - OW - .09, .02, h), (x * (hw + OW + .09) / 2, y0 - .01, h / 2), M["paper"], 0)
    box("h_front", (2 * OW + .18, .02, h - OH - .09), (0, y0 - .01, (h + OH + .09) / 2), M["paper"], 0)
    for sx in (-1, 1):
        ys = sorted(y for s, y in Ds if s == sx); cut = [y0] + [q for y in ys for q in (y - .455, y + .455)] + [L]
        for a, b in list(zip(cut[::2], cut[1::2])):
            c, l = (a + b) / 2, b - a; box("h_up", (.10, l, h - .95), (sx * (hw + .05), c, (h + .95) / 2), M["paper"], 0); box("h_low", (.10, l, .95), (sx * (hw + .05), c, .475), M["wood"], 0); box("h_cap", (.045, l, .045), (sx * (hw - .012), c, .965), M["white"], .010); box("h_sk", (.022, l, .16), (sx * (hw - .010), c, .08), M["white"], .006); box("h_cr", (.05, l, .06), (sx * (hw - .02), c, h - .03), M["white"], .014)
            k = max(1, round(l / .62)); q = l / k
            for i in range(k):
                m_ = a + (i + .5) * q
                for z in (.24, .87): box("h_mo", (.014, q - .13, .020), (sx * (hw - .006), m_, z), M["white"], .005)
                for e in (-1, 1): box("h_mo", (.0135, .020, .63), (sx * (hw - .006), m_ + e * (q / 2 - .075), .555), M["white"], .005)
        for i, y in enumerate(ys):
            box("h_over", (.10, .91, h - 2.06), (sx * (hw + .05), y, (h + 2.06) / 2), M["paper"], 0); rt, hg, _ = door_set(dict(white=M["white"], brass=M["brass"]), (sx * hw, y, 0), -math.pi / 2 if sx > 0 else math.pi / 2, 0, paint=M["door"], gap=.02); out.append((sx, y, rt, hg)); t = text(str(n0 + 2 * i + (sx > 0)), .062, (sx * (hw + .018), y + sx * .068 * .9, 1.62), (math.pi / 2, 0, -sx * math.pi / 2), M["brass"], "CENTER"); t.data.extrude = .002; t.location = (sx * (hw + .006), y, 1.62)
    li = []
    if lamps:
        gl = plain("sconce", warm, .5, 0, 11. * power)
        for i, y in enumerate([1.15 + 1.6 * k for k in range(int((L - 1.3) / 1.6) + 1)]):
            sx = 1 if i % 2 else -1
            if any(s == sx and abs(y - d) < .62 for s, d in Ds): sx = -sx
            if any(s == sx and abs(y - d) < .62 for s, d in Ds): continue
            x = sx * (hw - .012); cyl("s_base", .045, .02, (x, y, 1.62), M["brass"], (0, math.pi / 2, 0), 40, .005); tube("s_arm", [(x, y, 1.62), (x - sx * .06, y, 1.60), (x - sx * .09, y, 1.63), (x - sx * .09, y, 1.68)], .007, M["brass"]); cyl("s_cup", .028, .018, (x - sx * .09, y, 1.69), M["brass"], v=40, bevel=.004)
            bpy.ops.mesh.primitive_uv_sphere_add(radius=.052, segments=40, ring_count=20, location=(x - sx * .09, y, 1.755)); d = bpy.context.object; d.scale = (1, 1, 1.25); d.data.polygons.foreach_set("use_smooth", [True] * len(d.data.polygons)); d.data.materials.append(gl); d.visible_shadow = False
            l = bpy.data.lights.new("sconce", "POINT"); l.energy = 26 * power; l.color = warm; l.shadow_soft_size = .05; o = link(bpy.data.objects.new("sconce", l)); o.location = (x - sx * .10, y, 1.76); li.append(o)
    box("h_end", (2 * hw, .05, h), (0, L + .02, h / 2), M["paper"], 0); return dict(lights=li, doors=out)

# ---------- things ----------
def umbrella(col=(.50, .010, .012), loc=(0, 0, 0), rot=(0, 0, 0), s=1.):
    """Open umbrella, tip at +Z."""
    m = plain("umb", col, .85); m.node_tree.nodes["Principled BSDF"].inputs["Transmission Weight"].default_value = .0; k, r, R = 96, 18, .50; v, f = [], []
    for j in range(r + 1):
        t = j / r
        for i in range(k):
            a = 6.28318 * i / k; sc = 1 - .085 * t ** 2 * (1 - abs(math.cos(4 * a))) ** .8; rr = R * math.sin(t * 1.12) / math.sin(1.12) * sc; v.append((rr * math.cos(a), rr * math.sin(a), .30 * (math.cos(t * 1.12) - math.cos(1.12)) / (1 - math.cos(1.12)) - .018 * t * (1 - abs(math.cos(4 * a)))))
    for j in range(r):
        for i in range(k): a, b = j * k + i, j * k + (i + 1) % k; f.append((a, b, b + k, a + k))
    me = bpy.data.meshes.new("umb"); me.from_pydata(v, [], f); me.polygons.foreach_set("use_smooth", [True] * len(f)); me.materials.append(m); c = link(bpy.data.objects.new("umb", me)); q = c.modifiers.new("s", "SOLIDIFY"); q.thickness = .0012; st = plain("umbsteel", (.4, .4, .42), .3, 1.); o = [c, bar("u_pole", (0, 0, -.52), (0, 0, .36), .005, st)]
    for i in range(8): a = 6.28318 * i / 8; o.append(bar("u_rib", (0, 0, .02), (R * .62 * math.cos(a), R * .62 * math.sin(a), .165), .0018, st, 8))
    o.append(tube("u_hook", [(0, 0, -.50), (0, 0, -.60), (.02, 0, -.65), (.06, 0, -.65), (.075, 0, -.60)], .010, plain("u_hook", (.04, .018, .008), .3))); g = group("umbrella", o, loc, rot); g.scale = (s,) * 3; return g
def specks(n, x, y, z, r=(.0015, .006), seed=1, m=None, name="specks"):
    R = random.Random(seed); v, f = [], []
    for _ in range(n):
        c = Vector((R.uniform(*x), R.uniform(*y), R.uniform(*z))); q = r[0] + (r[1] - r[0]) * R.random() ** 3; b = len(v); v += [c + q * Vector(d) for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]; f += [(b + i, b + j, b + k) for i in (0, 1) for j in (2, 3) for k in (4, 5)]
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], f); me.materials.append(m or plain("speck", (.6, .62, .58), .8)); return link(bpy.data.objects.new(name, me))
def caustic(loc, look, energy, size=1.25, seed=0., col=(.45, .95, 1.), n=0, scale=13.):
    """Spot with moving water light in it."""
    l = bpy.data.lights.new("caustic", "SPOT"); l.energy = energy; l.color = col; l.spot_size = size; l.spot_blend = .7; l.shadow_soft_size = .015; o = link(bpy.data.objects.new("caustic", l)); o.location = loc; o.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    l.use_nodes = True; nt = l.node_tree; em = nt.nodes["Emission"]; tc = nd(nt, "TexCoord"); sp = nd(nt, "SeparateXYZ"); nt.links.new(tc.outputs["Normal"], sp.inputs[0]); dv = [nd(nt, "Math", op="DIVIDE") for _ in range(2)]
    for i in (0, 1): nt.links.new(sp.outputs[i], dv[i].inputs[0]); nt.links.new(sp.outputs[2], dv[i].inputs[1])
    t = nd(nt, "Value"); t.outputs[0].default_value = seed; t.outputs[0].keyframe_insert("default_value", frame=0); t.outputs[0].default_value = seed + max(1, n) / FPS * .45; t.outputs[0].keyframe_insert("default_value", frame=max(1, n)); [setattr(k, "interpolation", "LINEAR") for fc in HL.fcurves(nt.animation_data.action) for k in fc.keyframe_points]
    cb = nd(nt, "CombineXYZ"); nt.links.new(dv[0].outputs[0], cb.inputs[0]); nt.links.new(dv[1].outputs[0], cb.inputs[1]); nt.links.new(t.outputs[0], cb.inputs[2]); no = nd(nt, "TexNoise", Scale=2.2, Detail=2.); nt.links.new(cb.outputs[0], no.inputs["Vector"]); mx = nd(nt, "Mix", dt="RGBA", i0=.30); nt.links.new(cb.outputs[0], mx.inputs[6]); nt.links.new(no.outputs["Color"], mx.inputs[7])
    vo = nd(nt, "TexVoronoi", Scale=scale); vo.feature = "DISTANCE_TO_EDGE"; nt.links.new(mx.outputs[2], vo.inputs["Vector"]); r = ramp(nt, vo.outputs["Distance"], .11, .0, .14, 1.); pw = nd(nt, "Math", op="POWER", i1=3.4); nt.links.new(r, pw.inputs[0]); mu = nd(nt, "Math", op="MULTIPLY", i1=5.); nt.links.new(pw.outputs[0], mu.inputs[0]); nt.links.new(mu.outputs[0], em.inputs["Strength"]); return o
def water_sheet(y=.205):
    """The water stands in the doorway like a pane that breathes."""
    k = 120; v, f = [], []; x0, z1 = OW + .02, OH + .02
    for j in range(k + 1):
        for i in range(k + 1): x, z = -x0 + 2 * x0 * i / k, z1 * j / k; v.append((x, y + .010 * noise.noise((x * 3.1, z * 2.4, 1.)) + .0035 * noise.noise((x * 10, z * 8, 5.)), z))
    for j in range(k):
        for i in range(k): a = j * (k + 1) + i; f.append((a, a + 1, a + k + 2, a + k + 1))
    me = bpy.data.meshes.new("sheet"); me.from_pydata(v, [], f); me.polygons.foreach_set("use_smooth", [True] * len(f)); m = bpy.data.materials.new("water"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); L = nt.links; out = nd(nt, "OutputMaterial"); g = nd(nt, "BsdfGlass", Roughness=0., IOR=1.33, Color=(.86, .98, 1., 1)); tr = nd(nt, "BsdfTransparent", Color=(.80, .96, 1., 1)); lp = nd(nt, "LightPath"); q = nd(nt, "Math", op="MAXIMUM"); L.new(lp.outputs["Is Shadow Ray"], q.inputs[0]); L.new(lp.outputs["Is Diffuse Ray"], q.inputs[1]); mx = nd(nt, "MixShader"); L.new(q.outputs[0], mx.inputs[0]); L.new(g.outputs[0], mx.inputs[1]); L.new(tr.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], out.inputs[0])
    me.materials.append(m); return link(bpy.data.objects.new("sheet", me))
def murk(L=13., dens=.10, col=(.32, .80, .84), absorb=.10, hw=.98, h=2.5):
    m = bpy.data.materials.new("murk"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); out = nd(nt, "OutputMaterial"); s = nd(nt, "VolumeScatter", Density=dens, Anisotropy=.35, Color=(*col, 1)); a = nd(nt, "VolumeAbsorption", Density=absorb, Color=(.12, .72, .78, 1)); ad = nd(nt, "AddShader"); nt.links.new(s.outputs[0], ad.inputs[0]); nt.links.new(a.outputs[0], ad.inputs[1]); nt.links.new(ad.outputs[0], out.inputs["Volume"]); o = box("murk", (2 * hw - .002, L - .25, h - .002), (0, (L + .27) / 2, h / 2), m, 0); o.visible_shadow = True; return o
def swimmer(loc, s=1.12):
    """Long, thin, pale. Swims head first towards us."""
    b, r = P.human("it", gender=.9, age=.6, muscle=.30, weight=.10, height=.95, skin="middleage_caucasian_male", clothes=(), eyes=False)
    for q, t in (("L", 1), ("R", -1)):
        P.point(r, f"upperarm01.{q}", (t * .30, -.10 if t > 0 else -.45, .95)); P.point(r, f"lowerarm01.{q}", (t * -.05, -.25, 1)); P.point(r, f"upperleg01.{q}", (t * .10, .22 * t, -1)); P.point(r, f"lowerleg01.{q}", (t * .04, .30, -1)); P.point(r, f"foot.{q}", (0, .1, -1))
    P.bend(r, "neck01", (1, 0, 0), -38); r.rotation_euler = (math.radians(82), math.radians(10), 0); r.location = loc; r.scale = (s * .92, s, s * 1.14); m = plain("itskin", (.020, .022, .022), .5); b.data.materials.clear(); b.data.materials.append(m); [setattr(p, "material_index", 0) for p in b.data.polygons]; bpy.context.view_layer.update(); return r

# ---------- clothes of our own: her yellow coat, its long torn one ----------
def cloth(name, col, sheen=.4): m = surface("rough_linen", .35, .9, tint=col, rough=1.1); m.node_tree.nodes["Principled BSDF"].inputs["Sheen Weight"].default_value = sheen; return m
def overcoat(r, m, hem=.45, seed=1., name="ocoat", wide=1., torn=0., collar=1.):
    """Coat lofted around the posed figure: back, folds, hem, sleeves, collar. hem = height of the lower edge in m."""
    bpy.context.view_layer.update(); W_, B = r.matrix_world, r.pose.bones; hp = lambda n: W_ @ B[n].head; S = W_.to_scale().z; fr = (W_.to_3x3() @ Vector((0, -1, 0))).normalized(); sd = (W_.to_3x3() @ Vector((1, 0, 0))).normalized(); R3 = random.Random(seed)
    aL, aR = hp("upperarm01.L"), hp("upperarm01.R"); sh = (aL - aR).length / 2; hips, waist, chest, neck = hp("spine05"), hp("spine03"), hp("spine01"), hp("neck01"); low = Vector((hips.x, hips.y, hem)) + fr * .02; mid = (aL + aR) / 2
    Z = S * wide; K = [(low, .285 * Z, .215 * Z), ((low + hips) / 2 + fr * .015, .262 * Z, .200 * Z), (hips + fr * .02 * S, .222 * S, .176 * S), (waist + fr * .035 * S, .190 * S, .150 * S), (chest + fr * .030 * S, max(sh * 1.10, .188 * S), .152 * S), (mid + fr * .010 * S + (neck - chest).normalized() * .016, sh * 1.12, .104 * S), (neck + fr * .008 * S, .092 * S * collar, .086 * S * collar), (neck + (neck - chest).normalized() * .065 * S + fr * .012 * S, .086 * S * collar, .084 * S * collar)]
    n, k = 160, 110; v, f = [], []; cr = lambda a, b, c, d, u: .5 * ((2 * b) + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3); C = []
    for j in range(k + 1):
        q = j / k * (len(K) - 1); i = min(int(q), len(K) - 2); u = q - i; g = [K[max(0, min(len(K) - 1, i + e))] for e in (-1, 0, 1, 2)]; C.append((cr(*[x[0] for x in g], u), cr(*[x[1] for x in g], u), cr(*[x[2] for x in g], u)))
    for j in range(k + 1):
        c, w, d = C[j]; tn = (C[min(k, j + 1)][0] - C[max(0, j - 1)][0]).normalized(); ax = (sd - tn * sd.dot(tn)).normalized(); dp = ax.cross(tn).normalized(); dp = dp if dp.dot(fr) > 0 else -dp; t = 1 - j / k
        for a_ in range(n):
            a = 6.28318 * a_ / n; ca, sa = math.cos(a), math.sin(a); fo = noise.noise((ca * 2.4 + seed, sa * 2.4, t * 1.5)) * (.05 + (.20 + torn) * max(0, t - .35)) + torn * .45 * max(0, t - .25) * noise.noise((ca * 5.5 + seed, sa * 5.5, t * 2.2)) + .11 * max(0, t - .32) * math.sin(11 * a + 4 * noise.noise((ca, sa, seed + t))) + .022 * noise.noise((ca * 7, sa * 7 + seed, t * 16)); p = c + ax * w * math.copysign(abs(ca) ** .86, ca) * (1 + fo) + dp * d * sa * (1 + fo)
            if j < 2: p.z += torn * (.5 * noise.noise((a * 5, seed, 0)) + .5 * noise.noise((a * 17, seed, 3)))
            v.append(p)
    for j in range(k):
        for i in range(n): a, b = j * n + i, j * n + (i + 1) % n; f.append((a, b, b + n, a + n))
    for s in "LR":
        P0, P1, P2 = hp(f"upperarm01.{s}"), hp(f"lowerarm01.{s}"), hp(f"wrist.{s}"); inn = (mid - P0).normalized() * .045 * S; pts = [P0 + inn, P0, (P0 + P1) / 2, P1, (P1 + P2) / 2, P1.lerp(P2, 1.02)]; rad = [.082, .080, .070, .060, .054, .052]; b0, m_, k2 = len(v), 48, 60
        for j in range(k2 + 1):
            q = j / k2 * 5; i = min(int(q), 4); u = q - i; g = [max(0, min(5, i + e)) for e in (-1, 0, 1, 2)]; c = cr(*[pts[x] for x in g], u); c2 = cr(*[pts[x] for x in g], min(1, u + .05)) if u < .95 else c + (pts[i + 1] - pts[i]) * .05; tn = (c2 - c).normalized(); ax = tn.cross(fr if abs(tn.dot(fr)) < .9 else sd).normalized(); dp = tn.cross(ax); ra = cr(*[rad[x] for x in g], u) * S * (1.12 if wide > 1.05 else 1)
            for i in range(m_): a = 6.28318 * i / m_; w = 1 + .10 * noise.noise((math.cos(a) * 1.5, math.sin(a) * 1.5 + seed, j * .16)) + .07 * noise.noise((math.cos(a) * 2.2, math.sin(a) * 2.2 + seed * 3, j * .42)) * (.35 + .65 * math.exp(-((j - 36) / 9) ** 2)); v.append(c + (ax * math.cos(a) + dp * math.sin(a)) * ra * w)
        for j in range(k2):
            for i in range(m_): a, b = b0 + j * m_ + i, b0 + j * m_ + (i + 1) % m_; f.append((a, b, b + m_, a + m_))
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(x) for x in v], [], f); me.polygons.foreach_set("use_smooth", [True] * len(f)); me.materials.append(m); o = link(bpy.data.objects.new(name, me)); q = o.modifiers.new("s", "SOLIDIFY"); q.thickness = .005; q.offset = 1; return o
YELLOW = (1.0, .46, .030)
def hood(r, m, name="hood"):
    """Hood pulled up: open at the face, a soft point at the back, folds at the neck."""
    bpy.context.view_layer.update(); W_, B = r.matrix_world, r.pose.bones; h0, h1, S = W_ @ B["head"].head, W_ @ B["head"].tail, W_.to_scale().z; R3 = W_.to_3x3().normalized(); sd = (R3 @ Vector((1, 0, 0))).normalized(); up = (h1 - h0).normalized(); bk = up.cross(sd).normalized(); bk = bk if bk.dot(R3 @ Vector((0, 1, 0))) > 0 else -bk; c = h0.lerp(h1, .50) + bk * .012 * S; n, k = 96, 64; v, f = [], []
    for j in range(k + 1):
        th = math.radians(6) + math.radians(150) * j / k
        for i in range(n + 1):   # from the left edge of the face around the back to the right edge
            ph = math.radians(-138) + math.radians(276) * i / n; x, y, z = math.sin(th) * math.sin(ph), math.sin(th) * math.cos(ph), math.cos(th); w = 1 + .035 * noise.noise((x * 1.8, y * 1.8, z * 1.8 + 4)) + .008 * noise.noise((x * 6, y * 6, z * 6)) + .12 * max(0, -z - .45); v.append(tuple(c + (sd * x * .122 + bk * y * (.142 + .03 * max(0, z) * max(0, y)) + up * z * .165) * S * w))
    last = [Vector(q) for q in v[-(n + 1):]]; cen = sum(last, Vector()) / len(last); q2 = 18
    for j in range(1, q2 + 1):   # falls onto the shoulders like a small cape
        u = j / q2
        for i, p in enumerate(last): d = p - cen; d -= up * d.dot(up); a = 6.28318 * i / n; ex = abs(d.normalized().dot(sd)); v.append(tuple(cen + d * (1.75 + (.75 + 1.05 * ex) * u ** .8 + .10 * u * math.sin(7 * a)) * (1 if j > 0 else 0) - up * (.02 + .125 * u ** 1.5) * S))
    k += q2
    for j in range(k):
        for i in range(n): a = j * (n + 1) + i; f.append((a, a + 1, a + n + 2, a + n + 1))
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], f); me.polygons.foreach_set("use_smooth", [True] * len(f)); me.materials.append(m); o = link(bpy.data.objects.new(name, me)); q = o.modifiers.new("s", "SOLIDIFY"); q.thickness = .006; return o
COVER = ("spine", "clavicle", "shoulder", "upperarm", "lowerarm", "breast", "pelvis", "root")
def under_coat(name, r, also=()):
    """Hide what the coat covers, so nothing pokes through."""
    for o in [q for q in bpy.data.objects if q.type == "MESH" and (q.name == name or q.name.startswith(name + "_") or q.name.startswith(name + "."))]:
        keep = [g.name for g in o.vertex_groups if g.name in r.data.bones and not g.name.startswith(COVER + tuple(also))]; P.keep_only([o], r, keep)
def raincoat():
    m = plain("ycoat", (.40, .185, .016), .52); nt, _, b = nodes(m); b.inputs["Coat Weight"].default_value = .12; b.inputs["Coat Roughness"].default_value = .22; g = nd(nt, "TexCoord"); a_ = nd(nt, "TexNoise", Scale=6., Detail=5., Distortion=1.4); c = nd(nt, "TexNoise", Scale=60., Detail=4.); [nt.links.new(g.outputs["Object"], q.inputs["Vector"]) for q in (a_, c)]; s = nd(nt, "Math", op="MULTIPLY_ADD", i1=.12); nt.links.new(c.outputs[0], s.inputs[0]); nt.links.new(a_.outputs[0], s.inputs[2]); bp = nd(nt, "Bump", Strength=.42, Distance=.007); nt.links.new(s.outputs[0], bp.inputs["Height"]); nt.links.new(bp.outputs[0], b.inputs["Normal"]); dn = nd(nt, "TexNoise", Scale=4., Detail=10.); nt.links.new(g.outputs["Object"], dn.inputs["Vector"]); mx = nd(nt, "Mix", dt="RGBA"); nt.links.new(ramp(nt, dn.outputs[0], .45, .75, 0., .75), mx.inputs[0]); mx.inputs[6].default_value = (.40, .185, .016, 1); mx.inputs[7].default_value = (.15, .075, .018, 1); nt.links.new(mx.outputs[2], b.inputs["Base Color"]); return m
def her(name, loc, rz, L=DOWN, R=DOWN, hem=.40):
    """The narrator: yellow coat, hood up."""
    r = stand(name, loc, rz, L, R, **{**ME, "hair": None}); m = bpy.data.materials.get("ycoat") or raincoat(); under_coat(name, r); overcoat(r, m, hem, 3., name + "_coat", 1.02, 0., 1.05); hood(r, m, name + "_hood"); return r
def named(m, n): m.name = n; return m
def thing(name, loc, rz, lean=46, neck=40, s=1.02, hem=.06, reach=None):
    """Too tall, too thin, in a coat that was somebody's once. Bends down over people. Never seen in full light."""
    b, r = P.human(name, gender=.9, age=.7, muscle=.25, weight=.06, height=1., skin="middleage_caucasian_male", clothes=(), eyes=False)
    for q, t in (("L", 1), ("R", -1)): P.point(r, f"upperleg01.{q}", (t * .03, 0, -1)); P.point(r, f"lowerleg01.{q}", (0, .02, -1))
    P.bend(r, "spine04", (1, 0, 0), lean * .5); P.bend(r, "spine02", (1, 0, 0), lean * .5); P.bend(r, "neck01", (1, 0, 0), neck * .6); P.bend(r, "head", (1, 0, 0), neck * .4 - 20)
    for q, t in (("L", 1), ("R", -1)):
        a = (reach or {}).get(q, ((.14, -.12, -1), (.03, -.10, -1))); P.point(r, f"upperarm01.{q}", (t * a[0][0], a[0][1], a[0][2])); P.point(r, f"lowerarm01.{q}", (t * a[1][0], a[1][1], a[1][2])); relax(r, q, .45)
    skin = plain("thingskin", (.075, .072, .068), .5); nt, _, bs = nodes(skin); n = nd(nt, "TexNoise", Scale=38., Detail=8.); bp = nd(nt, "Bump", Strength=.5, Distance=.004); nt.links.new(n.outputs[0], bp.inputs["Height"]); nt.links.new(bp.outputs[0], bs.inputs["Normal"]); b.data.materials.clear(); b.data.materials.append(skin); [setattr(p, "material_index", 0) for p in b.data.polygons]
    r.scale = (.86 * s, .92 * s, s); r.location = loc; r.rotation_euler.z = rz; under_coat(name, r, ("upperleg", "lowerleg", "foot", "toe")); overcoat(r, bpy.data.materials.get("tcoat") or named(cloth("t", (.040, .034, .032), .05), "tcoat"), hem, 9., name + "_coat", 1.12, .22, .95); return r

# ---------- shaft ----------
def freeze(objs, name, coll):
    """Evaluated meshes joined into one light object inside `coll` (not in the scene: only its copies are seen)."""
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); new = []
    for o in objs:
        if o.type not in ("MESH", "CURVE", "FONT"): continue
        e = o.evaluated_get(dg); me = bpy.data.meshes.new_from_object(e, depsgraph=dg); q = link(bpy.data.objects.new(name, me)); q.matrix_world = o.matrix_world.copy(); new.append(q)
    for o in objs:
        for c in [o, *o.children_recursive]:
            if c.name in bpy.data.objects: pass
    bpy.ops.object.select_all(action="DESELECT"); [q.select_set(True) for q in new]; bpy.context.view_layer.objects.active = new[0]; bpy.ops.object.join(); j = bpy.context.object; j.name = name; bpy.context.scene.collection.objects.unlink(j) if j.name in bpy.context.scene.collection.objects else None; [c.objects.unlink(j) for c in list(j.users_collection)]; coll.objects.link(j); return j
def wipe(objs):
    for o in list(objs): bpy.data.objects.remove(o)
def cell(M, i, who, col, power, cable=60.):
    """A whole elevator, seen from outside through its open door: opening at y=0 facing -Y, person inside."""
    before = set(bpy.data.objects); w, h, d = .80, 2.28, 1.6; sh = fog(brushed("cs%d" % i, (.42, .43, .45), .32, .5, seed=i * 3.)); ou = fog(plain("co%d" % i, (.055, .058, .062), .55, .6)); li = fog(plain("cl%d" % i, col, .5, 0, 16. * power)); fl = fog(plain("cf%d" % i, (.05, .05, .055), .6))
    box("c", (2 * w, d, .02), (0, d / 2, .01), fl, 0); box("c", (2 * w, .02, h), (0, d, h / 2), sh, 0); box("c", (2 * w, d, .02), (0, d / 2, h), sh, 0)
    for s in (-1, 1): box("c", (.02, d, h), (s * w, d / 2, h / 2), sh, 0); box("c", (w - .47, .03, h), (s * (w + .47) / 2, 0, h / 2), sh, 0); bar("c", (s * (w - .06), .1, .93), (s * (w - .06), d - .1, .93), .016, sh, 12); box("c", (.03, d + .06, h + .1), (s * (w + .03), d / 2, h / 2), ou, .006); box("c", (.09, .09, 3.0), (s * (w + .09), d / 2, h / 2 + .1), ou, .01); box("c", (.014, .02, .22), (s * (w + .16), d / 2, 2.4), ou, 0)
    bar("c", (-w + .1, d - .06, .93), (w - .1, d - .06, .93), .016, sh, 12); box("c", (1.0, .03, h - 2.05), (0, 0, (h + 2.05) / 2), sh, 0); box("c", (1.05, 1.1, .012), (0, d / 2, h - .02), li, 0); box("c", (2 * w + .3, .14, .12), (0, d / 2, h + .55), ou, .01); box("c", (2 * w + .12, d + .1, .10), (0, d / 2, -.05), ou, .01); box("c", (2 * w + .12, d + .1, .06), (0, d / 2, h + .06), ou, .01); box("c", (.20, .02, .10), (0, -.02, 2.16), fog(plain("cn%d" % i, (1, .22, .03), .4, 0, 8.)), 0)
    for x in (-.09, -.03, .03, .09): bar("c", (x, d / 2, h + .5), (x, d / 2, h + cable), .008, ou, 6)
    tube("c", [(.5, d / 2 + .4, -.1), (.5, d / 2 + .4, -4), (.62, d / 2 + .4, -9), (.75, d / 2 + .4, -4), (.8, d / 2 + .4, 4), (.8, d / 2 + .4, cable)], .013, ou)
    if who: who()
    co = bpy.data.collections.new("cell%d" % i); mine = [o for o in bpy.data.objects if o not in before]
    for o in mine:
        for sl in getattr(o, "material_slots", []):
            if sl.material and not sl.material.name.startswith(("cs", "co", "cl", "cf", "cn")) and not sl.material.get("fogged"): fog(sl.material); sl.material["fogged"] = 1
    freeze(mine, "cellmesh%d" % i, co); wipe(mine); return co
def copy_of(co, loc, rz=0.): e = link(bpy.data.objects.new("inst", None)); e.instance_type = "COLLECTION"; e.instance_collection = co; e.location = loc; e.rotation_euler.z = rz; return e
def guy(name, loc, rz, k, L=DOWN, R=DOWN): return lambda: stand(name, loc, rz, L, R, **k)
FOLK = [dict(age=.5, muscle=.5, weight=.55, height=.6, skin="middleage_caucasian_male", clothes=("male_casualsuit05", "shoes04"), hair="short02"), ME, dict(age=.6, muscle=.4, weight=.6, height=.5, skin="middleage_caucasian_male", clothes=("male_worksuit01", "shoes04"), hair="short04"), {**ME, "hair": "bob01", "height": .6}, dict(age=.45, muscle=.5, weight=.4, height=.7, skin="young_caucasian_male", clothes=("male_casualsuit05", "shoes04"), hair="short04")]
WAVE = ((.55, -.25, .35), (.18, -.10, 1.))

# ---------- shots ----------
EYE8 = (0, -1.50, 1.55)
def hook(n=72):
    """7 becomes 8. Doors shut, note on the left, the screen on the right."""
    M = M8(); E = elevator(M, "8"); film(n, exposure=.35); me_reflected(); shoot(n, lambda t: EYE8, lambda t: (0, 0, 1.52 + .10 * ease(t, 0, 2)), lens=19.5, seed=3, fstop=8); bpy.context.scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)
def water(n=96):
    M = M8(); elevator(M, "8", opened=1., note=True, light=.55); H_ = corridor(M, 13., power=1.0, warm=(1., .66, .36)); water_sheet(); murk(13., .055, (.24, .74, .80), .055)
    for i, y in enumerate((1.6, 4.0, 6.6, 9.4)): caustic((.1 * (-1) ** i, y, 2.46), (.1, y + .25, 0), 420, 2.0, i * 7.3, n=n)
    umbrella(loc=(.20, 2.35, 1.50), rot=(math.radians(-16), math.radians(38), .2), s=.86); area("u_back", (.3, 4.2, 2.2), .5, 28, (.6, 1., 1.), (.2, 2.5, 1.5)); q = bpy.data.objects["u_back"]; q.visible_camera = q.visible_transmission = q.visible_glossy = False
    c = model("painted_wooden_chair_01", (-.42, 3.3, 1.35), .8, 1.); c.rotation_euler = (2.2, .5, .7); q = model("vintage_suitcase", (-.36, 1.55, .62), .4, .85); q.rotation_euler = (.5, .55, .6); d = model("rubber_duck_toy", (.36, 1.15, 1.90), .6, .55); d.rotation_euler = (.2, .35, -.5)
    specks(900, (-.95, .95), (.4, 7), (.05, 2.4), seed=4); swimmer((-.22, 5.6, 1.72))
    film(n, exposure=.55); bpy.context.scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1); me_reflected(); shoot(n, lambda t: (0, -1.25 + .25 * ease(t, 0, 4), 1.50), lambda t: (0, 3, 1.28), lens=20, seed=5, fstop=5.6, focus=lambda t: 3.2)
def shaft(n=96):
    M = M8(); elevator(M, "51", opened=1., light=.40, note=False); cols = [((.80, .92, 1.), 1.), ((1., .72, .40), 1.), ((.86, 1., .90), .9), ((1., .60, .28), .8), ((.70, .86, 1.), 1.2)]
    C = [cell(M, i, guy("f%d" % i, ((-.18, .10, .22, 0, -.1)[i], (.85, 1.0, .8, .9, .75)[i], .02), (0, math.pi, .5, -.6, 2.6)[i], FOLK[i]), *cols[i]) for i in range(5)]; C.append(cell(M, 5, guy("wave", (.02, .55, .02), .25, FOLK[4], DOWN, WAVE), (1., .80, .55), 1.15))
    R = random.Random(8); k = 0
    for a in range(-12, 13):
        for b in range(-16, 13):
            for c in range(0, 13):
                x, z, y = a * 4.3 + R.uniform(-1.1, 1.1) + (c % 2) * 2.1, b * 4.7 + R.uniform(-1.6, 1.6), 8 + c * 6.5 + R.uniform(-1.5, 1.5)
                if R.random() < .42 or (c < 2 and abs(x) < 2.3 and abs(z) < 3.4): continue
                copy_of(C[R.randrange(5)], (x, y, z), R.choice((0, 0, 0, .35, -.35, .8, -.8, math.pi))); k += 1
    print("INFO cells", k, flush=True); copy_of(C[5], (.45, 7.2, -.55), -.06); film(n, exposure=1.15); w = bpy.context.scene.world.node_tree.nodes["Background"]; w.inputs[0].default_value = (.010, .016, .024, 1); w.inputs[1].default_value = 1.
    shoot(n, lambda t: (0, -.55 + .30 * ease(t, 0, 4), 1.55), lambda t: (.05, 7, .95 - .25 * ease(t, 1, 4)), lens=20, seed=6, fstop=11, focus=lambda t: 9.)
def others(n=96):
    """Car behind car behind car: her back, and something tall behind her."""
    M = M8(); elevator(M, "93", opened=1., light=.45, note=False); before = set(bpy.data.objects); her("w", (-.14, 1.42, 0), math.pi); thing("tall", (.30, .80, 0), math.pi + .30, reach=dict(L=((.20, -.75, -.60), (-.10, -1., .02))))
    ppl = [o for o in bpy.data.objects if o not in before]; pc = bpy.data.collections.new("pair"); freeze([o for o in ppl if o.type == "MESH"], "pairmesh", pc); wipe(ppl)
    before = set(bpy.data.objects); sh = M["steel"]; d = 1.75
    for s in (-1, 1): box("k", (.02, d, H), (s * W, .26 + d / 2, H / 2), sh, 0); box("k", (W - OW, .07, H), (s * (W + OW) / 2, .26 + d - .05, H / 2), M["steel2"], .003); bar("k", (s * (W - .062), .36, .93), (s * (W - .062), .1 + d, .93), .017, M["rail"], 24); box("k", (.022, d, .17), (s * (W - .012), .26 + d / 2, .085), M["steel2"], 0)
    box("k", (2 * W, d, .02), (0, .26 + d / 2, -.01), M["rubber"], 0); box("k", (2 * W, d, .02), (0, .26 + d / 2, H + .01), M["ceil"], 0); box("k", (2 * W, .07, H - OH), (0, .26 + d - .05, (H + OH) / 2), M["steel2"], .003); box("k", (1.0, .62, .01), (0, .26 + d * .52, H - .006), plain("ktube", (.80, .93, 1.), .5, 0, 9.), 0)
    area("klight", (0, .26 + d * .45, H - .05), .9, 1, look=(0, .26 + d * .45, 0)).hide_render = True; kids = [o for o in bpy.data.objects if o not in before]; kc = bpy.data.collections.new("kar"); freeze(kids, "karmesh", kc); wipe(kids)
    for i in range(14):
        copy_of(kc, (0, i * d, 0)); copy_of(pc, (0, i * d, 0)); l = area("kl", (0, .26 + d * .52 + i * d, H - .05), .9, 20, (.84, .95, 1.), (0, .26 + d * .52 + i * d, 0), .5); l.visible_camera = l.visible_glossy = False
    film(n, exposure=.6); bpy.context.scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1); shoot(n, lambda t: (-.20, -1.15, 1.60), lambda t: (.03, 3, 1.42), lens=21, seed=7, fstop=8, focus=lambda t: 2.4)

def upside(n=72):
    """A hallway the wrong way up: carpet and somebody above us."""
    M = M8(); elevator(M, "31", opened=1., light=.45); before = set(bpy.data.objects); corridor(M, 11., power=.9, warm=(1., .58, .26)); stand("hang", (.12, 4.6, 0), .12, **FOLK[0]); her("hang2", (-.35, 8.6, 0), -.2)
    mine = [o for o in bpy.data.objects if o not in before]; [bpy.data.objects.remove(o) for o in list(mine) if o.name.startswith("h_front")]; mine = [o for o in bpy.data.objects if o not in before]; e = link(bpy.data.objects.new("flip", None))
    for o in mine:
        if o.parent is None: o.parent = e
    e.rotation_euler = (0, math.pi, 0); e.location.z = 2.5
    for x in (-1, 1): box("fr", (.98 - OW - .09, .02, 2.5), (x * (.98 + OW + .09) / 2, .255, 1.25), M["paper"], 0)
    film(n, exposure=.6); bpy.context.scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1); shoot(n, lambda t: (0, -1.20 + .15 * ease(t, 0, 3), 1.50), lambda t: (.03, 4, 1.62 + .12 * ease(t, .5, 2)), lens=20, seed=11, fstop=5.6, focus=lambda t: 4.6)
def prints_floor(M, steps, y1=11., hw=.98):
    """Carpet with bare, too long footprints pressed into it, black and wet. steps = [(x, y, side)], walking towards us (-Y)."""
    x0, y0, r = -hw, .24, .0075; nx, ny = int(2 * hw / r), int(5.2 / r); v, f, col = [], [], []
    def foot(px, py, q):
        px, py = px / 1.22, py / 1.22   # px across (inner side +), py from heel (0) to toes (.30)
        d = max(0, 1 - ((px / .032) ** 2 + ((py - .035) / .040) ** 2)); d = max(d, 1 - ((px + .012) / .024) ** 2 - ((py - .11) / .085) ** 2, 1 - (px / .046) ** 2 - ((py - .195) / .045) ** 2)
        for i in range(5): d = max(d, 1 - ((px - .036 + .0185 * i) / (.0125 - .0014 * i)) ** 2 - ((py - .275 + .009 * i + .003 * i * i) / (.030 - .003 * i)) ** 2)
        return max(0., d)
    for j in range(ny + 1):
        y = y0 + j * r; near = [s for s in steps if -.06 < s[1] - y < .44]
        for i in range(nx + 1):
            x = x0 + i * r; d = max([foot((x - s[0]) * -s[2], s[1] - y, s[2]) for s in near] or [0.]); k = min(1., d * 2.4); v.append((x, y, .0009 * noise.noise((x * 60, y * 60, 0)) - .022 * k + (.006 * (1 - k) * min(1, 0))))
            col.append(k)
    for j in range(ny):
        for i in range(nx): a = j * (nx + 1) + i; f.append((a, a + 1, a + nx + 2, a + nx + 1))
    me = bpy.data.meshes.new("pf"); me.from_pydata(v, [], f); me.polygons.foreach_set("use_smooth", [True] * len(f)); at = me.attributes.new("print", "FLOAT", "POINT"); at.data.foreach_set("value", col)
    m = surface("dirty_carpet", .7, 1., tint=(.62, .075, .055), world=True); nt, _, b = nodes(m); an = nd(nt, "Attribute"); an.attribute_name = "print"
    for inp, val in (("Base Color", (.006, .005, .005, 1)), ("Roughness", .22)):
        old = b.inputs[inp].links[0].from_socket; mx = nd(nt, "Mix", dt="RGBA" if inp == "Base Color" else "FLOAT"); nt.links.new(an.outputs["Fac"], mx.inputs[0]); i, o_ = (6, 2) if inp == "Base Color" else (2, 0); nt.links.new(old, mx.inputs[i]); mx.inputs[i + 1].default_value = val; nt.links.new(mx.outputs[o_], b.inputs[inp])
    me.materials.append(m); link(bpy.data.objects.new("pf", me)); box("h_floor2", (2 * hw, y1 - y0 - 5.2, .02), (0, (y1 + y0 + 5.2) / 2, -.012), M["carpet"], 0)
def dark(n=96):
    """The light is out. Footprints come towards us, nobody makes them."""
    M = M8(); E = elevator(M, "--", opened=1., light=.012); H_ = corridor(M, 11., power=.05, warm=(1., .45, .18)); [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.name.startswith("h_floor")]
    st = [(.13 * (-1) ** i + .03 * math.sin(i * 2.1), .52 + .56 * i, (-1) ** i) for i in range(8)]; prints_floor(M, st)
    a = area("end", (.35, 7.2, .60), .25, 260, (1., .50, .20), (0, 1.2, 0), .25); a.visible_camera = a.visible_glossy = False; area("low", (-.75, 3.6, .42), .12, 16, (1., .55, .26), (.1, 1.2, 0)).visible_camera = False; area("spill", (0, -.1, 2.0), .5, 7, (1., .24, .07), (0, 1.3, 0)).visible_camera = False; film(n, exposure=1.05)
    bpy.context.scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1); shoot(n, lambda t: (0, -.62, 1.50), lambda t: (0, 1.55 - .3 * ease(t, 0, 4), .10), lens=21, seed=13, fstop=5.6, focus=lambda t: 2.3)

def within(root, y0, y1):
    """Keep only the parts of a model that stand completely between y0 and y1."""
    bpy.context.view_layer.update()
    for o in [q for q in root.children_recursive if q.type == "MESH"]:
        ys = [(o.matrix_world @ Vector(c)).y for c in o.bound_box]
        if min(ys) < y0 or max(ys) > y1: bpy.data.objects.remove(o)
    return root
PL, TB = (1., 1.), .281   # plant sizes, height of the table top
def city(M, y=26., cells=True, drop=0.):
    """Towers full of lit windows. The nearest lights are elevators with somebody in each."""
    R = random.Random(21); w = bpy.data.materials.new("towers"); w.use_nodes = True; nt, _, b = nodes(w); L = nt.links; b.inputs["Base Color"].default_value = (.010, .012, .018, 1); b.inputs["Roughness"].default_value = .35; g = nd(nt, "NewGeometry"); mp = nd(nt, "Mapping"); mp.inputs["Scale"].default_value = (1 / 1.15, 1 / 1.15, 1 / 2.7); L.new(g.outputs["Position"], mp.inputs[0])
    fl = nd(nt, "VectorMath"); fl.operation = "FLOOR"; L.new(mp.outputs[0], fl.inputs[0]); fr = nd(nt, "VectorMath"); fr.operation = "FRACTION"; L.new(mp.outputs[0], fr.inputs[0]); wn = nd(nt, "TexWhiteNoise"); L.new(fl.outputs[0], wn.inputs["Vector"]); s = nd(nt, "SeparateXYZ"); L.new(fr.outputs[0], s.inputs[0])
    def gt(src, v, o="GREATER_THAN"): q = nd(nt, "Math", op=o, i1=v); L.new(src, q.inputs[0]); return q.outputs[0]
    def mul(a, c): q = nd(nt, "Math", op="MULTIPLY"); L.new(a, q.inputs[0]); L.new(c, q.inputs[1]); return q.outputs[0]
    win = mul(mul(gt(s.outputs[0], .18), gt(s.outputs[0], .82, "LESS_THAN")), mul(gt(s.outputs[2], .22), gt(s.outputs[2], .80, "LESS_THAN"))); on = mul(win, gt(wn.outputs["Value"], .72)); cr = nd(nt, "ValToRGB"); cr.color_ramp.elements[0].color = (1., .52, .20, 1); cr.color_ramp.elements[1].color = (.60, .82, 1., 1); L.new(wn.outputs["Color"], cr.inputs[0]); L.new(cr.outputs[0], b.inputs["Emission Color"]); bv = nd(nt, "SeparateColor"); L.new(wn.outputs["Color"], bv.inputs[0]); st = nd(nt, "Math", op="MULTIPLY_ADD", i1=1.5, i2=.10); vv = nd(nt, "Math", op="MULTIPLY"); L.new(on, vv.inputs[0]); L.new(bv.outputs[1], vv.inputs[1]); st.operation = "MULTIPLY"; L.new(vv.outputs[0], st.inputs[0]); L.new(st.outputs[0], b.inputs["Emission Strength"]); fog(w, .008, (.018, .024, .040)); o = []
    for i in range(80): x, d = R.uniform(-80, 80), y + 40 + R.random() * 190; ww = R.uniform(11, 20); o.append(box("tower", (ww, R.uniform(9, 16), 260), (x, d + 8, R.uniform(-150, -112) + 40 * R.random() ** 3), w, 0))
    if cells:
        cc = [cell(M, i, guy("c%d" % i, ((-.18, .10, .22)[i], (.85, 1.0, .8)[i], .02), (0, math.pi, .5)[i], FOLK[i]), *(((1., .74, .44), 1.), ((.84, .93, 1.), 1.), ((1., .62, .32), .9))[i], cable=14.) for i in range(3)]
        for i in range(46): e = copy_of(cc[i % 3], (R.uniform(-15, 15), y - 12 + R.random() * 34, R.uniform(-22, 20)), R.choice((0, 0, .4, -.4))); o.append(e)
    return o
def home(n=96):
    """Her flat, exactly as she left it. Behind the window the city sinks: the flat goes up."""
    M = M8(); elevator(M, "96", opened=1., light=.35); wall = surface("painted_plaster_wall", 2.2, .4, tint=(.62, .55, .46), world=True); fl = surface("laminate_floor_02", 1.4, .3, world=True); X, Y0, Y1, h = 1.85, .265, 4.9, 2.6
    box("fl", (2 * X, Y1 - .22, .02), (0, (Y1 + .22) / 2, -.012), fl, 0); box("ce", (2 * X, Y1, .05), (0, Y1 / 2, h + .025), M["plaster"], 0)
    for s in (-1, 1): box("wa", (.1, Y1, h), (s * (X + .05), Y1 / 2, h / 2), wall, 0); box("sk", (.02, Y1 - .3, .10), (s * (X - .01), (Y1 + .3) / 2, .05), M["ceil"], .004); box("wf", (X - OW - .09, .02, h), (s * (X + OW + .09) / 2, Y0 - .01, h / 2), wall, 0)
    wx, z0, z1 = 1.42, .16, 2.42; box("wb", (2 * X, .16, z0), (0, Y1, z0 / 2), wall, 0); box("wb", (2 * X, .16, h - z1), (0, Y1, (h + z1) / 2), wall, 0); wf = plain("wframe", (.60, .59, .56), .35)
    for s in (-1, 1): box("wb", (X - wx, .16, z1 - z0), (s * (X + wx) / 2, Y1, (z0 + z1) / 2), wall, 0); drape("curt%d" % s, s * 1.56 - .28, s * 1.56 + .28, Y1 - .16, .03, 2.49, cloth("curtain%d" % s, (.36, .10, .055)), seed=s * 4., depth=.10)
    for x in (-wx, -wx / 3, wx / 3, wx): box("wm", (.055, .07, z1 - z0), (x, Y1 - .03, (z0 + z1) / 2), wf, .006)
    for z in (z0, .78, z1): box("wm", (2 * wx + .05, .07, .055), (0, Y1 - .03, z), wf, .006)
    box("sill", (2 * wx + .2, .20, .03), (0, Y1 - .13, z0 - .03), wf, .006); bar("rod", (-1.84, Y1 - .16, 2.50), (1.84, Y1 - .16, 2.50), .012, M["brass"]); glass_pane((2 * wx, .006, z1 - z0), (0, Y1 - .02, (z0 + z1) / 2), .05)
    model("sofa_02", (.0, 3.75, 0), 0, 1.); model("throw_pillows_01", (-.28, 3.72, .43), .25, .55); model("modern_coffee_table_01", (.0, 2.45, 0), 0, .72); box("rug", (2.2, 1.7, .012), (0, 2.55, .004), surface("dirty_carpet", .8, .6, tint=(.95, .42, .20), world=True), .004)
    model("wooden_bookshelf_worn", (-X + .30, 2.35, 0), math.pi / 2, .92); [within(model("decorative_book_set_01", (-X + .30, 2.35 + (.0, .55, -.6)[i], (.50, 1.02, 1.50)[i]), math.pi / 2, .9), 1.80, 2.90) for i in range(3)]
    model("potted_plant_01", (-1.45, 4.25, 0), .4, PL[0]); model("potted_plant_02", (1.32, 3.30, 0), 1.2, PL[1]); model("potted_plant_04", (.95, 4.72, z0 + .005), .4, 1.); model("potted_plant_04", (-.75, 4.72, z0 + .005), 2.0, .8)
    for y, z, s in ((1.55, 1.62, .62), (2.15, 1.50, .8), (2.75, 1.66, .55)): model("hanging_picture_frame_01", (X - .035, y, z), -math.pi / 2, s)
    mg = plain("mug", (.75, .70, .62), .25); cyl("mug", .040, .092, (.12, 2.32, TB + .046), mg, bevel=.004); cyl("coffee", .035, .003, (.12, 2.32, TB + .0935), plain("coffee", (.035, .012, .004), .08), bevel=0); tube("mughandle", [(.158, 2.32, TB + .070), (.186, 2.32, TB + .066), (.186, 2.32, TB + .032), (.158, 2.32, TB + .026)], .006, mg)
    m = plain("shade", (1., .62, .30), .8, 0, 5.); a = None
    for lx, ly, e, k in ((1.45, 4.35, 60, "a"), (-1.52, 1.15, 26, "b")): cyl("lampfoot", .13, .02, (lx, ly, .01), M["dark"], bevel=.004); bar("lamppole", (lx, ly, 0), (lx, ly, 1.45), .011, M["brass"]); q = cyl("lampshade", .17, .24, (lx, ly, 1.52), m, bevel=.01); q.visible_shadow = False; a = bpy.data.lights.new("lamp", "POINT"); a.energy = e; a.color = (1., .60, .30); a.shadow_soft_size = .15; o = link(bpy.data.objects.new("lamp", a)); o.location = (lx, ly - .05, 1.55)
    c2 = area("ceilfill", (-.6, 2.2, h - .05), .7, 11, (1., .70, .42), (-.6, 2.2, 0)); c2.visible_camera = False; city(M); film(n, exposure=.7); bg = bpy.context.scene.world.node_tree.nodes["Background"]; bg.inputs[0].default_value = (.018, .024, .040, 1); bg.inputs[1].default_value = 1.; shoot(n, lambda t: (0, -.75 + .3 * ease(t, 0, 4), 1.52), lambda t: (0, 4, 1.22), lens=19, seed=17, fstop=8, focus=lambda t: 4.5)

def note(n=72):
    """The rules, close."""
    M = M8(); elevator(M, "8"); film(n, exposure=.45); shoot(n, lambda t: (-.50 - .03 * ease(t, 0, 3), -.44 + .05 * ease(t, 0, 3), 1.53), lambda t: (-.618, 0, 1.515), lens=30, seed=19, fstop=4., focus=lambda t: .42)
def frank(n=96):
    """A warm hallway. Somebody with a torch, work clothes, hand held out. We never see the face clearly."""
    M = M8(); elevator(M, "72", opened=1., light=.35); corridor(M, 12., power=.30, warm=(1., .52, .22)); r = stand("frank", (.12, 1.95, 0), .06, ((.34, -.60, -.55), (-.02, -1., .06)), ((.10, -.72, -.10), (-.22, -.80, .62)), cap=True, **FOLK[0]); bpy.context.view_layer.update()
    c = sum((r.matrix_world @ r.pose.bones[f"finger{i}-1.R"].head for i in range(2, 6)), Vector()) / 4; d = (Vector((0, -1.2, 1.62)) - c).normalized(); q = d.to_track_quat("Z", "Y").to_euler(); bk = plain("torchbody", (.02, .02, .022), .35, .3); cyl("torch", .017, .17, tuple(c - d * .02), bk, tuple(q)); cyl("torchhead", .029, .055, tuple(c + d * .085), bk, tuple(q)); cyl("torchlens", .025, .004, tuple(c + d * .114), plain("torchlens", (1., .93, .80), .4, 0, 420.), tuple(q), bevel=0)
    s = bpy.data.lights.new("beam", "SPOT"); s.energy = 520; s.color = (1., .92, .78); s.spot_size = .9; s.spot_blend = .8; s.shadow_soft_size = .02; o = link(bpy.data.objects.new("beam", s)); o.location = c + d * .13; o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler(); m = murk(12., .075, (1., .92, .82), .0); m.name = "haze"
    film(n, exposure=.45); bpy.context.scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1); shoot(n, lambda t: (0, -1.05, 1.55), lambda t: (.05, 1.6, 1.40), lens=20, seed=23, fstop=4., focus=lambda t: 2.6)

if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]; reset(); sc = cycles(pct=int(a[2]), samples=int(a[3]), blur=True); globals()[a[0]](); spec = a[4] if len(a) > 4 else "all"
    fr = list(range(sc.frame_start, sc.frame_end + 1)) if spec == "all" else [int(x) for x in spec.split(",")] if "-" not in spec else list(range(int(spec.split("-")[0]), int(spec.split("-")[1]) + 1)); fr = [min(f, sc.frame_end) for f in fr]; os.makedirs(a[1], exist_ok=True)
    for f in fr:
        out = os.path.join(os.path.abspath(a[1]), f"{f:04d}.png")
        if os.path.exists(out): continue
        t0 = time.time(); sc.frame_set(f); sc.render.filepath = out; bpy.ops.render.render(write_still=True); print(f"FRAME {f} {time.time() - t0:.0f}s", flush=True)
