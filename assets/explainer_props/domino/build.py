"""Library explainer prop: domino tile standing upright, 0.8 m wide (x), 0.22 m thick (y), 1.6 m tall.
Pips on the -Y face: 5 on the top half (a "5"), 3 on the bottom half; a dark groove across the middle and a thin
darker edge strip. Built with asset-forge's build_kit (imported read-only via AF_KIT)."""
import os
import sys

sys.path.insert(0, os.environ["AF_KIT"])
import build_kit as k  # noqa: E402


def build():
    k.reset()
    ivory, edge = k.flat("d_ivory", "#f3ecd8", rough=0.45), k.flat("d_edge", "#d8cfb4", rough=0.5)
    pip, groove = k.flat("d_pip", "#202428", rough=0.4), k.flat("d_groove", "#3a3f45", rough=0.5)
    k.box("body", (0.80, 0.22, 1.60), (0, 0, 0.80), ivory, bevel=0.035)
    k.box("edge", (0.78, 0.224, 0.06), (0, 0, 0.03), edge, bevel=0.01)
    k.box("groove", (0.74, 0.012, 0.025), (0, -0.112, 0.80), groove, bevel=0.003)
    y = -0.114
    for dx, dz in ((-0.2, 1.25), (0.2, 1.25), (0.0, 1.07), (-0.2, 0.89), (0.2, 0.89)):   # five
        k.stud(f"p5_{dx}_{dz}", (dx, y, dz), (0, -1, 0), pip, r=0.065, h=0.018, segs=18)
    for dx, dz in ((-0.2, 0.60), (0.0, 0.40), (0.2, 0.20)):                               # three on a diagonal
        k.stud(f"p3_{dx}_{dz}", (dx, y, dz), (0, -1, 0), pip, r=0.065, h=0.018, segs=18)
    return k.join_all("domino")


if __name__ == "__main__":
    k.run(build)
