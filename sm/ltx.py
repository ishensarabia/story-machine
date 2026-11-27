"""LTX-2.3 image + audio -> video (lip sync AND body/camera motion from the prompt), local ComfyUI, GGUF models.

Mirrors ComfyUI's official template "LTX-2.3: Image Audio to Video" (video_ltx2_3_ia2v) with the fp8 checkpoint swapped
for unsloth's GGUF files (the 29 GB checkpoint doesn't fit this laptop): stage 1 at half size, our audio encoded and
frozen (noise mask 0, so it is kept, not regenerated), 8 distilled steps -> 2x latent upscale -> 3 refine steps ->
tiled decode. Only the frames are saved; the audio is ours already.

Models (WSL ComfyUI/models, downloaded 2026-11-26, user approved ~29 GB): unet ltx-2.3-22b-dev-Q4_K_S.gguf,
text_encoders gemma-3-12b-it-qat-UD-Q4_K_XL.gguf + ltx-2.3-22b-dev_embeddings_connectors.safetensors,
vae ltx-2.3-22b-dev_video_vae / _audio_vae, loras ltx_2.3_22b_distilled_1.1 (0.5), latent_upscale_models
ltx-2.3-spatial-upscaler-x2-1.1. Licence: LTX-2 Community License.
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

FPS = 24
W, H = 576, 1024                      # portrait 9:16; stage 1 runs at W/2 x H/2 (both multiples of 32)
M = {"unet": "ltx-2.3-22b-dev-Q4_K_S.gguf", "gemma": "gemma-3-12b-it-qat-UD-Q4_K_XL.gguf",
     "connectors": "ltx-2.3-22b-dev_embeddings_connectors.safetensors",
     "vae": "ltx-2.3-22b-dev_video_vae.safetensors", "audio_vae": "ltx-2.3-22b-dev_audio_vae.safetensors",
     "lora": "ltx_2.3_22b_distilled_1.1_lora_dynamic_fro09_avg_rank_111_bf16.safetensors",
     "upscaler": "ltx-2.3-spatial-upscaler-x2-1.1.safetensors"}
NEGATIVE = ("pc game, console game, video game, cartoon, childish, ugly, subtitles, captions, text, watermark, "
            "blurry, distorted face")
STAGE1 = "1.0, 0.99375, 0.9875, 0.98125, 0.975, 0.909375, 0.725, 0.421875, 0.0"     # from the official template
STAGE2 = "0.85, 0.7250, 0.4219, 0.0"


def frames_for(seconds: float) -> int:
    """LTX lengths are 8k + 1 frames."""
    return math.ceil(seconds * FPS / 8) * 8 + 1


def workflow(image: str, audio: str, prompt: str, seconds: float, seed: int, vae_loader: str = "VAELoader") -> dict:
    n = frames_for(seconds)
    vae = (lambda name: {"class_type": vae_loader, "inputs": {"vae_name": name}} if vae_loader == "VAELoader" else
           {"class_type": vae_loader, "inputs": {"vae_name": name, "device": "main_device", "weight_dtype": "bf16"}})
    return {
        "unet": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": M["unet"]}},
        "lora": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["unet", 0], "lora_name": M["lora"],
                                                                 "strength_model": 0.5}},
        "clip": {"class_type": "DualCLIPLoaderGGUF", "inputs": {"clip_name1": M["gemma"], "clip_name2": M["connectors"],
                                                                "type": "ltxv"}},
        "vae": vae(M["vae"]),
        "avae": vae(M["audio_vae"]),
        "ups": {"class_type": "LatentUpscaleModelLoader", "inputs": {"model_name": M["upscaler"]}},
        "pos": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["clip", 0]}},
        "neg": {"class_type": "CLIPTextEncode", "inputs": {"text": NEGATIVE, "clip": ["clip", 0]}},
        "cond": {"class_type": "LTXVConditioning", "inputs": {"positive": ["pos", 0], "negative": ["neg", 0],
                                                              "frame_rate": float(FPS)}},
        # picture
        "img": {"class_type": "LoadImage", "inputs": {"image": image}},
        "size": {"class_type": "ResizeImageMaskNode", "inputs": {"input": ["img", 0], "resize_type": "scale dimensions",
                                                                 "resize_type.width": W, "resize_type.height": H,
                                                                 "resize_type.crop": "center", "scale_method": "lanczos"}},
        "prep": {"class_type": "LTXVPreprocess", "inputs": {"image": ["size", 0], "img_compression": 18}},
        # our audio, frozen
        "aud": {"class_type": "LoadAudio", "inputs": {"audio": audio}},
        "trim": {"class_type": "TrimAudioDuration", "inputs": {"audio": ["aud", 0], "start_index": 0.0,
                                                               "duration": float(seconds)}},
        "aenc": {"class_type": "LTXVAudioVAEEncode", "inputs": {"audio": ["trim", 0], "audio_vae": ["avae", 0]}},
        "amask": {"class_type": "SolidMask", "inputs": {"value": 0.0, "width": W, "height": H}},
        "alat": {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["aenc", 0], "mask": ["amask", 0]}},
        # stage 1: half size
        "empty": {"class_type": "EmptyLTXVLatentVideo", "inputs": {"width": W // 2, "height": H // 2, "length": n,
                                                                   "batch_size": 1}},
        "i2v1": {"class_type": "LTXVImgToVideoInplace", "inputs": {"vae": ["vae", 0], "image": ["prep", 0],
                                                                   "latent": ["empty", 0], "strength": 0.7,
                                                                   "bypass": False}},
        "av1": {"class_type": "LTXVConcatAVLatent", "inputs": {"video_latent": ["i2v1", 0], "audio_latent": ["alat", 0]}},
        "g1": {"class_type": "CFGGuider", "inputs": {"model": ["lora", 0], "positive": ["cond", 0],
                                                     "negative": ["cond", 1], "cfg": 1.0}},
        "smp": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}},
        "sig1": {"class_type": "ManualSigmas", "inputs": {"sigmas": STAGE1}},
        "n1": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
        "s1": {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["n1", 0], "guider": ["g1", 0],
                                                                 "sampler": ["smp", 0], "sigmas": ["sig1", 0],
                                                                 "latent_image": ["av1", 0]}},
        "sep1": {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": ["s1", 0]}},
        # stage 2: 2x upscale + refine
        "crop": {"class_type": "LTXVCropGuides", "inputs": {"positive": ["cond", 0], "negative": ["cond", 1],
                                                            "latent": ["sep1", 0]}},
        "up": {"class_type": "LTXVLatentUpsampler", "inputs": {"samples": ["sep1", 0], "upscale_model": ["ups", 0],
                                                               "vae": ["vae", 0]}},
        "i2v2": {"class_type": "LTXVImgToVideoInplace", "inputs": {"vae": ["vae", 0], "image": ["prep", 0],
                                                                   "latent": ["up", 0], "strength": 1.0,
                                                                   "bypass": False}},
        "av2": {"class_type": "LTXVConcatAVLatent", "inputs": {"video_latent": ["i2v2", 0], "audio_latent": ["sep1", 1]}},
        "g2": {"class_type": "CFGGuider", "inputs": {"model": ["lora", 0], "positive": ["crop", 0],
                                                     "negative": ["crop", 1], "cfg": 1.0}},
        "sig2": {"class_type": "ManualSigmas", "inputs": {"sigmas": STAGE2}},
        "n2": {"class_type": "RandomNoise", "inputs": {"noise_seed": 42}},
        "s2": {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["n2", 0], "guider": ["g2", 0],
                                                                 "sampler": ["smp", 0], "sigmas": ["sig2", 0],
                                                                 "latent_image": ["av2", 0]}},
        "sep2": {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": ["s2", 0]}},
        "dec": {"class_type": "VAEDecodeTiled", "inputs": {"samples": ["sep2", 0], "vae": ["vae", 0], "tile_size": 768,
                                                           "overlap": 64, "temporal_size": 4096, "temporal_overlap": 4}},
        "save": {"class_type": "SaveImage", "inputs": {"images": ["dec", 0], "filename_prefix": "sm_ltx/f"}},
    }


def _upload(base: str, path: Path) -> str:
    with open(path, "rb") as f:
        r = requests.post(base + "/upload/image", files={"image": (path.name, f)}, data={"overwrite": "true"},
                          timeout=300)
    r.raise_for_status()
    up = r.json()
    return f"{up['subfolder']}/{up['name']}" if up.get("subfolder") else up["name"]


def talk_clip(image: Path, audio: Path, prompt: str, out_dir: Path, seed: int | None = None, log=print,
              timeout: float = 7200, vae_loader: str = "VAELoader") -> list[Path]:
    """Generate the clip; returns its frames (PNG, 24 fps, W x H) in order, saved into out_dir."""
    from sm import comfy
    base = comfy.load_config()["url"].rstrip("/")
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                str(audio)], capture_output=True, text=True, check=True).stdout.strip())
    seed = random.randint(0, 2**31 - 1) if seed is None else seed
    wf = workflow(_upload(base, image), _upload(base, audio), prompt, dur, seed, vae_loader)
    r = requests.post(base + "/prompt", json={"prompt": wf, "client_id": uuid.uuid4().hex}, timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"ComfyUI rejected the LTX workflow: {r.text[:2000]}")
    pid, t0, last = r.json()["prompt_id"], time.time(), time.time()
    log(f"LTX clip queued: {dur:.1f}s -> {frames_for(dur)} frames at {W}x{H}")
    h: dict = {}
    while time.time() - t0 < timeout:
        try:
            h = requests.get(f"{base}/history/{pid}", timeout=10).json()
        except requests.RequestException:
            h = {}
        if pid in h:
            break
        if time.time() - last > 60:
            log(f"  still generating ({time.time() - t0:.0f}s)")
            last = time.time()
        time.sleep(3)
    else:
        raise TimeoutError("LTX clip timed out")
    st = h[pid].get("status", {})
    if st.get("status_str") == "error":
        msgs = [m for m in st.get("messages", []) if m and m[0] == "execution_error"]
        raise RuntimeError(f"LTX failed: {json.dumps(msgs)[:2000]}")
    out_dir.mkdir(parents=True, exist_ok=True)
    frames = []
    for im in h[pid].get("outputs", {}).get("save", {}).get("images", []):
        dest = out_dir / f"t_{len(frames) + 1:04d}.png"
        r = requests.get(base + "/view", params={"filename": im["filename"], "subfolder": im.get("subfolder", ""),
                                                 "type": im.get("type", "output")}, timeout=120)
        r.raise_for_status()
        dest.write_bytes(r.content)
        frames.append(dest)
    log(f"LTX clip ready in {time.time() - t0:.0f}s: {len(frames)} frames")
    return frames
