"""Library explainer prop: sheaf of golden wheat tied with a red ribbon.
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
    straw, ear, awn = k.flat("straw", "#e0b04a", 0.7), k.flat("ear", "#f0bf4c", 0.6), k.flat("awn", "#f7d98a", 0.6)
    rib = k.flat("wheat_ribbon", "#d8433a", 0.5)
    rnd = random.Random(6)
    for i in range(22):
        a, q = i * 2.39996, math.sqrt((i + 0.5) / 22)
        foot = Vector((0.16 * q * math.cos(a), 0.13 * q * math.sin(a), 0))
        tie = Vector((0.062 * q * math.cos(a), 0.055 * q * math.sin(a), 0.36))
        tip = Vector((0.27 * q * math.cos(a), 0.20 * q * math.sin(a), 0.80 + 0.10 * (1 - q) + rnd.uniform(-0.03, 0.03)))
        P.tube(f"st{i}", [foot, foot.lerp(tie, 0.6), tie, tie.lerp(tip, 0.5), tip], 0.0085, straw, segs=2)
        d = (tip - tie).normalized()
        side = d.cross(Vector((0, 1, 0.01))).normalized()
        f = d.cross(side)
        for j in range(6):
            c = tip + d * (0.030 * j)
            for n, v in enumerate((side, -side, f, -f)):
                ob = P.ell(f"g{i}{j}{n}", (0, 0, 0), (0.012, 0.012, 0.023), ear, u=3, v=2)
                ob.data.transform(P.to(d + v * 0.45, c + v * 0.016))
            if j % 2:
                k.spike(f"aw{i}{j}", c, c + d * 0.13 + side * (0.05 if j % 4 == 1 else -0.05), awn, w=0.005)
    P.lathe("tie", [(0.072, 0.33), (0.084, 0.335), (0.084, 0.385), (0.072, 0.39)], rib, segs=12)
    for s in (-1, 1):
        P.ell(f"bow{s}", (s * 0.052, -0.092, 0.365), (0.052, 0.016, 0.028), rib, rot=(0, s * -18, 0))
        P.leaf(f"tail{s}", 0.17, 0.042, rib, P.M((0, -0.092, 0.36), (0, 62, 0 if s > 0 else 180)), curl=0.1, point=0,
               thick=0.1)
    P.ell("knot", (0, -0.10, 0.362), (0.020, 0.016, 0.020), rib)
    return k.join_all("wheat")


if __name__ == "__main__":
    k.run(build)
