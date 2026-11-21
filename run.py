"""story-machine CLI.

    python run.py stills   <story>            one preview image per shot (check layouts fast)
    python run.py voice    <story>            narration per shot + timeline.json (exact word timings)
    python run.py render   <story> [--final]  render all shot frames (preview = half res)
    python run.py assemble <story> [--final]  join shots, mix audio, burn captions -> output/
    python run.py make     <story> [--final]  voice + render + assemble
Options: --shots s01,s03 limits stills/render to some shots.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from sm import assemble, render, voice  # noqa: E402


def story_dir(name: str) -> Path:
    d = ROOT / "stories" / name
    if not (d / "story.json").exists():
        raise SystemExit(f"no story at {d / 'story.json'}")
    return d


def main() -> int:
    ap = argparse.ArgumentParser(description="story-machine")
    ap.add_argument("cmd", choices=["stills", "voice", "render", "assemble", "make"])
    ap.add_argument("story")
    ap.add_argument("--final", action="store_true", help="full 1080x1920 quality (slower)")
    ap.add_argument("--shots", help="comma list of shot ids")
    a = ap.parse_args()
    d = story_dir(a.story)
    q = "final" if a.final else "preview"

    if a.cmd == "stills":
        render.run_blender(d, d / "build" / "stills", "preview", still=True, shots=a.shots)
        print(f"  stills in {d / 'build' / 'stills'}")
    if a.cmd in ("voice", "make"):
        voice.build_voice(d)
    if a.cmd in ("render", "make"):
        if not (d / "build" / "timeline.json").exists():
            voice.build_voice(d)
        render.run_blender(d, d / "build" / q, q, still=False, shots=a.shots)
    if a.cmd in ("assemble", "make"):
        out = assemble.assemble(d, q)
        print(f"\n  done -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
