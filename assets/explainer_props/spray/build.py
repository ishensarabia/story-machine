"""Library explainer prop: garden pesticide spray bottle with a trigger and a crossed-out bug on the label; nozzle points to -X, label faces -Y.
Built with asset-forge's build_kit (read-only via AF_KIT) + the library's parts.py."""
import math  # noqa: F401
import os
import random  # noqa: F401
import sys

from mathutils import Matrix, Vector  # noqa: F401

sys.path[:0] = [os.environ["AF_KIT"], os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
import build_kit as k  # noqa: E402
import parts as P  # noqa: E402

V = int(os.environ.get("AF_VARIANT", "0"))


def build():
    k.reset()
    body, cap, lab = k.flat("sp_body", "#f4d23c", 0.35), k.flat("sp_cap", "#d93a32", 0.4), k.flat("sp_label", "#fbf7ec", 0.6)
    dark, red = k.flat("sp_dark", "#2a2630", 0.5), k.flat("sp_red", "#d93a32", 0.5)
    ob = k.loft("body", [(z, hy, -hy, hx) for z, hx, hy in
                         ((0.0, 0.17, 0.105), (0.02, 0.185, 0.12), (0.30, 0.185, 0.12), (0.44, 0.165, 0.11),
                          (0.54, 0.085, 0.075), (0.60, 0.060, 0.060), (0.66, 0.058, 0.058))], body, ring=14, power=3.2)
    ob.data.transform(Matrix(((0, 1, 0, 0), (0, 0, 1, 0), (1, 0, 0, 0), (0, 0, 0, 1))))
    P.lathe("collar", [(0, 0.63), (0.078, 0.63), (0.082, 0.64), (0.082, 0.71), (0.075, 0.72), (0, 0.72)], cap, segs=12,
            wob=lambda a: 1 + 0.03 * math.cos(12 * a))
    k.box("head", (0.30, 0.085, 0.10), (-0.045, 0, 0.80), cap, bevel=0.022)
    k.box("neck", (0.085, 0.075, 0.10), (0.02, 0, 0.74), cap, bevel=0.012)
    k.box("tail", (0.10, 0.070, 0.055), (0.125, 0, 0.775), cap, bevel=0.016)
    P.tube("nozzle", [(-0.18, 0, 0.805), (-0.245, 0, 0.805)], 0.032, dark)
    P.tube("trigger", k.arc_pts((-0.10, 0, 0.76), (-0.135, 0, 0.60), bend=(1, 0, 0), amount=0.22, n=7), 0.021, dark,
           r_end=0.016)
    k.box("label", (0.26, 0.012, 0.27), (0, -0.117, 0.185), lab, bevel=0.004)
    y = -0.126
    P.ell("bug", (0, y, 0.175), (0.036, 0.010, 0.058), dark)
    P.ell("bugh", (0, y, 0.245), (0.024, 0.010, 0.020), dark)
    for s in (-1, 1):
        for z in (0.145, 0.18, 0.215):
            P.tube(f"bl{s}{z}", [(s * 0.02, y, z), (s * 0.055, y, z + 0.012), (s * 0.072, y, z - 0.012)], 0.0055, dark, segs=3)
    circ = [(0.105 * math.cos(math.tau * i / 40), y - 0.004, 0.185 + 0.105 * math.sin(math.tau * i / 40)) for i in range(41)]
    P.tube("no", circ, 0.010, red, segs=3)
    P.tube("slash", [(-0.073, y - 0.006, 0.258), (0.073, y - 0.006, 0.112)], 0.009, red, segs=3)
    return k.join_all("spray")


if __name__ == "__main__":
    k.run(build)
