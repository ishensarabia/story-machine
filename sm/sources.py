"""Study reference badges: shot "source" shows which paper a claim comes from, in a small card under the captions.

    "source": {"journal": "Nature", "year": 2026, "title": "The contribution of ...", "page": "sources/x.jpg"}

`page` (optional, relative to the story folder) is a picture of the paper's real first page. Without it a plain document
icon is drawn: never make up a page. Neighbouring shots with the same source share one badge that stays on screen."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
TOP, BOX_H, PAD = 1392, 156, 16          # below the one-word captions (bottom ~1360), above the apps' own buttons
THUMB = (96, 124)
MAX_W = 800
BOLD, TEXT = "C:/Windows/Fonts/ARLRDBD.TTF", "C:/Windows/Fonts/arial.ttf"
FADE = 0.2


def _wrap(text: str, font, width: int, lines: int) -> list[str]:
    out, cur = [], ""
    for w in text.split():
        if font.getlength(f"{cur} {w}".strip()) <= width:
            cur = f"{cur} {w}".strip()
        else:
            out.append(cur)
            cur = w
    out.append(cur)
    if len(out) > lines:
        out = out[:lines]
        while out[-1] and font.getlength(out[-1] + "…") > width:
            out[-1] = out[-1].rsplit(" ", 1)[0] if " " in out[-1] else out[-1][:-1]
        out[-1] = out[-1].rstrip(" :,;") + "…"
    return out


def _thumb(src: dict, story_dir: Path) -> Image.Image:
    if src.get("page"):
        im = Image.open(story_dir / src["page"]).convert("RGB")
        h = int(im.width * THUMB[1] / THUMB[0])                    # top of the page: journal + title
        return im.crop((0, 0, im.width, min(h, im.height))).resize(THUMB, Image.LANCZOS).convert("RGBA")
    im = Image.new("RGBA", THUMB, "#F4F1EA")
    d = ImageDraw.Draw(im)
    d.rectangle((14, 16, 66, 26), fill="#3A7BD5")
    for i, y in enumerate(range(42, 110, 12)):
        d.rectangle((14, y, 82 if i % 3 != 2 else 58, y + 4), fill="#B9B4A8")
    return im


def badge(src: dict, story_dir: Path) -> Image.Image:
    """Full-frame transparent layer (1080x1920) with the card."""
    f1, f2 = ImageFont.truetype(BOLD, 36), ImageFont.truetype(TEXT, 27)
    head = f"{src['journal']}, {src['year']}"
    room = MAX_W - 3 * PAD - THUMB[0] - 10
    lines = _wrap(src["title"], f2, room, 2)
    tw = max([f1.getlength(head)] + [f2.getlength(x) for x in lines])
    w = int(3 * PAD + THUMB[0] + 10 + tw)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x = (W - w) // 2
    d.rounded_rectangle((x, TOP, x + w, TOP + BOX_H), 26, fill=(28, 31, 35, 232), outline=(255, 255, 255, 50), width=2)
    layer.alpha_composite(_thumb(src, story_dir), (x + PAD, TOP + PAD))
    tx = x + 2 * PAD + THUMB[0] + 6
    y = TOP + (BOX_H - (44 + 33 * len(lines))) // 2
    d.text((tx, y), head, font=f1, fill="#FFFFFF")
    for i, line in enumerate(lines):
        d.text((tx, y + 46 + 33 * i), line, font=f2, fill="#C3C8CE")
    return layer


def spans(story: dict, tl: dict) -> list[tuple[dict, float, float]]:
    shots = {s["id"]: s for s in story["shots"]}
    out: list = []
    for t in tl["shots"]:
        src, a, b = shots.get(t["id"], {}).get("source"), t["start"], t["start"] + t["dur"]
        if not src:
            continue
        if out and out[-1][0] == src and abs(out[-1][2] - a) < 0.05:
            out[-1] = (src, out[-1][1], b)
        else:
            out.append((src, a, b))
    return out


def ffmpeg_layers(story: dict, tl: dict, story_dir: Path, work: Path, first_input: int) -> tuple[list, list[str]]:
    """(extra ffmpeg inputs, filter steps) that lay every badge over [v0]; the last step outputs [v<count>]."""
    inputs, steps = [], []
    for i, (src, a, b) in enumerate(spans(story, tl)):
        png, d = work / f"source_{i}.png", b - a
        badge(src, story_dir).save(png)
        inputs += ["-loop", "1", "-framerate", str(tl["fps"]), "-t", f"{d:.3f}", "-i", png.name]
        steps.append(f"[{first_input + i}:v]format=rgba,fade=in:st=0:d={FADE}:alpha=1,"
                     f"fade=out:st={d - FADE:.3f}:d={FADE}:alpha=1,setpts=PTS+{a:.3f}/TB[s{i}]")
        steps.append(f"[v{i}][s{i}]overlay=eof_action=pass:enable='between(t,{a:.3f},{b:.3f})'[v{i + 1}]")
    return inputs, steps


def burn_stills(story: dict, story_dir: Path, stills_dir: Path, only: set | None = None) -> None:
    for s in story.get("shots", []):
        img = stills_dir / f"{s['id']}.jpg"
        if s.get("source") and img.exists() and (not only or s["id"] in only):
            im = Image.open(img).convert("RGBA")
            im.alpha_composite(badge(s["source"], story_dir).resize(im.size, Image.LANCZOS))
            im.convert("RGB").save(img, quality=92)
