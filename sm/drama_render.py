"""Drama engine (`"engine": "drama"`): photoreal AI stills with slow camera moves, for dialogue-driven short dramas.

Per shot: a prompt is built from the story's characters (fixed appearance text), the shot's location, framing, cast
expressions and `image` description -> FLUX.1 schnell in ComfyUI makes one 9:16 picture (build/images/<id>.png,
cached by prompt + seed, so reruns only make what changed) -> the camera move (push_in, pan_left, ...) is a smooth
crop over that picture, written as frames for the normal assembly (build/<quality>/<id>/f_%04d.jpg).

Character consistency comes only from repeating each character's exact `look` text in every prompt; identity
reference models (PuLID / FLUX Kontext / Qwen-Image-Edit) are the planned upgrade (docs/drama-story-schema.md).
Reroll one picture: give the shot a new "seed" and run stills again (only that shot is regenerated).
"""
from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

from PIL import Image

GEN_W, GEN_H = 864, 1536                     # exact 9:16, multiple of 16 (FLUX latent); ~1.3 MP
OUT = {"preview": (540, 960), "final": (1080, 1920)}
# Picture model: Z-Image Turbo (Apache 2.0) looks like real people; FLUX schnell kept as a fallback ("flux", 4 steps).
# Compared 2026-11-26 on the same prompts + seed: schnell = big eyes, waxy AI faces; Z-Image = real proportions/skin.
IMAGE_MODEL = "zimage"
STEPS = 8 if IMAGE_MODEL == "zimage" else 4  # both are distilled: Z-Image Turbo 8 steps, schnell 4
# FLUX: T5 on the CPU so FLUX fits the 16 GB GPU (~70 s/picture instead of ~170 s streamed). Z-Image's Qwen3-4B text
# encoder (4.3 GB) fits on the GPU next to the 7 GB model.
CLIP_DEVICE = "cpu" if IMAGE_MODEL == "flux" else "default"

# "Real footage" style (2026-11-26): the old "cinematic film still, 35mm, film grain" wording gave a heavy amber/teal
# AI-art look; this one gives everyday locations, natural light and true colours, closer to live-action micro-dramas.
# Don't name cameras/equipment in it: Z-Image draws them into the scene (a tripod camera appeared next to Daniel).
STYLE = ("a real still frame from a live-action vertical short drama series, real actors, ordinary everyday location, soft natural daylight and practical indoor lights, "
         "true-to-life neutral colors, realistic skin texture with pores, fine lines and slight imperfections, "
         "natural hair flyaways, candid unposed moment, slight handheld framing, sharp focus on the face, "
         "realistic photo, not CGI, not a 3D render, not an illustration, no heavy color grading, no neon")
STYLE_INSERT = ("a real macro still frame from a live-action drama series, close detail of an object on a surface, "
                "shallow depth of field, soft natural light, true-to-life colors, realistic photo, not CGI")
# Establishing shots of the place itself (2026-11-28): STYLE's "real actors" put a person into every picture, so a
# series never cut away to its locations and felt like a run of portraits.
STYLE_PLACE = ("a real still frame from a live-action drama series, an empty location with no people in it, "
               "{light}, true-to-life colors, realistic photo, not CGI, not a 3D render, not an illustration, "
               "no heavy color grading, no neon")
# STYLE's light. A story's `lights` {location: "..."} (or a shot's `light`) replaces it: night scenes came out as
# bright daylight because this daylight wording was in every prompt.
DEFAULT_LIGHT = "soft natural daylight and practical indoor lights"
NO_TEXT = "no text, no captions, no watermark, no logo"
FRAMING = {
    "close": "close-up portrait, the face and shoulders fill the upper frame, eyes in focus",
    "medium": "medium shot from the waist up",
    "two_shot": "medium two-shot of two people in the same frame",
    "over_shoulder": "over-the-shoulder shot, the near person's shoulder and back of the head blurred in the "
                     "foreground, the other person facing the camera in focus",
    "wide": "wide establishing shot, people small in the scene",
    "establishing": "wide establishing shot of the place itself, nobody in the frame, the location fills the frame",
    "insert": "tabletop macro detail shot seen from above, the object fills the frame, fingertips at the edge of frame",
}
MOVES = {"push_in", "pull_out", "pan_left", "pan_right", "tilt_up", "tilt_down", "drift", "static", "handheld"}
REACT_AT = 0.55                              # a reaction cutaway starts at this share of the shot by default
DEFAULT_AMOUNT = 0.10                        # zoom / travel as a share of the frame over the whole shot


# ------------------------------------------------------------------ prompts

def _clean(t: str) -> str:
    return " ".join(str(t or "").split()).strip().rstrip(".")


def shot_prompt(story: dict, shot: dict) -> str:
    """The FLUX prompt for one shot. Each character's `look` is repeated word for word so they stay recognisable."""
    chars = story.get("characters") or {}
    locs = story.get("locations") or {}
    frame_kind = shot.get("shot", "medium")
    cast = shot.get("cast") or []
    people = []
    sides = ["on the left", "on the right"] if len(cast) == 2 and frame_kind in ("two_shot", "wide") else []
    for k, c in enumerate(cast):
        ch = chars.get(c.get("who"), {})
        bits = [_clean(ch.get("look"))]
        if c.get("expression"):
            bits.append(f"expression: {_clean(c['expression'])}")
        if c.get("action"):
            bits.append(_clean(c["action"]))
        where = f"{sides[k]}: " if sides else ""
        people.append(where + ", ".join(b for b in bits if b))
    # Inserts get their own style: STYLE's "real actors ... focus on the face" made Z-Image add a (random) person to
    # every object close-up, and it ignores "no face" (negatives don't work with cfg 1).
    light = shot.get("light") or (story.get("lights") or {}).get(shot.get("location"))
    if frame_kind == "insert":
        style = STYLE_INSERT if not light else STYLE_INSERT.replace("soft natural light", _clean(light))
    elif frame_kind == "establishing":
        style = STYLE_PLACE.format(light=_clean(light) if light else DEFAULT_LIGHT)
    else:
        style = STYLE if not light else STYLE.replace(DEFAULT_LIGHT, _clean(light))
    parts = [style, FRAMING.get(frame_kind, FRAMING["medium"])]
    if shot.get("image"):
        parts.append(_clean(shot["image"]))
    parts += people
    if shot.get("location") in locs:
        parts.append("setting: " + _clean(locs[shot["location"]]))
    if story.get("look"):
        parts.append(_clean(story["look"]))
    if shot.get("text"):
        # Readable text only when asked for, spelled out exactly (Z-Image renders short quoted text well). Before
        # 2026-11-27 every prompt said "no text", so a receipt came out as gibberish scribbles.
        parts.append(f'the printed text is sharp, correctly spelled and reads exactly: "{_clean(shot["text"])}"')
        parts.append("no watermark, no logo, no captions")
    else:
        parts.append(NO_TEXT)
    return ". ".join(p for p in parts if p) + "."


def reaction_shot(shot: dict) -> dict:
    """The cutaway inside a shot: the listener's close-up while the line keeps playing (TV shot/reverse-shot)."""
    r = shot["react"]
    out = {"id": f"{shot['id']}_r", "shot": r.get("shot", "close"), "location": shot.get("location"),
           "image": "listening to someone speak off camera, not talking, lips closed",
           "cast": [{"who": r["who"], "expression": r.get("expression", "listening, reacting silently")}]}
    if isinstance(r.get("seed"), int):        # pin the take whose face matches the character best
        out["seed"] = r["seed"]
    return out


def shot_seed(story: dict, shot: dict, index: int) -> int:
    """A shot of one character uses that character's own seed: with the same seed FLUX draws a much more similar face
    across different prompts (tested: Amara matched in kitchen and cafe). Other shots get a per-shot seed."""
    if isinstance(shot.get("seed"), int):
        return shot["seed"]
    cast = [c.get("who") for c in shot.get("cast") or []]
    if len(cast) == 1 and shot.get("shot", "medium") != "insert":
        who = cast[0]
        ch = (story.get("characters") or {}).get(who, {})
        if isinstance(ch.get("seed"), int):
            return ch["seed"]
        return (int(story.get("seed", 7)) * 1000 + sum(ord(c) * 31 ** i for i, c in enumerate(who))) % (2 ** 31)
    return (int(story.get("seed", 7)) * 1000 + index * 7919) % (2 ** 31)


# ------------------------------------------------------------------ images

def _key(prompt: str, seed: int) -> dict:
    model = "z_image_turbo-Q8_0" if IMAGE_MODEL == "zimage" else "flux1-schnell-Q6_K"
    return {"prompt": prompt, "seed": seed, "w": GEN_W, "h": GEN_H, "steps": STEPS, "model": model}


def _picked(story: dict, shots: str | None) -> list[tuple[int, dict]]:
    want = set(shots.split(",")) if shots else None
    return [(i, s) for i, s in enumerate(story["shots"]) if not want or s["id"] in want]


def ensure_images(story_dir: Path, shots: str | None = None, log=print) -> dict[str, Path]:
    """Generate every missing or changed shot picture; returns {shot id: png}."""
    from sm import comfy
    story = json.loads((story_dir / "story.json").read_text(encoding="utf-8"))
    idir = story_dir / "build" / "images"
    idir.mkdir(parents=True, exist_ok=True)
    out, todo = {}, []
    wanted = []
    for i, s in _picked(story, shots):
        wanted.append((i, s))
        if s.get("react"):                     # the listener's face for a reaction cutaway: its own picture
            wanted.append((i, reaction_shot(s)))
    for i, s in wanted:
        png, meta = idir / f"{s['id']}.png", idir / f"{s['id']}.json"
        key = _key(shot_prompt(story, s), shot_seed(story, s, i))
        cached = json.loads(meta.read_text(encoding="utf-8")) if meta.exists() else None
        out[s["id"]] = png
        if not (png.exists() and cached == key):
            todo.append((s, png, meta, key))
    if not todo:
        return out
    ok, msg = comfy.server_status()
    if not ok:
        raise SystemExit(f"ComfyUI is needed for the drama engine's pictures: {msg}. Start it "
                         f"(WSL: ~/apps/ComfyUI/start.sh) and run the same command again.")
    log(f"[drama] generating {len(todo)} picture(s) with {IMAGE_MODEL} (~2-4 min each on this laptop)")
    try:
        for s, png, meta, key in todo:
            for attempt in range(2):
                try:
                    comfy.text_to_image(key["prompt"], png, key["seed"], GEN_W, GEN_H, STEPS,
                                        log=lambda m, sid=s["id"]: log(f"  {sid}: {m}"), label=f"picture {s['id']}",
                                        clip_device=CLIP_DEVICE, model=IMAGE_MODEL)
                    break
                except RuntimeError as e:      # other apps grab VRAM mid-batch: unload ComfyUI's models, retry once
                    if attempt or "out of memory" not in str(e):
                        raise
                    log(f"  {s['id']}: GPU out of memory, freeing ComfyUI's VRAM and retrying once")
                    comfy.free_vram()
                    __import__("time").sleep(5)
            meta.write_text(json.dumps(key, indent=1), encoding="utf-8")
    finally:
        comfy.free_vram()                    # give the VRAM back once the batch is done
    return out


def stills(story_dir: Path, shots: str | None = None, log=print) -> None:
    """build/stills/<id>.jpg: the shot's picture at review size (what the camera move starts from)."""
    pics = ensure_images(story_dir, shots, log)
    sdir = story_dir / "build" / "stills"
    sdir.mkdir(parents=True, exist_ok=True)
    for sid, png in pics.items():
        with Image.open(png) as im:
            im.convert("RGB").resize((608, 1080), Image.LANCZOS).save(sdir / f"{sid}.jpg", quality=90)
    log(f"[drama] {len(pics)} still(s)")


# ------------------------------------------------------------------ camera moves

def _ease(t: float) -> float:
    return 0.5 - 0.5 * math.cos(math.pi * min(1.0, max(0.0, t)))


def crop_at(move: str, t: float, amount: float, focus: tuple[float, float]) -> tuple[float, float, float]:
    """(zoom, centre x, centre y) at shot progress t in 0..1. zoom 1 = the whole picture; centres are 0..1 of
    the picture. The crop always stays inside the picture."""
    e = _ease(t)
    a = max(0.0, min(0.35, amount))
    fx, fy = focus
    if move == "push_in":
        z, cx, cy = 1 + a * e, 0.5 + (fx - 0.5) * e, 0.5 + (fy - 0.5) * e
    elif move == "pull_out":
        z, cx, cy = 1 + a * (1 - e), 0.5 + (fx - 0.5) * (1 - e), 0.5 + (fy - 0.5) * (1 - e)
    elif move in ("pan_left", "pan_right", "tilt_up", "tilt_down"):
        z = 1 + a
        room = 0.5 - 0.5 / z                    # how far the centre can travel from the middle
        d = (e - 0.5) * 2 * room
        cx, cy = {"pan_left": (0.5 - d, fy), "pan_right": (0.5 + d, fy),
                  "tilt_up": (fx, 0.5 - d), "tilt_down": (fx, 0.5 + d)}[move]
    elif move == "handheld":                    # camera operator feel: a slow push plus small, uneven sway
        a = max(a, 0.06)
        z = 1 + a * (0.55 + 0.35 * e)
        sway = 0.012 * a / 0.1
        cx = fx + sway * (math.sin(2 * math.pi * 1.3 * t) + 0.5 * math.sin(2 * math.pi * 3.1 * t + 1.7))
        cy = fy + sway * (0.7 * math.sin(2 * math.pi * 0.9 * t + 0.4) + 0.4 * math.sin(2 * math.pi * 2.3 * t))
    elif move == "drift":                       # slow diagonal float with a gentle push
        z = 1 + a * (0.6 + 0.4 * e)
        cx, cy = 0.5 + 0.25 * a * (e - 0.5) * 2, 0.5 - 0.15 * a * (e - 0.5) * 2
    else:                                       # static: a breath of zoom so the picture never looks frozen
        z, cx, cy = 1 + 0.02 * e, fx, fy
    half = 0.5 / z
    return z, min(1 - half, max(half, cx)), min(1 - half, max(half, cy))


def frame(src: Image.Image, z: float, cx: float, cy: float, size: tuple[int, int]) -> Image.Image:
    """Crop (sub-pixel, so slow moves don't jitter) and scale to the output size."""
    W, H = src.size
    w, h = W / z, H / z
    x0, y0 = cx * W - w / 2, cy * H - h / 2
    return src.transform(size, Image.AFFINE, (w / size[0], 0, x0, 0, h / size[1], y0), resample=Image.BICUBIC)


# ------------------------------------------------------------------ talking shots

TALK_KINDS = ("close", "medium", "over_shoulder")    # framings where a mouth is big enough to lip-sync


def is_talking(shot: dict) -> bool:
    """The speaker is on screen in a face shot -> an InfiniteTalk clip (lips + acting) instead of a still."""
    if shot.get("talk") is False:
        return False
    who = [c.get("who") for c in shot.get("cast") or []]
    return bool(shot.get("speaker")) and shot["speaker"] in who and shot.get("shot", "medium") in TALK_KINDS


def talk_prompt(story: dict, shot: dict) -> str:
    ch = (story.get("characters") or {}).get(shot["speaker"], {})
    c = next(c for c in shot["cast"] if c.get("who") == shot["speaker"])
    bits = [_clean(ch.get("look")), "talking to someone off camera"]
    if c.get("expression"):
        bits.append(_clean(c["expression"]))
    bits.append("natural head and face movement, realistic lip movement, subtle breathing, live-action footage")
    return ", ".join(b for b in bits if b) + "."


def _talk_frames(story_dir: Path, story: dict, shot: dict, tl_shot: dict, picture: Path, mode: str,
                 log=print) -> list[Path]:
    """Cached talking clip for one shot: audio = the shot's lead silence + line + hold, so lips match the mix."""
    from sm import talk
    tdir = story_dir / "build" / "talk" / shot["id"]
    meta = tdir / "clip.json"
    vkey = json.loads((story_dir / "build" / "voice" / f"{shot['id']}.json").read_text(encoding="utf-8"))["key"]
    pkey = json.loads((story_dir / "build" / "images" / f"{shot['id']}.json").read_text(encoding="utf-8"))
    key = {"picture": pkey, "voice": vkey, "lead": tl_shot["lead"], "dur": tl_shot["dur"],
           "prompt": talk_prompt(story, shot), "mode": mode, "w": talk.W, "h": talk.H}
    frames = sorted(tdir.glob("t_*.png"))
    if frames and meta.exists() and json.loads(meta.read_text(encoding="utf-8")) == key:
        return frames
    for f in frames:
        f.unlink()
    tdir.mkdir(parents=True, exist_ok=True)
    with Image.open(picture) as im:                    # centre-crop the 9:16 picture to the clip's aspect
        im = im.convert("RGB")
        W, H = im.size
        th = round(W * talk.H / talk.W)
        y = max(0, (H - th) // 2)
        im.crop((0, y, W, y + min(th, H))).resize((talk.W, talk.H), Image.LANCZOS).save(tdir / "start.png")
    wav = tdir / "line.wav"
    ms = int(tl_shot["lead"] * 1000)               # dur may be cut short by a reaction cutaway: only that part is lip-synced
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", tl_shot["audio"], "-af",
                    f"adelay={ms}|{ms},apad=whole_dur={tl_shot['dur']:.3f},atrim=0:{tl_shot['dur']:.3f}",
                    "-ar", "16000", "-ac", "1", str(wav)], check=True)
    log(f"[drama] {shot['id']}: talking clip ({mode}) for '{shot['line'][:50]}'")
    frames = talk.make_clip(tdir / "start.png", wav, key["prompt"], tdir, mode=mode,
                            seed=shot_seed(story, shot, 0), log=lambda m: log("  " + m))
    meta.write_text(json.dumps(key, indent=1), encoding="utf-8")
    return frames


def _fit(im: Image.Image, size: tuple[int, int]) -> Image.Image:
    """Scale to cover `size` and centre-crop (the clip is 480x848, a hair off 9:16)."""
    W, H = im.size
    s = max(size[0] / W, size[1] / H)
    im = im.resize((round(W * s), round(H * s)), Image.LANCZOS)
    x, y = (im.width - size[0]) // 2, (im.height - size[1]) // 2
    return im.crop((x, y, x + size[0], y + size[1]))


def render(story_dir: Path, quality: str, shots: str | None = None, log=print) -> None:
    story = json.loads((story_dir / "story.json").read_text(encoding="utf-8"))
    tl = {s["id"]: s for s in json.loads((story_dir / "build" / "timeline.json").read_text(encoding="utf-8"))["shots"]}
    pics = ensure_images(story_dir, shots, log)
    size = OUT.get(quality, OUT["preview"])
    from sm import flow, talk
    mode = talk.mode_for(story)
    if mode == "local" and not talk.local_ready():
        log("[drama] talking clips are set to 'local' but the local video models aren't installed (removed "
            "2026-11-27): those shots stay pictures. Use the Flow tab for speaking shots, or set talking clips to 'off'.")
        mode = "off"
    talking = [s for _, s in _picked(story, shots)
               if mode != "off" and is_talking(s) and not flow.clip_for(story_dir, s["id"])]
    if talking:
        from sm import sysfree
        log(f"[drama] {len(talking)} talking shot(s), {mode} mode")
        if mode == "local" and sysfree.load_config().get("auto"):
            sysfree.free(log=log, reason="talking clips")
    for _, s in _picked(story, shots):
        fdir = story_dir / "build" / quality / s["id"]
        n = tl[s["id"]]["frames"]
        clip = flow.clip_for(story_dir, s["id"])
        if clip:                                        # made by hand in Google Flow: use it as is (sm/flow.py)
            flow.clip_frames(clip, fdir, n, size)
            log(f"[drama] {s['id']}: {n} frames from the Flow clip")
            continue
        fdir.mkdir(parents=True, exist_ok=True)
        for old in fdir.glob("f_*.jpg"):
            old.unlink()
        react = s.get("react")                          # TV cutaway: the listener's face for the rest of the line
        m = n if not react else max(1, min(n - 1, round(n * float(react.get("at", REACT_AT)))))
        if mode != "off" and is_talking(s):
            tls = dict(tl[s["id"]])
            if react:                                   # only the part before the cut needs lips (fewer chunks)
                tls["dur"] = m / 30
            clip = _talk_frames(story_dir, story, s, tls, pics[s["id"]], mode, log)
            for k in range(m):                          # 25 fps clip -> 30 fps timeline (hold the last frame)
                src = clip[min(len(clip) - 1, int(k * talk.FPS / 30))]
                with Image.open(src) as im:
                    _fit(im.convert("RGB"), size).save(fdir / f"f_{k + 1:04d}.jpg", quality=92)
            what = "talking"
        else:
            _move_frames(pics[s["id"]], s, size, fdir, 0, m)
            what = (s.get("camera") or {}).get("move", "push_in")
        if react:
            r = reaction_shot(s)
            r["camera"] = {"move": react.get("move", "handheld"), "amount": react.get("amount", 0.07)}
            _move_frames(pics[r["id"]], r, size, fdir, m, n - m)
            what += f" + reaction ({react['who']}) from frame {m + 1}"
        log(f"[drama] {s['id']}: {n} frames, {what}")


def _move_frames(picture: Path, shot: dict, size: tuple[int, int], fdir: Path, start: int, count: int) -> None:
    """Write `count` frames of the shot's camera move over a picture, numbered from start + 1."""
    cam = shot.get("camera") or {}
    move = cam.get("move", "push_in")
    amount = float(cam.get("amount", DEFAULT_AMOUNT))
    face_high = shot.get("shot", "medium") in ("close", "medium", "over_shoulder")
    focus = tuple(cam.get("focus") or ((0.5, 0.38) if face_high else (0.5, 0.5)))
    with Image.open(picture) as im:
        src = im.convert("RGB")
    for k in range(count):
        z, cx, cy = crop_at(move, k / max(1, count - 1), amount, focus)
        frame(src, z, cx, cy, size).save(fdir / f"f_{start + k + 1:04d}.jpg", quality=92)
