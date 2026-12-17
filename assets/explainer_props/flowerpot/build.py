"""Library explainer prop: terracotta pot planted with five mixed flowers.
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
    clay, rim, soil = k.flat("pot", "#cf6b41", 0.7), k.flat("pot_rim", "#dd7d50", 0.7), k.flat("pot_soil", "#5a3b28", 0.9)
    P.lathe("pot", [(0, 0), (0.15, 0), (0.16, 0.02), (0.215, 0.27), (0.215, 0.28), (0, 0.28)], clay, segs=16)
    P.lathe("rim", [(0.20, 0.25), (0.238, 0.25), (0.246, 0.265), (0.246, 0.325), (0.238, 0.34), (0.205, 0.34),
                    (0.20, 0.30)], rim, segs=16)
    P.lathe("saucer", [(0, -0.03), (0.22, -0.03), (0.25, 0.01), (0.235, 0.012), (0.21, 0), (0, 0)], rim, segs=16)
    P.ell("soil", (0, 0, 0.29), (0.205, 0.205, 0.04), soil)
    for i, (kind, x, y, h, lx) in enumerate((("sunflower", 0.02, 0.07, 0.62, 0.02), ("cosmos", -0.10, 0.0, 0.44, -0.09),
                                             ("cornflower", 0.11, 0.0, 0.42, 0.10), ("daisy", -0.03, -0.10, 0.26, -0.02),
                                             ("poppy", 0.07, -0.09, 0.22, 0.10))):
        P.flower(kind, (x, y, 0.30), h=h, lean=(lx, -0.03), size=0.85, seed=i + 3)
    return k.join_all("flowerpot")


if __name__ == "__main__":
    k.run(build)
