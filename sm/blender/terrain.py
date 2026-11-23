"""Explainer set pieces built to look finished and to never flicker: river, field, water (cross-section tank).

Rule for everything here: no two visible faces may lie in the same plane (that z-fights and flickers). Parts that
meet either hide the shared face inside an opaque part, or keep >= 1 cm apart. Registered into kit.PROPS by
build_scene.py."""
import random

import bpy
from mathutils import Vector

import kit


# ---------------------------------------------------------------- materials
def _node_mat(name, color, rough=0.8):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*kit.hex_rgb(color), 1)
    b.inputs["Roughness"].default_value = rough
    m.diffuse_color = (*kit.hex_rgb(color), 1)
    return m, m.node_tree, b


def _shade(rgb, k):
    return tuple(max(0.0, min(1.0, c * k)) for c in rgb)


def _hex(rgb_linear):
    return "#%02x%02x%02x" % tuple(int(max(0.0, min(1.0, c)) ** (1 / 2.2) * 255) for c in rgb_linear)


def varied_mat(color, scale=0.35, amount=0.18, rough=0.85, grain=True):
    """Colour with soft large patches (+ fine grain) so big flat areas don't look like one plastic sheet."""
    key = ("varied", color, scale, amount, rough, grain)
    if key in kit._MATS:
        return kit._MATS[key]
    m, nt, b = _node_mat(f"var_{color}", color, rough)
    rgb = kit.hex_rgb(color)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 3.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.35, 0.65
    ramp.color_ramp.elements[0].color = (*_shade(rgb, 1 - amount), 1)
    ramp.color_ramp.elements[1].color = (*_shade(rgb, 1 + amount * 0.6), 1)
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    out = ramp.outputs["Color"]
    if grain:                                       # fine speckle on top of the patches
        fine = nt.nodes.new("ShaderNodeTexNoise")
        fine.inputs["Scale"].default_value = 18.0
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 0.12
        nt.links.new(tc.outputs["Object"], fine.inputs["Vector"])
        nt.links.new(out, mix.inputs["A"])
        nt.links.new(fine.outputs["Color"], mix.inputs["B"])
        out = mix.outputs["Result"]
    nt.links.new(out, b.inputs["Base Color"])
    kit._MATS[key] = m
    return m


def water_mat(color="#2b86ea", alpha=1.0, flow=(0.6, 0.0), ripple=1.0):
    """Glossy water: deep/light colour patches, ripple bumps that drift along `flow` (m/s, x/y) over the shot.
    alpha < 1 = see-through (blended, back faces culled so a volume is one clean layer: no sorting flicker)."""
    m, nt, b = _node_mat(f"water_{color}", color, 0.06)
    rgb = kit.hex_rgb(color)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    col = nt.nodes.new("ShaderNodeTexNoise")
    col.inputs["Scale"].default_value = 0.8
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*_shade(rgb, 0.8), 1)
    ramp.color_ramp.elements[1].color = (*_shade(rgb, 1.25), 1)
    nt.links.new(mp.outputs["Vector"], col.inputs["Vector"])
    nt.links.new(col.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    rip = nt.nodes.new("ShaderNodeTexNoise")
    rip.inputs["Scale"].default_value = 3.2
    rip.inputs["Detail"].default_value = 2.0
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35 * ripple
    bump.inputs["Distance"].default_value = 0.05
    nt.links.new(mp.outputs["Vector"], rip.inputs["Vector"])
    nt.links.new(rip.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    if not kit.STILL and (flow[0] or flow[1]):     # drift the ripples: linear keys over the whole shot
        loc = mp.inputs["Location"]
        loc.default_value = (0, 0, 0)
        loc.keyframe_insert("default_value", frame=1)
        secs = kit.FRAMES / kit.FPS
        loc.default_value = (-flow[0] * secs, -flow[1] * secs, 0)
        loc.keyframe_insert("default_value", frame=kit.FRAMES)
        for fc in kit._fcurves(nt):
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "BLENDED"
        else:
            m.blend_method = "BLEND"
        m.use_backface_culling = True
        if hasattr(m, "use_transparency_overlap"):
            m.use_transparency_overlap = False
    return m


# ---------------------------------------------------------------- mesh helpers
def _mesh(name, verts, faces, material, parent=None, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    if smooth:
        me.shade_smooth()
    me.materials.append(material)
    ob = kit._link(bpy.data.objects.new(name, me))
    ob.parent = parent
    return ob


def _smooth_path(pts, step=0.4):
    """Catmull-Rom through 2D points, resampled every ~step metres."""
    P = [Vector((p[0], p[1], 0.0)) for p in pts]
    if len(P) < 2:
        raise ValueError("a path needs at least 2 points")
    ext = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        n = max(2, int((p2 - p1).length / step))
        for k in range(n):
            t = k / n
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-1])
    return out


def _strip(path, profile):
    """Sweep a cross-section along a 2D path. profile: [(offset to the left, z), ...]. Returns verts, quads
    (facing up when the profile runs left -> right, i.e. offsets decreasing)."""
    verts, faces, n = [], [], len(profile)
    for i, p in enumerate(path):
        a = path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]
        side = Vector((-a.y, a.x, 0)).normalized()
        for off, z in profile:
            verts.append(Vector((p.x + side.x * off, p.y + side.y * off, z)))
    for i in range(len(path) - 1):
        for j in range(n - 1):
            a, b = i * n + j, i * n + j + 1
            faces.append((a, a + n, b + n, b))
    return verts, faces


# ---------------------------------------------------------------- river
def river(spec, parent=None):
    """River / stream along points [[x, y], ...]: glossy rippling water between sandy banks, sitting on the ground
    (water 4 cm up, banks 8 cm). width (water, m), bank (m each side), color, bank_color, speed (m/s ripple drift),
    flow (true: glowing blobs ride the water; flow_color, spacing, blob, speed as for pipe)."""
    w = spec.get("width", 1.4) / 2
    bank = spec.get("bank", 0.35)
    wz = 0.04
    path = _smooth_path(spec["points"])
    g = kit.empty("river", (0, 0, 0), 0, parent)
    a = (path[-1] - path[0]).normalized()
    speed = spec.get("drift", 0.5)
    water = water_mat(spec.get("color", "#2f8fe0"), 1.0, (a.x * speed, a.y * speed))
    sand = varied_mat(spec.get("bank_color", "#d9c08a"), 1.2, 0.12, 0.9)
    # the water reaches a little under the banks' inner slope: the shoreline is where they cross, no shared face
    v, f = _strip(path, [(w + 0.05, wz), (0, wz), (-w - 0.05, wz)])
    _mesh("river_water", v, f, water, g)
    for s in (1, -1):                               # bank: dips under the water, crest, slopes down to the grass
        prof = [(s * (w + bank), 0.004), (s * (w + bank * 0.35), wz + 0.045), (s * (w - 0.06), wz - 0.03)]
        if s < 0:
            prof.reverse()
        v, f = _strip(path, prof)
        _mesh("river_bank", v, f, sand, g, smooth=True)
    if spec.get("flow"):
        z = wz + spec.get("blob", 0.12) * 0.9
        pts = [Vector((p.x, p.y, z)) for p in path[::3]]
        if (pts[-1].xy - path[-1].xy).length > 0.01:
            pts.append(Vector((path[-1].x, path[-1].y, z)))
        kit._flow(pts, 0.15, {**spec, "flow_color": spec.get("flow_color", "#d6ff4a")}, g)
    mid = path[len(path) // 2]
    return g, Vector((mid.x, mid.y, 0.3))


# ---------------------------------------------------------------- field
def _sprout(x, y, z, k, rng, greens, parent):
    kit.box((0.05 * k, 0.05 * k, 0.32 * k), (x, y, z + 0.16 * k), kit.mat("#4f8f2f", 0.8), parent)
    leaf = kit.mat(rng.choice(greens), 0.75)
    for s in (1, -1):
        kit.box((0.06 * k, 0.24 * k, 0.03 * k), (x, y + s * 0.1 * k, z + 0.22 * k + rng.random() * 0.05 * k),
                leaf, parent, rot=(s * -35, 0, rng.uniform(-20, 20)), bevel=0.01)
    kit.box((0.14 * k, 0.05 * k, 0.03 * k), (x, y, z + 0.34 * k), leaf, parent, rot=(0, 25, rng.uniform(0, 90)),
            bevel=0.01)


def _corn(x, y, z, k, rng, greens, parent):
    kit.box((0.07 * k, 0.07 * k, 1.1 * k), (x, y, z + 0.55 * k), kit.mat("#5f9a35", 0.8), parent)
    leaf = kit.mat(rng.choice(greens), 0.75)
    for i, s in enumerate((1, -1, 1)):
        kit.box((0.05 * k, 0.42 * k, 0.03 * k), (x, y + s * 0.17 * k, z + (0.35 + i * 0.25) * k), leaf, parent,
                rot=(s * -30, 0, rng.uniform(-30, 30)), bevel=0.01)
    kit.box((0.09 * k, 0.09 * k, 0.24 * k), (x + 0.07 * k, y, z + 0.8 * k), kit.mat("#f2c12e", 0.6), parent,
            rot=(0, 12, 0), bevel=0.02)


def field(spec, parent=None):
    """Ploughed field. pos = centre of its base, size [w (x), d (y)], rows (furrow ridges along x), crop:
    sprout | corn | none, spacing (m between plants), crop_size (scale), soil (colour), ridges (false = flat).
    Top of the soil: z 0.22 (flat) / 0.32 (ridged): stand things there."""
    p = kit._pos3(spec, 0.0)
    w, d = spec.get("size", [6, 4])
    g = kit.empty("field", p, spec.get("turn", 0), parent)
    rng = random.Random(spec.get("seed", int(abs(p.x * 31 + p.y * 17)) + 1))
    soil_c = spec.get("soil", "#7a4e2d")
    base_h = 0.22
    kit.box((w, d, base_h), (0, 0, base_h / 2), varied_mat(soil_c, 0.9, 0.15, 0.95), g, bevel=0.04)
    top = base_h
    rows = spec.get("rows", max(2, int(d / 0.75)))
    pitch = (d - 0.4) / rows
    ys = [-d / 2 + 0.2 + pitch * (i + 0.5) for i in range(rows)]
    if spec.get("ridges", True):
        ridge = varied_mat(_hex(_shade(kit.hex_rgb(soil_c), 1.25)), 1.5, 0.12, 0.95)
        rh = 0.1
        for y in ys:                               # ridge bottoms sit inside the base: hidden, never coplanar-visible
            kit.box((w - 0.3, pitch * 0.55, rh + 0.02), (0, y, top + rh / 2 - 0.01), ridge, g, bevel=0.035)
        top += rh
    crop = spec.get("crop", "sprout")
    if crop != "none":
        k = spec.get("crop_size", 1.0)
        greens = ["#4caf3a", "#5cbf43", "#3f9b34", "#6cc24a"]
        make = _corn if crop == "corn" else _sprout
        step = spec.get("spacing", 0.6 if crop == "corn" else 0.45)
        n = max(1, int((w - 0.6) / step))
        for y in ys:
            for i in range(n):
                x = -((n - 1) * step) / 2 + i * step + rng.uniform(-0.05, 0.05)
                make(x, y + rng.uniform(-0.03, 0.03), top - 0.02, k * rng.uniform(0.85, 1.1), rng, greens, g)
    return g, p + Vector((0, 0, top + 0.3))


# ---------------------------------------------------------------- water tank (cross-section of a sea/lake)
def water(spec, parent=None):
    """Cross-section of a body of water, open at the front: sand bed with pebbles, one see-through water volume
    with a rippling top, walls and a frame. pos = centre of its floor, size [w, d, h], level (water top as a
    fraction of h, default 0.85), color, murk (0-1: darker, cloudier), bed (sand colour), walls, inner, frame
    (colour or null), surface {color, thickness, appear} (a layer floating on top: algae mat, oil, ice), pebbles.
    Water top z = pos.z + level * h; bed top = pos.z + wall + 0.12. Keep things inside 3 cm clear of all of it."""
    p = kit._pos3(spec, 0.0)
    w, d, h = spec.get("size", [8, 5, 3.2])
    t = spec.get("wall", 0.15)
    g = kit.empty("water", p, spec.get("turn", 0), parent)
    rng = random.Random(int(abs(p.x * 13 + p.y * 7)) + 3)
    wall_m = varied_mat(spec.get("walls", "#e3d3a8"), 1.0, 0.08, 0.8, grain=False)
    murk = max(0.0, min(1.0, spec.get("murk", 0.0)))
    base, dirty = kit.hex_rgb(spec.get("color", "#2b86ea")), kit.hex_rgb("#55603a")
    wet = tuple(a * (1 - murk) + b * murk for a, b in zip(base, dirty))
    color = _hex(wet)
    # the back wall reads as deep water behind the volume (a beige wall made the water look like empty glass)
    inner_m = varied_mat(spec.get("inner") or _hex(_shade(wet, 0.45)), 0.6, 0.12, 0.6, grain=False)
    kit.box((w, d, t), (0, 0, t / 2), wall_m, g, bevel=0.02)                              # floor slab
    kit.box((w, t, h - t), (0, d / 2 - t / 2, t + (h - t) / 2), inner_m, g, bevel=0.02)   # back wall, on the slab
    for s in (1, -1):                                                                    # side walls, on the slab
        kit.box((t, d - t, h - t), (s * (w / 2 - t / 2), -t / 2, t + (h - t) / 2), wall_m, g, bevel=0.02)
    iw, idp, cy = w - 2 * t, d - t, -t / 2                                               # inside (open front)
    bed_h = 0.12
    kit.box((iw - 0.02, idp - 0.02, bed_h), (0, cy - 0.01, t + bed_h / 2 - 0.005),
            varied_mat(spec.get("bed", "#e3cf9a"), 2.0, 0.12, 0.95), g, bevel=0.03)
    peb = kit.mat("#9a8f7d", 0.9)
    for _ in range(spec.get("pebbles", 10)):
        r = rng.uniform(0.07, 0.15)
        kit.box((r * 2, r * 1.6, r), (rng.uniform(-iw / 2 + 0.3, iw / 2 - 0.3),
                                      cy + rng.uniform(-idp / 2 + 0.4, idp / 2 - 0.3), t + bed_h + r / 2 - 0.02),
                peb, g, rot=(0, 0, rng.uniform(0, 90)), bevel=0.03)
    top = h * spec.get("level", 0.85)
    bed_top = t + bed_h
    vol_h = top - (bed_top + 0.01)
    vol = kit.box((iw - 0.04, idp - 0.03, vol_h), (0, cy - 0.015, bed_top + 0.01 + vol_h / 2),
                  water_mat(color, 0.32 + 0.45 * murk, (0.15, 0.05), 1.0 - 0.6 * murk), g)
    vol.name = "water_volume"
    surf = spec.get("surface")
    if surf:                                        # floats 1.2 cm above the water top: never the same plane
        th = surf.get("thickness", 0.12)
        s_ob = kit.box((iw - 0.06, idp - 0.05, th), (0, cy - 0.015, top + 0.012 + th / 2),
                       varied_mat(surf.get("color", "#58c23a"), 1.6, 0.2, 0.9), g, bevel=0.03)
        if surf.get("appear"):
            kit.appear(s_ob, surf["appear"])
    fc = spec.get("frame", "#ff6a3d")
    if fc:                                          # frame floats in front of the walls and is 2 cm bigger
        fm = kit.mat(fc, 0.5, fc, 0.3)
        s, y = t * 1.2, -d / 2 - 0.03 - t * 0.6
        W, H = w + 0.04, h + 0.04
        for loc, sz in (((0, y, s / 2 - 0.02), (W, s, s)), ((0, y, H - s / 2 - 0.02), (W, s, s)),
                        ((-W / 2 + s / 2, y, H / 2 - 0.02), (s, s, H - 2 * s)),
                        ((W / 2 - s / 2, y, H / 2 - 0.02), (s, s, H - 2 * s))):
            kit.box(sz, loc, fm, g)
    return g, p + Vector((0, 0, top * 0.55))


PROPS = {"river": river, "field": field, "water": water}
