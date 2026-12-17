"""asset-forge models in Roblox stories (read-only on ../asset-forge; nothing is uploaded).

story.json:
  "props":      {"chest": {"model": "asset-forge:treasure_chest_built", "at": "SM_Set/yard/Yard", "turn": 0}}
  "characters": {"hound": {"model": "asset-forge:hellhound", "start": "SM_Set/yard/Street", "note": "..."}}
A prop is a still object; a character with "model" is a rigged creature that is cast, walks and plays its clips.

At render time the exports (mesh/rig/animation JSON) go into ReplicatedStorage and the colour textures into Studio's
content folder; sm/roblox_luau/models.luau rebuilds them on the playtest client (EditableMesh, colour map only).
Both are removed after the playtest.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path

from sm import roblox_faces

PREFIX = "asset-forge:"
CHUNK = 150_000                      # StringValue chunk size
TEXDIR = "sm_models"


def library() -> Path:
    default = Path(__file__).resolve().parent.parent.parent / "asset-forge"
    return Path(os.environ.get("ASSET_FORGE_DIR", default)) / "assets" / "models"


def _clips(path: Path) -> list[str]:
    if not path.is_file():
        return []
    return [a["name"] for a in json.loads(path.read_text(encoding="utf-8"))["anims"]]


def _colors(d: Path, name: str) -> dict[str, Path]:
    """Colour maps of an export: {"": one map} or, for models with texture sets, {"head": ..., "body": ...} (each
    bone in the rig JSON names its set in "tex")."""
    one = d / f"{name}_color.png"
    if one.is_file():
        return {"": one}
    return {p.name[len(name) + 1:-len("_color.png")]: p for p in sorted(d.glob(f"{name}_*_color.png"))}


def available() -> dict[str, dict]:
    """{name: {rigged, studs, clips, description}} for every asset with a Roblox export."""
    try:
        catalog = json.loads((library() / "catalog.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    out = {}
    for name, e in catalog.items():
        d = library() / name / "export" / "roblox"
        rigged = (d / f"{name}_r15.json").is_file()
        if not _colors(d, name) or not (rigged or (d / f"{name}_roblox.json").is_file()):
            continue
        out[name] = {"rigged": rigged, "studs": round(e.get("height", 0) / 0.28, 1),
                     "clips": _clips(d / f"{name}_anims.json") if rigged else [],
                     "description": e.get("description", "")}
    return out


def info(ref: str) -> dict:
    """"asset-forge:<name>" -> {name, files: {mesh|rig, anims?}, colors: {set: png}, clips, rigged}. ValueError if unusable."""
    if not str(ref).startswith(PREFIX):
        raise ValueError(f"model '{ref}' must look like {PREFIX}<name>")
    name = ref[len(PREFIX):]
    have = available()
    if name not in have:
        raise ValueError(f"asset-forge has no Roblox export of '{name}' (have {sorted(have)})")
    d = library() / name / "export" / "roblox"
    rigged = have[name]["rigged"]
    files = {"rig": d / f"{name}_r15.json"} if rigged else {"mesh": d / f"{name}_roblox.json"}
    if have[name]["clips"]:
        files["anims"] = d / f"{name}_anims.json"
    return {"name": name, "files": files, "colors": _colors(d, name), "clips": have[name]["clips"],
            "rigged": rigged}


def creatures(story: dict) -> set[str]:
    """Character keys that are asset-forge creatures (no avatar, face or Roblox pose)."""
    return {k for k, v in (story.get("characters") or {}).items() if str(v.get("model", "")).startswith(PREFIX)}


def studio_name(key: str, spec: dict) -> str:
    return spec.get("studio", f"SM_{key.capitalize()}")


def instances(story: dict) -> list[dict]:
    """Everything the client has to build: creatures and props, with their Studio names and start places."""
    beasts = creatures(story)
    rows = [(k, v, v.get("start")) for k, v in (story.get("characters") or {}).items() if k in beasts]
    rows += [(k, v, v.get("at")) for k, v in (story.get("props") or {}).items()]
    return [{"studio": studio_name(k, v), "model": v["model"], "at": at, "turn": v.get("turn", 0),
             "scale": v.get("scale", 1)} for k, v, at in rows]


def _long(src: str) -> str:
    n = 1
    while ("]" + "=" * n + "]") in src:
        n += 1
    return "[" + "=" * n + "[\n" + src + "]" + "=" * n + "]"


def install(story: dict) -> tuple[list[dict], list[Path]]:
    """Stage the textures. Returns (instance specs with asset name + texture URL, staged folders to remove)."""
    todo = instances(story)
    if not todo:
        return [], []
    folders = [c / "textures" / TEXDIR for c in roblox_faces.studio_content_dirs()]
    specs = []
    for inst in todo:
        if inst["at"] is None:
            raise SystemExit(f"{inst['studio']}: needs a place to stand (props: \"at\", creatures: \"start\")")
        a = info(inst["model"])
        urls = {}
        for part, png in a["colors"].items():
            tex = f"{a['name']}_{part or 'all'}_{hashlib.sha1(png.read_bytes()).hexdigest()[:8]}.png"
            for f in folders:                  # Studio caches rbxasset files per path: the hash is in the name
                f.mkdir(parents=True, exist_ok=True)
                shutil.copy2(png, f / tex)
            urls[part] = f"rbxasset://textures/{TEXDIR}/{tex}"
        specs.append({**inst, "asset": a["name"], "tex": next(iter(urls.values())), "texs": urls})
    return specs, folders


def push(s, sid: str, specs: list[dict]) -> None:
    """Edit-mode data the client reads: ReplicatedStorage.SM_Assets/<asset>/<kind>/<chunk> + the instance list."""
    s.luau(sid, "local RS = game:GetService('ReplicatedStorage')\n"
                "local old = RS:FindFirstChild('SM_Assets') if old then old:Destroy() end\n"
                "if not " + ("true" if specs else "false") + " then return 'none' end\n"
                "local f = Instance.new('Folder') f.Name = 'SM_Assets'\n"
                f"f:SetAttribute('Instances', {_long(json.dumps(specs))})\n"
                "f.Parent = RS return 'ok'")
    for model in sorted({sp["model"] for sp in specs}):
        a = info(model)
        for kind, path in a["files"].items():
            text = path.read_text(encoding="utf-8")
            for i in range(0, len(text), CHUNK):
                s.luau(sid, "local root = game:GetService('ReplicatedStorage').SM_Assets\n"
                            f"local a = root:FindFirstChild('{a['name']}') or Instance.new('Folder')\n"
                            f"a.Name = '{a['name']}' a.Parent = root\n"
                            f"local k = a:FindFirstChild('{kind}') or Instance.new('Folder')\n"
                            f"k.Name = '{kind}' k.Parent = a\n"
                            "local v = Instance.new('StringValue')\n"
                            f"v.Name = '{i // CHUNK + 1}' v.Value = {_long(text[i:i + CHUNK])} v.Parent = k\n"
                            "return 'ok'")


def remove(s, sid: str, staged: list[Path]) -> None:
    """Take the model data back out of the place and the textures out of Studio's content folder."""
    try:
        s.luau(sid, "local f = game:GetService('ReplicatedStorage'):FindFirstChild('SM_Assets')\n"
                    "if f then f:Destroy() end return 'ok'")
    finally:
        for f in staged:
            shutil.rmtree(f, ignore_errors=True)
