"""ComfyUI bridge: run your own 3D-model workflow (text and/or image in, mesh file out) and add the result to the
model library. Works with any workflow exported from ComfyUI with "Export (API)" (Hunyuan3D, TRELLIS, etc.).

config/comfy.json:
  url            ComfyUI server, default http://127.0.0.1:8188
  workflow       path to the API-format workflow JSON (relative to the project or absolute)
  prompt_input   [node_id, field] that receives the text prompt (auto-detected if missing)
  image_input    [node_id, field] that receives an uploaded reference image (auto-detected: LoadImage)
  output_dir     optional: ComfyUI's output folder, used if the workflow reports no file in its history
  timeout        seconds to wait for a generation (default 1800)
Only the local ComfyUI server is contacted; nothing else is sent anywhere."""
from __future__ import annotations

import json
import random
import shutil
import time
import uuid
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "comfy.json"
DEFAULTS = {"url": "http://127.0.0.1:8188", "workflow": "config/comfy_workflow_api.json", "timeout": 1800}
MESH_EXTS = (".glb", ".gltf", ".obj", ".fbx", ".ply", ".stl")
TEXT_FIELDS = ("text", "prompt", "positive", "text_prompt", "caption", "string")


def load_config() -> dict:
    try:
        return {**DEFAULTS, **json.loads(CONFIG.read_text(encoding="utf-8"))}
    except FileNotFoundError:
        return dict(DEFAULTS)


def save_config(cfg: dict) -> None:
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(cfg, indent=1), encoding="utf-8")


def _wf_path(cfg: dict) -> Path:
    p = Path(cfg["workflow"])
    return p if p.is_absolute() else ROOT / p


def server_status(cfg: dict | None = None) -> tuple[bool, str]:
    cfg = cfg or load_config()
    try:
        r = requests.get(cfg["url"].rstrip("/") + "/system_stats", timeout=3)
        r.raise_for_status()
        devs = r.json().get("devices", [])
        return True, f"connected ({devs[0].get('name', '?') if devs else 'no device info'})"
    except Exception as e:
        return False, f"not reachable at {cfg['url']} ({type(e).__name__})"


def load_workflow(cfg: dict | None = None) -> dict:
    cfg = cfg or load_config()
    path = _wf_path(cfg)
    if not path.exists():
        raise FileNotFoundError(f"no workflow at {path}. In ComfyUI open your 3D workflow, then "
                                f"Workflow menu > Export (API), and upload that file here.")
    wf = json.loads(path.read_text(encoding="utf-8"))
    if "nodes" in wf and "links" in wf:
        raise ValueError("that is the normal (UI) workflow file. Re-export it with 'Export (API)' instead.")
    if not wf or not all(isinstance(v, dict) and "class_type" in v for v in wf.values()):
        raise ValueError("workflow is not in ComfyUI API format (expected {node_id: {class_type, inputs}})")
    return wf


def candidates(wf: dict) -> dict:
    """Possible inputs: text fields holding a string, and LoadImage-style image fields."""
    text, image = [], []
    for nid, node in wf.items():
        title = node.get("_meta", {}).get("title", node["class_type"])
        for field, val in node.get("inputs", {}).items():
            if isinstance(val, str) and field in TEXT_FIELDS:
                text.append({"node": nid, "field": field, "title": title, "value": val[:80],
                             "negative": "neg" in title.lower()})
            if field == "image" and "loadimage" in node["class_type"].lower().replace("_", ""):
                image.append({"node": nid, "field": field, "title": title, "value": str(val)})
    return {"text": text, "image": image}


def pick_inputs(wf: dict, cfg: dict) -> tuple[list | None, list | None]:
    c = candidates(wf)
    t = cfg.get("prompt_input")
    if not t:
        pos = [x for x in c["text"] if not x["negative"]]
        t = [pos[0]["node"], pos[0]["field"]] if pos else None
    i = cfg.get("image_input") or ([c["image"][0]["node"], c["image"][0]["field"]] if c["image"] else None)
    return t, i


def _find_files(obj, found: list):
    """Walk a ComfyUI history 'outputs' blob for mesh files: {filename, subfolder, type} dicts or path strings."""
    if isinstance(obj, dict):
        fn = obj.get("filename")
        if isinstance(fn, str) and fn.lower().endswith(MESH_EXTS):
            found.append({"filename": fn, "subfolder": obj.get("subfolder", ""), "type": obj.get("type", "output")})
        for v in obj.values():
            _find_files(v, found)
    elif isinstance(obj, list):
        for v in obj:
            _find_files(v, found)
    elif isinstance(obj, str) and obj.lower().endswith(MESH_EXTS):
        found.append({"path": obj})


def _download(base: str, params: dict, dest: Path) -> bool:
    r = requests.get(base + "/view", params=params, timeout=300)
    if r.status_code == 200 and r.content:
        dest.write_bytes(r.content)
        return True
    return False


def generate(prompt: str = "", image: Path | None = None, out_dir: Path | None = None, log=print) -> Path:
    """Run the workflow; returns the downloaded mesh file."""
    cfg = load_config()
    base = cfg["url"].rstrip("/")
    wf = load_workflow(cfg)
    t_in, i_in = pick_inputs(wf, cfg)
    if prompt:
        if not t_in:
            raise ValueError("workflow has no text input for the prompt (set prompt_input in config/comfy.json)")
        wf[t_in[0]]["inputs"][t_in[1]] = prompt
        log(f"prompt -> node {t_in[0]}.{t_in[1]}")
    if image:
        if not i_in:
            raise ValueError("workflow has no LoadImage node for the reference image (set image_input)")
        with open(image, "rb") as f:
            r = requests.post(base + "/upload/image", files={"image": (Path(image).name, f)},
                              data={"overwrite": "true"}, timeout=60)
        r.raise_for_status()
        up = r.json()
        wf[i_in[0]]["inputs"][i_in[1]] = f"{up['subfolder']}/{up['name']}" if up.get("subfolder") else up["name"]
        log(f"image -> node {i_in[0]}.{i_in[1]}")
    if not prompt and not image:
        log("no prompt or image given: running the workflow as saved")
    for node in wf.values():                                   # new seed each run so retries differ
        for k in ("seed", "noise_seed"):
            if isinstance(node.get("inputs", {}).get(k), int):
                node["inputs"][k] = random.randint(0, 2**31 - 1)
    started = time.time()
    r = requests.post(base + "/prompt", json={"prompt": wf, "client_id": uuid.uuid4().hex}, timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"ComfyUI rejected the workflow: {r.text[:1200]}")
    pid = r.json()["prompt_id"]
    log(f"queued in ComfyUI (prompt {pid[:8]}), waiting...")
    return wait_result(pid, started, out_dir, log)


def _in_queue(base: str, pid: str) -> bool:
    q = requests.get(base + "/queue", timeout=10).json()
    return any(item[1] == pid for key in ("queue_running", "queue_pending") for item in q.get(key, []))


def running_prompts() -> list[str]:
    """Prompt ids ComfyUI is running or has queued (to pick up a job whose client gave up)."""
    base = load_config()["url"].rstrip("/")
    q = requests.get(base + "/queue", timeout=10).json()
    return [item[1] for key in ("queue_running", "queue_pending") for item in q.get(key, [])]


def cancel_story(story_name: str, log=print) -> int:
    """Stop ComfyUI work for one story's models: its image-to-3D jobs load `concept_<story>_*.png`. Pending ones are
    removed from the queue, a running one is interrupted. Other jobs (library models) are left alone."""
    base = load_config()["url"].rstrip("/")
    prefix = f"concept_{story_name}_"
    q = requests.get(base + "/queue", timeout=10).json()

    def ours(item) -> bool:
        wf = item[2] if len(item) > 2 and isinstance(item[2], dict) else {}
        return any(n.get("class_type") == "LoadImage" and str(n.get("inputs", {}).get("image", "")).rsplit("/", 1)[-1]
                   .startswith(prefix) for n in wf.values() if isinstance(n, dict))

    pending = [it[1] for it in q.get("queue_pending", []) if ours(it)]
    if pending:
        requests.post(base + "/queue", json={"delete": pending}, timeout=10)
    running = [it[1] for it in q.get("queue_running", []) if ours(it)]
    for pid in running:
        requests.post(base + "/interrupt", json={"prompt_id": pid}, timeout=10)
    n = len(pending) + len(running)
    if n:
        log(f"cancelled {n} ComfyUI job(s) for {story_name}")
    return n


def finished_job(image_name: str) -> str | None:
    """Newest successful job in ComfyUI's history whose LoadImage used this file (a finished job whose client
    was stopped before it could download the mesh)."""
    base = load_config()["url"].rstrip("/")
    hist = requests.get(base + "/history?max_items=50", timeout=10).json()
    found = None
    for pid, v in hist.items():                                # oldest first
        wf = (v.get("prompt") or [None, None, {}])[2] or {}
        if v.get("status", {}).get("status_str") == "success" and any(
                n.get("class_type") == "LoadImage" and n.get("inputs", {}).get("image") == image_name
                for n in wf.values()):
            found = pid
    return found


def wait_result(pid: str, started: float | None = None, out_dir: Path | None = None, log=print) -> Path:
    """Wait for a queued workflow and download the mesh it saved. Past `timeout` it keeps waiting as long as
    ComfyUI still has the job (a busy GPU can make TRELLIS 3x slower), up to 4x `timeout`."""
    cfg = load_config()
    base = cfg["url"].rstrip("/")
    started = started or time.time()
    limit = cfg.get("timeout", 3600)
    hist, last_note = None, time.time()
    while True:
        h = requests.get(f"{base}/history/{pid}", timeout=10).json()
        if pid in h:                                           # history only lists finished (or failed) runs
            hist = h[pid]
            break
        took = time.time() - started
        if took > limit and (took > limit * 4 or not _in_queue(base, pid)):
            raise TimeoutError(f"ComfyUI did not finish within {took:.0f}s"
                               + ("" if _in_queue(base, pid) else " (the job is no longer queued)"))
        if time.time() - last_note > 30:
            log(f"  still generating ({took:.0f}s)")
            last_note = time.time()
        time.sleep(2)
    st = hist.get("status", {})
    if st.get("status_str") == "error":
        msgs = [m for m in st.get("messages", []) if m and m[0] == "execution_error"]
        detail = msgs[0][1].get("exception_message", "") if msgs else ""
        raise RuntimeError(f"ComfyUI workflow failed: {detail[:800]}")
    files: list = []
    _find_files(hist.get("outputs", {}), files)
    out_dir = Path(out_dir or ROOT / "assets" / "models" / "_incoming")
    out_dir.mkdir(parents=True, exist_ok=True)
    for f in files:
        if "filename" in f:
            dest = out_dir / f"{int(started)}_{Path(f['filename']).name}"
            if _download(base, f, dest):
                log(f"downloaded {f['filename']} ({dest.stat().st_size / 1e6:.1f} MB)")
                return dest
        else:
            p = Path(f["path"])
            dest = out_dir / f"{int(started)}_{p.name}"
            if p.is_absolute() and p.exists():
                shutil.copy2(p, dest)
                return dest
            sub = "" if str(p.parent) in (".", "") else p.parent.as_posix()
            if _download(base, {"filename": p.name, "subfolder": sub, "type": "output"}, dest):
                return dest
    if cfg.get("output_dir"):                                  # last resort: newest mesh in ComfyUI's output folder
        newest = sorted((p for p in Path(cfg["output_dir"]).rglob("*") if p.suffix.lower() in MESH_EXTS
                         and p.stat().st_mtime >= started - 5), key=lambda p: p.stat().st_mtime)
        if newest:
            dest = out_dir / f"{int(started)}_{newest[-1].name}"
            shutil.copy2(newest[-1], dest)
            return dest
    raise RuntimeError("the workflow finished but reported no mesh file. Make sure it ends in a node that saves "
                       ".glb/.obj, or set output_dir in config/comfy.json to ComfyUI's output folder.")




# ---------------------------------------------------------------- rigging (ComfyUI-UniRig node pack)
RIG_SLOT = "sm_rig_input.glb"     # fixed file in ComfyUI/input/3d: the pack's mesh loader only lists files that
                                  # existed when ComfyUI started, so story-machine always overwrites this one


def rig_workflow(rigger: str, name: str) -> dict:
    load = {"class_type": "UniRigLoadMesh", "inputs": {"source_folder": "input", "file_path": f"3d/{RIG_SLOT}"}}
    if rigger == "mia":                                       # humanoids: Make-It-Animatable, Mixamo skeleton
        return {"1": load,
                "2": {"class_type": "MIALoadModel", "inputs": {"precision": "auto", "attn_backend": "auto"}},
                "3": {"class_type": "MIAAutoRig", "inputs": {"trimesh": ["1", 0], "model": ["2", 0], "fbx_name": name,
                                                             "no_fingers": True, "use_normal": True,
                                                             "reset_to_rest": False}},
                "4": {"class_type": "PreviewAny", "inputs": {"source": ["3", 0]}}}
    template = "mixamo" if rigger == "unirig" else "articulationxl"   # unirig_any: native skeleton, any shape
    return {"1": load,
            "2": {"class_type": "UniRigLoadModel", "inputs": {"precision": "auto", "attn_backend": "auto"}},
            "3": {"class_type": "UniRigAutoRig", "inputs": {"trimesh": ["1", 0], "model": ["2", 0], "fbx_name": name,
                                                           "skeleton_template": template}},
            "4": {"class_type": "PreviewAny", "inputs": {"source": ["3", 0]}}}


def rig_mesh(mesh: Path, rigger: str, out: Path, name: str = "sm_rig", log=print) -> Path:
    """Rig `mesh` in ComfyUI with MIA ("mia", humanoids), UniRig with Mixamo names ("unirig") or UniRig's own
    skeleton for any shape ("unirig_any"). Downloads the rigged FBX to `out`."""
    cfg = load_config()
    base = cfg["url"].rstrip("/")
    info = requests.get(base + "/object_info/UniRigLoadMesh", timeout=30)
    if info.status_code != 200 or "UniRigLoadMesh" not in info.json():
        raise RuntimeError("ComfyUI-UniRig is not installed in this ComfyUI (no UniRigLoadMesh node)")
    files = info.json()["UniRigLoadMesh"]["input"]["required"]["file_path"][1].get("options", [])
    if f"3d/{RIG_SLOT}" not in files:
        raise RuntimeError(f"ComfyUI doesn't list input/3d/{RIG_SLOT} yet: it is uploaded now, restart ComfyUI once "
                           "and try again")
    with open(mesh, "rb") as f:
        r = requests.post(base + "/upload/image", files={"image": (RIG_SLOT, f)},
                          data={"subfolder": "3d", "overwrite": "true"}, timeout=300)
    r.raise_for_status()
    log(f"mesh uploaded to ComfyUI ({mesh.stat().st_size / 1e6:.1f} MB), rigging with {rigger}...")
    # The slot file keeps its name, and the isolated loader node doesn't report the change, so ComfyUI would reuse
    # the previous mesh from its cache. Clearing the cache (and models) forces a fresh load.
    requests.post(base + "/free", json={"free_memory": True, "unload_models": True}, timeout=30)
    time.sleep(2)
    r = requests.post(base + "/prompt", json={"prompt": rig_workflow(rigger, name), "client_id": uuid.uuid4().hex},
                      timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"ComfyUI rejected the rig workflow: {r.text[:1200]}")
    pid, t0 = r.json()["prompt_id"], time.time()
    while time.time() - t0 < cfg.get("timeout", 1800):
        h = requests.get(f"{base}/history/{pid}", timeout=10).json()
        if pid in h:
            break
        time.sleep(3)
    else:
        raise TimeoutError("rigging timed out")
    st = h[pid].get("status", {})
    if st.get("status_str") == "error":
        msgs = [m for m in st.get("messages", []) if m[0] == "execution_error"]
        raise RuntimeError(f"rigging failed in ComfyUI: {json.dumps(msgs)[:1500]}")
    text = (h[pid].get("outputs", {}).get("4", {}).get("text") or [""])[0]
    if not text.lower().endswith(".fbx"):
        raise RuntimeError(f"rig node returned no FBX path: {text!r}")
    rel = text.replace("\\", "/").split("/output/", 1)[-1]          # path inside ComfyUI's output folder
    sub, fname = (rel.rsplit("/", 1) if "/" in rel else ("", rel))
    out.parent.mkdir(parents=True, exist_ok=True)
    if not _download(base, {"filename": fname, "subfolder": sub, "type": "output"}, out):
        raise RuntimeError(f"couldn't download {rel} from ComfyUI")
    log(f"rigged in {time.time() - t0:.0f}s -> {out.name} ({out.stat().st_size / 1e6:.1f} MB)")
    return out


# ---------------------------------------------------------------- concept art (text -> image, FLUX.1 schnell)
FLUX = {"unet": "flux1-schnell-Q6_K.gguf", "t5": "t5xxl_fp8_e4m3fn.safetensors", "clip_l": "clip_l.safetensors",
        "vae": "flux_ae.safetensors"}
CONCEPT_STYLE = ("full body character concept art of {desc}, single character, front view facing the camera, "
                 "standing straight in a T-pose with both arms stretched out horizontally to the sides, open empty "
                 "hands, legs slightly apart, "
                 "whole figure visible from head to feet, centered, plain light grey background, soft even studio "
                 "lighting, stylized 3D render, clean readable shapes and colors, no text, no props on the ground")


def concept_workflow(prompt: str, seed: int, size: int = 1024, height: int | None = None, steps: int = 4,
                     clip_device: str = "default") -> dict:
    """FLUX.1 schnell text -> image (size x size, or size wide x height tall). clip_device "cpu" keeps the 9.5 GB
    T5 text encoder off the GPU, so FLUX itself fits in VRAM instead of being streamed in every step."""
    clip = {"clip_name1": FLUX["t5"], "clip_name2": FLUX["clip_l"], "type": "flux"}
    if clip_device != "default":
        clip["device"] = clip_device
    return {
        "1": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": FLUX["unet"]}},
        "2": {"class_type": "DualCLIPLoader", "inputs": clip},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["2", 0]}},
        "4": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["3", 0]}},
        "5": {"class_type": "EmptySD3LatentImage", "inputs": {"width": size, "height": height or size, "batch_size": 1}},
        "6": {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["3", 0], "negative": ["4", 0],
                                                   "latent_image": ["5", 0], "seed": seed, "steps": steps, "cfg": 1.0,
                                                   "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0}},
        "7": {"class_type": "VAELoader", "inputs": {"vae_name": FLUX["vae"]}},
        "8": {"class_type": "VAEDecode", "inputs": {"samples": ["6", 0], "vae": ["7", 0]}},
        "9": {"class_type": "SaveImage", "inputs": {"images": ["8", 0], "filename_prefix": "sm_concept"}},
    }


PROP_STYLE = ("3D render of {desc}, a single object on its own, front view, the whole object visible and centered "
              "with space around it, floating on a plain light grey background, no floor, no shadow, soft even studio "
              "lighting, stylized chunky toy-like shapes, bold clean colors, crisp details, no text, no people")


WSL_COMFY = "/home/scipunk/apps/ComfyUI"      # ComfyUI lives in WSL Ubuntu (see CLAUDE.md)


def _wsl(script: str, timeout: int = 120) -> str:
    import subprocess
    # The script goes in on stdin: wsl.exe mangles `$` in command-line arguments ($(...) and $i came out empty).
    r = subprocess.run(["wsl", "-d", "Ubuntu", "--", "bash", "-ls"], input=script, capture_output=True, text=True,
                       timeout=timeout, encoding="utf-8", errors="replace")
    return r.stdout.strip()


def current_reserve() -> float | None:
    """The --reserve-vram ComfyUI was started with (GB), 0 when started without it, None when not running."""
    cmd = _wsl("pgrep -af '^.venv/bin/python main.py' | head -1")
    if not cmd:
        return None
    parts = cmd.split()
    return float(parts[parts.index("--reserve-vram") + 1]) if "--reserve-vram" in parts else 0.0


def restart(reserve_gb: float, log=print) -> None:
    """Restart ComfyUI with --reserve-vram (never while it has work queued). Same launch as its start.sh."""
    if server_status()[0] and running_prompts():      # down = nothing queued: just start it
        log("ComfyUI is busy: not restarting it now")
        return
    import subprocess
    _wsl('pkill -f "^.venv/bin/python main.py"; sleep 4')
    # ComfyUI runs in the foreground of its own detached wsl.exe: with no wsl.exe attached, WSL shuts the VM down
    # after a short idle time and takes a nohup'd ComfyUI with it (seen 2026-11-27, WSL 2.7.8).
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) \
        | getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen(["wsl", "-d", "Ubuntu", "--", "bash", "-lc",
                      f"cd {WSL_COMFY} && exec .venv/bin/python main.py --reserve-vram {reserve_gb:.1f} "
                      f"> ~/comfyui.log 2>&1"],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=flags, close_fds=True)
    out = _wsl('for i in $(seq 1 120); do sleep 1; ss -tln | grep -q ":8188" && { echo up; exit 0; }; done; echo down',
               timeout=150)
    log(f"ComfyUI restarted with {reserve_gb:.1f} GB VRAM reserved ({out})")


def fit_reserve(log=print, margin_gb: float = 0.8) -> None:
    """Size ComfyUI's VRAM reserve to what Windows and other apps really use right now (+ margin): too small and a
    big model runs out of memory, too big and it is streamed from RAM every step (~10x slower)."""
    import subprocess
    if not server_status()[0]:
        return
    free_vram()
    time.sleep(3)
    used = int(subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                              capture_output=True, text=True).stdout.split()[0])
    want = round(max(1.0, used / 1024 - 0.4 + margin_gb), 1)     # ~0.4 GB of `used` is ComfyUI's own CUDA context
    have = current_reserve()
    if have is not None and abs(have - want) >= 0.75:
        restart(want, log)
    else:
        log(f"ComfyUI VRAM reserve {have} GB already fits ({used / 1024:.1f} GB in use by others)")


def free_vram() -> None:
    """Ask ComfyUI to unload its models (after a batch, so Blender/Studio/the desktop get the GPU back)."""
    try:
        requests.post(load_config()["url"].rstrip("/") + "/free", json={"free_memory": True, "unload_models": True},
                      timeout=30)
    except requests.RequestException:
        pass


ZIMAGE = {"unet": "z_image_turbo-Q8_0.gguf", "clip": "Qwen3-4B-Q8_0.gguf", "vae": "flux_ae.safetensors"}


def zimage_workflow(prompt: str, seed: int, width: int, height: int, steps: int = 8,
                    clip_device: str = "default") -> dict:
    """Z-Image Turbo (Apache 2.0, 6B, distilled), settings from ComfyUI's official template: lumina2 text encoder
    (Qwen3-4B), AuraFlow shift 3, 8 steps, cfg 1, res_multistep/simple, zeroed negative. Same VAE as FLUX."""
    clip = {"clip_name": ZIMAGE["clip"], "type": "lumina2"}
    if clip_device != "default":
        clip["device"] = clip_device
    return {
        "1": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": ZIMAGE["unet"]}},
        "1b": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3.0}},
        "2": {"class_type": "CLIPLoaderGGUF", "inputs": clip},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["2", 0]}},
        "4": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["3", 0]}},
        "5": {"class_type": "EmptySD3LatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}},
        "6": {"class_type": "KSampler", "inputs": {"model": ["1b", 0], "positive": ["3", 0], "negative": ["4", 0],
                                                   "latent_image": ["5", 0], "seed": seed, "steps": steps, "cfg": 1.0,
                                                   "sampler_name": "res_multistep", "scheduler": "simple",
                                                   "denoise": 1.0}},
        "7": {"class_type": "VAELoader", "inputs": {"vae_name": ZIMAGE["vae"]}},
        "8": {"class_type": "VAEDecode", "inputs": {"samples": ["6", 0], "vae": ["7", 0]}},
        "9": {"class_type": "SaveImage", "inputs": {"images": ["8", 0], "filename_prefix": "sm_image"}},
    }


def text_to_image(prompt: str, out: Path, seed: int, width: int = 1024, height: int = 1024, steps: int = 4,
                  log=print, label: str = "image", clip_device: str = "default", model: str = "flux") -> Path:
    """Run a text-to-image model in ComfyUI on a finished prompt and save the picture to `out`.
    model "flux" = FLUX.1 schnell (concept art, default), "zimage" = Z-Image Turbo (photoreal people)."""
    base = load_config()["url"].rstrip("/")
    wf = (zimage_workflow(prompt, seed, width, height, steps, clip_device) if model == "zimage"
          else concept_workflow(prompt, seed, width, height, steps, clip_device))
    r = requests.post(base + "/prompt", json={"prompt": wf, "client_id": uuid.uuid4().hex}, timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"ComfyUI rejected the {label} workflow (is {model} installed?): {r.text[:1200]}")
    pid, t0 = r.json()["prompt_id"], time.time()
    log(f"{label} queued ({'Z-Image Turbo' if model == 'zimage' else 'FLUX schnell'}, seed {seed})...")
    h: dict = {}
    while time.time() - t0 < 900:
        try:                                   # WSL's port forward drops a request now and then under load
            h = requests.get(f"{base}/history/{pid}", timeout=10).json()
        except requests.RequestException:
            h = {}
        if pid in h:
            break
        time.sleep(2)
    else:
        raise TimeoutError(f"{label} timed out")
    if h[pid].get("status", {}).get("status_str") == "error":
        raise RuntimeError(f"{label} failed: {json.dumps(h[pid]['status'].get('messages'))[:1500]}")
    imgs = h[pid].get("outputs", {}).get("9", {}).get("images", [])
    if not imgs:
        raise RuntimeError(f"{label} produced no image")
    out.parent.mkdir(parents=True, exist_ok=True)
    im = imgs[0]
    if not _download(base, {"filename": im["filename"], "subfolder": im.get("subfolder", ""), "type": "output"}, out):
        raise RuntimeError(f"couldn't download the {label}")
    log(f"{label} ready in {time.time() - t0:.0f}s -> {out.name}")
    return out


def concept_art(desc: str, out: Path, seed: int | None = None, log=print, style: str | None = None) -> Path:
    """Description -> concept image (FLUX.1 schnell in ComfyUI), saved to `out`. Default style: front-view,
    full-body T-pose character; pass style=PROP_STYLE for objects."""
    seed = random.randint(0, 2**31 - 1) if seed is None else seed
    prompt = (style or CONCEPT_STYLE).format(desc=desc.strip().rstrip("."))
    return text_to_image(prompt, out, seed, log=log, label="concept art")
