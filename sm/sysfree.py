"""Free GPU memory and RAM before heavy local generation (talking clips, FLUX), with a warning first.

Only apps on the list in config/free_memory.json are ever closed (browsers, chat, launchers, overlays); system
processes, editors, Claude, Blender, Roblox Studio, WSL/ComfyUI and anything not listed are never touched.
Flow: measure (per-process dedicated VRAM from Windows' GPU counters + RAM) -> list what would be closed and how much
it frees -> countdown (Ctrl+C cancels) -> polite close (like clicking X; browsers restore their tabs) -> force-close
whatever is still running after a few seconds (unsaved work in THOSE apps can be lost: that's the warning) ->
restart ComfyUI with a VRAM reserve that matches what Windows still uses (only when its queue is idle).

    python run.py free-memory --dry-run     show what would be closed, change nothing
    python run.py free-memory [--yes]       close them (--yes skips the countdown)
The review page has the same thing as "Speed up generation" (pick which apps to close). Mid-generation it helps from
the NEXT picture/clip: a running ComfyUI job keeps the GPU split it loaded with, and ComfyUI is never restarted
while it has work.
"""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "free_memory.json"
DEFAULTS = {
    "auto": False,                # True: talking clips call free() first (warning + countdown); the app toggles it
    "countdown": 15,              # seconds to cancel with Ctrl+C
    "min_vram_mb": 100,           # only close a listed app if it holds at least this much VRAM...
    "min_ram_mb": 400,            # ...or this much RAM
    "apps": ["brave", "chrome", "msedge", "firefox", "opera", "Discord", "Spotify", "steam", "steamwebhelper",
             "EpicGamesLauncher", "Teams", "ms-teams", "slack", "Zoom", "WhatsApp", "Telegram",
             "NVIDIA Overlay", "obs64", "Battle.net", "RiotClientServices"],
}
NEVER = {"dwm", "csrss", "explorer", "System", "Idle", "svchost", "winlogon", "wininit", "lsass", "services",
         "vmmemWSL", "vmmem", "vmwp", "wsl", "wslhost", "wslservice", "Code", "claude", "python", "python3.13",
         "blender", "RobloxStudioBeta", "StudioMCP", "powershell", "pwsh", "cmd", "WindowsTerminal", "conhost"}

_SNAPSHOT_PS = r"""
$v = @{}
try { (Get-Counter '\GPU Process Memory(*)\Dedicated Usage' -ErrorAction Stop).CounterSamples | ForEach-Object {
  if ($_.InstanceName -match 'pid_(\d+)') { $v[[int]$matches[1]] += $_.CookedValue } } } catch {}
Get-Process | ForEach-Object { [pscustomobject]@{ name = $_.ProcessName; pid = $_.Id;
  ram = [int64]$_.WorkingSet64; vram = [int64]($v[$_.Id]) } } | ConvertTo-Json -Compress
"""


def load_config() -> dict:
    try:
        return {**DEFAULTS, **json.loads(CONFIG.read_text(encoding="utf-8"))}
    except FileNotFoundError:
        CONFIG.parent.mkdir(parents=True, exist_ok=True)
        CONFIG.write_text(json.dumps(DEFAULTS, indent=1), encoding="utf-8")
        return dict(DEFAULTS)


def _ps(script: str, timeout: int = 60) -> str:
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], capture_output=True,
                       text=True, timeout=timeout)
    return r.stdout


def snapshot() -> dict[str, dict]:
    """{app name: {"pids": [...], "vram": bytes, "ram": bytes}} for every running app."""
    apps: dict[str, dict] = {}
    for p in json.loads(_ps(_SNAPSHOT_PS) or "[]"):
        a = apps.setdefault(p["name"], {"pids": [], "vram": 0, "ram": 0})
        a["pids"].append(p["pid"])
        a["vram"] += p["vram"] or 0
        a["ram"] += p["ram"] or 0
    return apps


def gpu_used_mb() -> tuple[int, int]:
    out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                         capture_output=True, text=True).stdout.strip().splitlines()
    used, total = (int(x) for x in out[0].split(","))
    return used, total


def plan(cfg: dict | None = None) -> list[dict]:
    """Listed apps that hold enough memory to be worth closing, biggest first."""
    cfg = cfg or load_config()
    wanted = {a.lower() for a in cfg["apps"]} - {n.lower() for n in NEVER}
    rows = []
    for name, a in snapshot().items():
        if name.lower() in wanted and (a["vram"] >= cfg["min_vram_mb"] * 2**20 or a["ram"] >= cfg["min_ram_mb"] * 2**20):
            rows.append({"name": name, **a})
    return sorted(rows, key=lambda r: (-r["vram"], -r["ram"]))


def _mb(n: int) -> str:
    return f"{n / 2**30:.1f} GB" if n >= 2**30 else f"{n / 2**20:.0f} MB"


def close_apps(names: list[str], log=print, grace: float = 8.0) -> None:
    """Close these apps (names from plan()): politely first, then force whatever is left. Never closes NEVER apps."""
    blocked = {n.lower() for n in NEVER}
    names = [n for n in names if n.lower() not in blocked]
    for n in names:                                   # polite: like clicking the window's X
        _ps(f"Get-Process -Name '{n}' -ErrorAction SilentlyContinue | ForEach-Object {{ [void]$_.CloseMainWindow() }}")
    deadline = time.time() + grace
    while time.time() < deadline:
        alive = {p["name"] for p in json.loads(_ps("Get-Process | Select-Object @{n='name';e={$_.ProcessName}} | "
                                                    "ConvertTo-Json -Compress") or "[]")}
        if not alive & set(names):
            break
        time.sleep(1)
    for n in names:                                   # tray apps (Discord, Steam) ignore a window close
        _ps(f"Stop-Process -Name '{n}' -Force -ErrorAction SilentlyContinue")
        log(f"  closed {n}")


def free(yes: bool = False, dry_run: bool = False, log=print, reason: str = "") -> dict:
    """Warn, then close the listed memory hogs and re-fit ComfyUI's VRAM reserve. Returns a small report."""
    cfg = load_config()
    used0, total = gpu_used_mb()
    rows = plan(cfg)
    log(f"[free-memory] GPU {used0 / 1024:.1f} of {total / 1024:.0f} GB in use" + (f" ({reason})" if reason else ""))
    if not rows:
        log("[free-memory] nothing on the close list is using much memory")
    else:
        log("[free-memory] WARNING: these apps will be CLOSED to free memory (unsaved work in them can be lost):")
        for r in rows:
            log(f"  - {r['name']:<20} VRAM {_mb(r['vram']):>7}   RAM {_mb(r['ram']):>7}   ({len(r['pids'])} process(es))")
        log(f"  frees about {_mb(sum(r['vram'] for r in rows))} VRAM and {_mb(sum(r['ram'] for r in rows))} RAM "
            f"(edit the list in {CONFIG.relative_to(ROOT)})")
    if dry_run:
        log("[free-memory] dry run: nothing closed")
        return {"closed": [], "gpu_used_mb": used0}
    if rows:
        if not yes:
            try:
                for k in range(int(cfg["countdown"]), 0, -1):
                    log(f"  closing in {k}s... (Ctrl+C to cancel)")
                    time.sleep(1)
            except KeyboardInterrupt:
                log("[free-memory] cancelled: nothing closed")
                return {"closed": [], "gpu_used_mb": used0, "cancelled": True}
        close_apps([r["name"] for r in rows], log)
        time.sleep(2)
    used1, _ = gpu_used_mb()
    log(f"[free-memory] GPU now {used1 / 1024:.1f} GB in use (was {used0 / 1024:.1f})")
    from sm import comfy
    comfy.fit_reserve(log=log)
    return {"closed": [r["name"] for r in rows], "gpu_used_mb": used1}
