"""Library explainer prop: cartoon Holstein dairy cow, ~1.62 m to the top of the head, ~2.5 m nose to tail.

Parts (metres; built with the head at -X, then turned so it faces -Y like the rest of kit; base at z = 0):
- body loft (chest x -0.80 -> rump 0.97, back ~1.36-1.42 m, belly 0.68-0.72 m, half width up to 0.36) + neck loft
- head loft angled down, pink muzzle loft with dark nostrils, k.eye each side, ears (small lofts turned sideways),
  short curved horns (k.horn)
- legs: k.horn tubes with a slight knee bend, dark hooves (rounded boxes); pink udder + 4 teats; tail with a tuft
- black patches: body/neck/head faces picked by 3D noise get the black material (survives glTF, unlike node
  textures), on a subdivided mesh so the patch edges are smooth enough
Built with asset-forge's build_kit (imported read-only via AF_KIT)."""
import math
import os
import sys

import bmesh
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.environ["AF_KIT"])
import build_kit as k  # noqa: E402

WHITE, BLACK, PINK, HORN, HOOF = "#f6f3ec", "#24211f", "#e8a39a", "#efe2c2", "#2d2622"


def patches(ob, black_mat, scale=1.6, cut=0.18, seed=(3.1, 7.4, 1.9), cuts=2, smooth=0.6):
    """Subdivide `ob` and give the faces where 3D noise > cut the black material (Holstein patches)."""
    me = ob.data
    if black_mat.name not in [m.name for m in me.materials]:
        me.materials.append(black_mat)
    idx = [m.name for m in me.materials].index(black_mat.name)
    bm = bmesh.new()
    bm.from_mesh(me)
    if cuts:
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True, smooth=smooth)
    off = Vector(seed)
    for f in bm.faces:
        c = ob.matrix_world @ f.calc_center_median()
        if noise.noise((c + off) * scale) > cut:
            f.material_index = idx
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True


def place(ob, M):
    """Bake a transform into the mesh (object stays at the identity), so later steps can't lose it."""
    ob.data.transform(M)
    ob.matrix_world = Matrix.Identity(4)
    return ob


def leg(name, top, length, w_top, w_bot, mat, knee=0.0):
    """Leg: a rounded loft built along X, then stood up (X -> -Z) under `top`; knee shifts the middle along X."""
    ob = k.loft(name, [(0.0, w_top, -w_top, w_top), (length * 0.45, w_top * 0.8, -w_top * 0.8, w_top * 0.78),
                       (length * 0.6, w_bot * 1.15, -w_bot * 1.15, w_bot * 1.1), (length, w_bot, -w_bot, w_bot)],
                mat, ring=14, power=2.2)
    if knee:
        for v in ob.data.vertices:
            v.co.y += knee * math.sin(math.pi * min(1.0, v.co.x / length))
    return place(ob, Matrix.Translation(top) @ Matrix.Rotation(math.radians(90), 4, "Y") @
                 Matrix.Rotation(math.radians(90), 4, "X"))


def ear(name, root, side, mat, inner):
    """Ear: a flattened loft sticking out sideways and slightly down, pink inside."""
    ob = k.loft(name, [(0.0, 0.025, -0.025, 0.035), (0.08, 0.04, -0.04, 0.06), (0.17, 0.03, -0.03, 0.05),
                       (0.22, 0.012, -0.012, 0.02)], mat, ring=12, power=2.2)
    pink = k.loft(name + "_in", [(0.03, 0.012, -0.03, 0.028), (0.09, 0.022, -0.035, 0.045),
                                 (0.17, 0.016, -0.024, 0.036)], inner, ring=10, power=2.2)
    from mathutils import Euler
    rot = Euler((math.radians(-90 * side), math.radians(18), math.radians(90 * side))).to_matrix().to_4x4()
    place(ob, Matrix.Translation(root) @ rot)
    place(pink, Matrix.Translation((root[0] - 0.012, root[1], root[2])) @ rot)
    return ob


def build():
    k.reset()
    white = k.flat("cow_white", WHITE, rough=0.6)
    black = k.flat("cow_black", BLACK, rough=0.55)
    pink = k.flat("cow_pink", PINK, rough=0.5)
    horn_m = k.flat("cow_horn", HORN, rough=0.4)
    hoof = k.flat("cow_hoof", HOOF, rough=0.5)
    ball, iris, pupil = k.flat("eye_ball", "#fbfaf6", 0.2), k.flat("eye_iris", "#5a3a22", 0.3), \
        k.flat("eye_pupil", "#0d0d12", 0.2)

    body = k.loft("body", [(-0.80, 1.22, 0.86, 0.18), (-0.70, 1.31, 0.75, 0.28), (-0.45, 1.36, 0.70, 0.33),
                           (-0.10, 1.34, 0.68, 0.36), (0.25, 1.36, 0.71, 0.35), (0.55, 1.42, 0.80, 0.32),
                           (0.80, 1.38, 0.88, 0.26), (0.92, 1.29, 0.98, 0.16), (0.97, 1.17, 1.05, 0.07)],
                  white, ring=20, power=2.3)
    neck = k.loft("neck", [(-0.66, 1.30, 0.82, 0.22), (-0.86, 1.36, 0.92, 0.19), (-1.02, 1.46, 1.10, 0.15),
                           (-1.08, 1.50, 1.18, 0.13)], white, ring=16, power=2.2)
    head = k.loft("head", [(-1.00, 1.58, 1.28, 0.14), (-1.12, 1.62, 1.22, 0.16), (-1.27, 1.56, 1.10, 0.15),
                           (-1.40, 1.45, 1.02, 0.13), (-1.47, 1.37, 1.00, 0.12)], white, ring=16, power=2.3)
    k.loft("muzzle", [(-1.42, 1.33, 0.98, 0.135), (-1.53, 1.29, 0.98, 0.13), (-1.60, 1.24, 1.01, 0.10),
                      (-1.625, 1.20, 1.05, 0.06)], pink, ring=16, power=2.6)
    for side in (-1, 1):
        k.stud(f"nostril_{side}", (-1.615, side * 0.045, 1.17), (-1, side * 0.25, 0.1), black, r=0.022, h=0.012)
        k.eye(f"eye_{side}", (-1.24, side * 0.128, 1.45), 0.042, ball, iris, pupil, look=(-0.35, side, 0.12))
        ear(f"ear_{side}", (-1.10, side * 0.15, 1.50), side, white, pink)
        k.horn(f"horn_{side}", k.arc_pts((-1.08, side * 0.10, 1.58), (-1.03, side * 0.24, 1.72),
                                         bend=(0, 0, 1), amount=0.25, n=6), horn_m, w=0.045, d=0.045, tip_w=0.012)
        for x in (-0.52, 0.62):                                     # legs with a slight knee, hooves
            front = x < 0
            leg(f"leg_{side}_{x}", (x, side * 0.205, 0.90), 0.82, 0.075 if front else 0.085, 0.045, white,
                knee=0.0 if front else 0.035)
            k.box(f"hoof_{side}_{x}", (0.13, 0.12, 0.09), (x - 0.01, side * 0.205, 0.045), hoof, bevel=0.02)
    k.loft("udder", [(0.36, 0.78, 0.66, 0.10), (0.46, 0.80, 0.60, 0.15), (0.58, 0.80, 0.63, 0.13),
                     (0.64, 0.78, 0.70, 0.08)], pink, ring=14, power=2.0)
    for x in (0.42, 0.56):
        for side in (-1, 1):
            k.horn(f"teat_{x}_{side}", [(x, side * 0.06, 0.64), (x, side * 0.062, 0.56)], pink, w=0.028, d=0.028,
                   tip_w=0.018)
    k.horn("tail", k.arc_pts((0.96, 0.0, 1.24), (1.02, 0.0, 0.52), bend=(1, 0, 0), amount=0.12, n=7), white,
           w=0.04, d=0.04, tip_w=0.022)
    tuft = k.loft("tuft", [(0.0, 0.05, -0.05, 0.03), (0.08, 0.06, -0.06, 0.05), (0.16, 0.03, -0.03, 0.02)], black,
                  ring=10, power=2.0)
    place(tuft, Matrix.Translation((1.02, 0, 0.56)) @ Matrix.Rotation(math.radians(95), 4, "Y"))
    for ob, sc, cut in ((body, 1.5, 0.16), (neck, 1.5, 0.16), (head, 2.2, 0.22)):
        patches(ob, black, scale=sc, cut=cut, cuts=4 if ob is body else 3,
                smooth=0.0 if ob is head else 0.6)      # a smoothed head bulged through the muzzle edge
    for ob in k.PARTS:                                             # head to -Y like the rest of kit
        ob.matrix_world = Matrix.Rotation(math.radians(90), 4, "Z") @ ob.matrix_world
    return k.join_all("cow")


if __name__ == "__main__":
    k.run(build)
