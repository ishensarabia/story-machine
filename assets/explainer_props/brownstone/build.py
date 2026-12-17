"""Library explainer prop: tall New York style brick building 5 m wide, 9 m high, six floors of framed windows, one window on the top floor lit with two dim figures, cornice, shop entrance and stoop; front faces -Y; lit window centre at (0.0, -1.5, 7.55).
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
    brick, brick2 = k.flat("n_brick", "#9c5a44", .9), k.flat("n_brick2", "#874a38", .9)
    stone, glass = k.flat("n_stone", "#e6dbc2", .8), k.flat("n_glass", "#41606b", .15)
    lit, fig, dark = k.flat("n_lit", "#ffe08a", .6), k.flat("n_fig", "#6a4a2c", .8), k.flat("n_dark", "#26302b", .6)
    W, D, H = 5.0, 3.0, 8.5
    k.box("body", (W, D, H), (0, 0, H / 2), brick, bevel=.02)
    for i in range(1, 6):
        k.box(f"band{i}", (W + .06, D + .06, .07), (0, 0, .95 + i * 1.28), stone, bevel=.01)
    k.box("base", (W + .1, D + .1, 1.95), (0, 0, .975), stone, bevel=.02)
    for i in range(14):                                   # brick courses as darker dashes
        r = random.Random(i)
        k.box(f"dash{i}", (.42, .02, .09), (r.uniform(-2.2, 2.2), -1.505, r.uniform(2.3, 8.2)), brick2, bevel=0)
    for f in range(5):
        for c in range(4):
            x, z = -1.8 + c * 1.2, 2.75 + f * 1.2
            on = f == 4 and c == 1
            if on:
                x = -.6
            k.box(f"wf{f}{c}", (.78, .10, .96), (x, -1.52, z), stone, bevel=.012)
            k.box(f"wg{f}{c}", (.62, .02, .80), (x, -1.575, z), lit if on else glass, bevel=0)
            if on:
                for s in (-1, 1):
                    P.ell(f"fh{s}", (x + s * .14, -1.59, z - .02), (.075, .02, .085), fig)
                    P.ell(f"fb{s}", (x + s * .14, -1.59, z - .27), (.12, .02, .17), fig)
            else:
                k.box(f"wb{f}{c}", (.62, .03, .035), (x, -1.585, z), stone, bevel=0)
            k.box(f"wm{f}{c}", (.035, .03, .80), (x, -1.585, z), stone, bevel=0)
            k.box(f"ws{f}{c}", (.9, .2, .07), (x, -1.58, z - .5), stone, bevel=.012)
            k.box(f"wl{f}{c}", (.86, .14, .10), (x, -1.55, z + .53), stone, bevel=.012)
    k.box("corn1", (W + .3, D + .3, .16), (0, 0, H + .06), stone, bevel=.02)
    k.box("corn2", (W + .5, D + .5, .14), (0, 0, H + .22), dark, bevel=.02)
    for i in range(11):
        k.box(f"dent{i}", (.16, .16, .2), (-2.4 + i * .48, -1.6, H - .12), stone, bevel=.01)
    k.box("door_f", (1.2, .12, 1.75), (0, -1.58, .9), dark, bevel=.015)
    for s in (-1, 1):
        k.box(f"door{s}", (.46, .04, 1.45), (s * .26, -1.65, .85), glass, bevel=.008)
        k.box(f"shopf{s}", (1.35, .1, 1.2), (s * 1.6, -1.57, 1.0), dark, bevel=.012)
        k.box(f"shopg{s}", (1.2, .04, 1.05), (s * 1.6, -1.625, 1.0), glass, bevel=.006)
        for j in range(5):                                # awnings
            k.box(f"aw{s}{j}", (.28, .5, .05), (s * 1.6 - .56 + j * .28, -1.85, 1.72), k.flat("n_aw", "#2f5c44", .7) if j % 2 else stone, bevel=.01)
    k.box("stoop", (1.5, .5, .1), (0, -1.8, .05), stone, bevel=.015)
    return k.join_all("brownstone")


if __name__ == "__main__":
    k.run(build)
