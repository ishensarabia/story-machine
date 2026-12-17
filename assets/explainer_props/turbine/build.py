"""Library explainer prop: wind turbine, hub at z 5.2, three blades of 1.75 m as a separate rotor (turn them with the rotor move); front faces -Y.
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
    w, w2, red = k.flat("w_w", "#f5f0e2", .5), k.flat("w_g", "#c9cdc4", .6), k.flat("w_l", "#b9cf5e", .6)
    hub = (0, -.42, 5.2)
    for i in range(3):
        m = len(k.PARTS)
        k.loft(f"blade{i}", [(.08, .06, -.06, .07), (.35, .05, -.05, .17), (.9, .035, -.035, .13), (1.5, .02, -.02, .07), (1.75, .008, -.008, .02)],
               w, ring=12, power=2.0)
        k.loft(f"tip{i}", [(1.45, .025, -.025, .077), (1.6, .019, -.019, .057)], red, ring=12, power=2.0)
        P.move_since(m, P.M(hub) @ P.M(rot=(0, 90 + 120 * i, 0)) @ P.M(rot=(62, 0, 0)))
    P.ell("nose", (hub[0], hub[1] - .06, hub[2]), (.17, .24, .17), w)
    put = P.separate("rotor", hub)
    P.lathe("tower", [(0, 0), (.21, 0), (.20, .1), (.10, 5.1), (0, 5.12)], w, segs=18)
    P.lathe("foot", [(0, 0), (.42, 0), (.42, .1), (.36, .14), (0, .14)], w2, segs=18)
    P.lathe("ringl", [(.168, 1.6), (.176, 1.62), (.172, 1.8), (.164, 1.82)], red, segs=18)
    k.box("nacelle", (.34, .85, .34), (0, .05, 5.2), w, bevel=.08)
    k.box("door", (.16, .02, .36), (0, -.205, .36), w2, bevel=.01)
    out = k.join_all("turbine")
    put()
    return out


if __name__ == "__main__":
    k.run(build)
