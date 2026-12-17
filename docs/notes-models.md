# Generated models, rigs, ComfyUI: notes for Claude (moved word for word from CLAUDE.md, 2026-12-17)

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
- Story models (`sm/story_models.py`, 2026-11-22): story.json `"models"` = hero objects generated per story (FLUX ->
  TRELLIS, ~12 min each, max 4), filed in the library with {story, local, temp}; build_scene aliases them to their
  local names; `stills`/`make` generate missing ones; approval on the review page (or `run.py dispose`) deletes them.
  Props are cleaned with `autorig --mode clean --prop` (weld only: floater/slab/straighten steps would eat wheels/fins).
  TRELLIS can take 30+ min when the GPU is shared (don't run Blender during generation): `comfy.wait_result` keeps
  waiting while ComfyUI still has the job (timeout 3600 s, up to 4x), and a rerun of `run.py models` picks up a job
  ComfyUI is still running (concept image staged in `_incoming`) instead of starting over.
- 3D inspector (Model library -> "Inspect in 3D", 2026-11-23): three.js page `sm/viewer/index.html` (three 0.170 from
  jsDelivr, needs internet) served by `sm/model_server.py`, a read-only thread server on port 8512 (falls back to a free
  port) started once per app process. Browsers can't read .blend/.fbx, so `run.py model-view <name>` exports
  `<model>/view.<stem>.glb` (Draco, skeleton kept, ~20 s, ~16 MB); stale when the source is newer, removed by unrig/delete.
  Original .glb files are served as they are. three.js strips `:` from bone names (`mixamorig:LeftArm` -> `mixamorigLeftArm`).
  Test poses (`POSES` in the viewer: story poses + stress poses, some animated) aim limbs at world directions (bone ->
  first child, else local +Y), so one table drives both the Blender rig and Mixamo; feet are kept on the floor.
- UniRig "Mixamo names" mode can scramble names (2026-11-23, scipunk: hips = LeftHandThumb1, legs = LeftHandPinky3...)
  and build two parallel chains for one arm with the skin split between them. `autorig.name_by_shape` (finish step,
  only when the Mixamo limb names are missing) finds hips/spine/neck/head/arms/legs by shape, folds a duplicate arm
  chain's weights into the chosen one, and renames to real Mixamo names; a rig made before can be fixed from its kept
  `rigged.fbx` with `autorig.py --mode finish` (no ComfyUI rerun). Junk bones hanging off a foot are left alone.
  UniRig returns the model still facing away (feet +Y; the finish step turns it) and DECIMATED (~50k faces from
  ~700k: texture detail like scipunk's screen face is lost); MIA keeps the full mesh and faces the camera.
  A/B on the same mesh (scipunk vs scipunk_mia, which reuses scipunk's source glb): MIA is the default for humanoids.

