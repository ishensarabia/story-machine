# Drama engine: notes for Claude (moved word for word from CLAUDE.md, 2026-12-17)

## Drama engine (built 2026-11-26)
User asked for "2D realistic novel" dramas like the trending micro-drama shorts, with a multicultural cast (not only
Korean). The reference they sent (a 1h51m YouTube compilation) is LIVE-ACTION (filmed actors, English dub, burned-in
subtitles, fast cuts); we can't film, so the engine is photoreal AI stills + slow camera moves + a voice per character.
- `sm/drama_render.py`: prompt per shot = STYLE + framing + `image` + each cast member's fixed `look` (+expression,
  action) + location text + story `look`; FLUX.1 schnell Q6 in ComfyUI at 864x1536; cached in build/images/<id>.png
  + .json (prompt+seed key; a shot `seed` rerolls one picture). Camera moves = sub-pixel affine crops (PIL) -> frames.
  Schema: docs/drama-story-schema.md; example/spike: stories/drama-test ("The Second Ring", Nigerian/Filipino/Indian
  cast, 10 shots, 55 s) -> output/drama-test_preview.mp4 (not reviewed by the user yet).
- Shared additions: shot `speaker` -> that character's `voice`/`rate` (sm/voice.shot_voice, any engine); caption style
  `subtitles` (phrases, assemble._phrases; drama default) vs `words`; comfy.text_to_image / free_vram.
- Speed: with T5 on the GPU, FLUX (Q6, ~10 GB) is streamed every step on the 16 GB laptop GPU: ~170 s/picture. T5 on
  CPU (DualCLIPLoader device "cpu", drama_render.CLIP_DEVICE) -> ~70 s. WSL then holds ~10 GB RAM: faster-whisper ran
  out of memory (mkl_malloc) while ComfyUI was loaded; ensure_images frees ComfyUI after each batch.
- Consistency (spike): same "type" of person each time, but faces/hair drift between shots (Amara's short coils became
  locs), two-person shots blend features, signs come out as gibberish text, action prompts are partly ignored
  (kneeling -> standing). NEXT: an identity-reference model (PuLID-FLUX, FLUX Kontext, or Qwen-Image-Edit; all multi-GB
  downloads: ask first; check licences for monetised use), maybe image-to-video (Wan) for a few hero shots.

- Talking shots (user: "the characters don't speak, no acting"): InfiniteTalk, native ComfyUI nodes
  (WanInfiniteTalkToVideo, ModelPatchLoader, AudioEncoderLoader), `sm/talk.py` (not wired into drama_render yet).
  24.4 GB downloaded 2026-11-26 (user approved): unet wan2.1-i2v-14b-480p-Q4_K_M.gguf, model_patches
  wan2.1_infiniteTalk_single_fp16, text_encoders umt5_xxl_fp8_e4m3fn_scaled, vae Wan2_1_VAE_bf16, audio_encoders
  wav2vec2-chinese-base_fp16, loras lightx2v I2V 480p distill (6 steps, cfg 1). Test: Amara s06 at 480x848, 81 frames
  -> lip sync and expression clearly work (stories/drama-test/build/talk_test/s06_talk.mp4) but took 29.5 min:
  other apps hold ~4.7 GB VRAM -> first run OOM; restarted ComfyUI with `--reserve-vram 5` (start.sh NOT edited) ->
  only 3.9 GB usable, 7.3 GB of WAN streamed per step (~270 s/step x 6).
- Languages: story `"language": "en" | "es"` (sm/languages.py) for all engines: default voice, whisper language,
  voice-language check in validate, writer rule (Spanish lines, English picture prompts, es- voices by country).
  English prompts/validation unchanged (verified). Spanish whisper timing verified (es-DO voice, ¿ kept).

- Realism (user: "they don't look realistic at all like the video"): drama pictures now use Z-Image Turbo
  (Apache 2.0; unet z_image_turbo-Q8_0.gguf 7.2 GB + text_encoders Qwen3-4B-Q8_0.gguf 4.3 GB, reuses flux_ae; downloaded
  2026-11-26, user approved; `comfy.zimage_workflow`, settings from ComfyUI's official template). Same prompt + seed vs
  schnell: real proportions/skin instead of big-eyed waxy faces. ~200-270 s per 864x1536 picture (reserve 5 GB).
  New "real still frame" STYLE (no grade/neon); never mention cameras in prompts (Z-Image drew a tripod camera).
  Single-character shots use one seed per character (`shot_seed`): same seed -> clearly the same face across shots.
  Rejected: FLUX Krea dev (weights non-commercial), Qwen-Image 2.1 (research licence), schnell kept as fallback.
- Speed panel: review page sidebar "⚡ Speed up generation" (sm/sysfree.py + `run.py free-memory [--dry-run]`): scan,
  tick apps from config/free_memory.json, close (polite then force), re-fit ComfyUI `--reserve-vram` only when idle
  (`comfy.fit_reserve`). Mid-generation helps from the next job. User said: don't close apps without asking; `auto`
  is off by default.

- Talking shots wired (2026-11-26): `drama_render.is_talking` (speaker on screen in close/medium/over_shoulder,
  `"talk": false` opts out) -> `_talk_frames` (cached in build/talk/<id>/, audio = lead + line + hold so lips match the
  mix, 25 -> 30 fps). Modes (`talk.mode_for`: story `talk_mode`, else config/talk.json, app "🎙️ Talking clips"
  panel): local = own ComfyUI; cloud = the SAME workflow on a rented ComfyUI (cloud_url; token only via env
  SM_CLOUD_TOKEN), docs/cloud-gpu.md. fal.ai's hosted InfiniteTalk is deprecated (~$0.20/s): not used.
- Preview `stories/drama-preview` (s02 still, s06 Amara talks, s07 Daniel talks): Z-Image pictures ~1 min each;
  s06 clip done and convincing (output/drama-preview_s06_talking.mp4); the job was killed by Claude Code's low-memory
  guard during s07 (Windows 2.4 GB free: WSL 13 GB, Brave 3.4 GB). Don't rerun it unasked; local talking clips
  need the RAM freed first (or cloud mode).

- Money rule (user, 2026-11-26): nothing that costs money now. Veo/Gemini API (no free tier) was NOT added. Free
  routes only: local generation + Google Flow BY HAND (no Flow API; never automate its website).
- Flow workflow (`sm/flow.py`, review page "🌊 Flow" tab on drama stories): per shot a Veo prompt (spoken line in
  quotes, 9:16, no subtitles) + picture download; the user imports the clip they made in Flow -> build/flow/<id>.mp4.
  render uses its frames; voice uses its audio for speaker shots (Veo's voice, `.flow.mp3`, captions re-timed;
  story `flow_audio: false` keeps TTS). Tested end to end with a stand-in clip (import -> voice -> frames -> assemble).
- `talk._existing_job`: a rerun picks up a talking clip ComfyUI is still running/finished (same prompt, seed, chunks)
  instead of starting over (needed after the low-memory guard killed the preview job mid-clip).

- Local video models ABANDONED 2026-11-27 (user: "they don't talk at all, this is very inefficient"). LTX-2.3
  image+audio->video (sm/ltx.py, GGUF Q4_K_S + gemma QAT, official ia2v template wiring, no KJNodes needed: core
  VAELoader loads the split VAEs) gave the best local result (576x1024, real lip sync with OUR voice, crying, head
  shake) but took 31 min for 3.3 s, same as InfiniteTalk (~30 min / 3 s): a 16 GB laptop GPU + 14 GB WSL RAM streams
  these 14-22B models every step. User chose to delete both: ~50 GB removed from WSL ComfyUI/models (InfiniteTalk set +
  LTX set; Z-Image, FLUX, TRELLIS/rig models kept). talk mode now defaults to "off" (pictures + camera moves); sm/talk.py
  and sm/ltx.py stay as reference (re-download to use, or a cloud GPU). Direction: Google Flow by hand (sm/flow.py,
  "🌊 Flow" tab) for motion/dialogue shots; our pipeline = TV shot list, consistent Z-Image start frames, prompts,
  editing, subtitles, music. Don't propose more local video models on this laptop.
- First real Flow clip (2026-11-27, the-note-in-locker-twelve s03, free plan = 720x1280, 7.9 s): good lip sync, but Veo
  added an unscripted reply from the listener, said "Siobhan" like "Simon", and duplicated a prop after the line.
  So `veo_prompt` now says "exactly this one line and nothing else", the listeners stay silent, the line starts in the
  first second, nothing appears or duplicates, and names use the character's optional `say` spelling (prompt only).
  `import_clip` keeps the download as `<shot>.raw.mp4` and trims the clip to the scripted line (whisper word times,
  `trim_span`).

- Post text (2026-12-03): `sm/post.py` -> `stories/<name>/post.json` (title, post_caption, hashtags, per-platform
  `posts` in clip-machine's `build_posts` layout). Written by `claude -p` (no spoilers, story language, part-2/comment
  CTA), automatically after the first `make`, or `run.py post <story>` / review page "📣 Post" tab (copy buttons,
  editable). Engine tags (#roblox #robloxstory / #drama #minidrama / #animation) first, broad format tag last.

