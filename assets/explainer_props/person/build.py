"""Library explainer prop: stylised standing person (~1.84 m with hair), arms slightly out, front faces -Y.
Story model "variant" 0-5 (env AF_VARIANT) picks skin tone, hair style (short / long / bun / fringe) and outfit colours,
so a crowd is a crowd of different people. Tens digit = pose: 10s walking, 20s looking up, 30s reaching forward;
40s / 50s / 60s = the same standing / walking / looking-up poses as a plain one-colour figurine (units digit: 0 ivory, 1 lime). Parts: rounded lofts for legs, torso, neck, head, arms; shoes with soles;
k.eye eyes (ball + iris + pupil + catchlight), brows, nose, smile, ears, hair cap + back hair, belt, collar.
Built with asset-forge's build_kit (imported read-only via AF_KIT)."""
import os
import sys

from mathutils import Matrix

sys.path.insert(0, os.environ["AF_KIT"])
import build_kit as k  # noqa: E402

N = int(os.environ.get("AF_VARIANT", "0"))
MODE, V = (N // 10, N % 10 % 6) if N >= 10 else (0, N % 6)
MONO = MODE >= 4
POSE = {0: "stand", 1: "walk", 2: "up", 3: "reach", 4: "stand", 5: "walk", 6: "up"}.get(MODE, "stand")
SKIN = ["#f1c9a5", "#c98e63", "#8d5a3b", "#e8b48f", "#5e3a27", "#f5d6b8"][V]
HAIR = ["#2b1d14", "#101010", "#6b3a1d", "#d6a441", "#1a1210", "#8c3b24"][V]
STYLE = ["short", "long", "bun", "fringe", "long", "short"][V]
SHIRT = ["#2e86ab", "#e4572e", "#76b041", "#f3a712", "#a23b72", "#4b5fbf"][V]
PANTS = ["#2f3a4f", "#3b3b3b", "#5a4a3a", "#2f3a4f", "#4a3a58", "#3b4f3e"][V]


def vloft(name, secs, mat, ring=14, power=2.4):
    """Upright rounded loft. secs: [(z, half_width_x, half_depth_y, centre_x, centre_y)] from low to high z."""
    ob = k.loft(name, [(z, cy + hd, cy - hd, hw, cx) for (z, hw, hd, cx, cy) in secs], mat, ring=ring, power=power)
    ob.data.transform(Matrix(((0, 1, 0, 0), (0, 0, 1, 0), (1, 0, 0, 0), (0, 0, 0, 1))))   # loft X -> up, Y -> X, Z -> Y
    return ob


def build():
    k.reset()
    skin = k.flat("p_skin", SKIN, rough=0.65)
    hair = k.flat("p_hair", HAIR, rough=0.45)
    shirt = k.flat("p_shirt", SHIRT, rough=0.7)
    pants = k.flat("p_pants", PANTS, rough=0.75)
    shoe = k.flat("p_shoe", "#f4f1ea", rough=0.5)
    sole = k.flat("p_sole", "#3b3f46", rough=0.6)
    dark = k.flat("p_dark", "#7a2f2f", rough=0.5)
    belt = k.flat("p_belt", "#2a2622", rough=0.5)
    ball, iris, pupil = k.flat("eye_ball", "#fbfaf6", 0.2), k.flat("eye_iris", "#5a3a22", 0.3), \
        k.flat("eye_pupil", "#0d0d12", 0.2)

    if MONO:                                                       # figurine: one colour, slightly darker hair / eyes
        c, c2 = (("#efe6d0", "#d8ccb0"), ("#b9cf5e", "#9db548"))[V % 2]
        skin = shirt = pants = shoe = k.flat("p_mono", c, rough=0.8)
        hair = sole = dark = belt = ball = iris = pupil = k.flat("p_mono2", c2, rough=0.8)

    for s in (-1, 1):                                              # legs, shoes
        x = s * 0.085
        leg = k.mark()
        vloft(f"leg{s}", [(0.09, 0.052, 0.055, x, 0), (0.45, 0.062, 0.064, x, 0), (0.93, 0.078, 0.088, x, 0)], pants)
        vloft(f"shoe{s}", [(0.0, 0.056, 0.115, x, -0.035), (0.06, 0.062, 0.115, x, -0.035),
                           (0.105, 0.052, 0.075, x, -0.01)], shoe, power=2.8)
        vloft(f"sole{s}", [(0.0, 0.058, 0.118, x, -0.035), (0.022, 0.060, 0.118, x, -0.035)], sole, power=3.2)
        if POSE == "walk":
            k.turn(leg, (x, 0, 0.93), (s * 24, 0, 0))
    vloft("hips", [(0.88, 0.165, 0.095, 0, 0), (0.98, 0.165, 0.095, 0, 0)], pants, power=3.0)
    vloft("torso", [(0.96, 0.150, 0.092, 0, 0), (1.08, 0.142, 0.088, 0, 0), (1.30, 0.170, 0.096, 0, 0),
                    (1.46, 0.205, 0.100, 0, 0)], shirt, power=3.0)
    vloft("belt", [(0.945, 0.153, 0.095, 0, 0), (0.985, 0.153, 0.095, 0, 0)], belt, power=3.0)
    vloft("neck", [(1.43, 0.052, 0.052, 0, 0), (1.56, 0.050, 0.050, 0, 0)], skin)
    vloft("collar", [(1.43, 0.085, 0.07, 0, 0), (1.47, 0.075, 0.065, 0, 0)], shirt, power=2.6)

    for s in (-1, 1):                                              # arms: built straight down, then swung out
        m = k.mark()
        x = s * 0.222
        vloft(f"sleeve{s}", [(1.17, 0.052, 0.054, x, 0), (1.31, 0.060, 0.062, x, 0), (1.45, 0.068, 0.070, x, 0)], shirt)
        vloft(f"forearm{s}", [(0.93, 0.040, 0.042, x, 0), (1.05, 0.046, 0.048, x, 0), (1.18, 0.052, 0.054, x, 0)], skin)
        vloft(f"hand{s}", [(0.855, 0.030, 0.036, x, 0), (0.90, 0.042, 0.046, x, 0), (0.94, 0.042, 0.046, x, 0)], skin)
        k.turn(m, (x, 0, 1.43), (0, -s * 9, 0))
        if POSE == "walk":
            k.turn(m, (x, 0, 1.43), (-s * 26, 0, 0))
        elif POSE == "reach" and s == 1:
            k.turn(m, (x, 0, 1.43), (-72, 0, 0))

    # head (face front = -Y)
    head = k.mark()
    vloft("head", [(1.54, 0.060, 0.070, 0, 0), (1.58, 0.095, 0.100, 0, 0), (1.66, 0.118, 0.122, 0, 0),
                   (1.74, 0.112, 0.118, 0, 0), (1.80, 0.070, 0.078, 0, 0)], skin, ring=20, power=2.2)
    for s in (() if MONO else (-1, 1)):
        k.eye(f"eye{s}", (s * 0.044, -0.108, 1.675), 0.021, ball, iris, pupil, look=(s * 0.12, -1, 0.02))
        k.box(f"brow{s}", (0.045, 0.012, 0.010), (s * 0.044, -0.116, 1.715), hair, bevel=0.003)
        vloft(f"ear{s}", [(1.64, 0.012, 0.028, s * 0.122, 0), (1.67, 0.016, 0.032, s * 0.124, 0),
                          (1.70, 0.012, 0.026, s * 0.122, 0)], skin)
    if MONO:
        for s in (-1, 1):
            vloft(f"ear{s}", [(1.64, 0.012, 0.028, s * 0.122, 0), (1.70, 0.012, 0.026, s * 0.122, 0)], skin)
    k.box("nose", (0.022, 0.030, 0.040), (0, -0.125, 1.64), skin, bevel=0.009)
    if not MONO:
        k.horn("mouth", k.arc_pts((-0.034, -0.116, 1.598), (0.034, -0.116, 1.598), bend=(0, 0, -1), amount=0.35, n=6),
               dark, w=0.006, d=0.004, tip_w=0.0035)

    # hair: top cap above the brows + back piece behind the head (front of the face stays free)
    vloft("hair_cap", [(1.725, 0.118, 0.122, 0, 0.004), (1.765, 0.120, 0.126, 0, 0.004),
                       (1.815, 0.100, 0.108, 0, 0.004), (1.845, 0.055, 0.060, 0, 0.004)], hair, ring=18, power=2.2)
    vloft("hair_back", [(1.58, 0.100, 0.060, 0, 0.066), (1.66, 0.126, 0.080, 0, 0.056),
                        (1.74, 0.126, 0.088, 0, 0.040)], hair, ring=16, power=2.4)
    if STYLE == "long":
        vloft("hair_long", [(1.30, 0.105, 0.050, 0, 0.078), (1.44, 0.122, 0.060, 0, 0.078),
                            (1.58, 0.128, 0.075, 0, 0.072)], hair, ring=16, power=2.4)
    elif STYLE == "bun":
        vloft("bun", [(1.84, 0.040, 0.040, 0, 0.055), (1.88, 0.058, 0.058, 0, 0.055), (1.93, 0.030, 0.030, 0, 0.055)],
              hair, ring=14, power=2.2)
    elif STYLE == "fringe":
        k.box("fringe", (0.19, 0.030, 0.035), (0, -0.112, 1.738), hair, bevel=0.012)
    if POSE == "up":
        k.turn(head, (0, 0.03, 1.54), (-32, 0, 0))
    return k.join_all("person")


if __name__ == "__main__":
    k.run(build)
