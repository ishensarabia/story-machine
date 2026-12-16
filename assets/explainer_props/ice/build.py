"""Library explainer prop: ice formation (glacier / ice-sheet stand-in), ~2.4 m wide, 2.3 m tall.
Parts: dark rock slab, six hexagonal ice crystals of different heights (two blues alternating) each with a
snow-white cap. Built with asset-forge's build_kit (imported read-only via AF_KIT)."""
import os
import sys

sys.path.insert(0, os.environ["AF_KIT"])
import build_kit as k  # noqa: E402


def build():
    k.reset()
    ice, deep = k.flat("ice_light", "#bfe6f2", rough=0.15), k.flat("ice_deep", "#7fc3dd", rough=0.2)
    snow, rock = k.flat("ice_snow", "#f6fbff", rough=0.6), k.flat("ice_rock", "#6b6f76", rough=0.9)
    k.box("rock", (2.4, 1.6, 0.35), (0, 0, 0.175), rock, bevel=0.06)
    k.box("rock2", (1.2, 0.9, 0.22), (-0.9, -0.5, 0.11), rock, bevel=0.05)
    spec = [(-0.7, 0.10, 1.6, 0.38), (0.0, -0.10, 2.0, 0.45), (0.7, 0.15, 1.4, 0.36),
            (-0.25, 0.45, 1.1, 0.30), (0.35, -0.50, 0.9, 0.28), (-0.9, -0.35, 0.8, 0.26)]
    for i, (x, y, h, r) in enumerate(spec):
        lean = 0.08 * (-1) ** i
        k.crystal(f"ice{i}", (x, y, 0.3), (x + lean, y, 0.3 + h), deep if i % 2 else ice, r=r, sides=6, tip_frac=0.3)
        k.crystal(f"cap{i}", (x + lean * 0.7, y, 0.3 + h * 0.72), (x + lean, y, 0.3 + h * 1.01), snow, r=r * 0.55,
                  sides=6, tip_frac=0.5)
    return k.join_all("ice")


if __name__ == "__main__":
    k.run(build)
