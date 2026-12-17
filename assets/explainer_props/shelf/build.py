"""Library explainer prop: supermarket shelf unit 1.7 m wide, 4 shelves full of products, price tags, header sign, front faces -Y; variant 0 colourful packaged goods, 1 fresh + plant-based (vegetables, jars, plant milk, lime header), 2 plain ivory packs with ONE bright row at eye level (z 1.15-1.45).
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

W = 1.7
SH = [0.12, 0.52, 0.90, 1.28]                            # shelf tops


def carton(n, x, y, z, w, h, c, lab, rnd):
    k.box(n, (w, 0.13, h), (x, y, z + h / 2), c, bevel=0.006)
    k.box(n + "l", (w * 0.8, 0.008, h * 0.36), (x, y - 0.067, z + h * 0.52), lab, bevel=0.002)


def can(n, x, y, z, r, h, c, lab, rnd):
    P.lathe(n, [(0, 0), (r * 0.94, 0), (r, 0.01), (r, h - 0.01), (r * 0.94, h), (0, h)], lab, c=(x, y, z), segs=10)
    P.lathe(n + "l", [(r * 1.02, h * 0.2), (r * 1.03, h * 0.5), (r * 1.02, h * 0.8)], c, c=(x, y, z), segs=10)


def bottle(n, x, y, z, r, h, c, lab, rnd):
    P.lathe(n, P.round_prof([(0, 0), (r, 0.0), (r, h * 0.55), (r * 0.85, h * 0.68), (r * 0.36, h * 0.82), (r * 0.36, h)]),
            c, c=(x, y, z), segs=10)
    P.lathe(n + "l", [(r * 1.03, h * 0.16), (r * 1.04, h * 0.3), (r * 1.03, h * 0.46)], lab, c=(x, y, z), segs=10)
    P.lathe(n + "c", [(0, 0), (r * 0.42, 0), (r * 0.42, h * 0.08), (0, h * 0.08)], lab, c=(x, y, z + h * 0.97), segs=8)


def jar(n, x, y, z, r, h, c, lab, rnd):
    P.lathe(n, P.round_prof([(0, 0), (r * 0.9, 0.005), (r, h * 0.2), (r, h * 0.7), (r * 0.8, h * 0.85)]), c, c=(x, y, z),
            segs=12)
    P.lathe(n + "c", [(0, 0), (r * 0.86, 0), (r * 0.86, h * 0.16), (0, h * 0.16)], lab, c=(x, y, z + h * 0.84), segs=12)


def veg(n, kind, x, y, z, rnd, M_):
    if kind == "carrot":
        for i in range(5):
            xx = x - 0.08 + i * 0.04
            k.spike(f"{n}{i}", (xx, y + 0.02, z + 0.16), (xx + rnd.uniform(-.01, .01), y - 0.07, z + 0.02), M_["orange"], w=0.036)
            for j in range(3):
                P.leaf(f"{n}{i}{j}", 0.11, 0.028, M_["green"], P.M((xx, y + 0.02, z + 0.16), (0, -70 + 15 * j, 60 + 40 * j)))
    elif kind in ("tomato", "apple", "pepper"):
        c = {"tomato": "red", "apple": "lime", "pepper": "yellow"}[kind]
        for i, (dx, dy, dz) in enumerate([(-.075, 0, 0), (0, 0, 0), (.075, 0, 0), (-.038, 0, .06), (.038, 0, .06), (0, 0, .115),
                                          (-.038, -.07, 0), (.038, -.07, 0)]):
            P.ell(f"{n}{i}", (x + dx, y + dy, z + dz + 0.04), (0.042, 0.042, 0.039), M_[c], u=8, v=6)
            P.ell(f"{n}s{i}", (x + dx, y + dy, z + dz + 0.08), (0.013, 0.013, 0.007), M_["green"], u=5, v=3)
    else:                                                # lettuce heads
        for s in (-1, 1):
            for i in range(9):
                P.leaf(f"{n}{s}{i}", 0.13, 0.10, M_["green" if i % 2 else "lime"],
                       P.M((x + s * 0.06, y - 0.02, z + 0.02), (0, -35 - 5 * (i % 4), i * 40)), curl=0.5, point=0)
            P.ell(f"{n}h{s}", (x + s * 0.06, y - 0.02, z + 0.08), (0.05, 0.05, 0.055), M_["lime"], u=8, v=6)


def build():
    k.reset()
    rnd = random.Random(5 + V)
    frame, board = k.flat("s_frame", "#2c3a33", 0.6), k.flat("s_board", "#e9e0ca", 0.7)
    back = k.flat("s_back", "#cfc6ae", 0.8)
    head = k.flat("s_head", ["#c8452f", "#8fb046", "#2c3a33"][V], 0.6)
    tag, ink = k.flat("s_tag", "#fffaf0", 0.6), k.flat("s_ink", "#2a2f2c", 0.6)
    pal = {n: k.flat("g_" + n, c, 0.5) for n, c in dict(
        red="#cf3f2e", orange="#ee8a2c", yellow="#f2c037", green="#4d8a3c", lime="#a9c94f", blue="#3f77b5", purple="#7d4f9a",
        ivory="#efe6d0", grey="#d9cfb8", brown="#8a5a36", white="#faf6ea", teal="#3a9188").items()}
    for s in (-1, 1):
        k.box(f"side{s}", (0.04, 0.46, 1.72), (s * (W / 2 - 0.02), 0, 0.86), frame, bevel=0.008)
    k.box("back", (W - 0.08, 0.02, 1.60), (0, 0.20, 0.86), back, bevel=0)
    k.box("plinth", (W - 0.08, 0.42, 0.09), (0, 0, 0.045), frame, bevel=0.006)
    k.box("header", (W + 0.04, 0.08, 0.22), (0, -0.16, 1.82), head, bevel=0.02)
    if V == 1:                                           # leaf emblem
        for s in (-1, 1):
            P.leaf(f"em{s}", 0.15, 0.085, pal["white"], P.M((0, -0.205, 1.765), (0, 0, 0)) @ P.M(rot=(90, -55 if s > 0 else -125, 0)), curl=0)
    elif V == 0:                                         # burst emblems: special offer
        for x in (-0.5, 0, 0.5):
            pts = [(x + (0.085 if i % 2 else 0.055) * math.cos(math.tau * i / 20), 1.82 + (0.085 if i % 2 else 0.055) * math.sin(math.tau * i / 20)) for i in range(20)]
            P.plate(f"burst{x}", pts, 0.02, pal["yellow"])
            P.move_since(len(k.PARTS) - 1, P.M((0, -0.208, 0)))
    for si, z in enumerate(SH):
        k.box(f"shelf{si}", (W - 0.08, 0.42, 0.03), (0, -0.01, z - 0.015), board, bevel=0.004)
        k.box(f"rail{si}", (W - 0.08, 0.018, 0.055), (0, -0.228, z - 0.02), ink if V != 1 else pal["green"], bevel=0.003)
        hot = V == 2 and si == 2
        x, i = -W / 2 + 0.12, 0
        while x < W / 2 - 0.10:
            n = f"p{si}_{i}"
            if V == 1 and si in (1, 2):
                veg(n, ["lettuce", "tomato", "carrot", "pepper", "apple"][(i + si * 2) % 5], x + 0.06, -0.08, z, rnd, pal)
                step = 0.30
            else:
                if V == 2 and not hot:
                    c, lab = pal["ivory"], pal["grey"]
                elif V == 1:
                    c, lab = pal[rnd.choice(["white", "lime", "brown", "orange", "green"])], pal[rnd.choice(["green", "lime", "ivory"])]
                else:
                    c = pal[["red", "yellow", "orange", "red", "blue", "purple", "yellow", "red"][(i * 3 + si) % 8]]
                    lab = pal[["white", "red", "yellow", "ivory"][(i + si) % 4]]
                    lab = pal["white"] if lab is c else lab
                kind = [carton, can, bottle, jar][(i // 3 + si) % 4] if V != 2 else [carton, bottle, carton][(i // 4) % 3]
                w = {carton: 0.13, can: 0.048, bottle: 0.045, jar: 0.056}[kind]
                h = {carton: 0.25, can: 0.13, bottle: 0.28, jar: 0.16}[kind] * rnd.uniform(0.96, 1.04)
                for row, y in enumerate((-0.12, 0.06)):
                    kind(f"{n}_{row}", x, y, z, w, h, c, lab, rnd)
                    if kind in (can, jar):               # stacked two high
                        kind(f"{n}_{row}b", x, y, z + h, w, h, c, lab, rnd)
                step = {carton: 0.145, can: 0.112, bottle: 0.108, jar: 0.128}[kind]
            x += step
            i += 1
        for j in range(5):
            xx = -W / 2 + 0.24 + j * 0.31
            k.box(f"tag{si}{j}", (0.10, 0.008, 0.05), (xx, -0.241, z - 0.02), pal["yellow"] if (hot or (V == 0 and j % 2)) else tag, bevel=0.002)
            k.box(f"tagi{si}{j}", (0.05, 0.004, 0.014), (xx - 0.01, -0.2465, z - 0.02), ink, bevel=0)
    return k.join_all("shelf")


if __name__ == "__main__":
    k.run(build)
