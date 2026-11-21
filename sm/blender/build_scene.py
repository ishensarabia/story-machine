"""Blender entry point: build + render shots from a story.

    blender -b --factory-startup -P sm/blender/build_scene.py -- --story S --out DIR
            [--timeline T] [--quality preview|final] [--shots s01,s02] [--still]
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import kit  # noqa: E402

FPS = 30


def expand_props(story: dict, shot: dict) -> list:
    """Props with {"use": "<group>"} entries replaced by story["groups"][group] (shared sets for explainers)."""
    out = []
    for p in shot.get("props", []):
        if "use" in p:
            if p["use"] not in story.get("groups", {}):
                raise KeyError(f"prop group '{p['use']}' not in story groups {sorted(story.get('groups', {}))}")
            out += story["groups"][p["use"]]
        else:
            out.append(p)
    return out


def build_shot(story: dict, shot: dict) -> tuple[dict, list]:
    targets = {}
    set_spec = shot.get("set", {"type": "street"})
    kit.SETS[set_spec.get("type", "street")](set_spec, story, targets)
    for p in expand_props(story, shot):
        if p["type"] not in kit.PROPS:
            raise KeyError(f"unknown prop type '{p['type']}'; have {sorted(kit.PROPS)}")
        root, focus = kit.PROPS[p["type"]](p)
        if p.get("id"):
            targets[p["id"]] = focus
        if p.get("appear") and not (p["type"] == "arrow" and p.get("anim") == "grow"):
            kit.appear(root, p["appear"])
    actors = []
    for c in shot.get("cast", []):
        look = story.get("characters", {}).get(c["who"], {})
        if look.get("model"):                      # custom-model character: clips stand in for poses
            clips = look.get("clips", {})
            clip = c.get("clip") or clips.get(c.get("anim") or c.get("pose", "stand"))
            spec = {"model": look["model"], "pos": c.get("pos", [0, 0]), "turn": c.get("turn", 0), "anim": clip}
            if look.get("height"):
                spec["height"] = look["height"]
            root, focus = kit.model(spec)
            limbs = None if clip else kit.rig_limbs(root, c.get("pose", "stand"))
            if limbs:                              # auto-rigged: kit poses + walk/wave animation drive its bones
                actors.append((root, limbs, c))
            else:
                actors.append((root, None, {**c, "_has_clip": bool(clip)}))
        else:
            root, limbs, focus = kit.character(c, look)
            actors.append((root, limbs, c))
        targets[c.get("id", c["who"])] = focus
    return targets, actors


def animate_model_actor(root, spec, frames):
    """Walk for a model character: slide to `to`; bob if the model has no walk clip of its own."""
    if spec.get("anim") != "walk":
        return
    start = root.location.copy()
    to = spec.get("to", [start.x, start.y])
    root.keyframe_insert("location", frame=1)
    root.location = (to[0], to[1], start.z)
    root.keyframe_insert("location", frame=frames)
    if not spec.get("_has_clip"):
        for f in range(1, frames + 1, 6):
            root.location.z = start.z + (0.07 if (f // 6) % 2 else 0.0)
            root.keyframe_insert("location", index=2, frame=f)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--story", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--timeline")
    ap.add_argument("--quality", default="preview")
    ap.add_argument("--shots")
    ap.add_argument("--still", action="store_true")
    a = ap.parse_args(argv)

    story = json.load(open(a.story, encoding="utf-8"))
    assets = Path(__file__).resolve().parents[2] / "assets" / "models"
    kit.ASSETS = assets
    if (assets / "catalog.json").exists():
        kit.CATALOG = json.load(open(assets / "catalog.json", encoding="utf-8"))
    frames_by_id = {}
    if a.timeline and os.path.exists(a.timeline):
        frames_by_id = {s["id"]: s["frames"] for s in json.load(open(a.timeline, encoding="utf-8"))["shots"]}
    only = set(a.shots.split(",")) if a.shots else None

    for shot in story["shots"]:
        sid = shot["id"]
        if only and sid not in only:
            continue
        frames = frames_by_id.get(sid, 90)
        kit.reset()
        kit.FRAMES, kit.FPS, kit.STILL = frames, FPS, a.still
        targets, actors = build_shot(story, shot)
        for root, limbs, spec in actors:
            if limbs is None:
                animate_model_actor(root, spec, frames)
            else:
                kit.animate_character(root, limbs, spec, frames)
        cam = kit.camera(shot.get("camera", {}), targets, frames)
        kit.face_camera(cam)
        kit.setup_render(a.quality, frames, FPS, story.get("look"))
        sc = bpy.context.scene
        if a.still:
            sc.frame_set(max(1, frames // 2))
            sc.render.filepath = os.path.join(a.out, f"{sid}.jpg")
            bpy.ops.render.render(write_still=True)
        else:
            sc.render.filepath = os.path.join(a.out, sid, "f_")
            bpy.ops.render.render(animation=True)
        print(f"[sm] rendered {sid} ({frames} frames)", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        print("[sm] FAILED", flush=True)
        sys.exit(1)
