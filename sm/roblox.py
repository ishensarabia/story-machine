"""Roblox Studio engine: turn Studio playtest recordings into the shot frames assembly expects.

Shots are recorded in Studio (the Roblox Studio MCP's video_capture) with the device simulator on the custom portrait
device "SM Portrait 1080" (1:1 pixels), which records ~1616x2880 portrait video. The client flashes a full-screen
MAGENTA frame just before the camera move and a GREEN frame right after it; `frames_from_capture` keeps exactly the
frames between the markers, crops to 9:16, scales to 1080x1920 and writes build/<quality>/<shot>/f_%04d.jpg
with the frame count the timeline asks for."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

PROBE_W, PROBE_H = 32, 18             # tiny decode, just to find the marker frames
MAGENTA, GREEN = (255, 0, 255), (0, 255, 0)
VIGNETTE = "vignette=angle=PI/5.8"    # darkened edges draw the eye to the subject (stills and frames)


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


def frame_times(video: Path) -> list[float]:
    """Each decoded frame's timestamp (s), in the order marker_span counts them."""
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "frame=best_effort_timestamp_time", "-of", "csv=p=0", str(video)],
                         capture_output=True, text=True, check=True).stdout
    return [float(x.split(",")[0]) for x in out.split() if x.split(",")[0] not in ("", "N/A")]


def pick_frames(times: list[float], n_frames: int) -> list[int]:
    """For n_frames spread evenly in TIME from the first to the last timestamp, the index of the nearest frame."""
    times = np.asarray(times, float)
    want = np.linspace(times[0], times[-1], n_frames)
    after = np.clip(np.searchsorted(times, want), 1, max(len(times) - 1, 1))
    before = after - 1
    if len(times) == 1:
        return [0] * n_frames
    return [int(a if times[a] - w < w - times[b] else b) for w, a, b in zip(want, after, before)]


def frames_from_capture(video: Path, out_dir: Path, n_frames: int, rolled: bool = False, size=(1080, 1920)) -> int:
    """Write exactly n_frames upright portrait JPGs (f_0001.jpg...) from the marked part of a recording, picked
    evenly in time across the move so it lasts exactly n_frames at the story fps: a slow-motion recording is squeezed
    back to normal speed here, and uneven capture intervals don't turn into uneven motion.
    rolled=True is the old landscape capture with the camera rolled 90 deg; the default is a portrait recording
    (custom device simulator device, see CLAUDE.md). The picture is centre-cropped to exactly 9:16 first.
    Returns how many source frames the move had."""
    start, end = marker_span(video)
    w, h = size
    times = frame_times(video)[start:end]
    # setpts: at full graphics quality some captured frames share a timestamp, which the JPG encoder rejects
    vf = f"select='between(n\\,{start}\\,{end - 1})',setpts=N/30/TB" + (",transpose=1" if rolled else "") + \
         f",crop='min(iw\\,ih*{w}/{h})':'min(ih\\,iw*{h}/{w})',scale={w}:{h}:flags=lanczos,{VIGNETTE}"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("f_*.jpg"):
        old.unlink()
    with tempfile.TemporaryDirectory(dir=out_dir.parent) as tmp:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf", vf, "-fps_mode", "passthrough",
                        "-q:v", "2", str(Path(tmp) / "s_%05d.jpg")], check=True)
        src = sorted(Path(tmp).glob("s_*.jpg"))
        if not src:
            raise RuntimeError(f"{video.name}: nothing extracted between the markers")
        # by timestamp; by position if the two ffmpeg passes disagree about the frames
        if len(times) == len(src) and times[-1] > times[0]:
            picks = pick_frames(times, n_frames)
        else:
            picks = [round(k * (len(src) - 1) / max(n_frames - 1, 1)) for k in range(n_frames)]
        for k, i in enumerate(picks):
            shutil.copyfile(src[i], out_dir / f"f_{k + 1:04d}.jpg")
    return len(src)
