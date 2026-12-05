"""Build a Roblox story's place from story.json: prefab sets + avatars, no hand work in Studio.

    python run.py build <story>

story.json:
  "sets": {"yard": {"kit": "yard"}, "park": {"kit": "park"}}          kits: yard, park, bedroom, classroom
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
import shutil
import subprocess
import time
from pathlib import Path

from sm import roblox_faces
from sm.studio_mcp import Studio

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
}
SPACING = 400
# Roblox-made catalog items that work on R6 and R15 (checked 2026-12-03/04). Raw ids work too.
CATALOG = {
    "hair": {"long_brown": "12819292", "long_headband": "13745548", "short_brown": "376548738",
             "orange_messy": "12893901164", "black_brooding": "13655562", "cool_guy": "27171262",
             "purple_stylish": "430062818", "man_bun": "343584973", "bald": ""},
    "shirt": {"striped_sweater": 11421837765, "plaid_blue": 398635081, "teal": 382537702, "pizza": 4047884939,
              "denim_jacket": 144076436, "black_hoodie": 6475383881, "motorcycle": 144076358,
              "pattern": 3670737444},
    "pants": {"jeans": 129458426, "black_jeans": 382537569, "green_jeans": 144076760, "jean_shorts": 382537806,
              "black_jeans_white_shoes": 398633812},
    "skin": {"light": [234, 184, 146], "fair": [245, 205, 175], "tan": [204, 142, 105], "brown": [160, 105, 75],
             "dark": [105, 68, 50]},
}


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
        log(_call(s, sid, "Build.clear()"))
        for i, (name, spec) in enumerate(sets.items()):
            spots = _call(s, sid, f"Build.kit({json.dumps(spec['kit'])}, {json.dumps(name)}, {i * SPACING}, 0)")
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
