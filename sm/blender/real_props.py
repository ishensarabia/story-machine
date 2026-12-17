"""Mid-poly props for the realistic explainer look (story "style": "real"). Smooth, rounded, stylised shapes with
soft-varied materials: the look of the viral explainer reels (not low-poly boxes, not high-poly scans).

Every builder takes the usual prop spec (pos [x, y(, z)], turn deg, scale) and returns (root, focus point).
Front faces -Y (toward a camera at -Y) like the rest of kit. Registered into kit.PROPS by build_scene.use_real()."""
import math
import random

import bpy
from mathutils import Vector

import kit
from real import blob, paint, pbr, rbox, tube, _mix, _variation


def _root(spec, name):
    p = kit._pos3(spec)
    g = kit.empty(name, p, spec.get("turn", 0))
    s = spec.get("scale", 1.0)
    g.scale = (s, s, s)
    return g, p, s


def patches(base: str, spot: str, scale: float = 1.4, cover: float = 0.45):
    """Two-colour hide (Holstein cow): soft-edged blotches of `spot` on `base`."""
    key = ("patches", base, spot, scale, cover)
    if key in kit._MATS:
        return kit._MATS[key]
    m = bpy.data.materials.new("hide")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = 1.5
    nz.inputs["Roughness"].default_value = 0.4
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 1 - cover - 0.02
    ramp.color_ramp.elements[1].position = 1 - cover + 0.02
    ramp.color_ramp.elements[0].color = (*kit.hex_rgb(base), 1)
    ramp.color_ramp.elements[1].color = (*kit.hex_rgb(spot), 1)
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(_mix(nt, ramp.outputs["Color"], _variation(nt, tc.outputs["Object"], 0.08, 3.0)),
                 b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.6
    if "Sheen Weight" in b.inputs:
        b.inputs["Sheen Weight"].default_value = 0.3
    m.diffuse_color = (*kit.hex_rgb(base), 1)
    kit._MATS[key] = m
    return m


def _eye(loc, r, parent):
    blob((r, r, r), loc, paint("#0c0a09", 0.08, vary=0, bump=0, coat=1.0), parent, name="eye")
    hl = Vector(loc) + Vector((-0.35 * r, -0.75 * r, 0.45 * r))           # catch-light
    blob((r * 0.22,) * 3, hl, paint("#ffffff", 0.3, vary=0, bump=0), parent, sub=1, name="glint")


# ---------------------------------------------------------------- animals
def cow(spec, parent=None):
    """Holstein dairy cow, ~1.55 m to the top of the head, 2.3 m long. color/spots override the hide."""
    g, p, s = _root(spec, "cow")
    hide = patches(spec.get("color", "#f1ede4"), spec.get("spots", "#1d1a18"), 1.1, 0.5)
    pink = paint("#d99a90", 0.5, vary=0.06)
    dark = paint("#2a2420", 0.45, vary=0.05)
    horn = paint("#e6dcc2", 0.4, vary=0.05)
    blob((0.48, 0.95, 0.46), (0, 0.1, 1.0), hide, g, name="body")
    blob((0.42, 0.55, 0.4), (0, 0.6, 1.06), hide, g, name="hips")
    blob((0.4, 0.5, 0.4), (0, -0.45, 1.0), hide, g, name="chest")
    blob((0.22, 0.32, 0.26), (0, -0.9, 1.14), hide, g, rot=(-35, 0, 0), name="neck")
    head = kit.empty("head", (0, -1.15, 1.25), 0, g)
    head.rotation_euler.x = math.radians(spec.get("head_tilt", -15))
    blob((0.18, 0.34, 0.2), (0, -0.08, 0), hide, head, name="skull")
    blob((0.15, 0.12, 0.12), (0, -0.36, -0.06), pink, head, name="muzzle")
    for sx in (-1, 1):
        blob((0.02, 0.012, 0.026), (sx * 0.065, -0.47, -0.04), dark, head, sub=1, name="nostril")
        _eye((sx * 0.14, -0.15, 0.07), 0.04, head)
        blob((0.15, 0.05, 0.07), (sx * 0.26, 0.04, 0.07), hide, head, rot=(0, sx * -20, sx * 25), name="ear")
        tube(0.035, 0.012, 0.16, (sx * 0.12, 0.02, 0.15), horn, head, rot=(0, sx * 35, 0), segs=8, name="horn")
    for sx in (-1, 1):
        for y in (-0.5, 0.68):
            tube(0.13, 0.085, 0.72, (sx * 0.26, y, 0.08), hide, g, segs=12, name="leg")
            tube(0.09, 0.095, 0.09, (sx * 0.26, y, 0.0), dark, g, segs=12, name="hoof")
    blob((0.18, 0.2, 0.12), (0, 0.55, 0.66), pink, g, name="udder")
    for sx in (-0.06, 0.06):
        tube(0.02, 0.014, 0.08, (sx, 0.55, 0.5), pink, g, segs=8, name="teat")
    tube(0.025, 0.018, 0.75, (0, 1.0, 1.25), hide, g, rot=(170, 0, 0), segs=8, name="tail")
    blob((0.05, 0.05, 0.1), (0, 1.12, 0.48), dark, g, sub=1, name="tuft")
    return g, p + _turned(spec, Vector((0, -0.6, 1.2)) * s)


def deer(spec, parent=None):
    """Wild deer, ~1.5 m to the top of the antlers, 1.6 m long, slim legs. antlers: false for a doe."""
    g, p, s = _root(spec, "deer")
    fur = paint(spec.get("color", "#9a6438"), 0.65, vary=0.1, sheen=0.4)
    pale = paint("#efe6d6", 0.6, vary=0.05, sheen=0.3)
    dark = paint("#241a14", 0.45, vary=0.04)
    horn = paint("#cdb48c", 0.45, vary=0.06)
    blob((0.26, 0.6, 0.28), (0, 0.05, 0.95), fur, g, name="body")
    blob((0.2, 0.45, 0.12), (0, 0.05, 0.74), pale, g, name="belly")
    blob((0.25, 0.32, 0.27), (0, 0.42, 0.98), fur, g, name="hips")
    blob((0.24, 0.3, 0.28), (0, -0.38, 1.0), fur, g, name="chest")
    blob((0.12, 0.13, 0.32), (0, -0.62, 1.3), fur, g, rot=(-28, 0, 0), name="neck")
    head = kit.empty("head", (0, -0.75, 1.55), 0, g)
    head.rotation_euler.x = math.radians(spec.get("head_tilt", -20))
    blob((0.11, 0.2, 0.12), (0, -0.06, 0), fur, head, name="skull")
    blob((0.065, 0.1, 0.07), (0, -0.25, -0.04), fur, head, name="snout")
    blob((0.035, 0.03, 0.03), (0, -0.345, -0.03), dark, head, sub=1, name="nose")
    blob((0.06, 0.05, 0.04), (0, -0.2, -0.09), pale, head, name="chin")
    for sx in (-1, 1):
        _eye((sx * 0.085, -0.1, 0.04), 0.028, head)
        blob((0.13, 0.035, 0.06), (sx * 0.15, 0.05, 0.1), fur, head, rot=(0, sx * -30, sx * 35), name="ear")
        if spec.get("antlers", True):
            ant = kit.empty("antler", (sx * 0.05, 0.02, 0.1), 0, head)
            ant.rotation_euler = (math.radians(-15), math.radians(sx * 25), 0)
            tube(0.02, 0.012, 0.28, (0, 0, 0), horn, ant, segs=8, name="beam")
            for z, ang in ((0.1, -40), (0.2, -35)):
                tube(0.012, 0.006, 0.12, (0, 0, z), horn, ant, rot=(ang, 0, 0), segs=6, name="tine")
    for sx in (-1, 1):
        for y, top in ((-0.38, 0.82), (0.45, 0.84)):
            tube(0.035, 0.075, top, (sx * 0.14, y, 0.06), fur, g, segs=10, name="leg")
            tube(0.04, 0.036, 0.06, (sx * 0.14, y, 0.0), dark, g, segs=10, name="hoof")
    blob((0.07, 0.06, 0.13), (0, 0.72, 1.05), pale, g, rot=(25, 0, 0), name="tail")
    return g, p + _turned(spec, Vector((0, -0.4, 1.05)) * s)


def _turned(spec, v):
    """Offset v (model axes) rotated by the prop's turn, so focus points follow a turned model."""
    from mathutils import Matrix
    return Matrix.Rotation(math.radians(spec.get("turn", 0)), 3, "Z") @ v


def chicken(spec, parent=None):
    """White hen, ~0.55 m tall (use scale for a giant one)."""
    g, p, s = _root(spec, "chicken")
    white = paint(spec.get("color", "#f4f0e8"), 0.7, vary=0.06, bump=0.3, sheen=0.4)
    red = paint("#d8322a", 0.5, vary=0.05)
    yellow = paint("#f0b030", 0.45, vary=0.05)
    blob((0.17, 0.22, 0.17), (0, 0.02, 0.26), white, g, name="body")
    blob((0.12, 0.14, 0.12), (0, 0.18, 0.36), white, g, rot=(-30, 0, 0), name="tail")
    blob((0.1, 0.1, 0.11), (0, -0.15, 0.44), white, g, name="head")
    blob((0.025, 0.05, 0.05), (0, -0.15, 0.56), red, g, name="comb")
    blob((0.02, 0.03, 0.035), (0, -0.24, 0.39), red, g, name="wattle")
    tube(0.025, 0.002, 0.07, (0, -0.24, 0.44), yellow, g, rot=(90, 0, 0), segs=8, name="beak")
    for sx in (-1, 1):
        _eye((sx * 0.07, -0.21, 0.47), 0.016, g)
        blob((0.04, 0.15, 0.1), (sx * 0.15, 0.04, 0.28), white, g, rot=(10, 0, 0), name="wing")
        tube(0.014, 0.012, 0.13, (sx * 0.06, 0.0, 0.0), yellow, g, segs=8, name="leg")
    return g, p + Vector((0, 0, 0.35 * s))


# ---------------------------------------------------------------- food
def plate(spec, parent=None):
    """White ceramic plate, 0.27 m across (top at ~2 cm)."""
    import bmesh
    g, p, s = _root(spec, "plate")
    bm = bmesh.new()                                  # lathe a real plate profile: foot, well, sloped rim, lip
    prof = [(0.0, 0.006), (0.085, 0.006), (0.09, 0.0), (0.096, 0.0), (0.1, 0.007), (0.132, 0.019), (0.136, 0.021),
            (0.133, 0.023), (0.1, 0.012), (0.09, 0.009), (0.0, 0.009)]
    verts = [bm.verts.new((r, 0, z)) for r, z in prof]
    edges = [bm.edges.new((a, b)) for a, b in zip(verts, verts[1:])]
    bmesh.ops.spin(bm, geom=verts + edges, cent=(0, 0, 0), axis=(0, 0, 1), angle=math.tau, steps=48)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    from real import smooth
    # off-white, satin glaze: #efece5 + coat blew out to pure white under the window light (user, 2026-12-11)
    mat = paint("#c6c1b7", 0.62, vary=0.03, bump=0.0)
    b = mat.node_tree.nodes.get("Principled BSDF")
    if "Specular IOR Level" in b.inputs:
        b.inputs["Specular IOR Level"].default_value = 0.25
    smooth(kit._obj_from_bm("plate", bm, mat, (0, 0, 0), g))
    return g, p + Vector((0, 0, 0.012 * s))


def burger(spec, parent=None):
    """Burger, 0.14 m across. patty: beef | bean (green-brown veggie patty)."""
    g, p, s = _root(spec, "burger")
    bun = paint("#c9822f", 0.45, vary=0.12, bump=0.2)
    bun_in = paint("#efd3a0", 0.8, vary=0.05)
    sesame = paint("#f6ecd0", 0.5, vary=0)
    meat = paint("#5a2f1c" if spec.get("patty", "beef") == "beef" else "#6b6a2e", 0.7, vary=0.2, bump=0.8, scale=12)
    z = 0.0
    for name, h, mat, r in (("bun_bottom", 0.025, bun_in, 0.065), ("patty", 0.022, meat, 0.068),
                            ("cheese", 0.004, paint("#f2b72a", 0.35, vary=0.05), 0.07),
                            ("tomato", 0.008, paint("#d33a2a", 0.25, vary=0.08), 0.058),
                            ("lettuce", 0.008, paint("#5fae3a", 0.5, vary=0.15, bump=0.3), 0.072)):
        ob = tube(r, r * 0.98, h, (0, 0, z), mat, g, segs=32, name=name)
        if name in ("patty", "bun_bottom"):
            bev = ob.modifiers.new("round", "BEVEL")
            bev.width, bev.segments = h * 0.35, 3
        z += h
    blob((0.068, 0.068, 0.045), (0, 0, z), bun, g, name="bun_top")
    rng = random.Random(3)
    for _ in range(14):
        a, r = rng.random() * math.tau, rng.uniform(0.01, 0.05)
        zz = z + 0.045 * math.sqrt(max(0, 1 - (r / 0.068) ** 2))
        blob((0.004, 0.0025, 0.0018), (math.cos(a) * r, math.sin(a) * r, zz), sesame, g,
             rot=(0, 0, math.degrees(a)), sub=1, name="seed")
    return g, p + Vector((0, 0, 0.06 * s))


def beans(spec, parent=None):
    """Bowl of beans (0.16 m across)."""
    g, p, s = _root(spec, "beans")
    tube(0.05, 0.08, 0.06, (0, 0, 0), paint(spec.get("color", "#2f6fa3"), 0.2, vary=0.03, bump=0, coat=0.5), g,
         segs=32, name="bowl")
    tube(0.074, 0.074, 0.005, (0, 0, 0.05), paint("#b8481e", 0.3, vary=0.1), g, segs=32, name="sauce")
    bean = paint("#c8622a", 0.3, vary=0.15, coat=0.4)
    rng = random.Random(5)
    for _ in range(28):
        a, r = rng.random() * math.tau, rng.uniform(0, 0.062)
        blob((0.009, 0.006, 0.005), (math.cos(a) * r, math.sin(a) * r, 0.057), bean, g,
             rot=(0, 0, rng.uniform(0, 180)), sub=1, name="bean")
    return g, p + Vector((0, 0, 0.05 * s))


def peas(spec, parent=None):
    """Small bowl of green peas."""
    g, p, s = _root(spec, "peas")
    tube(0.04, 0.065, 0.05, (0, 0, 0), paint("#f2efe6", 0.2, vary=0.02, bump=0, coat=0.5), g, segs=32, name="bowl")
    pea = paint("#6cbf3a", 0.35, vary=0.12, coat=0.3)
    rng = random.Random(8)
    for _ in range(36):
        a, r = rng.random() * math.tau, rng.uniform(0, 0.05)
        blob((0.008,) * 3, (math.cos(a) * r, math.sin(a) * r, 0.05 + rng.uniform(0, 0.01)), pea, g, sub=1,
             name="pea")
    return g, p + Vector((0, 0, 0.05 * s))


def _bowl(g, color="#f2efe6", r_top=0.075, r_bot=0.045, h=0.055):
    """Glazed bowl; returns the z of its contents' surface."""
    tube(r_bot, r_top, h, (0, 0, 0), paint(color, 0.2, vary=0.02, bump=0, coat=0.5), g, segs=32, name="bowl")
    return h * 0.92


def _scatter(g, rng, n, radius, z, size, mat, jitter=0.012, sub=1, name="bit"):
    """n small ellipsoids heaped in a disc of `radius` (higher in the middle), random yaw."""
    for _ in range(n):
        a, r = rng.random() * math.tau, radius * math.sqrt(rng.random())
        heap = jitter * (1 - (r / radius) ** 2) + rng.uniform(0, jitter * 0.4)
        blob(size, (math.cos(a) * r, math.sin(a) * r, z + heap), mat, g,
             rot=(rng.uniform(-20, 20), rng.uniform(-20, 20), rng.uniform(0, 180)), sub=sub, name=name)


def steak(spec, parent=None):
    """Steak, 0.19 m long, ~3 cm thick. cooked: true (default) = seared with grill marks, false = raw red."""
    g, p, s = _root(spec, "steak")
    cooked = spec.get("cooked", True)
    meat = paint("#4a2414" if cooked else "#b4323a", 0.5, vary=0.3 if cooked else 0.18, bump=0.9, scale=18)
    fat = paint("#c9a273" if cooked else "#f0e2d4", 0.5, vary=0.08, bump=0.3)
    blob((0.1, 0.07, 0.016), (0.008, 0.012, 0.014), fat, g, name="fat")
    blob((0.095, 0.066, 0.017), (0, 0, 0.016), meat, g, name="meat")
    return g, p + Vector((0, 0, 0.02 * s))


def lentils(spec, parent=None):
    """Bowl of cooked lentils (0.15 m across). color: lentil colour (default brown-green)."""
    g, p, s = _root(spec, "lentils")
    z = _bowl(g, spec.get("bowl", "#e9e4d8"))
    tube(0.071, 0.071, 0.004, (0, 0, z - 0.004), paint("#6e5a32", 0.6, vary=0.1), g, segs=32, name="bed")
    _scatter(g, random.Random(11), 170, 0.066, z, (0.0045, 0.0045, 0.0018),
             paint(spec.get("color", "#6a4422"), 0.4, vary=0.3, coat=0.3), jitter=0.01, name="lentil")
    return g, p + Vector((0, 0, 0.05 * s))


def tofu(spec, parent=None):
    """Firm tofu: a cut block and cubes on a small dark slate (0.18 m)."""
    g, p, s = _root(spec, "tofu")
    rbox((0.18, 0.12, 0.008), (0, 0, 0), paint("#2b2b2e", 0.5, vary=0.05, bump=0.2), g, r=0.3, name="slate")
    bean = paint(spec.get("color", "#efe4c8"), 0.75, vary=0.06, bump=0.5, scale=20, sheen=0.2)
    rbox((0.085, 0.06, 0.04), (-0.03, 0.01, 0.008), bean, g, r=0.08, name="block")
    for x, y, t in ((0.04, -0.02, 10), (0.065, 0.025, -15), (0.03, 0.035, 35)):
        rbox((0.025, 0.025, 0.025), (x, y, 0.008), bean, g, rot=(0, 0, t), r=0.1, name="cube")
    return g, p + Vector((0, 0, 0.03 * s))


def nuts(spec, parent=None):
    """Bowl of nuts (0.15 m). kind: walnut (default) | almond | mixed."""
    g, p, s = _root(spec, "nuts")
    z = _bowl(g, spec.get("bowl", "#7a5638"), r_top=0.07)
    kind = spec.get("kind", "walnut")
    rng = random.Random(13)
    walnut = paint("#b0773e", 0.65, vary=0.2, bump=1.0, scale=40)
    almond = paint("#9a5a30", 0.55, vary=0.15, bump=0.6, scale=30)
    for i in range(26):
        a, r = rng.random() * math.tau, 0.055 * math.sqrt(rng.random())
        loc = (math.cos(a) * r, math.sin(a) * r, z + 0.014 * (1 - (r / 0.055) ** 2) + 0.004)
        rot = (rng.uniform(-25, 25), rng.uniform(-25, 25), rng.uniform(0, 180))
        if kind == "almond" or (kind == "mixed" and i % 2):
            blob((0.013, 0.008, 0.006), loc, almond, g, rot=rot, name="almond")
        else:
            blob((0.014, 0.011, 0.008), loc, walnut, g, rot=rot, name="walnut")
    return g, p + Vector((0, 0, 0.05 * s))


def greens(spec, parent=None):
    """Leafy greens, ~0.16 m across. kind: spinach (loose leaf pile, default) | broccoli (three florets) | kale."""
    g, p, s = _root(spec, "greens")
    kind = spec.get("kind", "spinach")
    rng = random.Random(17)
    if kind == "broccoli":
        stem = paint("#8fb85a", 0.5, vary=0.1)
        head = paint("#2f6b2a", 0.7, vary=0.2, bump=1.0, scale=45)
        for x, y, t in ((-0.035, 0, 20), (0.04, 0.01, -15), (0, -0.035, 5)):
            tube(0.012, 0.009, 0.06, (x, y, 0.012), stem, g, rot=(70, 0, t), segs=10, name="stem")
            ty = y - 0.058 * math.cos(math.radians(t))   # stem tip: rot x 70 tips +Z toward -Y, then yaw t
            tx = x + 0.058 * math.sin(math.radians(t))
            for _ in range(7):
                blob((0.017, 0.017, 0.014), (tx + rng.uniform(-0.014, 0.014), ty + rng.uniform(-0.014, 0.014),
                     0.042 + rng.uniform(-0.004, 0.008)), head, g, name="floret")
        return g, p + Vector((0, 0, 0.035 * s))
    leaf = paint("#24561f" if kind == "kale" else "#2f6a24", 0.45, vary=0.22, bump=0.8 if kind == "kale" else 0.35,
                 coat=0.2, scale=25)
    for i in range(22):
        a, r = rng.random() * math.tau, 0.06 * math.sqrt(rng.random())
        blob((0.035, 0.022, 0.004), (math.cos(a) * r, math.sin(a) * r, 0.006 + 0.03 * (1 - (r / 0.06) ** 2)
             + rng.uniform(0, 0.006)), leaf, g, rot=(rng.uniform(-35, 35), rng.uniform(-35, 35), rng.uniform(0, 180)),
             name="leaf")
    return g, p + Vector((0, 0, 0.03 * s))


def _half_sphere(r, loc, mat, parent, name):
    """Lower half of a sphere (cut face up, flat top at loc z + r)."""
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=r)
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    cut = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, 0), plane_no=(0, 0, 1), clear_outer=True)
    edges = [e for e in cut["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
    bmesh.ops.holes_fill(bm, edges=edges)
    from real import smooth
    ob = smooth(kit._obj_from_bm(name, bm, mat, (loc[0], loc[1], loc[2] + r), parent))
    for poly in ob.data.polygons:                      # the flat cut face stays flat-shaded
        if poly.normal.z > 0.99:
            poly.use_smooth = False
    return ob


def orange(spec, parent=None):
    """Orange (7.5 cm), plus a half with the cut side up when cut: true (default)."""
    g, p, s = _root(spec, "orange")
    peel = paint("#f08a1c", 0.45, vary=0.1, bump=0.9, scale=90, coat=0.2)
    r = 0.038
    blob((r, r, r * 0.95), (-0.03, 0.02, r * 0.95), peel, g, name="orange")
    blob((0.004, 0.004, 0.003), (-0.03, 0.02, r * 1.9), paint("#4a5a22", 0.6), g, sub=1, name="stalk")
    if spec.get("cut", True):
        _half_sphere(r, (0.05, -0.02, 0), peel, g, "half")
        flesh = paint("#f7a53a", 0.3, vary=0.12, bump=0.6, scale=60, coat=0.5)
        tube(r * 0.9, r * 0.9, 0.0015, (0.05, -0.02, r), flesh, g, segs=32, name="flesh")
        pith = paint("#fbe8c8", 0.6, vary=0)
        for k in range(10):
            rbox((r * 0.82, 0.0012, 0.0008), (0.05, -0.02, r + 0.0012), pith, g,
                 rot=(0, 0, k * 18), r=0.3, name="segment")
    return g, p + Vector((0, 0, 0.035 * s))


def glass(spec, parent=None):
    """Glass of (plant) milk, 0.14 m tall. drink: colour of the drink (default soy milk #f2ead8)."""
    g, p, s = _root(spec, "glass")
    tube(0.036, 0.04, 0.115, (0, 0, 0.004), paint(spec.get("drink", "#f2ead8"), 0.35, vary=0.03, bump=0, coat=0.3),
         g, segs=32, name="drink")
    tube(0.038, 0.043, 0.14, (0, 0, 0), kit.glass_mat("#e8f0f2", 0.18), g, segs=32, name="glass")
    return g, p + Vector((0, 0, 0.07 * s))


def pills(spec, parent=None):
    """Supplement bottle (0.1 m tall) with capsules spilled in front. color: capsule colour; bottle: false hides it."""
    g, p, s = _root(spec, "pills")
    if spec.get("bottle", True):
        tube(0.03, 0.03, 0.085, (0, 0.02, 0), paint(spec.get("bottle_color", "#7a3d12"), 0.15, vary=0.02, bump=0,
             coat=0.8), g, segs=32, name="bottle")
        tube(0.032, 0.032, 0.022, (0, 0.02, 0.085), paint("#f4f1ea", 0.4, vary=0.02, bump=0.1), g, segs=32, name="cap")
        rbox((0.036, 0.002, 0.028), (0, 0.02 - 0.0302, 0.03), paint("#f4f1ea", 0.6, vary=0), g, r=0.1, name="label")
    cap = paint(spec.get("color", "#d8312a"), 0.25, vary=0.05, bump=0, coat=0.6)
    rng = random.Random(19)
    for _ in range(spec.get("count", 6)):
        blob((0.011, 0.0045, 0.0045), (rng.uniform(-0.05, 0.05), rng.uniform(-0.06, -0.03), 0.0045), cap, g,
             rot=(0, 0, rng.uniform(0, 180)), name="capsule")
    return g, p + Vector((0, 0, 0.05 * s))


def fish(spec, parent=None):
    """Fish seen side-on (length along X, head at -X), 0.4 m long, centre 0.15 m above pos. Set pos z to about
    -0.15 * scale to have it swim half-submerged at a water_surface. tilt: degrees nose-up (a leap)."""
    g, p, s = _root(spec, "fish")
    g.rotation_euler.y = math.radians(spec.get("tilt", 0))
    body = paint(spec.get("color", "#9fb2ae"), 0.25, vary=0.1, bump=0.15, coat=0.7, metal=0.35)
    back = paint(spec.get("back", "#3f5c58"), 0.3, vary=0.12, bump=0.2, coat=0.6, metal=0.2)
    belly = paint("#eceee8", 0.3, vary=0.04, coat=0.6)
    fin = paint(spec.get("fin", "#5d7470"), 0.45, vary=0.1)
    z = 0.15
    blob((0.15, 0.042, 0.062), (-0.03, 0, z), body, g, name="body")
    blob((0.13, 0.034, 0.03), (-0.02, 0, z + 0.03), back, g, name="back")
    blob((0.12, 0.035, 0.028), (-0.04, 0, z - 0.03), belly, g, name="belly")
    blob((0.085, 0.022, 0.032), (0.1, 0, z + 0.003), body, g, name="tail_stalk")
    for sz in (-1, 1):                                                       # forked tail
        blob((0.055, 0.006, 0.02), (0.18, 0, z + sz * 0.026), fin, g, rot=(0, sz * 40, 0), name="tail")
    blob((0.045, 0.005, 0.024), (-0.01, 0, z + 0.07), fin, g, rot=(0, -25, 0), name="dorsal")
    blob((0.03, 0.004, 0.014), (0.07, 0, z - 0.045), fin, g, rot=(0, 25, 0), name="anal_fin")
    blob((0.006, 0.02, 0.004), (-0.172, 0, z - 0.014), paint("#2b2420", 0.5), g, sub=1, name="mouth")
    for sy in (-1, 1):
        _eye((-0.13, sy * 0.03, z + 0.015), 0.011, g)
        blob((0.028, 0.004, 0.012), (-0.08, sy * 0.042, z - 0.02), fin, g, rot=(0, 30, sy * 15), name="pectoral")
    return g, p + Vector((0, 0, z * s))


# ---------------------------------------------------------------- gas, smoke, data objects
def cloud(spec, parent=None):
    """Soft gas cloud (burped methane, exhaust). size (m across), color, alpha (see-through, default 0.85)."""
    g, p, s = _root(spec, "cloud")
    size = spec.get("size", 1.0)
    m = paint(spec.get("color", "#b9c79a"), 0.9, vary=0.15, bump=0.0)
    alpha = spec.get("alpha", 0.85)
    if alpha < 1:
        m = m.copy()
        m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = alpha
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "BLENDED"
    rng = random.Random(spec.get("seed", 2))
    for _ in range(7):
        r = size * rng.uniform(0.22, 0.36)
        off = Vector((rng.uniform(-0.35, 0.35) * size, rng.uniform(-0.15, 0.15) * size, rng.uniform(-0.1, 0.25) * size))
        blob((r, r, r * 0.85), off + Vector((0, 0, size * 0.3)), m, g, name="puff")
    return g, p + Vector((0, 0, size * 0.35 * s))


def _gas_mat(color, glow_color, name):
    """Volumetric smoke: noisy density inside a unit sphere (soft edge), tint + optional glow. The density and glow
    multipliers sit on Math nodes named 'amt' / 'glow' so each puff can fade in/out on its own."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    out = nt.nodes["Material Output"]
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (*kit.hex_rgb(color), 1)
    vol.inputs["Emission Color"].default_value = (*kit.hex_rgb(glow_color), 1)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 2.2
    nz.inputs["Detail"].default_value = 5.0
    nz.inputs["Roughness"].default_value = 0.6
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    shape = nt.nodes.new("ShaderNodeMapRange")                 # wispy: only the denser half of the noise
    shape.inputs["From Min"].default_value, shape.inputs["From Max"].default_value = 0.42, 0.72
    nt.links.new(nz.outputs["Fac"], shape.inputs["Value"])
    ln = nt.nodes.new("ShaderNodeVectorMath")
    ln.operation = "LENGTH"
    nt.links.new(tc.outputs["Object"], ln.inputs[0])
    edge = nt.nodes.new("ShaderNodeMapRange")                  # 1 in the middle -> 0 at the sphere's skin
    edge.inputs["From Min"].default_value, edge.inputs["From Max"].default_value = 1.0, 0.35
    nt.links.new(ln.outputs["Value"], edge.inputs["Value"])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    nt.links.new(shape.outputs["Result"], mul.inputs[0])
    nt.links.new(edge.outputs["Result"], mul.inputs[1])
    amt = nt.nodes.new("ShaderNodeMath")
    amt.name, amt.operation = "amt", "MULTIPLY"
    amt.inputs[1].default_value = 6.0
    nt.links.new(mul.outputs[0], amt.inputs[0])
    nt.links.new(amt.outputs[0], vol.inputs["Density"])
    gl = nt.nodes.new("ShaderNodeMath")
    gl.name, gl.operation = "glow", "MULTIPLY"
    gl.inputs[1].default_value = 0.0
    nt.links.new(mul.outputs[0], gl.inputs[0])
    nt.links.new(gl.outputs[0], vol.inputs["Emission Strength"])
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    return m


def gas(spec, parent=None):
    """Volumetric gas puffs (burps, exhaust, steam) pushed out of `pos`, drifting along `dir` (m/s, default up),
    swelling to `size` m and fading over `life` s. bursts: [s, ...] (each fires `per` puffs) or rate: puffs/s from
    `at` to the shot end. color (smoke tint), density (default 6), glow_at (s): the gas starts glowing glow_color
    (heat) to `glow` strength. Stills show a trail of puffs at different ages."""
    g, p, s = _root(spec, "gas")
    F = kit.FPS
    rng = random.Random(spec.get("seed", 1))
    d = Vector(spec.get("dir", [0, 0, 0.8]))
    life = spec.get("life", 2.2)
    size = spec.get("size", 0.6)
    if spec.get("bursts"):
        births = [b + k * 0.06 for b in spec["bursts"] for k in range(spec.get("per", 3))]
    else:
        t0, rate = spec.get("at", 0.0), spec.get("rate", 4.0)
        births = [t0 + i / rate for i in range(int(max(0, kit.FRAMES / F - t0) * rate) + 1)]
    if kit.STILL:                                           # a frozen trail: puffs at spread-out ages
        births = [-life * k / 7 for k in range(7)]
    glow_at, glow = spec.get("glow_at"), spec.get("glow", 3.0)
    base = _gas_mat(spec.get("color", "#c9d6a3"), spec.get("glow_color", "#ff7a1a"), "gas")
    base.node_tree.nodes["amt"].inputs[1].default_value = spec.get("density", 6.0)
    import bmesh
    for i, b in enumerate(births):
        m = base.copy()
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        ob = kit._obj_from_bm("puff", bm, m, (0, 0, 0), g)
        wob = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.3, 0.3))) * 0.25
        spin = rng.uniform(0, 6.28)
        amt, gl = m.node_tree.nodes["amt"].inputs[1], m.node_tree.nodes["glow"].inputs[1]
        dens = amt.default_value

        def place(age):                                     # age in s since birth
            k = max(0.0, age) / life
            ob.location = d * age + wob * age * 1.5 + Vector((0, 0, 0.1 * age * age))
            r = size * (0.18 + 0.82 * (1 - (1 - min(k, 1)) ** 2))
            ob.scale = (r, r, r * 0.85)
            ob.rotation_euler.z = spin + age * 0.6
            return k

        if kit.STILL:
            k = place(-b)
            amt.default_value = dens * max(0.0, 1 - k) ** 0.7
            gl.default_value = glow if glow_at is not None else 0.0
            continue
        fb = int(b * F) + 1
        for f in [1] + list(range(max(1, fb), min(kit.FRAMES, int((b + life) * F) + 2) + 1, 3)):
            age = (f - 1) / F - b
            k = place(age)
            for path in ("location", "scale", "rotation_euler"):
                ob.keyframe_insert(path, frame=f)
            fade = 0.0 if age <= 0 or k >= 1 else min(1.0, age / 0.18) * (1 - k) ** 0.8
            amt.default_value = dens * fade
            amt.keyframe_insert("default_value", frame=f)
            g_on = glow if glow_at is not None and (f - 1) / F >= glow_at else 0.0
            gl.default_value = g_on
            gl.keyframe_insert("default_value", frame=f)
    return g, p + Vector((0, 0, size))


def co2_block(spec, parent=None):
    """Tower of dark smoky cubes = an amount of CO2 (one cube each). count, size (m), cols (cubes per side of a
    layer, default 1). build: seconds over which the cubes pop in one by one, starting at `at`."""
    g, p, s = _root(spec, "co2")
    n, size = int(spec.get("count", 10)), spec.get("size", 0.12)
    cols = int(spec.get("cols", 1))
    m = paint(spec.get("color", "#4a4d52"), 0.85, vary=0.2, bump=0.4)
    gap = size * 1.08
    for i in range(n):
        layer, k = divmod(i, cols * cols)
        cx, cy = divmod(k, cols)
        ob = rbox((size, size, size), ((cx - (cols - 1) / 2) * gap, (cy - (cols - 1) / 2) * gap,
                                       layer * gap + size / 2), m, g, r=0.18, name="cube")
        if spec.get("build") and not kit.STILL:
            f0 = int((spec.get("at", 0) + spec["build"] * i / max(1, n)) * kit.FPS) + 1
            for f, v in ((1, 1e-3), (f0, 1e-3), (f0 + 4, 1.15), (f0 + 7, 1.0)):
                ob.scale = (v, v, v)
                ob.keyframe_insert("scale", frame=f)
    h = math.ceil(n / (cols * cols)) * gap
    return g, p + Vector((0, 0, h * 0.5 * s))


def pointer(spec, parent=None):
    """Glossy red marker arrow pointing down at a spot, bobbing. pos = where the tip points."""
    g, p, s = _root(spec, "pointer")
    m = paint(spec.get("color", "#ff4a2a"), 0.3, vary=0.05, bump=0, coat=0.6)
    inner = kit.empty("in", (0, 0, 0), 0, g)
    tube(0.18, 0.0, 0.3, (0, 0, 0.3), m, inner, rot=(180, 0, 0), segs=24, name="head")
    tube(0.08, 0.08, 0.45, (0, 0, 0.3), m, inner, segs=24, name="shaft")
    if not kit.STILL:
        for f, z in ((1, 0.0), (kit.FPS // 2 + 1, 0.12), (kit.FPS + 1, 0.0)):
            inner.location.z = z
            inner.keyframe_insert("location", index=2, frame=f)
        kit._loop(inner, "location")
    return g, p + Vector((0, 0, 0.4 * s))


# ---------------------------------------------------------------- vehicles (mid-poly, rounded)
def car(spec, parent=None):
    """Small hatchback, 3.6 m long, faces -Y."""
    g, p, s = _root(spec, "car")
    body = paint(spec.get("color", "#c8312b"), 0.25, vary=0.04, bump=0, coat=1.0)
    glass = paint("#1c2730", 0.05, vary=0, bump=0, coat=1.0)
    tyre = paint("#1b1b1b", 0.8, vary=0.05)
    rim = paint("#c9ccd0", 0.25, vary=0, bump=0)
    rbox((1.7, 3.6, 0.65), (0, 0, 0.32), body, g, r=0.3, name="lower")
    rbox((1.5, 2.1, 0.6), (0, 0.35, 0.85), body, g, r=0.35, name="cabin")
    rbox((1.52, 1.9, 0.44), (0, 0.35, 0.9), glass, g, r=0.4, name="windows")
    for sx in (-1, 1):
        for y in (-1.15, 1.2):
            tube(0.33, 0.33, 0.24, (sx * 0.78, y, 0.33), tyre, g, rot=(0, 90 * sx, 0), segs=24, name="tyre")
            tube(0.2, 0.2, 0.25, (sx * 0.78, y, 0.33), rim, g, rot=(0, 90 * sx, 0), segs=16, name="rim")
        blob((0.14, 0.04, 0.08), (sx * 0.55, -1.8, 0.62), paint("#fff6d8", 0.1, vary=0, bump=0), g, name="lamp")
    return g, p + Vector((0, 0, 0.7 * s))


def plane(spec, parent=None):
    """Airliner, 9 m model (use scale), nose to -Y."""
    g, p, s = _root(spec, "plane")
    white = paint("#f2f4f6", 0.3, vary=0.03, bump=0, coat=0.5)
    blue = paint(spec.get("color", "#2b5fa8"), 0.3, vary=0.03, bump=0)
    blob((0.55, 4.5, 0.6), (0, 0, 1.0), white, g, name="fuselage")
    rbox((9.0, 1.4, 0.12), (0, 0.3, 0.8), white, g, r=0.4, name="wings")
    rbox((3.2, 0.8, 0.1), (0, 3.9, 1.3), white, g, r=0.4, name="tailplane")
    rbox((0.12, 1.1, 1.6), (0, 3.9, 2.0), blue, g, rot=(-20, 0, 0), r=0.4, name="fin")
    for sx in (-1, 1):
        tube(0.28, 0.25, 1.1, (sx * 2.0, -0.6, 0.55), blue, g, rot=(-90, 0, 0), segs=20, name="engine")
    blob((0.5, 0.6, 0.25), (0, -3.6, 1.3), paint("#1c2730", 0.05, vary=0, bump=0, coat=1), g, name="cockpit")
    return g, p + Vector((0, 0, 1.0 * s))


def ship(spec, parent=None):
    """Container ship, 12 m model, bow to -Y."""
    g, p, s = _root(spec, "ship")
    blob((1.6, 6.0, 0.9), (0, 0, 0.9), paint(spec.get("color", "#26323f"), 0.4, vary=0.06), g, name="hull")
    rbox((3.0, 11.0, 0.5), (0, 0.2, 0.35), paint("#a3322a", 0.5, vary=0.06), g, r=0.4, name="waterline")
    rbox((2.6, 1.6, 2.2), (0, 4.2, 1.6), paint("#eef0f2", 0.4, vary=0.03), g, r=0.15, name="bridge")
    cols = ["#c0392b", "#2e86c1", "#e67e22", "#27ae60", "#8e44ad"]
    rng = random.Random(4)
    for i in range(5):
        for j in range(2):
            rbox((1.2, 1.4, 0.7), ((j - 0.5) * 1.3, -3.2 + i * 1.5, 1.85), paint(rng.choice(cols), 0.6, vary=0.08),
                 g, r=0.05, name="box")
    return g, p + Vector((0, 0, 1.5 * s))


def balance(spec, parent=None):
    """Big balance scale: pans 3 m apart, pan tops at 1.25 m (when level). tilt (deg, + = left side down)."""
    g, p, s = _root(spec, "balance")
    metal = paint(spec.get("color", "#d8b25a"), 0.3, vary=0.05, bump=0.05, metal=1.0)
    tube(0.5, 0.45, 0.12, (0, 0, 0), metal, g, segs=32, name="base")
    tube(0.07, 0.07, 2.2, (0, 0, 0.1), metal, g, segs=16, name="post")
    beam = kit.empty("beam", (0, 0, 2.3), 0, g)
    beam.rotation_euler.y = math.radians(-spec.get("tilt", 0))
    rbox((3.2, 0.12, 0.12), (0, 0, 0), metal, beam, r=0.4, name="bar")
    for sx in (-1, 1):
        tube(0.015, 0.015, 1.0, (sx * 1.5, 0, -1.0), metal, beam, segs=8, name="chain")
        tube(0.55, 0.6, 0.06, (sx * 1.5, 0, -1.05), metal, beam, segs=32, name="pan")
    load = spec.get("load")
    if load:
        # a ball that drops INTO one pan, then the beam tips toward it: "side" +1 = right pan, -1 = left,
        # "radius", "color", "at" (s), "height" (drop m), "tilt" (deg the beam ends up tipped), "dur" (s)
        import real
        side, r = load.get("side", 1), load.get("radius", 0.3)
        ball = blob((r, r, r), (side * 1.5, 0, -1.05 + 0.03 + r),
                    paint(load.get("color", "#d62828"), 0.4, vary=0.02, bump=0.0), beam, name="load")
        rest = ball.location.z
        end = math.radians(side * load.get("tilt", 14))      # rotation_euler.y > 0 sinks the right pan
        if kit.STILL:
            beam.rotation_euler.y = end
        else:
            F = kit.FPS
            f0, fd = max(2, int(load.get("at", 0.8) * F) + 1), max(2, int(load.get("dur", 0.45) * F))
            lvl = beam.rotation_euler.y
            real._key(ball, "scale", 1, (1e-3,) * 3)
            real._key(ball, "scale", f0 - 1, (1e-3,) * 3)
            real._key(ball, "scale", f0, (1, 1, 1))
            real._key(ball, "location", f0, rest + load.get("height", 2.5), index=2)
            real._key(ball, "location", f0 + fd, rest, index=2)
            real._interp(ball, "location", "QUAD", "EASE_IN")
            real._key(beam, "rotation_euler", 1, lvl, index=1)
            real._key(beam, "rotation_euler", f0 + fd, lvl, index=1)
            real._key(beam, "rotation_euler", f0 + fd + int(0.7 * F), end, index=1)
            real._interp(beam, "rotation_euler", "BACK", "EASE_OUT")
    return g, p + Vector((0, 0, 1.6 * s))


def plots(spec, parent=None):
    """Patchwork of farm plots: n x n squares of `size` m; the first `share` (0..1) are pasture (grass), the rest
    crop soil. glow: the pasture squares get the orange highlight from `glow` seconds."""
    g, p, s = _root(spec, "plots")
    n, size = int(spec.get("n", 5)), spec.get("size", 2.0)
    k = round(spec.get("share", 0.77) * n * n)
    pasture = pbr("grass", "#e4f5c4", tile=1.0, vary=0.2)
    crops = pbr("soil", tile=1.0)
    pas = kit.empty("pasture", (0, 0, 0), 0, g)
    order = list(range(n * n))
    random.Random(spec.get("seed", 2)).shuffle(order)
    for idx, i in enumerate(order):
        r, c = divmod(i, n)
        rbox((size * 0.94, size * 0.94, 0.12), ((c - (n - 1) / 2) * size, (r - (n - 1) / 2) * size, 0.06),
             pasture if idx < k else crops, pas if idx < k else g, r=0.1, name="plot")
    if spec.get("glow") is not None:
        import real
        real.glow(pas, 1 if kit.STILL else int(spec["glow"] * kit.FPS) + 1, 0)
    return g, p + Vector((0, 0, 0.2 * s))


def _clear_tufts(g, hx, hy):
    """Delete grass blades (set's 'tufts' meshes) standing inside g's local rectangle |x| < hx, |y| < hy."""
    import bmesh
    bpy.context.view_layer.update()
    inv = g.matrix_world.inverted()
    for ob in [o for o in bpy.data.objects if o.name.startswith("tufts") and o.type == "MESH"]:
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        mw = inv @ ob.matrix_world
        doomed = [f for f in bm.faces
                  if any(abs(q.x) < hx and abs(q.y) < hy for q in (mw @ v.co for v in f.verts))]
        if doomed:
            bmesh.ops.delete(bm, geom=doomed, context="FACES")
            bm.to_mesh(ob.data)
            for p in ob.data.polygons:
                p.use_smooth = True
            ob.data.normals_split_custom_set_from_vertices([(0.0, 0.0, 1.0)] * len(ob.data.vertices))
        bm.free()


def water_surface(spec, parent=None):
    """Flat water (lake/sea) size [w, d], color; algae (0..1 green bloom cover), algae_at (s): the bloom spreads in; algae_out (s): it clears; algae_color.
    reflect (0..1, default 0.5): strongest sky reflection; bank (m, default 0.6, 0 = none): wet-mud edge.
    Grass tufts over the water and bank are removed."""
    g, p, s = _root(spec, "water")
    w, d = spec.get("size", [20, 20])
    m = bpy.data.materials.new("water")
    m.use_nodes = True
    nt = m.node_tree
    # The water's own colour does most of the work; the sky shows only as a capped Fresnel rim. A plain
    # Principled surface still turned into a sky-blue mirror at the low grazing camera angles (user, 2026-12-11).
    b = nt.nodes.get("Principled BSDF")
    out = nt.nodes.get("Material Output")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    col = tuple(c * 0.4 for c in kit.hex_rgb(spec.get("color", "#1d4a5a")))   # water absorbs: dark body
    nt.links.new(_mix(nt, (*col, 1), _variation(nt, tc.outputs["Object"], 0.45, scale=0.25), 1.0),
                 b.inputs["Base Color"])                       # deep/shallow patches
    b.inputs["Roughness"].default_value = 0.5
    if "Specular IOR Level" in b.inputs:
        b.inputs["Specular IOR Level"].default_value = 0.0
    bp = None
    for scale, strength in ((1.2, 0.3), (7.0, 0.18)):        # slow swell + small ripples
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = scale
        nz.inputs["Detail"].default_value = 4
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        nb = nt.nodes.new("ShaderNodeBump")
        nb.inputs["Strength"].default_value = strength
        nt.links.new(nz.outputs["Fac"], nb.inputs["Height"])
        if bp is not None:
            nt.links.new(bp.outputs["Normal"], nb.inputs["Normal"])
        bp = nb
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    gl = nt.nodes.new("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = 0.12
    nt.links.new(bp.outputs["Normal"], gl.inputs["Normal"])
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.3
    nt.links.new(bp.outputs["Normal"], lw.inputs["Normal"])
    cap = nt.nodes.new("ShaderNodeMath")
    cap.operation = "MULTIPLY"
    cap.inputs[1].default_value = spec.get("reflect", 0.5)
    nt.links.new(lw.outputs["Fresnel"], cap.inputs[0])
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(cap.outputs[0], mx.inputs["Fac"])
    nt.links.new(b.outputs["BSDF"], mx.inputs[1])
    nt.links.new(gl.outputs["BSDF"], mx.inputs[2])
    nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])
    kit.box((w, d, 0.1), (0, 0, -0.05), m, g, name="water")
    bank = spec.get("bank", 0.6)                               # wet-mud edge: no hard water/grass line
    if bank and p.z > 0.006:
        kit.box((w + 2 * bank, d + 2 * bank, 0.1), (0, 0, -0.05 - p.z / 2), pbr("mud", "#6b5a44", vary=0.2), g,
                name="bank")
    _clear_tufts(g, w / 2 + bank + 0.05, d / 2 + bank + 0.05)
    if spec.get("algae"):
        alg = pbr("grass", spec.get("algae_color", "#7fd04a"), tile=0.6, vary=0.3, bump=0.3)
        ab = alg.node_tree.nodes.get("Principled BSDF")       # matte scum: a sky sheen turned dark colours grey
        if "Specular IOR Level" in ab.inputs:
            ab.inputs["Specular IOR Level"].default_value = 0.1
        rng = random.Random(9)
        sp = min(spec.get("spread", 10.0), w / 2.2, d / 2.2)          # bloom stays around the focus
        for _ in range(int(60 * spec["algae"])):
            r = rng.uniform(0.4, 1.4) * spec.get("algae_size", 1.0)
            ob = blob((r, r * rng.uniform(0.6, 1.0), 0.03), (rng.uniform(-sp, sp), rng.uniform(-sp, sp), 0.02), alg,
                      g, rot=(0, 0, rng.uniform(0, 180)), sub=3, name="algae")
            if spec.get("algae_at") is not None and not kit.STILL:
                f0 = int((spec["algae_at"] + rng.uniform(0, 2.0)) * kit.FPS) + 1
                for f, v in ((1, 1e-3), (f0, 1e-3), (f0 + 12, 1.0)):
                    ob.scale = (v, v, 1)
                    ob.keyframe_insert("scale", frame=f)
            if spec.get("algae_out") is not None and not kit.STILL:   # bloom clears: blobs shrink away
                f1 = int((spec["algae_out"] + rng.uniform(0, 1.5)) * kit.FPS) + 1
                for f, v in ((f1, 1.0), (f1 + 15, 1e-3)):
                    ob.scale = (v, v, 1)
                    ob.keyframe_insert("scale", frame=f)
    return g, p.copy()


def _glow_mat(color, strength=1.0):
    """Plain light-coloured line (pure Emission, so the toon pass leaves it alone)."""
    key = ("glowline", color, strength)
    if key not in kit._MATS:
        m = bpy.data.materials.new("glowline")
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        em, out = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
        em.inputs["Color"].default_value = (*kit.hex_rgb(color), 1)
        em.inputs["Strength"].default_value = strength
        nt.links.new(em.outputs[0], out.inputs["Surface"])
        kit._MATS[key] = m
    return kit._MATS[key]


def _curve(name, pts, r, mat, parent, cyclic=False):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", r, 2
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, q in zip(sp.points, pts):
        p.co = (*q, 1)
    sp.use_cyclic_u = cyclic
    cu.materials.append(mat)
    ob = kit._link(bpy.data.objects.new(name, cu))
    ob.parent = parent
    ob.visible_shadow = False
    return ob


def links(spec):
    """Glowing threads between points: pairs [[[x,y,z],[x,y,z]], ...] relative to pos, "arc" (height of the bow, m),
    "radius", "color"; they draw themselves from "at" s, one every "gap" s, each over "dur" s."""
    g, p, s = _root(spec, "links")
    mat = _glow_mat(spec.get("color", "#c9dc7a"), spec.get("strength", 1.0))
    arc, at, gap, dur = spec.get("arc", 0.3), spec.get("at", 0.0), spec.get("gap", 0.08), spec.get("dur", 0.6)
    for i, (a, b) in enumerate(spec["pairs"]):
        a, b = Vector(a), Vector(b)
        pts = [a.lerp(b, t / 20) + Vector((0, 0, math.sin(math.pi * t / 20) * arc)) for t in range(21)]
        ob = _curve("link", pts, spec.get("radius", 0.012), mat, g)
        if not kit.STILL:
            f0 = int((at + i * gap) * kit.FPS) + 1
            for f, v in ((max(1, f0), 0.0), (f0 + max(2, int(dur * kit.FPS)), 1.0)):
                ob.data.bevel_factor_end = v
                ob.data.keyframe_insert("bevel_factor_end", frame=f)
    return g, p.copy()


def ripples(spec):
    """Rings spreading over the floor from pos: "radius" (final, m), "count", "at", "gap", "dur" (s each), "color",
    "width" (line thickness m). "keep": true leaves them standing at evenly spaced radii."""
    g, p, s = _root(spec, "ripples")
    mat = _glow_mat(spec.get("color", "#c9dc7a"), spec.get("strength", 1.0))
    R_, n, w = spec.get("radius", 3.0), spec.get("count", 4), spec.get("width", 0.02)
    at, gap, dur = spec.get("at", 0.0), spec.get("gap", 0.45), spec.get("dur", 1.8)
    for i in range(n):
        ob = _curve("ripple", [(math.cos(math.tau * k / 72), math.sin(math.tau * k / 72), 0) for k in range(72)],
                    w, mat, g, cyclic=True)
        end = R_ * (n - i) / n if spec.get("keep") else R_
        if kit.STILL:
            r = R_ * (i + 1) / n
            ob.scale, ob.data.bevel_depth = (r, r, r), w / r
            continue
        f0 = int((at + i * gap) * kit.FPS) + 1
        for k in range(13):
            u = k / 12
            r = max(1e-3, end * (1 - (1 - u) ** 2))
            f = f0 + u * dur * kit.FPS
            ob.scale = (r, r, r)
            ob.keyframe_insert("scale", frame=f)
            ob.data.bevel_depth = 0.0 if k == 0 else w / r * (1.0 if spec.get("keep") else max(0.0, 1 - u ** 3))
            ob.data.keyframe_insert("bevel_depth", frame=f)
    return g, p.copy()


PROPS = {"links": links, "ripples": ripples, "cow": cow, "deer": deer, "chicken": chicken, "plate": plate, "burger": burger, "beans": beans, "peas": peas,
         "steak": steak, "lentils": lentils, "tofu": tofu, "nuts": nuts, "greens": greens, "orange": orange,
         "glass": glass, "pills": pills, "fish": fish,
         "cloud": cloud, "gas": gas, "co2": co2_block, "pointer": pointer, "car": car, "plane": plane, "ship": ship,
         "balance": balance, "plots": plots, "water_surface": water_surface}
