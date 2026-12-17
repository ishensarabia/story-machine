"""Library explainer prop: ground-nesting bee's burrow: small soil mound with a round entrance hole facing -Y, pebbles and grass blades.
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
    s1, s2, hole = k.flat("ns", "#b5814f", 0.9), k.flat("ns2", "#99683c", 0.9), k.flat("ns_hole", "#2c1c14", 0.95)
    st, gr = k.flat("ns_stone", "#b9b4aa", 0.8), k.flat("ns_grass", "#62ac3d", 0.6)
    P.lathe("mound", P.round_prof([(0, 0), (0.62, 0), (0.54, 0.05), (0.40, 0.16), (0.26, 0.26), (0.12, 0.30), (0, 0.31)]), s1, segs=16,
            wob=lambda a: 1 + 0.05 * math.sin(3 * a) + 0.03 * math.sin(7 * a + 1))
    mark = len(k.PARTS)
    P.lathe("lip", [(0.085, 0.0), (0.12, 0.035), (0.155, 0.03), (0.185, -0.02), (0.185, -0.06), (0.085, -0.06)], s2,
            segs=14, wob=lambda a: 1 + 0.05 * math.sin(5 * a))
    P.lathe("hole", [(0, 0.004), (0.10, 0.004), (0.10, -0.05), (0, -0.05)], hole, segs=12)
    P.move_since(mark, P.to((0, -0.62, 0.78), (0, -0.21, 0.275)))
    rnd = random.Random(8)
    for i in range(46):
        a, r = rnd.uniform(0, math.tau), rnd.uniform(0.36, 0.72)
        z, q = max(0.0, 0.27 * (1 - r / 0.62)), rnd.uniform(0.012, 0.030)
        P.ell(f"crumb{i}", (r * math.cos(a), r * math.sin(a), z + q * 0.4), (q, q * 0.9, q * 0.8), st if i % 9 == 0 else s2,
              u=3, v=2)
    for i in range(16):
        a, r = rnd.uniform(-0.1, math.pi + 0.1), rnd.uniform(0.50, 0.66)
        P.leaf(f"gr{i}", rnd.uniform(0.22, 0.42), 0.035, gr, P.M((r * math.cos(a), r * math.sin(a), 0), (0, -78, rnd.uniform(0, 360))),
               curl=-0.25)
    return k.join_all("nest")


if __name__ == "__main__":
    k.run(build)
