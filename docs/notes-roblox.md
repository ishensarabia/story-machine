# Roblox engine: notes for Claude (moved word for word from CLAUDE.md, 2026-12-17)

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

