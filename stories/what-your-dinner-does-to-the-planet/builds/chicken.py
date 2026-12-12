"""Hen for the explainer. 0.8 m tall, faces -Y: plump white body, wings, fanned tail, red comb + wattle,
orange beak, legs with three toes."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parts import ell, k  # noqa: E402


def build():
    k.reset()
    W = k.flat("feather", "#f1eee6", rough=0.9)
    W2 = k.flat("feather2", "#dcd7ca", rough=0.9)
    O = k.flat("orange", "#e8901c", rough=0.6)
    R = k.flat("red", "#c4281f", rough=0.6)
    D = k.flat("dark", "#18120f", rough=0.5)
    eyeb, iris, pupil = k.flat("eye_white", "#f2f0ea"), k.flat("iris", "#c26a12"), k.flat("pupil", "#0b0907")

    ell("body", (0, 0.02, 0.4), (0.24, 0.3, 0.24), W, rot=(-12, 0, 0))
    ell("breast", (0, -0.14, 0.38), (0.2, 0.16, 0.2), W)
    ell("neck", (0, -0.2, 0.58), (0.1, 0.1, 0.17), W)
    ell("head", (0, -0.23, 0.74), (0.1, 0.11, 0.1), W)
    for sx in (-1, 1):
        ell(f"wing{sx}", (sx * 0.235, 0.04, 0.4), (0.05, 0.2, 0.15), W2, rot=(-14, 0, sx * -8))
        k.eye(f"eye{sx}", (sx * 0.085, -0.28, 0.76), 0.028, eyeb, iris, pupil, look=(sx * 0.9, -0.6, 0))
        for i, dx in enumerate((-0.05, 0, 0.05)):      # toes
            k.box(f"toe{sx}{i}", (0.022, 0.12, 0.02), (sx * 0.09 + dx * 0.6, -0.07 + (-0.02 if i == 1 else 0.0), 0.012),
                  O, bevel=0.004, rot_z=dx * 450)
        k.box(f"leg{sx}", (0.035, 0.035, 0.2), (sx * 0.09, 0, 0.12), O, bevel=0.006)
    # tail fan
    for i, (dx, rz, h) in enumerate(((-0.1, 20, 0.3), (0, 0, 0.36), (0.1, -20, 0.3))):
        ell(f"tail{i}", (dx, 0.33, 0.55), (0.04, 0.05, h / 2 + 0.05), W2 if i != 1 else W, rot=(-25, 0, rz))
    # beak (two wedges), comb, wattle
    k.box("beak_top", (0.07, 0.09, 0.035), (0, -0.345, 0.745), O, bevel=0.008)
    k.box("beak_bot", (0.055, 0.07, 0.025), (0, -0.335, 0.71), O, bevel=0.006)
    for i, (y, h) in enumerate(((-0.27, 0.06), (-0.225, 0.09), (-0.18, 0.06))):
        ell(f"comb{i}", (0, y, 0.83 + h / 2 - 0.02), (0.022, 0.03, h / 2 + 0.02), R)
    ell("wattle", (0, -0.31, 0.66), (0.02, 0.02, 0.04), R)
    return k.join_all("chicken")


if __name__ == "__main__":
    k.run(build)
