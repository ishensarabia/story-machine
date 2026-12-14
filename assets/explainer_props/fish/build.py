"""Library explainer prop: cartoon fish (generic freshwater fish, trout-like), seen side-on.

Parts (metres; length along X, head at -X, front of the scene = -Y, base at z = 0 after join_all):
- body: loft, nose x -0.20 -> tail stalk x 0.13, deepest 0.13 m at x -0.07, half width 0.053 (two-tone: blue
  back, cream belly shell over the lower half)
- tail fin: forked, x 0.12 -> 0.25, 0.17 m tall; dorsal fin (swept back), adipose nub, pectoral, pelvic and anal
  fins; the detail pass adds raised fin rays
- head: k.eye each side (r 0.019), gill-cover arc, mouth line; darker spots along the back
Built with asset-forge's build_kit (imported read-only via AF_KIT)."""
import math
import os
import sys

import bmesh

sys.path.insert(0, os.environ["AF_KIT"])
import build_kit as k  # noqa: E402

BACK, BELLY, FIN, SPOT, DARK = "#2f86b5", "#f5ecd2", "#f3a13a", "#1f5b80", "#1b2430"


def fin(name, outline, mat, thick=0.004, y=0.0, bevel=0.0015):
    """Flat fin: outline [(x, z)] in the XZ plane, extruded `thick` across Y around y."""
    bm = bmesh.new()
    front = [bm.verts.new((x, y - thick / 2, z)) for x, z in outline]
    back = [bm.verts.new((x, y + thick / 2, z)) for x, z in outline]
    bm.faces.new(front[::-1])
    bm.faces.new(back)
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((front[i], front[j], back[j], back[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return k._finish(name, bm, mat, bevel)


def side_fin(name, root, outline, mat, side, tilt=25.0, thick=0.003):
    """Pectoral / pelvic fin on one side: hinged at root, angled out from the body."""
    ob = fin(name, [(x - root[0], z - root[2]) for x, z in outline], mat, thick)
    ob.location = root
    ob.rotation_euler = (math.radians(side * tilt), 0, math.radians(side * 12))
    return ob


def rays(name, a, b, mat, n):
    """n thin raised strips on both faces of a fin, from points along segment a to points along segment b."""
    for i in range(n):
        t = i / max(1, n - 1)
        x0, z0 = (a[0][j] + (a[1][j] - a[0][j]) * t for j in (0, 1))
        x1, z1 = (b[0][j] + (b[1][j] - b[0][j]) * t for j in (0, 1))
        length, ang = math.hypot(x1 - x0, z1 - z0), math.atan2(z1 - z0, x1 - x0)
        for sy in (-1, 1):
            ob = k.box(f"{name}_{i}_{sy}", (length, 0.0012, 0.0018), (0, 0, 0), mat, bevel=0.0004)
            ob.rotation_euler = (0, -ang, 0)       # k.box bakes `loc` into the mesh: build at the origin, then place
            ob.location = ((x0 + x1) / 2, sy * 0.0026, (z0 + z1) / 2)


def build():
    k.reset()
    back = k.flat("fish_back", BACK, rough=0.35)
    belly = k.flat("fish_belly", BELLY, rough=0.45)
    finm = k.flat("fish_fin", FIN, rough=0.5)
    ray = k.flat("fish_ray", "#d9822a", rough=0.5)
    spot = k.flat("fish_spot", SPOT, rough=0.4)
    dark = k.flat("fish_dark", DARK, rough=0.5)
    ball, iris, pupil = k.flat("eye_ball", "#fbfaf6", 0.2), k.flat("eye_iris", "#e2b23a", 0.3), \
        k.flat("eye_pupil", "#0d0d12", 0.2)

    body = [(-0.200, 0.092, 0.062, 0.010), (-0.192, 0.108, 0.046, 0.026), (-0.170, 0.124, 0.032, 0.040),
            (-0.130, 0.140, 0.020, 0.050), (-0.070, 0.148, 0.014, 0.053), (-0.010, 0.144, 0.018, 0.050),
            (0.040, 0.134, 0.030, 0.042), (0.080, 0.120, 0.045, 0.030), (0.110, 0.108, 0.060, 0.018),
            (0.132, 0.102, 0.068, 0.011)]                       # (x, z_top, z_bottom, half_width)
    k.loft("body", body, back, ring=16, power=2.2)
    k.loft("belly", [(x + (0.002 if i == 0 else 0), (zt + zb) / 2 - 0.004, zb - 0.0015, hw + 0.0015)
                     for i, (x, zt, zb, hw) in enumerate(body[:-1])], belly, ring=16, power=2.2)

    fin("tail", [(0.118, 0.100), (0.170, 0.142), (0.252, 0.168), (0.226, 0.118), (0.214, 0.085), (0.226, 0.050),
                 (0.252, 0.002), (0.170, 0.026), (0.118, 0.070)], finm, thick=0.005)
    fin("dorsal", [(-0.075, 0.143), (-0.050, 0.196), (-0.020, 0.200), (0.020, 0.150), (0.030, 0.138)], finm)
    fin("adipose", [(0.070, 0.120), (0.085, 0.138), (0.098, 0.130), (0.100, 0.112)], finm, thick=0.004)
    fin("anal", [(0.040, 0.034), (0.052, 0.002), (0.078, 0.004), (0.084, 0.044)], finm)
    for side in (-1, 1):
        side_fin(f"pectoral_{side}", (-0.118, side * 0.046, 0.062),        # swept back along the flank
                 [(-0.118, 0.062), (-0.070, 0.040), (-0.062, 0.050), (-0.104, 0.072)], finm, side, tilt=65)
        side_fin(f"pelvic_{side}", (-0.010, side * 0.040, 0.030),
                 [(-0.010, 0.030), (0.026, 0.016), (0.034, 0.024), (0.006, 0.036)], finm, side, tilt=60)
        k.eye(f"eye_{side}", (-0.158, side * 0.036, 0.098), 0.019, ball, iris, pupil, look=(-0.15, side, 0.12))
        k.horn(f"gill_{side}", k.arc_pts((-0.118, side * 0.049, 0.128), (-0.120, side * 0.046, 0.040),
                                         bend=(-1, 0, 0), amount=0.32, n=7), dark, w=0.004, d=0.003, tip_w=0.0015)
        k.horn(f"mouth_{side}", k.arc_pts((-0.199, side * 0.012, 0.074), (-0.178, side * 0.030, 0.064),
                                          bend=(0, 0, -1), amount=0.2, n=5), dark, w=0.0035, d=0.0025, tip_w=0.002)
        for x, z in ((-0.090, 0.135), (-0.050, 0.140), (-0.015, 0.132), (0.020, 0.124), (0.055, 0.112),
                     (-0.030, 0.115), (0.035, 0.102), (0.080, 0.100)):
            hw = next(h for (bx, zt, zb, h) in body if bx >= x)
            k.stud(f"spot_{side}_{x}", (x, side * hw * 0.82, z), (0, side, 0.45), spot, r=0.0065, h=0.004)
    if k.HIFI:
        rays("tail_ray", [(0.124, 0.096), (0.124, 0.072)], [(0.205, 0.148), (0.205, 0.022)], ray, 9)
        rays("dorsal_ray", [(-0.068, 0.146), (0.022, 0.144)], [(-0.052, 0.192), (0.014, 0.152)], ray, 6)
    return k.join_all("fish")


if __name__ == "__main__":
    k.run(build)
