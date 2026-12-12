# Realistic explainer look ("real" style), started 2026-12-11

User asked (2026-12-11): explainers should look like a viral architecture explainer reel they sent (69 s, 1080x1920):
semi-realistic MID-POLY scenes (not high poly), real textures, and redo `what-your-dinner-does-to-the-planet`
in the new style. Approved: switch explainers to this look (blocky stays as an option), download CC0 textures/skies.

## What the reference does (and the old Blender explainers don't)
- PBR textures everywhere (plaster, brick, wood, parquet, soil cross-sections, glass with reflections); HDRI sky with
  clouds; soft sun shadows + AO; frames are full (neighbouring buildings, street, props), never an object on empty grass.
- Tight framing on ONE subject filling the frame, low angles, camera always drifting/orbiting; cut every 1.5-2 s.
- Something changes every shot: parts slide in and land with a dust puff, pop in with overshoot, bobbing red arrow,
  orange glowing highlight on the part being talked about, cut-away walls/ground showing inside.
- NO text signs in the scene: one-word captions only (white, key words yellow).
- Writing: a real "how it works / how it's built" topic + escalating running gag + "Congratulations, you ___" payoff.
  (Never copy that creator's stories/gags.)

## How to use it (story.json)
- Story `"style": "real"` switches build_scene to this look (blocky stories are untouched).
- Sets: `land` {ground: texture (grass, forest_floor, mud, sand, soil...), sky: day|clear|golden|overcast,
  tufts: [x, y, radius] | false, hills, treeline, trees: [[x, y, h]]}; `room` (table top at z 0.78, target "table").
- Props (sm/blender/real_props.py, mid-poly): cow, chicken, plate, burger {patty: beef|bean}, beans, peas, cloud,
  co2 {count, cols, size, build, at}, pointer, car, plane, ship, balance {tilt}, plots {n, size, share, glow},
  water_surface {size, color, algae, algae_at, spread}; plus `tree` (mid-poly) and `shape` {tex: texture name}.
- Any prop: `"moves": [{"do": drop|pop|slide|grow|fall|sink|out|bob|spin|glow|puff, "at": s, "dur": s, ...}]`.
  Stills show entrances in their end state.
- Camera extras: `fstop` (DOF, default 4, 0 = off), `handheld` (drift metres, default 0.025, 0 = off), `sun` (deg
  left of the camera the sun comes from, default 40).
- Shot `keywords`: caption words drawn yellow (numbers are always yellow in real-style stories).
- Textures: `python -m sm.textures` fetches anything missing (list in sm/textures.py, CC0 Poly Haven).

## Status
1. [done] `sm/textures.py`: Poly Haven CC0 library (127 MB): assets/textures/<short>/{diff,nor,rough}.jpg + index.json,
   assets/hdri/{day,clear,golden,overcast}.hdr (+ .sun.json cache of the sun direction).
2. [done] `sm/blender/real.py`: pbr (box-projected, hsv shift per texture: Poly Haven grass is brown, shifted green),
   paint, rbox/blob/tube, HDRI world + aim_sun, raytraced render, DOF + handheld, land/room sets, grass tufts (normals
   forced up, else dark spikes), mid-poly trees, hills ring, moves.
3. [done] `sm/blender/real_props.py` mid-poly props (list above).
4. [done] Dinner story rewritten (17 shots, tight, generator kept in its builds/make_story.py; old version
   story.v1-blocky.json). Stills ~50 s for 17 shots.
5. [done] Writer: Blender explainers default to the real style (writer.build_prompt_real, schema
   docs/real-story-schema.md, example = the dinner story; app "Look" radio, style="blocky" = old prompt, all other
   prompts verified byte-identical). Test: stories/how-your-fridge-actually-gets-cold (valid first try; it builds
   missing objects from textured shapes; put pipes inside cutaway walls -> clipping warnings).
   Render speed: final = 32 samples (matched 64 at PSNR 48 dB, 30% faster); half-res raytracing gave nothing.
   Next: a floor-level room (no table) and more hero props (fridge, house, factory) so the writer improvises less.
6. [ ] Ideas: quick cuts inside a shot (Blender `cuts`), cut-away walls with textures, more sets (street/building
   like the reference, kitchen, ocean), particles for smoke.
