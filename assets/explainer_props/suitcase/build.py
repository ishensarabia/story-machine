"""Library explainer prop: hard-shell travel suitcase, 0.5 x 0.24 x 0.7 m, front faces -Y.
Parts: shell, two straps, zip seam, telescoping handle, carry handle, 4 wheels, three round stickers.
Built with asset-forge's build_kit (imported read-only via AF_KIT)."""
import os
import sys

sys.path.insert(0, os.environ["AF_KIT"])
import build_kit as k  # noqa: E402


def build():
    k.reset()
    shell = k.flat("case_shell", "#1fa3a8", rough=0.35)
    dark = k.flat("case_dark", "#20262b", rough=0.55)
    strap = k.flat("case_strap", "#f2b134", rough=0.5)
    metal = k.flat("case_metal", "#cfd5da", rough=0.3, metal=0.6)
    reds = k.flat("case_red", "#e04a3a", rough=0.4)
    white = k.flat("case_white", "#f6f2e8", rough=0.4)
    k.box("shell", (0.50, 0.24, 0.62), (0, 0, 0.41), shell, bevel=0.05)
    k.box("seam", (0.012, 0.246, 0.60), (0, 0, 0.41), dark, bevel=0.003)
    for z in (0.26, 0.56):
        k.box(f"strap{z}", (0.52, 0.255, 0.035), (0, 0, z), strap, bevel=0.008)
    for s in (-1, 1):
        k.box(f"rail{s}", (0.02, 0.03, 0.22), (s * 0.12, 0.05, 0.80), metal, bevel=0.005)
    k.box("grip", (0.28, 0.035, 0.03), (0, 0.05, 0.915), dark, bevel=0.01)
    k.box("carry", (0.16, 0.04, 0.03), (0, 0, 0.745), dark, bevel=0.012)
    for sx in (-1, 1):
        for sy in (-1, 1):
            k.box(f"wheel_{sx}_{sy}", (0.06, 0.05, 0.08), (sx * 0.19, sy * 0.07, 0.04), dark, bevel=0.02)
    k.stud("sticker1", (-0.12, -0.12, 0.50), (0, -1, 0), reds, r=0.06, h=0.006)
    k.stud("sticker2", (0.10, -0.12, 0.38), (0, -1, 0), white, r=0.05, h=0.006)
    k.stud("sticker3", (-0.06, -0.12, 0.28), (0, -1, 0), strap, r=0.045, h=0.006)
    return k.join_all("suitcase")


if __name__ == "__main__":
    k.run(build)
