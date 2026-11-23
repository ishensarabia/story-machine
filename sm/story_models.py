"""Models made for one story, then thrown away.

story.json may declare its hero objects:
    "models": {"tractor": {"describe": "a small red farm tractor", "height": 2.2, "kind": "prop"},
               "farmer":  {"describe": "a cheerful farmer in blue overalls", "kind": "character", "rig": "mia"}}
and use them like library models ({"type": "model", "model": "tractor"} / characters {"model": "farmer"}).

`ensure()` makes the missing ones with the user's ComfyUI (FLUX concept art -> image-to-3D workflow, ~12 min each),
cleans props / auto-rigs characters, and files them in the library tagged {story, local, temp}. Blender resolves a
story's local names to them. `dispose()` deletes them (the review page does it on approval)."""
from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

from sm import models

MIN_PER_MODEL = 12           # concept art + TRELLIS on the RTX 3080 Ti, roughly
MAX_MODELS = 4
DEFAULT_HEIGHT = {"prop": 1.5, "character": 2.1}


def declared(story: dict) -> dict:
    return story.get("models") or {}


def key_for(story_name: str, local: str, cat: dict | None = None) -> str | None:
    cat = models.load() if cat is None else cat
    for k, e in cat.items():
        if e.get("story") == story_name and e.get("local") == local:
            return k
    return None


def missing(story_dir: Path) -> dict:
    story = json.loads((story_dir / "story.json").read_text(encoding="utf-8"))
    cat = models.load()
    return {local: spec for local, spec in declared(story).items() if not key_for(story_dir.name, local, cat)}


def ensure(story_dir: Path, log=print) -> list[str]:
    """Generate every declared model that doesn't exist yet. Returns the new catalog keys."""
    todo = missing(story_dir)
    if not todo:
        return []
    from sm import comfy
    ok, msg = comfy.server_status()
    if not ok:
        raise RuntimeError(f"story '{story_dir.name}' needs {len(todo)} generated model(s) ({', '.join(todo)}) but "
                           f"ComfyUI isn't reachable: {msg}. Start it (WSL: ~/apps/ComfyUI/start.sh) and rerun.")
    log(f"generating {len(todo)} story model(s): {', '.join(todo)} (~{MIN_PER_MODEL * len(todo)} min)")
    incoming = models.MODELS / "_incoming"
    made = []
    for n, (local, spec) in enumerate(todo.items(), 1):
        t0 = time.time()
        kind = spec.get("kind", "prop")
        height = float(spec.get("height", DEFAULT_HEIGHT.get(kind, 1.5)))
        desc = spec["describe"]
        log(f"[{n}/{len(todo)}] {local}: {desc}")
        sub = lambda m: log("    " + m)
        concept = incoming / f"concept_{story_dir.name}_{local}.png"
        running = comfy.running_prompts() if concept.exists() else []
        done = None if running or not concept.exists() else comfy.finished_job(concept.name)
        if running:                                # an earlier run timed out while ComfyUI kept working on it
            log("    ComfyUI is still working on it from an earlier run: picking that job up")
            raw = comfy.wait_result(running[0], log=sub)
        elif done:                                 # ...or finished it after the earlier run was stopped
            log("    ComfyUI already finished it in an earlier run: downloading that result")
            raw = comfy.wait_result(done, log=sub)
        else:
            comfy.concept_art(desc, concept, log=sub, style=None if kind == "character" else comfy.PROP_STYLE)
            raw = comfy.generate("", concept, log=sub)
        src = raw
        if kind != "character":                    # weld the triangle soup; characters get this inside rig()
            src = incoming / f"{story_dir.name}_{local}_clean.glb"
            models._autorig(["--mode", "clean", "--prop", "--src", str(raw), "--out", str(src),
                             "--height", str(height), "--turn_fix", "0", "--faces", "0"], sub)
        key = models.add(src, f"{story_dir.name[:24]}_{local}", height, kind, desc, "comfyui", "own (ComfyUI)", desc)
        models.update(key, story=story_dir.name, local=local, temp=True)
        shutil.copy2(concept, models.MODELS / key / "concept.png")
        for f in {raw, src, concept}:
            f.unlink(missing_ok=True)
        if kind == "character":
            rigger = spec.get("rig", "mia")
            log(f"    auto-rigging ({rigger})...")
            models.rig(key, method=rigger, log=sub)
        made.append(key)
        log(f"    {local} ready as '{key}' in {(time.time() - t0) / 60:.1f} min")
    return made


def dispose(story_name: str, log=print) -> list[str]:
    """Delete every model generated for this story."""
    gone = [k for k, e in models.load().items() if e.get("story") == story_name and e.get("temp")]
    for k in gone:
        models.delete(k)
    if gone:
        log(f"disposed {len(gone)} story model(s): {', '.join(gone)}")
    return gone
