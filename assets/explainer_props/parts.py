"""Shared shapes for the library's build scripts (on top of asset-forge's build_kit, read-only via AF_KIT).
Use:  sys.path[:0] = [os.environ["AF_KIT"], <the explainer_props folder>];  import build_kit as k;  import parts as P
Everything bakes its transform into the mesh, so k.join_all never loses it."""
import math
import random

import bmesh
import build_kit as k
from mathutils import Euler, Matrix, Vector


def M(loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
    """Matrix from a location, euler degrees and a uniform scale."""
    return Matrix.Translation(Vector(loc)) @ Euler([math.radians(a) for a in rot]).to_matrix().to_4x4() \
        @ Matrix.Scale(scale, 4)


def to(normal, loc=(0, 0, 0)):
    """Matrix taking +Z to `normal`, then moving to `loc`."""
    return Matrix.Translation(Vector(loc)) @ Vector((0, 0, 1)).rotation_difference(
        Vector(normal).normalized()).to_matrix().to_4x4()


def move_since(mark, mat):
    """Transform every part made since `mark` (= len(k.PARTS) taken before them)."""
    for o in k.PARTS[mark:]:
        o.data.transform(mat)


def ell(name, c, r, mat, rot=(0, 0, 0), u=12, v=8, mat2=None, pick=None):
    """Smooth ellipsoid. mat2 + pick(unit_vector) -> bool paints some faces with a second material."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=k.seg(u), v_segments=k.seg(v), radius=1.0)
    if mat2:
        for f in bm.faces:
            f.material_index = int(bool(pick(f.calc_center_median().normalized())))
    bmesh.ops.transform(bm, matrix=M(c, rot) @ Matrix.Diagonal((*r, 1)), verts=bm.verts)
    ob = k._finish(name, bm, mat, 0.0, smooth=True)
    if mat2:
        ob.data.materials.append(mat2)
    return ob


def smooth(pts, n=3):
    """Catmull-Rom curve through the points (2D or 3D), n steps per span: no visible corners."""
    if len(pts) < 3:
        return [tuple(p) for p in pts]
    v, out = [Vector(p) for p in pts], []
    for i in range(len(v) - 1):
        a, b, c, d = v[max(i - 1, 0)], v[i], v[i + 1], v[min(i + 2, len(v) - 1)]
        for j in range(n):
            t = j / n
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                                    + (3 * b - a - 3 * c + d) * t ** 3)))
    return out + [tuple(v[-1])]


def round_prof(prof, n=4):
    """smooth() for a lathe profile: the radius never goes negative."""
    return [(max(r, 0.0), z) for r, z in smooth(prof, n)]


def lathe(name, prof, mat, c=(0, 0, 0), segs=12, wob=None):
    """Surface of revolution from [(r, z)] (r = 0 closes an end). wob(angle) -> radius factor (ribs)."""
    n = k.seg(segs)
    bm = bmesh.new()
    rings = []
    for r, z in prof:
        if r <= 1e-6:
            rings.append([bm.verts.new((c[0], c[1], c[2] + z))])
            continue
        ring = []
        for i in range(n):
            a = math.tau * i / n
            rr = r * (wob(a) if wob else 1)
            ring.append(bm.verts.new((c[0] + rr * math.cos(a), c[1] + rr * math.sin(a), c[2] + z)))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            if len(a) == 1 and len(b) > 1:
                bm.faces.new((a[0], b[i], b[j]))
            elif len(b) == 1 and len(a) > 1:
                bm.faces.new((a[i], a[j], b[0]))
            elif len(a) > 1:
                bm.faces.new((a[i], a[j], b[j], b[i]))
    for ring in (rings[0], rings[-1]):
        if len(ring) > 1:
            bm.faces.new(ring)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return k._finish(name, bm, mat, 0.0, smooth=True)


def tube(name, pts, r, mat, segs=5, r_end=None):
    """Round tube through points, radius r -> r_end."""
    pts = [Vector(p) for p in smooth(pts)]
    n, m = k.seg(segs), len(pts)
    r_end = r if r_end is None else r_end
    bm = bmesh.new()
    rings, side = [], None
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, m - 1)] - pts[max(i - 1, 0)]).normalized()
        if side is None:
            side = t.cross(Vector((0, 1, 0)) if abs(t.y) < 0.9 else Vector((1, 0, 0)))
        side = (side - t * side.dot(t)).normalized()
        up = t.cross(side)
        rr = r + (r_end - r) * i / max(1, m - 1)
        rings.append([bm.verts.new(p + (side * math.cos(math.tau * j / n) + up * math.sin(math.tau * j / n)) * rr)
                      for j in range(n)])
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return k._finish(name, bm, mat, 0.0, smooth=True)


def leaf(name, length, width, mat, at=None, curl=0.15, thick=0.04, point=1, vein=None, ring=4):
    """Leaf / petal along +X from the origin, then moved by matrix `at`. curl: tip height / length (+ = up).
    point: 1 = pointed tip, 0 = round tip. vein: material of a raised midrib."""
    secs, n = [], 9
    mark = len(k.PARTS)
    for i in range(n):
        t = i / (n - 1)
        w = math.sin(math.pi * t ** 0.8) if point else math.sin(math.pi * (0.12 + 0.76 * t ** 1.25)) ** 0.8
        w = max(w, 0.10 if t < 0.5 else 0.03)
        z = curl * length * t * t
        h = thick * width * (0.35 + 0.65 * w)
        secs.append((length * t, z + h, z - h, width / 2 * w))
    k.loft(name, secs, mat, ring=ring, power=2.0)
    if vein and k.HIFI:
        h = thick * width
        tube(name + "_vein", [(length * t, 0, curl * length * t * t + h * 0.9) for t in (0.05, 0.3, 0.55, 0.8)],
             width * 0.025, vein, segs=2, r_end=width * 0.01)
    if at is not None:
        move_since(mark, at)


FLOWERS = {    # petal colour, inner colour, centre colour, petal count, length, width, curl, centre radius, pointed?
    "daisy": ("#fbfaf4", None, "#f6b81f", 16, 0.145, 0.052, 0.05, 0.062, 0),
    "poppy": ("#e8382f", "#b81f24", "#2a2230", 6, 0.150, 0.165, 0.42, 0.042, 0),
    "sunflower": ("#ffc21a", "#f09a12", "#5b3217", 20, 0.150, 0.058, 0.12, 0.100, 1),
    "cosmos": ("#f07ab8", "#d84f9b", "#f7c92e", 8, 0.160, 0.110, 0.10, 0.045, 0),
    "cornflower": ("#4f6df0", "#7a4be0", "#3a2a86", 14, 0.130, 0.062, 0.30, 0.048, 1),
    "wilted": ("#a5794a", "#8a6238", "#54391f", 10, 0.125, 0.060, -0.75, 0.055, 1),
}


def flower(kind="daisy", base=(0, 0, 0), h=0.62, lean=(0, 0), face=(0, -0.62, 0.78), size=1.0, leaves=2, seed=1):
    """A whole flower standing on `base`: curved stem, veined leaves, two petal rows, textured centre, sepals.
    face = the way the head looks. Returns the head centre."""
    pc, pi, cc, n, L, W, curl, cr, pt = FLOWERS[kind]
    rnd = random.Random(seed)
    dead = kind == "wilted"

    def mat(nm, c, r=0.65):
        return k.flat(f"fl_{nm}_{kind}", c, rough=r)
    if dead:
        stem, green, vein = mat("stem", "#8a7440"), mat("leaf", "#94793c"), mat("vein", "#6f5a2c")
    else:
        stem, green, vein = mat("stem", "#4f9a35"), mat("leaf", "#57ad3a"), mat("vein", "#8fd35c")
    petal, inner, cen = mat("petal", pc), mat("inner", pi or pc), mat("centre", cc)
    bx, by, bz = base
    top = Vector((bx + lean[0], by + lean[1], bz + h))
    if dead:                                       # the neck hangs over
        pts = [Vector((bx, by, bz)), Vector((bx + 0.01, by, bz + h * 0.45)), Vector((bx + 0.03, by, bz + h * 0.8)),
               Vector((bx + 0.08, by - 0.03, bz + h * 0.93)), Vector((bx + 0.15, by - 0.07, bz + h * 0.90)),
               Vector((bx + 0.19, by - 0.10, bz + h * 0.78))]
        top, face = pts[-1], (0.5, -0.45, -0.75)
    else:
        pts = k.arc_pts((bx, by, bz), top, bend=(1, 0.3, 0), amount=0.05, n=7)
    tube("stem", pts, 0.014 * size, stem, r_end=0.011 * size)
    for i in range(leaves):
        a = 200 + 150 * i + rnd.uniform(-15, 15)
        p = Vector(pts[1 + i]) if dead else Vector((bx, by, bz)).lerp(top, 0.22 + 0.17 * i)
        leaf(f"leaf{i}", 0.21 * size, 0.085 * size, green, M(p, (0, 38 if dead else -28, a)), curl=-0.35, vein=vein)
    mark = len(k.PARTS)
    for i in range(6):
        leaf(f"sepal{i}", L * 0.45, W * 0.5 + 0.015, green, M((0, 0, -0.022), (0, 0, i * 60)), curl=-0.1)
    for row, (m, f, z) in enumerate(((petal, 1.0, -0.010), (inner, 0.78, 0.004))):
        for i in range(n):
            a = 360 / n * (i + 0.5 * row) + rnd.uniform(-3, 3)
            leaf(f"petal{row}_{i}", L * f * rnd.uniform(0.94, 1.05) + cr * 0.6, W * (1 if row == 0 else 0.85), m,
                 M((0, 0, z), (0, -4 - 8 * row, a)) @ M((cr * 0.35, 0, 0)), curl=curl, point=pt, thick=0.06)
    ell("centre", (0, 0, 0.012), (cr, cr, cr * 0.55), cen)
    dot = mat("dot", "#8a4f22" if kind == "sunflower" else k._shade(cc, 2.0 if kind == "poppy" else 0.72))
    count = int(34 * cr / 0.06) if k.HIFI else 0
    for i in range(count):                         # seed head: golden-angle dots
        a, q = i * 2.39996, 0.92 * math.sqrt((i + 0.5) / count)
        z = 0.012 + cr * 0.55 * math.sqrt(max(0, 1 - q * q))
        ell(f"dot{i}", (cr * q * math.cos(a), cr * q * math.sin(a), z), (cr * 0.085,) * 3, dot, u=2, v=2)
    move_since(mark, to(face, top) @ Matrix.Scale(size, 4))
    return top


def plate(name, outline, thick, mat, bevel=0.0):
    """Flat cut-out: an (x, z) outline extruded `thick` along Y, centred on y = 0 (signs, clothes, emblems)."""
    bm = bmesh.new()
    a = [bm.verts.new((x, -thick / 2, z)) for x, z in outline]
    b = [bm.verts.new((x, thick / 2, z)) for x, z in outline]
    bm.faces.new(a)
    bm.faces.new(b[::-1])
    for i in range(len(a)):
        j = (i + 1) % len(a)
        bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return k._finish(name, bm, mat, bevel)


def separate(name, origin):
    """Join every part made so far into its own object (a "rotor" / "wings" the moves can animate), origin at
    `origin`. Build it FIRST; after k.join_all call the returned function to put it back in place."""
    import bpy
    parts = list(k.PARTS)
    k.PARTS.clear()
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts:
        o.data.transform(Matrix.Translation(-Vector(origin)))
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    for o in parts:
        bpy.context.view_layer.objects.active = o
        for m in list(o.modifiers):
            bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name

    def put():
        ob.location = Vector(origin) + k.OFFSET
    return put
