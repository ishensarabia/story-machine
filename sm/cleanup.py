"""Free disk space: discard a story idea completely, trim a finished story's render leftovers, sweep orphans.

What takes space: generated models (~40-200 MB each), rendered frame folders (build/preview, build/final),
assembly scratch (build/assemble_*), model preview renders (assets/models/_preview) and stale downloads
(assets/models/_incoming). Narration (build/voice), stills and timeline.json are small and kept by trim()."""
from __future__ import annotations

import shutil
import time
from pathlib import Path

from sm import models, story_models

ROOT = Path(__file__).resolve().parent.parent
STORIES = ROOT / "stories"
OUTPUT = ROOT / "output"
INCOMING_MAX_AGE_H = 3           # _incoming is a staging folder (a generation uses it ~12 min); older = leftover


def _size(p: Path) -> int:
    if p.is_file():
        return p.stat().st_size
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) if p.exists() else 0


def _rm(p: Path) -> int:
    n = _size(p)
    if p.is_dir():
        shutil.rmtree(p, ignore_errors=True)
    elif p.exists():
        p.unlink(missing_ok=True)
    return n


def _mb(n: int) -> str:
    return f"{n / 1e6:.0f} MB"


def trim(name: str, log=print) -> int:
    """Delete a story's rendered frames and assembly scratch (re-made by the next render). Keeps story.json,
    voice, stills, timeline, status and the finished videos in output/."""
    build = STORIES / name / "build"
    freed = sum(_rm(build / d) for d in ("preview", "final", "assemble_preview", "assemble_final"))
    if freed:
        log(f"trimmed {name}: {_mb(freed)} of frames/scratch")
    return freed


def discard(name: str, log=print) -> int:
    """Throw an idea away completely: its generated models, story folder and videos."""
    if not name or "/" in name or "\\" in name or name.startswith("."):
        raise ValueError(f"bad story name {name!r}")
    freed = sum(_size(models.MODELS / k) for k, e in models.load().items() if e.get("story") == name)
    story_models.dispose(name, log)
    freed += _rm(STORIES / name)
    for v in OUTPUT.glob(f"{name}_*.mp4"):
        freed += _rm(v)
    log(f"discarded {name}: {_mb(freed)} freed")
    return freed


def sweep(log=print) -> int:
    """Remove leftovers nobody uses: generated models whose story no longer exists, model preview scratch
    folders (the preview images in previews/ stay), stale files in _incoming. Never touches the user's own
    library models (only entries marked temp by sm/story_models.py)."""
    freed = 0
    for k, e in models.load().items():
        if e.get("temp") and e.get("story") and not (STORIES / e["story"] / "story.json").exists():
            freed += _size(models.MODELS / k)
            models.delete(k)
            log(f"removed orphaned story model {k} (story {e['story']} is gone)")
    preview_builds = models.MODELS / "_preview"
    if preview_builds.exists():
        for d in preview_builds.iterdir():
            freed += _rm(d)
    cutoff = time.time() - INCOMING_MAX_AGE_H * 3600
    incoming = models.MODELS / "_incoming"
    if incoming.exists():
        for f in incoming.iterdir():
            if f.is_file() and f.stat().st_mtime < cutoff:
                log(f"removed stale download {f.name}")
                freed += _rm(f)
    log(f"sweep: {_mb(freed)} freed")
    return freed
