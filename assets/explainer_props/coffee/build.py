"""Library explainer prop: full coffee cup with a latte heart on a saucer, spoon and coffee beans around it.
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
    cup, band = k.flat("cup", "#f4efe4", 0.25), k.flat("cup_band", "#2f8f9d", 0.3)
    brew, foam = k.flat("brew", "#6b3a1c", 0.3), k.flat("foam", "#e8c491", 0.5)
    bean, crease, steel = k.flat("bean", "#5a2f18", 0.4), k.flat("bean_crease", "#2e170c", 0.6), k.flat("spoon", "#c9d2da", 0.2)
    P.lathe("saucer", [(0, 0.03), (0.40, 0.03), (0.66, 0.085), (0.78, 0.13), (0.79, 0.15), (0.66, 0.115), (0.40, 0.07),
                       (0, 0.07)], cup, segs=18)
    P.lathe("foot", [(0, 0.0), (0.33, 0.0), (0.35, 0.04), (0, 0.04)], cup, segs=16)
    P.lathe("cup", P.round_prof([(0, 0.08), (0.24, 0.08), (0.27, 0.12), (0.38, 0.24), (0.455, 0.45), (0.49, 0.80), (0.485, 0.82),
                    (0.455, 0.82), (0.44, 0.74)]) + [(0, 0.74)], cup, segs=18)
    P.lathe("band", [(0.463, 0.48), (0.475, 0.50), (0.490, 0.62), (0.487, 0.64), (0.40, 0.64), (0.40, 0.48)], band, segs=18)
    P.lathe("brew", [(0, 0.745), (0.446, 0.745), (0.449, 0.765), (0, 0.768)], brew, segs=18)
    for s in (-1, 1):                                  # latte heart
        P.ell(f"heart{s}", (0.075 * s, 0.02, 0.768), (0.10, 0.19, 0.008), foam, rot=(0, 0, -38 * s))
    P.tube("handle", [(0.44, 0, 0.66), (0.60, 0, 0.70), (0.71, 0, 0.60), (0.70, 0, 0.44), (0.57, 0, 0.32),
                      (0.40, 0, 0.30)], 0.045, cup)
    P.tube("spoon", [(-0.10, -0.62, 0.15), (0.25, -0.60, 0.14), (0.62, -0.46, 0.18)], 0.022, steel)
    P.ell("bowl", (-0.20, -0.61, 0.145), (0.13, 0.08, 0.025), steel)
    rnd = random.Random(3)
    for i, (x, y) in enumerate(((-0.95, -0.35), (-0.80, -0.62), (-1.05, -0.60), (0.92, -0.50), (0.78, -0.75),
                                (1.08, -0.72), (-0.62, -0.88))):
        mark = len(k.PARTS)
        P.ell(f"bean{i}", (0, 0, 0.055), (0.105, 0.07, 0.055), bean)
        P.tube(f"cr{i}", [(-0.09, 0, 0.088), (-0.03, 0.014, 0.106), (0.03, -0.014, 0.106), (0.09, 0, 0.088)], 0.010,
               crease, segs=3)
        P.move_since(mark, P.M((x, y, 0), (0, 0, rnd.uniform(0, 180))))
    return k.join_all("coffee")


if __name__ == "__main__":
    k.run(build)
