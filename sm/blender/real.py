"""Realistic explainer look (story "style": "real", see docs/real-look.md). Runs inside Blender with kit.

- pbr(short): CC0 texture sets from assets/textures (sm/textures.py), box-projected in object space, so any primitive
  gets real plaster/brick/grass without UVs; big soft colour patches break up tiling.
- world(sky): HDRI sky (assets/hdri). Eevee pulls the sun out of the HDRI for shadows; aim_sun() rotates the sky so
  the sun sits behind-left of the camera (lit fronts, shadows falling away), whatever the shot's angle.
- setup_render(): raytraced AO/GI/reflections, soft shadows, motion blur, mild depth of field, AgX contrast.
- land / room sets: textured ground + grass tufts + tree ring, or a table in a softly lit room.
- moves: per-prop animation verbs (drop with landing bump + dust, pop, slide, grow, fall, sink, bob, spin, glow).
"""
import json
import math
import random
from pathlib import Path

import bmesh
import bpy
from mathutils import Quaternion, Vector

import kit

ROOT = Path(__file__).resolve().parents[2]
TEX = ROOT / "assets" / "textures"
HDRI = ROOT / "assets" / "hdri"
_INDEX = None
_SKY = {}            # current shot's world: {"mapping": node, "sun_az": azimuth of the sun in the HDR (rad)}


def _index():
    global _INDEX
    if _INDEX is None:
        p = TEX / "index.json"
        _INDEX = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"textures": {}, "skies": {}}
    return _INDEX


def _sock(node, name, kind=None, out=False):
    """Enabled socket by name (ShaderNodeMix has hidden float/vector twins of its colour sockets)."""
    for s in (node.outputs if out else node.inputs):
        if s.name == name and s.enabled and (kind is None or s.type == kind):
            return s
    raise KeyError(f"{node.bl_idname}: no socket {name}")


def _mix(nt, a, b, fac=1.0, blend="MULTIPLY"):
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type, m.blend_type = "RGBA", blend
    _sock(m, "Factor", "VALUE").default_value = fac
    for sock, v in ((_sock(m, "A", "RGBA"), a), (_sock(m, "B", "RGBA"), b)):
        if isinstance(v, tuple):
            sock.default_value = v
        else:
            nt.links.new(v, sock)
    return _sock(m, "Result", "RGBA", out=True)


def _variation(nt, coord, amount, scale=0.12):
    """Colour multiplier with big soft light/dark patches (1 +- amount)."""
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = 2.0
    nt.links.new(coord, nz.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.3, 0.7
    lo, hi = 1 - amount, 1 + amount * 0.5
    ramp.color_ramp.elements[0].color = (lo, lo, lo * 0.97, 1)
    ramp.color_ramp.elements[1].color = (hi, hi, hi, 1)
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    return ramp.outputs["Color"]


HSV = {"grass": (0.6, 1.35, 1.0)}      # per texture: (hue (0.5 = none), saturation, value) to fit the look


def pbr(short: str, tint: str | None = None, tile: float | None = None, bump: float = 1.0, vary: float = 0.15,
        rough: float | None = None, hsv=None):
    """Material from texture set `short` (see assets/textures/index.json). tint multiplies the colour;
    hsv = (hue, saturation, value) shifts it (defaults per texture in HSV: Poly Haven's grass is fairly brown)."""
    hsv = hsv or HSV.get(short)
    key = ("pbr", short, tint, tile, bump, vary, rough, hsv)
    if key in kit._MATS:
        return kit._MATS[key]
    info = _index()["textures"].get(short)
    folder = TEX / short
    if not info or not (folder / "diff.jpg").exists():
        raise KeyError(f"texture '{short}' not in assets/textures (have {sorted(_index()['textures'])}); "
                       f"run: python -m sm.textures")
    m = bpy.data.materials.new(f"pbr_{short}")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    s = 1.0 / (tile or info.get("tile", 2.0))
    mp.inputs["Scale"].default_value = (s, s, s)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    def tex(name, color=True):
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(str(folder / f"{name}.jpg"), check_existing=True)
        if not color:
            n.image.colorspace_settings.name = "Non-Color"
        n.projection, n.projection_blend = "BOX", 0.3
        nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
        return n

    col = tex("diff").outputs["Color"]
    if hsv:
        hs = nt.nodes.new("ShaderNodeHueSaturation")
        for name, v in zip(("Hue", "Saturation", "Value"), hsv):
            hs.inputs[name].default_value = v
        nt.links.new(col, hs.inputs["Color"])
        col = hs.outputs["Color"]
    if tint:
        col = _mix(nt, col, (*kit.hex_rgb(tint), 1), 1.0)
    if vary:
        col = _mix(nt, col, _variation(nt, tc.outputs["Object"], vary), 1.0)
    nt.links.new(col, b.inputs["Base Color"])
    r = tex("rough", False).outputs["Color"]
    if rough is not None:                                   # scale roughness toward a target
        mm = nt.nodes.new("ShaderNodeMath")
        mm.operation = "MULTIPLY"
        mm.inputs[1].default_value = rough
        nt.links.new(r, mm.inputs[0])
        r = mm.outputs[0]
    nt.links.new(r, b.inputs["Roughness"])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = bump
    nt.links.new(tex("nor", False).outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    m.diffuse_color = (*kit.hex_rgb(tint or "#9a9a9a"), 1)
    kit._MATS[key] = m
    return m


def paint(color: str, rough: float = 0.55, vary: float = 0.08, bump: float = 0.15, sheen: float = 0.0,
          coat: float = 0.0, scale: float = 6.0, metal: float = 0.0):
    """Painted / skin-like smooth material for mid-poly models: soft colour variation + a little surface bump."""
    key = ("paint", color, rough, vary, bump, sheen, coat, scale, metal)
    if key in kit._MATS:
        return kit._MATS[key]
    m = bpy.data.materials.new(f"paint_{color}")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    col = (*kit.hex_rgb(color), 1)
    if vary:
        nt.links.new(_mix(nt, col, _variation(nt, tc.outputs["Object"], vary, scale=1.5), 1.0), b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = col
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if bump:
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = scale * 10
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.002
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    if sheen and "Sheen Weight" in b.inputs:
        b.inputs["Sheen Weight"].default_value = sheen
    if coat and "Coat Weight" in b.inputs:
        b.inputs["Coat Weight"].default_value = coat
    m.diffuse_color = col
    kit._MATS[key] = m
    return m


# ---------------------------------------------------------------- mid-poly building blocks
def smooth(ob, sub: int = 0):
    """Shade smooth (+ optional subdivision) so primitives read as mid-poly instead of boxy."""
    for p in ob.data.polygons:
        p.use_smooth = True
    if sub:
        m = ob.modifiers.new("sub", "SUBSURF")
        m.levels = m.render_levels = sub
    return ob


def rbox(size, loc, material, parent=None, rot=(0, 0, 0), r: float = 0.25, name="rbox"):
    """Rounded box: bevel radius r * the smallest side, smooth shaded. The basic stylised mid-poly shape."""
    ob = kit.box(size, loc, material, parent, rot, name=name)
    m = ob.modifiers.new("round", "BEVEL")
    m.width = max(0.002, r * min(size))
    m.segments = 4
    m.limit_method = "NONE"
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def blob(radii, loc, material, parent=None, rot=(0, 0, 0), name="blob", sub=2):
    """Ellipsoid (smooth icosphere) with radii (x, y, z). Big ones get a finer sphere so they don't facet."""
    if max(radii) > 0.3 and sub == 2:
        sub = 3
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * radii[0], v.co.y * radii[1], v.co.z * radii[2]))
    ob = kit._obj_from_bm(name, bm, material, loc, parent, rot)
    return smooth(ob)


def tube(r0, r1, length, loc, material, parent=None, rot=(0, 0, 0), segs=12, name="tube"):
    """Tapered cylinder standing on loc (length up +Z before rot), smooth shaded."""
    ob = kit.cyl(r0, length, (0, 0, 0), material, None, segs=segs, radius2=r1, name=name)
    for v in ob.data.vertices:
        v.co.z += length / 2
    ob.location = loc
    ob.rotation_euler = tuple(math.radians(a) for a in rot)
    ob.parent = parent
    return smooth(ob)


# ---------------------------------------------------------------- sky + render
def _sun_azimuth(path: Path) -> float:
    """Azimuth (radians, Blender world: atan2(y, x)) of the brightest spot of an equirect HDR; cached next to it."""
    cache = path.with_suffix(".sun.json")
    if cache.exists():
        return json.loads(cache.read_text())["az"]
    import numpy as np
    img = bpy.data.images.load(str(path), check_existing=True)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    lum = px.reshape(h, w, 4)[..., :3].sum(-1)
    y, x = np.unravel_index(int(lum.argmax()), lum.shape)
    phi = (x / w - 0.5) * 2 * math.pi                  # Blender equirect: u = atan2(dir.y, -dir.x) / 2pi + 0.5
    az = math.atan2(math.sin(phi), -math.cos(phi))
    cache.write_text(json.dumps({"az": az, "elev": (y / h - 0.5) * 180}))
    return az


def world(sky: str = "day", strength: float = 1.0):
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    path = HDRI / f"{sky}.hdr"
    if not path.exists():
        raise KeyError(f"sky '{sky}' not in assets/hdri (have {sorted(p.stem for p in HDRI.glob('*.hdr'))})")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(str(path), check_existing=True)
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
    bg = nt.nodes["Background"]
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    for attr, val in (("sun_threshold", 5.0), ("sun_angle", math.radians(3)), ("use_sun_shadow", True),
                      ("use_sun_shadow_jitter", True)):
        if hasattr(w, attr):
            try:
                setattr(w, attr, val)
            except Exception:
                pass
    _SKY.clear()
    _SKY.update(mapping=mp, sun_az=_sun_azimuth(path))


def aim_sun(cam, target: Vector, offset_deg: float = 40.0):
    """Rotate the sky so the sun shines from behind the camera, `offset_deg` to its left."""
    if not _SKY:
        return
    bpy.context.view_layer.update()
    d = cam.matrix_world.translation - target
    want = math.atan2(d.y, d.x) + math.radians(offset_deg)
    _SKY["mapping"].inputs["Rotation"].default_value[2] = _SKY["sun_az"] - want   # rz moves azimuth a to a - rz


def finish_camera(cam, spec: dict):
    """Depth of field on the aim point and a slight handheld drift (camera "handheld": 0 turns it off)."""
    con = next((c for c in cam.constraints if c.type == "TRACK_TO"), None)
    aim = con.target if con else None
    fstop = spec.get("fstop", 4.0)
    if aim is not None and fstop:
        cam.data.dof.use_dof = True
        cam.data.dof.focus_object = aim
        cam.data.dof.aperture_fstop = fstop
    amp = spec.get("handheld", 0.025)
    if amp and not kit.STILL:
        rng = random.Random(7)
        for ob, a in ((cam, amp), (aim, amp * 0.6)):
            if ob is None:
                continue
            for fc in kit._fcurves(ob):
                if fc.data_path == "location":
                    n = fc.modifiers.new("NOISE")
                    n.scale, n.strength, n.phase = 45, a * 2, rng.random() * 100
    return aim.matrix_world.translation.copy() if aim else Vector((0, 0, 1))


# speed "fast" (default since 2026-12-11, ~0.24 s/frame vs ~1.3; looks nearly the same) | "high" (full lighting)
REAL_LOOK = {"speed": "fast",
             "transform": "AgX", "look": "AgX - Medium High Contrast", "exposure": 0.1, "sky": 1.0, "sun": 1.0,
             "saturation": 1.08, "contrast": 0.0}


def setup_render(quality: str, frames: int, fps: int):
    kit.setup_render(quality, frames, fps, kit.LOOK)
    sc = bpy.context.scene
    ee = sc.eevee
    final = quality != "preview"
    if quality == "final":       # render smaller, assemble upscales to 1080x1920 (look.final_height, 1920 = native)
        h = int(kit.LOOK.get("final_height", 1920))
        sc.render.resolution_x, sc.render.resolution_y = round(h * 9 / 32) * 2, h
        sc.render.resolution_percentage = 100
    # 32 matched 64 on the volumetric shot (PSNR 48 dB) at 30% less time (2026-12-11); look.samples overrides
    ee.taa_render_samples = int(kit.LOOK.get("samples") or (32 if final else 24))
    for attr, val in (("use_raytracing", True), ("ray_tracing_method", "SCREEN"), ("use_fast_gi", True),
                      ("fast_gi_method", "GLOBAL_ILLUMINATION"), ("fast_gi_distance", 3.0),
                      ("shadow_ray_count", 2), ("shadow_step_count", 8), ("use_shadows", True),
                      ("volumetric_tile_size", "4" if final else "8"), ("volumetric_samples", 64),
                      ("volumetric_start", 0.1), ("volumetric_end", 60.0), ("use_volumetric_shadows", True)):
        if hasattr(ee, attr):
            try:
                setattr(ee, attr, val)
            except Exception as e:
                print(f"[sm] eevee {attr}: {e}", flush=True)
    rto = getattr(ee, "ray_tracing_options", None)
    if rto is not None:
        half = kit.LOOK.get("rt_half", not final)                  # look.rt_half: trace at half resolution
        for attr, val in (("resolution_scale", "2" if half else "1"), ("trace_max_roughness", 0.6)):
            try:
                setattr(rto, attr, val)
            except Exception:
                pass
    sc.render.use_motion_blur = not kit.STILL and kit.LOOK.get("motion_blur", True)
    sc.render.motion_blur_shutter = 0.5
    if kit.LOOK.get("speed") == "fast":            # stills too, so they show what the video will look like
        _fast(sc, quality)


def _fast(sc, quality):
    """look.speed = "fast": trade lighting quality for render time (no raytracing/GI, few samples, cheap shadows
    and volumes, no motion blur, 720p upscaled). Each step can be re-enabled with its own look key."""
    ee, look = sc.eevee, kit.LOOK
    ee.taa_render_samples = int(look.get("samples") or 8)
    for attr, val in (("use_raytracing", bool(look.get("raytracing", False))), ("use_fast_gi", False),
                      ("shadow_ray_count", 1), ("shadow_step_count", 4), ("shadow_resolution_scale", 0.5),
                      ("volumetric_tile_size", "8"), ("volumetric_samples", 32),
                      ("use_volumetric_shadows", True)):
        if hasattr(ee, attr):
            try:
                setattr(ee, attr, val)
            except Exception as e:
                print(f"[sm] eevee {attr}: {e}", flush=True)
    sc.render.use_motion_blur = bool(look.get("motion_blur", False))
    if quality == "final":
        h = int(look.get("final_height", 1280))
        sc.render.resolution_x, sc.render.resolution_y = round(h * 9 / 32) * 2, h


# ---------------------------------------------------------------- sets
def grass_tufts(center, radius, count, seed=1, height=(0.05, 0.14), name="tufts"):
    """Clumps of grass blades (3 triangles each) scattered on a disc: real-looking ground near the camera.
    Blades get shorter toward the rim so the disc melts into the textured ground."""
    rng = random.Random(seed)
    bm = bmesh.new()
    for _ in range(count):
        a, r = rng.random() * math.tau, radius * math.sqrt(rng.random())
        cx, cy = center[0] + math.cos(a) * r, center[1] + math.sin(a) * r
        fade = 1 - 0.75 * (r / radius) ** 3
        for _b in range(3):
            t = rng.random() * math.tau
            h = rng.uniform(*height) * fade
            w = rng.uniform(0.006, 0.014)
            lean = rng.uniform(-0.35, 0.35) * h
            ox, oy = math.cos(t), math.sin(t)
            px, py = -oy * w, ox * w
            v1 = bm.verts.new((cx + px, cy + py, 0))
            v2 = bm.verts.new((cx - px, cy - py, 0))
            v3 = bm.verts.new((cx + ox * lean, cy + oy * lean, h))
            bm.faces.new((v1, v2, v3))
    m = bpy.data.materials.new("blade")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    ramp = nt.nodes.new("ShaderNodeValToRGB")                 # dark base -> light tips
    ramp.color_ramp.elements[0].color = (*kit.hex_rgb("#56762a"), 1)
    ramp.color_ramp.elements[1].position = 0.12
    ramp.color_ramp.elements[1].color = (*kit.hex_rgb("#a9c95c"), 1)
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(_mix(nt, ramp.outputs["Color"], _variation(nt, tc.outputs["Object"], 0.25, 0.4), 1.0),
                 b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.7
    m.use_backface_culling = False
    ob = kit._obj_from_bm(name, bm, m, (0, 0, 0), None)
    for p in ob.data.polygons:
        p.use_smooth = True
    try:                                   # blades shade like the ground they grow from (else dark sideways spikes)
        ob.data.normals_split_custom_set_from_vertices([(0.0, 0.0, 1.0)] * len(ob.data.vertices))
    except Exception as e:
        print(f"[sm] grass normals: {e}", flush=True)
    if kit.LOOK.get("speed") == "fast":    # a moving prop made Eevee redraw the blades' shadows every frame (2x time)
        ob.visible_shadow = False
        ramp.color_ramp.elements[0].color = (*kit.hex_rgb("#2c4214"), 1)   # darker roots stand in for self-shadow
        ramp.color_ramp.elements[1].position = 0.35
        ramp.color_ramp.elements[1].color = (*kit.hex_rgb("#86a344"), 1)
        if "Specular IOR Level" in b.inputs:                              # no grey sky sheen without raytracing
            b.inputs["Specular IOR Level"].default_value = 0.0
    return ob


def _crown_mesh(rng, r, name):
    bm = bmesh.new()
    for _ in range(rng.randint(4, 6)):
        sub = bmesh.new()
        bmesh.ops.create_icosphere(sub, subdivisions=2, radius=r * rng.uniform(0.45, 0.7))
        off = Vector((rng.uniform(-0.5, 0.5) * r, rng.uniform(-0.5, 0.5) * r, rng.uniform(-0.2, 0.55) * r))
        for v in sub.verts:
            v.co += v.co.normalized() * rng.uniform(-0.06, 0.06) * r + off
        tmp = bpy.data.meshes.new("tmp")
        sub.to_mesh(tmp)
        sub.free()
        bm.from_mesh(tmp)
        bpy.data.meshes.remove(tmp)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me


_TREE_MESHES: dict = {}


def tree(spec, parent=None):
    """Mid-poly broadleaf tree: tapered bark trunk + lumpy leaf crown. height (m), seed, color."""
    p = kit._pos3(spec)
    h = spec.get("height", 6.0) * spec.get("scale", 1.0)
    seed = spec.get("seed", int(abs(p.x * 13 + p.y * 7)))
    rng = random.Random(seed)
    g = kit.empty("tree", p, rng.uniform(0, 360), parent)
    tube(0.06 * h, 0.035 * h, 0.62 * h, (0, 0, 0), pbr("bark", tile=0.8), g, segs=10)
    key = seed % 5
    if key not in _TREE_MESHES or _TREE_MESHES[key].name not in bpy.data.meshes:
        _TREE_MESHES[key] = _crown_mesh(random.Random(key), 1.0, f"crown{key}")
    leaf = paint(spec.get("color", "#4f8a2c"), 0.75, vary=0.3, bump=0.6, scale=2.0)
    cr = kit._link(bpy.data.objects.new("crown", _TREE_MESHES[key]))
    if not cr.data.materials:
        cr.data.materials.append(leaf)
    cr.parent = g
    cr.location = (0, 0, 0.66 * h)
    cr.scale = (0.32 * h, 0.32 * h, 0.3 * h)
    return g, p + Vector((0, 0, h * 0.6))


def land(spec, story, targets):
    """Outdoor set: textured ground, grass tufts near the subject, trees on the horizon, HDRI sky.
    ground (texture name, default grass), sky (day|clear|golden|overcast), tufts [x, y, radius] or false,
    treeline (default true), trees: extra [[x, y, height], ...]."""
    _TREE_MESHES.clear()
    world(spec.get("sky", "day"), spec.get("sky_strength", 1.0))
    kit.box((800, 800, 1), (0, 0, -0.5), pbr(spec.get("ground", "grass"), spec.get("tint"), vary=0.25), name="ground")
    tf = spec.get("tufts", [0, 0, 10])
    if tf:
        grass_tufts(tf[:2], tf[2], int(spec.get("tuft_density", 700) * tf[2] ** 2), seed=story.get("seed", 1))
    rng = random.Random(story.get("seed", 1))
    if spec.get("hills", True):                       # low rolling hills hide the hard ground/sky line
        hill = pbr("grass", "#b9cf9a", tile=6.0, vary=0.3, bump=0.3)
        for i in range(26):
            a = i / 26 * math.tau + rng.uniform(-0.1, 0.1)
            d = rng.uniform(170, 260)
            blob((rng.uniform(40, 70), rng.uniform(40, 70), rng.uniform(8, 22)),
                 (math.cos(a) * d, math.sin(a) * d, -2), hill, name="hill", sub=3)
    if spec.get("treeline", True):
        for i in range(70):
            a = rng.random() * math.tau
            d = rng.uniform(45, 110)
            tree({"pos": [math.cos(a) * d, math.sin(a) * d], "height": rng.uniform(6, 12), "seed": i})
    for t in spec.get("trees", []):
        tree({"pos": t[:2], "height": t[2] if len(t) > 2 else 6})


def room(spec, story, targets):
    """Indoor table-top set: a wooden table in a softly lit room (plaster walls, wood floor), window light from the
    left. table [w, d] (default 2.4 x 1.4), height 0.78: the table top is at z = height (target "table")."""
    world(spec.get("sky", "clear"), spec.get("sky_strength", 1.0))
    w, d = spec.get("table", [2.4, 1.4])
    th = spec.get("height", 0.78)
    if kit.LOOK.get("toon_room"):                    # story "style": "toon": painted plank table + flat walls
        import toon
        toon.room(w, d, th, spec.get("wall"), spec.get("top"))
    else:
        kit.box((12, 12, 0.2), (0, 0, -0.1), pbr("floor_wood"), name="floor")
        wall = pbr("plaster", spec.get("wall", "#e9dfcf"), vary=0.08)
        kit.box((12, 0.2, 4.5), (0, 3.5, 2.25), wall, name="wall_back")
        kit.box((0.2, 12, 4.5), (-4.0, 0, 2.25), wall, name="wall_left")
        top = pbr(spec.get("top", "table_wood"), vary=0.05)
        rbox((w, d, 0.06), (0, 0, th - 0.03), top, r=0.2, name="table_top")
        for sx in (-1, 1):
            for sy in (-1, 1):
                tube(0.035, 0.03, th - 0.06, (sx * (w / 2 - 0.12), sy * (d / 2 - 0.12), 0), top, segs=10)
    ld = bpy.data.lights.new("window", "AREA")
    ld.energy, ld.size = spec.get("light", 900), 3.0
    ld.color = kit.hex_rgb("#fff3e2")
    ob = kit._link(bpy.data.objects.new("window", ld))
    ob.location = (-3.0, -1.5, 3.0)
    ob.rotation_euler = (0, math.radians(-55), math.radians(25))       # aims down at the table (+X, +Y)
    fd =bpy.data.lights.new("fill", "AREA")                   # soft fill from the camera side lifts the walls
    fd.energy, fd.size = spec.get("fill", 500), 5.0
    fo = kit._link(bpy.data.objects.new("fill", fd))
    fo.location = (2.5, -4.0, 2.6)
    fo.rotation_euler = (math.radians(60), 0, math.radians(30))
    targets["table"] = Vector((0, 0, th + 0.15))


def studio(spec, story, targets):
    """Miniature diorama: a round base floating in front of a plain painted backdrop (no horizon, no ground).
    backdrop (hex, centre/horizon), backdrop_top (hex), base (hex colour of the disc, false = none), radius (m),
    rim (hex, a second thin disc under it), light (sun energy), light_rot [deg xyz], sky_strength (ambient: higher = paler shadows). The base's top is z = 0."""
    world(spec.get("sky", "overcast"), spec.get("sky_strength", 0.03))      # weak sky + own sun = crisp toon shadows
    ld = bpy.data.lights.new("key", "SUN")
    ld.energy, ld.angle = spec.get("light", 3.0), math.radians(2)
    key = kit._link(bpy.data.objects.new("key", ld))
    key.rotation_euler = [math.radians(a) for a in spec.get("light_rot", [42, 0, -38])]
    back = spec.get("backdrop", "#1d3a2b")
    kit.LOOK = {**kit.LOOK, "toon": {**(kit.LOOK.get("toon") or {}), "sky_horizon": back,
                                     "sky_top": spec.get("backdrop_top", back)}}
    if spec.get("base", "#f3ecd9"):
        r = spec.get("radius", 3.0)
        th = spec.get("thick", 0.16)
        m = paint(spec.get("base", "#f3ecd9"), 0.9, vary=0.0, bump=0.0)
        tube(r, r, th, (0, 0, -th), m, segs=96, name="floor_base")
        if spec.get("rim"):
            tube(r * 1.05, r * 1.05, th, (0, 0, -2 * th - 0.002), paint(spec["rim"], 0.9, vary=0.0, bump=0.0), segs=96,
                 name="floor_rim")


# ---------------------------------------------------------------- moves (animation verbs)
def _base_pivot(root):
    """Wrap root in an empty at the bottom centre of what it shows (fall/grow/drop act about the base)."""
    objs = [root] + list(root.children_recursive)
    lo, hi = kit._world_bbox(objs)
    piv = kit.empty("mv", Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)))
    bpy.context.view_layer.update()
    mw = root.matrix_world.copy()
    root.parent = piv
    root.matrix_parent_inverse = piv.matrix_world.inverted()
    root.matrix_world = mw
    return piv, hi.z - lo.z


def _key(ob, path, frame, value, index=-1):
    if index < 0:
        setattr(ob, path, value)
    else:
        getattr(ob, path)[index] = value
    ob.keyframe_insert(path, frame=frame, index=index)


def _interp(ob, path, kind, easing="EASE_OUT"):
    for fc in kit._fcurves(ob):
        if fc.data_path == path:
            for kp in fc.keyframe_points:
                kp.interpolation, kp.easing = kind, easing


def puff(pos, at_frame, n=9, size=0.25, color="#cfc6b6", parent=None):
    """Dust puff: soft balls burst outward and shrink away (landing, impacts)."""
    m = paint(color, 0.95, vary=0.1, bump=0.0)
    rng = random.Random(int(at_frame * 7 + pos.x * 3))
    for i in range(n):
        a = i / n * math.tau + rng.uniform(-0.2, 0.2)
        ob = blob((size, size, size * 0.8), pos, m, parent, sub=1, name="dust")
        out = Vector((math.cos(a), math.sin(a), 0.25)) * size * rng.uniform(3, 5)
        _key(ob, "scale", 1, (1e-3,) * 3)
        _key(ob, "scale", at_frame, (1e-3,) * 3)
        _key(ob, "location", at_frame, pos.copy())
        _key(ob, "scale", at_frame + 4, (1.0,) * 3)
        _key(ob, "location", at_frame + 20, pos + out)
        _key(ob, "scale", at_frame + 20, (1e-3,) * 3)


def glow(root, at_frame, dur_frames, color="#ff8a1f", strength=1.2):
    """Orange highlight: emission fades in on every material under root, pulses once, stays (or ends after dur)."""
    seen = {}
    for ob in [root] + list(root.children_recursive):
        if ob.type != "MESH":
            continue
        for slot in ob.material_slots:
            if not slot.material or not slot.material.use_nodes:
                continue
            if slot.material.name not in seen:
                mm = slot.material.copy()
                seen[slot.material.name] = mm
                b = mm.node_tree.nodes.get("Principled BSDF")
                if b is not None:
                    b.inputs["Emission Color"].default_value = (*kit.hex_rgb(color), 1)
                    es = b.inputs["Emission Strength"]
                    keys = [(1, 0.0), (at_frame, 0.0), (at_frame + 6, strength), (at_frame + 14, strength * 0.5),
                            (at_frame + 22, strength)]
                    if dur_frames:
                        keys += [(at_frame + dur_frames, strength * 0.6), (at_frame + dur_frames + 8, 0.0)]
                    for f, v in keys:
                        if f >= 1:
                            es.default_value = v
                            es.keyframe_insert("default_value", frame=f)
            slot.material = seen[slot.material.name]


DEFAULT_DUR = {"drop": 0.45, "pop": 0.35, "slide": 0.5, "grow": 0.8, "fall": 0.9, "sink": 1.0, "out": 0.3}


def _path_at(path, t):
    """Offset at time t along [[t, dx, dy, dz], ...], easing in and out between the points."""
    if t <= path[0][0]:
        return Vector(path[0][1:])
    for a, b in zip(path, path[1:]):
        if t < b[0]:
            u = (t - a[0]) / max(1e-6, b[0] - a[0])
            return Vector(a[1:]).lerp(Vector(b[1:]), u * u * (3 - 2 * u))
    return Vector(path[-1][1:])


def animate(root, spec):
    """Run a prop's "moves": [{"do": verb, "at": s, "dur": s, ...}] (a bare verb string works too). Verbs:
    drop (falls from `height` m above, squash on landing + dust), pop (scales in with overshoot), slide (in from
    `from` [dx, dy, dz] m), grow (rises out of the ground, scale z), fall (tips over toward `dir` deg; 90 = +Y,
    away from a camera in front), sink (into the ground), out (shrinks away), bob (up/down loop: amount, period),
    flap (beats the model's separate "wings" object, e.g. the bee's: rate beats/s), fly (a flight path: path
    [[t, dx, dy, dz], ...] offsets from pos over time, smoothed, plus a small hover; replaces slide/bob),
    walk (figurine walk along path [[t, dx, dy], ...] offsets from pos: hop, rock deg, step s), turn (deg around Z),
    rotor (spins the model's separate "rotor" object: speed turns/s, phase rad),
    spin (turns/s around Z: speed), glow (orange highlight: color, strength, dur), puff (dust at its base).
    Stills show the end state of entrances and skip motion, but glow shows."""
    moves = spec.get("moves") or []
    if isinstance(moves, (str, dict)):
        moves = [moves]
    if not moves:
        return
    F = kit.FPS
    piv, height = _base_pivot(root)
    base = piv.location.copy()
    for mv in moves:
        mv = {"do": mv} if isinstance(mv, str) else mv
        do = mv["do"]
        f0 = max(1, int(mv.get("at", 0) * F) + 1)
        dur = max(2, int(mv.get("dur", DEFAULT_DUR.get(do, 0.5)) * F))
        if kit.STILL and do == "fly":                       # stills: where the flight is at "still" s (default: its end)
            piv.location = base + _path_at(mv["path"], mv.get("still", 1e9))
        if kit.STILL and do == "walk":
            piv.location = base + _path_at([[*p, 0.0] if len(p) == 3 else p for p in mv["path"]], mv.get("still", 1e9))
        if kit.STILL and do == "out" and mv.get("still"):     # "still": true = already gone on the still
            piv.scale = (1e-3,) * 3
        if kit.STILL and do == "turn" and mv.get("still", True):
            piv.rotation_euler.z += math.radians(mv.get("deg", 180))
        if kit.STILL and do != "glow":
            continue
        hidden_before = f0 > 1 and do in ("drop", "slide")
        if hidden_before:
            _key(piv, "scale", 1, (1e-3,) * 3)
            _key(piv, "scale", f0 - 1, (1e-3,) * 3)
            _key(piv, "scale", f0, (1, 1, 1))
        if do == "drop":
            _key(piv, "location", f0, base + Vector((0, 0, mv.get("height", 6.0))))
            _key(piv, "location", f0 + dur, base.copy())
            _interp(piv, "location", "QUAD", "EASE_IN")
            for f, s in ((f0 + dur, (1.12, 1.12, 0.8)), (f0 + dur + 4, (0.95, 0.95, 1.06)), (f0 + dur + 8, (1, 1, 1))):
                _key(piv, "scale", f, s)
            if mv.get("dust", True):
                puff(base, f0 + dur, size=max(0.12, min(0.5, height * 0.18)))
        elif do in ("pop", "grow"):
            # grow starts narrow too: full width at zero height drew flat green discs on the ground mid-grow
            s0 = (1e-3, 1e-3, 1e-3) if do == "pop" else (0.2, 0.2, 1e-3)
            _key(piv, "scale", 1, s0)
            _key(piv, "scale", f0, s0)
            _key(piv, "scale", f0 + int(dur * 0.7), (1.12, 1.12, 1.12) if do == "pop" else (0.9, 0.9, 1.04))
            _key(piv, "scale", f0 + dur, (1, 1, 1))
        elif do == "slide":
            _key(piv, "location", f0, base + Vector(mv.get("from", [0, 0, 4])))
            _key(piv, "location", f0 + dur, base.copy())
            _interp(piv, "location", "BACK")
        elif do == "fall":
            a = math.radians(mv.get("dir", 90))
            axis = Vector((-math.sin(a), math.cos(a), 0))       # +angle about it tips the top toward `dir`
            piv.rotation_mode = "AXIS_ANGLE"
            _key(piv, "rotation_axis_angle", 1, (0, *axis))
            _key(piv, "rotation_axis_angle", f0, (0, *axis))
            _key(piv, "rotation_axis_angle", f0 + dur, (math.radians(88), *axis))
            _interp(piv, "rotation_axis_angle", "BOUNCE")
            if mv.get("dust", True):
                puff(base + Vector((math.cos(a), math.sin(a), 0)) * height * 0.8, f0 + dur // 2,
                     size=max(0.2, height * 0.06))
        elif do == "sink":
            _key(piv, "location", f0, base.copy())
            _key(piv, "location", f0 + dur, base - Vector((0, 0, height * 1.05)))
        elif do == "out":
            _key(piv, "scale", f0, (1, 1, 1))
            _key(piv, "scale", f0 + dur, (1e-3,) * 3)
        elif do == "bob":
            amp, per = mv.get("amount", 0.15), int(mv.get("period", 1.0) * F)
            for f, z in ((1, 0), (per // 2 + 1, amp), (per + 1, 0)):
                _key(piv, "location", f, base.z + z, index=2)
            kit._loop(piv, "location")
        elif do == "flap":
            wings = [o for o in root.children_recursive if o.name.lower().startswith("wings")]
            if not wings:
                raise ValueError("flap: this model has no separate 'wings' object")
            per = max(3, round(F / mv.get("rate", 7.5)))
            for w in wings:
                z0 = w.scale.z
                for f in range(1, kit.FRAMES + 2):          # V-shaped wings squashed in z read as a beat
                    _key(w, "scale", f, z0 * (0.56 + 0.44 * math.cos(math.tau * (f - 1) / per)), index=2)
        elif do == "fly":
            amp = mv.get("hover", 0.02)
            for f in range(1, kit.FRAMES + 2):
                t = (f - 1) / F
                hov = Vector((0.6 * math.sin(t * 4.1), 0.4 * math.sin(t * 5.3 + 1), math.sin(t * 7.0))) * amp
                _key(piv, "location", f, base + _path_at(mv["path"], t) + hov)
            _interp(piv, "location", "LINEAR")
        elif do == "walk":                                  # figurine walk: little hops + a side-to-side rock
            path = [[*p, 0.0] if len(p) == 3 else p for p in mv["path"]]
            step = max(4, round(mv.get("step", 0.34) * F))
            hop, rock = mv.get("hop", 0.05), math.radians(mv.get("rock", 4))
            for f in range(1, kit.FRAMES + 2):
                t, a = (f - 1) / F, None
                for p, q in zip(path, path[1:]):
                    if p[0] <= t < q[0]:
                        a = Vector(p[1:]).lerp(Vector(q[1:]), (t - p[0]) / max(1e-6, q[0] - p[0]))
                        moving = (Vector(q[1:]) - Vector(p[1:])).length > 0.01
                if a is None:
                    a, moving = Vector(path[0][1:] if t < path[0][0] else path[-1][1:]), False
                ph = math.pi * ((f - 1) % (2 * step)) / step
                _key(piv, "location", f, base + a + Vector((0, 0, abs(math.sin(ph)) * hop if moving else 0)))
                _key(piv, "rotation_euler", f, math.sin(ph) * rock if moving else 0.0, index=1)
            _interp(piv, "location", "LINEAR")
        elif do == "turn":
            r0 = piv.rotation_euler.z
            _key(piv, "rotation_euler", f0, r0, index=2)
            _key(piv, "rotation_euler", f0 + dur, r0 + math.radians(mv.get("deg", 180)), index=2)
        elif do == "rotor":                                 # a model's separate "rotor" object turns about its Y axis
            parts_ = [o for o in root.children_recursive if o.name.lower().startswith("rotor")]
            if not parts_:
                raise ValueError("rotor: this model has no separate 'rotor' object")
            for o in parts_:
                q = o.matrix_basis.to_quaternion()
                o.rotation_mode = "QUATERNION"
                for f in range(1, kit.FRAMES + 2, 2):
                    a = math.tau * mv.get("speed", 0.3) * (f - 1) / F + mv.get("phase", 0.0)
                    _key(o, "rotation_quaternion", f, q @ Quaternion((0, 1, 0), a))
                _interp(o, "rotation_quaternion", "LINEAR")
        elif do == "spin":
            _key(piv, "rotation_euler", 1, 0.0, index=2)
            _key(piv, "rotation_euler", kit.FRAMES + 1, math.tau * mv.get("speed", 0.25) * kit.FRAMES / F, index=2)
        elif do == "glow":
            glow(root, 1 if kit.STILL else f0, int(mv["dur"] * F) if "dur" in mv else 0,
                 mv.get("color", "#ff8a1f"), mv.get("strength", 1.2))
        elif do == "puff":
            puff(base, f0, size=mv.get("size", 0.3))
        else:
            raise ValueError(f"unknown move '{do}' (drop pop slide grow fall sink out bob flap fly walk turn rotor spin glow puff)")


SETS = {"land": land, "room": room, "studio": studio}
PROPS = {"tree": tree}
