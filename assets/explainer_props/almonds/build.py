"""Library explainer prop: heap of shelled almonds with two in their open shells; wide: about 5x its height.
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
    nut, line = k.flat("al", "#b86a34", 0.55), k.flat("al_line", "#8a4a20", 0.6)
    shell, hole = k.flat("al_shell", "#e2b57a", 0.7), k.flat("al_hole", "#c48f55", 0.8)
    shape = ((-0.20, 0.02, 0.03), (-0.17, 0.05, 0.075), (-0.09, 0.075, 0.115), (0.0, 0.08, 0.12), (0.10, 0.065, 0.09),
             (0.18, 0.035, 0.045), (0.225, 0.008, 0.01))

    def almond(i, at, m=nut, s=1.0, grooves=True):
        mark = len(k.PARTS)
        k.loft(f"al{i}", [(x * s, zh * s, -zh * s, w * s) for x, zh, w in shape], m, ring=10, power=2.0)
        if grooves and k.HIFI:
            for dy in (-0.07, -0.03, 0.015, 0.06):
                pts = [(x * s, dy * s * f, (z + 0.001) * s * math.sqrt(1 - (dy * f / w) ** 2)) for x, z, w, f in
                       ((-0.12, 0.066, 0.102, 0.8), (-0.04, 0.078, 0.118, 1), (0.05, 0.073, 0.106, 0.9),
                        (0.14, 0.05, 0.07, 0.5))]
                P.tube(f"g{i}{dy}", pts, 0.0035 * s, line, segs=2)
        P.move_since(mark, at)
    rnd = random.Random(9)
    n = 0
    for lay, (count, r) in enumerate(((11, 0.42), (7, 0.25), (4, 0.10))):
        for j in range(count):
            a = math.tau * j / count + lay
            almond(n, P.M((r * math.cos(a), r * math.sin(a) * 0.8, 0.08 + 0.125 * lay),
                          (rnd.uniform(-14, 14), rnd.uniform(-16, 16), rnd.uniform(0, 360))))
            n += 1
    almond("core", P.M((0, 0, 0.12)), s=1.6)
    for i, (x, y, a) in enumerate(((-0.62, -0.30, 25), (0.60, -0.34, -35))):
        almond(f"sh{i}", P.M((x, y, 0.10), (0, 0, a)), shell, s=1.3, grooves=False)
        P.ell(f"hole{i}", (x, y, 0.20), (0.20, 0.10, 0.03), hole, rot=(0, 0, a))
        almond(f"in{i}", P.M((x, y, 0.22), (0, 0, a)), s=0.8)
    return k.join_all("almonds")


if __name__ == "__main__":
    k.run(build)
