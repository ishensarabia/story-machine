# story.json for the Roblox engine (`"engine": "roblox"`)

Roblox stories are filmed in Roblox Studio with real R6 avatars (catalog hair and clothes, our own face decals,
Roblox lighting). The set and the avatars are BUILT IN STUDIO from your descriptions before filming, so this format
has no kit props, no Blender sets and no generated models: you describe the places and people precisely, and each
shot says who is in it, their face and pose, and how the camera moves. Narration, voice, captions, ambient and sfx
work exactly as in the Blender format (see README).

## Top level

| key | meaning |
|---|---|
| `engine` | `"roblox"` (required) |
| `title`, `format`, `seed`, `voice`, `rate`, `ambient`, `idea` | as in README (`format`: `narrated_story` or `skit`) |
| `characters` | `{key: {"note": "...", "studio": "SM_Name"}}`: `note` = what to build: avatar look (hair, skin tone, shirt, pants, accessories) and who they are. `studio` = the model name in Workspace, `SM_` + a capitalised name (`"SM_Mira"`). Keep the cast small (1-4). |
| `scene` | `{location: "description"}`: every place the story happens, described for a builder: room/street layout, key furniture and objects, time of day, where the light comes from, and where each character stands or sits. One or two locations is best: every location is built by hand. |
| `shots` | list, ids `s01`, `s02`, ... |

## Shot

| key | meaning |
|---|---|
| `id`, `line`, `sfx` | as in README (`line` = narration, 6-16 words) |
| `location` | a key of `scene` |
| `note` | what the viewer should see in this shot (staging, who is where, what matters) |
| `cast` | `[{"who": key, "face": ..., "pose": ...}]` for the characters that matter in the shot |
| `camera` | how the camera moves (below) |

**face**: `neutral`, `worried`, `sad`, `scared`, `shocked`, or `default` (the avatar's own smiling face). A face stays
until a later shot changes it, so set it whenever the mood changes.

**pose** (optional): `stand`, `sit`, `point` (right arm forward), `arms_out` (both arms forward), `scared` (both arms
raised), `wave` (animated). Leave it out to keep the pose the character was built in (e.g. sitting on the couch).

**turn** (optional): degrees about the vertical axis from the way the character was built facing (90 = quarter turn
left). **hidden** (optional): `true` makes the character vanish until a later shot lists them without it (someone who
arrives or leaves). Turn, hidden and faces all carry over to later shots.

## Lights

Lights the builder made switchable (a model/folder holding Light objects and parts with a `Glow` colour attribute) can
be switched per shot: `"lights": {"SM_Set/PorchLight": true}` at the start of the shot, and
`"light_cues": [{"at": 0.4, "lights": {"SM_Set/Street/HouseA": false}}]` during it (`at` = share of the shot, 0..1;
stagger several cues for "one by one"). Light states carry over to later shots.

## Camera

Aim at a target and place the camera around it:

| key | meaning |
|---|---|
| `target` | a character key (aims at the head), or a Studio part path like `"SM_Set/LitWindow"` for an object named in the scene |
| `move` | `push_in`, `pull_out`, `pan_left`, `pan_right`, `tilt_up`, `tilt_down`, `orbit`, `rise`, `drop`, `static` |
| `angle` | degrees around the target's facing: 0 = straight in front, 30 = front three-quarter, 90 = side, 180 = behind |
| `dist` | studs from the target (a character is ~5 studs tall): close-up 3-4.5, medium 6-8, wide 10-16 |
| `height` | studs above the aim point (default 0.4); higher looks down on the subject |
| `aim` | `head` (default) or `torso` |
| `fov` | vertical field of view, default 50; 30-40 = tighter lens |
| `fov_end` | zoom the lens to this fov during the shot: the way to reveal something FAR away (a push would fly through walls) |
| `amount` | strength of the move (default 0.22) |

Or place it explicitly: `{"from": [x, y, z], "look": [x, y, z], "move": ...}` (only when you know the coordinates).

Framing for 9:16: one subject per shot reads best; close-ups for emotion (faces are the main acting tool), medium
shots for action, a wide shot at most once to establish the place. Keep the subject in the upper two thirds (captions
sit at ~70% height).
