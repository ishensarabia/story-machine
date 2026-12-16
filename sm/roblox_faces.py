"""Our own face textures for R6 avatars in the Roblox Studio backend (original art, drawn here with PIL).

Faces are applied as the head's normal `face` Decal, so they wrap onto the curved head mesh like a real Roblox face.
Nothing is uploaded to Roblox: `install()` copies the PNGs into Studio's own content folder, where Luau reaches them
as rbxasset://textures/sm_faces/<hash>/<expression>.png. Studio updates create a new version folder (without our files), so
install() runs before every Studio session that uses faces; it is cheap and idempotent.

Drawn at 512 px (the built-in textures/face.png is 128) on a 4x supersampled canvas, then downsampled for clean
edges.

    python -m sm.roblox_faces            # draw + install + write a contact sheet to build/faces_sheet.png
"""
from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "roblox_faces"
SIZE = 512
SS = 4                                   # supersampling
INK = (28, 24, 24, 255)
WHITE = (250, 250, 248, 255)
MOUTH_IN = (70, 18, 22, 255)
TEAR = (120, 190, 255, 255)

EXPRESSIONS = ("neutral", "worried", "sad", "scared", "shocked", "happy", "laugh", "angry", "smirk")


# Expressions are designed on a 500 x 400 canvas (eyes at x 182 / 318, y 175), tuned on R6 heads with fringe hair;
# one uniform transform maps the design onto the texture (eyes land at y ~226: lower than the built-in face, which
# assumes a bald head and hides its brows under bangs).
K = 1.17
DX, DY = 250, 175            # design point ...
TX, TY = 256, 226            # ... lands here on the texture
L, R = 182, 318              # design eye centres


class Pen:
    """Draws in design coordinates on a supersampled RGBA texture."""

    def __init__(self):
        self.img = Image.new("RGBA", (SIZE * SS, SIZE * SS), (0, 0, 0, 0))

    @staticmethod
    def _pt(x, y):
        return (TX + (x - DX) * K) * SS, (TY + (y - DY) * K) * SS

    def _box(self, cx, cy, w, h):
        x, y = self._pt(cx, cy)
        hw, hh = w * K * SS / 2, h * K * SS / 2
        return [x - hw, y - hh, x + hw, y + hh]

    def pill(self, cx, cy, w, h, fill=INK, rot=0.0, round=0.5, outline=None, ow=0):
        """Rounded bar (corner radius = round x the short side), rotated rot degrees clockwise."""
        layer = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        r = min(w, h) * round * K * SS
        ImageDraw.Draw(layer).rounded_rectangle(self._box(cx, cy, w, h), radius=r, fill=fill,
                                                outline=outline, width=round_px(ow))
        if rot:
            layer = layer.rotate(-rot, resample=Image.BICUBIC, center=self._pt(cx, cy))
        self.img.alpha_composite(layer)

    def oval(self, cx, cy, w, h, fill=INK, outline=None, ow=0):
        ImageDraw.Draw(self.img).ellipse(self._box(cx, cy, w, h), fill=fill, outline=outline, width=round_px(ow))

    def frown(self, cx, cy, w, h, t):
        """Top half of a w x h ellipse outline (frown / arched brow), round caps; (cx, cy) = middle of the band."""
        ey = cy + h / 4 + t / 2                      # ellipse centre
        box = self._box(cx, ey, w + t, h + t)
        d = ImageDraw.Draw(self.img)
        d.arc(box, 180, 360, fill=INK, width=round_px(t))
        for sx in (-1, 1):
            d.ellipse(self._box(cx + sx * w / 2, ey, t, t), fill=INK)

    def smile(self, cx, cy, w, h, t):
        """Bottom half of a w x h ellipse outline (smile), round caps; (cx, cy) = middle of the band."""
        ey = cy - h / 4 - t / 2
        d = ImageDraw.Draw(self.img)
        d.arc(self._box(cx, ey, w + t, h + t), 0, 180, fill=INK, width=round_px(t))
        for sx in (-1, 1):
            d.ellipse(self._box(cx + sx * w / 2, ey, t, t), fill=INK)

    def grin(self, cx, cy, w, h):
        """Open laughing mouth: a filled half-ellipse (flat top), tongue at the bottom."""
        d = ImageDraw.Draw(self.img)
        box = self._box(cx, cy - h / 2, w, h * 2)
        d.pieslice(box, 0, 180, fill=MOUTH_IN)
        d.ellipse(self._box(cx, cy + h * 0.3, w * 0.42, h * 0.36), fill=(226, 96, 104, 255))   # tongue, inside
        d.pieslice(box, 0, 180, outline=INK, width=round_px(8))

    def drop(self, cx, cy, w, h, fill=TEAR):
        """Tear / sweat drop: round bottom, pointed top."""
        d = ImageDraw.Draw(self.img)
        d.ellipse(self._box(cx, cy + h / 2 - w / 2, w, w), fill=fill)
        a, b, c = self._pt(cx - w / 2, cy + h / 2 - w / 2), self._pt(cx + w / 2, cy + h / 2 - w / 2), self._pt(cx, cy - h / 2)
        d.polygon([a, b, c], fill=fill)

    def wide_eye(self, cx, cy, d, pupil, dx=0, dy=0):
        self.oval(cx, cy, d + 7, d + 7, fill=WHITE, outline=INK, ow=7)
        self.oval(cx + dx, cy + dy, pupil, pupil)

    def result(self) -> Image.Image:
        return self.img.resize((SIZE, SIZE), Image.LANCZOS)


def round_px(w):
    return int(round(w * K * SS))


def _neutral(p: Pen):
    p.pill(L, 175, 36, 58)
    p.pill(R, 175, 36, 58)
    p.pill(250, 300, 64, 12)


def _worried(p: Pen):
    p.pill(L, 180, 34, 52)
    p.pill(R, 180, 34, 52)
    p.pill(L - 4, 108, 72, 13, rot=-16)          # inner brow ends raised
    p.pill(R + 4, 108, 72, 13, rot=16)
    p.frown(256, 302, 70, 34, 11)                # small uneasy frown, a touch off centre


def _sad(p: Pen):
    p.pill(L, 188, 32, 44)
    p.pill(R, 188, 32, 44)
    p.pill(L - 2, 122, 74, 13, rot=-24)
    p.pill(R + 2, 122, 74, 13, rot=24)
    p.frown(250, 312, 104, 60, 12)
    p.drop(R + 6, 238, 15, 30)


def _scared(p: Pen):
    p.wide_eye(L, 178, 70, 20, dy=4)
    p.wide_eye(R, 178, 70, 20, dy=4)
    p.pill(L - 4, 96, 70, 13, rot=-18)
    p.pill(R + 4, 96, 70, 13, rot=18)
    # clenched open mouth, teeth showing
    p.pill(250, 302, 99, 41, fill=MOUTH_IN, round=0.45, outline=INK, ow=7)
    p.pill(250, 293, 74, 9, fill=WHITE, round=0.3)
    p.drop(396, 140, 16, 28)                     # sweat drop


def _shocked(p: Pen):
    p.wide_eye(L, 182, 80, 22)
    p.wide_eye(R, 182, 80, 22)
    p.frown(L, 106, 76, 40, 12)                  # brows arched high
    p.frown(R, 106, 76, 40, 12)
    p.oval(250, 304, 64, 78, fill=MOUTH_IN, outline=INK, ow=8)


BLUSH = (255, 140, 140, 90)


def _happy(p: Pen):
    p.pill(L, 172, 36, 60)
    p.pill(R, 172, 36, 60)
    p.smile(250, 290, 120, 64, 12)
    p.oval(L - 44, 248, 54, 26, fill=BLUSH)
    p.oval(R + 44, 248, 54, 26, fill=BLUSH)


def _laugh(p: Pen):
    p.frown(L, 172, 62, 38, 13)                  # eyes squeezed shut: ^ ^
    p.frown(R, 172, 62, 38, 13)
    p.grin(250, 286, 132, 62)
    p.oval(L - 44, 240, 56, 28, fill=BLUSH)
    p.oval(R + 44, 240, 56, 28, fill=BLUSH)


def _angry(p: Pen):
    p.pill(L, 184, 36, 46)
    p.pill(R, 184, 36, 46)
    p.pill(L + 4, 128, 82, 17, rot=22)           # inner brow ends pulled down
    p.pill(R - 4, 128, 82, 17, rot=-22)
    p.frown(250, 302, 92, 40, 13)


def _smirk(p: Pen):
    p.pill(L, 180, 36, 44)
    p.pill(R, 180, 36, 44)
    p.pill(L + 2, 132, 78, 15, rot=14)           # one brow low, one raised
    p.pill(R, 106, 78, 15, rot=-14)
    p.pill(246, 302, 70, 13, rot=-6)             # mouth pulled up on one side
    p.pill(292, 288, 44, 13, rot=-38)


DRAW = {"neutral": _neutral, "worried": _worried, "sad": _sad, "scared": _scared, "shocked": _shocked,
        "happy": _happy, "laugh": _laugh, "angry": _angry, "smirk": _smirk}


def draw_all(out: Path = OUT) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for name in EXPRESSIONS:
        pen = Pen()
        DRAW[name](pen)
        path = out / f"{name}.png"
        pen.result().save(path, optimize=True)
        paths.append(path)
    return paths


def studio_content_dirs() -> list[Path]:
    """content/ folders of installed Roblox Studio versions (the ones holding RobloxStudioBeta.exe)."""
    base = Path(os.environ.get("LOCALAPPDATA", "")) / "Roblox" / "Versions"
    return [d / "content" for d in base.glob("*") if (d / "RobloxStudioBeta.exe").is_file()]


def install(paths: list[Path] | None = None) -> str:
    """Copy the face PNGs to <studio>/content/textures/sm_faces/<hash>/ for every installed Studio version and
    return the rbxasset:// folder for Luau (ReplicatedStorage.SM_Faces attribute "Root").

    Studio caches rbxasset files by path for the whole session, so a redrawn face needs a new folder name: the
    folder is named after a hash of the PNGs, and older folders are removed."""
    paths = paths or draw_all()
    dirs = studio_content_dirs()
    if not dirs:
        raise RuntimeError("Roblox Studio install not found under %LOCALAPPDATA%\\Roblox\\Versions")
    h = hashlib.sha1()
    for p in sorted(paths):
        h.update(p.name.encode() + p.read_bytes())
    tag = h.hexdigest()[:10]
    for content in dirs:
        base = content / "textures" / "sm_faces"
        dest = base / tag
        dest.mkdir(parents=True, exist_ok=True)
        for p in paths:
            shutil.copyfile(p, dest / p.name)
        for old in base.iterdir():
            if old != dest:
                shutil.rmtree(old) if old.is_dir() else old.unlink()
    return f"rbxasset://textures/sm_faces/{tag}/"


def shot_faces(story: dict) -> dict[str, dict[str, str]]:
    """{shot id: {Studio model name: expression}} from each shot's cast[].face; characters name their Studio model
    with "studio" (default SM_<Key>). A character keeps its last face until a later shot changes it."""
    names = {k: v.get("studio", f"SM_{k.capitalize()}") for k, v in story.get("characters", {}).items()}
    out = {}
    for sh in story.get("shots", []):
        out[sh["id"]] = {names[c["who"]]: c["face"] for c in sh.get("cast", []) if c.get("face") and c["who"] in names}
    return out


def contact_sheet(paths: list[Path], dest: Path, skin=(234, 184, 146, 255)) -> Path:
    """All faces side by side on skin colour, for a quick look."""
    tile = 256
    sheet = Image.new("RGBA", (tile * len(paths), tile), skin)
    for i, p in enumerate(paths):
        sheet.alpha_composite(Image.open(p).resize((tile, tile), Image.LANCZOS), (i * tile, 0))
    dest.parent.mkdir(parents=True, exist_ok=True)
    sheet.convert("RGB").save(dest)
    return dest


if __name__ == "__main__":
    ps = draw_all()
    print("[sm] faces installed:", install(ps))
    print("[sm] sheet:", contact_sheet(ps, ROOT / "build" / "faces_sheet.png"))
