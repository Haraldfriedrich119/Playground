"""Photoreal room kit for POV films: Cycles set-up, CC0 surfaces and models from Poly Haven (scripts/polyhaven.py)."""
import math, os, random
import bpy
from mathutils import Euler, Matrix, Vector, noise
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..")); PH = os.path.join(ROOT, "blender", "assets", "ph")

def reset():
    for c in (bpy.data.objects, bpy.data.meshes, bpy.data.lights, bpy.data.cameras):
        for x in list(c): c.remove(x)
def cycles(w=1080, h=1920, pct=50, samples=96, blur=False):
    sc = bpy.context.scene; sc.render.engine = "CYCLES"; c = sc.cycles
    p = bpy.context.preferences.addons["cycles"].preferences
    try:
        dev = os.environ.get("CYCLES_DEVICE", "METAL")   # OPTIX on Kaggle
        p.compute_device_type = dev; p.get_devices(); [setattr(d, "use", d.type == dev) for d in p.devices]; c.device = "GPU"
    except TypeError: c.device = "CPU"
    c.samples = samples; c.use_adaptive_sampling = True; c.adaptive_threshold = 0.03; c.use_denoising = True; c.denoising_use_gpu = c.device == "GPU"   # Kaggle T4: 5 s instead of 11 s a frame
    c.max_bounces = 8; c.transparent_max_bounces = 48; c.diffuse_bounces = 4; c.sample_clamp_indirect = 4; c.caustics_reflective = c.caustics_refractive = False
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, pct
    sc.render.use_motion_blur = blur; sc.render.use_persistent_data = True
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
    wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
    wd.node_tree.nodes["Background"].inputs[0].default_value = (0.01, 0.014, 0.022, 1)
    return sc
def link(o): bpy.context.scene.collection.objects.link(o); return o

def surface(slug, scale=1.0, bump=0.4, tint=None, rough=1.0, dust=0.0, box=True, world=False):
    """Material from a Poly Haven texture set, box-projected in metres (scale = metres per tile)."""
    m = bpy.data.materials.new(slug); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links
    b = N["Principled BSDF"]; tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1 / scale,) * 3
    geo = "Object" if box else "UV"; L.new(N.new("ShaderNodeNewGeometry").outputs["Position"] if world else tc.outputs[geo], mp.inputs[0])
    def img(f, col):
        t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(os.path.join(PH, slug, f + ".jpg"), check_existing=True)
        if not col: t.image.colorspace_settings.name = "Non-Color"
        if box: t.projection = "BOX"; t.projection_blend = 0.2
        L.new(mp.outputs[0], t.inputs[0]); return t
    col = img("diff", True).outputs[0]
    if tint:
        x = N.new("ShaderNodeMix"); x.data_type = "RGBA"; x.blend_type = "MULTIPLY"; x.inputs[0].default_value = 1
        L.new(col, x.inputs[6]); x.inputs[7].default_value = (*tint, 1); col = x.outputs[2]
    r = img("rough", False).outputs[0]
    ma = N.new("ShaderNodeMath"); ma.operation = "MULTIPLY"; ma.inputs[1].default_value = rough; ma.use_clamp = True; L.new(r, ma.inputs[0]); r = ma.outputs[0]
    if dust:   # grey film, thicker in patches
        n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 7; n.inputs["Detail"].default_value = 12; L.new(tc.outputs["Object"], n.inputs[0])
        k = N.new("ShaderNodeMapRange"); k.inputs[1].default_value = .35; k.inputs[2].default_value = .75; k.inputs[4].default_value = dust; L.new(n.outputs[0], k.inputs[0])
        x = N.new("ShaderNodeMix"); x.data_type = "RGBA"; L.new(k.outputs[0], x.inputs[0]); L.new(col, x.inputs[6]); x.inputs[7].default_value = (.32, .30, .28, 1); col = x.outputs[2]
        y = N.new("ShaderNodeMix"); L.new(k.outputs[0], y.inputs[0]); L.new(r, y.inputs[2]); y.inputs[3].default_value = .95; r = y.outputs[0]
    L.new(col, b.inputs["Base Color"]); L.new(r, b.inputs["Roughness"])
    if os.path.exists(os.path.join(PH, slug, "disp.jpg")) and bump:
        d = N.new("ShaderNodeBump"); d.inputs["Strength"].default_value = bump; d.inputs["Distance"].default_value = .004
        L.new(img("disp", False).outputs[0], d.inputs["Height"]); L.new(d.outputs[0], b.inputs["Normal"])
    return m
def plain(name, col, rough=.5, metal=0., emit=0.):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    if emit: b.inputs["Emission Color"].default_value = (*col, 1); b.inputs["Emission Strength"].default_value = emit
    return m
def box(name, size, loc, m, bevel=.004, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1); o = bpy.context.object; o.name = name; o.scale = size
    bpy.ops.object.transform_apply(scale=True); o.location = loc; o.rotation_euler = rot; o.data.materials.append(m)
    if bevel:
        v = o.modifiers.new("b", "BEVEL"); v.width = bevel; v.segments = 3; o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons)); w = o.modifiers.new("n", "WEIGHTED_NORMAL")
    return o
def model(name, loc=(0, 0, 0), rz=0., scale=1., only=None):
    """Append a Poly Haven model; `only` = part of the object names."""
    with bpy.data.libraries.load(os.path.join(PH, name, name + ".blend")) as (a, b): b.objects = [n for n in a.objects if not n.startswith("wdg") and (only is None or only in n)]
    root = link(bpy.data.objects.new(name, None)); keep = set(b.objects)
    for o in b.objects:
        if o is None or o.type not in ("MESH", "ARMATURE", "EMPTY", "CURVE"): continue
        link(o)
        if o.parent not in keep: o.parent = root
    root.location = loc; root.rotation_euler.z = rz; root.scale = (scale,) * 3; return root
def area(name, loc, size, energy, col=(1, 1, 1), look=None, size_y=None):
    l = bpy.data.lights.new(name, "AREA"); l.energy = energy; l.color = col; l.size = size
    if size_y: l.shape = "RECTANGLE"; l.size_y = size_y
    o = link(bpy.data.objects.new(name, l)); o.location = loc
    if look: o.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o
def camera(pos, look, lens=24, roll=0., fstop=None, focus=None):
    c = bpy.data.cameras.new("cam"); c.lens = lens; c.sensor_fit = "HORIZONTAL" if False else "VERTICAL"; c.sensor_height = 36; c.clip_start = .01
    o = link(bpy.data.objects.new("cam", c)); o.location = pos
    o.rotation_euler = ((Vector(look) - Vector(pos)).to_track_quat("-Z", "Y") @ Euler((0, 0, math.radians(roll))).to_quaternion()).to_euler()
    if fstop: c.dof.use_dof = True; c.dof.aperture_fstop = fstop; c.dof.focus_distance = focus
    bpy.context.scene.camera = o; return o
def fluff(n, x, y, seed=1, z=.001, m=None):
    """Dust: loose hairs and small lint balls on the floor."""
    R = random.Random(seed); cu = bpy.data.curves.new("fluff", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = .00013; cu.bevel_resolution = 1
    def strand(p, ln, up):
        k = 9; s = cu.splines.new("POLY"); s.points.add(k - 1); a = R.uniform(0, 6.3); q = Vector(p)
        for i in range(k):
            s.points[i].co = (*q, 1); a += R.uniform(-.9, .9); q = q + Vector((math.cos(a), math.sin(a), R.uniform(-up, up))) * ln / k; q.z = max(z, q.z)
    for _ in range(n): strand((R.uniform(*x), R.uniform(*y), z), R.uniform(.01, .07), .15)
    for _ in range(n // 14):
        c = Vector((R.uniform(*x), R.uniform(*y), z)); r = R.uniform(.003, .008)
        for _ in range(70): strand(c + Vector((R.gauss(0, r), R.gauss(0, r), abs(R.gauss(0, r * .7)))), R.uniform(.005, .018), .8)
    o = link(bpy.data.objects.new("fluff", cu)); cu.materials.append(m or plain("lint", (.42, .40, .38), .95)); return o
def drape(name, x0, x1, y, z0, z1, m, seed=0., depth=.02, nx=220, nz=40):
    """Hanging edge of a sheet, with folds and an uneven hem."""
    v, f = [], []
    for j in range(nz + 1):
        for i in range(nx + 1):
            u = i / nx; t = j / nz; x = x0 + (x1 - x0) * u; hem = z0 + .035 * noise.noise((x * 1.7, seed, 0)); zz = z1 + (hem - z1) * t
            a = noise.noise((x * 5 + seed, t * .5, 1)) + .45 * noise.noise((x * 13, t, seed))
            v.append((x + .01 * noise.noise((x * 4, t * 3, 5)), y + depth * a * (.2 + t), zz))
    for j in range(nz):
        for i in range(nx): a = j * (nx + 1) + i; f.append((a, a + 1, a + nx + 2, a + nx + 1))
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], f); me.polygons.foreach_set("use_smooth", [True] * len(f)); o = link(bpy.data.objects.new(name, me)); me.materials.append(m)
    s = o.modifiers.new("s", "SOLIDIFY"); s.thickness = .0018; return o

def wobble(t, seed, amp, speed=1.):
    """Hand-held drift: slow sway plus a small tremor."""
    return amp * (noise.noise((t * .55 * speed, seed, 0)) + .35 * noise.noise((t * 1.7 * speed, seed, 9)) + .08 * noise.noise((t * 6.5 * speed, seed, 4)))
def ease(t, a, b): x = min(1, max(0, (t - a) / (b - a))); return x * x * (3 - 2 * x)
