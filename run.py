"""story-machine CLI.

    python run.py stills   <story>            one preview image per shot (check layouts fast)
    python run.py voice    <story>            narration per shot + timeline.json (exact word timings)
    python run.py render   <story> [--final]  render all shot frames (preview = half res; engine from story.json:
                                              blender / roblox / drama, see sm/engines.py)
    python run.py assemble <story> [--final]  join shots, mix audio, burn captions -> output/
    python run.py audio    <story>            just the sound (voice + score + sfx) -> output/<story>_audio.m4a, no frames needed
    python run.py make     <story> [--final]  voice + render + assemble (+ post text if the story has none yet)
    python run.py build    <story>            roblox: build the story's "sets" + character avatars in Studio
    python run.py post     <story>            (re)write the post title, description and hashtags -> stories/<story>/post.json
    python run.py model-add <name> --file x.glb [--height 1.8 --kind prop|character --desc "..."]
    python run.py model-gen <name> (--describe "a chubby gardener..." | --image ref.png) [--rig --rigger mia]   (your ComfyUI workflow, sm/comfy.py)
    python run.py model-preview <name>
    python run.py model-rig <name> [--rigger blender|mia|unirig|unirig_any]   auto-rig a humanoid model so story poses/walk/wave drive it
    python run.py model-view <name>           export the model (rigged .blend, fbx, ...) as a GLB for the page's 3D inspector
    python run.py models   <story>            generate the story's own "models" (ComfyUI, ~12 min each; stills/make do it too)
    python run.py dispose  <story>            delete the models generated for a story (the review page does it on approval)
    python run.py discard  <story> --yes      throw an idea away: its models, story folder and videos
    python run.py cleanup  -                  trim frames of approved stories, remove orphaned models / stale downloads
    python run.py free-memory [--dry-run] [--yes]   warn, then close memory-hungry apps (browsers, Discord...) and
                                              re-fit ComfyUI's VRAM reserve (list: config/free_memory.json)
Options: --shots s01,s03 limits stills/render to some shots.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
# The review page runs this with stdout going to a log file, which Windows opens as cp1252: any emoji or accent in a
# log line (Spanish lines, "🌊") then crashed the whole job. Always write UTF-8 and never fail on a character.
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

from sm import assemble, engines, voice  # noqa: E402


def story_dir(name: str) -> Path:
    d = ROOT / "stories" / name
    if not (d / "story.json").exists():
        raise SystemExit(f"no story at {d / 'story.json'}")
    return d


def model_cmd(a) -> int:
    from sm import comfy, models
    if a.cmd == "model-view":
        for which, src in models.views(a.story).items():
            if models.view_file(src) is None:
                print(f"  exporting the {which} model for the 3D inspector (Blender)...", flush=True)
                models.export_view(src, log=lambda m: print(m, flush=True))
        print(f"MODEL_NAME={a.story}", flush=True)
        return 0
    if a.cmd == "model-add":
        name = models.add(Path(a.file), a.story, a.height, a.kind, a.desc or "", "upload", a.license or "")
    elif a.cmd == "model-gen":
        print(f"  ComfyUI: {comfy.server_status()[1]}", flush=True)
        image = Path(a.image) if a.image else None
        if a.describe:                                   # text -> FLUX concept art -> image-to-3D workflow
            image = comfy.concept_art(a.describe, ROOT / "assets" / "models" / "_incoming" / f"concept_{a.story}.png",
                                      log=lambda m: print("  " + m, flush=True))
        mesh = comfy.generate(a.prompt or "", image, log=lambda m: print("  " + m, flush=True))
        name = models.add(mesh, a.story, a.height, a.kind, a.desc or a.describe or a.prompt or "", "comfyui",
                          "own (ComfyUI)", a.describe or a.prompt or "")
        mesh.unlink(missing_ok=True)
        if image:                                        # keep the reference image with the model
            import shutil
            shutil.copy2(image, ROOT / "assets" / "models" / name / ("concept" + image.suffix))
    elif a.cmd == "model-rig":
        name = a.story
    else:
        name = a.story
    if a.cmd == "model-rig" or (a.rig and a.cmd in ("model-add", "model-gen")):
        print(f"  auto-rigging '{name}' in Blender...", flush=True)
        rep = models.rig(name, a.faces, method=a.rigger, log=lambda m: print(m, flush=True))
        print(f"  rigged with {a.rigger}: " + ", ".join(f"{k} {rep[k]}" for k in ("faces_after", "bones", "weights")
                                                    if k in rep), flush=True)
    print(f"  model '{name}': rendering preview...", flush=True)
    print(f"  preview -> {models.preview(name)}", flush=True)
    print(f"MODEL_NAME={name}", flush=True)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="story-machine")
    ap.add_argument("cmd", choices=["stills", "voice", "render", "assemble", "audio", "make", "post", "build", "models", "dispose", "discard", "cleanup",
                                    "free-memory", "model-add", "model-gen", "model-preview", "model-rig", "model-view"])
    ap.add_argument("story", nargs="?", default="-", help="story name (or model name for model-* commands)")
    ap.add_argument("--final", action="store_true", help="full 1080x1920 quality (slower)")
    ap.add_argument("--shots", help="comma list of shot ids")
    ap.add_argument("--file", help="model-add: mesh file (.glb best)")
    ap.add_argument("--prompt", help="model-gen: text prompt for the ComfyUI workflow")
    ap.add_argument("--image", help="model-gen: reference image for the ComfyUI workflow")
    ap.add_argument("--describe", help="model-gen: character description -> FLUX concept art -> 3D (no image needed)")
    ap.add_argument("--height", type=float, default=1.8, help="model height in metres")
    ap.add_argument("--kind", default="prop", choices=["prop", "character"])
    ap.add_argument("--desc", help="model description (helps the script writer use it)")
    ap.add_argument("--rig", action="store_true", help="model-add/model-gen: auto-rig it as a humanoid character")
    ap.add_argument("--rigger", default="blender", choices=["blender", "mia", "unirig", "unirig_any"],
                    help="model-rig/--rig: blender auto-rig, or MIA / UniRig through ComfyUI")
    ap.add_argument("--faces", type=int, default=0, help="model-rig: reduce the mesh to this many faces (0 = keep full detail)")
    ap.add_argument("--license", help="where the model comes from / its licence")
    ap.add_argument("--yes", action="store_true", help="discard: confirm deleting the story; free-memory: no countdown")
    ap.add_argument("--dry-run", action="store_true", help="free-memory: only show what would be closed")
    a = ap.parse_args()
    if a.cmd == "free-memory":
        from sm import sysfree
        sysfree.free(yes=a.yes, dry_run=a.dry_run)
        return 0
    if a.cmd.startswith("model-"):
        return model_cmd(a)
    from sm import story_models
    if a.cmd == "dispose":
        story_models.dispose(a.story)
        return 0
    if a.cmd in ("discard", "cleanup"):
        from sm import cleanup
        if a.cmd == "discard":
            if not a.yes:
                raise SystemExit(f"this deletes stories/{a.story}, its videos and models; add --yes to confirm")
            cleanup.discard(a.story)
        else:
            import json
            for sd in (ROOT / "stories").iterdir():
                st = sd / "status.json"
                if st.exists() and json.loads(st.read_text(encoding="utf-8")).get("status") == "approved":
                    cleanup.trim(sd.name)
        cleanup.sweep()
        return 0
    d = story_dir(a.story)
    q = "final" if a.final else "preview"
    if a.cmd in ("models", "stills", "render", "make"):
        try:
            story_models.ensure(d, log=lambda m: print("  " + m, flush=True))
        except (RuntimeError, TimeoutError) as e:
            raise SystemExit(f"{e}" + chr(10) + f"  (rerun the same command: finished models are kept, a job ComfyUI is still "
                             f"running is picked up)")

    if a.cmd == "build":              # roblox: build the story's sets + avatars in Studio from story.json
        from sm import roblox_build
        roblox_build.build(d, log=lambda m: print("  " + m, flush=True))
        return 0
    eng = engines.of_dir(d)           # blender / roblox / drama: each fills build/stills and build/<q>/<shot>/
    if a.cmd == "stills":
        eng.stills(d, a.shots)
        print(f"  stills in {d / 'build' / 'stills'}")
    if a.cmd in ("voice", "make"):
        voice.build_voice(d)
    if a.cmd in ("render", "make"):
        if not (d / "build" / "timeline.json").exists():
            voice.build_voice(d)
        eng.render(d, q, a.shots)
    if a.cmd == "audio":
        if not (d / "build" / "timeline.json").exists():
            voice.build_voice(d)
        print(f"\n  done -> {assemble.assemble_audio(d)}")
        return 0
    if a.cmd in ("assemble", "make"):
        out = assemble.assemble(d, q)
        print(f"\n  done -> {out}")
    from sm import post
    if a.cmd == "post" or (a.cmd == "make" and post.load(d) is None):
        try:                                           # title/description/hashtags for posting (stories/<name>/post.json)
            post.write(d, log=lambda m: print("  " + m, flush=True))
        except Exception as e:                         # never fail a finished render over the post text
            if a.cmd == "post":
                raise
            print(f"  post text not written ({e}); use the Post tab or `run.py post {d.name}`")
    if a.cmd in ("stills", "make", "assemble"):        # always clean up: frames/scratch are re-made by a re-render
        from sm import cleanup
        if a.cmd != "stills":
            cleanup.trim(d.name, log=lambda m: print("  " + m))
        cleanup.sweep(log=lambda m: None if m.startswith("sweep: 0 MB") else print("  " + m))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
