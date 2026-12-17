"""Library explainer prop: market stall 2.2 m wide with a striped awning; front faces -Y; crates stand on the front shelf (z 0.75, y -0.15) and the back shelf (z 1.05, y +0.28).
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
    w1, w2 = k.flat("st_wood", "#b87840", 0.8), k.flat("st_wood2", "#9a6030", 0.8)
    a1, a2 = k.flat("aw_g", "#3f9e6a", 0.7), k.flat("aw_w", "#fbf3e2", 0.7)
    for s in (-1, 1):
        k.box(f"postb{s}", (0.08, 0.08, 2.15), (s * 0.97, 0.28, 1.075), w2, bevel=0.01)
        k.box(f"postf{s}", (0.08, 0.08, 1.95), (s * 0.97, -0.66, 0.975), w2, bevel=0.01)
        k.box(f"rail{s}", (0.06, 0.94, 0.07), (s * 0.97, -0.19, 0.66), w2, bevel=0.01)
    for i in range(9):
        k.box(f"fr{i}", (0.205, 0.03, 0.64), (-0.84 + i * 0.21, -0.665, 0.37), w1 if i % 2 else w2, bevel=0.008)
    k.box("sh1", (1.90, 0.46, 0.04), (0, -0.45, 0.73), w1, bevel=0.008)
    k.box("sh2", (1.90, 0.46, 0.04), (0, -0.02, 1.03), w1, bevel=0.008)
    k.box("riser", (1.90, 0.03, 0.30), (0, -0.235, 0.88), w2, bevel=0.005)
    k.box("back", (1.90, 0.03, 1.0), (0, 0.26, 0.55), w2, bevel=0.005)
    n, W = 10, 2.2
    for i in range(n):                                 # awning: curved stripes + scalloped edge
        x = -W / 2 + W * (i + 0.5) / n
        m = a1 if i % 2 else a2
        ob = k.loft(f"aw{i}", [(y, z + 0.018, z - 0.018, W / n / 2) for y, z in
                               ((-0.98, 1.86), (-0.75, 1.98), (-0.4, 2.12), (0.0, 2.21), (0.40, 2.25))], m, ring=8, power=8)
        ob.data.transform(Matrix(((0, -1, 0, x), (1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))))      # X -> Y
        k.box(f"val{i}", (W / n, 0.03, 0.10), (x, -0.975, 1.82), m, bevel=0)
        P.ell(f"sc{i}", (x, -0.975, 1.77), (W / n / 2, 0.016, 0.07), m)
    return k.join_all("stall")


if __name__ == "__main__":
    k.run(build)
