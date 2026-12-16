"""Library explainer prop: cartoon airliner, ~10 m long, nose at -X, wings along Y, belly at z ~ 0.7.
Parts: fuselage loft, cockpit glass, swept wings, two engines, tail fin + stabilisers, window row.
Built with asset-forge's build_kit (imported read-only via AF_KIT)."""
import os
import sys

sys.path.insert(0, os.environ["AF_KIT"])
import build_kit as k  # noqa: E402


def build():
    k.reset()
    white = k.flat("plane_white", "#f2f4f6", rough=0.4)
    blue = k.flat("plane_blue", "#1f4f9a", rough=0.4)
    grey = k.flat("plane_grey", "#8a929b", rough=0.5)
    glass = k.flat("plane_glass", "#2b3a4a", rough=0.15)
    fus = [(-5.0, 2.1, 1.6, 0.25), (-4.6, 2.6, 1.2, 0.70), (-3.8, 2.95, 0.95, 1.00), (-2.0, 3.05, 0.90, 1.10),
           (2.0, 3.05, 0.90, 1.10), (3.8, 2.85, 1.10, 0.90), (4.7, 2.55, 1.55, 0.45), (5.0, 2.40, 1.75, 0.22)]
    k.loft("fuselage", fus, white, ring=20, power=2.2)
    k.loft("belly_stripe", [(-3.6, 1.45, 0.92, 1.02), (-2.0, 1.40, 0.88, 1.12), (2.0, 1.40, 0.88, 1.12),
                            (3.6, 1.55, 1.10, 0.92)], blue, ring=20, power=2.2)
    k.box("cockpit", (0.5, 1.2, 0.30), (-4.25, 0, 2.62), glass, bevel=0.04)
    for s in (-1, 1):
        k.box(f"wing{s}", (2.4, 4.2, 0.16), (0.6, s * 3.7, 1.25), white, bevel=0.04, rot_z=-s * 24)
        k.box(f"wingtip{s}", (0.9, 0.5, 0.5), (1.9, s * 5.3, 1.45), blue, bevel=0.05, rot_z=-s * 24)
        k.loft(f"engine{s}", [(-0.9, 0.95, 0.35, 0.50, s * 2.8), (-0.8, 1.05, 0.25, 0.60, s * 2.8),
                              (0.6, 1.05, 0.25, 0.60, s * 2.8), (0.9, 0.95, 0.35, 0.48, s * 2.8)],
               grey, ring=16, power=2.2)
        k.box(f"hstab{s}", (1.4, 2.0, 0.12), (4.4, s * 1.5, 2.55), white, bevel=0.03, rot_z=-s * 22)
    k.box("fin", (1.7, 0.16, 1.9), (4.2, 0, 3.35), blue, bevel=0.05, rot_z=0)
    for i in range(14):
        for s in (-1, 1):
            k.box(f"win_{i}_{s}", (0.22, 0.03, 0.26), (-3.0 + i * 0.52, s * 1.09, 2.30), glass, bevel=0.008)
    return k.join_all("plane")


if __name__ == "__main__":
    k.run(build)
