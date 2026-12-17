"""Library explainer prop: delivery truck about 5 m long, nose at -X, side-on along X (side faces -Y); variant 0 ivory box with a terracotta stripe, 1 green box with a leaf emblem.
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
    cab = k.flat("t_cab", ["#c8452f", "#8fb046"][V % 2], .4)
    box, stripe = k.flat("t_box", ["#f2e9d4", "#2f5c44"][V % 2], .6), k.flat("t_str", ["#c8452f", "#c9dc7a"][V % 2], .5)
    dark, glass = k.flat("t_dark", "#23292a", .6), k.flat("t_glass", "#8fc0cf", .1)
    grey, lamp, tail = k.flat("t_grey", "#b7bdb8", .4), k.flat("t_lamp", "#fff0b8", .2), k.flat("t_tail", "#a01616", .3)
    k.box("chassis", (4.9, 1.2, .18), (0, 0, .58), dark, bevel=.02)
    k.box("cargo", (3.25, 1.9, 1.85), (.85, 0, 1.6), box, bevel=.05)
    for z in (.72, 2.48):
        k.box(f"trim{z}", (3.29, 1.94, .07), (.85, 0, z), grey, bevel=.015)
    for x in (-.75, 2.45):
        for s in (-1, 1):
            k.box(f"ctrim{x}{s}", (.07, .07, 1.8), (x, s * .94, 1.6), grey, bevel=.015)
    for s in (-1, 1):
        k.box(f"stripe{s}", (3.1, .02, .22), (.85, s * .955, 1.05), stripe, bevel=.005)
    if V % 2:
        for a in (-1, 1):
            P.leaf(f"em{a}", .7, .42, stripe, P.M((.85, -.965, 1.4)) @ P.M(rot=(90, -55 if a > 0 else -125, 0)), curl=0, thick=.03)
    else:                                                 # parcel emblem
        k.box("emb", (.7, .02, .6), (.85, -.957, 1.78), stripe, bevel=.01)
        k.box("embt", (.13, .03, .6), (.85, -.96, 1.78), box, bevel=.005)
        k.box("embt2", (.7, .03, .08), (.85, -.96, 1.9), box, bevel=.005)
    k.loft("cab", [(-2.45, 1.0, .5, .84), (-2.3, 1.28, .46, .9), (-1.95, 2.0, .46, .9), (-1.75, 2.12, .46, .9), (-.92, 2.12, .46, .9)],
           cab, ring=16, power=5.0)
    a = len(k.PARTS)
    k.box("wind", (.03, 1.5, .68), (0, 0, 0), glass, bevel=.02)
    P.move_since(a, P.M((-2.135, 0, 1.65), (0, 26, 0)))
    for s in (-1, 1):
        k.box(f"win{s}", (.72, .03, .55), (-1.42, s * .895, 1.62), glass, bevel=.04)
        k.box(f"door{s}", (.8, .02, .03), (-1.42, s * .905, 1.28), dark, bevel=0)
        k.box(f"hnd{s}", (.14, .04, .04), (-1.15, s * .91, 1.18), grey, bevel=.01)
        k.box(f"mir{s}", (.08, .16, .28), (-2.0, s * 1.02, 1.6), dark, bevel=.02)
        k.box(f"hl{s}", (.06, .3, .16), (-2.43, s * .6, .82), lamp, bevel=.02)
        k.box(f"tl{s}", (.05, .18, .18), (2.49, s * .75, .85), tail, bevel=.015)
    k.box("bump", (.16, 1.8, .2), (-2.44, 0, .5), grey, bevel=.04)
    k.box("grille", (.05, .7, .2), (-2.46, 0, .82), dark, bevel=.02)
    for x in (-1.6, 1.0, 1.9):
        for s in (-1, 1):
            k.ring(f"ty{x}{s}", (x, s * .78, .42), .30, .13, dark, axis="Y", segs=16)
            k.stud(f"hub{x}{s}", (x, s * .86, .42), (0, s, 0), grey, r=.22, h=.05)
        if x < 0:
            for s in (-1, 1):
                k.box(f"arch{s}", (1.0, .1, .07), (x, s * .88, .9), dark, bevel=.03)
    return k.join_all("truck")


if __name__ == "__main__":
    k.run(build)
