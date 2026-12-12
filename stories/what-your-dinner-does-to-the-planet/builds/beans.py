"""Bowl of baked beans for the explainer: 0.3 m wide, white bowl with a rim, tomato-sauce dome packed with beans."""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parts import cone, ell, k  # noqa: E402


def build():
    k.reset()
    W = k.flat("bowl", "#f2f1ec", rough=0.35)
    S = k.flat("sauce", "#a8391a", rough=0.45)
    Bn = k.flat("bean", "#c27a38", rough=0.5)
    Bd = k.flat("bean_dark", "#9c5524", rough=0.5)
    cone("bowl", (0, 0, 0), 0.2, 0.36, 0.24, W)
    k.ring("rim", (0, 0, 0.24), 0.36, 0.022, W, axis="Z")
    ell("sauce", (0, 0, 0.23), (0.335, 0.335, 0.11), S)
    rnd = random.Random(7)
    for i in range(34):
        a, r = rnd.uniform(0, 6.283), 0.3 * math.sqrt(rnd.random())
        x, y = r * math.cos(a), r * math.sin(a)
        z = 0.23 + 0.11 * math.sqrt(max(0.0, 1 - (r / 0.335) ** 2)) - 0.012
        ell(f"bean{i}", (x, y, z), (0.058, 0.036, 0.03), Bn if i % 3 else Bd,
            rot=(rnd.uniform(-20, 20), rnd.uniform(-20, 20), rnd.uniform(0, 180)), u=8, v=6)
    return k.join_all("beans")


if __name__ == "__main__":
    k.run(build)
