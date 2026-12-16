"""Models made for one story, then thrown away.

story.json may declare its hero objects:
    "models": {"tractor": {"describe": "a small red farm tractor", "height": 2.2, "kind": "prop"},
               "farmer":  {"describe": "a cheerful farmer in blue overalls", "kind": "character", "rig": "mia"}}
and use them like library models ({"type": "model", "model": "tractor"} / characters {"model": "farmer"}).

A model may instead declare `"build": "builds/cow.py"` (a path inside the story folder): a Blender script written
against asset-forge's build_kit (imported read-only; nothing is written to asset-forge), run headless in ~1 min with
no ComfyUI. Same filing, same cleanup.

`ensure()` makes the missing ones with the user's ComfyUI (FLUX concept art -> image-to-3D workflow, ~12 min each),
cleans props / auto-rigs characters, and files them in the library tagged {story, local, temp}. Blender resolves a
story's local names to them. `dispose()` deletes them (the review page does it on approval)."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from sm import models

ROOT = Path(__file__).resolve().parent.parent
ASSET_FORGE = Path(os.environ.get("ASSET_FORGE") or ROOT.parent / "asset-forge")
# Explainer prop library (kept between stories): assets/explainer_props/<name>/build.py (+ meta.json, preview.png).
# Only the script is kept; the .glb is built per story (~15 s) and disposed with it, so the library stays tiny.
LIBRARY = ROOT / "assets" / "explainer_props"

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


def _blender_exe() -> str:
    from sm import render
    return str(render.blender_exe())


def build_model(story_dir: Path, local: str, spec: dict, log=print) -> str:
    """Run the story's build script (or a library prop's: spec "lib") in headless Blender, export a .glb, file it as
    a temporary story model. Library props build in asset-forge's detail mode (AF_HIFI) unless "hifi": false."""
    if spec.get("lib"):
        script = (LIBRARY / spec["lib"] / "build.py").resolve()
        if not script.is_file() or LIBRARY.resolve() not in script.parents:
            raise FileNotFoundError(f"story model '{local}': library prop '{spec['lib']}' not in {LIBRARY}")
        meta = script.parent / "meta.json"
        spec = {**(json.loads(meta.read_text(encoding="utf-8")) if meta.exists() else {}), "build": str(script),
                **spec}
    else:
        script = (story_dir / spec["build"]).resolve()
        if not script.is_file() or story_dir.resolve() not in script.parents:
            raise FileNotFoundError(f"story model '{local}': build script {spec['build']} not found inside the story folder")
    kit = ASSET_FORGE / "af" / "blender"
    if not (kit / "build_kit.py").exists():
        raise FileNotFoundError(f"asset-forge's build_kit not found at {kit} (set ASSET_FORGE)")
    incoming = models.MODELS / "_incoming"
    incoming.mkdir(parents=True, exist_ok=True)
    glb = incoming / f"{story_dir.name}_{local}_build.glb"
    cmd = [_blender_exe(), "-b", "--factory-startup", "-P", str(ROOT / "sm" / "blender" / "build_glb.py"), "--",
           "--script", str(script), "--out", str(glb)]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env={**os.environ, "AF_KIT": str(kit), "AF_VARIANT": str(spec.get("variant", 0)),
                            "AF_HIFI": "1" if spec.get("hifi", bool(spec.get("lib"))) else "0"})
    out = p.stdout + p.stderr
    if "Traceback" in out or "FAILED" in out or not glb.exists():
        raise RuntimeError(f"build of '{local}' failed:\n" + "\n".join(out.splitlines()[-25:]))
    for ln in out.splitlines():
        if ln.startswith("[af] built"):
            log("    " + ln[5:])
    kind = spec.get("kind", "prop")
    desc = spec.get("describe") or f"built from {spec['build']}"
    key = models.add(glb, f"{story_dir.name[:24]}_{local}", float(spec.get("height", DEFAULT_HEIGHT[kind])), kind,
                     desc, "claude-build", "own (Claude-built)", desc)
    models.update(key, story=story_dir.name, local=local, temp=True)
    for f in glb, glb.with_suffix(".blend"):
        f.unlink(missing_ok=True)
    return key


def ensure(story_dir: Path, log=print) -> list[str]:
    """Generate every declared model that doesn't exist yet. Returns the new catalog keys."""
    todo = missing(story_dir)
    if not todo:
        return []
    made = []
    for local, spec in [(k, v) for k, v in todo.items() if v.get("build") or v.get("lib")]:
        t0 = time.time()
        log(f"building {local} from {spec.get('build') or 'library ' + spec['lib']}")
        made.append(build_model(story_dir, local, spec, log))
        log(f"    {local} ready as '{made[-1]}' in {time.time() - t0:.0f} s")
    todo = {k: v for k, v in todo.items() if not (v.get("build") or v.get("lib"))}
    if not todo:
        return made
    from sm import comfy
    ok, msg = comfy.server_status()
    if not ok:
        raise RuntimeError(f"story '{story_dir.name}' needs {len(todo)} generated model(s) ({', '.join(todo)}) but "
                           f"ComfyUI isn't reachable: {msg}. Start it (WSL: ~/apps/ComfyUI/start.sh) and rerun.")
    log(f"generating {len(todo)} story model(s): {', '.join(todo)} (~{MIN_PER_MODEL * len(todo)} min)")
    incoming = models.MODELS / "_incoming"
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


def keepable(story_dir: Path) -> dict:
    """Story-built models (a "build" script in the story folder) that could join the explainer prop library.
    Value: the spec; spec "generic": true marks everyday things (food, furniture, animals) pre-ticked on approval."""
    story = json.loads((story_dir / "story.json").read_text(encoding="utf-8"))
    return {local: spec for local, spec in declared(story).items() if spec.get("build") and not spec.get("lib")}


def keep(story_dir: Path, local: str, name: str | None = None, log=print) -> Path:
    """Copy a story model's build script (and a builds/parts.py helper it imports) into the library as
    assets/explainer_props/<name>/; the story can then be disposed. Only scripts are kept (a few KB each)."""
    spec = keepable(story_dir)[local]
    script = (story_dir / spec["build"]).resolve()
    name = name or local
    dest = LIBRARY / name
    if (dest / "build.py").exists():
        raise FileExistsError(f"library already has '{name}' ({dest}); pick another name")
    dest.mkdir(parents=True)
    shutil.copy2(script, dest / "build.py")
    helper = script.parent / "parts.py"
    if helper.exists() and "parts" in script.read_text(encoding="utf-8"):
        shutil.copy2(helper, dest / "parts.py")
    meta = {k: spec[k] for k in ("height", "kind", "describe") if k in spec}
    (dest / "meta.json").write_text(json.dumps({**meta, "from_story": story_dir.name}, indent=1), encoding="utf-8")
    log(f"kept '{local}' in the explainer prop library as '{name}'")
    return dest


def library() -> dict:
    """{name: meta} of the explainer prop library, plus its size on disk in bytes under key "_bytes"."""
    out, total = {}, 0
    for d in sorted(LIBRARY.glob("*/build.py")) if LIBRARY.exists() else []:
        meta = d.parent / "meta.json"
        out[d.parent.name] = json.loads(meta.read_text(encoding="utf-8")) if meta.exists() else {}
        total += sum(f.stat().st_size for f in d.parent.rglob("*") if f.is_file())
    out["_bytes"] = total
    return out
