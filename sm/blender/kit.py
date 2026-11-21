"""Primitive-shape scene kit. Runs INSIDE Blender (bpy). Everything is built from boxes, cylinders and
spheres so scenes are generated from a shot description with no external assets.

Coordinates: metres, Z up. Default "front" of characters/facades faces -Y (toward a camera at -Y)."""
import math
import random

import bmesh
import bpy
from mathutils import Vector

_MATS: dict = {}


# ---------------------------------------------------------------- basics
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _MATS.clear()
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
    "wave": (0, 0, 0, 160, 0, 0),
    "point": (0, 0, -85, 0, 0, 0),
    "scared": (-120, 20, -120, -20, 0, 0),
    "arms_out": (0, -80, 0, 80, 0, 0),
    "walk": (25, 0, -25, 0, -25, 25),
    "sit": (-40, 0, -40, 0, -90, -90),
    "think": (0, 0, -140, -30, 0, 0),
}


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
    elif anim == "wave":
        for f in range(1, frames + 1, 6):
            limbs["armR"].rotation_euler.y = math.radians(150 if (f // 6) % 2 == 0 else 120)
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


PROPS = {"lamp": lamp, "door": door, "ladder": ladder, "tree": tree, "table": table,
         "chair": chair, "bed": bed, "window": window}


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
    """Clean studio backdrop for explainers."""
    box((80, 80, 0.2), (0, 20, -0.1), mat(spec.get("floor", "#e9eef3"), 0.9))
    world = bpy.data.worlds.new("w")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (*hex_rgb(spec.get("color", "#dfe7ef")), 1)
    bg.inputs[1].default_value = 1.0
    sun((-45, 0, 30), 3.0, "#ffffff")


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
    bg.inputs[1].default_value = 1.6 if night else 1.0
    if night:
        sun((55, 0, -35), 0.9, "#9aa8ff")                                        # moonlight fill
    else:
        sun((50, 0, 35), 3.5, "#fff1d8")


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
        vs.view_transform = "AgX"
        vs.look = "AgX - Punchy"
    except TypeError:
        pass
    vs.exposure = (look or {}).get("exposure", 0.0)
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
            tree.links.new(gl.outputs["Image"], out.inputs[0])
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
