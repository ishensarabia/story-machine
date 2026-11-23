"""Custom model library: assets/models/<name>/<file> + assets/models/catalog.json.

catalog.json: {name: {file, height (m), kind: prop|character, turn_fix (deg, so the front faces the camera),
               description, source (upload|comfyui|...), license, prompt, anims: [clip names], added}}
Stories use a model as a prop ({"type": "model", "model": name, ...}) or as a character look ({"model": name})."""
from __future__ import annotations

import json
import re
import shutil
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODELS = ROOT / "assets" / "models"
CATALOG = MODELS / "catalog.json"
PREVIEWS = MODELS / "previews"
EXTS = (".glb", ".gltf", ".fbx", ".obj", ".ply", ".stl")
REF_HEIGHT = 2.1        # the blocky characters are ~2.1 m tall; previews show one for scale


def load() -> dict:
    try:
        return json.loads(CATALOG.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def save(cat: dict) -> None:
    MODELS.mkdir(parents=True, exist_ok=True)
    CATALOG.write_text(json.dumps(cat, indent=1, sort_keys=True), encoding="utf-8")


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:40] or "model"


def add(src: Path, name: str, height: float = 1.8, kind: str = "prop", description: str = "",
        source: str = "upload", license: str = "", prompt: str = "", turn_fix: float = 0.0) -> str:
    """Copy a model file into the library and register it. Returns the (unique) catalog name."""
    src = Path(src)
    if src.suffix.lower() not in EXTS:
        raise ValueError(f"unsupported file type {src.suffix}; use one of {', '.join(EXTS)} (.glb is best)")
    cat = load()
    base = slug(name)
    key, n = base, 2
    while key in cat:
        key, n = f"{base}_{n}", n + 1
    d = MODELS / key
    d.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, d / src.name)
    for sib in src.parent.glob(src.stem + ".*"):          # .obj + .mtl, .gltf + .bin next to it
        if sib != src and sib.suffix.lower() in (".mtl", ".bin"):
            shutil.copy2(sib, d / sib.name)
    cat[key] = {"file": f"{key}/{src.name}", "height": float(height), "kind": kind, "turn_fix": float(turn_fix),
                "description": description, "source": source, "license": license, "prompt": prompt,
                "anims": [], "added": time.strftime("%Y-%m-%d %H:%M")}
    save(cat)
    return key


def update(name: str, **fields) -> None:
    cat = load()
    cat[name].update({k: v for k, v in fields.items() if v is not None})
    save(cat)


def delete(name: str) -> None:
    cat = load()
    cat.pop(name, None)
    save(cat)
    shutil.rmtree(MODELS / name, ignore_errors=True)
    shutil.rmtree(MODELS / "_preview" / name, ignore_errors=True)
    (PREVIEWS / f"{name}.jpg").unlink(missing_ok=True)


def preview(name: str) -> Path:
    """Render one still of the model next to a standard character, record its animation clips."""
    from sm import render
    entry = load()[name]
    h = float(entry.get("height", 1.8))
    span = max(h, REF_HEIGHT)
    rigged = entry.get("rig") == "humanoid"
    story = {
        "title": f"preview {name}",
        "characters": {"ref": {"shirt": "#7f8c8d", "pants": "#4b5563", "skin": "#e8b98a", "hair": "#2a1a10"},
                       "it": {"model": name}},
        "shots": [{
            "id": name, "line": "preview",
            "set": {"type": "void", "floor": "#d9dee5", "color": "#eef1f5"},
            "props": [{"type": "model", "model": name, "id": "m", "pos": [0, 0]},
                      {"type": "label", "text": f"{name}  {h:g} m", "pos": [0, -0.6, span * 1.12 + 0.4],
                       "size": max(0.25, span * 0.08)}],
            "cast": [{"who": "ref", "pos": [max(1.2, h * 0.45 + 0.9), 0.4], "turn": -15, "face": "smile"}],
            "camera": {"target": [max(0.5, h * 0.3), 0, span * 0.6], "distance": span * 1.9 + 1.0, "angle": -18,
                       "height": span * 0.75, "move": "static", "lens": 30},
        }],
    }
    if rigged:                                   # show the rig working: cast it waving instead of as a prop
        shot = story["shots"][0]
        shot["props"] = [p for p in shot["props"] if p["type"] != "model"]
        shot["props"][0]["text"] = f"{name}  {h:g} m  (rigged)"
        shot["cast"].insert(0, {"who": "it", "id": "m", "pos": [0, 0], "pose": "wave"})
    sdir = MODELS / "_preview" / name
    sdir.mkdir(parents=True, exist_ok=True)
    (sdir / "story.json").write_text(json.dumps(story, indent=1), encoding="utf-8")
    PREVIEWS.mkdir(parents=True, exist_ok=True)
    render.run_blender(sdir, PREVIEWS, "preview", still=True, shots=None)
    log = (sdir / "build" / "blender.log").read_text(encoding="utf-8", errors="replace")
    shutil.rmtree(sdir / "build", ignore_errors=True)       # frames/log of the preview render: only the jpg matters
    m = re.search(rf"\[sm\] model {re.escape(name)}: .*clips=(\[.*\])", log)
    if m:
        try:
            update(name, anims=json.loads(m.group(1).replace("'", '"')))
        except json.JSONDecodeError:
            pass
    return PREVIEWS / f"{name}.jpg"


RIGGERS = {"blender": "Blender auto-rig (blocky humanoids, fast, no AI)",
           "mia": "MIA in ComfyUI (humanoids, Mixamo skeleton)",
           "unirig": "UniRig in ComfyUI, Mixamo names (humanoids)",
           "unirig_any": "UniRig in ComfyUI, own skeleton (any shape: animals, creatures; no story poses)"}


def _autorig(args: list[str], log) -> None:
    import subprocess
    from sm import render
    cmd = [str(render.blender_exe()), "-b", "--factory-startup", "-P",
           str(ROOT / "sm" / "blender" / "autorig.py"), "--", *args]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    for line in p.stdout.splitlines():
        if line.startswith("[sm]") or "Error" in line:
            log("  " + line)
    if p.returncode != 0:
        raise RuntimeError("Blender step failed:\n" + "\n".join(p.stdout.splitlines()[-25:]))


def rig(name: str, faces: int = 0, straighten: bool = True, method: str = "blender", log=print) -> dict:
    """Rig a model so story poses/walk/wave drive it; saves <name>/rigged.blend and points the catalog at it.
    method: blender (sm/blender/autorig.py does everything) or mia / unirig / unirig_any (Blender cleans the mesh,
    ComfyUI-UniRig rigs it, Blender imports the FBX and maps its Mixamo limbs). The original file is kept
    (`source_file`) so it can be re-rigged. Returns the rig report."""
    if method not in RIGGERS:
        raise ValueError(f"unknown rigger '{method}' (have {sorted(RIGGERS)})")
    entry = load()[name]
    src = MODELS / entry.get("source_file", entry["file"])
    src_turn = entry.get("src_turn_fix", 0) if "source_file" in entry else entry.get("turn_fix", 0)
    d = MODELS / name
    out, report = d / "rigged.blend", d / "rig.json"
    h = str(entry.get("height", REF_HEIGHT))
    common = ["--height", h, "--turn_fix", str(src_turn), "--faces", str(faces)] + ([] if straighten else ["--no_straighten"])
    if method == "blender":
        _autorig(["--src", str(src), "--out", str(out), "--report", str(report), *common], log)
    else:
        from sm import comfy
        clean = d / "clean.glb"
        log("  cleaning the mesh in Blender...")
        _autorig(["--mode", "clean", "--face_away", "--src", str(src), "--out", str(clean), *common], log)
        fbx = comfy.rig_mesh(clean, method, d / "rigged.fbx", name=f"sm_{name}", log=lambda m: log("  " + m))
        _autorig(["--mode", "finish", "--src", str(fbx), "--out", str(out), "--report", str(report),
                  "--height", h], log)
        clean.unlink(missing_ok=True)
    rep = json.loads(report.read_text(encoding="utf-8"))
    poses = method == "blender" or len(rep.get("limbs", {})) == 4
    update(name, source_file=str(src.relative_to(MODELS)).replace("\\", "/"), src_turn_fix=src_turn,
           file=f"{name}/rigged.blend", rig="humanoid" if poses else "custom", rigger=method, turn_fix=0.0,
           kind="character")
    return rep


def unrig(name: str) -> None:
    """Go back to the original (unrigged) file."""
    entry = load()[name]
    if "source_file" in entry:
        update(name, file=entry["source_file"], turn_fix=entry.get("src_turn_fix", 0), rig="")
    (MODELS / name / "rigged.blend").unlink(missing_ok=True)
    (MODELS / name / "view.rigged.glb").unlink(missing_ok=True)


WEB_EXTS = (".glb", ".gltf")        # the browser viewer loads these directly; anything else is exported once


def views(name: str) -> dict[str, Path]:
    """Model files worth inspecting: {"rigged": rigged.blend, "original": the mesh it came from} (or just one)."""
    e = load()[name]
    out = {}
    if e.get("rig") in ("humanoid", "custom") and e.get("file", "").endswith(".blend"):
        out["rigged"] = MODELS / e["file"]
    src = e.get("source_file") if "source_file" in e else e.get("file")
    if src and (MODELS / src).exists() and not src.endswith(".blend"):
        out["original"] = MODELS / src
    if not out and e.get("file"):
        out["model"] = MODELS / e["file"]
    return out


def view_cache(src: Path) -> Path:
    """Browser-loadable copy of a non-glTF model file: <model>/view.<stem>.glb (deleted with the model)."""
    return src.parent / f"view.{src.stem}.glb"


def view_file(src: Path) -> Path | None:
    """The GLB the viewer should load for this file, or None if it still needs `export_view`."""
    if src.suffix.lower() in WEB_EXTS:
        return src
    c = view_cache(src)
    return c if c.exists() and c.stat().st_mtime >= src.stat().st_mtime else None


def export_view(src: Path, log=print) -> Path:
    """Blender: rigged .blend / fbx / obj / ... -> Draco GLB with skeleton (sm/blender/export_view.py)."""
    import subprocess
    from sm import render
    out = view_cache(src)
    cmd = [str(render.blender_exe()), "-b", "--factory-startup", "-P",
           str(ROOT / "sm" / "blender" / "export_view.py"), "--", "--src", str(src), "--out", str(out)]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    for line in p.stdout.splitlines():
        if line.startswith("[sm]"):
            log("  " + line)
    if p.returncode != 0 or "Traceback" in p.stdout or not out.exists():
        raise RuntimeError("Blender export failed:\n" + "\n".join(p.stdout.splitlines()[-25:]))
    return out


def describe_for_writer() -> str:
    """Catalog summary for the script writer prompt."""
    cat = {k: v for k, v in load().items() if not v.get("story")}     # skip other stories' throwaway models
    if not cat:
        return "(no custom models yet)"
    return "\n".join(f"- {k}: {v.get('kind', 'prop')}, {v.get('height', 1.8):g} m tall"
                     + (", rigged (all poses, walk and wave work)" if v.get("rig") == "humanoid"
                        else f", clips {v['anims']}" if v.get("anims") else ", no animation")
                     + (f" - {v['description']}" if v.get("description") else "") for k, v in sorted(cat.items()))
