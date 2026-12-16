"""Library explainer prop: brick factory. Hall 2.0 x 1.4 x 1.1 m with a sawtooth roof, roll-up door, framed windows;
ONE striped brick chimney rises from the centre-back of the roof: its top is at z = 3.3 m, x = 0, y = +0.25 (put
smoke there). Front faces -Y.
Built with asset-forge's build_kit (imported read-only via AF_KIT)."""
import math
import os
import sys

from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.environ["AF_KIT"])
import build_kit as k  # noqa: E402


def tbox(name, size, centre, mat, rot=(0, 0, 0), bevel=0.01):
    ob = k.box(name, size, (0, 0, 0), mat, bevel=bevel)
    ob.data.transform(Matrix.Translation(Vector(centre)) @ Euler([math.radians(a) for a in rot]).to_matrix().to_4x4())
    return ob


def build():
    k.reset()
    brick, brick2 = k.flat("f_brick", "#a5533c", rough=0.9), k.flat("f_brick2", "#8d4532", rough=0.9)
    trim, glass = k.flat("f_trim", "#e9edf0", rough=0.6), k.flat("f_glass", "#9fc7de", rough=0.15)
    roof, door = k.flat("f_roof", "#5d6670", rough=0.7), k.flat("f_door", "#4a5560", rough=0.6)
    red, white = k.flat("f_red", "#d62828", rough=0.6), k.flat("f_white", "#f4f4f2", rough=0.6)
    plinth = k.flat("f_plinth", "#6d737a", rough=0.9)
    W, D, H = 2.0, 1.4, 1.1
    tbox("plinth", (W + 0.1, D + 0.1, 0.12), (0, 0, 0.06), plinth, bevel=0.012)
    tbox("hall", (W, D, H), (0, 0, 0.12 + H / 2), brick, bevel=0.012)
    for i in range(5):                                                  # darker brick courses
        tbox(f"course{i}", (W + 0.02, D + 0.02, 0.03), (0, 0, 0.30 + i * 0.2), brick2, bevel=0.004)
    tbox("cornice", (W + 0.1, D + 0.1, 0.07), (0, 0, 0.12 + H + 0.02), trim, bevel=0.01)
    ztop = 0.12 + H + 0.05
    for i, x in enumerate((-0.6, 0.0, 0.6)):                            # sawtooth roof: vertical glass face + sloped panel
        tbox(f"saw_glass{i}", (0.04, D - 0.1, 0.32), (x - 0.30, 0, ztop + 0.16), glass, bevel=0.004)
        tbox(f"saw{i}", (0.66, D - 0.05, 0.05), (x, 0, ztop + 0.16), roof, rot=(0, -28, 0), bevel=0.008)
    yf = -D / 2
    tbox("door_frame", (0.78, 0.06, 0.80), (-0.45, yf - 0.01, 0.12 + 0.40), trim, bevel=0.01)
    tbox("door", (0.68, 0.05, 0.74), (-0.45, yf - 0.035, 0.12 + 0.37), door, bevel=0.01)
    for i in range(6):
        tbox(f"slat{i}", (0.68, 0.055, 0.012), (-0.45, yf - 0.04, 0.12 + 0.10 + i * 0.12), roof, bevel=0.002)
    for i, x in enumerate((0.35, 0.72)):
        tbox(f"wf{i}", (0.30, 0.05, 0.34), (x, yf - 0.005, 0.12 + 0.70), trim, bevel=0.006)
        tbox(f"gf{i}", (0.24, 0.03, 0.28), (x, yf - 0.02, 0.12 + 0.70), glass, bevel=0.004)
    for s in (-1, 1):
        for i, y in enumerate((-0.3, 0.3)):
            tbox(f"ws{s}{i}", (0.05, 0.30, 0.34), (s * W / 2, y, 0.12 + 0.70), trim, bevel=0.006)
            tbox(f"gs{s}{i}", (0.03, 0.24, 0.28), (s * (W / 2 + 0.012), y, 0.12 + 0.70), glass, bevel=0.004)
    cx, cy, z0 = 0.0, 0.25, ztop + 0.05                                # chimney: tapered stack with stripes
    h = 3.3 - z0
    for i in range(8):
        z = z0 + i * h / 8
        r = 0.20 - 0.045 * (i / 8)
        mat = red if i in (5, 6) else (white if i == 4 or i == 7 else brick)
        k.stud(f"stack{i}", (cx, cy, z), (0, 0, 1), mat, r=r, h=h / 8 + 0.01, segs=20)
    k.stud("stack_rim", (cx, cy, 3.26), (0, 0, 1), plinth, r=0.21, h=0.05, segs=20)
    return k.join_all("factory")


if __name__ == "__main__":
    k.run(build)
