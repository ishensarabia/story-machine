# story.json for the Roblox engine (`"engine": "roblox"`)

Roblox stories are filmed in Roblox Studio with real R15 avatars (catalog hair and clothes, our own face decals,
Roblox's own avatar animations, Roblox lighting). There are no kit props, Blender sets or generated models. The place is built from story.json by
`run.py build <story>`: prefab **sets** (below) plus an **avatar** per character. Each shot then says who is in it,
their face, pose, where they stand or walk, effects (floating, growing, glowing, sparkles), and how the camera moves.
Narration, voice, captions, ambient and sfx work exactly as in the Blender format (see README).

## Top level

| key | meaning |
|---|---|
| `engine` | `"roblox"` (required) |
| `title`, `format`, `seed`, `voice`, `rate`, `ambient`, `idea` | as in README (`format`: `narrated_story` or `skit`) |
| `tight` | `true` = each shot ends right after its last word (no pause). Use it for shorts. `tail` (default 0.15) = seconds kept after that word. |
| `lighting` | `day` (bright sunny, default look for upbeat stories), `golden` (late afternoon), `indoor` (soft room light), `moonlight` (blue night where faces still read: use it for any night, underwater or cave scene without lamps), `night` (nearly black away from lamps; only for places with lit lamps). A shot can switch it with its own `lighting`; it carries over, but only if the story itself sets no `lighting` (put the default on each set instead). |
| `music` | leave out (every story gets its own score; see README "Sound") or `"none"` |
| `sets` | `{name: {"kit": kind}}`: the places, built automatically (kits below). As many as the story needs. A shot's `location` is a set name. |
| `characters` | `{key: {"note": "...", "studio": "SM_Name", "avatar": {...}}}`: `note` = who they are and their look; `studio` = the Workspace model name, `SM_` + a capitalised name; `avatar` = how to build them (below). As many as the story needs. |
| `scene` | (old, hand-built places) `{location: "description"}` for a set someone builds by hand in Studio. Use `sets` instead whenever a kit fits. |
| `shots` | list, ids `s01`, `s02`, ... |

### Set kits

Every kit faces the camera along -Z: a character at a spot faces the default camera unless noted. Spots are named
places to stand, sit or walk to, written `SM_Set/<set name>/<Spot>` (e.g. `SM_Set/yard/Porch`).

| kit | what it is | spots |
|---|---|---|
| `yard` | sunny front yard: pastel house with a porch, lawn, path, picket fence with a gate, sidewalk, street with a parked red car, mailbox, trees, neighbours' houses | Porch, PorchLeft, PorchRight, Yard, YardLeft, YardRight, Gate, Sidewalk, SidewalkLeft, SidewalkRight, Street, CarDoor, Mailbox, TreeShade |
| `park` | sunny park: lawn, sand paths, two benches, trees, flowers, a pond, a swing set | Center, PathNear, PathFar, Lawn, LawnRight, Pond, Bench1SeatL, Bench1SeatR, Bench2Seat, Swing1Seat, Swing2Seat |
| `bedroom` | pink bedroom open towards the camera: back window, bed, desk with laptop and chair, rug, bookshelf | Center, BedSeat, BedSide, DeskSeat, Window, Door |
| `classroom` | green board, teacher's desk with an apple, 6 desks in two rows facing the board, big windows | Teacher, Front, Aisle, Door, Desk1Seat ... Desk6Seat (students face the board, away from the default camera) |
| `school` | outside a brick school: two floors of windows, entrance steps and doors under a canopy, clock gable, name sign, flagpole, bench, and a yellow school bus parked on the right | Steps, Center, Left, Right, Walk, Sidewalk, Wall (brick and windows behind), Flagpole, BusDoor, BusRear, BenchSeatL, BenchSeatR |

Spots ending in `Seat` are for the `sit` pose: the character's hips rest on the seat, back to the backrest, at any size. One character per seat (the park bench has two, Bench1SeatL and Bench1SeatR). Sets are 400 studs apart (first set at x = 0, second at x = 400).

### Toolbox sets (preferred when you can search Studio)

**Every new story needs its own cast and its own setting**: don't reuse an earlier story's avatars or set. Besides
the kits, a set can be built from free Creator Store models:

```json
"beach": {"kit": "toolbox",
  "ground": [{"size": [300, 1, 120], "at": [0, -0.5, 0], "color": [236, 210, 160], "material": "Sand"}],
  "models": [{"id": 15252775706, "at": [8, 0, 10], "yaw": 180, "height": 9}],
  "spots": {"Shore": [0, 0, 0, 0]}, "seats": {}}
```

`at` = the model's bottom centre (set coordinates), `height` scales it (a character is ~5 studs), `spots` are
`[x, y, z, yaw]` (feet). Scripts in inserted models are always deleted. Find ids with the Studio asset search (free,
Creator Store) and look at the models in Studio before using them. Avatars take any catalog asset id.
**Never invent an id**: without Studio access, describe the model with `find` (below).

#### Sets found by description

A model may say what it is instead of which one: `run.py build` searches the Creator Store, takes the first free model
that loads, and writes its id into story.json.

```json
"harbor": {"kit": "toolbox",
  "ground": [{"size": [300, 1, 60], "at": [0, -0.5, 10], "color": [196, 188, 176], "material": "Cobblestone"},
             {"size": [300, 1, 200], "at": [0, -1.5, -120], "color": [52, 130, 170], "material": "Glass"}],
  "models": [{"find": "medieval house", "fit": [18, 20, 14], "at": [-14, 0, 22], "yaw": 0},
             {"find": "medieval house", "fit": [18, 20, 14], "at": [14, 0, 22], "yaw": 0},
             {"find": "wooden rowboat", "fit": [5, 3, 9], "at": [9, -1, -26], "yaw": 20}],
  "spots": {"Square": [0, 0, 0, 0], "Left": [-5, 0, 2, 0], "Right": [5, 0, 2, 0], "Edge": [0, 0, -14, 180]}}
```

- Lighting and effects follow each place and beat. Presets (set `"lighting"`, applied when the story moves into the set,
  or a shot's own): `day`, `golden`, `overcast` (flat grey: calm or sad), `dawn`, `dusk`, `eerie` (sick green: dread),
  `indoor`, `lamplit` (warm cosy evening), `moonlight`, `night`. On top, `"effects": [...]` (per set or per shot; an
  empty list clears them): `sunrays`, `mist`, `glow` (bloom: magic, hope, heat), `cold`, `warm`, `desaturate` (grief),
  `vivid`, `contrast` (tension), `dim`, `bright`, `soft` (dreamy). Change at least the lighting or the effects whenever
  the place or the feeling changes; a shot's own value stays until another shot or set changes it.
- `find`: 2-3 plain words for ONE common object ("pine tree", "market stall", "stone tower", "bookshelf"). Not a scene, a
  brand, a person or anything rare. The same words give the same model, so repeat them for a row of houses.
- `fit`: `[width, height, depth]` in studs; the model is scaled to fit inside this box (a character is 5 tall, a door 7,
  a house 18-24, a tree 12-18, a table 3). `at` = the middle of its base.
- Towns are built from our own pieces at the right scale (store "houses" come as flat office blocks with tiny windows, so
  don't search for them). Per set, optional:
  - `buildings`: `[{"at": [x, z], "size": [width, 0, depth], "floors": 2, "yaw": 0, "wall": [r,g,b], "roof": [r,g,b],
    "door": [r,g,b], "door_x": 0}]`. A house with a door (7.5 high), windows, awning, gabled roof and chimney; its front faces
    -Z at yaw 0 (the camera side), `at` = the middle of its footprint. Give each house its own colours. Width 14-18,
    depth 10-12, 1-3 floors; leave 6 studs between houses. A character stands at z = front - 4 to be "at the door".
  - `roads`: `[{"at": [x, z], "len": 160, "width": 14, "dir": "x"}]`: asphalt, curbs, sidewalks, dashed line. A road runs
    along x in front of the houses (z about -10) so cars sit on it; `dir: "z"` runs it towards the camera.
  - `props`: `[{"kind": "tree" | "lamp" | "fence" | "hedge" | "bench", "at": [x, z], "yaw": 0, "len": 8, "s": 1}]`
    (lamps glow when `lights` turns on, trees `s` scales).
  Cars, buses and other vehicles stay `models` with `find`; fit a car to about [12, 5, 6], a bus [7, 8, 20].
- Cameras look from -Z towards +Z (a character at yaw 0 faces -Z). So: buildings at z 15 to 30 as the backdrop, side
  props at x beyond 7 on either side, characters around z = 0, and nothing but ground between z = -3 and -16.
- Fill the backdrop edge to edge (x from -30 to 30): a gap shows empty sky. Two rows of trees or houses beat one.
- Build big simple things from `ground` slabs, which can be any box: a back wall and side walls for a room
  (a room's walls: 1 thick, 14 high, behind z = 8), steps, a pier, a tower block, water (material `Glass`, a little
  lower than the land), a lake floor. Slabs must not share a surface at the same height where they overlap.
- `material`: a Roblox material name: `Grass`, `Sand`, `Cobblestone`, `Brick`, `WoodPlanks`, `Wood`, `Slate`, `Concrete`,
  `Snow`, `Ice`, `Glass`, `Fabric`, `Metal`, `Marble`, `SmoothPlastic`, `Neon` (glows).

### Avatars

`"avatar": {"hair": ..., "shirt": ..., "pants": ..., "top": ..., "jacket": ..., "bottom": ..., "shoes": ..., "skin": ..., "scale": 1, "start": "SM_Set/yard/Porch"}`:
Roblox-made catalog items by name (or raw catalog ids). `start` = the spot where the character stands when no shot has
moved them yet. `scale` 0.75-0.85 makes a kid. Avatars are R15 and breathe (idle animation) in every shot;
`"rig": "R6"` builds an old-style R6 avatar instead (stiff joint poses, no animations).

- hair: `long_brown`, `long_headband`, `short_brown`, `orange_messy`, `black_brooding`, `cool_guy`, `purple_stylish`,
  `man_bun`, `down_to_earth`, `bald`
- shirt: `striped_sweater`, `plaid_blue`, `teal`, `pizza`, `denim_jacket`, `black_hoodie`, `motorcycle`, `pattern`
- pants: `jeans`, `black_jeans`, `green_jeans`, `jean_shorts`, `black_jeans_white_shoes`
- skin: `light`, `fair`, `tan`, `brown`, `dark` (family members share one), or any `[r, g, b]` for a world where people
  come in other colours (blue, stone grey, ember red)

3D (layered) clothing wraps around the body like real clothes and looks far better than the flat classic shirt/pants:
dress every character in at least a 3D `top` or `jacket`, and a 3D `bottom` where one fits (it goes over the classic
pants, so pick classic `pants` that match underneath).

- top: `tshirt_gray`, `tshirt_black`, `tshirt_white`, `tshirt_striped_black`, `tshirt_striped_white`, `tie_top_white`, `tie_top_blue`, `sweater_black`, `sweater_beige`, `sweater_gray`, `sweater_pink`
- jacket: `leather_black`, `leather_brown`, `leather_collar_brown`, `leather_collar_white`, `denim_light`, `denim_white`, `hooded_gray`, `zip_hoodie_black`, `zip_hoodie_teal`, `zip_hoodie_orange`
- bottom: `cargo_brown`, `leather_pants_white`, `moto_pants_brown`, `bermuda_black`, `bermuda_light_blue`, `bermuda_salmon`, `bermuda_mint`, `jean_shorts_light`, `basketball_blue`, `basketball_red`, `skirt_ruffle_white`, `skirt_ruffle_red`, `skirt_chiffon_pink`, `skirt_chiffon_black`
- shoes: `canvas_white`, `canvas_gray`, `high_tops_white`, `high_tops_black`

## Shot

| key | meaning |
|---|---|
| `id`, `line`, `sfx` | as in README (`line` = narration; keep it short: 2-3 seconds, 5-12 words). Roblox also has `roar`, `boom` (big reveal or impact), `riser` (before a reveal), `gasp`, `sparkle`, `sad`: put at least one on nearly every shot, timed with `at` (seconds into the shot) to what happens on screen |
| `speaker` | a character key when that character says the line (their `voice`), else the narrator |
| `location` | a key of `sets` (or `scene`) |
| `note` | what the viewer should see in this shot |
| `lighting` | switch the lighting preset from this shot on |
| `mood` | switch the music from this shot on: `wonder`, `warm`, `playful`, `mystery`, `tense`, `dread`, `sad`, `triumph`, `action`, `none` (silence). Carries over. |
| `bed` | ambience under this shot (a set can carry a default `"bed"`): `wind`, `water`, `birds`, `room`, `night`, `underwater`, `crowd`, `fire`, `cave`, `rain` |
| `cast` | `[{"who": key, "face": ..., "pose": ..., ...}]` for the characters that matter in the shot |
| `camera` | how the camera moves (below) |
| `cuts` | more framings of the same line: `[{"at": 0.5, "camera": {...}}]` switches camera 50% into the shot. Each framing runs its own move. Characters, faces and effects carry on. |
| `flash` | a burst of screen colour that fades out, for a reveal or a hit: `true` (at the start), a time (`0.4` = 40% into the shot) or `{"at": 0.4, "seconds": 0.35, "color": [255, 255, 255]}`. Not magenta or green. This shot only. |
| `shake` | the camera jolts and settles, for an impact or a roar: `true`, a time, or `{"at": 0.4, "seconds": 0.6, "strength": 1}` (strength 0.1-3). This shot only. |

Cast fields (all optional except `who`; everything carries over to later shots until changed):

| key | meaning |
|---|---|
| `face` | `neutral`, `happy`, `laugh`, `worried`, `sad`, `scared`, `shocked`, `angry`, `smirk` (sly, for a villain), or `default` (the avatar's own smile). Set it whenever the mood changes: faces are the main acting tool. |
| `pose` | Roblox's own animations: `stand` (idle breathing), `sit` (on a Seat spot), `wave`, `point`, `cheer` (jumping, arms up), `laugh`, `dance`; posed: `arms_out`, `scared` (hands up to the face), `lie` (on their back), `lie_front` (face down), `kneel`. With `float` a lying character drifts; `{"h": 0, "during": [0, 1]}` after a high `float` sinks them. Walking plays the walk animation by itself. |
| `at` | put the character at a spot (`"SM_Set/park/Bench1SeatL"`) or `[x, y, z, yaw]` when the shot starts; they face the spot's way |
| `walk` | walk during the shot: a spot / `[x, y, z]`, or `{"to": ..., "during": [0.1, 0.9], "face": deg}` (`during` = share of the shot; legs and arms swing; `face` = turn this way on arrival) |
| `turn` | degrees from the way the character was built facing (positive = their left) |
| `float` | studs above the ground (`3`), or `{"h": 3, "during": [0.2, 1]}` to rise during the shot; floating characters bob gently and their legs hang. `0` lands them. Rising off a seat needs 4-5 so the feet clear it. |
| `scale` | size (`1.6` giant, `0.5` tiny), or `{"s": 0.5, "during": [0.3, 0.8]}` to grow/shrink during the shot |
| `tint` | glow colour `[r, g, b]` (0-255) over the character, `false` to remove; or `{"color": [...], "amount": 0.6, "during": [...]}` |
| `fx` | a burst: `"sparkle"` (golden magic) or `"poof"` (white smoke), or `{"kind": "sparkle", "at": 0.3}` |
| `hidden` | `true` = invisible until a later shot lists them without it |
| `icon` | a reaction bubble popping up over their head: `exclaim`, `question`, `heart`, `broken_heart`, `anger`, `sweat`, `idea`, `sleep`, or `{"kind": "exclaim", "at": 0.4}`. This shot only. Leave headroom: not on a close-up closer than `dist` 5. |

Use `flash` and `shake` for the one or two biggest moments (a reveal, an impact), with a `boom` or `roar` at the same
time; `at` here is a share of the shot, while sfx `at` is in seconds.

**Make the story's rule visible.** If happiness makes people float, show them floating; if lying makes you shrink,
shrink them with `scale` + `poof`. The effect on screen is the hook.

## VFX (shot `vfx`)
A list of effects, each `{"kind": ..., "during": [a, b], "color": [r, g, b], "seed": n, ...}`. `during` is in shares of the
shot (default all of it; `b` may pass 1 to keep going to the cut). A point (`at`, `from`, `to`) is `[x, y, z]`, a character
key, a Workspace path, or `{"who": "dragon", "part": "Head", "offset": [right, up, forward]}` (a part / bone name of the
model, or `"feet"`), so effects follow whoever moves. Effects belong to their shot only; repeat them where they go on.

| kind | fields | use |
|---|---|---|
| `memory` | from, to, count, size, arc | glowing orbs with trails that fly from one point to another |
| `breath` | from, to, width, count, color, color2, color3 | a monster's breath: faceted cone of flame or ice |
| `lightning` | from, to, count, size | jagged arcs |
| `shockwave` | at, radius, rings | rings racing over the ground (impact) |
| `debris` | at, radius, height, count, size | rocks and dust thrown up |
| `crystals` | at (to), radius, height, count | crystals growing out of the ground; they stay |
| `cracks` | at, radius, count | glowing cracks in the ground; they stay |
| `aura` | at, size, count, stay | a glow with rising shards round someone |
| `motes` | at, radius, height, count, size, speed, fall, shape `"flake"`, dull | air: embers, snow, ash, leaves, fireflies |
| `fire` | at, size, count, stay | low-poly flames, also on a moving body part |
| `light` | at, size, range, brightness, flicker, stay | a glowing core that lights what is round it |

A big hit = `flash` + `shake` + `shockwave` + `debris` + `boom` at the same moment. Keep quiet shots free of effects.

## Moving pieces of the set (shot `scenery`)
Ground slabs and props with a `"name"` can be hidden or moved by a shot:
`"scenery": {"SM_Set/lane/Hill": {"hidden": true}}` or `{"shift": [x, y, z], "during": [a, b]}`. Carries over to later shots.

## Storybook town pieces (toolbox sets)
- Buildings with `"timber": true`: half-timbered house (`size`, `floors`, `yaw`, `wall`, `roof`, `trim`, `door`, `shutter`,
  `stone`, `door_x`, `chimney`, `sign_color`).
- Prop kinds: `wall` (len, h, gate), `tower` (h, w, roof, banner), `fountain`, `hill` (w, h), `mountain` (w, h, snow), `pine`,
  `deadtree`, `rocks` (count, s, seed), `stall` (color), `barrel`, `breadshelf` (w), `oven`, `roll` (y), `bundle` (y, a baby in
  a blanket).

## Lights

Light objects the builder made switchable (in hand-built places): `"lights": {"SM_Set/PorchLight": true}` at the
start of the shot, `"light_cues": [{"at": 0.4, "lights": {...}}]` during it. Light states carry over.

## Creatures and props (asset-forge models)

Only models listed as available may be used. Nothing is uploaded; they are rebuilt during the playtest.

- **Creature** (rigged): a character with `"model": "asset-forge:<name>"` and a `"start"` spot instead of `avatar`
  (optional `turn` degrees, `scale`). In `cast` it takes `at`, `walk`, `turn`, `hidden`, `scale`, and `pose` = one of
  its clips (`idle`, `walk`, `run`, `attack`, `hit`, `roar`). No `face`. `walk` with `"pose": "run"` runs.
  `attack`, `hit` and `roar` play once, then it idles.
- **Prop** (still object): top level `"props": {"chest": {"model": "asset-forge:<name>", "at": "SM_Set/yard/Yard",
  "turn": 0, "scale": 1}}`. A shot can show or hide it: `"props": {"chest": {"hidden": true}}` (carries over).
  The camera can target it by its key.

Creatures are big (often 3-4x a character): use `dist` 25-45 (less when scaled down, in proportion) and keep other
characters well clear of them. Use a `park` set listed FIRST and stand creatures on its open ground with coordinates
`[x, 0.5, z, 0]`: x -25..25, z -20..-50 (facing the camera; trees and benches are at z > -10). A character sharing a
shot with a creature goes there too, e.g. `"at": [0, 0.5, -45, 0]`, with the creature a few studs beside or behind.
Aim `torso` at a creature (`"aim": "torso"`).

## Camera

Aim at a target and place the camera around it:

| key | meaning |
|---|---|
| `target` | a character key (aims at the head and follows them as they walk or float), or a part path like `"SM_Set/park/Bench1SeatL"` |
| `move` | `push_in`, `pull_out`, `pan_left`, `pan_right`, `tilt_up`, `tilt_down`, `orbit`, `rise`, `drop`, `static` |
| `angle` | degrees around the target's facing at the start of the shot: 0 = in front, 30 = front three-quarter, 90 = side, 180 = behind |
| `dist` | studs from the target (a character is ~5 studs tall): close-up 4-5, medium 6-8, wide 10-16 |
| `height` | studs above the aim point (default 0.4); higher looks down, negative looks up (good for someone floating) |
| `aim` | `head` (default) or `torso` |
| `fov` | vertical field of view, default 50 |
| `fov_end` | zoom the lens to this fov during the shot (reveal something far away) |
| `amount` | strength of the move (default 0.22) |

Or place it explicitly: `{"from": [x, y, z], "look": [x, y, z], "move": ...}` (set coordinates: spot positions are
listed by `run.py build`; the second set is offset by x + 400).

Framing for 9:16: one subject per shot reads best; close-ups for emotion, medium shots for action, two people only
when side by side (a bench). A character standing near the camera's line blocks the shot: put them in another spot or
hide them. Keep the subject in the upper two thirds (captions sit at ~70% height).
