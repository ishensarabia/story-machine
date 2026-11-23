"""Load + progress for the review page: GPU, PC RAM, ComfyUI (WSL) memory/queue, and time left for running jobs.
Standard library only (nvidia-smi, ctypes, ComfyUI HTTP, the ComfyUI log through wsl)."""
import ctypes
import json
import re
import subprocess
import time
import urllib.request
from pathlib import Path

COMFY = "http://127.0.0.1:8188"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
TIMINGS = Path(__file__).resolve().parent.parent / "assets" / "models" / "_logs" / "timings.json"

# Model job stages: (key, label, log line that starts it, typical seconds on the user's RTX 3080 Ti)
MODEL_STAGES = [
    ("concept", "Concept art (FLUX)", "concept art queued", 25),
    ("gen3d", "3D model (TRELLIS)", "queued in ComfyUI", 700),
    ("clean", "Mesh cleanup (Blender)", "cleaning the mesh", 70),
    ("rig", "Auto-rig (MIA/UniRig)", "rigging with", 60),
    ("finish", "Weights + limbs (Blender)", "rigged in", 45),
    ("preview", "Preview render", "rendering preview", 30),
    ("view", "3D view export (Blender)", "for the 3D inspector", 30),
]


def _get(url, timeout=1.5):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read().decode())


def gpu():
    """{'name', 'used', 'total' (MiB), 'util' (%)} or None."""
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.used,memory.total,utilization.gpu",
                              "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=3,
                             creationflags=NO_WINDOW).stdout.strip().splitlines()[0]
        name, used, total, util = [x.strip() for x in out.split(",")]
        return {"name": name, "used": int(used), "total": int(total), "util": int(util)}
    except Exception:
        return None


def host_ram():
    """Windows RAM: (used GB, total GB) or None."""
    class MEM(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
    try:
        m = MEM()
        m.dwLength = ctypes.sizeof(MEM)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return (m.ullTotalPhys - m.ullAvailPhys) / 2**30, m.ullTotalPhys / 2**30
    except Exception:
        return None


def comfy():
    """ComfyUI status: {'online', 'ram_used', 'ram_total' (GB, the WSL limit), 'running', 'pending'}."""
    try:
        s = _get(COMFY + "/system_stats")["system"]
        q = _get(COMFY + "/queue")
        return {"online": True, "ram_used": (s["ram_total"] - s["ram_free"]) / 2**30,
                "ram_total": s["ram_total"] / 2**30,
                "running": len(q.get("queue_running", [])), "pending": len(q.get("queue_pending", []))}
    except Exception:
        return {"online": False}


_TQDM = re.compile(r"(?:([^\n|]{0,40}?):\s*)?(\d+)%\|[^|]*\|\s*(\d+)/(\d+)\s*\[([\d:]+)<([\d:?]+)")


def comfy_step():
    """Last progress bar in the ComfyUI log, e.g. {'what': 'Bake texture', 'n': 3, 'of': 5, 'left': '00:17'}."""
    try:
        tail = subprocess.run(["wsl", "-d", "Ubuntu", "--", "tail", "-c", "1500", "/tmp/comfyui.log"],
                              capture_output=True, timeout=4, creationflags=NO_WINDOW).stdout
        text = tail.decode("utf-8", "replace").replace("\r", "\n")
        hits = list(_TQDM.finditer(text))
        if not hits:
            return None
        m = hits[-1]
        return {"what": (m.group(1) or "").strip() or "sampling", "n": int(m.group(3)), "of": int(m.group(4)),
                "left": m.group(6)}
    except Exception:
        return None


def _typical():
    """Stage durations, learned from finished jobs (running average) on top of the defaults."""
    t = {k: s for k, _, _, s in MODEL_STAGES}
    try:
        t.update({k: v for k, v in json.loads(TIMINGS.read_text()).items() if k in t})
    except Exception:
        pass
    return t


def learn(stage_times: dict):
    """stage_times: {stage key: seconds} from a finished job -> blend into timings.json."""
    t = _typical()
    for k, secs in stage_times.items():
        if k in t and secs > 0:
            t[k] = round(0.6 * t[k] + 0.4 * secs, 1)
    try:
        TIMINGS.parent.mkdir(parents=True, exist_ok=True)
        TIMINGS.write_text(json.dumps(t, indent=1))
    except Exception:
        pass


def _planned(lines):
    """Which stages this job will run, from its command (first log line) and what already appeared."""
    head = lines[0] if lines else ""
    rigging = "--rig" in head or "model-rig" in head
    viewing = "model-view" in head
    want = {"concept": "--describe" in head, "gen3d": "model-gen" in head, "clean": rigging, "rig": rigging,
            "finish": rigging, "preview": not viewing, "view": viewing}
    return [(k, label, pat) for k, label, pat, _ in MODEL_STAGES
            if want[k] or any(pat in x for x in lines)]


def model_job_progress(lines: list[str], seen: dict, now=None):
    """Progress of a model job from its log. `seen` (kept by the caller between refreshes) remembers when each
    stage line first appeared. Returns {'stage', 'fraction', 'left' (s), 'stages': [(label, state)]}."""
    now = now or time.time()
    planned = _planned(lines)
    typ = _typical()
    current = None
    for key, _, pat in planned:
        if any(pat in x for x in lines):
            seen.setdefault(key, now)
            current = key
    total = sum(typ[k] for k, _, _ in planned) or 1
    done_s, left, stages, passed = 0.0, 0.0, [], current is not None
    for key, label, _ in planned:
        if key == current:
            el = now - seen[key]
            done_s += min(el, typ[key] * 0.97)
            left += max(typ[key] - el, 0)
            stages.append((label, "running"))
            passed = False
        elif passed:
            done_s += typ[key]
            stages.append((label, "done"))
        else:
            left += typ[key]
            stages.append((label, "waiting"))
    labels = {k: lab for k, lab, _ in planned}
    return {"stage": labels.get(current, "Starting"), "fraction": min(done_s / total, 0.99), "left": left,
            "stages": stages}


def stage_durations(seen: dict, end: float) -> dict:
    """Seconds each stage took, from the first-seen times (for learn())."""
    order = sorted(seen.items(), key=lambda kv: kv[1])
    return {k: (order[i + 1][1] if i + 1 < len(order) else end) - t for i, (k, t) in enumerate(order)}


def render_progress(lines: list[str], n_shots: int, started: float, now=None):
    """Story render: voice first, then '[sm] rendered sNN' per shot, then assembly."""
    now = now or time.time()
    done = sum(1 for x in lines if "[sm] rendered " in x)
    if done == 0:
        return {"stage": "Voice + scene setup", "fraction": 0.03, "left": None}
    per = (now - started) / done
    stage = f"Rendering shot {done + 1} of {n_shots}" if done < n_shots else "Assembling video"
    return {"stage": stage, "fraction": min(done / max(n_shots, 1), 0.98),
            "left": per * max(n_shots - done, 0) + 15}


def fmt_secs(s):
    if s is None:
        return "estimating..."
    s = int(s)
    return f"{s // 60}m {s % 60:02d}s" if s >= 60 else f"{s}s"
