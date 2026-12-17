"""Check a story.json against what its engine and the assembler actually support, without starting anything.
Returns human-readable problems (errors stop a render; warnings are advice).

Per engine (sm/engines.py): blender = everything below by default; roblox = `_check_roblox_shot`
(docs/roblox-story-schema.md); drama = `_check_drama_story` + `_check_drama_shot` (docs/drama-story-schema.md)."""
from __future__ import annotations

import re

# Keep in sync with sm/blender/kit.py (it can't be imported outside Blender) and sm/assemble.py.
SETS = {"street", "room", "void"}
PROPS = {"lamp", "door", "ladder", "tree", "table", "chair", "bed", "window",
         "gear", "pipe", "arrow", "label", "cutaway", "shape", "house", "light", "model",
         "river", "field", "water"}
PROP_REQUIRED = {"river": ["points"], "pipe": ["points"], "arrow": ["from", "to"], "label": ["text"], "model": ["model"],
                 "links": ["pairs"]}
POSES = {"stand", "wave", "point", "scared", "arms_out", "walk", "sit", "think"}
FACES = {"neutral", "smile", "sad", "scared", "angry"}
ROBLOX_FACES = {"neutral", "worried", "sad", "scared", "shocked", "happy", "laugh", "angry", "smirk", "default"}  # roblox_faces (+ own)
ROBLOX_POSES = {"stand", "sit", "point", "arms_out", "scared", "cheer", "wave", "laugh", "dance", "lie", "lie_front", "kneel"}  # shot.luau R15_POSES
ROBLOX_LIGHTING = {"day", "golden", "indoor", "night", "moonlight", "overcast", "dawn", "dusk", "eerie", "lamplit"}
ROBLOX_EFFECTS = {"sunrays", "mist", "glow", "cold", "warm", "desaturate", "vivid", "contrast", "dim", "bright", "soft"}                           # shot.luau LOOKS
ROBLOX_FX = {"sparkle", "poof"}
ROBLOX_ICONS = {"exclaim", "question", "heart", "broken_heart", "anger", "sweat", "idea", "sleep"}  # shot.luau ICONS
# shot effects: key -> {field: (lowest, highest)}
ROBLOX_SHOT_FX = {"flash": {"at": (0, 1), "seconds": (0.05, 2)},
                  "shake": {"at": (0, 1), "seconds": (0.1, 3), "strength": (0.1, 3)}}
# story "style": "real" (sm/blender/real.py + real_props.py, docs/real-look.md) adds these on top of the above
REAL_SETS = {"land", "room", "studio"}
REAL_PROPS = {"cow", "deer", "chicken", "plate", "burger", "beans", "peas", "steak", "lentils", "tofu", "nuts",
              "greens", "orange", "glass", "pills", "fish", "cloud", "gas", "co2", "pointer", "car", "plane", "ship",
              "balance", "plots", "water_surface", "links", "ripples"}
PROP_MOVES = {"drop", "pop", "slide", "grow", "fall", "sink", "out", "bob", "flap", "fly", "walk", "turn", "rotor", "spin", "glow", "puff"}   # real.animate
REAL_SKIES = {"day", "clear", "golden", "overcast"}                                           # sm/textures.SKIES
MOVES = {"push_in", "pull_out", "pan_left", "pan_right", "tilt_up", "tilt_down", "orbit", "rise", "drop", "static"}
WORDS_PER_SEC = 2.6          # edge-tts Andrew at +0%, roughly
SHOT_PAD = 0.55              # lead + hold added to each shot


def _number_ok(v) -> bool:
    if isinstance(v, list):
        return 1 <= len(v) <= 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v)
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _check_overlays(s: dict, where: str, ids: set, errors: list, warnings: list) -> None:
    """Shot "stats" (number cards pinned to props) and "chart" (bar-chart card), drawn by sm/overlays.py."""
    src = s.get("source")
    if src is not None and not (isinstance(src, dict) and all(src.get(k) for k in ("journal", "year", "title"))):
        errors.append(f"{where}: source needs journal, year and title (page = picture of the real first page, optional)")
    stats = s.get("stats", [])
    if not isinstance(stats, list):
        errors.append(f"{where}: stats must be a list")
        stats = []
    for i, st in enumerate(stats):
        w = f"{where} stats[{i}]"
        if not _number_ok(st.get("value")):
            errors.append(f"{w}: value must be a number or [low, high]")
        at = st.get("at")
        if isinstance(at, str) and at not in ids:
            errors.append(f"{w}: at '{at}' is not the id of a prop in this shot")
        elif at is not None and not isinstance(at, str) and not (isinstance(at, list) and len(at) == 3):
            errors.append(f"{w}: at must be a prop id or [x, y, z]")
        if len(str(st.get("label", ""))) > 22:
            warnings.append(f"{w}: label over 22 characters gets hard to read on a phone")
        if st.get("anchor", "top") not in ("top", "center"):
            errors.append(f"{w}: anchor must be top or center")
        if st.get("tone") not in (None, "bad", "good"):
            errors.append(f"{w}: tone must be bad or good")
        if st.get("trend") not in (None, "up", "down"):
            errors.append(f"{w}: trend must be up or down")
        if len(str(st.get("means", ""))) > 32:
            warnings.append(f"{w}: means over 32 characters gets hard to read on a phone")
        if st.get("vs") is not None and st["vs"] not in {o.get("at") for o in stats if o is not st}:
            errors.append(f"{w}: vs '{st['vs']}' must be the 'at' of another stat in this shot")
    if len(stats) > 3:
        warnings.append(f"{where}: more than 3 stats in one shot crowd the frame")
    ti = s.get("title")
    if ti is not None:
        if not isinstance(ti, dict) or not isinstance(ti.get("lines"), list) or not ti["lines"]:
            errors.append(f"{where}: title needs 'lines' [text or {{text, size, color}}, ...]")
        elif len(ti["lines"]) > 6:
            warnings.append(f"{where}: more than 6 title lines is too much to read")
    ch = s.get("chart")
    if ch is not None:
        items = ch.get("items") if isinstance(ch, dict) else None
        if not items or not isinstance(items, list):
            errors.append(f"{where}: chart needs 'items' [{{label, value}}, ...]")
        else:
            for i, it in enumerate(items):
                if not _number_ok(it.get("value")) or not it.get("label"):
                    errors.append(f"{where} chart.items[{i}]: needs a label and a number value")
            if len(items) > 5:
                warnings.append(f"{where}: chart with more than 5 bars is hard to read")
        if ch.get("tone") not in (None, "bad", "good"):
            errors.append(f"{where}: chart tone must be bad or good")
        if ch.get("delta") and items and not any(it.get("highlight") for it in items[1:]):
            warnings.append(f"{where}: chart delta compares the first bar with the highlighted one; highlight a later bar")
        if len(str(ch.get("insight", ""))) > 48:
            warnings.append(f"{where}: chart insight over 48 characters won't fit one line")
        if ch.get("place", "top") not in ("top", "middle"):
            errors.append(f"{where}: chart place must be top or middle")
        if stats:
            warnings.append(f"{where}: stats and a chart in the same shot can overlap; use one")


def estimate_seconds(story: dict) -> float:
    from sm import languages
    wps = languages.LANGUAGES.get(story.get("language", "en"), {}).get("words_per_sec", WORDS_PER_SEC)
    if story.get("engine") == "roblox" and story.get("tight"):   # measured: 2.9 words/s at +14%, pauses included
        rate = re.match(r"[+-]\d+", str(story.get("rate", "")))
        return sum(len(s.get("line", "").split()) for s in story.get("shots", [])) / (
            2.55 * (1 + int(rate.group() if rate else 0) / 100))
    return sum(len(s.get("line", "").split()) / wps + SHOT_PAD for s in story.get("shots", []))


def _check_roblox_effects(s: dict, where: str, errors: list) -> None:
    """Shot flash/shake (true, a time, or a dict) and cast icons."""
    for key, ranges in ROBLOX_SHOT_FX.items():
        v = s.get(key)
        if v is None or isinstance(v, bool):
            continue
        given = v if isinstance(v, dict) else {"at": v}
        extra = set(given) - set(ranges) - ({"color"} if key == "flash" else set())
        if extra:
            errors.append(f"{where}: {key} has unknown fields {sorted(extra)}")
        for field, (low, high) in ranges.items():
            x = given.get(field, low)
            if not isinstance(x, (int, float)) or not low <= x <= high:
                errors.append(f"{where}: {key} '{field}' must be {low}..{high}")
        c = given.get("color")
        if key == "flash" and c is not None:
            if not (isinstance(c, list) and len(c) == 3 and all(isinstance(x, (int, float)) and 0 <= x <= 255 for x in c)):
                errors.append(f"{where}: flash color must be [r, g, b] 0..255")
            elif min(c[0], c[2]) - c[1] > 40 or c[1] - max(c[0], c[2]) > 40:
                errors.append(f"{where}: flash color {c} is too close to the magenta/green markers the recording is cut at")
    for c in s.get("cast", []):
        icon = c.get("icon")
        if not icon:
            continue
        given = icon if isinstance(icon, dict) else {"kind": icon}
        if given.get("kind") not in ROBLOX_ICONS:
            errors.append(f"{where}: icon must be one of {sorted(ROBLOX_ICONS)}")
        if not 0 <= given.get("at", 0) <= 1:
            errors.append(f"{where}: icon 'at' must be 0..1 (share of the shot)")


def _check_roblox_cuts(s: dict, where: str, chars: dict, things: dict, errors: list) -> None:
    """Shot "cuts": [{"at": 0..1, "camera": {...}}], later each time."""
    last = 0
    for q in s.get("cuts") or []:
        at, cam = q.get("at"), q.get("camera") or {}
        if not isinstance(at, (int, float)) or not last < at < 1:
            errors.append(f"{where}: cuts need 'at' between 0 and 1, each later than the one before")
        else:
            last = at
        if cam.get("move", "push_in") not in MOVES:
            errors.append(f"{where}: cut camera move '{cam.get('move')}' unknown (have {sorted(MOVES)})")
        tgt = cam.get("target")
        if tgt and tgt not in chars and tgt not in things and "/" not in tgt:
            errors.append(f"{where}: cut camera target '{tgt}' is neither a character nor a Workspace path")
        if not tgt and not (cam.get("from") and cam.get("look")):
            errors.append(f"{where}: a cut's camera needs a target, or from and look")


# vfx.luau kinds -> the points each needs
ROBLOX_VFX = {"memory": ("from", "to"), "breath": ("from", "to"), "lightning": ("from", "to"), "shockwave": ("at",),
              "debris": ("at",), "crystals": ("at",), "cracks": ("at",), "aura": ("at",), "motes": ("at",),
              "fire": ("at",), "light": ("at",)}


def _check_roblox_vfx(s: dict, where: str, chars: dict, things: dict, errors: list) -> None:
    """Shot "vfx" (vfx.luau) and "scenery" (pieces of the set shown, hidden or moved)."""
    def point_ok(v) -> bool:
        if isinstance(v, list):
            return len(v) == 3 and all(isinstance(x, (int, float)) for x in v)
        who = v.get("who") if isinstance(v, dict) else v
        return isinstance(who, str) and (who in chars or who in things or "/" in who)
    for i, f in enumerate(s.get("vfx") or [], 1):
        w = f"{where}: vfx {i}"
        if f.get("kind") not in ROBLOX_VFX:
            errors.append(f"{w}: kind '{f.get('kind')}' unknown (have {sorted(ROBLOX_VFX)})")
            continue
        for p in ROBLOX_VFX[f["kind"]]:
            if not point_ok(f.get(p)):
                errors.append(f"{w} ({f['kind']}): '{p}' must be [x, y, z], a character, or a Workspace path")
        d = f.get("during", [0, 1])
        if not (isinstance(d, list) and len(d) == 2 and 0 <= d[0] < d[1]):
            errors.append(f"{w}: during must be [start, end] as shares of the shot")
    for path, v in (s.get("scenery") or {}).items():
        if "/" not in path or not isinstance(v, dict) or set(v) - {"hidden", "shift", "during"}:
            errors.append(f"{where}: scenery '{path}' must be a Workspace path with hidden / shift / during")


def _check_toolbox(name: str, v: dict, errors: list) -> None:
    """A toolbox set's models (by store id or by "find" words), ground and spots."""
    def nums(x, n):
        return isinstance(x, list) and len(x) in n and all(isinstance(i, (int, float)) for i in x)
    for i, m in enumerate(v.get("models") or []):
        w = f"set '{name}' model {i + 1}"
        if not m.get("id") and not str(m.get("find", "")).strip():
            errors.append(f"{w}: needs 'find' (search words) or a store 'id'")
        if not nums(m.get("at"), (3,)):
            errors.append(f"{w}: 'at' must be [x, y, z]")
        if not m.get("id") and not nums(m.get("fit"), (3,)):
            errors.append(f"{w}: a 'find' model needs 'fit' [width, height, depth] in studs")
    for i, g in enumerate(v.get("ground") or []):
        if not (nums(g.get("size"), (3,)) and nums(g.get("at"), (3,)) and nums(g.get("color"), (3,))):
            errors.append(f"set '{name}' ground {i + 1}: needs size, at and color, each a list of 3 numbers")
    for k, s in (v.get("spots") or {}).items():
        if not nums(s, (3, 4)):
            errors.append(f"set '{name}' spot '{k}': must be [x, y, z] or [x, y, z, yaw]")


def _check_roblox_shot(story: dict, s: dict, where: str, errors: list, warnings: list) -> None:
    """Roblox shots (docs/roblox-story-schema.md): sets are built in Studio, so no kit sets/props here; shot
    "props" only shows/hides the story's own asset-forge props."""
    from sm import roblox_models
    chars = story.get("characters", {})
    scene = story.get("scene") or {}
    things = story.get("props") or {}
    shot_props = s.get("props") or {}
    if isinstance(s.get("set"), dict) or not isinstance(shot_props, dict):
        errors.append(f"{where}: roblox stories have no kit sets/props; describe places and objects in 'scene'")
    else:
        for k, v in shot_props.items():
            if k not in things or not isinstance(v, dict) or set(v) - {"hidden"}:
                errors.append(f"{where}: props '{k}' must be a story prop with only 'hidden' (have {sorted(things)})")
    _check_roblox_vfx(s, where, chars, things, errors)
    beasts = roblox_models.creatures(story)
    have = roblox_models.available() if beasts else {}
    places = {**scene, **(story.get("sets") or {})}
    if places and s.get("location") not in places:
        errors.append(f"{where}: location '{s.get('location')}' not in scene/sets (have {sorted(places)})")
    for e in s.get("effects") or []:
        if e not in ROBLOX_EFFECTS:
            errors.append(f"{where}: effect '{e}' unknown (have {sorted(ROBLOX_EFFECTS)})")
    if s.get("lighting") and s["lighting"] not in ROBLOX_LIGHTING:
        errors.append(f"{where}: lighting '{s['lighting']}' unknown (have {sorted(ROBLOX_LIGHTING)})")
    for c in s.get("cast", []):
        w = f"{where} cast '{c.get('who')}'"
        for key in ("at", "walk"):
            v = c.get(key)
            v = v.get("to") if key == "walk" and isinstance(v, dict) else v
            if v is not None and not (isinstance(v, str) and "/" in v) and not (
                    isinstance(v, list) and 3 <= len(v) <= 4 and all(isinstance(x, (int, float)) for x in v)):
                errors.append(f"{w}: '{key}' must be a spot path (SM_Set/<set>/<Spot>) or [x, y, z(, yaw)]")
        for key in ("float", "scale"):
            v = c.get(key)
            v = v.get("h" if key == "float" else "s") if isinstance(v, dict) else v
            if v is not None and not isinstance(v, (int, float)):
                errors.append(f"{w}: '{key}' must be a number")
        if c.get("scale") is not None and not 0.2 <= float(c["scale"] if not isinstance(c["scale"], dict)
                                                          else c["scale"].get("s", 1)) <= 4:
            errors.append(f"{w}: scale must be between 0.2 and 4")
        fx = c.get("fx")
        if fx and (fx.get("kind") if isinstance(fx, dict) else fx) not in ROBLOX_FX:
            errors.append(f"{w}: fx must be one of {sorted(ROBLOX_FX)}")
    for c in s.get("cast", []):
        if c.get("who") not in chars:
            errors.append(f"{where}: cast '{c.get('who')}' not in characters")
        beast = c.get("who") in beasts
        if beast:
            clips = have.get(chars[c["who"]]["model"][len(roblox_models.PREFIX):], {}).get("clips", [])
            if c.get("face"):
                errors.append(f"{where}: creature '{c['who']}' has no face")
            if c.get("pose") not in (None, "stand", *clips):
                errors.append(f"{where}: creature '{c['who']}' has no clip '{c['pose']}' (have {clips})")
            if c.get("walk") is not None and "walk" not in clips:
                errors.append(f"{where}: creature '{c['who']}' has no walk clip, so it can't walk")
        if not beast and c.get("face", "neutral") not in ROBLOX_FACES:
            errors.append(f"{where}: face '{c.get('face')}' unknown (have {sorted(ROBLOX_FACES)})")
        if not beast and c.get("pose", "stand") not in ROBLOX_POSES:
            errors.append(f"{where}: pose '{c.get('pose')}' unknown (have {sorted(ROBLOX_POSES)})")
        if c.get("turn") is not None and not isinstance(c["turn"], (int, float)):
            errors.append(f"{where}: cast turn must be degrees (a number)")
    _check_roblox_effects(s, where, errors)
    _check_roblox_cuts(s, where, chars, things, errors)
    cues = s.get("light_cues") or []
    for lights in [s.get("lights") or {}] + [q.get("lights") or {} for q in cues]:
        for path, on in lights.items():
            if "/" not in path or not isinstance(on, bool):
                errors.append(f"{where}: lights need Workspace paths -> true/false (got {path!r}: {on!r})")
    for q in cues:
        if not 0 <= q.get("at", -1) <= 1:
            errors.append(f"{where}: light_cues 'at' must be 0..1 (share of the shot)")
    cam = s.get("camera", {})
    if cam.get("move", "push_in") not in MOVES:
        errors.append(f"{where}: camera move '{cam.get('move')}' unknown (have {sorted(MOVES)})")
    tgt = cam.get("target")
    if not tgt and not cam.get("from") and not s.get("cast"):
        errors.append(f"{where}: roblox camera needs a target (character or Workspace path like SM_Set/LitWindow)")
    elif tgt and tgt not in chars and tgt not in things and "/" not in tgt:
        warnings.append(f"{where}: camera target '{tgt}' is neither a character nor a Workspace path (SM_Set/Part)")
    if cam.get("from") and not cam.get("look") and not tgt:
        errors.append(f"{where}: camera 'from' needs 'look' or a target")
    for e in s.get("sfx", []):
        from sm.assemble import SFX
        if e.get("type") not in SFX:
            errors.append(f"{where}: sfx '{e.get('type')}' unknown (have {sorted(SFX)})")


def _check_drama_story(story: dict, errors: list, warnings: list) -> None:
    """Story-level drama checks: every character needs a fixed `look` (it is repeated in every prompt) and a voice."""
    for k, v in (story.get("characters") or {}).items():
        if len(str(v.get("look", "")).split()) < 8:
            errors.append(f"character '{k}': needs a detailed 'look' (age, heritage, skin, hair, face, outfit), "
                          f"repeated in every picture so they stay recognisable")
        if not v.get("voice"):
            warnings.append(f"character '{k}': no 'voice', their lines use the narrator's voice")
    if story.get("models") or story.get("scene"):
        errors.append("drama stories use 'locations' (text), not 'models' or 'scene'")
    if not story.get("locations"):
        warnings.append("drama story has no 'locations': describe each place once so backgrounds match across shots")
    for k in story.get("lights") or {}:
        if k not in (story.get("locations") or {}):
            errors.append(f"lights: '{k}' is not a location")


def _check_drama_shot(story: dict, s: dict, where: str, errors: list, warnings: list) -> None:
    """Drama shots (docs/drama-story-schema.md): one generated picture + a camera move over it."""
    from sm import drama_render
    from sm.assemble import SFX
    chars = story.get("characters") or {}
    if s.get("props") or isinstance(s.get("set"), dict):
        errors.append(f"{where}: drama stories have no kit sets/props; describe the picture in 'image'")
    if s.get("speaker") and s["speaker"] not in chars:
        errors.append(f"{where}: speaker '{s['speaker']}' not in characters (leave it out for the narrator)")
    if s.get("location") and s["location"] not in (story.get("locations") or {}):
        errors.append(f"{where}: location '{s['location']}' not in locations")
    kind = s.get("shot", "medium")
    if kind not in drama_render.FRAMING:
        errors.append(f"{where}: shot '{kind}' unknown (have {sorted(drama_render.FRAMING)})")
    cast = s.get("cast") or []
    for c in cast:
        if c.get("who") not in chars:
            errors.append(f"{where}: cast '{c.get('who')}' not in characters")
    if len(cast) > 2:
        warnings.append(f"{where}: {len(cast)} people in one picture; faces blend together, keep it to 1-2")
    if not cast and not s.get("image"):
        errors.append(f"{where}: needs 'cast' or an 'image' description (what the picture shows)")
    if kind == "establishing" and cast:
        warnings.append(f"{where}: establishing shots show the place with nobody in it; use 'wide' for people "
                        f"small in the scene")
    if kind == "insert" and cast:
        warnings.append(f"{where}: insert shots show objects or hands, not faces; leave 'cast' empty and describe "
                        f"the hands in 'image'")
    if s.get("text") and (len(str(s["text"]).split()) > 7 or "-" in str(s["text"])):
        warnings.append(f"{where}: picture text over 7 words or with dashes comes out garbled; keep it short, "
                        f"separate lines with periods")
    react = s.get("react")
    if react:
        if react.get("who") not in chars:
            errors.append(f"{where}: react.who '{react.get('who')}' not in characters")
        elif react["who"] == s.get("speaker"):
            warnings.append(f"{where}: the reaction cutaway shows the speaker; it should show the listener")
        if not 0.2 <= float(react.get("at", drama_render.REACT_AT)) <= 0.85:
            errors.append(f"{where}: react.at must be between 0.2 and 0.85 (share of the shot before the cut)")
    move = (s.get("camera") or {}).get("move", "push_in")
    if move not in drama_render.MOVES:
        errors.append(f"{where}: camera move '{move}' unknown (have {sorted(drama_render.MOVES)})")
    for e in s.get("sfx", []):
        if e.get("type") not in SFX:
            errors.append(f"{where}: sfx '{e.get('type')}' unknown (have {sorted(SFX)})")


def check(story: dict) -> tuple[list[str], list[str]]:
    from sm import models
    from sm.assemble import AMBIENT, SFX
    from sm.story_models import MAX_MODELS
    errors, warnings = [], []
    engine = story.get("engine", "blender")
    if engine not in ("blender", "roblox", "drama"):
        return [f"unknown engine '{engine}' (have blender, roblox, drama)"], []
    rbx, drama = engine == "roblox", engine == "drama"
    faces, poses = FACES, POSES
    from sm import languages
    lang = story.get("language", "en")
    if lang not in languages.LANGUAGES:
        errors.append(f"language '{lang}' unknown (have {sorted(languages.LANGUAGES)})")
    voices = [("narrator", story.get("voice"))] + [(f"character '{k}'", v.get("voice"))
                                                  for k, v in (story.get("characters") or {}).items()]
    for who, v in voices:
        if v and not str(v).startswith(lang + "-"):
            errors.append(f"{who}: voice '{v}' doesn't speak the story's language '{lang}' (use a '{lang}-' voice)")
    if drama:
        _check_drama_story(story, errors, warnings)
    if rbx:
        if not story.get("scene") and not story.get("sets"):
            warnings.append("roblox story has no 'sets' or 'scene': nothing says where it happens")
        chars = story.get("characters") or {}
        # No cap on characters or sets (user 2026-12-16): a longer story may need more of both.
        shots_ = story.get("shots") or []
        hand = sum(1 for x in shots_ if "from" in (x.get("camera") or {}))
        if len(shots_) >= 20 and hand > 0.35 * len(shots_):
            warnings.append(f"{hand} of {len(shots_)} shots use a hand-placed camera (from/look); aim at characters "
                            "(target) so the picture can't drift off the action")
        from sm.roblox_build import KITS
        for k, v in (story.get("sets") or {}).items():
            if (v or {}).get("kit") == "toolbox":
                if not (v.get("models") or v.get("ground")) or not (v.get("spots") or v.get("seats")):
                    errors.append(f"set '{k}': a toolbox set needs 'models'/'ground' and 'spots'/'seats'")
                _check_toolbox(k, v, errors)
            elif (v or {}).get("kit") not in KITS:
                errors.append(f"set '{k}': kit must be 'toolbox' or one of {sorted(KITS)}")
        for k, v in (story.get("sets") or {}).items():
            if (v or {}).get("lighting") and v["lighting"] not in ROBLOX_LIGHTING:
                errors.append(f"set '{k}': lighting '{v['lighting']}' unknown (have {sorted(ROBLOX_LIGHTING)})")
            for e in (v or {}).get("effects") or []:
                if e not in ROBLOX_EFFECTS:
                    errors.append(f"set '{k}': effect '{e}' unknown (have {sorted(ROBLOX_EFFECTS)})")
        if story.get("lighting") and story["lighting"] not in ROBLOX_LIGHTING:
            errors.append(f"lighting '{story['lighting']}' unknown (have {sorted(ROBLOX_LIGHTING)})")
        if story.get("models"):
            errors.append("roblox stories don't use generated 'models' (the set and avatars are built in Studio)")
        from sm import roblox_models
        from sm.roblox_build import CATALOG
        beasts = roblox_models.creatures(story)
        refs = [(f"character '{k}'", story["characters"][k], "start", True) for k in sorted(beasts)]
        refs += [(f"prop '{k}'", v, "at", False) for k, v in (story.get("props") or {}).items()]
        for who, spec, place, creature in refs:
            try:
                info = roblox_models.info(spec.get("model", ""))
            except ValueError as e:
                errors.append(f"{who}: {e}")
                continue
            if creature and not info["rigged"]:
                errors.append(f"{who}: '{info['name']}' isn't rigged; list it under 'props' instead")
            if not creature and info["rigged"]:
                errors.append(f"{who}: '{info['name']}' is a rigged creature; make it a character")
            if spec.get(place) is None:
                errors.append(f"{who}: needs '{place}' (a spot path or [x, y, z(, yaw)])")
        for k, v in story.get("characters", {}).items():
            if not str(v.get("note", "")).strip():
                warnings.append(f"character '{k}': add a 'note' describing the avatar to build")
            for field, val in (v.get("avatar") or {}).items():   # catalog names (raw ids / lists pass)
                if field in CATALOG and isinstance(val, str) and not val.isdigit() and val not in CATALOG[field]:
                    errors.append(f"character '{k}': avatar {field} '{val}' unknown (have {sorted(CATALOG[field])})")
    own = story.get("models") or {}                 # generated for this story (sm/story_models.py)
    catalog = {**models.load(), **{k: {"kind": v.get("kind", "prop")} for k, v in own.items()}}
    for k, v in own.items():
        if v.get("lib"):                            # explainer prop library (assets/explainer_props/<lib>/build.py)
            from sm.story_models import LIBRARY
            if not (LIBRARY / str(v["lib"]) / "build.py").is_file() or ".." in str(v["lib"]):
                have = sorted(p.parent.name for p in LIBRARY.glob("*/build.py")) if LIBRARY.exists() else []
                errors.append(f"story model '{k}': library prop '{v['lib']}' not found (have {have})")
        elif v.get("build"):
            if not str(v["build"]).endswith(".py") or ".." in str(v["build"]):
                errors.append(f"story model '{k}': 'build' must be a .py path inside the story folder")
        elif not str(v.get("describe", "")).strip():
            errors.append(f"story model '{k}': needs a 'describe' (what to generate) or a 'build' script")
        if v.get("kind", "prop") not in ("prop", "character"):
            errors.append(f"story model '{k}': kind must be prop or character")
    if sum(1 for v in own.values() if not (v.get("build") or v.get("lib"))) > MAX_MODELS:
        warnings.append(f"{len(own)} story models: each takes ~12 min to generate (max {MAX_MODELS} suggested)")
    used = {p.get("model") for s in story.get("shots", []) for p in s.get("props", []) if isinstance(p, dict)} |            {g.get("model") for grp in story.get("groups", {}).values() for g in grp} |            {c.get("model") for c in story.get("characters", {}).values()}
    for k in own:
        if k not in used:
            warnings.append(f"story model '{k}' is declared but never used (it would be generated for nothing)")
    shots = story.get("shots")
    if not isinstance(shots, list) or not shots:
        return ["story has no shots"], []
    chars = story.get("characters", {})
    for who, look in chars.items():
        if look.get("model") and look["model"] not in catalog and not (
                rbx and str(look["model"]).startswith("asset-forge:")):
            errors.append(f"character '{who}': model '{look['model']}' not in the model library")
    groups = story.get("groups", {})
    from sm import music
    mu = story.get("music")
    if mu not in (None, "none", False) and not (isinstance(mu, dict) and set(mu) <= {"style", "volume", "bpm"}):
        errors.append('music must be "none" or {"style": "auto", "volume": 1.0, "bpm": 84}')
    sounds = [("story", story.get("bed"))] + [(f"set '{k}'", (v or {}).get("bed")) for k, v in (story.get("sets") or {}).items()]
    sounds += [(f"shot {s.get('id')}", s.get("bed")) for s in story.get("shots") or []]
    for where, v in sounds:
        if v not in (None, "none") and v not in music.BEDS:
            errors.append(f"{where}: bed '{v}' unknown (have {music.BEDS})")
    for s in story.get("shots") or []:
        if s.get("mood") is not None and s["mood"] not in music.ALL_MOODS:
            errors.append(f"shot {s.get('id')}: mood '{s['mood']}' unknown (have {music.ALL_MOODS})")
    if story.get("ambient", "night") not in AMBIENT:
        errors.append(f"ambient '{story.get('ambient')}' unknown (have {sorted(AMBIENT)})")
    seen = set()
    for i, s in enumerate(shots):
        sid = s.get("id") or f"#{i + 1}"
        where = f"shot {sid}"
        if not s.get("id"):
            errors.append(f"{where}: missing id")
        elif sid in seen:
            errors.append(f"{where}: duplicate id")
        seen.add(sid)
        if not s.get("line", "").strip():
            errors.append(f"{where}: empty narration line")
        if rbx:
            _check_roblox_shot(story, s, where, errors, warnings)
            continue
        if drama:
            _check_drama_shot(story, s, where, errors, warnings)
            continue
        real = story.get("style") in ("real", "toon")
        sets_ok, props_ok = (SETS | REAL_SETS, PROPS | REAL_PROPS) if real else (SETS, PROPS)
        st = (s.get("set") or {}).get("type", "street")
        if st not in sets_ok:
            errors.append(f"{where}: set type '{st}' unknown (have {sorted(sets_ok)})")
        if real:
            sky = (s.get("set") or {}).get("sky")
            if isinstance(sky, str) and sky not in REAL_SKIES:
                errors.append(f"{where}: sky '{sky}' unknown (have {sorted(REAL_SKIES)})")
            for p in s.get("props", []):
                mv = p.get("moves") or []
                for m in [mv] if isinstance(mv, (str, dict)) else mv:
                    verb = m if isinstance(m, str) else m.get("do")
                    if verb not in PROP_MOVES:
                        errors.append(f"{where}: move '{verb}' unknown (have {sorted(PROP_MOVES)})")
        elif any(p.get("moves") for p in s.get("props", [])):
            warnings.append(f"{where}: prop 'moves' only work with story \"style\": \"real\"")
        ids, props, gear_ids = set(), [], set()
        for p in s.get("props", []):
            if "use" in p:
                if p["use"] not in groups:
                    errors.append(f"{where}: prop group '{p['use']}' not defined in story groups")
                props += groups.get(p["use"], [])
            else:
                props.append(p)
        _check_overlays(s, where, {p.get("id") for p in props if p.get("id")}, errors, warnings)
        for p in props:
            t = p.get("type")
            if t not in props_ok:
                errors.append(f"{where}: prop type '{t}' unknown (have {sorted(props_ok)})")
                continue
            for key in PROP_REQUIRED.get(t, []):
                if key not in p:
                    errors.append(f"{where}: {t} needs '{key}'")
            if t not in ("pipe", "arrow", "light", "river") and "pos" not in p and not (t == "gear" and p.get("driven_by")):
                errors.append(f"{where}: {t} needs 'pos'")
            if t == "gear":
                if p.get("driven_by") and p["driven_by"] not in gear_ids:
                    errors.append(f"{where}: gear driven_by '{p['driven_by']}' must be listed after that gear")
                if p.get("id"):
                    gear_ids.add(p["id"])
            if t == "model" and p.get("model") and p["model"] not in catalog:
                errors.append(f"{where}: model '{p['model']}' not in the model library (have {sorted(catalog)})")
            clips = catalog.get(p.get("model"), {}).get("anims", [])
            if t == "model" and p.get("anim") and p.get("model") in catalog and p["anim"] not in clips:
                warnings.append(f"{where}: model '{p['model']}' has no clip '{p['anim']}'")
            if t == "pipe" and len(p.get("points", [])) < 2:
                errors.append(f"{where}: pipe needs at least 2 points")
            if p.get("id"):
                ids.add(p["id"])
        for c in s.get("cast", []):
            if c.get("who") not in chars:
                errors.append(f"{where}: cast '{c.get('who')}' not in characters")
            if c.get("pose", "stand") not in poses:
                errors.append(f"{where}: pose '{c.get('pose')}' unknown (have {sorted(poses)})")
            if c.get("face", "neutral") not in faces:
                errors.append(f"{where}: face '{c.get('face')}' unknown (have {sorted(faces)})")
            ids.add(c.get("id", c.get("who")))
        cam = s.get("camera", {})
        if cam.get("move", "push_in") not in MOVES:
            errors.append(f"{where}: camera move '{cam.get('move')}' unknown (have {sorted(MOVES)})")
        tgt = cam.get("target")
        hero = tgt in ("hero_door", "hero_window")
        if isinstance(tgt, str) and not hero and tgt not in ids:
            errors.append(f"{where}: camera target '{tgt}' is not a prop/cast id in this shot")
        if hero and not (st == "street" and (s.get("set") or {}).get("hero_house")):
            errors.append(f"{where}: target '{tgt}' needs a street set with hero_house true")
        for e in s.get("sfx", []):
            if e.get("type") not in SFX:
                errors.append(f"{where}: sfx '{e.get('type')}' unknown (have {sorted(SFX)})")
        words = len(s.get("line", "").split())
        if words > 22:
            warnings.append(f"{where}: {words} words is long for one still shot; consider splitting")
    if len(shots[0].get("line", "").split()) > 16:
        warnings.append("hook (first line) is over 16 words; the first 2 seconds should land the hook")
    # No length warning (user 2026-12-16: each video needs the length its story needs).
    return errors, warnings
