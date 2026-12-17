"""Library explainer prop: freestanding doorway 1.3 m wide on two steps, door standing open, glowing inside; people can walk into it (+Y); variant 0 ivory frame with a terracotta door, 1 forest-green frame with a lime door; front faces -Y, sill z 0.16.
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

def build():
    k.reset()
    fr, fr2, dr, inner = [("#efe6d0", "#d6c9aa", "#c4643f", "#ffd9a0"), ("#2f5c44", "#24483a", "#a9c94f", "#f2f5c8")][V % 2]
    fr, fr2, dr = k.flat("d_fr", fr, .7), k.flat("d_fr2", fr2, .7), k.flat("d_dr", dr, .6)
    inner, brass = k.flat("d_in", inner, .9), k.flat("d_brass", "#d8a640", .3)
    k.box("step1", (1.7, .95, .08), (0, -.12, .04), fr2, bevel=.012)
    k.box("step2", (1.45, .7, .08), (0, -.02, .12), fr, bevel=.012)
    for s in (-1, 1):
        k.box(f"jamb{s}", (.16, .26, 2.0), (s * .57, .1, 1.16), fr, bevel=.015)
        k.box(f"base{s}", (.2, .3, .18), (s * .57, .1, .25), fr2, bevel=.012)
        k.box(f"cap{s}", (.2, .3, .09), (s * .57, .1, 2.12), fr2, bevel=.012)
        k.box(f"flute{s}", (.05, .02, 1.6), (s * .57, -.035, 1.2), fr2, bevel=.008)
    k.box("lintel", (1.36, .3, .16), (0, .1, 2.24), fr, bevel=.015)
    k.box("cornice", (1.52, .38, .07), (0, .1, 2.35), fr2, bevel=.015)
    k.box("cornice2", (1.40, .34, .05), (0, .1, 2.41), fr, bevel=.012)
    k.box("glowpane", (.98, .02, 1.96), (0, .21, 1.14), inner, bevel=0)
    a = len(k.PARTS)                                      # door leaf, hinged on the right, swung toward the viewer
    k.box("leaf", (.92, .05, 1.9), (-.46, 0, .95), dr, bevel=.01)
    for j, (z, h) in enumerate(((.42, .56), (1.27, .86))):
        for s in (-1, 1):
            k.box(f"panel{j}{s}", (.32, .066, h), (-.46 + s * .2, 0, z), fr2, bevel=.012)
            k.box(f"paneli{j}{s}", (.24, .078, h - .1), (-.46 + s * .2, 0, z), dr, bevel=.012)
    P.ell("knob", (-.84, -.055, .95), (.035, .035, .035), brass)
    P.move_since(a, P.M((.49, -.04, .165), (0, 0, 108)))
    return k.join_all("doorway")


if __name__ == "__main__":
    k.run(build)
