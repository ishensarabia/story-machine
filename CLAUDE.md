# story-machine: notes for Claude

## What this is
Makes original vertical shorts from story files: narrated stories, "how it works" explainers and
small skits, all in blocky primitive-shape 3D (Roblox-like look, built in Blender; custom models allowed only if they are the user's own or properly licensed).
Inspired by viral Roblox-style narrated story shorts (2–3 min, slow camera pushes over still posed
scenes, calm narrator, one-word captions, ambient + SFX). Never copy a specific creator's stories,
characters or style; always write original material.

Sister project: `../clip-machine` (clips existing footage; has captions, TikTok safety filter,
queue + YouTube upload). Finished videos should eventually be handed to it, not duplicated here.

## Read before working on (kept out of this file so every session is cheaper)
- Explainer videos: `docs/explainer-recipe.md` (workflow that keeps quality and avoids paying twice) + `docs/real-story-schema.md`.
- Roblox stories, Studio, capture, VFX: `docs/notes-roblox.md` (also holds the OPEN story the user wants fixed:
  in-this-town-every-lie-makes-your-shadow).
- Drama engine, Flow, talking clips, picture models: `docs/notes-drama.md`.
- Custom / generated models, rigging, ComfyUI, WSL, 3D inspector: `docs/notes-models.md`.
Add new lessons to the matching file, not here, unless they apply to every engine.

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
- `sm/validate.py` mirrors kit/assemble option lists by hand: update it when adding props, sets, poses or sfx.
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

## ReEarth bee explainer + prop helpers (2026-12-16)
- The explainers are for the user's environment page ReEarth. Story: `stories/what-if-every-bee-vanished` (25 shots, ~71 s, toon).
- 17 new library props and `assets/explainer_props/parts.py` (ell, lathe, tube, leaf, flower, smooth): write new props on top of it.
- Names containing "water" get the toon water material and no outline (the watermelon rendered blue, so the prop is `melon`).
- Run `voice` first and time moves to the word starts in `build/timeline.json`. Stills hide motion faults: after the final, tile
  the first 2.4 s and one frame per second (empty first frames, puffs that grow into smog, falling props sinking in the ground).
- `gas` as a small poof: size 0.16, life 0.45. The `cloud` prop looks like grey rocks in toon.
- User (2026-12-17) disliked the sfx, above all "the whistle": the random kit "retro" had swapped whooshes for whistles and 8-bit
  crushed everything. Now real/toon stories use kit `natural`, "retro" is never picked at random, the music riser has no gliding
  tone, and types with recordings in `assets/sfx/<type>/` use only those (CC0 packs from OpenGameArt + Wikimedia Commons,
  `assets/sfx/CREDITS.md`; both download fine with curl). Print `_sfx_plan` to see what a video really plays.
- Study badges: shot `"source"` -> `sm/sources.py` (card below the captions, also on stills; page pictures in
  `stories/<name>/sources/`). Open-access PDFs + pypdfium2 give the first page; sites that refuse downloads get the plain icon.
