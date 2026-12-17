"""Library explainer prop: pair of cherries joined at the stems with a leaf.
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
    skin, stem = k.flat("cherry", "#c3142f", 0.2), k.flat("cherry_stem", "#6f9a34", 0.6)
    top = Vector((0.06, 0, 1.0))
    for i, (x, y) in enumerate(((-0.24, 0.02), (0.26, -0.04))):
        P.lathe(f"c{i}", P.round_prof([(0, 0), (0.12, 0.012), (0.20, 0.08), (0.235, 0.20), (0.215, 0.32), (0.13, 0.395), (0.05, 0.385),
                          (0, 0.36)]), skin, (x, y, 0), segs=14)
        P.tube(f"s{i}", k.arc_pts((x, y, 0.35), top, bend=(-1 if i == 0 else 1, 0, 0.3), amount=0.14, n=8), 0.013, stem,
               r_end=0.018)
    P.ell("knot", top, (0.035, 0.03, 0.03), stem)
    P.leaf("leaf", 0.50, 0.22, k.flat("cherry_leaf", "#4fa536", 0.5), P.M(top, (12, 18, -12)), curl=-0.2,
           vein=k.flat("cherry_vein", "#93d15f"))
    return k.join_all("cherries")


if __name__ == "__main__":
    k.run(build)
