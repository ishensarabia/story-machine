# story.json for the drama engine (`"engine": "drama"`)

Short vertical dramas in the style of trending "micro-drama" shorts: photoreal people, emotional close-ups, a hook
in the first seconds, a reveal at the end. Each shot is ONE generated picture (FLUX.1 schnell in ComfyUI, from a
prompt built out of the story's text) with a slow camera move over it; lines are spoken in each character's own
voice, and captions are drama-style subtitles. No sets, props, poses or models: you describe what the picture shows.

The cast can come from anywhere: give every character a heritage, look and accent of their own (Nigerian, Filipino,
Indian, Irish, Kenyan, Mexican-American, ...). Write people as individuals, never as stereotypes, and never as a
real or famous person.

## Top level

| key | meaning |
|---|---|
| `engine` | `"drama"` (required) |
| `title`, `format` (`"drama"`), `seed`, `idea` | as in README |
| `voice`, `rate` | the NARRATOR (lines with no `speaker`). Often the lead's inner voice, so usually the lead's voice. |
| `ambient` | `room` (indoors), `night`, `none` (see README) |
| `lights` | optional `{location key: "light"}`: replaces the default daylight wording for that place ("dim warm candlelight at night, deep shadows"). Without it every picture is lit like daytime. A shot's own `light` wins (a morning visit to a night location) |
| `look` | optional mood added to every picture. Keep it natural ("overcast daylight", "bright morning"); strong colour grades and neon make it look like AI art, not live action |
| `characters` | `{key: {"name", "look", "voice", "rate"?}}` (below) |
| `locations` | `{key: "description"}`: every place, described once (room type, time of day, light, key furniture). Repeated in each shot's prompt so backgrounds match. |
| `captions` | optional: `subtitles` (default for drama) or `words` (one-word pop captions) |
| `language` | `en` (default) or `es`: lines in Spanish with `es-` voices (see docs/engines.md); looks, locations and `image` stay in English |
| `shots` | list, ids `s01`, `s02`, ... |

**character `look`** is the most important text in the story: it is repeated word for word in every picture of
that character, and it is the only thing keeping them recognisable. Make it specific and fixed: age, heritage,
skin tone, hair (colour, length, style), face (glasses, beard, freckles), build, and ONE outfit they keep wearing.
Don't put moods or actions in `look`; those go in the shot.

**character `voice`**: an English edge-tts voice whose accent fits the character, e.g. `en-NG-EzinneNeural` /
`en-NG-AbeoNeural` (Nigeria), `en-KE-AsiliaNeural` / `en-KE-ChilembaNeural` (Kenya), `en-ZA-LeahNeural` /
`en-ZA-LukeNeural` (South Africa), `en-TZ-ImaniNeural` / `en-TZ-ElimuNeural` (Tanzania), `en-IN-NeerjaNeural` /
`en-IN-PrabhatNeural` (India), `en-PH-RosaNeural` / `en-PH-JamesNeural` (Philippines), `en-SG-LunaNeural` /
`en-SG-WayneNeural` (Singapore), `en-HK-YanNeural` / `en-HK-SamNeural` (Hong Kong), `en-GB-SoniaNeural` /
`en-GB-RyanNeural` (UK), `en-IE-EmilyNeural` / `en-IE-ConnorNeural` (Ireland), `en-AU-NatashaNeural` /
`en-AU-WilliamMultilingualNeural` (Australia), `en-NZ-MollyNeural` / `en-NZ-MitchellNeural`, `en-CA-ClaraNeural` /
`en-CA-LiamNeural`, US: `en-US-AvaNeural`, `en-US-EmmaNeural`, `en-US-JennyNeural`, `en-US-AndrewNeural`,
`en-US-BrianNeural`, `en-US-GuyNeural`. `rate` like `"-4%"`. Two characters in one story should not share a voice.

**character `say`** (optional): how to pronounce a name that isn't spelled the way it sounds, e.g. Siobhan ->
`"Shiv-awn"`, Niamh -> `"Neev"`, Xochitl -> `"So-cheel"`. Only the Google Flow prompt uses it (Veo said "Siobhan"
like "Simon"); captions and our voices keep the real spelling.

**character `flow_refs` / `flow_voice`** (optional, set after the stills exist, not by the writer): the shot ids
whose pictures the 🌊 Flow tab offers as references for creating this character in Flow (default: shots with only
this person in frame, locked seed first), and the voice sentence of its Flow description (default "Speaks Spanish
with a natural Mexican accent", from the story language and the `look`).

**character `acting`** (optional, English): how the person behaves, moves and sounds, e.g. "Calm and very still;
speaks softly and slowly, never raises his voice". The 🌊 Flow tab offers it for Flow's character info panel, so
every clip of that character gets the same performance. Not used in pictures or scene prompts.

## Shot

| key | meaning |
|---|---|
| `id`, `line`, `sfx`, `hold` | as in README. `line` is what is SAID in this shot (dialogue or narration), 3-16 words |
| `speaker` | character key who says the line (their voice); leave out for the narrator |
| `location` | a key of `locations` |
| `shot` | framing: `close` (face, for emotion: the default choice), `medium` (waist up, for actions), `two_shot` (two people), `over_shoulder`, `wide` (people small in the place), `establishing` (the place itself, nobody in it: building front, empty room, street; `cast` empty, describe it in `image`), `insert` (object or hands close up, no faces) |
| `cast` | `[{"who": key, "expression": "...", "action": "..."}]`: who is visible. `expression` = the acting (be specific: "eyes glistening, lips pressed together"); `action` = what they do / hold. 0-2 people per picture. |
| `image` | optional one sentence: what the picture shows beyond the cast (objects, composition, "seen through a rainy window"). Required when `cast` is empty. |
| `camera` | `{"move": push_in \| pull_out \| pan_left \| pan_right \| tilt_up \| tilt_down \| drift \| static, "amount": 0.06-0.2 (default 0.1), "focus": [x, y] (0..1 of the picture, where a push ends; default the face area)}` |
| `seed` | optional: change it to reroll just this picture |

Picture rules (what the image model does well and badly):
- One person per picture is most reliable; two at most, described left/right in a `two_shot`. Crowds blur faces.
- The speaker doesn't have to be on screen: cut to the listener's reaction for strong moments.
- Hands, text and small objects are weak spots: no readable signs, letters or phone screens (text comes out as
  gibberish), keep hands simple (holding one thing).
- Same character, same outfit: the `look` carries it. A new outfit = a different `look`, so avoid it.

More shot keys:

| key | meaning |
|---|---|
| `react` | `{"who": listener key, "expression": "...", "at": 0.55}`: TV cutaway. The shot cuts to the listener's close-up at `at` (share of the shot, 0.2-0.85) while the line keeps playing. Only the part before the cut is lip-synced, so it also saves render time |
| `flow` | `true` on the 1-2 hero shots (hook, climax) worth making by hand in Google Flow; marked ⭐ in the Flow tab (which lists shots in story order) |
| `voiceover` | `true` when the `speaker` is on screen but the line is their inner voice / narration: the Flow prompt keeps their lips closed. Without it an on-screen speaker talks the line aloud; a speaker who is not in `cast` is an off-screen voice |
| `talk` | `false` keeps a speaker-on-screen shot as a picture instead of a talking clip |
| `sound` | optional, Flow clips only: what is HEARD besides the line ("muffled voices and clinking glasses from inside, a dog barking far away"). Default: the place's natural sound. Never music: Veo adds a song to bars and parties unless the sound is spelled out, and then sings the line to it |
| `text` | exact words that must be readable in the picture (receipt, note, phone message), max 6 words, no dashes; separate lines with periods. Without it, pictures are asked for no text |

Camera move `handheld`: a slow push with a small, uneven sway, for tense scenes. Ambient `tension`: a synthesized dark
drone with a soft heartbeat pulse for dramas.

## TV coverage (what makes it feel like a series, not a slideshow)
- Establish every new place: an `establishing` shot of the place (outside the building, the empty room, the street), then a
  wide/medium with the people, then cut in closer. Narration runs over it; split a narration line across the two shots.
  Without these cutaways a vertical drama plays like a run of portraits.
- Change framing on every cut: close -> over_shoulder -> insert -> two_shot. Never two identical close-ups in a row.
- Show actions, not only faces: someone walks in, stands up, slides an object across a table (as `image`/`action`).
- Dialogue = shot/reverse-shot: A speaks (close or over_shoulder), B answers (reverse angle); use `react` to show the
  listener's face during a line, especially after a reveal.
- Inserts of the objects the story turns on (a receipt, a ring box, a phone face down).
- Pace: 1.5-4 s per shot; split long speeches into several shots.

## Story shape (micro-drama)
- Shot 1 lands the conflict in under 14 words (betrayal, secret, humiliation, mystery), from the lead's point of view.
- Alternate narration (inner voice, what we can't see) with dialogue (confrontations). Close-ups for every emotional
  beat, a reaction shot after every reveal.
- End on a twist that recolours everything before it, or a cliffhanger line.
- Original stories and characters only; no real people, brands or copied shows.

Talking and Flow: a shot whose `speaker` is on screen (close/medium/over_shoulder) becomes a lip-synced InfiniteTalk
clip (`"talk": false` keeps it a picture). Any shot can instead use a clip made by hand in Google Flow (review page
"🌊 Flow" tab: copy the prompt + picture, import the download); then Veo's own voice replaces our TTS for dialogue
(`"flow_audio": false` at story level keeps our voices). See sm/flow.py.

Production notes: pictures are cached in `build/images/` (prompt + seed, so only changed shots are redone).
Planned upgrade: an identity-reference model (PuLID / FLUX Kontext / Qwen-Image-Edit) so each character's face is
locked from a reference portrait.
