# Engines

A story.json picks the engine that makes its pictures with `"engine"` (default `blender`). Everything else is
shared: the writer (one prompt builder per engine), validation, voice + timeline, assembly (captions, SFX, ambient,
mix), the review page, cleanup and the clip-machine hand-off.

| engine | looks like | made by | schema | formats | needs |
|---|---|---|---|---|---|
| `blender` | blocky primitive-shape 3D, explainer kit | `sm/render.py` -> headless Blender (`sm/blender/`) | README.md | explainer, narrated_story, skit | Blender 5.0 |
| `roblox` | real Roblox avatars, Roblox lighting | `sm/roblox_render.py` -> Roblox Studio over MCP | docs/roblox-story-schema.md | narrated_story, skit | Studio open with the story's place; set + avatars built first |
| `drama` | photoreal AI stills, slow camera moves, a voice per character | `sm/drama_render.py` -> FLUX.1 schnell in ComfyUI + PIL crops | docs/drama-story-schema.md | drama | ComfyUI running (WSL) |

## The contract (sm/engines.py)

Each engine registers two functions; the CLI (`run.py stills|render|make`) calls them through `engines.of_dir()`:

- `stills(story_dir, shots)` -> `build/stills/<shot id>.jpg`, one preview picture per shot (the Stills tab).
- `render(story_dir, quality, shots)` -> `build/<quality>/<shot id>/f_0001.jpg ...`, exactly the shot's `frames`
  from `build/timeline.json` (made by `sm/voice.py` before rendering). `quality` is `preview` or `final`.

`sm/assemble.py` only reads those frame folders and the timeline, so it never knows which engine ran. An engine also
sets its default caption style (`words` = one-word pop captions, `subtitles` = phrase subtitles); a story can
override it with `"captions"`.

## Shared features any engine can use

- `voice`/`rate`: the narrator. A shot's `speaker` (character key) switches that line to the character's own `voice`
  (and `rate`) when the character has one (`sm/voice.shot_voice`).
- `language`: `en` (default) or `es` (`sm/languages.py`), for every engine. Spoken lines, title and on-screen labels in
  that language; voices must start with the language code (`es-MX-...`, 22 Spanish-speaking countries available);
  whisper times the words in that language. Picture prompts (looks, locations, image, notes) stay in English. The
  writer adds the Spanish rules only for `es`, so English prompts are unchanged.
- `sfx`, `ambient`, `hold`: see README.

## Adding an engine

1. `sm/<name>_render.py` with `stills()` and `render()` meeting the contract above.
2. Register it in `sm/engines.py` (label, formats, caption default).
3. `docs/<name>-story-schema.md`: what a story for it contains (the writer sends this to Claude).
4. `sm/validate.py`: `_check_<name>_shot` (and story-level checks), dispatched in `check()`.
5. `sm/writer.py`: `build_prompt_<name>` + an example story in `stories/`.
6. Verify the other engines didn't move: writer prompts and validation results byte-identical before/after.
