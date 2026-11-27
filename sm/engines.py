"""The engines that turn a story.json into pictures. A story picks one with `"engine"` (default "blender").

Every engine fills the same two folders, so voice, assembly (captions, SFX, mix), the review page, cleanup and the
clip-machine hand-off never need to know which engine made the pictures:

    stills(story_dir, shots)             -> build/stills/<shot id>.jpg           one preview picture per shot
    render(story_dir, quality, shots)    -> build/<quality>/<shot id>/f_%04d.jpg exactly the timeline's frame count

What differs per engine lives in its own modules and schema doc (docs/engines.md has the overview):
    blender  sm/render.py + sm/blender/*      README.md                   blocky 3D, built automatically
    roblox   sm/roblox_render.py + roblox*    docs/roblox-story-schema.md real avatars filmed in Roblox Studio
    drama    sm/drama_render.py               docs/drama-story-schema.md  photoreal AI stills (FLUX in ComfyUI)

Adding an engine: write its stills/render functions, a schema doc, a shot check in sm/validate.py and a prompt
builder in sm/writer.py, then register it here.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Engine:
    key: str
    label: str                       # one line for the review page
    formats: tuple[str, ...]         # story formats the writer offers for this engine
    stills: Callable[[Path, str | None], None]
    render: Callable[[Path, str, str | None], None]
    captions: str = "words"          # default caption style (assemble.py): "words" or "subtitles"
    needs: tuple[str, ...] = field(default=())   # outside programs it drives, for error messages


# --- adapters (imports stay lazy: Blender, Studio and ComfyUI code is only loaded when that engine runs) --------

def _blender_stills(d: Path, shots: str | None) -> None:
    from sm import render
    render.run_blender(d, d / "build" / "stills", "preview", still=True, shots=shots)


def _blender_render(d: Path, q: str, shots: str | None) -> None:
    from sm import render
    render.run_blender(d, d / "build" / q, q, still=False, shots=shots)


def _roblox_stills(d: Path, shots: str | None) -> None:
    from sm import roblox_render
    roblox_render.render(d, d / "build" / "stills", still=True, shots=shots)


def _roblox_render(d: Path, q: str, shots: str | None) -> None:
    from sm import roblox_render          # Studio records native 1080x1920, so preview and final are the same capture
    roblox_render.render(d, d / "build" / q, still=False, shots=shots)


def _drama_stills(d: Path, shots: str | None) -> None:
    from sm import drama_render
    drama_render.stills(d, shots)


def _drama_render(d: Path, q: str, shots: str | None) -> None:
    from sm import drama_render
    drama_render.render(d, q, shots)


ENGINES: dict[str, Engine] = {
    "blender": Engine("blender", "blocky 3D built automatically in Blender (all formats)",
                      ("explainer", "narrated_story", "skit"), _blender_stills, _blender_render, needs=("Blender",)),
    "roblox": Engine("roblox", "real Roblox avatars filmed in Roblox Studio (set and avatars are built in Studio first)",
                     ("narrated_story", "skit"), _roblox_stills, _roblox_render, needs=("Roblox Studio",)),
    "drama": Engine("drama", "photoreal AI stills with slow camera moves: dialogue-driven short dramas, "
                             "a voice per character (FLUX in ComfyUI)",
                    ("drama",), _drama_stills, _drama_render, captions="subtitles", needs=("ComfyUI",)),
}


def get(key: str | None) -> Engine:
    key = key or "blender"
    if key not in ENGINES:
        raise ValueError(f"unknown engine '{key}' (have {sorted(ENGINES)})")
    return ENGINES[key]


def of_story(story: dict) -> Engine:
    return get(story.get("engine"))


def of_dir(story_dir: Path) -> Engine:
    return of_story(json.loads((story_dir / "story.json").read_text(encoding="utf-8")))
