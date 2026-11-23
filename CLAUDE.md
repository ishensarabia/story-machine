# story-machine: notes for Claude

## What this is
Makes original vertical shorts from story files: narrated stories, "how it works" explainers and
small skits, all in blocky primitive-shape 3D (Roblox-like look, built in Blender; custom models allowed only if they are the user's own or properly licensed).
Inspired by viral Roblox-style narrated story shorts (2–3 min, slow camera pushes over still posed
scenes, calm narrator, one-word captions, ambient + SFX). Never copy a specific creator's stories,
characters or style; always write original material.

Sister project: `../clip-machine` (clips existing footage; has captions, TikTok safety filter,
queue + YouTube upload). Finished videos should eventually be handed to it, not duplicated here.

## How it works (see README.md for the full schema)
- Claude (in-session) writes `stories/<name>/story.json`: characters + shots (line, set, props, cast, camera, sfx).
- `python run.py stills <name>`: one preview JPG per shot (~1s each). ALWAYS check stills before a full render
  (tile them with ffmpeg into one sheet and look at it).
- `python run.py make <name> [--final]`: voice → Blender render → assemble → `output/<name>_<quality>.mp4`.
- Code: `sm/blender/kit.py` (all primitives, characters, props, sets, camera, render settings, runs inside Blender),
  `sm/blender/build_scene.py` (Blender entry), `sm/render.py`, `sm/voice.py`, `sm/assemble.py`, `run.py`.

## Gotchas found so far
- edge-tts `boundary="WordBoundary"` currently returns NO audio. Synth in default mode; word timings come from
  faster-whisper "base" on CPU (already cached), mapped onto the script's own words.
- edge-tts randomly drops requests, sometimes for a minute+ (NoAudioReceived) → voice.py backs off ~2 min
  over 7 tries; finished shots are cached, so a rerun resumes.
- Blender 5.0 at `C:\Program Files\Blender Foundation\Blender 5.0\blender.exe` (override with BLENDER_EXE).
  Eevee; compositor API changed in 5.x (bloom code tries 5.x then falls back).
- Lamp bulbs sit inside glass, so lantern parts must have `visible_shadow = False` or the lights do nothing.
- Street: road along X, facades at y=±5.4, auto lamps at y=±4.1 (x = -31 + 11k on +y side, +5.5 offset on -y side).
  Watch for auto lamp poles blocking the camera.

## User preferences (carry over from clip-machine)
- Manual runs only: no scheduled tasks, no long background jobs the user didn't ask for; keep RAM/VRAM low;
  ask before any download over ~500MB.
- The user reviews every video before upload. Never post anything automatically.
- Change video length/format limits only when real view/retention data backs it. Start with short
  (~30s) tests before making 2–3 min stories.
- Income depends on this channel growing; favor what's likely to get views (strong 2-second hook,
  curiosity loop, payoff at the end).

- Blender 5.0 keeps F-curves in action slot channelbags (`Action.fcurves` is gone): use `kit._fcurves(ob)`.
- Vertical 9:16 frames are narrow (half-width ≈ 0.34 × distance at lens 30). Wide establishing shots make
  everything tiny; frame one subject per shot, labels above/below. Keep labels out of the caption band
  (~70% down the frame).
- Explainer labels are text objects with a Locked Track to the camera (`kit.face_camera` after the camera exists).
- `kit.reset()` must clear `_GEARS`, `_BILLBOARDS` and `_FONT` (factory reset frees fonts).
- Custom models: imported per shot, measured BEFORE parenting (then hung under a `norm` empty that scales/centres
  them). glTF clip names get `.001` suffixes when a file is imported twice; `_play_clip` only matches actions from
  that import. ComfyUI: the user's workflow (`config/comfy_workflow_api.json`) is image -> 3D (TRELLIS 2 /
  Pixal3D, LoadImage node 122, SaveGLB node 272), ~11 min per model on their RTX 3080 Ti, ~40 MB / 700k faces,
  often with a ground slab and the reference photo's camera angle.
- Mesh cleanup (autorig `cleanup`): TRELLIS meshes are triangle soup (half the edges open): `weld` first. Don't
  reduce them by default (`--faces 0`): reducing a soup tears holes, reducing a welded mesh merges across UV seams
  and smears white texture gutter in. The ground-slab step only runs when a plate is detected (bottom layer much
  wider than the feet) or the floater step removed floor-level pieces; it used to cut feet off clean models.
- Auto-rig (`sm/blender/autorig.py`): Blender bone-heat fails on TRELLIS meshes, so weights are region-masked
  proximity (arm/torso split at the arms' inner edge, measured at hand height). `kit.BoneLimb` maps kit limb
  rotations onto bones, so `kit.POSES`/`animate_character` drive rigged models unchanged.
- ComfyUI runs in WSL Ubuntu: `/home/scipunk/apps/ComfyUI` (uv venv, no pip; no ComfyUI Manager), started by its
  `start.sh` (log /tmp/comfyui.log). Restart only when the queue is idle; kill with
  `pkill -f "^.venv/bin/python main.py"` (a plain pgrep pattern matches the calling shell too).
- ComfyUI-UniRig (MIA + UniRig) installed there 2026-11-21. Its mesh loader only lists files present at startup and
  comfy-env caches node definitions in `~/.ce/envs/unirig-nodes/.pixi/envs/default/.metadata_cache.pkl`, so
  `sm/comfy.py` always overwrites one slot file `input/3d/sm_rig_input.glb` and POSTs `/free` first (otherwise the
  cached old mesh is rigged). MIA misreads front/back on boxy blocky meshes and UniRig's Mixamo template rejects
  them (6 bones): use the Blender rig for blocky characters. `test_realistic_male` = the pack's example asset,
  test only, never in videos.
- WSL memory raised to 14 GB / swap 16 GB on 2026-11-21 (`~/.wslconfig`, backup `.wslconfig.bak-2026-11-21`): at 8 GB
  ComfyUI was OOM-killed mid-TRELLIS. Applying .wslconfig needs `wsl --shutdown`. User chose to keep ComfyUI in WSL.
- Concept art: FLUX.1 schnell Q6_K GGUF (ComfyUI-GGUF node) + t5xxl fp8 + clip_l + `vae/flux_ae.safetensors` (from the
  Comfy-Org mirror; the BFL repo needs a login). `comfy.concept_art()` / `run.py model-gen --describe`. ~20-30 s per
  image. schnell ignores negatives ("not in pockets"): phrase poses positively (T-pose). Hands in pockets / arms fused
  to a coat tear when posed.
- Mesh faceting on round surfaces is present in the user's original workflow too and survived smoothing, normal
  removal and no-shadow renders: unresolved, parked. Workflow variants in config/ (sharp, sharp_fast, smooth) gave only
  small gains for 3-20 extra minutes; the original workflow stays the default.
- Rigged models bend real knees/elbows per pose (`kit.RIG_BENDS`, `RIG_POSE_ARMS`; sit seats hip joints at 0.58 m for
  the kit chair). `autorig.cut_limb_bridges` deletes faces fusing hands/arms to hips/legs (else spikes when arms lift).
  Rigged wave = upper arm out + forearm swinging (`BoneLimb.wave`); keys use `make_compatible` (no long-way swings).
- Kit arm y sign: armR hangs at +X and +y swings a hanging arm toward -X, so outward = -y for armR, +y for armL
  (flips once x raises the arm past horizontal). wave/arms_out had it backwards until 2026-11-22.
- `sm/validate.py` mirrors kit/assemble option lists by hand: update it when adding props, sets, poses or sfx.
- Story models (`sm/story_models.py`, 2026-11-22): story.json `"models"` = hero objects generated per story (FLUX ->
  TRELLIS, ~12 min each, max 4), filed in the library with {story, local, temp}; build_scene aliases them to their
  local names; `stills`/`make` generate missing ones; approval on the review page (or `run.py dispose`) deletes them.
  Props are cleaned with `autorig --mode clean --prop` (weld only: floater/slab/straighten steps would eat wheels/fins).
  TRELLIS can take 30+ min when the GPU is shared (don't run Blender during generation): `comfy.wait_result` keeps
  waiting while ComfyUI still has the job (timeout 3600 s, up to 4x), and a rerun of `run.py models` picks up a job
  ComfyUI is still running (concept image staged in `_incoming`) instead of starting over.
- Clipping check: stills runs report props/cast that cut into each other (BVH overlap of surfaces pulled 3 cm inward,
  so resting contact doesn't count) -> `[sm] clipping ...` + `build/stills/clipping.json`. Self-clipping inside one
  rigged character isn't checked.
- Length: the writer no longer gets a fixed target by default ("Auto"): one shot per real step, no padding.
- Shape boxes: `pos` is the bottom centre; spheres: `pos` is the centre. Models take `rot` (about their centre).
- render.py treats a Traceback in the Blender log as failure (a crashing -P script still exits 0).
- Disk cleanup (`sm/cleanup.py`): Discard on the review page / `run.py discard <story> --yes` deletes the story folder,
  output videos and its generated models; approval trims frames + assembly scratch (keeps voice/stills/video);
  `run.py cleanup -` trims approved stories and sweeps orphaned story models, model-preview build dirs and
  `_incoming` files older than 3 h; it runs automatically after stills/make (make also trims frames, so a
  standalone `assemble` later needs a re-render). Only the user's own library models are kept.
- Set pieces in `sm/blender/terrain.py` (river, field, water tank; registered into kit.PROPS by build_scene),
  built so no two visible faces share a plane. Flicker check (`find_flicker`, stills): samples surface points,
  flags another object's face within 4 mm in the same plane (same facing, or opposite with one see-through).
  Old causes fixed: cutaway walls overlapped at every edge + flush inner skins/stripes; layers laid exactly on
  water; nested blended boxes (glass_mat now culls back faces, no transparency overlap).
- Look (kit.LOOK_DEFAULTS, overridable per story with `"look": {...}`): AgX High Contrast, sky fill 0.45, sun x1.5,
  saturation 1.18. The old AgX Punchy + full-strength sky fill read as a grey haze.

## Status (2026-11-21)
- `last-lamp` (narrated story, 32s) and `water-tower` (explainer, 29s) previews in `output/`. Both unposted.
- Explainer kit in kit.py: gear (auto-meshing via `driven_by`), pipe (+ flow), arrow, label, cutaway, shape, house,
  light; story `groups` for shared sets.
- Review page `app.py` (streamlit): idea → `sm/writer.py` (`claude -p`, no API key) → validate → stills → render →
  approve/needs changes (`stories/<name>/status.json`). Tested: writer produced a valid lock-and-key explainer.
- Custom models: `model` prop + model characters, library page (upload / ComfyUI generate / edit / preview).
  `test_robot` in the library is a test asset (delete freely).
- ComfyUI workflow connected and tested; `comfy_test_guy` = generated + auto-rigged test character (poses + walk OK).
- Next options: final render + post one test; hand-off to clip-machine queue; more sets (forest, school, elevator,
  shop, house interior); more character animation; optional Roblox Studio MCP backend.
