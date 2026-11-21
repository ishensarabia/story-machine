# story-machine

Turns a story file into a finished vertical short (1080x1920, 30fps): narrated, blocky
primitive-shape 3D scenes, slow camera moves, ambient sound + SFX, one-word captions.
Sister app to `../clip-machine` (which cuts existing footage); finished MP4s can be handed to it
for queueing/posting.

## Pipeline
| Stage | Command | What it does |
|---|---|---|
| Stills | `python run.py stills <story>` | one preview image per shot, ~1s each: check layout/camera first |
| Voice | `python run.py voice <story>` | edge-tts narration per shot (free, no key) + whisper word timings → `build/timeline.json` |
| Render | `python run.py render <story> [--final]` | headless Blender 5.0 (Eevee) renders every shot; preview = 540x960 |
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

## Next
- Streamlit page: idea → script/shot list review → preview → approve
- Explainer kit (gears, pipes, arrows, labels) for the "how it works" format
- Handoff into clip-machine's queue/upload
- Optional Roblox Studio MCP backend
