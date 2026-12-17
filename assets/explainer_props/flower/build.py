"""Library explainer prop: single flower on a stem with leaves, head looks toward -Y and up; variant 0 daisy, 1 poppy, 2 sunflower, 3 pink cosmos, 4 cornflower, 5 wilted brown.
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
    P.flower(list(P.FLOWERS)[V % 6], seed=V + 1)
    return k.join_all("flower")


if __name__ == "__main__":
    k.run(build)
