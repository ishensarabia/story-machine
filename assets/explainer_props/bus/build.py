"""Library explainer prop: electric city bus about 7 m long, nose at -X, side-on along X with doors on the side that faces -Y, forest green and ivory with lime stripe, seated passengers behind the windows, roof battery.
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
    g, iv, lime = k.flat("u_g", "#2f6a4a", .4), k.flat("u_iv", "#f2e9d4", .5), k.flat("u_lime", "#b9cf5e", .5)
    dark, glass = k.flat("u_dark", "#23292a", .6), k.flat("u_glass", "#a5d0d8", .1)
    grey, lamp, tail = k.flat("u_grey", "#b7bdb8", .4), k.flat("u_lamp", "#fff0b8", .2), k.flat("u_tail", "#a01616", .3)
    skin = [k.flat(f"u_s{i}", c, .7) for i, c in enumerate(("#e8b48f", "#8d5a3b", "#c98e63"))]
    k.box("low", (7.0, 2.1, 1.1), (0, 0, .95), g, bevel=.12)
    k.box("up", (6.9, 2.06, 1.25), (0, 0, 1.98), iv, bevel=.14)
    k.box("roof", (3.6, 1.5, .24), (.6, 0, 2.7), g, bevel=.08)
    k.box("roof2", (1.0, 1.3, .18), (-2.2, 0, 2.66), grey, bevel=.06)
    for s in (-1, 1):
        k.box(f"lime{s}", (6.9, .03, .14), (0, s * 1.055, 1.42), lime, bevel=.01)
    r = random.Random(2)
    for i in range(6):
        x = -2.55 + i * 1.02
        for s in (-1, 1):
            if s == -1 and i in (0, 3):
                continue
            k.box(f"wf{i}{s}", (.92, .04, .82), (x, s * 1.035, 1.98), dark, bevel=.05)
            k.box(f"wg{i}{s}", (.82, .05, .72), (x, s * 1.04, 1.98), glass, bevel=.04)
            if s == -1:                                   # passenger: head + shoulders behind the glass
                P.ell(f"ph{i}", (x, -1.065, 2.0), (.13, .02, .16), skin[i % 3])
                P.ell(f"hr{i}", (x, -1.067, 2.1), (.135, .02, .09), dark)
                P.ell(f"pb{i}", (x, -1.065, 1.72), (.23, .02, .13), [g, lime, iv][i % 3])
    for x in (-2.55, .51):                                 # doors
        k.box(f"df{x}", (.98, .05, 1.95), (x, -1.04, 1.45), dark, bevel=.03)
        for s in (-1, 1):
            k.box(f"dg{x}{s}", (.40, .06, 1.75), (x + s * .23, -1.045, 1.47), glass, bevel=.03)
    k.box("wind", (.05, 1.75, 1.1), (-3.47, 0, 1.92), glass, bevel=.05)
    k.box("dest", (.05, 1.2, .2), (-3.49, 0, 2.42), dark, bevel=.02)
    k.box("destl", (.05, .8, .06), (-3.5, 0, 2.42), lime, bevel=.01)
    k.box("bump", (.12, 2.0, .26), (-3.49, 0, .56), dark, bevel=.05)
    for s in (-1, 1):
        P.ell(f"hl{s}", (-3.5, s * .75, .92), (.05, .16, .11), lamp)
        k.box(f"tl{s}", (.05, .16, .3), (3.49, s * .85, 1.1), tail, bevel=.015)
        P.tube(f"mir{s}", [(-3.4, s * .95, 2.3), (-3.62, s * 1.1, 2.3), (-3.68, s * 1.12, 2.1)], .025, dark, segs=5)
        k.box(f"mirb{s}", (.06, .16, .3), (-3.68, s * 1.12, 1.98), dark, bevel=.02)
        for x in (-1.5, 2.1):
            P.ell(f"well{x}{s}", (x, s * 1.02, .52), (.58, .05, .56), dark)
            k.ring(f"ty{x}{s}", (x, s * .99, .45), .32, .12, dark, axis="Y", segs=16)
            k.stud(f"hub{x}{s}", (x, s * 1.06, .45), (0, s, 0), grey, r=.24, h=.06)
    return k.join_all("bus")


if __name__ == "__main__":
    k.run(build)
