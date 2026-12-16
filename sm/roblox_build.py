"""Build a Roblox story's place from story.json: prefab sets + avatars, no hand work in Studio.

    python run.py build <story>

story.json:
  "sets": {"yard": {"kit": "yard"}, "park": {"kit": "park"}}          kits: yard, park, bedroom, classroom, school
  "characters": {"lily": {"studio": "SM_Lily", "avatar": {"hair": "long_headband", "shirt": "teal",
                 "pants": "jean_shorts", "skin": "light", "scale": 0.8, "start": "SM_Set/yard/Porch"}}}
Each set is built into workspace.SM_Set.<name> (sets 400 studs apart), with named spots (SM_Set/<name>/<Spot>) for
characters (cast "at"/"walk") and cameras. Avatars use Roblox-made catalog items by name (CATALOG) or raw ids.

The place is stories/<name>/<name>.rbxl (story "place"), copied from assets/roblox/template.rbxl the first time and
opened in a new Studio window; a rebuild clears SM_Set and the SM_* models first. Studio's other windows (the
user's own games) are never touched.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
from pathlib import Path

from sm import roblox_faces
from sm.studio_mcp import Studio, StudioError

ROOT = Path(__file__).resolve().parent.parent
LUAU = Path(__file__).resolve().parent / "roblox_luau" / "build.luau"
TEMPLATE = ROOT / "assets" / "roblox" / "template.rbxl"
KITS = {
    "yard": "sunny front yard: pastel house with porch at the back, lawn, path, picket fence with a gate, sidewalk, "
            "street with a parked red car, mailbox, trees. Spots: Porch, PorchLeft, PorchRight, Yard, YardLeft, "
            "YardRight, Gate, Sidewalk, SidewalkLeft, SidewalkRight, Street, CarDoor, Mailbox, TreeShade",
    "park": "sunny park: lawn, sand paths, two benches, trees, bushes, flowers, a pond, a swing set. Spots: Center, "
            "PathNear, PathFar, Lawn, LawnRight, Pond, Bench1SeatL, Bench1SeatR, Bench2Seat, Swing1Seat, Swing2Seat",
    "bedroom": "pink bedroom, open towards the camera: window in the back wall, bed (left), desk with laptop and "
               "chair (right), round rug, shelf with books. Spots: Center, BedSeat, BedSide, DeskSeat, Window, Door",
    "classroom": "classroom: green board on the back wall, teacher's desk with an apple, 6 student desks in two rows "
                 "facing the board, big windows on the right. Spots: Teacher, Front, Aisle, Door, "
                 "Desk1Seat..Desk6Seat (students face the board, away from the default camera)",
    "school": "outside the front of a brick school: two floors of windows, entrance steps and doors under a canopy, "
              "clock gable, name sign, flagpole, bench, trees, and a yellow school bus parked on the right. Spots: "
              "Steps, Center, Left, Right, Walk, Sidewalk, Wall, Flagpole, BusDoor, BusRear, BenchSeatL, BenchSeatR",
}
SPACING = 400
# Roblox-made catalog items that work on R6 and R15 (checked 2026-12-03/04). Raw ids work too.
CATALOG = {
    "hair": {"long_brown": "12819292", "long_headband": "13745548", "short_brown": "376548738",
             "orange_messy": "12893901164", "black_brooding": "13655562", "cool_guy": "27171262",
             "purple_stylish": "430062818", "man_bun": "343584973", "down_to_earth": "1772336109", "bald": ""},
    "shirt": {"striped_sweater": 11421837765, "plaid_blue": 398635081, "teal": 382537702, "pizza": 4047884939,
              "denim_jacket": 144076436, "black_hoodie": 6475383881, "motorcycle": 144076358,
              "pattern": 3670737444},
    "pants": {"jeans": 129458426, "black_jeans": 382537569, "green_jeans": 144076760, "jean_shorts": 382537806,
              "black_jeans_white_shoes": 398633812},
    "skin": {"light": [234, 184, 146], "fair": [245, 205, 175], "tan": [204, 142, 105], "brown": [160, 105, 75],
             "dark": [105, 68, 50]},
    # layered (3D) clothing made by Roblox (catalog 2026-12-04), R15 only, worn over the classic shirt/pants:
    # name -> [asset id, layered type]
    "top": {"tshirt_gray": [9112474888, "TShirt"], "tshirt_black": [7178736794, "TShirt"],
            "tshirt_white": [7178737816, "TShirt"], "tshirt_striped_black": [9119670803, "TShirt"],
            "tshirt_striped_white": [9112483644, "TShirt"], "tie_top_white": [9240752338, "Shirt"],
            "tie_top_blue": [9174384558, "Shirt"], "sweater_black": [9240757332, "Sweater"],
            "sweater_beige": [6984769289, "Sweater"], "sweater_gray": [9240758221, "Sweater"],
            "sweater_pink": [6984771334, "Sweater"]},
    "jacket": {"leather_black": [7192549218, "Jacket"], "leather_brown": [6984767443, "Jacket"],
               "leather_collar_brown": [7192547628, "Jacket"], "leather_collar_white": [7192546798, "Jacket"],
               "denim_light": [8516609675, "Jacket"], "denim_white": [8516612751, "Jacket"],
               "hooded_gray": [8516620262, "Jacket"], "zip_hoodie_black": [7192553841, "Jacket"],
               "zip_hoodie_teal": [8648389231, "Jacket"], "zip_hoodie_orange": [6984765766, "Jacket"]},
    "bottom": {"cargo_brown": [6984740059, "Pants"], "leather_pants_white": [7192681239, "Pants"],
               "moto_pants_brown": [8721985925, "Pants"], "bermuda_black": [9174391966, "Shorts"],
               "bermuda_light_blue": [9274782406, "Shorts"], "bermuda_salmon": [9240765837, "Shorts"],
               "bermuda_mint": [9240767370, "Shorts"], "jean_shorts_light": [7192687500, "Shorts"],
               "basketball_blue": [7192688494, "Shorts"], "basketball_red": [7192689453, "Shorts"],
               "skirt_ruffle_white": [9240776381, "DressSkirt"], "skirt_ruffle_red": [7192696851, "DressSkirt"],
               "skirt_chiffon_pink": [9240772455, "DressSkirt"], "skirt_chiffon_black": [7192691582, "DressSkirt"]},
    "shoes": {   # name -> [[left id, "LeftShoe"], [right id, "RightShoe"]] (Roblox shoe bundles)
        "canvas_white": [[9481782649, "LeftShoe"], [9481786623, "RightShoe"]],
        "canvas_gray": [[9483690316, "LeftShoe"], [9483697460, "RightShoe"]],
        "high_tops_white": [[9542380884, "LeftShoe"], [9542391112, "RightShoe"]],
        "high_tops_black": [[9614791602, "LeftShoe"], [9614793581, "RightShoe"]]},
}
LAYERED = ("top", "jacket", "bottom", "shoes")


def _long(src: str) -> str:
    n = 1
    while ("]" + "=" * n + "]") in src:
        n += 1
    return "[" + "=" * n + "[" + src + "]" + "=" * n + "]"


def avatar_spec(av: dict) -> dict:
    """story avatar (catalog names or ids) -> the builder's ids."""
    out = dict(av)
    for k in ("hair", "shirt", "pants", "skin"):
        v = av.get(k)
        if isinstance(v, str) and v in CATALOG[k]:
            out[k] = CATALOG[k][v]
    layered = []
    for k in LAYERED:                     # 3D clothing: a catalog name, or [id, type] / [[id, type], ...] raw
        v = out.pop(k, None)
        if v is None:
            continue
        v = CATALOG[k].get(v, v) if isinstance(v, str) else v
        if isinstance(v, str):
            raise ValueError(f"avatar {k}: unknown catalog name {v!r} (have {sorted(CATALOG[k])})")
        for id_, typ in (v if isinstance(v[0], list) else [v]):
            layered.append({"id": id_, "type": typ})
    if layered:
        out["layered"] = layered
    return out


def _call(s: Studio, sid: str, expr: str, timeout: float = 120) -> str:
    src = LUAU.read_text(encoding="utf-8")
    code = (f"local Build = (function()\n{src}\nend)()\nlocal HS = game:GetService('HttpService')\n"
            f"return {expr}")
    return s.luau(sid, code, "Edit", timeout)


def _studio_exe() -> Path:
    dirs = sorted(roblox_faces.studio_content_dirs(), key=lambda d: d.stat().st_mtime)
    if not dirs:
        raise RuntimeError("Roblox Studio isn't installed")
    return dirs[-1].parent / "RobloxStudioBeta.exe"


def _open(s: Studio, place: Path, log) -> str:
    """The Studio window with this place file (opened in a new window if needed)."""
    def find():
        for c in s.studios():
            if c.get("file") == place.name:
                return c
        return None
    c = find()
    if not c:
        log(f"opening {place.name} in Roblox Studio...")
        subprocess.Popen([str(_studio_exe()), str(place)], creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))
        t0 = time.time()
        while not c and time.time() - t0 < 180:
            time.sleep(4)
            c = find()
        if not c:
            raise RuntimeError(f"Studio didn't open {place} within 3 minutes")
        time.sleep(3)
    if c.get("mode") != "Edit":
        s.play(c["id"], False)
    return c["id"]


def _match(words: str, title: str, size: list[float], fit: list[float] | None) -> float:
    """How well a store model answers "find" words: its shape against the fit box (a whole pirate ship doesn't fill an
    anchor's box) and its name (the words asked for, few others: "Christmas Cottage" < "Cottage")."""
    asked = set(re.findall(r"[a-z]+", words))
    got = set(re.findall(r"[a-z]+", title.lower()))
    named = len(asked & got) / max(1, len(asked)) - 0.06 * min(6, len(got - asked))
    shape = 1.0
    if fit:
        k = min(f / max(0.5, v) for f, v in zip(fit, size))
        shape = min(max(0.5, v) * k / f for f, v in zip(fit, size))      # the emptiest side of the box, 0..1
    return 0.05 + max(0.0, named) + 0.9 * min(1.0, shape / 0.6)


def resolve_models(s: Studio, sid: str, sets: dict, log=print) -> bool:
    """Toolbox models given by words ("find": "medieval house") -> the best matching free Creator Store result
    (_match) that loads, has parts, isn't a character and isn't huge. The id and name are written into the model (so a rebuild keeps the
    same one; delete "id" to search again). Returns True when anything was filled in."""
    found, changed = {}, False
    for name, spec in sets.items():
        for m in spec.get("models") or [] if spec.get("kit") == "toolbox" else []:
            if m.get("id") or not m.get("find"):
                continue
            words = m["find"].strip().lower()
            if words not in found:
                found[words] = None
                res = json.loads(s.call("search_asset", {"studio_id": sid, "query": words, "scope": "creator_store",
                                                         "assetType": "Model", "priceFilter": "free",
                                                         "maxResults": 10}))
                best = 0.0
                for r in res.get("results", []):
                    if not r.get("isFree") or not str(r.get("assetId", "")).isdigit():
                        continue
                    try:
                        why = _call(s, sid, f"Build.probe({r['assetId']})", 60)
                    except StudioError as e:             # one bad store model must not stop the build
                        why = str(e)
                    ok = re.search(r"\bok \d+ (\d+)x(\d+)x(\d+)", why)
                    if not ok:
                        log(f"set {name}: skipped {r['name']} ({r['assetId']}): {why.strip()}")
                        continue
                    score = _match(words, r["name"], [float(v) for v in ok.groups()], m.get("fit"))
                    if score > best:
                        best, found[words] = score, r
                if found[words]:
                    log(f"set {name}: '{words}' -> {found[words]['name']} ({found[words]['assetId']}, {best:.2f})")
            r = found[words]
            if not r:
                log(f"set {name}: nothing usable for '{words}': left out (change its 'find' words and build again)")
                continue
            m["id"], m["name"], changed = int(r["assetId"]), r["name"], True
    return changed


def build(story_dir: Path, log=print) -> str:
    story_path = story_dir / "story.json"
    story = json.loads(story_path.read_text(encoding="utf-8"))
    sets = story.get("sets") or {}
    if not sets:
        raise SystemExit("story.json has no 'sets' to build (e.g. \"sets\": {\"yard\": {\"kit\": \"yard\"}})")
    if not story.get("place"):
        story["place"] = f"{story_dir.name}.rbxl"
        story_path.write_text(json.dumps(story, indent=1, ensure_ascii=False), encoding="utf-8")
    place = story_dir / story["place"]
    if not place.exists():
        shutil.copyfile(TEMPLATE, place)
        log(f"new place {place.name} from the template")
    with Studio(timeout=180) as s:
        sid = _open(s, place, log)
        if resolve_models(s, sid, sets, log):
            story_path.write_text(json.dumps(story, indent=1, ensure_ascii=False), encoding="utf-8")
        log(_call(s, sid, "Build.clear()"))
        for i, (name, spec) in enumerate(sets.items()):
            if spec["kit"] == "toolbox":   # Creator Store models placed by the story itself
                spec = {**spec, "models": [m for m in spec.get("models") or [] if m.get("id")]}
                expr = f"Build.toolbox(HS:JSONDecode({_long(json.dumps(spec))}), {json.dumps(name)}, {i * SPACING})"
            else:
                expr = f"Build.kit({json.dumps(spec['kit'])}, {json.dumps(name)}, {i * SPACING}, 0)"
            spots = _call(s, sid, expr, 300)
            log(f"set {name} ({spec['kit']}): spots {spots}")
        for key, ch in (story.get("characters") or {}).items():
            av = ch.get("avatar")
            if av is None:
                continue
            studio = ch.get("studio", f"SM_{key.capitalize()}")
            spec = json.dumps(avatar_spec(av))
            log(_call(s, sid, f"Build.avatar({json.dumps(studio)}, HS:JSONDecode({_long(spec)}))"))
        s.luau(sid, f"""
local CHS = game:GetService('ChangeHistoryService')
local id = CHS:TryBeginRecording('story-machine build')
game:GetService('Players').CharacterAutoLoads = false
workspace.StreamingEnabled = false
workspace:SetAttribute('SM_Story', {json.dumps(story_dir.name)})
if id then CHS:FinishRecording(id, Enum.FinishRecordingOperation.Commit) end
return 'stamped'""")
        log(f"save: {s.save(sid)[:160]}")
    return sid
