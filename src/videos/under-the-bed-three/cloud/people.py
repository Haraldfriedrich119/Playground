"""Realistic people from MPFB / MakeHuman (CC0 assets) for Blender reels.
Needs BLENDER_USER_RESOURCES=blender/assets/mpfb/user (separate Blender profile with the MPFB extension)."""
import math, os, sys
import bpy
from mathutils import Matrix, Vector

M = "bl_ext.user_default.mpfb.services."
def _svc(mod, cls):
    __import__(M + mod); return getattr(sys.modules[M + mod], cls)

def data(*p):
    return os.path.join(_svc("locationservice", "LocationService").get_user_data(), *p)

def human(name, gender=1.0, age=0.5, muscle=0.5, weight=0.5, height=0.5, race=(0.0, 1.0, 0.0), skin="young_caucasian_male",
          clothes=(), hair=None, eyes=True, subdiv=1):
    """→ (body mesh, armature). Faces -Y, feet on z=0. race = (asian, caucasian, african)."""
    H = _svc("humanservice", "HumanService")
    ms = {"gender": gender, "age": age, "muscle": muscle, "weight": weight, "proportions": 0.5, "height": height,
          "cupsize": 0.5, "firmness": 0.5, "race": dict(asian=race[0], caucasian=race[1], african=race[2])}
    b = H.create_human(macro_detail_dict=ms); b.name = name
    _svc("targetservice", "TargetService").bake_targets(b)
    rig = H.add_builtin_rig(b, "default"); rig.name = name + "_rig"
    H.set_character_skin(data("skins", skin, skin + ".mhmat"), b, skin_type="ENHANCED_SSS")
    def add(kind, n, t):
        o = H.add_mhclo_asset(data(kind, n, n + ".mhclo"), b, asset_type=t, subdiv_levels=subdiv, material_type="MAKESKIN")
        o.name = f"{name}_{n}"; return o
    parts = [add("clothes", c, "Clothes") for c in clothes]
    if hair: parts.append(add("hair", hair, "Hair"))
    if eyes:
        for k, n, t in (("eyes", "low-poly", "Eyes"), ("eyebrows", "eyebrow001", "Eyebrows"), ("eyelashes", "eyelashes01", "Eyelashes")):
            try: parts.append(add(k, n, t))
            except Exception as e: print("part failed", n, e)
    m = b.modifiers.new("sub", "SUBSURF"); m.levels = 0; m.render_levels = subdiv
    for o in [b] + parts:
        for p in o.data.polygons: p.use_smooth = True
    return b, rig

def bend(rig, bone, axis, deg):
    """Turn a bone (with everything hanging on it) around an axis of the standing figure: X = to its left, -Y = forward, Z = up."""
    pb = rig.pose.bones[bone]; h = pb.head.copy()
    R = Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, Vector(axis)) @ Matrix.Translation(-h)
    pb.matrix = R @ pb.matrix
    bpy.context.view_layer.update()

def point(rig, bone, target, roll=0.0):
    """Turn a bone so that it points along `target` (axes of the standing figure), then roll it around itself."""
    pb = rig.pose.bones[bone]; h = pb.head.copy(); d = (pb.tail - pb.head).normalized(); t = Vector(target).normalized()
    R = d.rotation_difference(t).to_matrix().to_4x4()
    if roll: R = Matrix.Rotation(math.radians(roll), 4, t) @ R
    pb.matrix = Matrix.Translation(h) @ R @ Matrix.Translation(-h) @ pb.matrix
    bpy.context.view_layer.update()

def keep_only(objs, rig, names):
    """Show only what follows the given bones (for example one arm in a first-person shot)."""
    for o in objs:
        idx = [o.vertex_groups[n].index for n in names if n in o.vertex_groups]
        vs = [v.index for v in o.data.vertices if sum(g.weight for g in v.groups if g.group in idx) > 0.5]
        g = o.vertex_groups.new(name="_keep"); g.add(vs, 1.0, "REPLACE")
        m = o.modifiers.new("keep", "MASK"); m.vertex_group = "_keep"
        for i, x in enumerate(o.modifiers):
            if x == m: o.modifiers.move(i, 0)
