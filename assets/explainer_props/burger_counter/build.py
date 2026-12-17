"""Library explainer prop: fast-food counter 2.2 m wide with three lit menu boards above, till, tray with burger, fries and drink; front faces -Y, counter top z 1.0.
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

def food(m, x, y, z, s):
    """Little burger + fries + cup, s = scale."""
    a = len(k.PARTS)
    P.lathe("bun_b", P.round_prof([(0, 0), (.07, 0), (.078, .015), (.072, .03), (0, .03)]), m["bun"], segs=14)
    P.lathe("patty", P.round_prof([(0, .03), (.078, .03), (.084, .042), (.078, .054), (0, .054)]), m["patty"], segs=14)
    P.lathe("chs", [(0, .054), (.083, .054), (.083, .060), (0, .060)], m["cheese"], segs=4)
    P.lathe("let", P.round_prof([(0, .060), (.088, .060), (.092, .068), (.085, .074), (0, .074)]), m["green"], segs=18, wob=lambda t: 1 + .06 * math.sin(9 * t))
    P.lathe("bun_t", P.round_prof([(0, .074), (.076, .074), (.080, .09), (.062, .122), (.03, .136), (0, .138)]), m["bun"], segs=14)
    for i in range(14):
        t, q = i * 2.4, .055 * math.sqrt((i + .5) / 14)
        P.ell(f"ses{i}", (q * math.cos(t), q * math.sin(t), .137 - q * q * 8), (.006, .004, .003), m["ivory"], u=5, v=3)
    k.loft("fbox", [(0, .045, -.045, .030), (.09, .062, -.062, .042)], m["red"], ring=12, power=6).data.transform(
        P.M((.17, 0, 0)) @ Matrix(((0, 1, 0, 0), (0, 0, 1, 0), (1, 0, 0, 0), (0, 0, 0, 1))))
    r = random.Random(3)
    for i in range(16):
        xx, yy = .17 + r.uniform(-.034, .034), r.uniform(-.045, .045)
        k.box(f"fry{i}", (.012, .012, .10), (xx, yy, .09 + r.uniform(0, .035)), m["cheese"], bevel=.002)
    P.lathe("cup", [(0, 0), (.035, 0), (.048, .14), (0, .14)], m["red"], c=(-.17, 0, 0), segs=14)
    P.lathe("cuplid", [(0, .14), (.052, .14), (.052, .152), (.03, .158), (0, .158)], m["ivory"], c=(-.17, 0, 0), segs=14)
    P.tube("straw", [(-.17, 0, .15), (-.168, 0, .2), (-.15, 0, .25)], .006, m["ivory"], segs=5)
    P.move_since(a, P.M((x, y, z), (0, 0, 0), s))


def build():
    k.reset()
    c = dict(bun="#d99a4e", patty="#6b3d24", cheese="#f3b93a", green="#6fa63c", red="#c8452f", ivory="#f2e9d4", dark="#26302b",
             forest="#2f5c44", lime="#b5cc5c", grey="#8f9a93", screen="#39463f")
    m = {n: k.flat("b_" + n, v, 0.55) for n, v in c.items()}
    W = 2.2
    k.box("plinth", (W - .1, .56, .1), (0, 0, .05), m["dark"], bevel=.006)
    k.box("body", (W, .6, .84), (0, 0, .52), m["ivory"], bevel=.015)
    for i in range(7):
        k.box(f"pan{i}", (.24, .03, .6), (-.93 + i * .31, -.305, .50), m["red"] if i % 2 else m["forest"], bevel=.012)
    k.box("stripe", (W + .01, .03, .05), (0, -.306, .88), m["lime"], bevel=.006)
    k.box("top", (W + .1, .72, .06), (0, 0, .97), m["dark"], bevel=.015)
    for s in (-1, 1):
        k.box(f"post{s}", (.07, .07, 2.3), (s * (W / 2 - .02), .30, 1.15), m["forest"], bevel=.01)
    k.box("beam", (W + .12, .14, .52), (0, .28, 2.08), m["forest"], bevel=.02)
    for i, x in enumerate((-.72, 0, .72)):                # menu boards with little pictures + price lines
        k.box(f"scr{i}", (.66, .03, .42), (x, .2, 2.08), m["screen"], bevel=.012)
        a = len(k.PARTS)
        if i == 1:
            P.lathe("mb", P.round_prof([(0, 0), (.10, 0), (.11, .02), (0, .03)]), m["bun"], segs=14)
            P.lathe("mp", P.round_prof([(0, .03), (.115, .035), (.11, .06), (0, .06)]), m["patty"], segs=14)
            P.lathe("ml", P.round_prof([(0, .06), (.12, .062), (.115, .08), (0, .08)]), m["green"], segs=14)
            P.lathe("mt", P.round_prof([(0, .08), (.11, .08), (.10, .13), (.05, .16), (0, .165)]), m["bun"], segs=14)
            P.move_since(a, P.M((x - .12, .165, 2.0)) @ Matrix.Diagonal((1, .25, 1, 1)))
        elif i == 0:
            P.lathe("mc", [(0, 0), (.055, 0), (.075, .2), (0, .2)], m["red"], segs=12)
            P.lathe("mcl", [(0, .2), (.082, .2), (.082, .22), (0, .22)], m["ivory"], segs=12)
            P.move_since(a, P.M((x - .16, .165, 1.97)) @ Matrix.Diagonal((1, .25, 1, 1)))
        else:
            k.box("mfb", (.15, .02, .13), (x - .15, .18, 2.02), m["red"], bevel=.01)
            for j in range(6):
                k.box(f"mf{j}", (.016, .014, .12), (x - .205 + j * .022, .185, 2.11 + .012 * (j % 3)), m["cheese"], bevel=.002)
        for j in range(3):
            k.box(f"ln{i}{j}", (.2 - .04 * (j == 1), .01, .024), (x + .16, .181, 2.18 - j * .085), m["ivory"], bevel=.004)
        k.box(f"pr{i}", (.12, .01, .05), (x + .16, .181, 1.93), m["cheese"], bevel=.006)
    k.box("till_b", (.26, .24, .07), (.72, -.05, 1.035), m["grey"], bevel=.015)
    a = len(k.PARTS)
    k.box("till", (.32, .035, .22), (0, 0, .13), m["dark"], bevel=.012)
    k.box("till_s", (.27, .006, .17), (0, .02, .13), m["lime"], bevel=.003)
    P.move_since(a, P.M((.72, -.02, 1.06), (14, 0, 0)))
    k.box("tray", (.56, .34, .016), (-.25, -.12, 1.012), m["forest"], bevel=.006)
    for s in (-1, 1):
        k.box(f"trl{s}", (.56, .018, .03), (-.25, -.12 + s * .165, 1.025), m["forest"], bevel=.006)
    food(m, -.25, -.12, 1.022, 1.25)
    return k.join_all("burger_counter")


if __name__ == "__main__":
    k.run(build)
