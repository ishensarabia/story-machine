"""Primitive-shape scene kit. Runs INSIDE Blender (bpy). Everything is built from boxes, cylinders and
spheres so scenes are generated from a shot description with no external assets.

Coordinates: metres, Z up. Default "front" of characters/facades faces -Y (toward a camera at -Y)."""
import math
import random

import bmesh
import bpy
import mathutils
from mathutils import Vector

_MATS: dict = {}


# ---------------------------------------------------------------- basics
def reset():
    global _FONT
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _MATS.clear()
    _GEARS.clear()
    _BILLBOARDS.clear()
    _FONT = None                      # factory reset frees loaded fonts
    # Constant-speed camera/character moves (no ease-in at every cut).
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"


def hex_rgb(h: str) -> tuple:
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb)


def mat(color: str, rough: float = 0.85, emit: str | None = None, strength: float = 0.0, metal: float = 0.0):
    key = (color, rough, emit, strength, metal)
    if key in _MATS:
        return _MATS[key]
    m = bpy.data.materials.new(f"m_{color}_{emit or ''}")
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    rgb = hex_rgb(color)
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*hex_rgb(emit), 1)
        b.inputs["Emission Strength"].default_value = strength
    m.diffuse_color = (*rgb, 1)
    _MATS[key] = m
    return m


def _link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def empty(name: str, loc=(0, 0, 0), rot_z: float = 0.0, parent=None):
    ob = _link(bpy.data.objects.new(name, None))
    ob.location = loc
    ob.rotation_euler = (0, 0, math.radians(rot_z))
    ob.parent = parent
    return ob


def _obj_from_bm(name, bm, material, loc, parent, rot=(0, 0, 0), bevel=0.0):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if material is not None:
        me.materials.append(material)
    ob = _link(bpy.data.objects.new(name, me))
    ob.location = loc
    ob.rotation_euler = tuple(math.radians(r) for r in rot)
    ob.parent = parent
    if bevel:
        mod = ob.modifiers.new("bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
    return ob


def box(size, loc, material, parent=None, rot=(0, 0, 0), bevel=0.0, name="box"):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
    return _obj_from_bm(name, bm, material, loc, parent, rot, bevel)


def cyl(radius, depth, loc, material, parent=None, rot=(0, 0, 0), segs=16, radius2=None, name="cyl"):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=radius,
                          radius2=radius if radius2 is None else radius2, depth=depth)
    return _obj_from_bm(name, bm, material, loc, parent, rot)


def sphere(radius, loc, material, parent=None, name="sph"):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=radius)
    ob = _obj_from_bm(name, bm, material, loc, parent)
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def prism(width, depth, height, loc, material, parent=None, name="gable"):
    """Triangular gable roof: base width along X, depth along Y, apex up."""
    bm = bmesh.new()
    w, d = width / 2, depth / 2
    pts = [(-w, -d, 0), (w, -d, 0), (0, -d, height), (-w, d, 0), (w, d, 0), (0, d, height)]
    v = [bm.verts.new(p) for p in pts]
    for f in ((0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)):
        bm.faces.new([v[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _obj_from_bm(name, bm, material, loc, parent)


def point_light(loc, power, color="#ffb066", radius=0.15, parent=None):
    ld = bpy.data.lights.new("pl", "POINT")
    ld.energy = power
    ld.color = hex_rgb(color)
    ld.shadow_soft_size = radius
    ob = _link(bpy.data.objects.new("pl", ld))
    ob.location = loc
    ob.parent = parent
    return ob


# ---------------------------------------------------------------- characters
POSES = {
    #        (L arm x, L arm y, R arm x, R arm y, L leg x, R leg x)
    "stand": (0, 0, 0, 0, 0, 0),
    "wave": (0, 0, 0, -150, 0, 0),
    "point": (0, 0, -85, 0, 0, 0),
    "scared": (-120, 20, -120, -20, 0, 0),
    "arms_out": (0, 80, 0, -80, 0, 0),
    "walk": (25, 0, -25, 0, -25, 25),
    "sit": (-40, 0, -40, 0, -90, -90),
    "think": (0, 0, -140, -30, 0, 0),             # hand scratching the top of the head
}
# Arm y (sideways, applied after x): kit armL hangs at -X, armR at +X, and +y swings a hanging arm toward -X,
# so outward is +y for armL / -y for armR. Once x has raised the arm past horizontal the direction flips.
# (2026-11-22 fix: wave/arms_out had it backwards and swung the arm across the body.)


def character(spec: dict, look: dict, parent=None):
    """Blocky figure ~2.1m tall. spec: pos [x,y], turn (deg, 0 faces -Y), pose, face.
    look: shirt, pants, skin, hair, hair_style (short|long|bald|spiky), beard, hat, shoes."""
    x, y = spec.get("pos", [0, 0])[:2]
    root = empty(f"chr_{spec.get('who', 'x')}", (x, y, 0), spec.get("turn", 0), parent)
    s = spec.get("scale", 1.0)
    root.scale = (s, s, s)
    shirt = mat(look.get("shirt", "#c0392b"))
    pants = mat(look.get("pants", "#2c3e50"))
    skin = mat(look.get("skin", "#f1c27d"), 0.6)
    hair = mat(look.get("hair", "#3b2414"))
    black = mat("#111111", 0.4)
    sitting = spec.get("pose") == "sit"
    hip_z = 0.55 if sitting else 0.9

    pose = POSES.get(spec.get("pose", "stand"), POSES["stand"])
    limbs = {}
    for side, sx in (("L", -0.2), ("R", 0.2)):          # legs pivot at hip
        piv = empty(f"leg{side}", (sx, 0, hip_z), 0, root)
        box((0.38, 0.4, 0.9), (0, 0, -0.45), pants, piv, bevel=0.03)
        box((0.4, 0.44, 0.12), (0, -0.03, -0.86), mat(look.get("shoes", "#222222")), piv, bevel=0.02)
        piv.rotation_euler.x = math.radians(pose[4 if side == "L" else 5])
        limbs[f"leg{side}"] = piv
    box((0.8, 0.4, 0.8), (0, 0, hip_z + 0.4), shirt, root, bevel=0.03)          # torso
    for side, sx in (("L", -0.6), ("R", 0.6)):          # arms pivot at shoulder
        piv = empty(f"arm{side}", (sx, 0, hip_z + 0.72), 0, root)
        box((0.38, 0.38, 0.8), (0, 0, -0.32), shirt, piv, bevel=0.03)
        box((0.36, 0.36, 0.14), (0, 0, -0.78), skin, piv, bevel=0.03)          # hand
        i = 0 if side == "L" else 2
        piv.rotation_euler = (math.radians(pose[i]), math.radians(pose[i + 1]), 0)
        limbs[f"arm{side}"] = piv

    hz = hip_z + 0.8 + 0.3                               # head centre
    head = empty("head", (0, 0, hz), 0, root)
    box((0.6, 0.55, 0.55), (0, 0, 0), skin, head, bevel=0.1)
    style = look.get("hair_style", "short")
    if style != "bald":
        box((0.64, 0.6, 0.16), (0, 0.02, 0.27), hair, head, bevel=0.05)
        box((0.64, 0.2, 0.42), (0, 0.22, 0.05), hair, head, bevel=0.04)       # back
        if style == "long":
            box((0.68, 0.24, 0.8), (0, 0.24, -0.25), hair, head, bevel=0.05)
        if style == "spiky":
            for k in range(4):
                box((0.14, 0.14, 0.18), (-0.24 + k * 0.16, 0, 0.38), hair, head, rot=(0, 15, 0))
    if look.get("hat"):
        box((0.8, 0.75, 0.05), (0, 0, 0.32), mat(look.get("hat_color", "#2b2b2b")), head)
        box((0.6, 0.55, 0.32), (0, 0, 0.48), mat(look.get("hat_color", "#2b2b2b")), head, bevel=0.03)
    _face(spec.get("face", "neutral"), head, black, look)
    return root, limbs, Vector((x, y, hz * s))


def _face(face, head, black, look):
    fy = -0.285
    eye_h = 0.13 if face == "scared" else 0.09
    for ex in (-0.13, 0.13):
        box((0.07, 0.02, eye_h), (ex, fy, 0.05), black, head)
    if face in ("sad", "angry"):
        tilt = 20 if face == "sad" else -20
        for ex, sgn in ((-0.13, 1), (0.13, -1)):
            box((0.13, 0.02, 0.03), (ex, fy, 0.16), black, head, rot=(0, tilt * sgn, 0))
    if face == "smile":
        box((0.2, 0.02, 0.035), (0, fy, -0.11), black, head)
        for ex in (-0.11, 0.11):
            box((0.04, 0.02, 0.05), (ex, fy, -0.09), black, head)
    elif face == "scared":
        box((0.1, 0.02, 0.12), (0, fy, -0.12), black, head)
    elif face == "sad":
        box((0.18, 0.02, 0.035), (0, fy, -0.13), black, head)
        box((0.04, 0.02, 0.1), (-0.13, fy, -0.04), mat("#5dade2", 0.2), head)   # tear
    else:
        box((0.16, 0.02, 0.03), (0, fy, -0.11), black, head)
    if look.get("beard"):
        b = mat(look.get("hair", "#dddddd"))
        box((0.5, 0.06, 0.16), (0, fy - 0.02, -0.2), b, head, bevel=0.03)
        box((0.3, 0.05, 0.05), (0, fy - 0.03, -0.07), b, head)


def animate_character(root, limbs, spec, frames):
    anim = spec.get("anim")
    if anim == "walk":
        start = root.location.copy()
        to = spec.get("to", [start.x, start.y])
        root.keyframe_insert("location", frame=1)
        root.location = (to[0], to[1], 0)
        root.keyframe_insert("location", frame=frames)
        step = 8
        for f in range(1, frames + 1, step):
            sgn = 1 if (f // step) % 2 == 0 else -1
            for name, base in (("armL", 25), ("armR", -25), ("legL", -25), ("legR", 25)):
                limbs[name].rotation_euler.x = math.radians(base * sgn)
                limbs[name].keyframe_insert("rotation_euler", frame=f)
    elif anim == "wave" and hasattr(limbs["armR"], "wave"):     # rigged model: bend the elbow, wave the forearm
        limbs["armR"].wave(frames)
    elif anim == "wave":
        for f in range(1, frames + 1, 6):
            limbs["armR"].rotation_euler.y = math.radians(-150 if (f // 6) % 2 == 0 else -125)
            limbs["armR"].keyframe_insert("rotation_euler", frame=f)


# ---------------------------------------------------------------- props
def lamp(spec, parent=None):
    x, y = spec["pos"][:2]
    on = spec.get("on", True)
    h = spec.get("height", 4.2)
    g = empty("lamp", (x, y, 0), spec.get("turn", 0), parent)
    dark = mat("#1b1b1b", 0.5, metal=0.6)
    cyl(0.2, 0.3, (0, 0, 0.15), dark, g)
    cyl(0.07, h, (0, 0, h / 2), dark, g)
    box((0.42, 0.42, 0.08), (0, 0, h + 0.02), dark, g)
    box((0.48, 0.48, 0.08), (0, 0, h + 0.62), dark, g)
    cyl(0.32, 0.25, (0, 0, h + 0.78), dark, g, segs=4, radius2=0.02, rot=(0, 0, 45))
    glass = mat("#fff2c4", 0.2, "#ffc46b", 12.0) if on else mat("#2a2f3a", 0.15)
    lantern = [box((0.34, 0.34, 0.52), (0, 0, h + 0.32), glass, g)]
    for cx, cy in ((-0.19, -0.19), (0.19, -0.19), (-0.19, 0.19), (0.19, 0.19)):
        lantern.append(box((0.04, 0.04, 0.56), (cx, cy, h + 0.32), dark, g))
    for ob in lantern:                       # the bulb sits inside the glass: don't let it block its own light
        ob.visible_shadow = False
    if on:
        point_light((0, 0, h + 0.15), spec.get("power", 1600), "#ffb25c", 0.25, g)
    return g, Vector((x, y, h + 0.3))


def door(spec, parent=None):
    """Free-standing front door on a wall section (good for close-ups)."""
    x, y = spec["pos"][:2]
    g = empty("door", (x, y, 0), spec.get("turn", 0), parent)
    wall = mat(spec.get("wall", "#f3e2c3"))
    box((3.2, 0.3, 3.4), (0, 0.15, 1.7), wall, g)
    box((1.3, 0.12, 2.35), (0, -0.04, 1.17), mat("#ffffff"), g)                  # frame
    wood = mat(spec.get("color", "#4a2a17"), 0.6)
    box((1.05, 0.12, 2.15), (0, -0.09, 1.08), wood, g)
    for zz in (0.55, 1.55):
        box((0.75, 0.04, 0.7), (0, -0.16, zz), mat("#3a2010", 0.6), g)          # panels
    brass = mat("#c9a227", 0.3, metal=1.0)
    sphere(0.05, (0.38, -0.2, 1.0), brass, g)
    cyl(0.09, 0.03, (0, -0.17, 1.6), brass, g, rot=(90, 0, 0))                  # knocker
    box((1.6, 0.6, 0.18), (0, -0.3, 0.09), mat("#9a9285"), g)                    # step
    return g, Vector((x, y - 0.2, 1.3))


def ladder(spec, parent=None):
    x, y = spec["pos"][:2]
    h = spec.get("height", 3.2)
    g = empty("ladder", (x, y, 0), spec.get("turn", 0), parent)
    lean = empty("lean", (0, 0, 0), 0, g)
    lean.rotation_euler.x = math.radians(-spec.get("lean", 12))
    wood = mat(spec.get("color", "#8b5a2b"), 0.7)
    for sx in (-0.25, 0.25):
        box((0.07, 0.07, h), (sx, 0, h / 2), wood, lean)
    n = int(h / 0.32)
    for k in range(1, n):
        box((0.5, 0.05, 0.05), (0, 0, k * 0.32), wood, lean)
    return g, Vector((x, y, h * 0.6))


def tree(spec, parent=None):
    x, y = spec["pos"][:2]
    g = empty("tree", (x, y, 0), 0, parent)
    cyl(0.18, 2.0, (0, 0, 1.0), mat("#5b3a1e"), g, segs=8)
    for i, (z, r) in enumerate(((2.4, 1.3), (3.2, 1.0), (3.9, 0.6))):
        cyl(r, 1.2, (0, 0, z), mat(spec.get("color", "#2f5d34")), g, segs=8, radius2=r * 0.4)
    return g, Vector((x, y, 2.5))


def table(spec, parent=None):
    x, y = spec["pos"][:2]
    g = empty("table", (x, y, 0), spec.get("turn", 0), parent)
    wood = mat(spec.get("color", "#7a4b2a"), 0.6)
    box((1.6, 0.9, 0.08), (0, 0, 0.78), wood, g)
    for lx, ly in ((-0.7, -0.38), (0.7, -0.38), (-0.7, 0.38), (0.7, 0.38)):
        box((0.08, 0.08, 0.76), (lx, ly, 0.38), wood, g)
    if spec.get("candle"):
        cyl(0.04, 0.2, (0.3, 0, 0.92), mat("#f5f0e1"), g)
        sphere(0.03, (0.3, 0, 1.05), mat("#ffd27a", 0.2, "#ffb347", 20.0), g)
        point_light((0.3, 0, 1.1), 40, "#ffae4d", 0.05, g)
    return g, Vector((x, y, 0.9))


def chair(spec, parent=None):
    x, y = spec["pos"][:2]
    g = empty("chair", (x, y, 0), spec.get("turn", 0), parent)
    wood = mat(spec.get("color", "#6b3f22"), 0.6)
    box((0.5, 0.5, 0.06), (0, 0, 0.48), wood, g)
    box((0.5, 0.06, 0.6), (0, 0.22, 0.8), wood, g)
    for lx, ly in ((-0.21, -0.21), (0.21, -0.21), (-0.21, 0.21), (0.21, 0.21)):
        box((0.05, 0.05, 0.46), (lx, ly, 0.23), wood, g)
    return g, Vector((x, y, 0.6))


def bed(spec, parent=None):
    x, y = spec["pos"][:2]
    g = empty("bed", (x, y, 0), spec.get("turn", 0), parent)
    box((1.4, 2.2, 0.35), (0, 0, 0.3), mat("#5a3a22"), g)
    box((1.3, 2.0, 0.2), (0, 0, 0.55), mat(spec.get("color", "#d9d4c7")), g, bevel=0.05)
    box((1.3, 1.2, 0.08), (0, -0.35, 0.68), mat(spec.get("blanket", "#3b5b8c")), g, bevel=0.03)
    box((0.9, 0.4, 0.15), (0, 0.75, 0.72), mat("#f4f4f4"), g, bevel=0.06)
    box((1.4, 0.1, 1.0), (0, 1.1, 0.6), mat("#5a3a22"), g)
    return g, Vector((x, y, 0.7))


def window(spec, parent=None):
    """Window on a wall section; lit=True glows warm from inside."""
    x, y = spec["pos"][:2]
    z = spec.get("z", 1.6)
    g = empty("window", (x, y, 0), spec.get("turn", 0), parent)
    if spec.get("wall", True):
        box((3.0, 0.3, 3.4), (0, 0.15, 1.7), mat(spec.get("wall_color", "#f3e2c3")), g)
    box((1.25, 0.1, 1.55), (0, -0.03, z), mat("#ffffff"), g)
    glass = mat("#ffd9a0", 0.2, "#ff9f43", 4.0) if spec.get("lit") else mat("#1d2433", 0.1)
    box((1.0, 0.1, 1.3), (0, -0.06, z), glass, g)
    box((1.0, 0.04, 0.05), (0, -0.12, z), mat("#ffffff"), g)
    box((0.05, 0.04, 1.3), (0, -0.12, z), mat("#ffffff"), g)
    if spec.get("open"):
        box((0.5, 0.06, 1.3), (-0.8, -0.35, z), mat("#ffffff"), g, rot=(0, 0, 50))
    return g, Vector((x, y - 0.1, z))


# ---------------------------------------------------------------- explainer kit
# Explainer props take pos [x, y] or [x, y, z] (z also via "z"). Any prop can "appear" (seconds) with a pop.
FPS = 30
FRAMES = 90          # set by build_scene before each shot (animations loop or run over the whole shot)
STILL = False        # stills ignore "appear" so every element shows in the preview sheet
_GEARS: dict = {}    # id -> gear info, so a gear can be "driven_by" another and mesh automatically
_BILLBOARDS: list = []
TEXMAT = None        # real style: real.pbr (texture name, tint) -> material, used by shape "tex"
_FONT = None
FONT_FILES = (r"C:\Windows\Fonts\ariblk.ttf", r"C:\Windows\Fonts\seguibl.ttf", r"C:\Windows\Fonts\arialbd.ttf")


def _pos3(spec, z_default=0.0) -> Vector:
    p = list(spec.get("pos", [0, 0]))
    return Vector((p[0], p[1], p[2] if len(p) > 2 else spec.get("z", z_default)))


def _fcurves(ob):
    """F-curves of an object's action (Blender 5 keeps them in slot channelbags)."""
    ad = ob.animation_data
    if not ad or not ad.action:
        return []
    if hasattr(ad.action, "fcurves"):
        return list(ad.action.fcurves)
    from bpy_extras import anim_utils
    cb = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
    return list(cb.fcurves) if cb else []


def _loop(ob, data_path=None):
    for fc in _fcurves(ob):
        if data_path is None or fc.data_path == data_path:
            fc.modifiers.new("CYCLES")


def _aim_quat(direction: Vector):
    """Rotation that points local +Z along direction."""
    return direction.normalized().to_track_quat("Z", "Y")


def glass_mat(color: str, alpha: float = 0.3):
    key = ("glass", color, alpha)
    if key in _MATS:
        return _MATS[key]
    m = mat(color, 0.1).copy()
    m.node_tree.nodes.get("Principled BSDF").inputs["Alpha"].default_value = alpha
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = "BLENDED"
    else:
        m.blend_method = "BLEND"
    m.use_backface_culling = True                     # one layer per object: no self-sorting flicker
    if hasattr(m, "use_transparency_overlap"):
        m.use_transparency_overlap = False
    _MATS[key] = m
    return m


def appear(ob, at: float, dur: float = 0.25):
    """Pop an object in at `at` seconds (scale 0 -> 1.08 -> 1)."""
    if STILL or not at or at <= 0:
        return
    f0 = max(1, int(at * FPS))
    s = ob.scale.copy()
    for f, k in ((1, 0.0), (f0, 0.0), (f0 + int(dur * FPS * 0.7), 1.08), (f0 + int(dur * FPS), 1.0)):
        ob.scale = s * k if k else Vector((1e-4, 1e-4, 1e-4))
        ob.keyframe_insert("scale", frame=f)
    ob.scale = s


def gear(spec, parent=None):
    """Spinning gear. axis "y" (default) faces the camera, "z" lies flat, "x" faces sideways.
    spin = turns per second. With driven_by: <gear id>, radius/position/spin/phase are worked out so the
    teeth mesh: give teeth and dir (degrees around the driver, 0 = right, 90 = up)."""
    teeth = int(spec.get("teeth", 12))
    axis = spec.get("axis", "y")
    drv = _GEARS.get(spec.get("driven_by"))
    if spec.get("driven_by") and not drv:
        raise KeyError(f"gear driven_by '{spec['driven_by']}' must come after that gear in props")
    if drv:
        axis = drv["axis"]
        radius = drv["radius"] * teeth / drv["teeth"]
        th = math.radians(spec.get("dir", 0))
        dist = drv["radius"] + radius + 0.02
        centre = drv["centre"] + drv["frame"] @ Vector((math.cos(th) * dist, math.sin(th) * dist, 0))
        spin = -drv["spin"] * drv["teeth"] / teeth
        f = ((spec.get("dir", 0) - drv["phase"]) / (360 / drv["teeth"])) % 1.0
        phase = spec.get("dir", 0) + 180 - (0.5 - f) * (360 / teeth)    # tooth of one sits in a gap of the other
    else:
        radius = spec.get("radius", 1.0)
        centre = _pos3(spec, radius + 0.3)
        spin = spec.get("spin", 0.25)
        phase = spec.get("phase", 0.0)
    rot = {"y": (90, 0, 0), "z": (0, 0, 0), "x": (90, 0, 90)}[axis]
    g = empty("gear", centre, 0, parent)
    g.rotation_euler = tuple(math.radians(r) for r in rot)
    spinner = empty("spin", (0, 0, 0), 0, g)
    color = mat(spec.get("color", "#f2b134"), 0.45, metal=spec.get("metal", 0.3))
    thick = spec.get("thickness", 0.35)
    module = 2 * radius / teeth
    cyl(radius - 0.6 * module, thick, (0, 0, 0), color, spinner, segs=max(16, teeth * 2))
    tw = math.pi * module * 0.5
    for k in range(teeth):
        a = math.radians(phase + k * 360 / teeth)
        box((1.15 * module, tw, thick), (math.cos(a) * radius, math.sin(a) * radius, 0), color, spinner,
            rot=(0, 0, math.degrees(a)), bevel=min(0.03, tw * 0.15))
    cyl(max(0.12, radius * 0.22), thick * 1.5, (0, 0, 0), mat(spec.get("hub_color", "#5b6470"), 0.4, metal=0.6),
        spinner, segs=6)
    hole = mat(spec.get("hole_color", "#c98a1c"), 0.5)
    for k in range(spec.get("spokes", 0 if radius < 0.8 else 4)):                       # darker windows read as spin
        a = math.radians(45 + k * 90)
        box((radius * 0.45, radius * 0.22, thick * 1.02),
            (math.cos(a) * radius * 0.55, math.sin(a) * radius * 0.55, 0), hole, spinner, rot=(0, 0, math.degrees(a)))
    if spin:
        spinner.keyframe_insert("rotation_euler", index=2, frame=1)
        spinner.rotation_euler.z = 2 * math.pi * spin * FRAMES / FPS
        spinner.keyframe_insert("rotation_euler", index=2, frame=FRAMES + 1)
    if spec.get("id"):
        _GEARS[spec["id"]] = {"teeth": teeth, "radius": radius, "centre": centre.copy(), "axis": axis,
                              "spin": spin, "phase": phase, "frame": g.matrix_basis.to_3x3()}
    return g, centre.copy()


def pipe(spec, parent=None):
    """Pipe through points [[x,y,z], ...]. flow: true sends glowing blobs along it (the pipe turns to glass
    so they show; glass: false keeps it solid). visible: false = only the flow (water streams, sparks)."""
    pts = [Vector(p if len(p) == 3 else (*p, 0.4)) for p in spec["points"]]
    r = spec.get("radius", 0.25)
    g = empty("pipe", (0, 0, 0), 0, parent)
    flow = spec.get("flow", False)
    if spec.get("visible", True):
        m = glass_mat(spec.get("color", "#9fb4c7"), spec.get("alpha", 0.32)) if flow and spec.get("glass", True) \
            else mat(spec.get("color", "#8a96a3"), 0.35, metal=0.5)
        rim = mat(spec.get("rim_color", "#5d6875"), 0.35, metal=0.6)
        for a, b in zip(pts, pts[1:]):
            seg = cyl(r, (b - a).length, (a + b) / 2, m, g, segs=12)
            seg.rotation_mode = "QUATERNION"
            seg.rotation_quaternion = _aim_quat(b - a)
        for k, p in enumerate(pts):
            if 0 < k < len(pts) - 1:
                sphere(r, p, m, g)                                                 # elbow
            elif spec.get("flanges", True):
                fl = cyl(r * 1.35, 0.12, p, rim, g, segs=12)
                fl.rotation_mode = "QUATERNION"
                fl.rotation_quaternion = _aim_quat((pts[1] - pts[0]) if k == 0 else (pts[-1] - pts[-2]))
    if flow:
        _flow(pts, r, spec, g)
    return g, pts[len(pts) // 2].copy()


def _flow(pts, r, spec, parent):
    lengths = [(b - a).length for a, b in zip(pts, pts[1:])]
    total = sum(lengths)
    n = max(1, round(total / spec.get("spacing", 0.9)))
    spacing = total / n
    period = max(2, round(spacing / spec.get("speed", 1.5) * FPS))                 # speed in metres per second
    col = spec.get("flow_color", "#3fa9ff")
    m = mat(col, 0.3, col, spec.get("glow", 2.5))
    size = spec.get("blob", r * 0.7)

    def at(s):
        s %= total
        for (a, b), L in zip(zip(pts, pts[1:]), lengths):
            if s <= L:
                return a.lerp(b, s / L if L else 0)
            s -= L
        return pts[-1].copy()

    for i in range(n):          # each blob hops to where the next one started, then loops: looks endless
        blob = sphere(size, at(i * spacing), m, parent)
        for f in range(period + 1):
            blob.location = at(i * spacing + spacing * f / period)
            blob.keyframe_insert("location", frame=1 + f)
        _loop(blob)


def arrow(spec, parent=None):
    """Chunky 3D arrow from -> to ([x,y,z]). anim: pulse (default; nudges along its direction, looped),
    grow (shoots out from the tail at `appear` seconds or the shot start) or none."""
    a, b = Vector(spec["from"]), Vector(spec["to"])
    d = b - a
    L = d.length
    w = spec.get("width", 0.35)
    head = min(L * 0.45, w * 2.2)
    g = empty("arrow", a, 0, parent)
    g.rotation_mode = "QUATERNION"
    g.rotation_quaternion = _aim_quat(d)
    inner = empty("arrow_in", (0, 0, 0), 0, g)
    col = spec.get("color", "#ff5a36")
    m = mat(col, 0.5, col, spec.get("glow", 0.4))
    box((w, w, L - head), (0, 0, (L - head) / 2), m, inner, bevel=w * 0.12)
    cyl(w * 1.25, head, (0, 0, L - head / 2), m, inner, segs=4, radius2=0.0, rot=(0, 0, 45))
    anim = spec.get("anim", "pulse")
    if anim == "pulse":
        per = int(spec.get("period", 1.0) * FPS)
        for f, z in ((1, 0.0), (per // 2 + 1, spec.get("nudge", 0.12) * L), (per + 1, 0.0)):
            inner.location.z = z
            inner.keyframe_insert("location", index=2, frame=f)
        _loop(inner, "location")
    elif anim == "grow" and not STILL:
        f0 = max(1, int(spec.get("appear", 0) * FPS))
        for f, k in ((1, 1e-3), (f0, 1e-3), (f0 + 9, 1.0)):
            inner.scale = (1, 1, k)
            inner.keyframe_insert("scale", frame=f)
    return g, (a + b) / 2


def _font():
    global _FONT
    if _FONT is None:
        import os
        for f in FONT_FILES:
            if os.path.exists(f):
                _FONT = bpy.data.fonts.load(f)
                break
    return _FONT


def label(spec, parent=None):
    """Text sign that turns to face the camera (face_camera: false = fixed, facing -Y).
    text (\\n for new lines), size (letter height in m), color, bg (plate colour, null = no plate),
    pointer: true adds a small tail under the plate."""
    p = _pos3(spec, 2.0)
    g = empty("label", p, spec.get("turn", 0), parent)
    size = spec.get("size", 0.6)
    cu = bpy.data.curves.new("lbl", "FONT")
    cu.body = spec.get("text", "LABEL").replace("\\n", "\n")
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.size = size
    cu.extrude = size * 0.06
    cu.space_line = 0.95
    if _font():
        cu.font = _font()
    tcol = spec.get("color", "#ffffff")
    cu.materials.append(mat(tcol, 0.5, tcol, spec.get("glow", 0.5)))
    txt = _link(bpy.data.objects.new("lbl", cu))
    txt.parent = g
    txt.rotation_euler = (math.radians(90), 0, 0)                                  # stand up, face -Y
    txt.location = (0, -0.06, 0)
    bpy.context.view_layer.update()
    bg = spec.get("bg", "#1d2b3a")
    if bg:
        pad = size * 0.45
        w, h = txt.dimensions.x + pad * 2, txt.dimensions.y + pad * 1.4
        plate = mat(bg, 0.6)
        box((w, 0.1, h), (0, 0.02, 0), plate, g, bevel=min(w, h) * 0.12)
        if spec.get("pointer"):
            box((size * 0.5, 0.08, size * 0.5), (0, 0.02, -h / 2), plate, g, rot=(0, 45, 0))
    if spec.get("face_camera", True):
        _BILLBOARDS.append(g)
    return g, p.copy()


def face_camera(cam):
    """Call once the camera exists: labels turn (around Z only, so they stay upright) to face it."""
    for g in _BILLBOARDS:
        con = g.constraints.new("LOCKED_TRACK")
        con.target = cam
        con.track_axis = "TRACK_NEGATIVE_Y"
        con.lock_axis = "LOCK_Z"


def cutaway(spec, parent=None):
    """Hollow box with walls removed so you see inside. size [w, d, h]; pos = centre of its floor.
    open: walls to leave off (front back left right top bottom), default ["front"]. inner = inside colour,
    cut = colour of the stripe around each open side (classic cutaway look; null for none)."""
    p = _pos3(spec, 0.0)
    w, d, h = spec.get("size", [3, 3, 3])
    t = spec.get("wall", 0.15)
    g = empty("cutaway", p, spec.get("turn", 0), parent)
    outer = mat(spec.get("color", "#d8dde3"))
    inner = mat(spec.get("inner", "#8fa3b8"))
    is_open = set(spec.get("open", ["front"]))
    e = 0.01
    iw, idp, ih = w - 2 * t - 2 * e, d - 2 * t - 2 * e, h - 2 * t - 2 * e
    # Walls stack instead of overlapping (overlapping walls share outer faces at every edge: they flicker):
    # bottom/top slabs are full size, side walls stand between them, front/back stand between the sides.
    z0 = 0 if "bottom" in is_open else t
    z1 = h if "top" in is_open else h - t
    zc, zh = (z0 + z1) / 2, z1 - z0
    walls = {   # name: (outer size, outer centre, inner skin size, inner skin centre)
        "front": ((w - 2 * t, t, zh), (0, -d / 2 + t / 2, zc), (iw, e, ih), (0, -d / 2 + t + e / 2, h / 2)),
        "back": ((w - 2 * t, t, zh), (0, d / 2 - t / 2, zc), (iw, e, ih), (0, d / 2 - t - e / 2, h / 2)),
        "left": ((t, d, zh), (-w / 2 + t / 2, 0, zc), (e, idp, ih), (-w / 2 + t + e / 2, 0, h / 2)),
        "right": ((t, d, zh), (w / 2 - t / 2, 0, zc), (e, idp, ih), (w / 2 - t - e / 2, 0, h / 2)),
        "bottom": ((w, d, t), (0, 0, t / 2), (iw, idp, e), (0, 0, t + e / 2)),
        "top": ((w, d, t), (0, 0, h - t / 2), (iw, idp, e), (0, 0, h - t - e / 2)),
    }
    for name, (sz, loc, isz, iloc) in walls.items():
        if name not in is_open:
            box(sz, loc, outer, g)
            box(isz, iloc, inner, g)
    cut = spec.get("cut", "#ff6a3d")
    if cut:
        cm = mat(cut, 0.5, cut, 0.3)
        s = t * 1.15
        w, d, h = w + 0.04, d + 0.04, h + 0.04          # bars: proud of every wall face (they used to z-fight)
        for name in is_open:
            if name in ("front", "back"):
                y = -d / 2 + s / 2 if name == "front" else d / 2 - s / 2
                bars = (((0, y, s / 2), (w, s, s)), ((0, y, h - s / 2), (w, s, s)),
                        ((-w / 2 + s / 2, y, h / 2), (s, s, h)), ((w / 2 - s / 2, y, h / 2), (s, s, h)))
            elif name == "top":
                bars = (((0, -d / 2 + s / 2, h - s / 2), (w, s, s)), ((0, d / 2 - s / 2, h - s / 2), (w, s, s)),
                        ((-w / 2 + s / 2, 0, h - s / 2), (s, d, s)), ((w / 2 - s / 2, 0, h - s / 2), (s, d, s)))
            else:
                bars = ()
            for loc, sz in bars:
                box(sz, loc, cm, g)
    return g, p + Vector((0, 0, h / 2))


def shape(spec, parent=None):
    """Plain primitive. kind box (size [x,y,z]) | cyl | cone (radius, height) | sphere (radius);
    pos = bottom centre (sphere: centre). color, glow, alpha (see-through), metal, rot [deg x,y,z]."""
    p = _pos3(spec, 0.0)
    kind = spec.get("kind", "box")
    color = spec.get("color", "#b0b8c2")
    if spec.get("tex") and TEXMAT:                       # real style: texture set name (sm/blender/real.py)
        m = TEXMAT(spec["tex"], spec.get("color"))
    elif "alpha" in spec:
        m = glass_mat(color, spec["alpha"])
    else:
        m = mat(color, spec.get("rough", 0.7), color if spec.get("glow") else None, spec.get("glow", 0.0),
                spec.get("metal", 0.0))
    rot = tuple(spec.get("rot", (0, 0, 0)))
    if kind == "box":
        sz = spec.get("size", [1, 1, 1])
        ob = box(sz, p + Vector((0, 0, sz[2] / 2)), m, parent, rot, bevel=spec.get("bevel", 0.03))
    elif kind in ("cyl", "cone"):
        rr, hh = spec.get("radius", 0.5), spec.get("height", 1.0)
        ob = cyl(rr, hh, p + Vector((0, 0, hh / 2)), m, parent, rot, segs=spec.get("segs", 16),
                 radius2=0.0 if kind == "cone" else spec.get("radius2"))
    else:
        ob = sphere(spec.get("radius", 0.5), p, m, parent)
    return ob, ob.location.copy()


def house_prop(spec, parent=None):
    """One blocky house (same builder as the street). Front faces -Y; turn rotates it."""
    x, y = spec["pos"][:2]
    rng = random.Random(spec.get("seed", int(x * 7 + y * 13)))
    h = spec.get("height", 7.6)
    g = house(x, y, spec.get("turn", 0), spec.get("width", 5.0), h, rng, spec.get("night", False), {})
    return g, Vector((x, y, h / 2))


# ---------------------------------------------------------------- custom models
ASSETS = None        # set by build_scene: Path to assets/models
CATALOG: dict = {}   # name -> {file, height, kind, turn_fix, anims, ...} from assets/models/catalog.json
_IMPORTERS = {".glb": "gltf", ".gltf": "gltf", ".fbx": "fbx", ".obj": "obj", ".ply": "ply", ".stl": "stl"}


def _import_file(path: str):
    """Import a model file; returns the newly created objects."""
    import os
    before = set(bpy.data.objects)
    ext = os.path.splitext(path)[1].lower()
    kind = _IMPORTERS.get(ext)
    if kind == "gltf":
        bpy.ops.import_scene.gltf(filepath=path)
    elif kind == "fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    elif kind == "obj":
        bpy.ops.wm.obj_import(filepath=path, forward_axis="NEGATIVE_Y", up_axis="Z")
    elif kind == "ply":
        bpy.ops.wm.ply_import(filepath=path)
    elif kind == "stl":
        bpy.ops.wm.stl_import(filepath=path)
    elif ext == ".blend":                              # auto-rigged models (sm/blender/autorig.py)
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.objects = list(src.objects)
        for o in dst.objects:
            if o is not None:
                _link(o)
    else:
        raise ValueError(f"unsupported model file type '{ext}' ({path})")
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:                                      # importers link into the active collection; make sure
        if not o.users_collection:
            _link(o)
    return new


def _world_bbox(objs):
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in objs if o.type == "MESH" for c in o.bound_box]
    if not pts:
        return Vector((0, 0, 0)), Vector((1, 1, 1))
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def model(spec, parent=None):
    """Custom model from assets/models (see catalog.json). spec: model (catalog name), pos [x,y(,z)], turn,
    height (m; default from catalog), anim (clip name, looped), tint (colour multiplied into its materials),
    rot [x, y, z] degrees about the model's centre (e.g. [180, 0, 0] floats a dead fish belly-up)."""
    name = spec.get("model")
    entry = CATALOG.get(name)
    if not entry:
        raise KeyError(f"model '{name}' not in assets/models/catalog.json (have {sorted(CATALOG)})")
    path = str(ASSETS / entry["file"])
    p = _pos3(spec, 0.0)
    g = empty(f"model_{name}", p, spec.get("turn", 0) + entry.get("turn_fix", 0), parent)
    height = spec.get("height", entry.get("height", 1.8))
    pivot = g
    if spec.get("rot"):                            # spin about the middle so it stays where `pos` puts it
        pivot = empty("pivot", (0, 0, height / 2), 0, g)
        pivot.rotation_euler = tuple(math.radians(v) for v in spec["rot"])
    norm = empty("norm", (0, 0, 0 if pivot is g else -height / 2), 0, pivot)
    acts_before = set(bpy.data.actions)
    objs = _import_file(path)
    acts = [a for a in bpy.data.actions if a not in acts_before]
    # Measure where the importer put it (unparented, at the world origin), then hang it under `norm`:
    # scale so it is `height` tall, centre it on X/Y and stand it on the ground.
    lo, hi = _world_bbox(objs)
    k = height / max(hi.z - lo.z, 1e-6)
    centre = (lo + hi) / 2
    for o in objs:
        if o.parent is None:
            o.parent = norm                       # parent inverse stays identity: local == old world transform
    norm.scale = (k, k, k)
    norm.location = (-centre.x * k, -centre.y * k, norm.location.z - lo.z * k)
    if spec.get("tint"):
        rgb = hex_rgb(spec["tint"])
        for o in objs:
            for slot in getattr(o, "material_slots", []):
                if slot.material and slot.material.use_nodes:
                    b = slot.material.node_tree.nodes.get("Principled BSDF")
                    if b and not b.inputs["Base Color"].is_linked:
                        c = b.inputs["Base Color"].default_value
                        b.inputs["Base Color"].default_value = (c[0] * rgb[0], c[1] * rgb[1], c[2] * rgb[2], 1)
    print(f"[sm] model {name}: {len(objs)} objects, size {(hi - lo).x * k:.2f}x{(hi - lo).y * k:.2f}x{height:.2f}m, "
          f"clips={sorted(a.name for a in acts)}", flush=True)
    _play_clip(objs, acts, spec.get("anim"))
    return g, Vector((p.x, p.y, p.z + height * 0.8))


# Rigged models have elbows and knees. Per pose: upper-arm overrides (x, y like POSES) and the direction the
# forearm / shin points in the character's own axes (faces -Y, kit "R" side = +X, up = +Z).
RIG_POSE_ARMS = {
    "think": {"armR": (-55, -25)},                 # upper arm forward-down, forearm up to the chin
    "wave": {"armR": (-10, -100)},                 # upper arm out to the side, forearm up (not straight overhead)
}
RIG_BENDS = {
    "wave": {"armR": (0.2, -0.12, 1)},
    "sit": {"legL": (0, -0.08, -1), "legR": (0, -0.08, -1),     # shins hang down
            "armL": (0.15, -1, -0.3), "armR": (-0.15, -1, -0.3)},  # forearms on the lap
    "think": {"armR": (-0.55, -0.15, 1)},
}


class BoneLimb:
    """Stands in for a kit limb empty on an auto-rigged model: `rotation_euler` means the same as on
    kit.character's limbs (relative to hanging straight down, in the character's own axes), and
    keyframe_insert keys the matching pose bone. Works whatever the bone's rest direction or roll is."""

    def __init__(self, rig, name):
        self.pb = rig.pose.bones[name]
        self.pb.rotation_mode = "QUATERNION"
        bone = rig.data.bones[name]
        self.rest = bone.matrix_local.to_3x3()
        rest_dir = (bone.tail_local - bone.head_local).normalized()
        self.to_down = rest_dir.rotation_difference(Vector((0, 0, -1))).to_matrix()
        self.rotation_euler = mathutils.Euler((0, 0, 0), "XYZ")

    def apply(self):
        world = self.rotation_euler.to_matrix() @ self.to_down
        q = (self.rest.inverted() @ world @ self.rest).to_quaternion()
        q.make_compatible(self.pb.rotation_quaternion)   # q and -q are the same pose; keep the near one so
        self.pb.rotation_quaternion = q                   # keyframes never swing the long way round

    def keyframe_insert(self, data_path="rotation_euler", frame=1):
        self.apply()
        self.pb.keyframe_insert("rotation_quaternion", frame=frame)

    def child(self):
        """The forearm / shin pose bone (longest child), or None."""
        kids = self.pb.bone.children
        return self.pb.id_data.pose.bones[max(kids, key=lambda c: c.length).name] if kids else None

    def aim_child(self, d, frame=None):
        """Bend the elbow/knee so the forearm/shin points along `d` (character axes: faces -Y, kit R = +X,
        up = +Z), given the upper bone's current rotation_euler. Keys it when `frame` is given."""
        pb = self.child()
        if pb is None:
            return
        parent_rot = self.rotation_euler.to_matrix() @ self.to_down      # posed upper bone (armature space)
        m0 = parent_rot @ pb.bone.matrix_local.to_3x3()                  # child with no pose of its own
        rot = (m0 @ Vector((0, 1, 0))).rotation_difference(Vector(d).normalized()).to_matrix()
        pb.rotation_mode = "QUATERNION"
        q = (m0.inverted() @ rot @ m0).to_quaternion()
        q.make_compatible(pb.rotation_quaternion)
        pb.rotation_quaternion = q
        if frame is not None:
            pb.keyframe_insert("rotation_quaternion", frame=frame)

    def wave(self, frames, side=1):
        """Natural wave for a real arm: upper arm out to the side, forearm up, the forearm swings ±~18 deg.
        side=+1 for kit armR (+X), -1 for armL."""
        self.rotation_euler = mathutils.Euler((math.radians(-10), math.radians(-100 * side), 0))
        for f in range(1, frames + 1, 6):
            out = (f // 6) % 2 == 0
            self.keyframe_insert(frame=f)
            self.aim_child((side * (0.6 if out else -0.12), -0.25, 1), frame=f)


def rig_limbs(root, pose_name="stand"):
    """Limbs dict for an auto-rigged model under `root` (None if it has no auto-rig), posed like kit.POSES."""
    rigs = [o for o in root.children_recursive if o.type == "ARMATURE"]
    if not rigs:
        return None
    import json as _json                           # MIA/UniRig/Mixamo rigs store their limb bone names
    names = _json.loads(rigs[0].get("sm_limbs", "{}")) or {n: n for n in ("armL", "armR", "legL", "legR")}
    if not all(names.get(n) in rigs[0].pose.bones for n in ("armL", "armR", "legL", "legR")):
        return None
    limbs = {n: BoneLimb(rigs[0], names[n]) for n in ("armL", "armR", "legL", "legR")}
    for n in ("armL", "armR"):                     # AI rigs keep the model's bent elbows/wrists: straighten the
        bone = rigs[0].data.bones[names[n]]        # forearm + hand onto the upper arm so poses move a whole arm
        for _ in range(2):
            if not bone.children:
                break
            child = max(bone.children, key=lambda c: c.length)
            p_dir = (bone.tail_local - bone.head_local).normalized()
            c_dir = (child.tail_local - child.head_local).normalized()
            rest = child.matrix_local.to_3x3()
            pb = rigs[0].pose.bones[child.name]
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = (rest.inverted() @ c_dir.rotation_difference(p_dir).to_matrix()
                                      @ rest).to_quaternion()
            bone = child
    pose = POSES.get(pose_name, POSES["stand"])
    limbs["armL"].rotation_euler = mathutils.Euler((math.radians(pose[0]), math.radians(pose[1]), 0))
    limbs["armR"].rotation_euler = mathutils.Euler((math.radians(pose[2]), math.radians(pose[3]), 0))
    limbs["legL"].rotation_euler = mathutils.Euler((math.radians(pose[4]), 0, 0))
    limbs["legR"].rotation_euler = mathutils.Euler((math.radians(pose[5]), 0, 0))
    for n, (ax, ay) in RIG_POSE_ARMS.get(pose_name, {}).items():
        limbs[n].rotation_euler = mathutils.Euler((math.radians(ax), math.radians(ay), 0))
    for limb in limbs.values():
        limb.apply()
    rig = rigs[0]
    for n, d in RIG_BENDS.get(pose_name, {}).items():   # real knees/elbows (kit limbs are one piece)
        limbs[n].aim_child(d)
    if pose_name == "sit":
        if "legL" in RIG_BENDS.get("sit", {}):      # hip joints just above the kit chair seat (top at 0.51 m)
            rig.location.z += 0.58 - rig.data.bones[names["legL"]].head_local.z
        else:                                      # like kit.character: hips drop from 0.9 to 0.55 of standing
            rig.location.z -= rig.get("hips_z", 0.9) * (1 - 0.55 / 0.9)
    return limbs


def _play_clip(objs, acts, clip):
    """Give every animated imported object the action named `clip` (glTF names actions after its clips,
    sometimes with an object suffix) and loop it. No clip: stop imported animation so it doesn't drift.
    Only this import's actions (`acts`) are considered, so two models can both have a 'walk'."""
    animated = [o for o in objs if o.animation_data]
    if not animated:
        return
    for o in animated:
        if not clip:
            o.animation_data.action = None
            continue
        match = None
        for act in acts:
            if act.name == clip or act.name.startswith(clip + "_") or act.name.startswith(clip + "."):
                match = act
                break
        if match is None:
            print(f"[sm] model clip '{clip}' not found; have {[a.name for a in acts]}", flush=True)
            return
        o.animation_data.action = match
        if hasattr(o.animation_data, "action_slot") and o.animation_data.action_slot is None and match.slots:
            o.animation_data.action_slot = match.slots[0]
        _loop(o)


def light_prop(spec, parent=None):
    """Bare point light: pos [x,y,z], power (W), color, radius."""
    p = _pos3(spec, 3.0)
    ob = point_light(p, spec.get("power", 500), spec.get("color", "#ffffff"), spec.get("radius", 0.5), parent)
    return ob, p.copy()


PROPS = {"lamp": lamp, "door": door, "ladder": ladder, "tree": tree, "table": table,
         "chair": chair, "bed": bed, "window": window,
         "gear": gear, "pipe": pipe, "arrow": arrow, "label": label, "cutaway": cutaway, "shape": shape,
         "house": house_prop, "light": light_prop, "model": model}


# ---------------------------------------------------------------- sets
FACADES = ["#f3e2c3", "#f6d7b0", "#efe6d2", "#f2c9a0", "#e9d8b4", "#f7e9c9"]
SHUTTERS = ["#2e6b3f", "#2e6b3f", "#8e2b2b", "#3c5a7a"]


def house(x, y, rot, width, height, rng, night, targets, name="house", hero=False):
    g = empty(name, (x, y, 0), rot)
    color = rng.choice(FACADES)
    box((width, 6, height), (0, 3, height / 2), mat(color), g)
    trim = mat("#5a3420", 0.7)
    box((width + 0.3, 0.45, 0.35), (0, -0.05, height), trim, g)
    if rng.random() < 0.55:
        prism(width + 0.2, 0.5, min(2.2, width * 0.4), (0, 0.2, height + 0.17), mat(color), g)
        box((width * 0.6, 0.55, 0.2), (0, -0.05, height + 0.17), trim, g)
    box((width, 0.25, 0.6), (0, -0.05, 0.3), mat("#a89f8f"), g)                  # stone base
    shutter = mat(rng.choice(SHUTTERS), 0.7)
    white = mat("#ffffff", 0.6)
    lit_glass = mat("#ffe0a8", 0.2, "#ff9f43", 3.5)
    dark_glass = mat("#24304a", 0.1)
    floors = max(2, int((height - 0.8) / 2.7))
    cols = max(2, int(width / 1.7))
    for f in range(floors):
        z = 1.6 + f * 2.7
        for c in range(cols):
            wx = -width / 2 + (c + 0.5) * width / cols
            if f == 0 and c == cols // 2:                                        # front door
                box((1.2, 0.14, 2.3), (wx, -0.05, 1.15), white, g)
                box((1.0, 0.14, 2.15), (wx, -0.09, 1.08), mat("#4a2a17", 0.6), g)
                if hero:
                    targets["hero_door"] = Vector((x + wx, y - 0.2, 1.3))
                continue
            box((0.95, 0.1, 1.35), (wx, -0.03, z), white, g)
            lit = night and rng.random() < 0.45
            box((0.75, 0.1, 1.15), (wx, -0.06, z), lit_glass if lit else dark_glass, g)
            box((0.75, 0.04, 0.05), (wx, -0.12, z), white, g)
            if rng.random() < 0.75:
                for sx in (-0.65, 0.65):
                    box((0.32, 0.08, 1.25), (wx + sx, -0.08, z), shutter, g)
            if hero and f == 1 and "hero_window" not in targets:
                targets["hero_window"] = Vector((x + wx, y - 0.2, z))
    return g


def street(spec, story, targets):
    rng = random.Random(story.get("seed", 1))
    night = spec.get("night", True)
    length = spec.get("length", 70)
    ground = mat("#5e5048", 0.95)
    box((length + 40, 60, 0.2), (0, 0, -0.1), ground)
    for k in range(-int(length / 2), int(length / 2), 2):                        # cobble rows
        box((1.9, 7.6, 0.02), (k + 1, 0, 0.005), mat(rng.choice(["#665850", "#5a4d45", "#6d5f55"]), 0.95))
    walk = mat("#9d958a", 0.9)
    for side in (1, -1):
        box((length + 40, 1.6, 0.15), (0, side * 4.6, 0.075), walk)
        # Build outward from a house centred on x=0 (the "hero house" when side == +1).
        w0 = rng.uniform(4.6, 5.6)
        rot = 0 if side == 1 else 180
        house(0, side * 5.4, rot, w0, rng.choice([8.4, 9.4]), rng, night, targets,
              hero=bool(spec.get("hero_house")) and side == 1)
        for direction in (1, -1):
            edge = w0 / 2 + 0.05
            while edge < length / 2:
                w = rng.uniform(4.2, 6.0)
                house(direction * (edge + w / 2), side * 5.4, rot, w, rng.choice([7.6, 8.4, 9.4, 10.6]),
                      rng, night, targets)
                edge += w + 0.05
    if spec.get("lamps", True):
        for lx in range(-int(length / 2) + 4, int(length / 2), 11):
            for side in (1, -1):
                lamp({"pos": [lx + (0 if side == 1 else 5.5), side * 4.1], "power": 1200})
    sky(night, spec.get("sky"))


def room(spec, story, targets):
    w, d, h = spec.get("width", 8), spec.get("depth", 7), spec.get("height", 3.4)
    wall = mat(spec.get("wall", "#c9b79c"))
    box((w, d, 0.1), (0, d / 2 - 1, -0.05), mat(spec.get("floor", "#6b4a2f"), 0.6))
    for k in range(int(w / 0.5)):
        box((0.02, d, 0.005), (-w / 2 + k * 0.5, d / 2 - 1, 0.001), mat("#5a3d26"))
    box((w, 0.2, h), (0, d - 1, h / 2), wall)
    box((0.2, d, h), (-w / 2, d / 2 - 1, h / 2), wall)
    box((0.2, d, h), (w / 2, d / 2 - 1, h / 2), wall)
    box((w, d, 0.1), (0, d / 2 - 1, h + 0.05), mat("#e8e0d0"))
    box((w, 0.05, 0.15), (0, d - 1.13, 0.075), mat("#4a3020"))                   # skirting
    night = spec.get("night", True)
    if spec.get("ceiling_light", True):
        point_light((0, d / 2 - 1, h - 0.4), spec.get("light_power", 250), "#ffcf8a", 0.4)
        sphere(0.15, (0, d / 2 - 1, h - 0.15), mat("#fff3d6", 0.2, "#ffd28a", 8.0))
    sky(night, spec.get("sky"))


def void(spec, story, targets):
    """Clean studio backdrop for explainers. floor colour, color (flat backdrop) or sky {top, horizon} for a
    gradient; size = floor extent."""
    size = spec.get("size", 300)
    import terrain                                  # lazy: terrain imports kit
    fm = terrain.varied_mat(spec.get("floor", "#e9eef3"), 0.12, 0.14, 0.9) if spec.get("ground", "varied") == "varied"         else mat(spec.get("floor", "#e9eef3"), 0.9)
    box((size, size, 0.2), (0, size / 2 - 40, -0.1), fm)
    if spec.get("sky"):
        sky(spec.get("night", False), spec["sky"] if isinstance(spec["sky"], dict) else None)
        return
    world = bpy.data.worlds.new("w")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (*hex_rgb(spec.get("color", "#dfe7ef")), 1)
    bg.inputs[1].default_value = _look("sky")
    sun((-45, 0, 30), 3.0 * _look("sun"), "#ffffff")


SETS = {"street": street, "room": room, "void": void}


def sun(rot_deg, strength, color):
    ld = bpy.data.lights.new("sun", "SUN")
    ld.energy = strength
    ld.color = hex_rgb(color)
    ld.angle = math.radians(8)
    ob = _link(bpy.data.objects.new("sun", ld))
    ob.rotation_euler = tuple(math.radians(r) for r in rot_deg)


def sky(night, override=None):
    world = bpy.data.worlds.new("w")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes["Background"]
    top, horizon = ("#151338", "#5a3470") if night else ("#5d8fd6", "#f0d9b5")
    if override:
        top, horizon = override.get("top", top), override.get("horizon", horizon)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (*hex_rgb(horizon), 1)
    ramp.color_ramp.elements[1].position = 0.45
    ramp.color_ramp.elements[1].color = (*hex_rgb(top), 1)
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = 1.6 if night else _look("sky")
    if night:
        sun((55, 0, -35), 0.9, "#9aa8ff")                                        # moonlight fill
    else:
        sun((50, 0, 35), 3.5 * _look("sun"), "#fff1d8")


# ---------------------------------------------------------------- camera
def camera(cam_spec: dict, targets: dict, frames: int):
    tgt = cam_spec.get("target", [0, 0, 1.6])
    if isinstance(tgt, str):
        if tgt not in targets:
            raise KeyError(f"camera target '{tgt}' not found; have {sorted(targets)}")
        t = targets[tgt].copy()
    else:
        t = Vector(tgt)
    t.z += cam_spec.get("look_up", 0.0)
    d = cam_spec.get("distance", 6.0)
    a = math.radians(cam_spec.get("angle", 0.0))
    h = cam_spec.get("height", t.z)
    move = cam_spec.get("move", "push_in")
    amt = cam_spec.get("amount")

    def pos(dist, ang, height, tt):
        return Vector((tt.x + math.sin(ang) * dist, tt.y - math.cos(ang) * dist, height))

    t0, t1 = t.copy(), t.copy()
    if move in ("push_in", "pull_out", "static"):
        k = {"push_in": (1.3, 0.9), "pull_out": (0.9, 1.3), "static": (1.0, 0.97)}[move]
        if amt:
            k = (1 + amt, 1 - amt) if move == "push_in" else (1 - amt, 1 + amt)
        p0, p1 = pos(d * k[0], a, h, t), pos(d * k[1], a, h, t)
    elif move in ("pan_left", "pan_right"):
        side = Vector((math.cos(a), math.sin(a), 0)) * ((amt or 2.0) / 2) * (1 if move == "pan_right" else -1)
        t0, t1 = t - side, t + side
        p0, p1 = pos(d, a, h, t0), pos(d, a, h, t1)
    elif move in ("tilt_up", "tilt_down"):
        dz = (amt or 3.0)
        t0.z, t1.z = (t.z - dz, t.z) if move == "tilt_up" else (t.z, t.z - dz)
        p0 = p1 = pos(d, a, h, t)
    elif move == "orbit":
        sw = math.radians(amt or 20) / 2
        p0, p1 = pos(d, a - sw, h, t), pos(d, a + sw, h, t)
    elif move in ("rise", "drop"):
        dz = (amt or 1.5) / 2
        p0, p1 = pos(d, a, h - dz, t), pos(d, a, h + dz, t)
        if move == "drop":
            p0, p1 = p1, p0
    else:
        raise ValueError(f"unknown camera move '{move}'")

    aim = empty("aim", t0)
    cd = bpy.data.cameras.new("cam")
    cd.lens = cam_spec.get("lens", 30)
    cd.clip_end = 400
    cam = _link(bpy.data.objects.new("cam", cd))
    bpy.context.scene.camera = cam
    con = cam.constraints.new("TRACK_TO")
    con.target = aim
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"
    for frame, p, tt in ((1, p0, t0), (frames, p1, t1)):
        cam.location = p
        cam.keyframe_insert("location", frame=frame)
        aim.location = tt
        aim.keyframe_insert("location", frame=frame)
    return cam


# ---------------------------------------------------------------- render setup
LOOK: dict = {}      # story["look"], set by build_scene before the set is built (see LOOK_DEFAULTS)
# Bold toy colours: AgX Punchy + a full-strength sky fill flattened everything into a grey haze (2026-11-22).
LOOK_DEFAULTS = {"transform": "AgX", "look": "AgX - High Contrast", "exposure": 0.0, "sky": 0.45, "sun": 1.5,
                 "saturation": 1.18, "contrast": 0.0}


def _look(key):
    return LOOK.get(key, LOOK_DEFAULTS[key])


def setup_render(quality: str, frames: int, fps: int, look: dict | None = None):
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            sc.render.engine = eng
            break
        except TypeError:
            continue
    preview = quality == "preview"
    sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
    sc.render.resolution_percentage = 50 if preview else 100
    sc.render.fps = fps
    sc.frame_start, sc.frame_end = 1, frames
    ee = sc.eevee
    ee.taa_render_samples = 12 if preview else 48
    for attr, val in (("use_raytracing", False), ("use_shadows", True), ("use_gtao", True)):
        if hasattr(ee, attr):
            try:
                setattr(ee, attr, val)
            except Exception:
                pass
    vs = sc.view_settings
    try:
        vs.view_transform = _look("transform")
        vs.look = _look("look")
    except TypeError:
        pass
    vs.exposure = _look("exposure")
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 92
    _bloom(sc)


def _bloom(sc):
    """Soft glow on lamps/windows. Compositor API differs across Blender versions; skip if unsupported."""
    try:
        if hasattr(sc, "compositing_node_group"):                                # Blender 5.x
            tree = bpy.data.node_groups.new("comp", "CompositorNodeTree")
            sc.compositing_node_group = tree
            tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
            rl = tree.nodes.new("CompositorNodeRLayers")
            gl = tree.nodes.new("CompositorNodeGlare")
            out = tree.nodes.new("NodeGroupOutput")
            for name, val in (("Type", "Bloom"), ("Quality", "Medium"), ("Strength", 0.6), ("Size", 0.6),
                              ("Threshold", 1.0)):
                if name in gl.inputs:
                    try:
                        gl.inputs[name].default_value = val
                    except Exception:
                        pass
            tree.links.new(rl.outputs["Image"], gl.inputs["Image"])
            img = gl.outputs["Image"]
            if _look("saturation") != 1.0 or _look("contrast"):
                hs = tree.nodes.new("CompositorNodeHueSat")
                bc = tree.nodes.new("CompositorNodeBrightContrast")
                for node, name, val in ((hs, "Saturation", _look("saturation")), (bc, "Contrast", _look("contrast"))):
                    if name in node.inputs:
                        node.inputs[name].default_value = val
                    else:
                        setattr(node, name.lower(), val)
                tree.links.new(img, hs.inputs["Image"])
                tree.links.new(hs.outputs["Image"], bc.inputs["Image"])
                img = bc.outputs["Image"]
            tree.links.new(img, out.inputs[0])
        else:
            sc.use_nodes = True
            tree = sc.node_tree
            gl = tree.nodes.new("CompositorNodeGlare")
            gl.glare_type = "FOG_GLOW"
            gl.mix = -0.6
            tree.links.new(tree.nodes["Render Layers"].outputs["Image"], gl.inputs["Image"])
            tree.links.new(gl.outputs["Image"], tree.nodes["Composite"].inputs["Image"])
    except Exception as e:                                                       # bloom is cosmetic
        print(f"[sm] bloom skipped: {e}", flush=True)
