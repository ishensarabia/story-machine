"""Library explainer prop: ear of corn standing in its open husk.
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
    kern, kern2 = k.flat("corn", "#ffd02e", 0.35), k.flat("corn2", "#f5b81c", 0.35)
    husk, vein = k.flat("husk", "#7cbc45", 0.6), k.flat("husk_v", "#b7de7a", 0.6)

    def prof(t):
        return 0.135 * max(0.02, 1 - max(0, (t - 0.35) / 0.68) ** 2.2) ** 0.6 * (0.86 + 0.14 * min(1, t / 0.2))
    P.lathe("core", [(0, 0.06)] + [(prof(t / 10) * 0.9, 0.06 + 0.09 * t) for t in range(11)] + [(0, 0.97)], kern2, segs=10)
    rows, cols = 21, 14
    for i in range(rows):
        t = (i + 0.5) / rows
        r = prof(t)
        s = max(0.35, r / 0.135)
        for j in range(cols):
            a = math.tau * j / cols
            P.ell(f"k{i}_{j}", (r * math.cos(a), r * math.sin(a), 0.06 + 0.9 * t), (0.028, 0.030 * s, 0.023),
                  kern if (i * 5 + j * 3) % 7 else kern2, rot=(0, 0, math.degrees(a)), u=3, v=2)
    for i, a in enumerate((20, 100, 170, 235, 305)):
        b = math.radians(a)
        P.leaf(f"husk{i}", 0.62 + 0.07 * (i % 2), 0.26, husk, P.M((0.05 * math.cos(b), 0.05 * math.sin(b), 0), (0, -74, a)),
               curl=-0.42, vein=vein, thick=0.03)
    P.tube("stalk", [(0, 0, -0.10), (0, 0, 0.08)], 0.05, husk)
    return k.join_all("corn")


if __name__ == "__main__":
    k.run(build)
