"""Roblox Studio engine: turn Studio playtest recordings into the shot frames assembly expects.

Shots are recorded in Studio (the Roblox Studio MCP's video_capture) with the camera rolled 90 degrees, so the
landscape viewport's long side becomes the portrait video's height (no cropping). The client flashes a full-screen
MAGENTA frame just before the camera move and a GREEN frame right after it; `frames_from_capture` keeps exactly the
frames between the markers, turns them upright, scales to 1080x1920 and writes build/<quality>/<shot>/f_%04d.jpg
with the frame count the timeline asks for."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

PROBE_W, PROBE_H = 32, 18             # tiny decode, just to find the marker frames
MAGENTA, GREEN = (255, 0, 255), (0, 255, 0)


def _is(frame: np.ndarray, rgb) -> bool:
    """Mostly marker-coloured. Loose on purpose: the encoder blends the first marker frame with the scene."""
    r, g, b = frame.reshape(-1, 3).mean(axis=0)
    if rgb == GREEN:
        return g - max(r, b) > 70
    return min(r, b) - g > 70                       # magenta


def marker_span(video: Path) -> tuple[int, int]:
    """(first frame after the last magenta marker, first green marker frame after it)."""
    # passthrough: Studio recordings have a variable frame rate; without it ffmpeg pads/drops frames here and the
    # indices no longer match the extraction in frames_from_capture (a marker frame slipped into the shot)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"scale={PROBE_W}:{PROBE_H}",
                          "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    size = PROBE_W * PROBE_H * 3
    frames = [np.frombuffer(raw, np.uint8, size, i * size).astype(int) for i in range(len(raw) // size)]
    mag = [i for i, f in enumerate(frames) if _is(f, MAGENTA)]
    if not mag:
        raise RuntimeError(f"{video.name}: no magenta start marker")
    start = max(mag) + 1
    grn = [i for i, f in enumerate(frames) if i > start and _is(f, GREEN)]
    if not grn or grn[0] - start < 2:
        raise RuntimeError(f"{video.name}: no green end marker after the move")
    return start, grn[0]


def frames_from_capture(video: Path, out_dir: Path, n_frames: int, rolled: bool = True, size=(1080, 1920)) -> int:
    """Write exactly n_frames upright portrait JPGs (f_0001.jpg...) from the marked part of a recording, picked
    evenly across the move so it lasts exactly n_frames at the story fps (the capture rate wobbles a little).
    Returns how many source frames the move had."""
    start, end = marker_span(video)
    vf = f"select='between(n\\,{start}\\,{end - 1})'" + (",transpose=1" if rolled else "") + \
         f",scale={size[0]}:{size[1]}:flags=lanczos"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("f_*.jpg"):
        old.unlink()
    with tempfile.TemporaryDirectory(dir=out_dir.parent) as tmp:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf", vf, "-fps_mode", "passthrough",
                        "-q:v", "2", str(Path(tmp) / "s_%05d.jpg")], check=True)
        src = sorted(Path(tmp).glob("s_*.jpg"))
        if not src:
            raise RuntimeError(f"{video.name}: nothing extracted between the markers")
        for k in range(n_frames):
            pick = src[round(k * (len(src) - 1) / max(n_frames - 1, 1))]
            shutil.copyfile(pick, out_dir / f"f_{k + 1:04d}.jpg")
    return len(src)
