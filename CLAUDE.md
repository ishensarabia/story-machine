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
  output videos and its generated models (the 🗑️ button sits in the story header and also kills a running story job +
  cancels that story's ComfyUI jobs, matched by LoadImage `concept_<story>_*`, and its `_incoming` leftovers); approval trims frames + assembly scratch (keeps voice/stills/video);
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

## Next: Roblox Studio backend (decided 2026-11-23)
Goal: narrated story shorts with REAL Roblox avatars (catalog hair/clothes, face decals, Roblox lighting); Blender
can't match that look. Same app, second engine: story.json gets `"engine": "roblox" | "blender"`; writer, voice,
assemble (captions/SFX), review page and clip-machine hand-off are shared; Blender stays for explainers.
- Studio is driven by Roblox's built-in StudioMCP.exe via `C:\Users\ishen\AppData\Local\Roblox\mcp.bat` (registered
  for Claude Code with `claude mcp add Roblox_Studio --scope local -- cmd.exe /c <that bat>`; tools load at session start).
- Build per shot with Luau: avatars from HumanoidDescription (Players:CreateHumanoidModelFromDescription), R6 poses
  via Motor6D, set + lighting, scripted camera push. Moon Animator (user owns it) = the user's manual polish pass;
  Claude can't drive it reliably.
- Capture: Studio has no offline renderer -> screen-record each shot from the Studio window at 9:16 (ffmpeg gdigrab);
  Studio must stay open/visible while recording.
- Original stories/characters/sets only (no copying a creator's maps or characters); check Roblox's video terms.
- First step: 30 s spike: small room, two avatars, poses, camera push, capture, our assembly. Then build the backend.
- Spike DONE 2026-11-23 (`stories/roblox-test`, `output/roblox-test_preview.mp4`, 20 s, 1080x1920). Findings:
  - `Players:CreateHumanoidModelFromDescription(desc, R6)` works in Edit. Delete its `Animate` script, anchor only
    the HumanoidRootPart, place by the ROOT (`want * root.CFrame:Inverse() * GetPivot()`): its pivot sits 1.5 studs low.
  - Poses: R6 Motor6D `C0 * CFrame.Angles(0,0,rad)` (hips +/-90 = sit, Right Shoulder +100 = point). Keep rest C0 in an
    attribute; per-shot poses are set on the client during the playtest.
  - Catalog: `AvatarEditorService:SearchCatalog` (CLIENT, playtest only) finds hair/shirt/pants ids; it rate-limits
    (HTTP 429) after ~6 quick searches. http_get only reaches the docs. Prefer items made by Roblox. Modern (R15-sized)
    hair covers the eyes on the small R6 head: use classic hair for R6 (Roblox "Long Brown Hair" 12819292 fits).
    No Roblox-made faces found: plan our own face decals for expressions (the default face always smiles).
  - Playtest: set `Players.CharacterAutoLoads=false` and `workspace.StreamingEnabled=false` (else the client gets an
    empty set), hide CoreGui, and re-assert `CameraType=Scriptable` every frame (the camera module resets it).
  - Capture = MCP `video_capture` (Client): ~1056x592 @ ~30 fps (variable), 8.5 Mbit/s. Camera rolled -90 deg gives a
    full 592x1056 portrait (`transpose=1` back); Roblox FieldOfView is then the portrait's HORIZONTAL fov. Upscaled
    to 1080x1920 it's soft: a bigger Studio viewport (maximize, hide panels) should raise it - untested.
  - `sm/roblox.py`: client flashes magenta before / green after each move; `frames_from_capture` keeps the frames
    between (probe with `-fps_mode passthrough` or indices drift by the VFR) -> build/<q>/<shot>/f_%04d.jpg; then the
    normal `run.py assemble`. Recordings land in `%LOCALAPPDATA%\Roblox\tmp-capture-storage\mcp\` (delete after).
  - Neon parts bloom into an icon-like glow at night; dim their colour. A cool PointLight outside a window lights faces.
  - User reviewed the spike video 2026-11-23: "this looks best". NEXT = expressions: our own original face decals
    (worried, scared, shocked, sad, neutral, ...) swapped per shot on the R6 head's `face` Decal; then classic R6 hair,
    the maximized-viewport sharpness test, and the full `engine: roblox` backend (story.json -> Luau -> capture).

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
