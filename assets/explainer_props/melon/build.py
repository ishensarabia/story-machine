"""Library explainer prop: striped whole watermelon with a cut slice in front.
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
    g1, g2 = k.flat("wm_light", "#7cc04a", 0.3), k.flat("wm_dark", "#2c7436", 0.3)
    flesh, pith = k.flat("wm_flesh", "#f2474a", 0.5), k.flat("wm_pith", "#e9f5cd", 0.6)
    seed, stalk = k.flat("wm_seed", "#2a1a16", 0.4), k.flat("wm_stalk", "#8a9a3a", 0.7)

    def stripe(d):                                     # stripes run along X, with wobbly edges
        return math.sin(math.atan2(d.z, d.y) * 9 + 0.55 * math.sin(d.x * 11)) > 0.25
    P.ell("melon", (0.05, 0.10, 0.5), (0.64, 0.5, 0.5), g1, u=28, v=20, mat2=g2, pick=stripe)
    P.tube("stalk", [(0.67, 0.10, 0.52), (0.76, 0.10, 0.60), (0.80, 0.12, 0.70)], 0.03, stalk, r_end=0.02)
    mark = len(k.PARTS)
    for i, (nm, dx, d, h, m) in enumerate((("rind", 0.105, 0.92, 0.46, g2), ("pith", 0.110, 0.85, 0.425, pith),
                                           ("flesh", 0.115, 0.78, 0.39, flesh))):
        k.arc_solid(nm, -dx, dx, -0.004 * i, d, h, m, segs=14, bevel=0)
    for sx in (-1, 1):
        for a, r in ((20, .26), (50, .22), (80, .27), (110, .21), (140, .27), (162, .22), (65, .12), (115, .11)):
            P.ell(f"seed{sx}{a}", (sx * 0.116, r * math.cos(math.radians(a)), r * math.sin(math.radians(a))),
                  (0.010, 0.017, 0.028), seed, rot=(a - 90, 0, 0), u=5, v=4)
    P.move_since(mark, P.M((-0.30, -0.62, 0.46), (0, 0, 62)) @ P.M(rot=(180, 14, 0)))
    return k.join_all("melon")


if __name__ == "__main__":
    k.run(build)
