"""Library explainer prop: small office block 2.2 x 2.0 x 3.4 m, entrance faces -Y.
Parts: plinth, body, window grid on the front and both sides (frame + glass), glass door with canopy and step,
roof parapet, two rooftop AC units, a vent stack.
Built with asset-forge's build_kit (imported read-only via AF_KIT)."""
import math
import os
import sys

from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.environ["AF_KIT"])
import build_kit as k  # noqa: E402

W, D, H = 2.2, 2.0, 3.2


def tbox(name, size, centre, mat, bevel=0.01):
    ob = k.box(name, size, (0, 0, 0), mat, bevel=bevel)
    ob.data.transform(Matrix.Translation(Vector(centre)))
    return ob


def build():
    k.reset()
    body, trim = k.flat("o_body", "#8fa6b8", rough=0.8), k.flat("o_trim", "#e9edf0", rough=0.6)
    glass, dark = k.flat("o_glass", "#6fb7d6", rough=0.1), k.flat("o_dark", "#3a4650", rough=0.7)
    plinth, unit = k.flat("o_plinth", "#6d737a", rough=0.9), k.flat("o_unit", "#b9c0c6", rough=0.5, metal=0.4)
    tbox("plinth", (W + 0.1, D + 0.1, 0.2), (0, 0, 0.1), plinth, 0.015)
    tbox("body", (W, D, H), (0, 0, 0.2 + H / 2), body, 0.015)
    tbox("band", (W + 0.08, D + 0.08, 0.12), (0, 0, 0.2 + H - 0.06), trim, 0.01)
    tbox("parapet", (W + 0.06, D + 0.06, 0.18), (0, 0, 0.2 + H + 0.09), trim, 0.012)
    cols, rows = 3, 4
    for r in range(rows):
        z = 1.05 + r * 0.62
        for c in range(cols):
            x = (c - 1) * 0.66
            if r == 0 and c == 1:
                continue                                              # door sits here
            tbox(f"wf{r}{c}", (0.50, 0.05, 0.46), (x, -D / 2 + 0.01, z), trim, 0.008)
            tbox(f"gf{r}{c}", (0.42, 0.04, 0.38), (x, -D / 2 - 0.012, z), glass, 0.004)
        for s in (-1, 1):
            for c in range(2):
                y = -0.35 + c * 0.7
                tbox(f"ws{r}{c}{s}", (0.05, 0.50, 0.46), (s * (W / 2 + 0.0), y, z), trim, 0.008)
                tbox(f"gs{r}{c}{s}", (0.04, 0.42, 0.38), (s * (W / 2 + 0.012), y, z), glass, 0.004)
    tbox("door_frame", (0.62, 0.07, 0.98), (0, -D / 2 - 0.01, 0.2 + 0.49), dark, 0.01)
    tbox("door_glass", (0.50, 0.05, 0.88), (0, -D / 2 - 0.03, 0.2 + 0.44), glass, 0.006)
    tbox("door_bar", (0.03, 0.06, 0.88), (0, -D / 2 - 0.035, 0.2 + 0.44), dark, 0.004)
    tbox("canopy", (1.0, 0.45, 0.07), (0, -D / 2 - 0.2, 0.2 + 1.08), dark, 0.012)
    tbox("step", (0.9, 0.4, 0.06), (0, -D / 2 - 0.2, 0.23), plinth, 0.01)
    z0 = 0.2 + H + 0.18
    tbox("ac1", (0.6, 0.5, 0.3), (-0.5, 0.3, z0 + 0.15), unit, 0.02)
    tbox("ac2", (0.5, 0.45, 0.26), (0.5, -0.2, z0 + 0.13), unit, 0.02)
    k.stud("vent", (0.55, 0.55, z0), (0, 0, 1), unit, r=0.09, h=0.4)
    return k.join_all("office")


if __name__ == "__main__":
    k.run(build)
