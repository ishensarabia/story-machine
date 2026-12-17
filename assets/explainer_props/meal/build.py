"""Library explainer prop: cafeteria tray 0.42 m wide with a full plate, cutlery and a glass; variant 0 plant-based plate (greens, chickpeas, carrots, tomatoes, rice), 1 meat plate (steak, chips, peas); front faces -Y.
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
    veg = V % 2 == 0
    tr = k.flat("m_tr", "#7fa04a" if veg else "#8a5a44", .6)
    iv, st = k.flat("m_iv", "#fbf6e9", .4), k.flat("m_st", "#b7bdb8", .25)
    g, l, o, r_ = k.flat("m_g", "#4d8a3c", .7), k.flat("m_l", "#a9c94f", .7), k.flat("m_o", "#ee8a2c", .6), k.flat("m_r", "#cf3f2e", .4)
    ch, rice, meat, meat2, chip = k.flat("m_ch", "#e0b465", .7), k.flat("m_ri", "#fdf8ea", .8), k.flat("m_me", "#7a4128", .5), \
        k.flat("m_me2", "#4f2817", .6), k.flat("m_cp", "#f1c04d", .7)
    gl = k.flat("m_gl", "#e8dcc0" if veg else "#a3402f", .2)
    k.box("tray", (.42, .30, .012), (0, 0, .006), tr, bevel=.005)
    for s in (-1, 1):
        k.box(f"e{s}", (.42, .014, .022), (0, s * .146, .012), tr, bevel=.005)
        k.box(f"f{s}", (.014, .30, .022), (s * .206, 0, .012), tr, bevel=.005)
    c = (-.03, 0, .012)
    P.lathe("plate", P.round_prof([(0, .004), (.07, .004), (.085, .008), (.122, .022), (.125, .026), (.119, .026), (.08, .013), (0, .011)], 3), iv, c=c, segs=32)
    rn = random.Random(4)
    if veg:
        for i in range(16):
            a = 110 + 8 * i
            P.leaf(f"gr{i}", .07, .045, g if i % 2 else l, P.M((-.06, .035, .028), (0, -25 - 12 * (i % 4), a * 2.6)), curl=.5, point=0)
        for i in range(30):
            q, t = .034 * math.sqrt(i / 30), i * 2.4
            P.ell(f"chk{i}", (.03 + q * math.cos(t), .045 + q * math.sin(t), .034 + .016 * (1 - i / 30)), (.0085,) * 3, ch, u=7, v=5)
        for i in range(40):
            q, t = .036 * math.sqrt(i / 40), i * 2.4
            P.ell(f"ri{i}", (.025 + q * math.cos(t), -.04 + q * math.sin(t), .032 + .02 * (1 - i / 40)), (.010, .006, .006), rice, rot=(0, 0, i * 50), u=6, v=4)
        for i in range(6):
            a = len(k.PARTS)
            P.lathe(f"crt{i}", [(0, 0), (.015, 0), (.015, .006), (0, .006)], o, segs=12)
            P.move_since(a, P.M((-.075 + i * .013, -.05 - .004 * (i % 2), .03 + .003 * i), (12, 10, 0)))
        for i, (x, y) in enumerate(((-.105, -.01), (-.085, -.028), (-.02, .085))):
            P.ell(f"to{i}", (x, y, .04), (.015, .015, .014), r_)
    else:
        k.loft("steak", [(-.065, .010, 0, .025), (-.04, .022, 0, .045), (.0, .024, 0, .05), (.04, .022, 0, .04), (.062, .010, 0, .02)], meat,
               ring=16, power=3.2).data.transform(P.M((-.055, .028, .028), (0, 0, 20)))
        for i in range(4):
            a = len(k.PARTS)
            k.box(f"gm{i}", (.008, .065, .003), (-.03 + i * .02, 0, .0245), meat2, bevel=.001)
            P.move_since(a, P.M((-.055, .028, .028), (0, 0, 20)))
        for i in range(20):
            a = len(k.PARTS)
            k.box(f"cp{i}", (.052, .010, .010), (0, 0, 0), chip, bevel=.002)
            P.move_since(a, P.M((.03 + rn.uniform(-.03, .03), .035 + rn.uniform(-.028, .028), .034 + .0016 * i), (0, rn.uniform(-12, 12), rn.uniform(0, 180))))
        for i in range(34):
            q, t = .036 * math.sqrt(i / 34), i * 2.4
            P.ell(f"pe{i}", (-.01 + q * math.cos(t), -.055 + q * .7 * math.sin(t), .032 + .014 * (1 - i / 34)), (.0075,) * 3, g, u=7, v=5)
    P.lathe("glass", [(0, 0), (.026, 0), (.031, .085), (.028, .085), (.026, .07), (0, .07)], gl, c=(.155, .085, .012), segs=16)
    k.box("knife", (.012, .15, .004), (.135, -.045, .016), st, bevel=.0015)
    k.box("fork", (.010, .10, .004), (.16, -.065, .016), st, bevel=.0015)
    for i in (-1, 0, 1):
        k.box(f"tine{i}", (.003, .045, .004), (.16 + i * .0055, .004, .016), st, bevel=0)
    k.box("forkb", (.016, .008, .004), (.16, -.018, .016), st, bevel=.001)
    return k.join_all("meal")


if __name__ == "__main__":
    k.run(build)
