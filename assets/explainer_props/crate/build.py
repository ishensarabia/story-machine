"""Library explainer prop: open wooden crate 0.6 x 0.4 m; variant 0 empty, 1 apples, 2 blueberries, 3 cherries, 4 cucumbers (use "height" = the size printed by the build so the crates match: the box itself is 0.19 m tall).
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
    w1, w2, nail = k.flat("crate", "#d79a58", 0.8), k.flat("crate2", "#c08244", 0.8), k.flat("nail", "#6b5a48", 0.5)
    for s in (-1, 1):
        for i in range(3):
            z = 0.035 + i * 0.064
            k.box(f"f{s}{i}", (0.60, 0.018, 0.054), (0, s * 0.20, z), w1 if (i + s) % 2 else w2, bevel=0.005)
            k.box(f"e{s}{i}", (0.018, 0.38, 0.054), (s * 0.29, 0, z), w2 if i % 2 else w1, bevel=0.005)
            for x in (-0.275, 0.275):
                k.rivet(f"n{s}{i}{x}", (x, s * 0.209, z), (0, s, 0), nail, r=0.007)
        for t in (-1, 1):
            k.box(f"p{s}{t}", (0.034, 0.034, 0.185), (s * 0.265, t * 0.175, 0.10), w2, bevel=0.006)
    for i in range(6):
        k.box(f"b{i}", (0.57, 0.056, 0.014), (0, -0.155 + i * 0.062, 0.012), w2, bevel=0.003)
    rnd = random.Random(V)
    what = V % 5
    if what:                                           # filler under the top layer
        k.box("fill", (0.55, 0.36, 0.10), (0, 0, 0.07),
              k.flat("crate_fill", ["", "#a82420", "#2c3a78", "#8f1226", "#2f7030"][what], 0.8), bevel=0)

    def heap(x, y):
        return 0.135 + 0.085 * max(0, 1 - (x / 0.30) ** 2 - (y / 0.21) ** 2)
    if what == 1:
        red, st, lf = k.flat("cr_apple", "#dc2f2a", 0.25), k.flat("cr_stalk", "#6b4526", 0.7), k.flat("cr_leaf", "#4fa536", 0.5)
        prof = [(0, -0.044), (0.025, -0.05), (0.046, -0.028), (0.056, 0.005), (0.050, 0.034), (0.028, 0.048),
                (0.010, 0.043), (0, 0.036)]
        for z, nx, ny in ((0.155, 5, 3), (0.215, 4, 2)):
            for i in range(nx):
                for j in range(ny):
                    x, y = (i - (nx - 1) / 2) * 0.108 + rnd.uniform(-.006, .006), (j - (ny - 1) / 2) * 0.112
                    P.lathe(f"a{z}{i}{j}", prof, red, (x, y, z), segs=8)
                    P.tube(f"s{z}{i}{j}", [(x, y, z + 0.036), (x + 0.008, y, z + 0.066)], 0.004, st, segs=2)
                    if (i + j) % 3 == 0:
                        P.leaf(f"l{z}{i}{j}", 0.05, 0.026, lf, P.M((x, y, z + 0.052), (0, -15, rnd.uniform(0, 360))), curl=-0.2)
    elif what == 2:
        blue, crown = k.flat("cr_blue", "#4a62c4", 0.5), k.flat("cr_crown", "#2a3470", 0.7)
        for i in range(120):
            x, y = rnd.uniform(-0.255, 0.255), rnd.uniform(-0.165, 0.165)
            z = heap(x, y)
            P.ell(f"b{i}", (x, y, z), (0.031, 0.031, 0.028), blue, u=4, v=3)
            k.stud(f"c{i}", (x, y - 0.006, z + 0.026), (rnd.uniform(-.4, .4), -0.4, 1), crown, r=0.009, h=0.004, segs=2)
    elif what == 3:
        red, st = k.flat("cr_cherry", "#c3142f", 0.2), k.flat("cr_cstem", "#7fa63c", 0.6)
        for i in range(100):
            x, y = rnd.uniform(-0.25, 0.25), rnd.uniform(-0.16, 0.16)
            z = heap(x, y)
            P.ell(f"c{i}", (x, y, z), (0.034, 0.034, 0.031), red, u=5, v=4)
            if i % 7 == 0:
                P.tube(f"s{i}", k.arc_pts((x, y, z + 0.028), (x + rnd.uniform(-.04, .04), y, z + 0.09), bend=(1, 0, 0), n=4),
                       0.0035, st, segs=2)
    elif what == 4:
        gr3 = k.flat("cr_cuc3", "#57ad4a", 0.4)
        gr, gr2 = k.flat("cr_cuc", "#3f9440", 0.4), k.flat("cr_cuc2", "#7cc25a", 0.5)
        for i in range(13):
            lay = 0 if i < 8 else 1
            y = (-0.147 + 0.042 * i) if lay == 0 else (-0.095 + 0.047 * (i - 8))
            z, dx = 0.150 + 0.042 * lay, rnd.uniform(-0.015, 0.015)
            pts = [(x + dx, y, z + 0.010 * math.cos(x * 7)) for x in (-0.23, -0.12, 0, 0.12, 0.23)]
            P.tube(f"u{i}", pts, 0.026, gr if i % 2 else gr3, segs=4)
            for s in (0, -1):
                P.ell(f"t{i}{s}", pts[s], (0.032, 0.026, 0.026), gr2 if s == 0 else gr, u=5, v=4)
    return k.join_all("crate")


if __name__ == "__main__":
    k.run(build)
