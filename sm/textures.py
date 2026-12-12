"""CC0 texture + sky library for the realistic explainer look (Poly Haven, CC0: free for any use, no credit needed).

    python -m sm.textures            # fetch whatever is missing
    python -m sm.textures --dry-run  # sizes only

Files land in assets/textures/<short>/ (diff.jpg, nor.jpg (OpenGL normal), rough.jpg) and assets/hdri/<short>.hdr,
plus assets/textures/index.json (tile sizes) for the Blender side (sm/blender/real.py), which can't import this.
"""
from __future__ import annotations

import argparse
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEX = ROOT / "assets" / "textures"
HDRI = ROOT / "assets" / "hdri"
API = "https://api.polyhaven.com/files/"
UA = {"User-Agent": "story-machine-texture-fetch/1.0"}

# short name -> (Poly Haven id, resolution, real-world size of one tile in metres)
TEXTURES = {
    "grass": ("leafy_grass", "2k", 2.0),
    "forest_floor": ("forest_ground_04", "2k", 2.5),
    "soil": ("farm_soil", "2k", 2.0),
    "mud": ("brown_mud_02", "1k", 2.0),
    "sand": ("coast_sand_01", "1k", 2.0),
    "gravel": ("gravel", "1k", 1.5),
    "asphalt": ("asphalt_02", "2k", 3.0),
    "plaster": ("painted_plaster_wall", "2k", 2.0),
    "brick": ("red_brick", "2k", 2.0),
    "concrete": ("brushed_concrete", "1k", 2.0),
    "roof_tiles": ("clay_roof_tiles_02", "1k", 2.0),
    "corrugated": ("corrugated_iron", "1k", 2.0),
    "planks": ("brown_planks_03", "1k", 2.0),
    "floor_wood": ("oak_wood_planks", "1k", 2.0),
    "table_wood": ("kitchen_wood", "1k", 1.0),
    "bark": ("bark_brown_02", "1k", 1.0),
    "metal": ("metal_plate", "1k", 1.0),
    "rust": ("rusty_metal_02", "1k", 1.0),
    "fabric": ("denim_fabric", "1k", 0.6),
    "tiles": ("floor_tiles_02", "1k", 1.2),
    "rock": ("dry_riverbed_rock", "1k", 2.0),
}
MAPS = {"diff": "Diffuse", "nor": "nor_gl", "rough": "Rough"}

# short name -> (Poly Haven id, resolution). "Puresky" = sky only, no ground, so our own ground meets it.
SKIES = {
    "day": ("kloofendal_48d_partly_cloudy_puresky", "4k"),
    "clear": ("qwantani_mid_morning_puresky", "2k"),
    "golden": ("belfast_sunset_puresky", "2k"),
    "overcast": ("kloofendal_overcast_puresky", "2k"),
}


def _json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.load(r)


def plan() -> list[tuple[str, Path, int]]:
    """(url, destination, bytes) for every file not on disk yet."""
    todo = []
    for short, (pid, res, _) in TEXTURES.items():
        if all((TEX / short / f"{m}.jpg").exists() for m in MAPS):
            continue
        files = _json(API + pid)
        for mine, theirs in MAPS.items():
            dst = TEX / short / f"{mine}.jpg"
            if not dst.exists():
                f = files[theirs][res]["jpg"]
                todo.append((f["url"], dst, f["size"]))
    for short, (pid, res) in SKIES.items():
        dst = HDRI / f"{short}.hdr"
        if not dst.exists():
            f = _json(API + pid)["hdri"][res]["hdr"]
            todo.append((f["url"], dst, f["size"]))
    return todo


def write_index():
    TEX.mkdir(parents=True, exist_ok=True)
    idx = {"textures": {k: {"id": v[0], "tile": v[2]} for k, v in TEXTURES.items()},
           "skies": {k: {"id": v[0]} for k, v in SKIES.items()},
           "license": "CC0 (polyhaven.com)"}
    (TEX / "index.json").write_text(json.dumps(idx, indent=1), encoding="utf-8")


def fetch(dry_run=False, log=print):
    todo = plan()
    log(f"{len(todo)} files, {sum(s for _, _, s in todo) / 1e6:.0f} MB to fetch")
    if dry_run:
        return
    for i, (url, dst, size) in enumerate(todo, 1):
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_suffix(dst.suffix + ".part")
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r, open(tmp, "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
        tmp.replace(dst)
        log(f"[{i}/{len(todo)}] {dst.relative_to(ROOT)} ({size / 1e6:.1f} MB)")
    write_index()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    fetch(ap.parse_args().dry_run)
