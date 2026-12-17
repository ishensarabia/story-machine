"""Library explainer prop: robin-like songbird perched on a short branch, head toward -X.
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
    back, belly, breast = k.flat("bd_back", "#7d6a58", 0.7), k.flat("bd_belly", "#f3e9d8", 0.8), k.flat("bd_breast", "#ee7a35", 0.8)
    wingm, tip, beak = k.flat("bd_wing", "#5d4d40", 0.7), k.flat("bd_tip", "#cdb79a", 0.7), k.flat("bd_beak", "#4b4038", 0.5)
    bark = k.flat("bd_bark", "#8a5f3c", 0.9)
    ball, iris, pupil = k.flat("eye_ball", "#fdfcf8", 0.2), k.flat("eye_iris", "#3a2415", 0.3), \
        k.flat("eye_pupil", "#0d0d12", 0.2)
    P.ell("body", (0.05, 0, 0.52), (0.30, 0.215, 0.225), back, rot=(0, 24, 0), u=14, v=10)
    P.ell("belly", (0.02, 0, 0.475), (0.265, 0.200, 0.205), belly, rot=(0, 24, 0))
    P.ell("breast", (-0.125, 0, 0.60), (0.170, 0.180, 0.185), breast)
    P.ell("head", (-0.165, 0, 0.80), (0.165, 0.155, 0.150), back)
    P.ell("face", (-0.215, 0, 0.765), (0.130, 0.140, 0.125), breast)
    for nm, dz, r in (("bk_up", 0.008, 0.034), ("bk_lo", -0.016, 0.026)):
        k.spike(nm, (-0.325, 0, 0.785 + dz), (-0.455, 0, 0.765 + dz), beak, w=r * 1.6, d=r)
    for s in (-1, 1):
        k.eye(f"eye{s}", (-0.262, s * 0.098, 0.825), 0.043, ball, iris, pupil, look=(-0.75, s, 0.05), iris_frac=0.75)
        for i in range(5):                             # folded wing: layered feathers
            at = P.M((-0.05 + 0.02 * i, s * (0.195 + 0.006 * (4 - i)), 0.62 - 0.045 * i), (0, 27 - 3 * i, 0)) @ P.M(rot=(90, 0, 0))
            P.leaf(f"w{s}{i}", 0.40 - 0.035 * i, 0.135, wingm if i % 2 == 0 else tip, at, curl=0.0, point=0, thick=0.09)
        P.tube(f"leg{s}", [(0.03, s * 0.07, 0.33), (0.045, s * 0.075, 0.22), (0.0, s * 0.075, 0.135)], 0.013, beak)
        for a in (-30, 0, 30):
            P.tube(f"toe{s}{a}", k.arc_pts((0, s * 0.075, 0.135), (-0.075, s * 0.075 + 0.05 * math.sin(math.radians(a)), 0.085),
                                           bend=(0, 0, 1), amount=0.4), 0.010, beak, segs=3)
    for i, dy in enumerate((-0.05, 0.05, 0.0)):
        P.leaf(f"tail{i}", 0.36, 0.11, wingm, P.M((0.27, dy * 0.5, 0.42), (0, 24, dy * 140)), curl=0, point=0, thick=0.06)
    P.tube("branch", [(-0.62, 0.02, 0.05), (-0.25, 0, 0.075), (0.1, 0, 0.065), (0.45, 0.01, 0.09), (0.80, 0, 0.16)], 0.062,
           bark, r_end=0.035)
    P.tube("twig", [(0.40, 0, 0.09), (0.56, -0.06, 0.24), (0.62, -0.10, 0.36)], 0.022, bark, r_end=0.010)
    return k.join_all("bird")


if __name__ == "__main__":
    k.run(build)
