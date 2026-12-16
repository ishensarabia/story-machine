# story-machine

Turns a story file into a finished vertical short (1080x1920, 30fps): narrated, blocky
primitive-shape 3D scenes, slow camera moves, ambient sound + SFX, one-word captions.
Sister app to `../clip-machine` (which cuts existing footage); finished MP4s can be handed to it
for queueing/posting.

Engines (story `"engine"`, see docs/engines.md): `blender` (default, this README's schema), `roblox`
(docs/roblox-story-schema.md), `drama` (photoreal AI stills, docs/drama-story-schema.md).

## Pipeline
| Stage | Command | What it does |
|---|---|---|
| Stills | `python run.py stills <story>` | one preview image per shot, ~1s each: check layout/camera first |
| Voice | `python run.py voice <story>` | edge-tts narration per shot (free, no key) + whisper word timings → `build/timeline.json` |
| Render | `python run.py render <story> [--final]` | headless Blender 5.2 (Eevee) renders every shot; preview = 540x960 |
| Assemble | `python run.py assemble <story> [--final]` | joins shots, mixes narration + ambient + SFX (synthesized, no downloads), burns captions → `output/` |
| All | `python run.py make <story> [--final]` | voice + render + assemble |

Add `--shots s02,s05` to stills/render to redo only some shots.

## Writing a story
`stories/<name>/story.json`: `characters` (looks) and `shots`. Each shot has:
- `line`: the narration (its length sets the shot length)
- `set`: `street` (night/day, `hero_house` gives targets `hero_door` and `hero_window`), `room`, `void` (explainer backdrop)
- `props`: `lamp`, `door`, `ladder`, `tree`, `table`, `chair`, `bed`, `window`, each with `pos` [x,y], optional `id`
- `cast`: `who`, `pos`, `turn` (0 = facing the camera side), `pose` (stand/wave/point/scared/arms_out/walk/sit/think),
  `face` (neutral/smile/sad/scared/angry), optional `anim` walk (+`to`) / wave
- `camera`: `target` (an id or [x,y,z]), `distance`, `angle`, `height`, `lens`,
  `move` (push_in/pull_out/pan_left/pan_right/tilt_up/tilt_down/orbit/rise/drop/static), `amount`
- `sfx`: `knock`, `ding`, `sting`, `thud`, `whoosh` with `at` (seconds into the shot or `"end-1.2"`), `count`, `gap`

Street layout: road runs along X, house fronts at y = ±5.4, sidewalk lamps at y = ±4.1.

Story-level options: `title`, `format` (narrated_story / explainer / skit), `seed`, `voice`, `rate` (e.g. `"+4%"`),
`ambient` (`night`, `room`, `bright` = soft pad for explainers, `none`), `groups` (see below).
More sfx: `pop` (label pops in), `tick`.

## Sound: music, places, effects (sm/music.py; `python run.py audio <story>` renders just the sound)
- **Music** is written for every story (nothing to download): its own key, tempo, theme and instruments, seeded by the
  title + seed, ducking under the voice. Shot `"mood"` switches it from that shot on (it crossfades) and carries over:
  `wonder` (bright, curious), `warm` (kind, safe), `playful` (bouncy), `mystery` (slow, unsure), `tense` (pulse, riser),
  `dread` (low drone, sparse bells), `sad` (soft piano), `triumph` (big, major, drums), `action` (driving), `none`
  (silence: use it for the last line). Change mood at the turning points (every 6-15 shots), not every shot. Story
  `"music": "none"` turns it off (then `ambient` is the old drone).
- **Place sound**: `"bed"` on a set (or a shot, or the story) lays a quiet ambience under it: `wind`, `water`, `birds`,
  `room`, `night` (crickets), `underwater`, `crowd`, `fire`, `cave`, `rain`.
- **More sfx**, choose them for what is seen: `creak`, `wind`, `splash`, `bubbles`, `zap`, `heartbeat`, `bell`,
  `chime_up` (good news), `chime_down` (bad news), `drum`, `swell` (before a reveal), `click`, `rumble`, `crash`,
  `magic`, `fall`, `footsteps`, `alarm`, `whistle`, `cheer`, besides `riser`, `boom`, `roar`, `gasp`, `sparkle`, `sad`.
  Each type has several variants, so repeats don't sound the same. Don't reuse one favourite sound everywhere.

### Explainer kit ("how it works" format)
Use `set: {"type": "void", "floor": "#86c06c", "sky": {"top": "#5aa7ff", "horizon": "#e8f5ff"}}` (add `"night": true`
plus a dark sky for night). Explainer props take `pos` `[x, y]` or `[x, y, z]`; any prop can `appear` at N seconds
(pops in; stills always show everything).
- `gear`: `pos`, `radius`, `teeth`, `spin` (turns/s), `axis` y (faces camera) | z (flat) | x, `color`.
  Meshing: a second gear with `driven_by: "<gear id>"`, `teeth`, `dir` (degrees around the driver, 0 = right, 90 = up)
  gets its size, position, phase and counter-spin worked out. List the driver first.
- `pipe`: `points` `[[x,y,z], ...]`, `radius`, `color`; `flow: true` sends glowing blobs along it (pipe turns to glass;
  `speed` m/s, `spacing`, `flow_color`, `blob`); `visible: false` for a bare stream (water from a tap); `flanges: false`.
- `arrow`: `from`, `to` (`[x,y,z]`), `width`, `color`, `anim` pulse (default) | grow (at `appear`) | none.
- `label`: `text` (`\n` = new line), `pos`, `size` (letter height, m), `color`, `bg` (plate colour or null),
  `pointer: true` (tail under the plate). Always turns to face the camera.
- `cutaway`: hollow box, `size` `[w,d,h]`, `pos` = floor centre, `open` (walls to leave off; default `["front"]`),
  `color`, `inner`, `cut` (stripe colour around open sides), `wall` thickness.
- `shape`: `kind` box (`size`) | cyl | cone (`radius`, `height`, `segs`: 4 = pyramid) | sphere (`radius`), `pos` = bottom
  centre, `color`, `glow`, `alpha` (see-through), `metal`, `rot`.
- `house` (one blocky house, front at `pos` facing -Y, `width`, `height`), `light` (`pos`, `power`, `color`).

`groups`: reusable prop lists. `"groups": {"world": [...]}` at story level, then a shot's props can start with
`{"use": "world"}` and add extras. Keeps a shared set consistent across shots.

Framing a 9:16 frame at lens 30: visible half-width ≈ 0.34 × distance, half-height ≈ 0.6 × distance (at the target).
Vertical frames are narrow: keep each shot about one thing and put labels above/below it, not beside it.
`sm/validate.py` checks a story against all of this without starting Blender (the review page runs it).

### Custom models
Library in `assets/models/` (`catalog.json` + one folder per model; `.glb` best, also `.gltf .fbx .obj .ply .stl`).
Each model is scaled to its catalog `height`, centred and stood on the ground; `turn_fix` rotates it so its
front faces -Y (the camera side).
- As a prop: `{"type": "model", "model": "<name>", "pos": [x, y], "turn": 0, "height": 2.0, "anim": "<clip>",
  "tint": "#ffb000"}` (height and anim optional).
- As a character: `"characters": {"bot": {"model": "<name>", "clips": {"walk": "Run", "wave": "Hello"}}}`, then cast
  it like any character. Its pose/anim picks a clip through `clips`; `anim: walk` + `to` slides it (with a bob if it
  has no walk clip).
- Add models on the review page (🧱 Models: upload, or generate with ComfyUI) or `python run.py model-add <name>
  --file x.glb --height 1.8`. Every model gets a preview render next to a 2.1 m character for scale.
- ComfyUI: export your 3D workflow with Workflow ▸ Export (API) and load it on the Models page. The prompt and
  reference image go into the nodes it detects (changeable there); the mesh the workflow saves is downloaded and
  added. Config: `config/comfy.json` (see `sm/comfy.py`). Only your local ComfyUI is contacted.
- Auto-rig (humanoids without their own animations, e.g. ComfyUI/TRELLIS characters): `python run.py model-rig <name>`,
  the 🦴 button on the Models page, or `--rig` / the checkbox when generating or uploading. Blender
  (`sm/blender/autorig.py`) welds the triangle soup, removes floating blobs and a ground slab (only when there is one), straightens it (shoulders onto X), keeps full detail, finds
  hips/shoulders/hands/legs from the silhouette, builds a skeleton named like the blocky characters' limbs and
  skins it, saving `<name>/rigged.blend` (the original stays as `source_file`). Then every pose, `anim: walk` and
  `anim: wave` drive it like a blocky character. Needs an upright full-body model, arms hanging or out (T/A-pose).
  Limits: elbows/knees stay straight, the face is part of the texture (no expressions), big arm raises stretch the
  shoulder on fused meshes.
- AI riggers through ComfyUI (needs the ComfyUI-UniRig node pack in your ComfyUI): `--rigger mia` (humanoids,
  Mixamo skeleton, ~10 s), `unirig` (UniRig with Mixamo names, ~30 s) or `unirig_any` (UniRig's own skeleton for
  any shape: animals, creatures; no story poses). Blender cleans the mesh first, ComfyUI rigs it, Blender imports
  the FBX, fills unweighted vertices, maps the Mixamo arms/legs to the story limbs and straightens bent elbows.
  The FBX is kept as `<name>/rigged.fbx` (Mixamo-compatible, usable in game engines). MIA/UniRig read the shape
  only, so they suit realistic and stylised humanoids; boxy blocky characters rig better with `blender`.
- Use your own or properly licensed models only (no ripped game/Roblox assets).

### Story models (generated per story, deleted after approval)
A story can ask for its own hero objects/characters; they're generated with the local ComfyUI workflow (FLUX
concept art -> image-to-3D, ~12 min each, max ~4) the first time `stills`/`make` runs (or `python run.py models
<story>`), and deleted when the video is approved (or `python run.py dispose <story>`).
```json
"models": {
  "tractor": {"describe": "a small red farm tractor with big black back wheels", "height": 2.2},
  "fish":    {"describe": "a round orange cartoon fish", "height": 0.6},
  "farmer":  {"describe": "a cheerful farmer in blue overalls and a straw hat", "kind": "character"}
}
```
- `describe`: what it looks like (one object, colours, shape; no scene). `height` in metres. `kind`: `prop`
  (default) or `character` (auto-rigged, `rig`: `mia` default or `blender` for boxy blocky people).
- Or build one by script (fast, no ComfyUI): `"cow": {"build": "builds/cow.py", "height": 1.7}`, a Blender script in
  the story folder using asset-forge's `build_kit` (read-only; example: `stories/what-your-dinner-does-to-the-planet/builds` in git commit 3808d58).
  Filed and cleaned up exactly like generated models.
- Use them by their local name exactly like library models: `{"type": "model", "model": "fish", "pos": [x, y, z],
  "turn": 90, "tint": "#9aa0a6", "rot": [180, 0, 0]}` (tint greys it out, rot spins it about its centre: a
  dead fish belly-up). Characters: `"characters": {"farmer": {"model":
  "farmer"}}`.
- Models face the camera (-Y) by default; `turn` rotates them. Their width is unknown before generation: allow
  about their height in every direction.

### Set pieces (use these instead of boxes/cones for land and water)
- `{"type": "river", "points": [[x, y], ...], "width": 1.4, "bank": 0.35}`: smooth channel, glossy rippling water
  (4 cm up) between sandy banks (8 cm). `flow: true` (+ `flow_color`, `spacing`, `blob`, `speed`) carries glowing
  blobs on it (runoff, pollution). Don't also add a second river in the same place.
- `{"type": "field", "pos": [x, y], "size": [w, d], "crop": "sprout|corn|none", "rows": 5, "ridges": true}`:
  ploughed soil with furrow ridges and rows of blocky crops. Soil top z 0.32 (ridged) / 0.22 (`ridges: false`):
  stand a tractor or person on a `ridges: false, crop: none` patch.
- `{"type": "water", "pos": [x, y], "size": [w, d, h], "level": 0.85, "murk": 0, "surface": {"color": "#58c23a",
  "appear": 1.6}}`: cross-section of a sea/lake/tank (open front, sand bed, one clean water volume). `murk` 0-1
  turns it cloudy green-brown (pollution, dead zone); `surface` floats a layer on top (algae, oil, ice). Water top
  z = level*h, bed top z = wall + 0.12: keep things inside 3 cm clear of walls, bed and top.
- The void set's floor has soft colour patches (`"ground": "flat"` for a plain one).

### Flicker
Faces of different objects lying in the same plane z-fight (flicker) in the video. Every stills run reports them
(`[sm] flicker s05: ...`, `build/stills/flicker.json`): never lay one shape exactly on another's face (a mat on
water, a strip on the floor); lift it 1-2 cm or use the set pieces above, which are built to avoid it.

### Look
Optional story `"look"`: `{"transform": "AgX", "look": "AgX - High Contrast", "exposure": 0, "sky": 0.45,
"sun": 1.5, "saturation": 1.18, "contrast": 0}` (these are the defaults; sky = ambient fill strength, sun = multiplier).

### Clipping
Every stills run checks whether props/cast members cut into each other (surfaces that only touch are fine) and
lists them (`[sm] clipping s05: ...`, `build/stills/clipping.json`, warnings on the review page). Fix positions
until the list is empty.

## Review page
`streamlit run app.py` (or `start_app.bat`): type an idea → Claude writes `story.json` (via the logged-in `claude`
CLI, no API key) → check script + shot list, edit → render stills → render preview/final → approve or send back.
Approval is recorded in `stories/<name>/status.json`; nothing is uploaded.

## Next
- Handoff into clip-machine's queue/upload
- Optional Roblox Studio MCP backend
