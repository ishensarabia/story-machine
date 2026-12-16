"""Library explainer prop: tall thermometer, 3.4 m. Scale: 1 deg C = 1.5 m above the base (z = 0), so 1.5 deg C is at
z 2.25 and 2 deg C at z 3.0. Back plate with an open groove between two rails (a red "mercury" shape, r 0.08, placed
at x 0, y -0.01, z 0.3 grows up inside it), red bulb at the bottom, ticks every 0.1 deg C (long every 0.5), cap on top.
Front faces -Y. Built with asset-forge's build_kit (imported read-only via AF_KIT)."""
import os
import sys

from mathutils import Matrix, Vector

sys.path.insert(0, os.environ["AF_KIT"])
import build_kit as k  # noqa: E402


def tbox(name, size, centre, mat, bevel=0.01):
    ob = k.box(name, size, (0, 0, 0), mat, bevel=bevel)
    ob.data.transform(Matrix.Translation(Vector(centre)))
    return ob


def build():
    k.reset()
    plate, rail = k.flat("t_plate", "#f4f6f8", rough=0.5), k.flat("t_rail", "#cfd6dc", rough=0.35)
    groove, red = k.flat("t_groove", "#9aa5ae", rough=0.5), k.flat("t_red", "#d62828", rough=0.35)
    tick, big = k.flat("t_tick", "#3a4650", rough=0.5), k.flat("t_big", "#1f2830", rough=0.5)
    tbox("plate", (0.62, 0.06, 3.4), (0, 0.02, 1.7 + 0.02), plate, 0.02)
    tbox("groove", (0.20, 0.02, 3.2), (0, -0.015, 0.3 + 1.6), groove, 0.004)
    for s in (-1, 1):
        tbox(f"rail{s}", (0.05, 0.08, 3.2), (s * 0.135, -0.01, 0.3 + 1.6), rail, 0.012)
    k.ring("bulb_ring", (0, -0.02, 0.30), 0.27, 0.035, rail, axis="Y")
    import math
    r0 = 0.26
    secs = [(r0 * math.sin(math.radians(a)), r0 * math.cos(math.radians(a)) + 0.012, -r0 * math.cos(math.radians(a)) - 0.012,
             r0 * math.cos(math.radians(a)) + 0.012) for a in range(-80, 81, 20)]
    bulb = k.loft("bulb", secs, red, ring=18, power=2.0)
    bulb.data.transform(Matrix.Translation(Vector((0, -0.02, 0.30))))
    tbox("cap", (0.34, 0.09, 0.12), (0, -0.0, 3.4 - 0.03), rail, 0.02)
    for i in range(1, 22):                                           # ticks: 0.1 C = 0.15 m
        z = i * 0.15
        if z > 3.2:
            break
        major = i % 5 == 0
        for s in (-1, 1):
            tbox(f"tick{i}_{s}", (0.10 if major else 0.06, 0.012, 0.016 if major else 0.01),
                 (s * (0.225 + (0.02 if major else 0)), -0.04, z), big if major else tick, 0.002)
    return k.join_all("thermometer")


if __name__ == "__main__":
    k.run(build)
