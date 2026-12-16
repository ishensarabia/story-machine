"""Library explainer prop: cottage, 2.4 m (x) by 1.9 m (y), ~2.5 m to the chimney top, door side faces -Y.
Story model "variant" 0-3 (env AF_VARIANT) = wall / roof / door colours.
Parts: plinth, walls, two gable-end prisms, two roof slabs with tile rows + ridge cap + fascia, chimney with cap,
door (frame, panel, knob, step), framed windows (glass, muntins, sill) on the front and both sides, shutters and a
flower box with flowers on the front window.
Built with asset-forge's build_kit (imported read-only via AF_KIT)."""
import math
import os
import sys

import bmesh
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.environ["AF_KIT"])
import build_kit as k  # noqa: E402

V = int(os.environ.get("AF_VARIANT", "0")) % 4
WALL = ["#f2e3c6", "#e9c46a", "#a9cbe0", "#e3a08a"][V]
ROOF = ["#b5442f", "#4a5568", "#2f6f6a", "#7a4a2d"][V]
DOOR = ["#2e6f95", "#8c2f39", "#d9822a", "#3d7a4a"][V]
L, D, H, PLINTH = 2.4, 1.9, 1.25, 0.12
Z0 = PLINTH + H                                   # wall top
RISE, OVER = 0.85, 0.18


def tbox(name, size, centre, mat, rot=(0, 0, 0), bevel=0.01):
    """Box of `size` centred at `centre`, rotated by Euler XYZ degrees about its own centre (baked into the mesh)."""
    ob = k.box(name, size, (0, 0, 0), mat, bevel=bevel)
    ob.data.transform(Matrix.Translation(Vector(centre)) @ Euler([math.radians(a) for a in rot]).to_matrix().to_4x4())
    return ob


def gable(name, x, mat):
    """Triangular wall above the side wall at x: base y -D/2..D/2 at Z0, apex at Z0 + RISE, 0.1 m thick."""
    bm = bmesh.new()
    pts = [(-D / 2, Z0), (D / 2, Z0), (0.0, Z0 + RISE)]
    a = [bm.verts.new((x - 0.05, y, z)) for y, z in pts]
    b = [bm.verts.new((x + 0.05, y, z)) for y, z in pts]
    bm.faces.new(a[::-1])
    bm.faces.new(b)
    for i in range(3):
        j = (i + 1) % 3
        bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return k._finish(name, bm, mat, 0.0)


def window(name, c, w, h, face, mats, shutters=False):
    """Framed window centred at c on a wall; face "-Y" (front) or "+X"/"-X" (sides)."""
    frame, glass, sill_m, shut = mats
    sx, sy = (1, 0) if face.endswith("Y") else (0, 1)         # sx: window runs along x (front), sy: along y (sides)
    def dims(a, depth, b):                                    # (along-wall, depth, height) -> (x, y, z) size
        return (a, depth, b) if sx else (depth, a, b)
    off = -1 if face.startswith("-") else 1
    def at(dd, dz=0.0):                                        # point offset out of the wall by dd
        return (c[0] + (0 if sx else off * dd), c[1] + (off * dd if sx else 0), c[2] + dz)
    tbox(f"{name}_frame", dims(w + 0.10, 0.05, h + 0.10), at(0.02), frame, bevel=0.01)
    tbox(f"{name}_glass", dims(w, 0.03, h), at(0.04), glass, bevel=0.004)
    tbox(f"{name}_mv", dims(0.03, 0.045, h), at(0.052), frame, bevel=0.003)
    tbox(f"{name}_mh", dims(w, 0.045, 0.03), at(0.052), frame, bevel=0.003)
    tbox(f"{name}_sill", dims(w + 0.18, 0.10, 0.04), at(0.06, -h / 2 - 0.075), sill_m, bevel=0.008)
    if shutters:
        for s in (-1, 1):
            cc = (c[0] + s * (w / 2 + 0.17), c[1], c[2])
            tbox(f"{name}_shutter{s}", dims(0.20, 0.035, h + 0.06), (cc[0], cc[1] + off * 0.035, cc[2]), shut,
                 bevel=0.006)


def build():
    k.reset()
    wall, roof = k.flat("h_wall", WALL, rough=0.8), k.flat("h_roof", ROOF, rough=0.7)
    roof_d = k.flat("h_roof_dark", "#2b2b2b", rough=0.8)
    plinth, trim = k.flat("h_plinth", "#8f949a", rough=0.9), k.flat("h_trim", "#fbf7ee", rough=0.6)
    door, glass = k.flat("h_door", DOOR, rough=0.5), k.flat("h_glass", "#9fd0e8", rough=0.15)
    brick, wood = k.flat("h_brick", "#a5533c", rough=0.9), k.flat("h_wood", "#7a5230", rough=0.7)
    knob = k.flat("h_knob", "#e0b94a", rough=0.3, metal=0.8)
    leaf = k.flat("h_leaf", "#3f8f4a", rough=0.7)
    petals = [k.flat(f"h_flower{i}", c, rough=0.6) for i, c in enumerate(("#f06b8a", "#fff3b0", "#f3a712"))]

    tbox("plinth", (L + 0.12, D + 0.12, PLINTH), (0, 0, PLINTH / 2), plinth, bevel=0.015)
    tbox("walls", (L, D, H), (0, 0, PLINTH + H / 2), wall, bevel=0.012)
    gable("gable_l", -L / 2 + 0.05, wall)
    gable("gable_r", L / 2 - 0.05, wall)

    span = D / 2 + OVER                                         # horizontal reach of one roof slope
    ang = math.degrees(math.atan2(RISE, span))
    slope = math.hypot(RISE, span)
    for s in (-1, 1):                                           # s = side of the ridge (+y / -y)
        rot, cen = (s * ang * -1, 0, 0), (0, s * span / 2, Z0 + RISE / 2 - 0.02)
        tbox(f"roof{s}", (L + 0.34, slope, 0.09), cen, roof, rot=rot, bevel=0.012)
        for i in range(1, 7):                                   # tile rows: thin dark strips down the slope
            u = -slope / 2 + slope * i / 7
            p = Matrix.Translation(Vector(cen)) @ Euler([math.radians(a) for a in rot]).to_matrix().to_4x4() @ \
                Vector((0, u, 0.05))
            tbox(f"tile{s}_{i}", (L + 0.36, 0.022, 0.016), p, roof_d, rot=rot, bevel=0.003)
        tbox(f"fascia{s}", (L + 0.38, 0.05, 0.10), (0, s * (span - 0.01), Z0 - 0.06), trim, rot=(0, 0, 0), bevel=0.008)
    tbox("ridge", (L + 0.38, 0.16, 0.07), (0, 0, Z0 + RISE + 0.02), roof_d, bevel=0.014)

    cy = 0.46                                                    # chimney on the back slope (+y)
    ztop = Z0 + 1.18
    tbox("chimney", (0.34, 0.34, ztop - (Z0 + 0.25)), (0.7, cy, (ztop + Z0 + 0.25) / 2), brick, bevel=0.012)
    tbox("chimney_cap", (0.44, 0.44, 0.07), (0.7, cy, ztop + 0.03), plinth, bevel=0.012)
    tbox("chimney_hole", (0.24, 0.24, 0.02), (0.7, cy, ztop + 0.07), roof_d, bevel=0.002)

    yf = -D / 2                                                  # front wall plane
    tbox("door_frame", (0.56, 0.05, 0.96), (-0.60, yf - 0.02, PLINTH + 0.48), trim, bevel=0.01)
    tbox("door", (0.44, 0.05, 0.88), (-0.60, yf - 0.04, PLINTH + 0.44), door, bevel=0.012)
    for i, dz in enumerate((0.20, -0.18)):                       # raised panels
        tbox(f"door_panel{i}", (0.30, 0.02, 0.28), (-0.60, yf - 0.075, PLINTH + 0.44 + dz), door, bevel=0.01)
    k.stud("knob", (-0.45, yf - 0.07, PLINTH + 0.42), (0, -1, 0), knob, r=0.025, h=0.03)
    tbox("step", (0.70, 0.28, 0.07), (-0.60, yf - 0.16, 0.035), plinth, bevel=0.012)
    tbox("canopy", (0.72, 0.30, 0.05), (-0.60, yf - 0.14, PLINTH + 1.02), roof, bevel=0.01)

    mats = (trim, glass, trim, door)
    window("wf", (0.50, yf, PLINTH + 0.72), 0.56, 0.50, "-Y", mats, shutters=True)
    window("wl", (-L / 2, 0.0, PLINTH + 0.72), 0.50, 0.50, "-X", mats)
    window("wr", (L / 2, 0.0, PLINTH + 0.72), 0.50, 0.50, "+X", mats)
    tbox("flowerbox", (0.70, 0.13, 0.12), (0.50, yf - 0.10, PLINTH + 0.40), wood, bevel=0.012)
    for i in range(6):
        x = 0.50 - 0.28 + i * 0.112
        k.stud(f"stem{i}", (x, yf - 0.10, PLINTH + 0.46), (0, 0, 1), leaf, r=0.022, h=0.05)
        k.stud(f"flower{i}", (x, yf - 0.10, PLINTH + 0.51), (0, 0, 1), petals[i % 3], r=0.030, h=0.022)
    return k.join_all("house")


if __name__ == "__main__":
    k.run(build)
