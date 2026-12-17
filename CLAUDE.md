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
- Three engines (story `"engine"`, registry `sm/engines.py`, overview `docs/engines.md`): blender (default), roblox,
  drama. Each fills build/stills/<id>.jpg and build/<q>/<id>/f_%04d.jpg; voice/assemble/app/cleanup are shared.
  When changing shared code, re-check that Blender/Roblox writer prompts and validate results stay byte-identical
  (dump them before/after: `writer.build_prompt(...)` for every engine/format, `validate.check` for every story).

## Gotchas found so far
- edge-tts `boundary="WordBoundary"` currently returns NO audio. Synth in default mode; word timings come from
  faster-whisper "base" on CPU (already cached), mapped onto the script's own words.
- edge-tts randomly drops requests, sometimes for a minute+ (NoAudioReceived) → voice.py backs off ~2 min
  over 7 tries; finished shots are cached, so a rerun resumes.
- Blender 5.2.5 LTS is the default (`...\Blender Foundation\Blender 5.2\blender.exe`, switched 2026-12-06 after stills/make/autorig/rigged-pose
  tests matched 5.0 to <1/255 mean diff); 5.0 stays installed as fallback; override with BLENDER_EXE. Only warning: `Material.use_nodes`
  is removed in Blender 6.0 (build_scene.py:121, autorig.py:275).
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
- Built story models (2026-12-11, `stories/what-your-dinner-does-to-the-planet`): a story model may declare
  `{"build": "builds/cow.py", "height": 1.7}` instead of `describe`: a Blender script in the story folder written against
  asset-forge's `build_kit` (imported read-only through the AF_KIT env var; NOTHING is written to asset-forge's library),
  run by `story_models.build_model` -> `sm/blender/build_glb.py` -> .glb -> filed as {story, local, temp} like generated
  models, so approval / discard deletes it. ~15 s each, no ComfyUI/GPU. Use `k.flat` colours only (node textures like
  k.wood/k.stone don't survive glTF). Shared helpers for a story's scripts live in `builds/parts.py` (ell, cone).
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
    hair can cover an eye on the small R6 head; the user is fine with both classic and modern hair (2026-11-23), so
    pick hair for the character, not the era (Roblox "Long Brown Hair" 12819292 is a classic option that fits).
    No Roblox-made faces found: plan our own face decals for expressions (the default face always smiles).
  - Playtest: set `Players.CharacterAutoLoads=false` and `workspace.StreamingEnabled=false` (else the client gets an
    empty set), hide CoreGui, and re-assert `CameraType=Scriptable` every frame (the camera module resets it).
  - Capture (sharpness test 2026-11-23): MCP `video_capture` records the device simulator's DISPLAYED viewport; the
    spike's 1056x592 was the "HD 720" device letterboxed in a small panel (maximizing Studio doesn't help). Fix: custom
    device "SM Portrait 1080" (1920x1080, DeviceForm Phone - orientation only works on phone/tablet; persisted in
    Studio) + Portrait + ScalingMode ActualResolution, set in EDIT before the playtest (setters fail on PlayServer):
    viewport 1080x1900, recording 1616x2880 portrait @ 30 fps, 0 drops, native detail, no camera roll (FieldOfView is
    vertical again). Afterwards restore the user's view: ScalingMode FitToWindow (it persists forever), LandscapeLeft,
    device "hd_720". `frames_from_capture` now defaults to rolled=False and centre-crops to 9:16.
    The old way (camera rolled -90 deg, `rolled=True`) still works. ffmpeg `gfxcapture` (Windows Graphics Capture) can
    also grab the Studio window natively even when covered: fallback only.
  - Face decals show texel steps only in extreme face-filling close-ups at this resolution (1024 px faces would fix).
  - `sm/roblox.py`: client flashes magenta before / green after each move; `frames_from_capture` keeps the frames
    between (probe with `-fps_mode passthrough` or indices drift by the VFR) -> build/<q>/<shot>/f_%04d.jpg; then the
    normal `run.py assemble`. Recordings land in `%LOCALAPPDATA%\Roblox\tmp-capture-storage\mcp\` (delete after).
  - Neon parts bloom into an icon-like glow at night; dim their colour. A cool PointLight outside a window lights faces.
  - User reviewed the spike video 2026-11-23: "this looks best".
- Expressions DONE 2026-11-23 (tested in `stories/roblox-test/scene.rbxl`, Edit + playtest client):
  - Our own faces (neutral, worried, sad, scared, shocked) drawn by `sm/roblox_faces.py` (PIL, 512 px) ->
    `assets/roblox_faces/`. NOT uploaded: `install()` copies them into Studio's `Versions/<v>/content/textures/sm_faces/<hash>/`
    and Luau uses `rbxasset://` paths. Studio caches rbxasset files per path for the session, so each redraw gets a new
    hash folder; ReplicatedStorage.SM_Faces (source `sm/roblox_luau/faces.luau`) reads it from its `Root` attribute.
    A Studio update makes a new version folder without our files: run `python -m sm.roblox_faces` again (the hash stays
    the same unless the art changed).
  - story.json: shot `cast: [{"who", "face"}]` (same field as Blender; `validate.ROBLOX_FACES` when `engine: roblox`,
    plus "default" = the avatar's own face); characters name their Studio model with `"studio": "SM_Mira"`.
    `roblox_faces.shot_faces(story)` -> {shot: {model: face}}; the client calls `Faces.apply(model, face)` before each move.
  - Dead ends: EditableImage on a Decal (`TextureContent = Content.fromObject`) draws nothing in an unpublished place;
    a flat SurfaceGui plate in front of the head floats off the curved R6 head at 3/4 views (the head is round across the
    whole front). Decals wrap the mesh correctly. Faces sit lower than the built-in face (eyes at texture y ~226 of 512)
    so brows clear fringe hair.
- Backend DONE 2026-11-23: `run.py stills|render|make <story>` dispatch on story.json `engine` (`run._engine`).
  `sm/roblox_render.py` drives Studio from Python through `sm/studio_mcp.py` (own stdio MCP client to StudioMCP.exe via
  mcp.bat; works alongside Claude's connection, but don't call Studio tools while a render runs). Flow: find the open
  place (`story.place`, default scene.rbxl) whose workspace attribute SM_Story = story name -> push SM_Faces + SM_Shot
  (`sm/roblox_luau/shot.luau`) + faces Root -> portrait device on -> playtest -> 8 s light warm-up (lights fade in;
  without it everything is near black) -> per shot `Shot.still` + screen_capture (607x1080 stills) or record +
  `Shot.run` (magenta, eased move, green) -> frames_from_capture (exactly the timeline's frame count) -> recording
  deleted -> playtest stopped, user's device view restored (always, in finally).
  - Shot schema: `cast: [{who, face, pose}]` (pose optional: stand/sit/point/arms_out/scared/wave; unposed characters
    keep their pose from the place, e.g. a hand-made/Moon Animator pose); `camera: {move, target (character key or
    Workspace path), angle (deg around the target's facing, 0 = in front), dist, height, aim (head|torso), aim_up,
    amount, fov (vertical, default 50), fov_end (lens zoom)}` or `{from: [x,y,z], look: [x,y,z], ...}`. A push toward
    something far away goes through walls: use static + fov_end for reveals.
  - R6 poses: rest C0 * Angles(0,0,deg), right joints +deg = forward/up, left -deg (verified on Mira's sit).
  - Script edits via execute_luau sometimes don't mark the place dirty (save_place said NotNeeded after setting
    SM_Story). After a ChangeHistoryService TryBeginRecording/FinishRecording attempt (it returned nil) the next save
    went through; which step made it dirty is unverified. .rbxl chunks are compressed: grep can't confirm contents.
  - Verified on roblox-test: stills, then make -> output/roblox-test_preview.mp4 (1080x1920, 20.3 s, no marker leaks).
  - Sets are still built per story in Studio (by Claude in-session or the user).
- Writer knows roblox (2026-11-23): `writer.write_story(..., engine="roblox")` / review page "Engine" select (default
  Blender) -> `build_prompt_roblox` with `docs/roblox-story-schema.md` (+ README for shared parts) and roblox-test as
  the example; formats narrated_story/skit only. Roblox stories carry `scene` {location: build description, objects
  named as parts -> camera target "SM_Set/<Part>"} and shot `location`. validate.py routes roblox shots to
  `_check_roblox_shot` (no kit sets/props/models). Blender prompts were verified byte-identical before/after and all
  Blender stories validate exactly as with the old validator. A test run wrote a valid 9-shot story first try.
  NEXT options: a set/character builder (story.json scene/characters -> Luau in Studio), 1024 px faces.
- First full Roblox story 2026-12-03: `stories/porch-light` ("In this town, your porch light turns on when someone is
  thinking about you", 15 shots ~80 s, own place `porch-light.rbxl` via story `"place"`; opened by launching
  RobloxStudioBeta.exe with the file, so the user's other open game is never touched). Trend research: "In this
  town/world" + one impossible rule in the first line, conflict within ~5 s, dark mystery, cliffhanger ending.
  New shot fields (shot.luau + shot_plan + validate + schema doc): cast `turn` (deg from built facing) and `hidden`
  (LocalTransparencyModifier; listed without it = shown), shot `lights` {path: bool} and `light_cues`
  [{at 0..1, lights}] (Light objects + parts with a `Glow` colour attribute -> Neon/dark Glass). All carry over to later
  shots, so render all shots in order (a subset can start in the wrong state). Stills fire only cues with at <= 0.5.
  Mom's lines use her own voice (shot `speaker`). Black figures vanish at night: gave them small Neon eyes and a far
  lamp. A long-haired R6 head in profile shows no face: turn the character toward a 3/4 camera instead.
  Catalog (Roblox-made, R6-safe): hair 13745548 Cinnamon (long + headband), 376548738 Brown Charmer (short, reads male);
  shirt 398635081 Blue Plaid; pants 382537569 Black Jeans. 9244150641 (modern braided hair) did not attach to R6.

- Porch-light got few views (user, 2026-12-04). Research: the genre's hits are BRIGHT, relatable (siblings, family,
  school), the rule VISIBLE on screen, title "In This Town, [rule]", 2-3 s shots. Engine upgrades (2026-12-04):
  - `run.py build <story>` (`sm/roblox_build.py` + `sm/roblox_luau/build.luau`): story `"sets"` {name: {kit}} with kits
    yard/park/bedroom/classroom (named spots `SM_Set/<set>/<Spot>`, sets 400 studs apart) + character `"avatar"`
    (catalog names in `roblox_build.CATALOG`, skin, scale, start spot). New places are copied from
    `assets/roblox/template.rbxl` and opened in a new Studio window; a rebuild clears SM_Set + SM_* models.
  - shot.luau runtime state per character (feet, yaw, lift, scale, tint, pose), placed by the root every frame. Cast
    `at`, `walk` (walk cycle), `float` (bob), `scale` (ScaleTo), `tint` (Highlight), `fx` sparkle/poof (particles);
    `lighting` presets day/golden/indoor/night (story or shot). Faces happy/laugh, pose cheer. faces.luau has its OWN
    expression list (update it with roblox_faces). Stills call `Shot.finish()` so end states carry on.
  - Seat spots (attribute SM_Seat) mark the seat SURFACE at its back edge (backrest); the builder measures each
    avatar's sit clip (SM_SitH = root above thigh bottoms, SM_SitBack = root -> back of hips, scale 1) and the runtime
    puts hips on the seat at any scale (the old fixed '2 studs below' sank R15/small characters). Bench is 8 wide so two
    R15s don't clip. A character on a seat in another pose stands on the seat (floating up off a bench). Characters standing near the camera line block shots:
    hide them. A subset still render starts from the place's state, not the story's (floaters aren't floating).
  - R15 avatars + Roblox's own animations (2026-12-04, user: "rigs animations are wrong and the models look very bad").
    `Build.avatar` builds R15 by default (`"rig": "R6"` = old), stores `SM_RootH` (root height above the soles) and welds a
    classic head `SM_FaceHead` over the dynamic head (its UVs garble our face decals; Faces.apply prefers SM_FaceHead).
    Current R15 joints are AnimationConstraints (kinematic): pose offsets rotate `Attachment0.CFrame` (Motor6D: C0),
    re-scaled from the model's own rest frame (fixed R6 offsets left gaps on scaled characters). Clips (idle 507766388,
    walk 507777826, sit 2506281703, wave/point/cheer/laugh/dance 50777xxxx) are loaded by the client Animator in the
    playtest; floating legs = knee/hip offsets scaled by height. Joint axes: +x forward, +z right arm out, -x knee bend.
  - Test `stories/float-happy` ("In This Town, You Float When You're Happy", 15 shots ~45 s) is the writer's example.

- asset-forge props and creatures (2026-12-07): `sm/roblox_models.py` + `sm/roblox_luau/models.luau`; schema in
  docs/roblox-story-schema.md "Creatures and props"; test `stories/creature-test` (vampire, hellhound, chest).
  Rebuilt on the playtest client from asset-forge's exports (read-only, no upload, colour map only). Each
  EditableMesh must be swapped for a `FixedSize` copy or the client's memory budget runs out after a few. Creatures
  are posed by writing Motor6D.C0 from the anims JSON (no Animator). Park: area z < -12 is open ground for big ones.
  Toolbox models are not supported yet.
- Roblox look (2026-12-07, user compared with a bright viral short): playtests run at a LOW graphics level (3 of 21),
  which silently drops shadows and depth of field; the editor view shows them, recordings didn't. roblox_render sets
  `settings().Rendering.QualityLevel = Level21` on the client while recording and restores it. It also sets
  `Lighting.LightingStyle = Realistic` per render (places were Soft; small difference next to the quality level).
  shot.luau `day` was retuned (angled sun via GeographicLatitude, contrast, less saturation) + `SM_Depth` blur
  focused on the camera subject; ffmpeg vignette on stills and frames (`roblox.VIGNETTE`). Frame closely (subject
  fills the frame, face close-up per emotional beat). New synth sfx roar/boom/riser/gasp/sparkle/sad (assemble.SFX);
  ffmpeg `bandpass` width defaults to Q, not Hz (a large `w` is near silent). Still open: more VFX (flash, shake,
  icon over a character), a school-front set, richer backgrounds. At full quality some captured frames share a
  timestamp and the JPG encoder fails intermittently: `frames_from_capture` renumbers them with `setpts`.
- Effects + school kit (2026-12-07, test `stories/school-test`): shot `flash` / `shake`, cast `icon` (this shot only),
  set kit `school`. Studio's screen_capture showed a ScreenGui but no BillboardGui (video not tested), so icons are
  ScreenGuis projected onto the head each frame; Roblox caps text at 100 px (enlarge with UIScale). Stills show icons,
  not flash/shake, and now aim the camera after the pose clip settles. Prop hidden/shown verified in a real render
  (changes only at shot boundaries, not mid-shot). float-happy stills still work; the new look is darker on shaded
  sides (pink reads plum, brown leather near black).
- Capture frame rate (fixed 2026-12-07): at Level21 the game renders ~35 fps while recording and video_capture got only
  ~20 (25-45% repeated frames). Level <=14 reaches ~28 but drops the background blur; blur off at 21 doesn't help.
  Fix: `roblox_render.RECORD_RATE = 0.5` records in slow motion (`Shot.run(plan, seconds, rate)`) and
  `frames_from_capture` picks frames by timestamp. Anything new that is timed in real seconds (tweens, particles,
  clips, delays) must be scaled by `rate`. school-test: every output frame distinct (one repeat in 524). The
  recording is now 1072x1920, not the 1616x2880 noted above.
- A LOCKED Windows screen stops Studio drawing: video_capture / Shot.run time out ("no answer to tools/call"). Check
  that before restarting anything (2026-12-07). Recording needs the screen unlocked and awake.
- Pacing (2026-12-07, user's reference short: new picture every 1.2-1.4 s): story `"tight": true` (shots end after the
  last word; default pads left ~20 s of silence in a 57 s video) and shot `cuts` (more framings per line; stills adds
  `<shot>.cutN.jpg`). The roblox writer prompt asks for both. First use: `stories/shrink-unnoticed`.
- "fewer source frames than needed" on many shots (2026-12-08): five Studio windows open and the GPU at ~87 C with low
  clocks; closing the two extra test windows left 1 of 23 shots short. Close Studio windows you opened before recording.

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

## Realistic explainer look (2026-12-11, docs/real-look.md)
User wants explainers to look like a viral architecture reel: semi-realistic MID-POLY (not high poly), PBR textures,
HDRI sky, things dropping/popping in, orange highlights, one-word captions with yellow key words, no text signs.
Story `"style": "real"` -> sm/blender/real.py (materials, sky, render, land/room sets, `moves`) + real_props.py
(mid-poly props). CC0 textures/skies via `python -m sm.textures` (assets/textures, assets/hdri). It is now the
default look for new explainers (blocky stays available without "style"). First story: what-your-dinner-does-to-the-planet.
- Blender writes relative --out paths somewhere else: always pass absolute output paths when calling build_scene directly.
- Grass blades need normals forced up (normals_split_custom_set_from_vertices) or they render as dark spikes.
- ShaderNodeMix has hidden float/vector twins of "A"/"B": pick sockets by enabled + type (real._sock).
- Writer: Blender explainers default to style real (`writer.build_prompt_real`, docs/real-story-schema.md, example =
  the dinner story); `style="blocky"` / app "Look" radio keeps the old prompt. Final render = 32 samples (64 looked
  identical, +30% time); story `look.samples` / `look.rt_half` override. Measured: ~2.2 s/frame final, ~47 min for 42 s.
  Most of a frame's cost is fixed (scene update, shadows, volumes), not pixels: the 540p preview took ~70% of the final's
  time and 720p (`look.final_height: 1280`, assemble upscales finals < 1920 with lanczos) saved only ~7% (timing noise
  ±20% from GPU heat), so finals stay native 1080 and the app tells the user to skip previews for real-style stories.
- Real style default `look.speed: "fast"` (real._fast, user asked for max 4-5 min renders): 8 samples, no raytracing/GI,
  cheap shadows, volumes tile 8/32 samples, no motion blur, 720p upscaled; grass blades cast no shadow (a moving prop
  made Eevee redraw ~500k blade shadows every frame = 2x time) and get darker roots + no specular instead. ~0.24 s/frame
  everywhere (was 0.6-1.4), looks nearly the same. `"speed": "high"` = the full lighting. Log prints `[sm] timing`.
- Water/plate (user 2026-12-11: "plate reflects too much light, grass overlaps the water, water looks like a mirror"):
  without raytracing a Principled water surface reflects only the bright sky probe at grazing angles = flat sky-blue
  mirror. water_surface now = dark body colour (x0.4, noise patches, no specular) + Glossy mixed by Layer Weight
  Fresnel capped at `reflect` (0.5), two ripple bumps, a wet-mud `bank` (0.6 m) and `_clear_tufts` deletes grass
  blades over water + bank. Algae: `algae_color`, `algae_out` (bloom clears); algae specular is 0.1 (a sky sheen
  turned dark scum grey; pbr `rough` MULTIPLIES roughness, i.e. makes things shinier). Plate glaze #c6c1b7, rough 0.62, specular 0.25, no coat (white + coat blew out).
- Number overlays (2026-12-11, user asked for numbers next to the graphics): shot `stats` (cards pinned to a prop id,
  count-up, leader line) and `chart` (bar-chart card), `sm/overlays.py`, drawn as ASS events (layers 11+) in the
  captions pass, one step per 2 frames. Blender writes `anchors.json` (prop box top projected per 2nd frame; stills:
  `<shot>.anchors.json`); `render.run_blender` burns overlays onto stills (clean render kept as `<shot>.clean.jpg`).
  Pop-in on the spoken word ("on", default the first number word); counts always finish 0.4 s before the cut.
  Impact pass (user: "users wouldn't understand how much it impacts"): tone bad/good colours, % ring / trend arrow,
  `means` line after the count (or `vs` -> computed ratio), chart `delta` badge + `insight`. Text widths in
  `_width` are calibrated on rendered stills (the first guess was ~40% too wide and cards covered props).
- Reading time (user 2026-12-12: a card "cut too fast"): with `tight` the number word is often the line's last word,
  so cards got 0.45-0.9 s. voice.py now holds a shot until `overlays.min_shot_dur` (each card's start + read_time:
  1.5 s, +1.0 with a meaning line; charts 2.2 + 0.2/bar, +1.0 with delta/insight). Vegan: 38.3 -> 45.1 s.
- Writer's real-style example is now `stories/what-if-everyone-went-vegan-tomorrow` (the dinner story was published
  and discarded 2026-12-12; its story.json + builds/ scripts are in git history, commit 3808d58).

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

## Fresh cast and setting per story (2026-12-12)
- User: never reuse characters or settings between stories. Sets: `"kit": "toolbox"` (`Build.toolbox`: ground boxes +
  free Creator Store models at [x,y,z]/yaw/height + story-defined spots; scripts, sounds, spawns stripped; loaded with
  `game:GetObjects`). Find models with the MCP `search_asset`, look at them in Studio first (Edit mode is night: set
  Lighting.ClockTime = 14 to see). Avatars: any catalog id (hair as string, layered `[id, type]`: 64 TShirt, 65 Shirt,
  69 Shorts, 72 DressSkirt); search with `AvatarEditorService:SearchCatalog` on a playtest client; leave `shirt` out or
  the classic one peeks through. First use: `stories/turn-blue-when-you-lie` (beach).
- A cast `tint: false` fades out over the whole shot; `{"amount": 0, "during": [0, 0.02]}` switches it off at once.
- Shot `hold` (s) keeps a `tight` shot on screen after its line (payoffs).
- Food props (2026-12-14, real style, first used in `stories/do-you-actually-need-meat`): steak, lentils, tofu, nuts,
  greens (spinach|kale|broccoli), orange (+ cut half), glass (plant milk), pills (B12 bottle + capsules), fish.
  Glow tints the whole prop orange: skip it on things that must keep their colour (steak, pills). Pointer is
  land-sized: scale ~0.15 on a table. Food on a plate still trips the clipping check (rim slope); visually fine.
- SFX variety (2026-12-14, all engines): `assemble.SFX[type]` is a LIST of synth variants; each hit picks one (never
  the same twice in a row per type, seeded by story title+seed) with pitch 0.88-1.12 and gain 0.85-1.05 jitter.
  Recorded files in `assets/sfx/<type>/` (wav/ogg/mp3/flac; own or CC0 only) join the variants. Whoosh was near
  silent before (bandpass `w` without width_type=h is a Q). Kenney's CC0 packs need a browser download (blocked for
  Claude): the user can drop them in by hand.
- Fish prop: leap reads well (tilt ~28, pos z 0.2, slide up from below + white `gas` splash); half-submerged looked dead,
  and small `algae_size` patches read as lily pads / stepping stones.

## Toon look + explainer prop library (2026-12-14)
User wants explainers to look like a viral toon-shaded explainer reel (cel shading, ink outlines, blue-violet
shadows, painted textures, DETAILED models). Story `"style": "toon"` = real-style scene + `sm/blender/toon.py` pass
(after real.setup_render): every Principled material -> Shader-to-RGB light bands (TOON bands) mixed base/shadow,
glossy spot, Emission + the original Principled kept with a black base (so real.glow still works); inverted-hull
outlines (Solidify, flipped normals, back-face-culled dark material; `use_even_offset` OFF: it shot a giant spike
out of tiny faces and painted a whole wall black); camera-ray-only gradient sky; photo textures pulled 65% toward
their mean colour AT the image node (before pbr's HSV/tint, else grass turned brown); Standard view transform.
Test story `stories/toon-test` (5 shots of the meat video). Still open: toon room set (table/wall read dull grey-
beige), toon water, cartoon clouds.
- Explainer prop library: `assets/explainer_props/<name>/build.py` (+ meta.json height/kind/describe) written
  against asset-forge's build_kit (k.loft, k.eye, k.horn, k.stud...; read-only via AF_KIT). Story
  `"models": {"x": {"lib": "x"}}` builds it in AF_HIFI detail mode (~10 s) as a temp story model; only scripts are
  kept (KB), the .glb is disposed with the story. Approve tab: story-built models (`build` scripts) get a "Keep in
  library" checkbox (pre-ticked when the spec has `"generic": true`) -> story_models.keep() copies the script (+
  builds/parts.py). First library prop: fish. Check every new prop from 4 angles (side, 3/4 front, 3/4 back, high)
  in a throwaway toon story before using it. k.box bakes `loc` into the mesh: build at the origin, then set
  location/rotation.
- Library now: fish, cow (Holstein patches = noise-picked faces on a subdivided loft; subdivide the head WITHOUT smoothing
  or it bulges through the muzzle). k.loft/k.horn parts set via matrix_world/rotation can be lost by join: bake the
  transform into the mesh (`place()` in cow/build.py).
- Toon room (real.room with kit.LOOK toon_room): painted plank table (toon.painted_wood, no outlines on planks), flat
  wall + skirting, plank floor; toon water = flat blue + hard-edged ripple streaks (toon._water, objects named water*).
- Overlay cards restyled after the reference reel (2026-12-14): charcoal card (#1C1F23 ~92%) with a light rim, coloured
  icon tile (trend arrow or bars glyph), small grey sentence-case label, big rounded number, percentages as a slim
  progress row with "82 %"; font Arial Rounded MT Bold, widths measured with PIL from C:/Windows/Fonts/ARLRDBD.TTF.
  The reference's captions sit near the TOP (phrases, blue key word); ours are still one word, low, yellow.

## Roblox world stories (2026-12-15)
User's reference (youtube aMpqmfrHDVs, 146 s, 33M views) beat ours on STORY, not looks: ~650 words at 4.4 words/s, ~9 places, a rule
that runs a whole society, a fact planted early and answered by the last line. Craft guide: `docs/roblox-story-craft.md`
(structure only; its "Off limits" bans that video's plot). Supersedes "BRIGHT, not horror" and 3-9 word lines for
narrated_story (the old prompt is still used for roblox skits).
- `writer.write_story(engine="roblox", fmt="narrated_story")` = 3 Claude passes: `write_script` (story, then a hard edit) ->
  `build_prompt_roblox_board` (shots; words locked, checked by `script_kept`). The script is saved as `script.md`.
  Narration "+34%" (~3.4 words/s), auto length 330-430 words; the validator warns above 150 s for roblox.
- Toolbox models by words: `{"find": "oak tree", "fit": [w, h, d], "at", "yaw"}`; `roblox_build.resolve_models` searches the
  Creator Store, scores by shape + name (`_match`) and writes `id`/`name` into story.json (delete `id` to search again).
- New: poses lie / lie_front / kneel (R15; kneel not seen in a still yet), faces angry / smirk, skin as any [r, g, b], lighting
  `moonlight` (`night` is near black without lamps). First story: `stories/in-this-world-you-get-lighter-until-you`.

## Sound + followability (2026-12-15)
- `sm/music.py` (numpy only, ~9 s for 100 s): every story gets its own procedural score (key/bpm/theme/instruments seeded by
  title+seed), moods per shot (`"mood"`, carries over, crossfades), ducked under the voice via a cumulative-sum speech mask
  (np.convolve with a 15k kernel took 10+ min: never use it on whole-video arrays). Place ambience is `"bed"` on a set/shot/story
  (NOT `sound`: drama shots already use `sound` as free Veo text). `"music": "none"` restores the old `AMBIENT` drone.
  `assemble._mix_audio` builds mix.wav (graph via `-/filter_complex mix_filters.txt`); `run.py audio <story>` writes just
  `output/<story>_audio.m4a` with no frames. SFX dict now has 34 types (all checked audible through ffmpeg). I can't hear
  audio: levels/spectrogram only, the user judges by ear.
- Writer (roblox narrated_story): craft guide has "Keep it followable / gripping"; pass 3 = cold read by a fresh `claude -p`
  (clarity/grip/lost/bored/swipe_at JSON, up to 2 rewrite rounds) before the storyboard; board prompt wants establishing shots,
  target cameras and per-story mood/bed/sfx variety; validator warns on >5 characters/sets and >35% hand-placed cameras.
- A minimized Studio window records BLACK frames (roblox_render restores the story's own window); the user's other Studio
  windows must stay untouched. `stories/shrink-unnoticed` and `stories/drama-test/story.json` show as deleted in git: restore with
  `git checkout -- <path>` (drama writer's example needs drama-test).

## Open: in-this-town-every-lie-makes-your-shadow (2026-12-15, user wants this story fixed)
- 2026-12-15 session: s19, s18, s24 reframed (camera angle/dist changed; s19 now stands at the street `Front` spot: at `Door` the
  camera saw the house sill beside her head). Stills verified.
  Shadow shots done: `run.py build` makes the shadow solid black (older places had a clothed one); s43 shadow on the wall, s69 at y -0.8 scale 3.
  Full 80-shot stills review done; kitchen switched from `lamplit` (orange faces) to `indoor`. Next: final render (`run.py make`).
  Town pass (user: 'doesn't look like a town'): build.luau got `shop` buildings (flat roof, striped awning, display window, plain sign), prop kinds
  car / planter / crosswalk; square = paved plaza (Pavement), shop row at z=40 + road at z=29.5 with cars; street got crosswalk + cars. Overlaps fixed in
  s17 (teacher was standing in Junie) and s77. The final video predates these: needs a full re-render (`run.py make <story> --final`, in order).
  Street: 7 more houses (far side yaw 180), trees, 2nd car; lamps moved to the far kerb (lamps at z=-2.2 blocked s20). Still to check: s03, s58, s26+, the dark shadow-figure shots.
- Framing: some shots have another character's shoulder/arm/hat in front of the face (camera behind or beside a second
  character: s19/s58 white arm across Junie's face in `arms_out`/`point`; check `angle`, hide non-subjects, or raise `height`).
  Weak/dark shots left: s43, s63-s66, s69 (black shadow figures), kitchen is orange-heavy. Review the full stills sheet.
- Street/town still lacking: needs more depth and variety (more houses/shop fronts down the road, cross street, cars,
  hedges/fences, signage-free storefronts, distant skyline, sky), the square needs the town hall/bakery to read. Pieces are in
  `build.luau` (`building`, `road`, `prop`); add kinds there (porch, shop, garage door, mailbox, crosswalk) rather than store models.
- Studio `execute_luau` sometimes fails with "Target is not reachable" (retry works); close extra Studio windows first.
- Render: `run.py stills <story> --shots a,b` after `run.py build`, then `run.py make`. Not committed since 8801408: nothing pending.

## Sound upgrades (2026-12-16)
- `sm/sfx_synth.py` (numpy only): 25 SFX types rebuilt from layers (click + pitched/inharmonic body + noise tail) and every
  type gets a generated stereo room; rendered to `build/sfx_cache/v<VERSION>/<type>_<i>.wav` and fed to `assemble._sfx_variants`
  as Paths (same path as recorded files, so kits/pitch/jitter still apply). Types without a recipe keep their ffmpeg sound + room.
  Bump `VERSION` after changing a recipe. `python -m sm.sfx_synth audition` -> output/sfx_audition.wav + order list for the user
  to judge by ear (I can't hear; only levels/centroid are checked). `SM_SFX=legacy` = old ffmpeg sounds.
- Recorded music: `assets/music/<mood>/*.mp3|wav|ogg|flac` replaces the synth score for that mood (`music.tracks`,
  `music._recorded`: loop+crossfade, level-matched; moods with no files stay synthesized; story `music.recorded: false` = synth only).
  Credits go in `assets/music/CREDITS.md`. Recorded SFX still go in `assets/sfx/<type>/`.

## Detailed models always (2026-12-16, user: "make sure we ALWAYS make models that look good for every explainer")
- Never put plain `shape` boxes/cones/cylinders on screen as the subject (people, houses, vehicles, instruments): use or build a
  detailed library prop (`assets/explainer_props`, asset-forge build_kit, see docs/real-story-schema.md "Library props").
  Story model `"variant": n` -> env AF_VARIANT in the build script (person 0-5, house 0-3, book 0-3).
- New props: lofts + k.eye + framed windows/doors/tick marks; check 2+ angles in a throwaway story, then discard it.
- Sound kits (sm/assemble.py KITS, story `"sfx_kit"`): each video gets its own pitch/tone/stand-in sfx, picked from title+seed.
- Balance prop has `"load"` {side, radius, color, at, height, tilt}: a ball drops into a pan and the beam tips.
- Explain every named source in the narration the first time it appears (Paris Agreement, Copernicus, IPCC, journals):
  one short shot each, with a picture. First story: `stories/climate-why-now`.

## Roblox VFX, big creatures, no cast/place caps (2026-12-16)
User: "more in depth, remove the character limit, more complex models / vfx" (reference: a 173 s Short, ~720 words, new picture
every 1-2 s). First use: `stories/in-this-world-monsters-guard-you` (108 shots, 811 words, 179 s, 9 asset-forge creatures).
- The caps on characters, sets and script length are gone (validate, writer, craft guide). The real limit is YouTube's: a Short
  must stay under 180 s. Measure with `run.py voice <story>` (timeline total) BEFORE building: Ava at +53% with `"tail": 0.07`
  gave 4.5 words/s over the whole video; short sentences read much slower than long ones.
- `sm/roblox_luau/vfx.luau` (shot `vfx`), shot `scenery`, storybook town pieces: docs/roblox-story-schema.md. Effects are
  functions of shot time, so stills show them. `DIM` (0.3) scales every effect light: at full strength pale ground burns white.
- Don't set a story-level `lighting`: it overrides the carry-over, so every shot without its own falls back to it. Set it on sets/shots.
- A tint stays until `{"amount": 0, "during": [0, 0.01]}`; a plain `scale` or `float` tweens over the WHOLE shot: add `during` to snap.
- Camera moves scale with the from-look distance: `rise` toward a far hill started underground. Use push_in with a small `amount`.
- Faces at moonlight need a fill: vfx `light` near the camera (warm, range 24, brightness 3.5, size 0.05).
- Framing big creatures: the head sits far in front of the feet (basilisk ~26 studs x scale), so place it well back; target
  dist ~17 at scale 0.75, ~32 at 1.35. Two giants fighting: side view, fov 64-86.
- Stills of a `--shots` subset carry wrong state (tints, hidden pieces, positions). Judge carry-over only on a full run.
- The main still is taken at half time, so with a cut at <= 0.5 it shows the cut: put cuts at 0.53+ to see both framings.
- 108 shots: stills ~15 min, final render ~30 min. `make` trims the frames, so fixing one shot afterwards means a full re-render.
