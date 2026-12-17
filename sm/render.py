"""Launch headless Blender to render a story's shots (frames or one still per shot)."""
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD_SCRIPT = ROOT / "sm" / "blender" / "build_scene.py"
_BLENDER_DIR = Path(r"C:\Program Files\Blender Foundation")
# 5.2 LTS first (tested 2026-12-06), 5.0 as the fallback.
DEFAULT_BLENDERS = [_BLENDER_DIR / "Blender 5.2" / "blender.exe", _BLENDER_DIR / "Blender 5.0" / "blender.exe"]


def blender_exe() -> Path:
    exe = os.environ.get("BLENDER_EXE")
    if exe:
        return Path(exe)
    for cand in DEFAULT_BLENDERS:
        if cand.exists():
            return cand
    found = shutil.which("blender")
    if found:
        return Path(found)
    raise SystemExit("Blender not found. Set BLENDER_EXE to blender.exe.")


def run_blender(story_dir: Path, out_dir: Path, quality: str, still: bool, shots: str | None) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    timeline = story_dir / "build" / "timeline.json"
    cmd = [str(blender_exe()), "-b", "--factory-startup", "-P", str(BUILD_SCRIPT), "--",
           "--story", str(story_dir / "story.json"), "--out", str(out_dir), "--quality", quality]
    if timeline.exists():
        cmd += ["--timeline", str(timeline)]
    if still:
        cmd.append("--still")
    if shots:
        cmd += ["--shots", shots]
    log = story_dir / "build" / "blender.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    crashed = False
    with open(log, "w", encoding="utf-8", errors="replace") as lf:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                encoding="utf-8", errors="replace")
        for line in proc.stdout:
            lf.write(line)
            crashed |= line.startswith("Traceback") or line.startswith("[sm] FAILED")
            if line.startswith("[sm]") or "Error" in line or "Traceback" in line:
                print("  " + line.rstrip(), flush=True)
        proc.wait()
    print(f"  blender finished in {time.time() - t0:.0f}s (log: {log})")
    if proc.returncode != 0 or crashed:      # a script that dies while loading still exits 0
        raise SystemExit(f"Blender failed (exit {proc.returncode}); see {log}")
    if still:                                # number cards / charts drawn onto the stills for the check
        from sm import overlays
        overlays.burn_stills(story_dir, out_dir, set(shots.split(",")) if shots else None)
        from sm import sources
        sources.burn_stills(json.loads((story_dir / "story.json").read_text(encoding="utf-8")), story_dir, out_dir,
                            set(shots.split(",")) if shots else None)
