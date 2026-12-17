"""Toon look (story "style": "toon"): the real-style scene (props, sets, moves) re-shaded as a cel-shaded cartoon.
Runs inside Blender after the shot is built (build_scene). Three passes:
- materials: lighting is read with Shader to RGB and cut into flat bands (lit / mid / shadow), shadows tinted
  blue-violet, a small glossy highlight on shiny surfaces. The original Principled BSDF stays in the tree with a black
  base so real.glow's keyframed emission still lights things up.
- outlines: inverted hull (Solidify outward + flipped normals + back-face-culled dark material) on props.
- sky: the camera sees a clean painted gradient; lighting still comes from the HDRI.
Tunables live in TOON (overridable per story with "look": {"toon": {...}})."""
import bpy
from mathutils import Vector

import kit

TOON = {
    "bands": [(0.0, 0.0), (0.035, 0.65), (0.11, 1.0)],      # (light level >=, mix toward the lit colour)
    "shadow": (0.42, 0.44, 0.95),                     # shadow = base * this (blue-violet)
    "shadow_floor": (0.10, 0.10, 0.26),               # added so dark colours don't go pure black in shadow
    "highlight": 0.35,                                # strength of the glossy band on shiny materials
    "saturation": 1.3, 
    "outline": 0.008,                                 # hull thickness as a share of the object's size
    "outline_min": 0.002, "outline_max": 0.035,      # metres
    "outline_color": "#1b1a24",
    "sky_top": "#3f9ae6", "sky_horizon": "#cfeaff",
    "water": "#2f8fd8", "water_ripple": "#7cc6f2",
    "flatten": 0.65,                                  # photo textures pulled this far toward their mean colour
}
SKIP_OUTLINE = ("ground", "sky", "wall", "floor", "water", "tuft", "grass", "blade", "algae", "gas", "cloud",
                "plots", "hill", "treeline", "glass", "dust", "puff", "table_plank", "floor")
MAX_OUTLINE_POLYS = 60000
# colour management for flat toon colours: Standard keeps the palette as painted (AgX would grey it out)
TOON_LOOK = {"toon_room": True, "transform": "Standard", "look": "None", "exposure": 0.0, "saturation": 1.0, "contrast": 0.0}


def _cfg():
    return {**TOON, **(kit.LOOK.get("toon") or {})}


def _out(m):
    return next((n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)


def _is_special(m) -> bool:
    """Leave see-through, volume and non-Principled materials alone (glass, gas, glows, outlines)."""
    if not m or not m.use_nodes:
        return True
    out = _out(m)
    if out is None or out.inputs["Volume"].is_linked or not out.inputs["Surface"].is_linked:
        return True
    if getattr(m, "surface_render_method", "DITHERED") == "BLENDED":
        return True
    return out.inputs["Surface"].links[0].from_node.type != "BSDF_PRINCIPLED"


def _mixrgb(N, L, a, b, blend="MIX", fac=1.0):
    n = N.new("ShaderNodeMix")
    n.data_type, n.blend_type = "RGBA", blend
    if isinstance(fac, float):
        n.inputs["Factor"].default_value = fac
    else:
        L.new(fac, n.inputs["Factor"])
    for sock, v in ((n.inputs[6], a), (n.inputs[7], b)):
        if isinstance(v, tuple):
            sock.default_value = (*v[:3], 1)
        else:
            L.new(v, sock)
    return n.outputs[2]


_MEANS = {}


def _flatten_textures(nt, amount):
    """Pull every colour image texture toward its mean colour, right at the texture (before any recolouring)."""
    import numpy as np
    if not amount:
        return
    for n in list(nt.nodes):
        img = n.image if n.type == "TEX_IMAGE" else None
        if img is None or not img.colorspace_settings.name.lower().startswith("srgb"):
            continue
        if img.name not in _MEANS:
            px = np.empty(len(img.pixels), dtype=np.float32)
            img.pixels.foreach_get(px)
            _MEANS[img.name] = px.reshape(-1, 4)[::7, :3].mean(axis=0).tolist()
        links = list(n.outputs["Color"].links)
        if not links:
            continue
        flat = _mixrgb(nt.nodes, nt.links, n.outputs["Color"], tuple(_MEANS[img.name]), "MIX", float(amount))
        for lk in links:
            to = lk.to_socket
            nt.links.remove(lk)
            nt.links.new(flat, to)


def _band(N, L, shader_out, stops):
    """shader -> Shader to RGB -> grey -> constant ColorRamp with stops [(pos, value)]."""
    s2r = N.new("ShaderNodeShaderToRGB")
    L.new(shader_out, s2r.inputs[0])
    bw = N.new("ShaderNodeRGBToBW")
    L.new(s2r.outputs["Color"], bw.inputs[0])
    ramp = N.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.interpolation = "CONSTANT"
    while len(cr.elements) < len(stops):
        cr.elements.new(0.5)
    for el, (pos, v) in zip(cr.elements, stops):
        el.position, el.color = pos, (v, v, v, 1)
    L.new(bw.outputs[0], ramp.inputs["Fac"])
    return ramp.outputs["Color"]


def _toon_material(m, cfg, matte=False):
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    out = _out(m)
    b = out.inputs["Surface"].links[0].from_node
    base_in = b.inputs["Base Color"]
    if base_in.is_linked:
        base = base_in.links[0].from_socket
    else:
        rgb = N.new("ShaderNodeRGB")
        rgb.outputs[0].default_value = base_in.default_value[:]
        base = rgb.outputs[0]
    rough = b.inputs["Roughness"].default_value
    _flatten_textures(nt, cfg["flatten"])               # photo texture -> painted: only a hint of its grain
    hs = N.new("ShaderNodeHueSaturation")
    hs.inputs["Saturation"].default_value = cfg["saturation"]
    L.new(base, hs.inputs["Color"])
    base = hs.outputs["Color"]

    dif = N.new("ShaderNodeBsdfDiffuse")                 # light level of a white surface, cut into bands
    dif.inputs["Color"].default_value = (1, 1, 1, 1)
    fac = _band(N, L, dif.outputs[0], cfg["bands"])
    shade = _mixrgb(N, L, _mixrgb(N, L, base, tuple(cfg["shadow"]), "MULTIPLY"), tuple(cfg["shadow_floor"]), "ADD")
    col = _mixrgb(N, L, shade, base, "MIX", fac)

    hl = 0.0 if matte else cfg["highlight"] * max(0.0, 1.0 - rough / 0.6)
    if hl > 0.02:                                        # glossy band: a crisp spot on shiny things
        gl = N.new("ShaderNodeBsdfGlossy")
        gl.inputs["Roughness"].default_value = max(0.15, rough * 0.6)
        spot = _band(N, L, gl.outputs[0], [(0.0, 0.0), (0.75, hl)])
        col = _mixrgb(N, L, col, spot, "ADD")

    em = N.new("ShaderNodeEmission")
    L.new(col, em.inputs["Color"])
    for name, val in (("Base Color", (0, 0, 0, 1)), ("Specular IOR Level", 0.0), ("Coat Weight", 0.0),
                      ("Sheen Weight", 0.0), ("Metallic", 0.0), ("Roughness", 1.0)):
        sock = b.inputs.get(name)                        # Principled stays only for real.glow's emission
        if sock is None:
            continue
        for lk in list(sock.links):
            L.remove(lk)
        sock.default_value = val
    add = N.new("ShaderNodeAddShader")
    L.new(em.outputs[0], add.inputs[0])
    L.new(b.outputs[0], add.inputs[1])
    L.new(add.outputs[0], out.inputs["Surface"])


def _outline_mat(cfg):
    key = ("toon_outline", cfg["outline_color"])
    if key in kit._MATS:
        return kit._MATS[key]
    m = bpy.data.materials.new("toon_outline")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != "OUTPUT_MATERIAL":
            nt.nodes.remove(n)
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*kit.hex_rgb(cfg["outline_color"]), 1)
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    m.use_backface_culling = True
    kit._MATS[key] = m
    return m


def _skip(ob) -> bool:
    names, p = [ob.name.lower()], ob.parent
    while p is not None:
        names.append(p.name.lower())
        p = p.parent
    return any(k in n for n in names for k in SKIP_OUTLINE)


def _rest_scale(ob) -> float:
    """World scale of `ob` at full size: its largest keyed scale (it and its parents), so an object that pops in
    from scale 0 at frame 1 still gets an outline sized for its final look (dividing by ~0 made metre-thick hulls)."""
    total = 1.0
    o = ob
    while o is not None:
        best = max(o.scale)
        for fc in kit._fcurves(o):
            if fc.data_path == "scale":
                best = max([best] + [k.co[1] for k in fc.keyframe_points])
        total *= max(best, 1e-3)
        o = o.parent
    return total


def _outlines(cfg):
    mat = _outline_mat(cfg)
    for ob in list(bpy.context.scene.objects):
        if ob.type != "MESH" or not ob.data.polygons or len(ob.data.polygons) > MAX_OUTLINE_POLYS or _skip(ob):
            continue
        mats = [s.material for s in ob.material_slots if s.material]
        if not mats or any(getattr(m, "surface_render_method", "") == "BLENDED" or
                           (_out(m) and _out(m).inputs["Volume"].is_linked) for m in mats if m.use_nodes):
            continue
        sc = _rest_scale(ob)                            # not the current one: pop-ins start at scale ~0
        local = Vector(ob.bound_box[6]) - Vector(ob.bound_box[0])
        t = min(cfg["outline_max"], max(cfg["outline_min"], local.length * sc * cfg["outline"]))
        if ob.data.users > 1:
            ob.data = ob.data.copy()
        ob.data.materials.append(mat)
        sol = ob.modifiers.new("toon_outline", "SOLIDIFY")
        sol.thickness = t / sc                          # thickness is in local units
        sol.offset = 1.0
        sol.use_flip_normals = True
        sol.use_rim = False
        sol.use_even_offset = False         # even offset shoots huge spikes out of tiny/degenerate faces
        sol.material_offset = len(ob.data.materials) - 1
        sol.material_offset_rim = len(ob.data.materials) - 1



def _sky(cfg):
    w = bpy.context.scene.world
    if not w or not w.use_nodes:
        return
    nt = w.node_tree
    out = next((n for n in nt.nodes if n.type == "OUTPUT_WORLD"), None)
    if out is None or not out.inputs["Surface"].is_linked:
        return
    lighting = out.inputs["Surface"].links[0].from_socket
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    e0, e1 = ramp.color_ramp.elements
    e0.position, e0.color = 0.0, (*kit.hex_rgb(cfg["sky_horizon"]), 1)
    e1.position, e1.color = 0.55, (*kit.hex_rgb(cfg["sky_top"]), 1)
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    bg = nt.nodes.new("ShaderNodeBackground")
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(lighting, mix.inputs[1])
    nt.links.new(bg.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])


def apply():
    cfg = _cfg()
    _water(cfg)
    ground = {s.material for ob in bpy.context.scene.objects if ob.name.startswith(("ground", "hill"))
              for s in ob.material_slots}                # no glossy band on the land: it drew a pale wedge up front
    for m in list(bpy.data.materials):
        if m.name.startswith("toon_outline") or _is_special(m):
            continue
        try:
            _toon_material(m, cfg, m in ground)
        except Exception as e:                           # a material we can't read stays as it is
            print(f"[sm] toon: skipped material {m.name}: {e}", flush=True)
    _outlines(cfg)
    _sky(cfg)


# ---------------------------------------------------------------- toon set pieces (painted, not photo textures)
def painted_wood(color, grain="#000000", scale=9.0, along="X", lines=0.0, name="toon_wood"):
    """Principled material with painted wood grain: hard-edged darker streaks (wave bands) over `color`;
    lines > 0 adds dark plank seams every `lines` metres across the grain (floors). The toon pass shades it."""
    key = ("toon_wood", color, grain, scale, along, lines)
    if key in kit._MATS:
        return kit._MATS[key]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    stretch = {"X": (0.12, 1, 1), "Y": (1, 0.12, 1)}[along]          # long streaks along the plank
    mp.inputs["Scale"].default_value = stretch
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type, wave.bands_direction = "BANDS", "Y" if along == "X" else "X"
    wave.inputs["Scale"].default_value = scale
    wave.inputs["Distortion"].default_value = 6.0
    wave.inputs["Detail"].default_value = 1.5
    nt.links.new(mp.outputs["Vector"], wave.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.interpolation = "CONSTANT"
    dark = tuple(c * 0.86 for c in kit.hex_rgb(color))
    cr.elements[0].position, cr.elements[0].color = 0.0, (*kit.hex_rgb(color), 1)
    cr.elements[1].position, cr.elements[1].color = 0.82, (*dark, 1)
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    col = ramp.outputs["Color"]
    if lines:
        seam = nt.nodes.new("ShaderNodeTexWave")                       # plank seams: thin dark lines
        seam.wave_type, seam.wave_profile = "BANDS", "SAW"
        seam.bands_direction = "Y" if along == "X" else "X"
        seam.inputs["Scale"].default_value = 1.0 / lines
        nt.links.new(tc.outputs["Object"], seam.inputs["Vector"])
        sr = nt.nodes.new("ShaderNodeValToRGB")
        sr.color_ramp.interpolation = "CONSTANT"
        sr.color_ramp.elements[0].color = (*(c * 0.55 for c in kit.hex_rgb(color)), 1)
        sr.color_ramp.elements[1].position, sr.color_ramp.elements[1].color = 0.04, (1, 1, 1, 1)
        nt.links.new(seam.outputs["Fac"], sr.inputs["Fac"])
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
        mx.inputs["Factor"].default_value = 1.0
        nt.links.new(col, mx.inputs[6])
        nt.links.new(sr.outputs["Color"], mx.inputs[7])
        col = mx.outputs[2]
    nt.links.new(col, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.7
    kit._MATS[key] = m
    return m


def room(w, d, th, wall_color=None, top=None):
    """Toon table-top room: plank table (warm painted wood, small gaps between planks), flat painted walls with a
    skirting board, plank floor. Same footprint and table height as real.room.
    wall_color / top: hex colours of the walls / table top."""
    from real import paint, rbox
    kit.box((12, 12, 0.2), (0, 0, -0.1), painted_wood("#c99a6c", lines=0.28, scale=5.0), name="floor")
    wall = paint(wall_color or "#f0dcc0", 0.8, vary=0.04, bump=0.0)
    kit.box((12, 0.2, 4.5), (0, 3.5, 2.25), wall, name="wall_back")
    kit.box((0.2, 12, 4.5), (-4.0, 0, 2.25), wall, name="wall_left")
    trim = paint("#fbf4e8", 0.6, vary=0.0, bump=0.0)
    kit.box((12, 0.06, 0.14), (0, 3.37, 0.07), trim, name="wall_skirting")
    kit.box((0.06, 12, 0.14), (-3.87, 0, 0.07), trim, name="wall_skirting_l")
    n = max(3, round(d / 0.2))                                       # planks along X, gaps of 8 mm
    pw = d / n
    tones = ["#e7a96a", "#dfa062", "#ebb277"]
    if top:
        rgb = [int(top.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
        tones = ["#" + "".join(f"{min(255, round(c * f)):02x}" for c in rgb) for f in (1.0, 0.95, 1.04)]
    for i in range(n):
        y = -d / 2 + pw * (i + 0.5)
        rbox((w, pw - 0.004, 0.055), (0, y, th - 0.055), painted_wood(tones[i % 3], scale=8.0 + i),
             r=0.12, name=f"table_plank{i}")
    under = painted_wood("#c88a52", scale=6.0)
    for sx in (-1, 1):                                               # aprons + square legs
        kit.box((0.05, d - 0.2, 0.09), (sx * (w / 2 - 0.16), 0, th - 0.1), under, name="table_apron")
        for sy in (-1, 1):
            rbox((0.08, 0.08, th - 0.055), (sx * (w / 2 - 0.16), sy * (d / 2 - 0.14), 0), under, r=0.1,
                 name="table_leg")
    kit.box((w - 0.4, 0.05, 0.09), (0, d / 2 - 0.14, th - 0.1), under, name="table_apron")
    kit.box((w - 0.4, 0.05, 0.09), (0, -(d / 2 - 0.14), th - 0.1), under, name="table_apron")


def _water(cfg):
    """Water objects get a painted look: flat blue with hard-edged lighter ripple streaks."""
    m = bpy.data.materials.new("toon_water")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.6, 2.2, 1)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 1.4
    nz.inputs["Detail"].default_value = 1.0
    nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.interpolation = "CONSTANT"
    cr.elements[0].color = (*kit.hex_rgb(cfg["water"]), 1)
    cr.elements[1].position, cr.elements[1].color = 0.64, (*kit.hex_rgb(cfg["water_ripple"]), 1)
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.3
    for ob in bpy.context.scene.objects:
        if ob.type == "MESH" and ob.name.startswith("water") and ob.material_slots:
            for sl in ob.material_slots:
                sl.material = m
