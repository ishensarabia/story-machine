"""Library explainer prop: cartoon honey bee, head at -X, about 1.25 m long at height 0.75; the wings are a separate object (beat them with the flap move).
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
    import bpy
    amber, dark = k.flat("bee_amber", "#f7b21b", 0.5), k.flat("bee_dark", "#33241f", 0.5)
    fur, fur2 = k.flat("bee_fur", "#f2c25a", 0.8), k.flat("bee_fur2", "#dd9a2e", 0.8)
    wing, vein = k.flat("bee_wing", "#d8efff", 0.3), k.flat("bee_vein", "#7fa9c9", 0.5)
    pollen, blush = k.flat("bee_pollen", "#ffd93b", 0.7), k.flat("bee_blush", "#f08a5a", 0.7)
    ball, iris, pupil = k.flat("eye_ball", "#fdfcf8", 0.2), k.flat("eye_iris", "#7a4a1e", 0.3), \
        k.flat("eye_pupil", "#0d0d12", 0.2)
    root = Vector((0.02, 0, 0.62))
    for s in (-1, 1):                                   # wings first: joined into their own object, origin at the root
        for nm, L, w, yaw, up in (("fore", 0.50, 0.21, 62, 34), ("hind", 0.34, 0.16, 32, 26)):
            at = P.M((0, s * 0.04, 0), (0, 0, s * yaw)) @ P.M(rot=(0, -up, 0))
            P.leaf(f"{nm}{s}", L, w, wing, at, curl=0.05, point=0, thick=0.035)
            for dy in (-0.22, 0.0, 0.22):
                P.tube(f"{nm}v{s}{dy}", [at @ Vector((L * t, dy * w * math.sin(math.pi * t) * 1.6,
                                                      0.05 * L * t * t + 0.0075)) for t in (0.04, 0.3, 0.55, 0.8)],
                       0.0035, vein, segs=2)
    parts = list(k.PARTS)
    k.PARTS.clear()
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    wings = bpy.context.view_layer.objects.active
    wings.name = "wings"

    cx, hl, R, n = 0.34, 0.36, 0.205, 7                 # abdomen: n stripes sliced from one egg shape

    def rad(x):
        return R * math.sqrt(max(0.0, 1 - ((x - cx) / hl) ** 2)) * (1.08 - 0.28 * (x - cx) / hl)
    mark = len(k.PARTS)
    for i in range(n):
        x0 = cx - hl + 2 * hl * i / n
        secs = []
        for j in range(7):
            x = x0 + 2 * hl / n * j / 6
            r = max(rad(x), 0.004) * (1.0 if i % 2 else 1.035)
            secs.append((x, r, -r, r))
        k.loft(f"stripe{i}", secs, dark if i % 2 else amber, ring=12, power=2.0)
    k.spike("sting", (0.685, 0, 0), (0.775, 0, 0), dark, w=0.035)
    P.move_since(mark, P.M((0, 0, 0.47), (0, 12, 0)))
    P.ell("thorax", (-0.04, 0, 0.50), (0.185, 0.18, 0.18), fur)
    rnd = random.Random(4)
    for i in range(150):                                # fuzzy collar
        z = rnd.uniform(-0.75, 1)
        a = rnd.uniform(0, math.tau)
        q = math.sqrt(1 - z * z)
        d = Vector((q * math.cos(a), q * math.sin(a), z))
        b = Vector((-0.04, 0, 0.50)) + Vector((d.x * 0.175, d.y * 0.17, d.z * 0.17))
        k.spike(f"fur{i}", b, b + d * rnd.uniform(0.035, 0.06) + Vector((0.02, 0, 0)),
                fur2 if i % 3 == 0 else fur, w=0.034)
    P.ell("head", (-0.295, 0, 0.50), (0.135, 0.165, 0.155), amber)
    P.ell("cap", (-0.270, 0, 0.545), (0.130, 0.150, 0.125), dark)
    P.ell("snout", (-0.395, 0, 0.445), (0.050, 0.070, 0.048), fur)
    for s in (-1, 1):
        k.eye(f"eye{s}", (-0.372, s * 0.088, 0.535), 0.066, ball, iris, pupil, look=(-1, s * 0.42, 0.05),
              iris_frac=0.68)
        P.ell(f"blush{s}", (-0.386, s * 0.108, 0.447), (0.018, 0.026, 0.018), blush)
        P.tube(f"ant{s}", k.arc_pts((-0.33, s * 0.05, 0.64), (-0.50, s * 0.12, 0.74), bend=(0.2, 0, 1), amount=0.45,
                                    n=7), 0.011, dark)
        P.ell(f"antb{s}", (-0.50, s * 0.12, 0.74), (0.027,) * 3, dark)
        for i, (x, dx) in enumerate(((-0.14, -0.07), (-0.02, 0.0), (0.08, 0.10))):
            P.tube(f"leg{s}{i}", [(x, s * 0.11, 0.39), (x + dx * 0.6, s * 0.20, 0.32), (x + dx, s * 0.215, 0.20),
                                  (x + dx * 1.5 - 0.03, s * 0.20, 0.13)], 0.020, dark, r_end=0.010)
        P.ell(f"pollen{s}", (0.175, s * 0.235, 0.225), (0.055, 0.042, 0.065), pollen)
    P.tube("smile", k.arc_pts((-0.437, -0.040, 0.440), (-0.437, 0.040, 0.440), bend=(0, 0, -1), amount=0.4, n=7),
           0.005, dark, segs=3)
    out = k.join_all("bee")
    wings.location = root + k.OFFSET
    return out


if __name__ == "__main__":
    k.run(build)
