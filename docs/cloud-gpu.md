# Talking clips on a cloud GPU

Talking clips (InfiniteTalk, `sm/talk.py`) take ~30 min per 3 s on the laptop. Cloud mode sends the SAME ComfyUI
workflow to a ComfyUI running on a rented GPU, so results match local exactly, just faster. Switch in the app sidebar
("🎙️ Talking clips") or set `mode` in `config/talk.json`; a story can force one with `"talk_mode": "local" | "cloud"`.

## What the cloud ComfyUI needs

A recent ComfyUI (it must have the core nodes `WanInfiniteTalkToVideo`, `ModelPatchLoader`, `AudioEncoderLoader`)
plus the ComfyUI-GGUF node pack, and these files in its `models/` folders (same names as local):

| folder | file | source |
|---|---|---|
| unet | `wan2.1-i2v-14b-480p-Q4_K_M.gguf` | huggingface.co/city96/Wan2.1-I2V-14B-480P-gguf |
| model_patches | `wan2.1_infiniteTalk_single_fp16.safetensors` | huggingface.co/Comfy-Org/Wan_2.1_ComfyUI_repackaged |
| text_encoders | `umt5_xxl_fp8_e4m3fn_scaled.safetensors` | same repo |
| vae | `Wan2_1_VAE_bf16.safetensors` | huggingface.co/Kijai/WanVideo_comfy |
| audio_encoders | `wav2vec2-chinese-base_fp16.safetensors` | huggingface.co/Kijai/wav2vec2_safetensors |
| loras | `lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors` | huggingface.co/Kijai/WanVideo_comfy |

About 24 GB. On a 24 GB+ GPU the fp8 model from the official template also fits, but then change `talk.MODELS["unet"]`.

## Connecting

1. Start the pod with ComfyUI's port (8188) exposed over HTTPS (RunPod's proxy URL, or similar).
2. Paste the address in the app ("Cloud ComfyUI address") and press "Check cloud": it should say `ready`.
3. If the pod requires a token, set it in the environment variable named in `config/talk.json` (`cloud_token_env`,
   default `SM_CLOUD_TOKEN`); it's sent as `Authorization: Bearer <token>` and never written to a file.
4. Stop the pod when the batch is done: it bills by the hour while it runs.

Hosted InfiniteTalk APIs were checked on 2026-11-26: fal.ai's endpoint is deprecated and cost ~$0.20/s, so the
rented-ComfyUI route is the supported cloud path.
