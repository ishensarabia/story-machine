"""Google Flow, by hand: prepare shots for Flow (Veo) in the browser and bring the downloaded clips back.

Flow has no API, and driving its website from a script would be fragile and against its terms, so the user makes the
clips in Flow ("Frames to Video": start picture + prompt) with their own free/plan credits, and this module does the
rest: a Veo-style prompt per shot (framing, acting, the spoken line in quotes, 9:16, no subtitles), the start picture,
and import of the clip they download. An imported clip REPLACES that shot's picture/talking clip:
  - video: its frames, scaled/cropped to 9:16 (sm/drama_render.py)
  - audio: when the shot has a speaker, Veo's own voice replaces our TTS line (the lips were made for it), and the
    captions are re-timed to it (sm/voice.py); narration shots keep our narrator.
Clips live in stories/<name>/build/flow/<shot>.mp4 (kept by cleanup.trim; Discard deletes them with the story).
The review page's "🎬 Flow" tab is the front end.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

FRAMING = {"close": "Close-up on the face", "medium": "Medium shot, waist up", "two_shot": "Medium two-shot",
           "over_shoulder": "Over-the-shoulder shot", "wide": "Wide shot", "insert": "Extreme close-up detail shot"}


def flow_dir(story_dir: Path) -> Path:
    return story_dir / "build" / "flow"


def clip_for(story_dir: Path, shot_id: str) -> Path | None:
    p = flow_dir(story_dir) / f"{shot_id}.mp4"
    return p if p.exists() else None


def uses_flow_audio(story: dict, shot: dict, story_dir: Path) -> bool:
    """Veo's voice replaces our TTS when the shot has a speaker and a Flow clip with sound."""
    clip = clip_for(story_dir, shot["id"])
    return bool(clip and shot.get("speaker") and story.get("flow_audio", True) and has_audio(clip))


def has_audio(clip: Path) -> bool:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                          "-of", "csv=p=0", str(clip)], capture_output=True, text=True).stdout.strip()
    return bool(out)


def duration(clip: Path) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                 str(clip)], capture_output=True, text=True, check=True).stdout.strip())


def _clean(t) -> str:
    return " ".join(str(t or "").split()).strip().rstrip(".")


def veo_prompt(story: dict, shot: dict) -> str:
    """A prompt to paste into Flow for this shot (with its start picture)."""
    chars = story.get("characters") or {}
    locs = story.get("locations") or {}
    parts = [f"Vertical 9:16 live-action short drama, realistic, natural light. "
             f"{FRAMING.get(shot.get('shot', 'medium'), 'Medium shot')}"]
    if shot.get("image"):
        parts.append(_clean(shot["image"]))
    for c in shot.get("cast") or []:
        ch = chars.get(c.get("who"), {})
        bit = _clean(ch.get("look"))
        if c.get("expression"):
            bit += f", {_clean(c['expression'])}"
        if c.get("action"):
            bit += f", {_clean(c['action'])}"
        parts.append(bit)
    if shot.get("location") in locs:
        parts.append("Setting: " + _clean(locs[shot["location"]]))
    spk = shot.get("speaker")
    if spk:
        ch = chars.get(spk, {})
        who = ch.get("name") or spk
        lang = " in Spanish" if story.get("language") == "es" else ""
        parts.append(f"{who} looks at the other person and says{lang}, with real emotion: \"{shot['line']}\"")
    else:
        parts.append("Nobody speaks; quiet natural room sound only")
    parts.append("Subtle natural camera movement, believable acting, accurate lip sync. "
                 "No subtitles, no captions, no text on screen, no music")
    return ". ".join(p for p in parts if p) + "."


def start_picture(story_dir: Path, shot_id: str) -> Path | None:
    """The shot's full-size picture (drama: build/images), else its still."""
    for p in (story_dir / "build" / "images" / f"{shot_id}.png", story_dir / "build" / "stills" / f"{shot_id}.jpg"):
        if p.exists():
            return p
    return None


def import_clip(story_dir: Path, shot_id: str, data: bytes | Path) -> Path:
    """Store a clip downloaded from Flow for this shot (replaces an earlier one)."""
    d = flow_dir(story_dir)
    d.mkdir(parents=True, exist_ok=True)
    dest = d / f"{shot_id}.mp4"
    tmp = d / f"{shot_id}.incoming"
    if isinstance(data, Path):
        shutil.copy2(data, tmp)
    else:
        tmp.write_bytes(data)
    try:
        duration(tmp)                   # raises if it isn't a readable video
    except Exception:
        tmp.unlink(missing_ok=True)
        raise ValueError("that file isn't a readable video")
    tmp.replace(dest)
    return dest


def remove_clip(story_dir: Path, shot_id: str) -> None:
    (flow_dir(story_dir) / f"{shot_id}.mp4").unlink(missing_ok=True)


def clip_frames(clip: Path, out_dir: Path, n: int, size: tuple[int, int]) -> None:
    """Exactly n frames at 30 fps, scaled to cover `size` and centre-cropped (Flow may return 9:16 or 16:9)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("f_*.jpg"):
        old.unlink()
    w, h = size
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(clip), "-vf",
                    f"fps=30,scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
                    f"tpad=stop_mode=clone:stop_duration=10", "-frames:v", str(n), "-q:v", "2",
                    str(out_dir / "f_%04d.jpg")], check=True)


def status(story_dir: Path) -> dict:
    story = json.loads((story_dir / "story.json").read_text(encoding="utf-8"))
    return {s["id"]: bool(clip_for(story_dir, s["id"])) for s in story.get("shots", [])}
