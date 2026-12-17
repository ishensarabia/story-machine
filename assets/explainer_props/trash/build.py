"""Library explainer prop: overflowing green wheelie bin with tied rubbish bags, cans, a takeaway cup, plastic bottles and a crumpled carton around it, about 1.9 m wide.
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

def bag(n, x, y, r, m, m2, seed):
    rn = random.Random(seed)
    ph = [rn.uniform(0, 6) for _ in range(3)]
    P.lathe(n, P.round_prof([(0, 0), (r * .8, 0), (r * 1.02, r * .45), (r * .9, r * 1.0), (r * .42, r * 1.4), (r * .13, r * 1.55)]), m,
            c=(x, y, 0), segs=20, wob=lambda a: 1 + .05 * math.sin(5 * a + ph[0]) + .04 * math.sin(9 * a + ph[1]))
    P.lathe(n + "k", P.round_prof([(r * .13, 0), (r * .17, r * .04), (r * .12, r * .09), (r * .34, r * .34), (0, r * .2)]), m,
            c=(x, y, r * 1.52), segs=14, wob=lambda a: 1 + .2 * math.sin(6 * a))
    k.ring(n + "t", (x, y, r * 1.58), r * .14, r * .035, m2, axis="Z", segs=12)


def build():
    k.reset()
    g, g2 = k.flat("b_g", "#3f7a52", .5), k.flat("b_g2", "#2f5c44", .5)
    blk, gry, red = k.flat("b_blk", "#333a3b", .35), k.flat("b_gry", "#aab0a8", .4), k.flat("b_red", "#c8452f", .5)
    iv, pl, brn, yl = k.flat("b_iv", "#f2e9d4", .6), k.flat("b_pl", "#9fd0dc", .2), k.flat("b_brn", "#b98a55", .8), k.flat("b_yl", "#eebf3e", .6)
    k.loft("bin", [(.08, .24, -.24, .25), (.85, .33, -.33, .33)], g, ring=20, power=7).data.transform(
        Matrix(((0, 1, 0, 0), (0, 0, 1, 0), (1, 0, 0, 0), (0, 0, 0, 1))))
    for i in (-1, 0, 1):
        k.box(f"rib{i}", (.04, .03, .58), (i * .16, -.30, .5), g2, bevel=.01)
    k.box("rim", (.72, .72, .06), (0, 0, .86), g2, bevel=.02)
    a = len(k.PARTS)
    k.box("lid", (.72, .70, .05), (0, -.35, .0), g, bevel=.02)
    P.move_since(a, P.M((0, .36, .9), (-68, 0, 0)))
    for s in (-1, 1):
        k.ring(f"wh{s}", (s * .28, .30, .1), .075, .035, blk, axis="Y", segs=12)
    r = random.Random(6)
    for i, (x, y, z, q) in enumerate(((-.12, -.05, .92, .2), (.14, .03, .93, .19), (.0, -.14, .98, .15))):
        P.ell(f"fill{i}", (x, y, z), (q, q, q * .8), [blk, iv, gry][i], rot=(10, 20 * i, 0))
    bag("bagA", -.68, -.12, .33, blk, yl, 1)
    bag("bagB", .70, .0, .29, gry, red, 2)
    bag("bagC", .48, -.46, .2, blk, yl, 3)
    for i, (x, y, rot, m) in enumerate(((-.2, -.55, (90, 0, 30), red), (.02, -.62, (90, 0, 100), yl), (-.95, -.5, (90, 0, -20), gry))):
        a = len(k.PARTS)
        P.lathe(f"can{i}", [(0, -.06), (.03, -.06), (.034, -.05), (.034, .05), (.03, .06), (0, .06)], m, segs=12)
        P.lathe(f"cane{i}", [(0, .0605), (.027, .0605), (.027, .063), (0, .063)], gry, segs=12)
        P.move_since(a, P.M((x, y, .036), rot))
    for i, (x, y, rz) in enumerate(((-.42, -.62, 12), (.86, -.45, 70))):
        a = len(k.PARTS)
        P.lathe(f"bot{i}", P.round_prof([(0, 0), (.042, 0), (.045, .03), (.045, .14), (.016, .2), (.016, .23), (0, .23)]), pl, segs=12)
        P.lathe(f"botc{i}", [(0, .225), (.02, .225), (.02, .25), (0, .25)], red, segs=10)
        P.move_since(a, P.M((x, y, .046), (90, 0, rz)))
    a = len(k.PARTS)
    P.lathe("cup", [(0, 0), (.04, 0), (.055, .15), (0, .15)], iv, segs=14)
    P.lathe("cups", [(.0455, .04), (.0505, .09), (.0525, .10)], brn, segs=14)
    P.lathe("cupl", [(0, .15), (.06, .15), (.06, .165), (0, .17)], blk, segs=14)
    P.move_since(a, P.M((.24, -.66, .058), (82, 0, -40)))
    a = len(k.PARTS)
    k.box("ctn", (.3, .22, .16), (0, 0, .08), brn, bevel=.008)
    k.box("ctnt", (.05, .225, .165), (0, 0, .08), iv, bevel=.004)
    P.move_since(a, P.M((-1.0, .18, 0), (0, 0, 25)))
    return k.join_all("trash")


if __name__ == "__main__":
    k.run(build)
