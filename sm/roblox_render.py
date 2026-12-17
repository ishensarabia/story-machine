"""Roblox Studio engine for `engine: "roblox"` stories: stills and shot frames from a playtest, driven over Studio's MCP.

The story's set lives in a Studio place (`stories/<name>/scene.rbxl`, or story.json "place"), open in Studio and stamped
with workspace attribute SM_Story = <story name>. Characters are R15 (built by run.py build) or R6 models in Workspace (story.json characters name
them with "studio"). Per shot: faces (cast[].face), poses (cast[].pose, optional: unposed characters keep the pose
they have in the place) and the camera (shot "camera") are applied on the playtest client by
sm/roblox_luau/shot.luau; the move is recorded with Studio's video_capture on the portrait device "SM Portrait 1080"
and cut to frames by sm.roblox.frames_from_capture. Studio must stay open; don't use it while this runs.
"""
from __future__ import annotations

import base64
import json
import shutil
import subprocess
import time
from pathlib import Path

from sm import roblox, roblox_faces, roblox_models
from sm.studio_mcp import Studio, StudioError

LUAU = Path(__file__).resolve().parent / "roblox_luau"
DEVICE = "SM Portrait 1080"
WARMUP = 8.0                                                           # s after the playtest starts
# At full graphics quality the game renders ~35 fps while recording and the recorder gets only ~20: shots are played
# in slow motion and squeezed back (2026-12-07; half speed = ~40 source frames per second of video, 30 are needed).
RECORD_RATE = 0.5
POSES = {"stand", "sit", "point", "arms_out", "scared", "cheer", "wave", "laugh", "dance", "lie", "lie_front", "kneel"}   # shot.luau R15_POSES/R6_POSES


def studio_names(story: dict) -> dict[str, str]:
    return {k: v.get("studio", f"SM_{k.capitalize()}") for k, v in story.get("characters", {}).items()}


def shot_plan(story: dict, shot: dict) -> dict:
    """What the client needs for one shot (faces/poses by Studio model name, camera with the target resolved)."""
    names = studio_names(story)
    things = {k: roblox_models.studio_name(k, v) for k, v in (story.get("props") or {}).items()}
    beasts = {names[k] for k in roblox_models.creatures(story)}        # creatures have no face
    faces = roblox_faces.shot_faces({"characters": story.get("characters", {}), "shots": [shot]})[shot["id"]]
    faces = {m: f for m, f in faces.items() if m not in beasts}
    poses = {names[c["who"]]: c["pose"] for c in shot.get("cast", []) if c.get("pose") and c.get("who") in names}

    def framing(spec: dict) -> dict:
        cam = dict(spec or {})
        tgt = cam.get("target")
        if tgt in names or tgt in things:
            cam["target"] = names.get(tgt) or things[tgt]
        if not tgt and not cam.get("from"):
            cast = [c["who"] for c in shot.get("cast", []) if c.get("who") in names and not c.get("hidden")]
            if not cast:
                raise SystemExit(f"{shot['id']}: camera needs a target (a character or a Workspace path) or from/look")
            cam["target"] = names[cast[0]]
        return cam

    cam = framing(shot.get("camera"))
    cuts = [{"at": c["at"], "camera": framing(c.get("camera"))} for c in shot.get("cuts") or []]
    cast = [c for c in shot.get("cast", []) if c.get("who") in names]
    hidden = {names[c["who"]]: bool(c.get("hidden")) for c in cast}     # listed without "hidden" = shown again
    acts = {names[c["who"]]: a for c in cast if (a := _act(c))}
    for k, p in (shot.get("props") or {}).items():                     # {"chest": {"hidden": true}}; carries over
        hidden[things[k]] = bool(p.get("hidden"))
    return {"faces": faces, "poses": poses, "hidden": hidden, "acts": acts, "camera": cam, "cuts": cuts,
            "flash": _effect(shot.get("flash"), at=0, seconds=0.35, color=[255, 255, 255]),
            "shake": _effect(shot.get("shake"), at=0, seconds=0.6, strength=1),
            "lighting": shot.get("lighting") or _entering(story, shot).get("lighting") or story.get("lighting"),
            "effects": shot["effects"] if "effects" in shot else _entering(story, shot).get("effects", story.get("effects")),
            "vfx": [_vfx(f, {**things, **names}) for f in shot.get("vfx") or []], "scenery": shot.get("scenery") or {},
            "lights": shot.get("lights") or {}, "light_cues": shot.get("light_cues") or []}


def _entering(story: dict, shot: dict) -> dict:
    """The set's spec (its default lighting / effects) when this shot moves to a new location, else {} (so a night
    scene that runs over several shots keeps its look)."""
    shots = story.get("shots") or []
    i = next((n for n, x in enumerate(shots) if x.get("id") == shot.get("id")), 0)
    if i and shots[i - 1].get("location") == shot.get("location"):
        return {}
    return (story.get("sets") or {}).get(shot.get("location")) or {}


def _vfx(f: dict, names: dict[str, str]) -> dict:
    """A vfx entry with character keys in its points turned into Studio model names."""
    def point(v):
        if isinstance(v, str):
            return names.get(v, v)
        if isinstance(v, dict):
            return {**v, "who": names.get(v.get("who"), v.get("who"))}
        return v
    return {k: point(v) if k in ("at", "from", "to") else v for k, v in f.items()}


def _effect(v, **defaults) -> dict | None:
    """A shot's flash/shake: true, a time (share of the shot) or {at, ...} -> every field filled in."""
    if v is None or v is False:
        return None
    given = {} if v is True else v if isinstance(v, dict) else {"at": v}
    return {**defaults, **given}


def _act(c: dict) -> dict:
    """A cast entry's movement/effects in the client's form (shorthands expanded): at, turn, walk, float, scale,
    tint, fx, icon. See docs/roblox-story-schema.md."""
    a = {}
    if c.get("at") is not None:
        a["at"] = c["at"]
    if c.get("turn") is not None:
        a["turn"] = c["turn"]
    w = c.get("walk")
    if w is not None:
        a["walk"] = w if isinstance(w, dict) else {"to": w}
    for key, field in (("float", "h"), ("scale", "s")):
        v = c.get(key)
        if v is not None:
            a[key] = v if isinstance(v, dict) else {field: v}
    t = c.get("tint")
    if t is not None:
        a["tint"] = t if isinstance(t, dict) else ({"amount": 0} if t is False else {"color": t, "amount": 1})
    fx = c.get("fx")
    if fx:
        a["fx"] = fx if isinstance(fx, dict) else {"kind": fx, "at": 0.3}
    icon = c.get("icon")
    if icon:
        a["icon"] = icon if isinstance(icon, dict) else {"kind": icon, "at": 0.15}
    return a


def _long(src: str) -> str:
    """src as a Luau long-bracket string literal."""
    n = 1
    while ("]" + "=" * n + "]") in src:
        n += 1
    return "[" + "=" * n + "[\n" + src + "]" + "=" * n + "]"


def _push_modules(s: Studio, sid: str, root: str) -> None:
    code = "local RS = game:GetService('ReplicatedStorage')\n"
    for name, file in (("SM_Faces", "faces.luau"), ("SM_Models", "models.luau"), ("SM_Vfx", "vfx.luau"), ("SM_Shot", "shot.luau")):
        src = (LUAU / file).read_text(encoding="utf-8")
        code += (f"do local m = RS:FindFirstChild('{name}') or Instance.new('ModuleScript')\n"
                 f"m.Name = '{name}'; m.Source = {_long(src)}; m.Parent = RS end\n")
    code += f"RS.SM_Faces:SetAttribute('Root', '{root}')\n"
    # Realistic = sharp shadows from every light (the places were Soft); set per render, so old places get it too
    code += "game:GetService('Lighting').LightingStyle = Enum.LightingStyle.Realistic\nreturn 'ok'"
    s.luau(sid, code)


DEVICE_ON = """
local svc = game:GetService("StudioDeviceSimulatorService")
local HS = game:GetService("HttpService")
local prev = {device = svc:GetDeviceAsync(), orient = svc:GetOrientationAsync().Name}
if prev.device ~= "default" then prev.scaling = svc:GetScalingModeAsync().Name end
local have = false
for _, id in svc:GetDeviceListAsync() do if id == "%(dev)s" then have = true end end
local spec = {Name = "%(dev)s", Width = 1920, Height = 1080, PixelDensity = 96, DeviceForm = Enum.DeviceForm.Phone}
if not have then svc:CreateDeviceAsync(spec) end
svc:SetDeviceAsync("%(dev)s"); task.wait(0.3)
svc:SetOrientationAsync(Enum.ScreenOrientation.Portrait); task.wait(0.3)
svc:SetScalingModeAsync(Enum.DeviceSimulatorScalingMode.ActualResolution); task.wait(0.3)
prev.viewport = tostring(workspace.CurrentCamera.ViewportSize)
return HS:JSONEncode(prev)
"""

DEVICE_OFF = """
local svc = game:GetService("StudioDeviceSimulatorService")
pcall(function() svc:SetScalingModeAsync(Enum.DeviceSimulatorScalingMode["%(scaling)s"]) end)
task.wait(0.2)
pcall(function() svc:SetOrientationAsync(Enum.ScreenOrientation["%(orient)s"]) end)
task.wait(0.2)
if "%(device)s" == "default" then svc:StopSimulationAsync() else svc:SetDeviceAsync("%(device)s") end
task.wait(0.3)
return svc:GetDeviceAsync()
"""


def _show_studio_window(story_dir: Path, log=print) -> None:
    """A minimized Studio window records as black frames (and the Windows screen lock does the same): restore the
    window that has this story's place open. Only that window; the user's other Studio windows stay as they are."""
    import ctypes
    import sys
    if sys.platform != "win32":
        return
    u = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def visit(hwnd, _):
        buf = ctypes.create_unicode_buffer(400)
        u.GetWindowTextW(hwnd, buf, 400)
        if "Roblox Studio" in buf.value and story_dir.name in buf.value:
            found.append(hwnd)
        return True
    u.EnumWindows(visit, 0)
    for hwnd in found:
        if u.IsIconic(hwnd):
            u.ShowWindow(hwnd, 9)                   # SW_RESTORE
            u.SetForegroundWindow(hwnd)
            time.sleep(2)
            log("  [roblox] Studio was minimized: restored its window (a minimized window records black)")


def _find_studio(s: Studio, story_dir: Path, story: dict) -> str:
    place = story.get("place", "scene.rbxl")
    open_ = s.studios()
    cands = [x for x in open_ if x.get("file") == Path(place).name]
    if not cands:
        path = story_dir / place
        if not path.is_file():
            raise SystemExit(f"{path} doesn't exist (run `python run.py build {story_dir.name}` first)")
        from sm import roblox_build
        sid = roblox_build._open(s, path, print)      # launches Studio with the place and waits for it
        cands = [x for x in s.studios() if x["id"] == sid]
    for c in cands:
        if c.get("mode") != "Edit":
            s.play(c["id"], False)
        if s.luau(c["id"], "return tostring(workspace:GetAttribute('SM_Story'))").strip() == story_dir.name:
            return c["id"]
    raise SystemExit(f"the open {place} isn't stamped for '{story_dir.name}': run "
                     f"workspace:SetAttribute('SM_Story', '{story_dir.name}') in that place and save it")


def _wait_client(s: Studio, sid: str, timeout: float = 60) -> None:
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if s.luau(sid, "return game:IsLoaded() and 'ready' or 'wait'", "Client").strip() == "ready":
                return
        except StudioError:
            pass
        time.sleep(1)
    raise SystemExit("the playtest client didn't come up")


def _client(s: Studio, sid: str, call: str, timeout: float = 120) -> str:
    return s.luau(sid, "local Shot = require(game:GetService('ReplicatedStorage'):WaitForChild('SM_Shot'))\n"
                       "local HS = game:GetService('HttpService')\n" + call, "Client", timeout)


def _plan_arg(plan: dict) -> str:
    return f"HS:JSONDecode({_long(json.dumps(plan))})"


def _screenshot(s: Studio, sid: str, path: Path) -> None:
    res = s._request("tools/call", {"name": "screen_capture", "arguments": {"studio_id": sid, "capture_id": path.stem}})
    for c in res.get("content", []):
        if c.get("type") == "image":
            raw = path.with_name(path.stem + ".raw.jpg")
            raw.write_bytes(base64.b64decode(c["data"]))
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-vf", roblox.VIGNETTE, "-q:v", "2",
                            str(path)], check=True)
            raw.unlink()
            return
    raise StudioError(f"screen_capture returned no image: {str(res)[:300]}")


def _recording(text: str) -> Path:
    info = json.loads(text[text.index("{"):])
    return Path(info["artifacts"]["video"])


def render(story_dir: Path, out_dir: Path, still: bool, shots: str | None = None, log=print) -> None:
    story = json.loads((story_dir / "story.json").read_text(encoding="utf-8"))
    want = set(shots.split(",")) if shots else None
    todo = [sh for sh in story["shots"] if not want or sh["id"] in want]
    plans = {sh["id"]: shot_plan(story, sh) for sh in todo}
    tl, fps = {}, 30
    if not still:
        t = json.loads((story_dir / "build" / "timeline.json").read_text(encoding="utf-8"))
        tl, fps = {x["id"]: x for x in t["shots"]}, t["fps"]
    out_dir.mkdir(parents=True, exist_ok=True)
    root = roblox_faces.install()
    specs, staged = roblox_models.install(story)
    with Studio(timeout=180) as s:
        sid = _find_studio(s, story_dir, story)
        _show_studio_window(story_dir, log)
        _push_modules(s, sid, root)
        roblox_models.push(s, sid, specs)
        prev = json.loads(s.luau(sid, DEVICE_ON % {"dev": DEVICE}))
        log(f"  [roblox] capture viewport {prev.pop('viewport')}")
        quality = s.luau(sid, "return settings().Rendering.QualityLevel.Name").strip()
        try:
            s.play(sid, True)
            _wait_client(s, sid)
            # playtests run at a low graphics level (no shadows or background blur): full quality while recording
            s.luau(sid, "settings().Rendering.QualityLevel = Enum.QualityLevel.Level21 return 'ok'", "Client")
            _client(s, sid, "return Shot.setup()")
            time.sleep(WARMUP)                     # lights fade in over the first seconds of a playtest
            for sh in todo:
                plan = plans[sh["id"]]
                if still:
                    _client(s, sid, f"return Shot.still({_plan_arg(plan)}, 0.5)")
                    _screenshot(s, sid, out_dir / f"{sh['id']}.jpg")
                    ats = [c["at"] for c in plan["cuts"]] + [1.0]
                    for i, (a, b) in enumerate(zip(ats, ats[1:]), 1):          # one more per cut: <shot>.cut1.jpg
                        _client(s, sid, f"return Shot.peek({_plan_arg(plan)}, {(a + b) / 2:.4f})")
                        _screenshot(s, sid, out_dir / f"{sh['id']}.cut{i}.jpg")
                    _client(s, sid, "return Shot.finish()")            # end state carries into the next shot
                    log(f"  [roblox] still {sh['id']}")
                    continue
                n = tl[sh["id"]]["frames"]
                s.record(sid, True)
                try:
                    took = _client(s, sid, f"return Shot.run({_plan_arg(plan)}, {n / fps:.4f}, {RECORD_RATE})",
                                   timeout=n / fps / RECORD_RATE + 90)
                finally:
                    video = _recording(s.record(sid, False))
                try:
                    src = roblox.frames_from_capture(video, out_dir / sh["id"], n)
                finally:
                    shutil.rmtree(video.parent, ignore_errors=True)     # recordings are big; frames are what we keep
                log(f"  [roblox] {sh['id']}: {n} frames from {src} recorded ({took} s move)"
                    + ("" if src >= n else "  WARNING: fewer source frames than needed, motion will stutter"))
        finally:
            try:
                s.play(sid, False)
            finally:
                roblox_models.remove(s, sid, staged)
                s.luau(sid, f"settings().Rendering.QualityLevel = Enum.QualityLevel['{quality}'] return 'ok'")
                s.luau(sid, DEVICE_OFF % {"scaling": prev.get("scaling", "FitToWindow"),
                                          "orient": prev.get("orient", "LandscapeLeft"), "device": prev["device"]})
