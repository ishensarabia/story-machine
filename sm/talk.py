"""Talking shots: picture + voice line -> lip-synced, acting video clip (InfiniteTalk on Wan 2.1 I2V 14B, native
ComfyUI nodes, no custom node pack). Used by the drama engine for shots whose speaker is on screen.

Models (in WSL ComfyUI/models, downloaded 2026-11-26): unet wan2.1-i2v-14b-480p-Q4_K_M.gguf, model_patches
wan2.1_infiniteTalk_single_fp16, text_encoders umt5_xxl_fp8_e4m3fn_scaled, vae Wan2_1_VAE_bf16, audio_encoders
wav2vec2-chinese-base_fp16 (works for any language), loras lightx2v I2V 480p step-distill (6 steps, cfg 1).

One generation = 81 frames at 25 fps (3.24 s); longer lines chain chunks: each next chunk gets the previous chunk's
frames as `previous_frames` (same audio, same start image) and adds 81 new frames, as in ComfyUI's official template.
"""
from __future__ import annotations

import json
import math
import random
import subprocess
import time
import uuid
from pathlib import Path

import requests

FPS = 25
CHUNK = 81
W, H = 480, 848                     # portrait, multiples of 16, close to 9:16 (cropped to 9:16 afterwards)
MODELS = {"unet": "wan2.1-i2v-14b-480p-Q4_K_M.gguf", "patch": "wan2.1_infiniteTalk_single_fp16.safetensors",
          "clip": "umt5_xxl_fp8_e4m3fn_scaled.safetensors", "vae": "Wan2_1_VAE_bf16.safetensors",
          "audio": "wav2vec2-chinese-base_fp16.safetensors",
          "lora": "lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors"}
STEPS = 6                           # with the lightx2v distill LoRA: cfg 1, negative = zeroed positive


# Modes: "local" = InfiniteTalk in your own ComfyUI (WSL, free, ~30 min per 3 s on this laptop); "cloud" = the SAME
# workflow sent to a ComfyUI you rent on a cloud GPU (RunPod / Vast.ai / ..., with the same models in its models/
# folders): identical results, minutes per clip, no vendor lock-in. Hosted InfiniteTalk APIs were checked 2026-11-26:
# fal.ai's is deprecated and ~$0.20/s. The cloud URL lives in config/talk.json; an access token, if the pod needs
# one, only in the environment variable named by cloud_token_env (never in a file).
CONFIG = Path(__file__).resolve().parent.parent / "config" / "talk.json"
# Default "off" since 2026-11-27: the local video models were deleted (InfiniteTalk and LTX-2.3 both took ~30 min per
# 3 s on this laptop); shots that need motion/speech are made in Google Flow by hand (sm/flow.py). "local" needs the
# models from the module docstring re-downloaded; "cloud" needs a rented ComfyUI with them (docs/cloud-gpu.md).
DEFAULTS = {"mode": "off", "cloud_url": "", "cloud_token_env": "SM_CLOUD_TOKEN"}
MODES = ("local", "cloud", "off")   # off = animatic: talking shots stay pictures (check cuts/pacing in minutes)


def load_config() -> dict:
    try:
        return {**DEFAULTS, **json.loads(CONFIG.read_text(encoding="utf-8"))}
    except FileNotFoundError:
        return dict(DEFAULTS)


def save_config(cfg: dict) -> None:
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(cfg, indent=1), encoding="utf-8")


def mode_for(story: dict | None = None) -> str:
    """SM_TALK_MODE env var (one-off runs, e.g. an animatic) wins, then story "talk_mode", else config/talk.json."""
    import os
    m = os.environ.get("SM_TALK_MODE") or (story or {}).get("talk_mode") or load_config()["mode"]
    return m if m in MODES else "local"


def make_clip(image: Path, audio: Path, prompt: str, out_dir: Path, mode: str = "local", seed: int | None = None,
              log=print) -> list[Path]:
    """Talking clip frames (25 fps PNG) from a picture + a voice line, locally or on the cloud ComfyUI."""
    if mode == "cloud":
        base, headers = cloud_target()
        return talk_clip(image, audio, prompt, out_dir, seed=seed, log=log, base=base, headers=headers)
    return talk_clip(image, audio, prompt, out_dir, seed=seed, log=log)


def local_ready() -> bool:
    """Are the InfiniteTalk models in the local ComfyUI? (deleted 2026-11-27: local mode then falls back to 'off')"""
    from sm import comfy
    try:
        r = requests.get(comfy.load_config()["url"].rstrip("/") + "/object_info/ModelPatchLoader", timeout=10)
        return MODELS["patch"] in str(r.json())
    except (requests.RequestException, ValueError):
        return False


def cloud_target() -> tuple[str, dict]:
    """(ComfyUI base URL, auth headers) for cloud mode, or a clear error saying what to set up."""
    import os
    cfg = load_config()
    url = (os.environ.get("SM_CLOUD_COMFY_URL") or cfg.get("cloud_url") or "").rstrip("/")
    if not url:
        raise SystemExit("cloud mode needs a ComfyUI on a cloud GPU: set its address as cloud_url in config/talk.json "
                         "(or the app's Talking clips panel), or switch back to local mode")
    token = os.environ.get(cfg.get("cloud_token_env") or "SM_CLOUD_TOKEN", "")
    return url, ({"Authorization": f"Bearer {token}"} if token else {})


def check_cloud() -> tuple[bool, str]:
    """Is the cloud ComfyUI reachable and does it have the InfiniteTalk models? (for the app's status line)"""
    try:
        base, headers = cloud_target()
        r = requests.get(base + "/object_info/ModelPatchLoader", headers=headers, timeout=10)
        r.raise_for_status()
        have = str(r.json())
        missing = [MODELS["patch"]] if MODELS["patch"] not in have else []
        return (not missing, "ready" if not missing else f"reachable, but missing {', '.join(missing)}")
    except SystemExit as e:
        return False, str(e)
    except Exception as e:                       # noqa: BLE001 - shown to the user as a status line
        return False, f"not reachable ({type(e).__name__})"


def chunks_for(seconds: float) -> int:
    return max(1, math.ceil(seconds * FPS / CHUNK))


def workflow(image: str, audio: str, prompt: str, n_chunks: int, seed: int, audio_scale: float = 1.0) -> dict:
    """ComfyUI API graph: shared loaders, then one InfiniteTalk + sampler + decode + SaveImage per chunk."""
    wf = {
        "unet": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": MODELS["unet"]}},
        "lora": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["unet", 0], "lora_name": MODELS["lora"],
                                                                 "strength_model": 1.0}},
        "patch": {"class_type": "ModelPatchLoader", "inputs": {"name": MODELS["patch"]}},
        "clip": {"class_type": "CLIPLoader", "inputs": {"clip_name": MODELS["clip"], "type": "wan", "device": "cpu"}},
        "pos": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["clip", 0]}},
        "neg": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["pos", 0]}},
        "vae": {"class_type": "VAELoader", "inputs": {"vae_name": MODELS["vae"]}},
        "aenc": {"class_type": "AudioEncoderLoader", "inputs": {"audio_encoder_name": MODELS["audio"]}},
        "aud": {"class_type": "LoadAudio", "inputs": {"audio": audio}},
        "aout": {"class_type": "AudioEncoderEncode", "inputs": {"audio_encoder": ["aenc", 0], "audio": ["aud", 0]}},
        "img": {"class_type": "LoadImage", "inputs": {"image": image}},
        "smp": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}},
    }
    for k in range(n_chunks):
        it = {"mode": "single_speaker", "model": ["lora", 0], "model_patch": ["patch", 0], "positive": ["pos", 0],
              "negative": ["neg", 0], "vae": ["vae", 0], "width": W, "height": H, "length": CHUNK,
              "audio_encoder_output_1": ["aout", 0], "start_image": ["img", 0], "motion_frame_count": 9,
              "audio_scale": audio_scale}
        if k:
            it["previous_frames"] = [f"dec{k - 1}", 0]
        wf[f"it{k}"] = {"class_type": "WanInfiniteTalkToVideo", "inputs": it}
        wf[f"sch{k}"] = {"class_type": "BasicScheduler", "inputs": {"model": [f"it{k}", 0], "scheduler": "normal",
                                                                    "steps": STEPS, "denoise": 1.0}}
        wf[f"cfg{k}"] = {"class_type": "CFGGuider", "inputs": {"model": [f"it{k}", 0], "positive": [f"it{k}", 1],
                                                               "negative": [f"it{k}", 2], "cfg": 1.0}}
        wf[f"noise{k}"] = {"class_type": "RandomNoise", "inputs": {"noise_seed": seed + k}}
        wf[f"s{k}"] = {"class_type": "SamplerCustomAdvanced", "inputs": {
            "noise": [f"noise{k}", 0], "guider": [f"cfg{k}", 0], "sampler": ["smp", 0], "sigmas": [f"sch{k}", 0],
            "latent_image": [f"it{k}", 3]}}
        wf[f"dec{k}"] = {"class_type": "VAEDecode", "inputs": {"samples": [f"s{k}", 0], "vae": ["vae", 0]}}
        wf[f"save{k}"] = {"class_type": "SaveImage", "inputs": {"images": [f"dec{k}", 0],
                                                                "filename_prefix": f"sm_talk/c{k}"}}
    return wf


def _upload(base: str, path: Path, headers: dict | None = None) -> str:
    with open(path, "rb") as f:
        r = requests.post(base + "/upload/image", files={"image": (path.name, f)}, data={"overwrite": "true"},
                          headers=headers or {}, timeout=300)
    r.raise_for_status()
    up = r.json()
    return f"{up['subfolder']}/{up['name']}" if up.get("subfolder") else up["name"]


def _existing_job(base: str, headers: dict, prompt: str, seed: int, n: int) -> str | None:
    """A job for this exact clip (same text prompt, seed and chunk count) that ComfyUI is running, has queued, or
    finished successfully: reuse it instead of paying another ~30 min."""
    def same(wf: dict) -> bool:
        return (isinstance(wf, dict) and wf.get("pos", {}).get("inputs", {}).get("text") == prompt
                and wf.get("noise0", {}).get("inputs", {}).get("noise_seed") == seed and f"save{n - 1}" in wf
                and f"save{n}" not in wf)
    try:
        q = requests.get(base + "/queue", headers=headers, timeout=10).json()
        for item in q.get("queue_running", []) + q.get("queue_pending", []):
            if len(item) > 2 and same(item[2]):
                return item[1]
        hist = requests.get(base + "/history?max_items=30", headers=headers, timeout=10).json()
        for pid, v in reversed(list(hist.items())):
            if v.get("status", {}).get("status_str") == "success" and same((v.get("prompt") or [None] * 3)[2]):
                return pid
    except (requests.RequestException, ValueError):
        pass
    return None


def talk_clip(image: Path, audio: Path, prompt: str, out_dir: Path, seed: int | None = None, log=print,
              timeout: float = 7200, base: str | None = None, headers: dict | None = None) -> list[Path]:
    """Generate the talking clip on a ComfyUI (default: the local one; cloud mode passes the rented one's URL);
    returns its frames (PNG, 25 fps, W x H) in order, saved into out_dir."""
    from sm import comfy
    base = (base or comfy.load_config()["url"]).rstrip("/")
    headers = headers or {}
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                str(audio)], capture_output=True, text=True, check=True).stdout.strip())
    n = chunks_for(dur)
    seed = random.randint(0, 2**31 - 1) if seed is None else seed
    pid = _existing_job(base, headers, prompt, seed, n)
    t0, last = time.time(), time.time()
    if pid:            # the same clip is already running/finished there (e.g. our process was stopped mid-clip)
        log(f"picking up the talking clip ComfyUI already has ({pid[:8]}) instead of starting over")
    else:
        wf = workflow(_upload(base, image, headers), _upload(base, audio, headers), prompt, n, seed)
        r = requests.post(base + "/prompt", json={"prompt": wf, "client_id": uuid.uuid4().hex}, headers=headers,
                          timeout=30)
        if r.status_code != 200:
            raise RuntimeError(f"ComfyUI rejected the InfiniteTalk workflow: {r.text[:1500]}")
        pid = r.json()["prompt_id"]
        log(f"talking clip queued: {dur:.1f}s of audio -> {n} chunk(s) of {CHUNK} frames")
    h: dict = {}
    while time.time() - t0 < timeout:
        try:
            h = requests.get(f"{base}/history/{pid}", headers=headers, timeout=10).json()
        except requests.RequestException:
            h = {}
        if pid in h:
            break
        if time.time() - last > 60:
            log(f"  still generating ({time.time() - t0:.0f}s)")
            last = time.time()
        time.sleep(3)
    else:
        raise TimeoutError("talking clip timed out")
    st = h[pid].get("status", {})
    if st.get("status_str") == "error":
        msgs = [m for m in st.get("messages", []) if m and m[0] == "execution_error"]
        raise RuntimeError(f"InfiniteTalk failed: {json.dumps(msgs)[:1500]}")
    out_dir.mkdir(parents=True, exist_ok=True)
    frames = []
    for k in range(n):
        for im in h[pid].get("outputs", {}).get(f"save{k}", {}).get("images", []):
            dest = out_dir / f"t_{len(frames) + 1:04d}.png"
            r = requests.get(base + "/view", params={"filename": im["filename"], "subfolder": im.get("subfolder", ""),
                                                     "type": im.get("type", "output")}, headers=headers, timeout=120)
            if r.status_code != 200 or not r.content:
                raise RuntimeError(f"couldn't download {im['filename']}")
            dest.write_bytes(r.content)
            frames.append(dest)
    log(f"talking clip ready in {time.time() - t0:.0f}s: {len(frames)} frames")
    return frames
