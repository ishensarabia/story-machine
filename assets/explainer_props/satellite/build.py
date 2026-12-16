"""Library explainer prop: cartoon Earth-observation satellite, wings along X, dish pointing -Y (toward the camera).
Parts: gold body box, two solar wings with grid lines, arms, white dish (stud) on a short mast, small antenna.
Built with asset-forge's build_kit (imported read-only via AF_KIT)."""
import os
import sys

sys.path.insert(0, os.environ["AF_KIT"])
import build_kit as k  # noqa: E402


def build():
    k.reset()
    gold = k.flat("sat_gold", "#d9a93a", rough=0.3, metal=0.5)
    cell = k.flat("sat_cell", "#1b3f7a", rough=0.2, metal=0.2)
    line = k.flat("sat_line", "#9fb8d8", rough=0.3)
    white = k.flat("sat_white", "#f1f3f5", rough=0.35)
    grey = k.flat("sat_grey", "#7d868f", rough=0.4, metal=0.5)
    k.box("body", (0.7, 0.7, 0.8), (0, 0, 0.6), gold, bevel=0.04)
    for s in (-1, 1):
        k.box(f"arm{s}", (0.5, 0.06, 0.06), (s * 0.6, 0, 0.6), grey, bevel=0.01)
        k.box(f"wing{s}", (1.5, 0.04, 0.8), (s * 1.6, 0, 0.6), cell, bevel=0.01)
        for i in range(1, 5):
            k.box(f"vl{s}{i}", (0.014, 0.012, 0.8), (s * 1.6 - 0.75 + i * 0.3, -0.026, 0.6), line, bevel=0.002)
        k.box(f"hl{s}", (1.5, 0.012, 0.014), (s * 1.6, -0.026, 0.6), line, bevel=0.002)
    k.box("mast", (0.06, 0.3, 0.06), (0, -0.4, 0.8), grey, bevel=0.01)
    k.stud("dish", (0, -0.6, 0.8), (0, -1, 0), white, r=0.28, h=0.07)
    k.box("antenna", (0.03, 0.03, 0.4), (0.25, 0, 1.2), grey, bevel=0.005)
    return k.join_all("satellite")


if __name__ == "__main__":
    k.run(build)
