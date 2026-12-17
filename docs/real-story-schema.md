# Real-style explainer schema (story "style": "real")

Explainers render in the realistic mid-poly look: textured ground and walls, a real sky with clouds, soft shadows,
smooth rounded props, objects that drop / pop / slide in, an orange glow on the thing being talked about, one-word
captions with key words in yellow. NO text signs or labels in the scene: the narration and captions carry the words,
the picture shows things happening.

Units are metres, Z is up. Props face -Y (toward a camera in front). `pos` is [x, y] on the ground or [x, y, z]
for the bottom of the prop (e.g. on a table top). `turn` rotates around Z in degrees, `scale` multiplies the size.

## Story fields
"style": "real" (required), "format": "explainer", "tight": true, "rate": "+8%" to "+12%", "voice",
"ambient": "bright" (outdoor/indoor day) or "tension", "seed", "characters": {}, "shots".

## Shot fields
- "line": narration, 4-12 words. Shots are short (1.5-3 s): one picture per beat, a new picture every ~2 s.
- "set": one of
  - {"type": "land", "sky": "day"|"clear"|"golden"|"overcast", "ground": texture (default "grass"; also
    "forest_floor", "mud", "sand", "soil", "gravel", "asphalt"), "tufts": [x, y, radius] of real grass around the
    subject (default [0, 0, 10]; false for top-down views or non-grass ground), "treeline": true|false,
    "hills": true|false, "trees": [[x, y, height], ...]}. Outdoor ground at z = 0.
  - {"type": "room", "wall": hex, "top": hex (toon only, optional: a different colour per food shot)}: a wooden table in a bright room. TABLE TOP IS AT z = 0.78; the table is 2.4 m (x) by
    1.4 m (y), centred on the origin; camera target "table" = its middle. Small things (food, plates) go here.
- "props": list (below). Give an "id" to anything the camera aims at.
- "camera": {"target": prop id or [x, y, z], "distance", "angle" (deg around the target, 0 = in front at -Y,
  positive = to the right), "height" (camera z), "look_up" (raise/lower the aim point), "lens" (30-35),
  "move": push_in|pull_out|pan_left|pan_right|tilt_up|tilt_down|orbit|rise|drop|static, "amount",
  "fstop" (background blur, default 4; 0 = off), "handheld" (default 0.025; 0 = off), "sun" (deg left of the camera
  the sunlight comes from, default 40)}.
  FRAMING: vertical 9:16 is narrow: the visible half-width is about 0.34 x distance (lens 30). Frame ONE subject so
  it fills the frame: a cow (2.3 m long) at distance 3-5, a burger on a table at 0.5-0.6, a table spread at 1.4-2.
  Use low angles (camera height below the subject's top) for heroes, high angles for overviews. Keep the subject in
  the upper two thirds: captions sit at ~70% of the frame height.
- "source": {"journal", "year", "title", "page"}: the study behind this shot's claim, shown as a small card under the
  captions. "page" (optional) = picture of the paper's REAL first page in the story folder; leave it out if you don't have
  it. Give every shot with a study figure its source, and only cite a paper you have read the claim in.
- Sounds: recorded nature/room sounds are available (buzz, birds, book, paper, dishes, spray, pop, thud, ding, splash).
  Match what is seen, at most 1-3 per shot with "volume" 0.4-0.8, many shots with none; "dur": s cuts a long one short.
  Never whistle / fall / sad / magic / riser in an explainer (gliding tones; the user dislikes them).
- "sfx": [{"type", "at": seconds or "end-1.0"}] from the shared list (README), plus "burp". Put a pop / thud /
  whoosh on every entrance.
- "keywords": words of the line drawn yellow in the captions (numbers are always yellow). 1-2 per shot.

## Props (mid-poly, real style)
Sizes are at scale 1.
- "cow": Holstein, 2.3 m long, head top ~1.55 m. Mouth at about (0, -1.5, 1.15) before turn. "color", "spots".
- "deer": wild deer, 1.6 m long, ~1.5 m to the antler tips; "antlers": false for a doe, "color".
- "chicken": white hen 0.55 m tall.
- Animals that exist as props (cow, deer, chicken) are used as props, never as generated "models".
- "plate": 0.27 m across, food sits at its pos z + 0.012. "burger": 0.14 m across, 0.1 m tall,
  "patty": "beef"|"bean". "beans": bowl 0.16 m. "peas": bowl 0.13 m.
  "steak": 0.19 m long, "cooked": true|false (raw). "lentils": bowl 0.15 m. "tofu": block + cubes on a slate 0.18 m.
  "nuts": bowl 0.15 m, "kind": walnut|almond|mixed. "greens": ~0.16 m, "kind": spinach|kale|broccoli.
  "orange": whole + a cut half (0.15 m wide; "cut": false = whole only). "glass": glass of plant milk 0.14 m tall,
  "drink": colour. "pills": supplement bottle 0.1 m tall + spilled capsules ("color", "count", "bottle": false).
  "fish": 0.4 m long, side-on along X, head at -X, centre 0.15 m above pos; "tilt" deg nose-up for a leap.
- "car" (3.6 m long), "plane" (9 m), "ship" (12 m): use "scale" to make toy-sized versions on a table or scale pan.
- "tree": mid-poly broadleaf, "height" (default 6), "seed" (shape).
- "balance": balance scale, pans 3 m apart (x = -1.5 and +1.5), pan tops at z = 1.31, "tilt" deg (+ = left down).
- "plots": n x n farm plots seen from above, "n", "size" (each, m), "share" (0-1 of them are pasture), "glow": s
  (the pasture plots glow orange from then). Use "tufts": false in that shot.
- "water_surface": flat lake/sea/river, "size": [w, d], "color", "algae": 0-1, "algae_at": s (bloom spreads in), "algae_out": s (bloom clears), "algae_color", "algae_size" (patch size x, default 1 = 0.4-1.4 m; 0.15 = small flecks),
  "spread" (m around its pos), "reflect" (0-1 sky reflection, default 0.5), "bank" (mud edge in m, default 0.6;
  grass tufts over the water and bank are removed automatically).
- "co2": tower of dark cubes, one per unit: "count", "cols" (cubes per side of a layer), "size" (cube m),
  "build": seconds over which the cubes pop in, "at".
- "gas": volumetric smoke puffs (burps, exhaust, steam): pos = where it comes out, "dir" [x, y, z] drift in m/s,
  "bursts": [s, ...] + "per" (puffs each) or "rate" (puffs/s), "size" (final m), "life" (s), "color", "density",
  "glow_at": s + "glow" (turns glowing orange: heat).
- "cloud": soft solid cloud blob (cartoon smoke, mud), "size", "color", "alpha".
- "pointer": bobbing red arrow pointing down at its pos (the tip).
- "shape": {"kind": box|cyl|cone|sphere, "size"/"radius"/"height", "tex": texture name (grass, soil, plaster,
  brick, concrete, planks, floor_wood, table_wood, metal, rust, corrugated, roof_tiles, tiles, rock, sand, mud,
  gravel, asphalt, bark, fabric) or "color"}: build anything else (walls, slabs, crates, pipes) from textured shapes.
- Also usable: arrow, gear, pipe, cutaway from the README kit. Do NOT use "label" (no text in the scene).

## Moves (any prop): "moves": [{"do": verb, "at": s, "dur": s, ...}]
drop (falls from "height" m above, squashes and puffs dust on landing; "dust": false for food), pop (scales in
with overshoot), slide (in from "from": [dx, dy, dz]), grow (rises out of the ground), fall (tips over toward
"dir" deg: 90 = away from a camera in front), sink (into the ground), out (shrinks away), bob, spin ("speed"),
flap (beats the wings of the "bee" model), fly ("path": [[s, dx, dy, dz], ...] offsets from pos, with a hover;
"still": s picks the moment stills show), glow (orange highlight from "at"), puff (dust at its base). Entrances keep the prop hidden until "at".
Something should enter or change in EVERY shot, timed to the word that names it (~2.6 words per second).

## Numbers on screen (overlays drawn over the video, not in the scene)
- Shot "stats": [{"value": 60 | [9, 16], "unit": "kg" | "%" | "years", "prefix": "~" | "−" (optional),
  "label": "per kg of beef" (short), "at": prop id (or [x, y, z]), "on": "sixty" (the spoken word that makes it
  pop in; default the line's first number word), "highlight": true (yellow number), "count": false (no count-up),
  "anchor": "top" | "center"}]. A dark card with the number counting up, a leader line and an orange dot on the
  prop; it follows the prop as the camera moves. Without "at" it sits in the top third. 1-3 per shot.
- Shot "chart": {"title": "Farmland needed", "items": [{"label": "Today", "value": 100, "unit": "%"},
  {"label": "Vegan world", "value": 25, "unit": "%", "highlight": true}], "on": word, "place": "top" | "middle"}:
  a bar-chart card, bars grow one after another (highlight = orange bar). For comparisons of 2-4 values.
  Use stats or a chart in a shot, not both.
- Impact (so viewers get what the number MEANS): stat "tone": "bad" (red) | "good" (green) colours the number,
  dot and accent; percentages without a prefix get a ring that fills, "trend": "up" | "down" draws an arrow;
  "means": "but only 18% of our calories" (max ~28 chars, a correct, well-known equivalent or contrast) appears
  after the count; or "vs": another card's "at" id prints a computed ratio ("60× less than beef").
  Chart "tone", "delta": true (badge with the change from the first bar to the highlighted one, e.g. −75%),
  "insight": "Frees an area ≈ US + China + EU + Australia" (one line, max ~48 chars).
- Each card stays on screen at least ~2.5 s (charts ~3.5 s): the shot holds after the line if needed, so a number
  may be the last word of a line.
- Cards stay above the caption band. Only numbers the narrator says, with the same values.

## Writing
- Hook in shot 1 (under 8 words), a chain of concrete visual steps, an escalation, and a short payoff line.
- Show, don't label: numbers become things (a tower of 60 cubes vs 6 vs 1, plots that glow, a scale that balances).
- Facts must be correct; never invent numbers.

## Library props (detailed models, kept between stories)
Better-looking models built with asset-forge's build kit live in `assets/explainer_props/<name>/build.py`
(current: fish, cow, car, plane, solar_panel, suitcase, satellite, person, house, office, factory, thermometer,
domino, book, ice, bee, flower (variant 0-5: daisy, poppy, sunflower, cosmos, cornflower, wilted), flowerpot, apple, cherries, melon,
pumpkin, almonds, coffee, chocolate, corn, wheat, crate (variant 0-4: empty, apples, blueberries, cherries, cucumbers), stall, bird,
spray, nest; sizes and facing in each meta.json). Declare them once per story and place them with the "model" prop:
"models": {"fish": {"lib": "fish"}} and {"type": "model", "model": "fish", "pos": [x, y, z], "height": m,
"rot": [x, y, z] deg, "turn": deg, "moves": [...]}. They build in ~10 s at the first stills run. Prefer a library
prop over the simple built-in prop of the same thing (fish).
ALWAYS use a detailed model for anything the viewer looks at (people, houses, vehicles, instruments, objects); the
"shape" prop is only for abstract bits (a marker bar, a slab). If the library lacks it, build it in
assets/explainer_props/<name>/build.py (windows with frames, doors, eyes and hair, tick marks...) and check it from two
angles first. Colour variants: story model {"lib": "person", "variant": 3} (person 0-5, house 0-3, book 0-3); declare one
model per variant you place. Notes: house ~2.5 m, person 1.75 m, factory chimney top = z 3.3 at y +0.25 (put smoke
there), thermometer 1 deg C = 1.5 m with a groove for a red shape cylinder r 0.08 at z 0.3 (the mercury).

## Toon look ("style": "toon")
Same schema as "real"; the scene is re-shaded as a cel-shaded cartoon (flat light bands, blue-violet shadows,
ink outlines, painted gradient sky). Optional "look": {"toon": {...}} overrides sm/blender/toon.py TOON values.

## Miniature diorama, titles, figurines (toon; first used in `stories/the-invisible-influence`)
- Set {"type": "studio", "backdrop": hex, "backdrop_top": hex, "base": hex, "rim": hex, "radius": m, "thick": m}: a round base
  (top at z = 0) in front of a plain backdrop. Good for abstract / psychology topics and for one palette through a whole video.
  Use camera "fstop": 0. Keep the subject near the middle of the disc; a wide pull_out moves the disc under fixed titles.
- Shot "title": {"lines": ["Habits.", {"text": "Social norms.", "color": hex, "size": 88, "y": px, "outline": hex, "wait": beats}],
  "after": true (once the line is spoken) | "on": word | "sec": s, "key": [words in lime], "size", "y": px of the first line,
  "read": s on screen, "stay": true (no fade)}: big animated typography, word by word. The shot holds until it has been read.
- Story "key_color": hex = colour of the caption key words instead of yellow. A stat takes "color": hex.
- Moves: "walk" (figurine hops along "path": [[t, dx, dy], ...] offsets from pos; "step" s, "hop" m, "rock" deg), "turn" ("deg"),
  "rotor" (spins a model's own "rotor" object: turbine), "out" with "still": true (already gone on the still: for swapping
  one model for another at a word). Use pop, not grow, for things present from frame 1 (grow leaves flat specks).
- Props: "links" {"pairs": [[[x,y,z],[x,y,z]], ...], "arc", "radius", "at", "gap", "dur", "color"} glowing threads that draw themselves;
  "ripples" {"radius", "count", "at", "gap", "dur", "width", "color"} rings spreading on the floor.
- person poses: variant tens digit 1 = walking, 2 = looking up, 3 = reaching; 40/50/60 = ivory figurine standing / walking / looking
  up, 41/51/61 = lime. Library: earth, shelf (0 packaged, 1 fresh, 2 eye-level row), clothes_rack, burger_counter, doorway, truck, bus,
  turbine, trash, brownstone, basket, meal (0 plant, 1 meat). Give "height" = the height in meta.json (meal 1: 0.097).
- Keep the spin of "earth" under ~0.03 turns/s or the shot ends on the empty Pacific.
