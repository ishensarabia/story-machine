"""Library explainer prop: ribbed orange pumpkin with a curly stem and vine leaves.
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
    skin, stem = k.flat("pk", "#f08423", 0.45), k.flat("pk_stem", "#6d8a3a", 0.7)
    prof = [(0, 0.05), (0.16, 0.01), (0.34, 0.03), (0.50, 0.15), (0.57, 0.33), (0.55, 0.52), (0.44, 0.67), (0.28, 0.73),
            (0.13, 0.69), (0, 0.65)]
    P.lathe("body", P.round_prof(prof), skin, segs=32, wob=lambda a: 0.90 + 0.12 * abs(math.cos(a * 5)) ** 0.55)
    P.tube("stem", [(0, 0, 0.62), (0.0, 0, 0.78), (0.05, 0, 0.90), (0.14, 0, 0.95)], 0.065, stem, r_end=0.05)
    for a in (-160, -35, 70):
        P.leaf(f"l{a}", 0.34, 0.24, k.flat("pk_leaf", "#4f9f37", 0.6), P.M((0, 0, 0.72), (0, 2, a)), curl=-0.32,
               vein=k.flat("pk_vein", "#93d15f"))
    curl = [(0.02 + 0.10 * math.cos(t * 1.9) + 0.03 * t, -0.12 - 0.05 * t, 0.80 + 0.08 * math.sin(t * 1.9))
            for t in (i * 0.35 for i in range(18))]
    P.tube("tendril", curl, 0.011, stem, r_end=0.005)
    return k.join_all("pumpkin")


if __name__ == "__main__":
    k.run(build)
