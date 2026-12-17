"""Library explainer prop: shopping basket 0.45 m wide full of groceries: leafy greens, carrots, tomatoes, bread, a plant-milk carton and a reusable bottle; front faces -Y.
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
    wi, wi2 = k.flat("k_w", "#c79a63", .8), k.flat("k_w2", "#a87b46", .8)
    g, l, o, r_ = k.flat("k_g", "#4d8a3c", .7), k.flat("k_l", "#a9c94f", .7), k.flat("k_o", "#ee8a2c", .6), k.flat("k_r", "#cf3f2e", .4)
    br, br2 = k.flat("k_b", "#d49a52", .8), k.flat("k_b2", "#f0cf95", .8)
    iv, teal = k.flat("k_iv", "#f5efdf", .6), k.flat("k_t", "#2f7a6a", .35)
    turn = Matrix(((0, 1, 0, 0), (0, 0, 1, 0), (1, 0, 0, 0), (0, 0, 0, 1)))
    k.loft("in", [(.0, .12, -.12, .18), (.17, .145, -.145, .215)], wi2, ring=24, power=4).data.transform(turn)
    for j in range(6):                                    # woven rows: over / under bumps
        z, hw, hd = .018 + j * .028, .187 + j * .006, .127 + j * .0045
        for i in range(28):
            a = math.tau * (i + .5 * (j % 2)) / 28
            q = (abs(math.cos(a)) ** 4 + abs(math.sin(a)) ** 4) ** -.25
            P.ell(f"w{j}_{i}", (hw * q * math.cos(a), hd * q * math.sin(a), z), (.026, .010, .015), wi if (i + j) % 2 else wi2,
                  rot=(0, 0, math.degrees(math.atan2(hd * math.cos(a), -hw * math.sin(a)))), u=8, v=5)
    k.box("rimf", (.45, .022, .022), (0, -.15, .178), wi, bevel=.008)
    k.box("rimb", (.45, .022, .022), (0, .15, .178), wi, bevel=.008)
    for s in (-1, 1):
        k.box(f"rims{s}", (.022, .32, .022), (s * .222, 0, .178), wi, bevel=.008)
    P.tube("handle", [(-.222, 0, .17), (-.2, 0, .33), (0, 0, .41), (.2, 0, .33), (.222, 0, .17)], .012, wi2, segs=7)
    for i in range(12):
        P.leaf(f"lf{i}", .15, .10, g if i % 2 else l, P.M((-.12, -.03, .15), (0, -50 - 6 * (i % 3), i * 30)), curl=.4, point=0)
    for i in range(4):
        x = .0 + i * .036
        k.spike(f"car{i}", (x, -.08, .14), (x + .02, -.125, .235), o, w=.03)
        for j in range(3):
            P.leaf(f"cl{i}{j}", .07, .02, g, P.M((x + .02, -.125, .225), (0, -75 + 25 * j, -90 + 40 * j)))
    for i, (x, y, z) in enumerate(((.15, -.09, .19), (.175, -.02, .20), (.12, -.04, .20))):
        P.ell(f"to{i}", (x, y, z), (.038, .038, .035), r_)
        P.ell(f"ts{i}", (x, y, z + .035), (.013, .013, .006), g, u=6, v=3)
    a = len(k.PARTS)
    P.ell("loaf", (0, 0, 0), (.045, .045, .17), br, u=14, v=12)
    for j in range(4):
        P.ell(f"cut{j}", (0, -.037, -.06 + j * .055), (.022, .012, .014), br2, rot=(0, 25, 0))
    P.move_since(a, P.M((.03, .07, .24), (8, 18, 0)))
    k.box("milk", (.085, .085, .2), (-.07, .08, .22), iv, bevel=.006)
    k.box("milkl", (.088, .088, .07), (-.07, .08, .22), l, bevel=.004)
    k.box("milkt", (.085, .02, .03), (-.07, .08, .33), iv, bevel=.004)
    P.lathe("flask", P.round_prof([(0, 0), (.033, 0), (.035, .02), (.035, .16), (.022, .19), (.022, .2)]), teal, c=(.15, .085, .13), segs=14)
    P.lathe("flaskc", [(0, 0), (.026, 0), (.026, .035), (0, .035)], k.flat("k_st", "#c9cdc4", .3), c=(.15, .085, .33), segs=14)
    return k.join_all("basket")


if __name__ == "__main__":
    k.run(build)
