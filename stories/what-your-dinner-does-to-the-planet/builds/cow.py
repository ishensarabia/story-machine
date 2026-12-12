"""Dairy cow for the meat/environment explainer. 1.7 m tall to the horn tips, 2.1 m long, faces -Y.
Parts: white body + neck, brown patches (proud 1 cm), 4 legs + dark hooves, head + pink muzzle + nostrils, eyes,
ears, horns, udder, tail with a tuft."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parts import cone, ell, k  # noqa: E402


def build():
    k.reset()
    W = k.flat("hide", "#ece9df", rough=0.85)
    B = k.flat("patch", "#4a2b1c", rough=0.9)
    P = k.flat("pink", "#e29a92", rough=0.7)
    D = k.flat("dark", "#241d19", rough=0.6)
    H = k.flat("horn", "#e3d6b4", rough=0.5)
    eyeb, iris, pupil = k.flat("eye_white", "#f2f0ea"), k.flat("iris", "#5a3a1c"), k.flat("pupil", "#0b0907")

    k.box("body", (0.95, 1.5, 0.78), (0, 0.1, 0.97), W, bevel=0.1)
    k.box("belly", (0.82, 1.2, 0.3), (0, 0.1, 0.68), W, bevel=0.06)
    k.box("neck", (0.58, 0.55, 0.62), (0, -0.7, 1.12), W, bevel=0.07)
    # brown patches, a hair proud of the hide so they never share a plane
    k.box("patch_side_r", (0.97, 0.55, 0.4), (0, 0.38, 1.05), B, bevel=0.05)
    k.box("patch_side_l", (0.97, 0.4, 0.32), (0, -0.2, 0.95), B, bevel=0.05)
    k.box("patch_back", (0.5, 0.5, 0.8), (-0.1, -0.12, 0.98), B, bevel=0.05)
    k.box("patch_rump", (0.7, 0.34, 0.5), (0.06, 0.7, 1.08), B, bevel=0.05)
    for sx in (-1, 1):
        for sy, name in ((-0.52, "f"), (0.62, "b")):
            x = sx * 0.3
            k.box(f"leg_{name}{sx}", (0.2, 0.22, 0.56), (x, sy, 0.36), W, bevel=0.035)
            k.box(f"hoof_{name}{sx}", (0.23, 0.25, 0.09), (x, sy - 0.005, 0.045), D, bevel=0.02)
    # head
    k.box("head", (0.5, 0.46, 0.5), (0, -1.0, 1.2), W, bevel=0.07)
    k.box("head_patch", (0.52, 0.2, 0.28), (0, -0.9, 1.3), B, bevel=0.04)
    k.box("muzzle", (0.38, 0.22, 0.26), (0, -1.28, 1.08), P, bevel=0.05)
    for sx in (-1, 1):
        k.box(f"nostril{sx}", (0.06, 0.03, 0.05), (sx * 0.1, -1.395, 1.1), D, bevel=0.005)
        k.eye(f"eye{sx}", (sx * 0.19, -1.2, 1.27), 0.065, eyeb, iris, pupil, look=(sx * 0.35, -1, 0))
        k.box(f"ear{sx}", (0.22, 0.09, 0.12), (sx * 0.37, -0.95, 1.33), B, bevel=0.03, rot_z=-sx * 18)
        base = (sx * 0.17, -0.93, 1.43)
        tip = (sx * 0.3, -0.93, 1.68)
        k.horn(f"horn{sx}", k.arc_pts(base, tip, bend=(sx, 0, 0.3), amount=0.09), H, w=0.085, d=0.085, tip_w=0.01)
    ell("udder", (0, 0.58, 0.55), (0.19, 0.24, 0.13), P)
    for sx in (-0.07, 0.07):
        ell(f"teat{sx}", (sx, 0.6, 0.4), (0.025, 0.025, 0.06), P)
    # tail
    k.box("tail", (0.06, 0.06, 0.78), (0, 0.9, 0.9), W, bevel=0.01)
    ell("tuft", (0, 0.9, 0.5), (0.07, 0.07, 0.13), B)
    return k.join_all("cow")


if __name__ == "__main__":
    k.run(build)
