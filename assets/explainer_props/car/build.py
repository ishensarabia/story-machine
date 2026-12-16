"""Library explainer prop: cartoon hatchback car, 4.2 m long, nose at -X, front of the scene = -Y.
Parts: lower body + cabin lofts, glass boxes, bumpers, 4 wheels (tyre ring + hub disc), headlights, tail lights.
Built with asset-forge's build_kit (imported read-only via AF_KIT)."""
import os
import sys

sys.path.insert(0, os.environ["AF_KIT"])
import build_kit as k  # noqa: E402


def build():
    k.reset()
    paint = k.flat("car_paint", "#d9422f", rough=0.35)
    dark = k.flat("car_dark", "#22262c", rough=0.6)
    glass = k.flat("car_glass", "#9fc7de", rough=0.1)
    chrome = k.flat("car_chrome", "#d8dde2", rough=0.25, metal=0.6)
    lamp = k.flat("car_lamp", "#fff3b0", rough=0.2)
    tail = k.flat("car_tail", "#a01616", rough=0.3)
    body = [(-2.10, 0.78, 0.40, 0.70), (-1.95, 0.84, 0.34, 0.86), (-1.20, 0.90, 0.30, 0.90),
            (0.80, 0.92, 0.30, 0.90), (1.80, 0.90, 0.32, 0.88), (2.10, 0.82, 0.40, 0.74)]
    k.loft("body", body, paint, ring=16, power=4.0)
    k.loft("cabin", [(-0.85, 1.10, 0.86, 0.70), (-0.45, 1.36, 0.86, 0.80), (0.80, 1.38, 0.86, 0.80),
                     (1.45, 1.12, 0.86, 0.72)], paint, ring=16, power=3.2)
    # windows: side glass, windscreen, rear glass
    for s in (-1, 1):
        k.box(f"win_{s}", (1.75, 0.02, 0.26), (0.28, s * 0.805, 1.15), glass, bevel=0.01)
    k.box("windscreen", (0.06, 1.30, 0.22), (-0.62, 0, 1.17), glass, bevel=0.01)
    k.box("rear_glass", (0.06, 1.30, 0.22), (1.27, 0, 1.12), glass, bevel=0.01)
    k.box("bumper_f", (0.12, 1.72, 0.18), (-2.12, 0, 0.46), dark, bevel=0.03)
    k.box("bumper_r", (0.12, 1.72, 0.18), (2.12, 0, 0.46), dark, bevel=0.03)
    k.box("grille", (0.04, 0.8, 0.14), (-2.12, 0, 0.66), chrome, bevel=0.01)
    for s in (-1, 1):
        k.box(f"head_{s}", (0.05, 0.30, 0.13), (-2.10, s * 0.62, 0.70), lamp, bevel=0.015)
        k.box(f"tail_{s}", (0.05, 0.30, 0.13), (2.11, s * 0.62, 0.72), tail, bevel=0.015)
    for x in (-1.30, 1.30):
        for s in (-1, 1):
            y = s * 0.80
            k.ring(f"tyre_{x}_{s}", (x, y, 0.36), 0.28, 0.10, dark, axis="Y")
            k.stud(f"hub_{x}_{s}", (x, s * 0.88, 0.36), (0, s, 0), chrome, r=0.20, h=0.04)
    return k.join_all("car")


if __name__ == "__main__":
    k.run(build)
