"""Library explainer prop: shiny apple with stalk and leaf; variant 0 red, 1 green.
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
    skin = k.flat("apple", ["#dc2f2a", "#8cc63a"][V % 2], 0.25)
    stalk = k.flat("apple_stalk", "#6b4526", 0.7)
    prof = [(0, 0.06), (0.10, 0.02), (0.20, 0.0), (0.33, 0.07), (0.45, 0.28), (0.50, 0.50), (0.48, 0.70), (0.38, 0.86),
            (0.24, 0.91), (0.10, 0.85), (0, 0.78)]
    P.lathe("body", P.round_prof(prof), skin, segs=16, wob=lambda a: 1 + 0.018 * math.cos(5 * a))
    P.tube("stalk", [(0, 0, 0.74), (0.01, 0, 0.90), (0.06, 0, 1.06)], 0.022, stalk, r_end=0.030)
    P.leaf("leaf", 0.38, 0.17, k.flat("apple_leaf", "#4fa536", 0.5), P.M((0.03, 0, 0.95), (0, -22, -25)), curl=-0.25,
           vein=k.flat("apple_vein", "#93d15f"))
    return k.join_all("apple")


if __name__ == "__main__":
    k.run(build)
