"""Library explainer prop: clothing-store rail 1.6 m wide: nine shirts and dresses on hangers turned toward the viewer, folded piles and shoe boxes below; front faces -Y.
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

TEE = [(-.17, .52), (-.06, .56), (0, .535), (.06, .56), (.17, .52), (.27, .36), (.19, .31), (.15, .38), (.155, 0), (-.155, 0),
       (-.15, .38), (-.19, .31), (-.27, .36)]
DRESS = [(-.13, .72), (-.07, .76), (0, .70), (.07, .76), (.13, .72), (.11, .50), (.10, .42), (.22, 0), (-.22, 0), (-.10, .42), (-.11, .50)]


def build():
    k.reset()
    metal, wood = k.flat("r_metal", "#2c3a33", 0.4), k.flat("r_wood", "#c79a63", 0.7)
    iv = k.flat("r_ivory", "#efe6d0", 0.7)
    cols = [k.flat(f"c{i}", c, 0.8) for i, c in enumerate(["#cf5b3e", "#f0e7d2", "#2f5c44", "#e9b44c", "#3d5f8f", "#a9c25a",
                                                         "#8a4a5e", "#2a2f2c", "#d98a6a"])]
    for s in (-1, 1):
        P.tube(f"post{s}", [(s * 0.8, 0, 0.05), (s * 0.8, 0, 0.9), (s * 0.8, 0, 1.72)], 0.022, metal, segs=8)
        k.box(f"foot{s}", (0.06, 0.62, 0.05), (s * 0.8, 0, 0.025), metal, bevel=0.01)
        P.ell(f"knob{s}", (s * 0.8, 0, 1.73), (0.034,) * 3, metal)
    P.tube("rail", [(-0.8, 0, 1.66), (0, 0, 1.66), (0.8, 0, 1.66)], 0.018, metal, segs=8)
    k.box("base", (1.56, 0.46, 0.04), (0, 0, 0.24), wood, bevel=0.008)
    for i in range(9):
        x = -0.66 + i * 0.165
        m = len(k.PARTS)
        dress = i in (2, 6)
        shape = DRESS if dress else TEE
        top = shape[1][1]
        P.plate(f"cl{i}", shape, 0.045, cols[i], bevel=0.012)
        if not dress and i % 2 == 0:                     # chest stripe / print
            k.box(f"st{i}", (0.29, 0.052, 0.05), (0, 0, 0.25), cols[(i + 1) % 9], bevel=0.004)
        if dress:
            k.box(f"blt{i}", (0.21, 0.055, 0.03), (0, 0, 0.43), cols[(i + 3) % 9], bevel=0.004)
        P.tube(f"hk{i}", [(0, 0, top - 0.03), (0, 0, top + 0.05), (0.028, 0, top + 0.085), (0, 0, top + 0.112), (-0.02, 0, top + 0.095)],
               0.006, metal, segs=4)
        P.tube(f"hb{i}", [(-0.14, 0, top - 0.035), (0, 0, top + 0.012), (0.14, 0, top - 0.035)], 0.010, wood, segs=4)
        P.move_since(m, P.M((x, 0, 1.655 - top - 0.10), (0, 0, 52)))
    for i, x in enumerate((-0.6, -0.28, 0.06)):           # folded piles
        for j in range(4):
            k.box(f"fold{i}{j}", (0.27 - 0.01 * (j % 2), 0.32, 0.04), (x, 0, 0.282 + j * 0.043), cols[(i * 4 + j * 2 + 1) % 9], bevel=0.015)
    for j in range(2):                                    # shoe boxes
        k.box(f"sb{j}", (0.32, 0.3, 0.11), (0.48, 0, 0.317 + j * 0.125), [cols[2], cols[5]][j], bevel=0.006)
        k.box(f"sl{j}", (0.335, 0.315, 0.03), (0.48, 0, 0.362 + j * 0.125), iv, bevel=0.006)
    return k.join_all("clothes_rack")


if __name__ == "__main__":
    k.run(build)
