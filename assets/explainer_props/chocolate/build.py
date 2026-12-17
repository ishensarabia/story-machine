"""Library explainer prop: chocolate bar standing half out of its purple wrapper, front faces -Y.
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
    ch, ch2 = k.flat("choc", "#6a3a20", 0.35), k.flat("choc_hi", "#7d4728", 0.35)
    foil, paper, gold = k.flat("foil", "#d9dde2", 0.25), k.flat("wrap", "#7b3fa0", 0.5), k.flat("wrap_gold", "#f4c542", 0.35)
    k.box("slab", (0.60, 0.05, 1.0), (0, 0, 0.5), ch, bevel=0.01)
    for i in range(4):
        for j in range(6):
            if i == 3 and j == 5:                      # one square already eaten
                continue
            x, z = -0.2175 + i * 0.145, 0.09 + j * 0.163
            k.box(f"sq{i}{j}", (0.128, 0.11, 0.142), (x, 0, z), ch, bevel=0.022)
            k.box(f"sqi{i}{j}", (0.085, 0.118, 0.098), (x, 0, z), ch2, bevel=0.012)
    k.box("wrap", (0.655, 0.145, 0.50), (0, 0, 0.25), paper, bevel=0.018)
    for nm, z in (("g1", 0.42), ("g2", 0.08)):
        k.box(nm, (0.66, 0.150, 0.022), (0, 0, z), gold, bevel=0.004)
    k.stud("seal", (0, -0.0725, 0.25), (0, -1, 0), gold, r=0.11, h=0.010, segs=12)
    P.leaf("seal_leaf", 0.15, 0.075, paper, P.M((-0.06, -0.086, 0.20), (90, 0, 0)) @ P.M(rot=(0, 0, 38)), curl=0,
           thick=0.05)
    for s in (-1, 1):
        for i in range(9):                             # torn foil edge
            x = -0.325 + 0.65 * (i + 0.5) / 9
            k.spike(f"foil{s}{i}", (x, s * 0.066, 0.49), (x + 0.012, s * 0.085, 0.565 + 0.03 * ((i * 7) % 3)), foil,
                    w=0.088, d=0.012)
    return k.join_all("chocolate")


if __name__ == "__main__":
    k.run(build)
