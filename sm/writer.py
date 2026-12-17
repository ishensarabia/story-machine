"""Idea -> stories/<slug>/story.json, written by Claude through the logged-in Claude Code CLI (`claude -p`),
so no API key is needed. The result is checked with sm.validate; on errors Claude gets one repair pass."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

from sm import engines, languages, models, story_models, validate

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = {"explainer": "water-tower", "narrated_story": "last-lamp", "skit": "last-lamp"}
FORMATS = {
    "explainer": "a 'how it works' explainer: void set, explainer kit (gears, pipes, arrows, labels, cutaways), "
                 "one idea per shot, labels pop in as the narrator names things, ambient 'bright'",
    "narrated_story": "a calm first-person narrated story with a twist: street/room sets, posed characters, "
                      "slow camera pushes, ambient 'night' or 'room', a sting or ding on the payoff",
    "skit": "a short funny skit: 2-3 characters, quick shots, expressive poses and faces, a punchline at the end",
    "drama": "a photoreal micro-drama: a betrayal, secret or reveal told through emotional close-ups, the lead's "
             "inner voice plus dialogue in each character's own voice, a twist or cliffhanger at the end",
}
SYSTEM = ("You write story.json files for an automated short-video pipeline. Reply with the JSON object only: "
          "no prose, no markdown fences.")
# Engines and the formats each offers live in sm/engines.py. One prompt builder per engine below:
#   blender -> build_prompt (README), roblox -> build_prompt_roblox (docs/roblox-story-schema.md),
#   drama -> build_prompt_drama (docs/drama-story-schema.md).
ENGINES = {k: e.label for k, e in engines.ENGINES.items()}
ROBLOX_FORMATS = engines.ENGINES["roblox"].formats
ROBLOX_SCHEMA = ROOT / "docs" / "roblox-story-schema.md"
ROBLOX_CRAFT = ROOT / "docs" / "roblox-story-craft.md"
ROBLOX_EXAMPLE = ROOT / "stories" / "float-happy" / "story.json"
ROBLOX_WPS = 3.4          # narration speed at the rate world stories use (+34%)
DRAMA_SCHEMA = ROOT / "docs" / "drama-story-schema.md"
DRAMA_EXAMPLE = ROOT / "stories" / "drama-test" / "story.json"
# Blender explainers default to the realistic mid-poly look (docs/real-look.md); style "blocky" = the old kit prompt.
REAL_SCHEMA = ROOT / "docs" / "real-story-schema.md"
REAL_EXAMPLE = ROOT / "stories" / "what-if-everyone-went-vegan-tomorrow" / "story.json"
STYLES = {"real": "Realistic (textured, mid-poly)", "blocky": "Blocky (primitive kit)"}


def is_real(engine: str, fmt: str, style: str = "real") -> bool:
    return engine == "blender" and fmt == "explainer" and style == "real"


def formats_for(engine: str) -> list[str]:
    return list(engines.get(engine).formats)


def _schema(engine: str, real: bool = False) -> str:
    """The schema text the writer and its repair pass follow."""
    if real:
        return (f"{REAL_SCHEMA.read_text(encoding='utf-8')}\n\nShared parts (voice, ambient, sfx, camera, kit) from "
                f"README:\n{(ROOT / 'README.md').read_text(encoding='utf-8')}")
    if engine == "drama":
        return (f"{DRAMA_SCHEMA.read_text(encoding='utf-8')}\n\nShared parts (voice, ambient, sfx) from "
                f"README:\n{(ROOT / 'README.md').read_text(encoding='utf-8')}")
    if engine == "roblox":
        return (f"{ROBLOX_SCHEMA.read_text(encoding='utf-8')}\n\nShared parts (narration, voice, ambient, sfx) from "
                f"README:\n{(ROOT / 'README.md').read_text(encoding='utf-8')}")
    return (ROOT / "README.md").read_text(encoding="utf-8")


def _claude(prompt: str, timeout: int = 600, system: str = SYSTEM) -> str:
    exe = shutil.which("claude")
    if not exe:
        raise RuntimeError("the `claude` CLI is not on PATH (install Claude Code and log in once)")
    r = subprocess.run([exe, "-p", "--output-format", "json", "--tools", "", "--no-session-persistence",
                        "--system-prompt", system], input=prompt, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout, cwd=ROOT)
    if r.returncode != 0:
        raise RuntimeError(f"claude CLI failed ({r.returncode}): {(r.stderr or r.stdout)[-800:]}")
    try:
        out = json.loads(r.stdout)
    except json.JSONDecodeError:
        return r.stdout
    if out.get("is_error"):
        raise RuntimeError(f"claude CLI error: {str(out.get('result', ''))[:800]}")
    return out.get("result", "")


def _extract_json(text: str) -> dict:
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    if fence:
        text = fence.group(1)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < 0:
        raise ValueError("no JSON object in Claude's reply")
    return json.loads(text[start:end + 1])


def slugify(title: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return s[:40].rstrip("-") or "untitled"


def _length_rule(fmt: str, seconds: int | None) -> str:
    if seconds:
        words = int(seconds * validate.WORDS_PER_SEC * 0.92)
        return (f"LENGTH: about {seconds} seconds, so about {words} narration words in total, "
                f"{max(4, seconds // 5)}-{max(5, seconds // 4)} shots.")
    if fmt == "explainer":
        return ("LENGTH: let the explanation decide. One shot per real step of the mechanism, plus the hook and the "
                "payoff; no filler shots, no repeating a step in other words, no step skipped that the payoff "
                "depends on. A simple idea is often 20-30 seconds, a chain of causes 35-60. Never pad to reach a "
                f"length. (Narration runs about {validate.WORDS_PER_SEC} words per second.)")
    return ("LENGTH: as long as the story needs to land its twist and no longer: every shot moves it forward. "
            f"Usually 25-50 seconds. (Narration runs about {validate.WORDS_PER_SEC} words per second.)")


def _roblox_models() -> str:
    """The asset-forge models a roblox story may use (docs/roblox-story-schema.md "Creatures and props")."""
    from sm import roblox_models
    have = roblox_models.available()
    if not have:
        return "- No asset-forge creatures or props are available."
    rows = [f"  - asset-forge:{n}: {'creature, clips ' + '/'.join(m['clips']) if m['rigged'] else 'prop'}, "
            f"{m['studs']} studs tall" + (f", {m['description']}" if m["description"] else "")
            for n, m in sorted(have.items()) if not m["rigged"] or m["clips"]]
    return ("- Optional creatures and props, only when the idea calls for one (most stories need none):\n"
            + "\n".join(rows))


SCRIPT_SYSTEM = ("You write and edit short narrated fiction for vertical video. Reply with the JSON object only: "
                 "no prose, no markdown fences.")
SCRIPT_SHAPE = """{"title": "In This Town, ... / In This World, ...",
 "rule": "the rule in one sentence", "price": "its limit or cost",
 "planted": "the early fact that looks like background", "payoff": "how the last lines answer it",
 "cast": [{"key": "lower_case", "name": "...", "look": "age, hair, skin (any colour), clothes, what marks their kind"}],
 "places": [{"key": "lower_case", "what": "what is there, in things that can be built: ground, buildings, props, light",
             "bed": "wind|water|birds|room|night|underwater|crowd|fire|cave|rain"}],
 "lines": [{"who": "narrator", "text": "one sentence or two very short ones", "place": "places key",
            "see": "the picture: who is where, doing what",
            "mood": "only where the music turns: wonder|warm|playful|mystery|tense|dread|sad|triumph|action|none"}]}"""


def _script_words(seconds: int | None) -> str:
    if seconds:
        n = int(seconds * ROBLOX_WPS)
        return f"about {n} words ({seconds} seconds)"
    top = int(180 * ROBLOX_WPS)
    return (f"as long as the story needs, usually 450-{top} words. Go on while every sentence still turns, reveals or "
            f"pays something off, and never pad. Over {top} words it runs past 3 minutes and can't be a YouTube Short")


def build_script_prompt(idea: str, seconds: int | None = None, language: str = "en") -> str:
    """Pass 1 of a roblox narrated story: the story itself, before anyone thinks about shots."""
    return f"""Write the script of an original narrated short set in a blocky Roblox-style world.

IDEA FROM THE USER (keep its heart; build the world around it): {idea}

First, silently: invent five different worlds that could grow from this idea. Drop any that resemble something you know,
and any whose ending you could guess from the first line. For the best one, decide the LAST line first, then the
planted fact it answers, then the villain, then the beginning. Write only that one.

LENGTH: {_script_words(seconds)}.

WHAT CAN BE FILMED: blocky avatars (any skin colour, hair, clothes; they walk, sit, point, cheer, lie, kneel, float, rise,
sink, grow, shrink, glow a colour, vanish in smoke), faces (neutral, happy, laugh, worried, sad, scared, shocked,
angry, smirk), as many people and places as the story needs (usually 4-12 and 4-8), built from simple ground and ready-made models (buildings, trees, boats,
furniture), day, golden hour, indoor or moonlight. People can't hold things, touch each other closely, transform in detail
or fight hand to hand. Crowds are 3-5 people. Sculpted monsters of any size
(frog, scorpion, yeti, golem, hellhound, serpent, stone giant...) walk, attack and roar; magic is cheap: beams, lightning,
shockwaves, fire, glowing orbs, crystals and cracks growing out of the ground. Make the rule something this list can SHOW.

{ROBLOX_CRAFT.read_text(encoding="utf-8")}
{languages.writer_rule(language)}
Plain words a text-to-speech voice reads well; no symbols, no emoji, numbers as words.

Reply with this JSON object only:
{SCRIPT_SHAPE}"""


def build_edit_prompt(script: dict, seconds: int | None = None, language: str = "en") -> str:
    """Pass 2: a hard edit. Same JSON out, rewritten."""
    return f"""You are the toughest editor in short-form fiction. This script will be judged in its first three seconds
and again in its last line. Find what is weak, then return a rewritten script.

Check, in this order, and fix what fails:
1. Line 1 states the rule plainly in under 16 words. Line 2 makes the narrator the exception and it hurts.
2. Could a stranger explain the world after 20 seconds: the kinds of people, the price, who is on top?
3. Is the planted fact in the first third, in one sentence, unremarked? If a viewer would guess the ending from it,
   hide it better. If the ending doesn't NEED it, the ending is wrong: change the ending.
4. Does the narrator choose, act and win by the rule's own logic, with nothing new explained at the climax? Walk through
   the rule step by step; every event must obey it. Fix any contradiction.
5. Is the last line under 8 words, concrete, and does it change what the story was about? Write five, keep the best.
6. Cut every sentence that names a feeling, repeats, explains a picture, or could appear in any other story. Replace it
   with a detail only this world has.
7. Read it aloud: vary sentence length, join beats with "so" and "but", no strings of fragments.
8. Anything that resembles an existing story, or the one the guide was drawn from: replace it.
9. Length stays {_script_words(seconds)}.

THE GUIDE IT MUST MEET:
{ROBLOX_CRAFT.read_text(encoding="utf-8")}
{languages.writer_rule(language)}
SCRIPT:
{json.dumps(script, ensure_ascii=False, indent=1)}

Reply with the rewritten script as the same JSON object only:
{SCRIPT_SHAPE}"""


def build_coldread_prompt(script: dict) -> str:
    """A fresh reader who knows nothing else: where do they get lost or bored?"""
    text = "\n".join(f"{i}. " + ("" if x.get("who", "narrator") == "narrator" else f"[{x['who']}] ") + x["text"]
                     for i, x in enumerate(script["lines"], 1))
    return ("You are a smart 12-year-old watching a vertical video on your phone. You hear each line once, fast, with "
            "one-word captions. You cannot rewind, and you swipe away the moment you are confused or bored. Below is the "
            "narration, line by line; you know nothing else about it. Read once, in order, and report honestly. Be "
            "harsh: a story that is fine is rare.\n\nNARRATION:\n" + text + """

Reply with this JSON object only:
{"summary": "what happened, in three plain sentences, as you understood it",
 "want": "what the narrator wants", "stakes": "what happens if they fail",
 "lost": [{"line": 12, "why": "what you could not follow: a rule, a person, a place, a jump in time, a word"}],
 "bored": [{"line": 30, "why": "where nothing turned or got worse for too long"}],
 "mixed_up": ["people or places you confused or forgot"],
 "swipe_at": 0, "clarity": 1, "grip": 1, "best_line": 0}
(swipe_at = the line where you would have left, 0 if you stayed; clarity and grip are 1-10)""")


def coldread_ok(report: dict) -> bool:
    return (report.get("clarity", 0) >= 8 and report.get("grip", 0) >= 8 and not report.get("swipe_at")
            and len(report.get("lost") or []) <= 1 and not report.get("mixed_up"))


def build_fix_prompt(script: dict, report: dict) -> str:
    return f"""A first-time viewer read this script once and reported where it failed. Rewrite the script so none of it
happens. Keep what they praised (best_line {report.get('best_line')}) and the ending's idea.

THEIR REPORT:
{json.dumps(report, ensure_ascii=False, indent=1)}

How to fix:
- Lost on a rule or mechanic: SIMPLIFY it (fewer moving parts, plain physical facts, shown before it is used) instead
  of explaining more. Cut any mechanic the ending can do without.
- Mixed up people or places: fewer of them, merged, or each introduced in its own sentence with who they are to the
  narrator and one unmistakable mark.
- Bored: cut the stretch, or put a reveal, a reversal, a danger or a spoken line in it. Never pad.
- Unclear want or stakes: state them in one flat sentence early.
- Keep the rule's first line, the planted fact and the last line unless they are the problem.
- Length may change as the fix needs. The result must still meet the guide (merge or drop people rather than adding any).

THE GUIDE:
{ROBLOX_CRAFT.read_text(encoding="utf-8")}
SCRIPT:
{json.dumps(script, ensure_ascii=False, indent=1)}

Reply with the full rewritten script as the same JSON object only:
{SCRIPT_SHAPE}"""


def _plain(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower().replace("'", "").replace("\u2019", ""))


def script_problems(script: dict) -> list[str]:
    """What must be right before a script is worth turning into shots."""
    lines = script.get("lines") or []
    if not lines or not all(isinstance(x, dict) and str(x.get("text", "")).strip() for x in lines):
        return ["'lines' must be a list of {who, text, place, see} with text in every line"]
    out, cast = [], {c.get("key") for c in script.get("cast") or []}
    cast -= {"narrator", "i", "me"}                          # the narrator is not counted
    places = {p.get("key") for p in script.get("places") or []}
    if len(_plain(lines[0]["text"])) > 18:
        out.append("the first line must state the rule in under 16 words")
    if len(_plain(lines[-1]["text"])) > 12:
        out.append("the last line must be one sentence of under 8 words")
    for i, x in enumerate(lines, 1):
        if x.get("who", "narrator") not in cast | {"narrator"}:
            out.append(f"line {i}: who '{x.get('who')}' is not in cast")
        if x.get("place") not in places:
            out.append(f"line {i}: place '{x.get('place')}' is not in places")
    return out


def script_kept(script: dict, story: dict) -> bool:
    """Did the storyboard keep the script's words? (Splitting lines over shots is fine, rewriting them is not.)"""
    from difflib import SequenceMatcher
    a = _plain(" ".join(x["text"] for x in script["lines"]))
    b = _plain(" ".join(s.get("line", "") for s in story.get("shots", [])))
    return SequenceMatcher(None, a, b, autojunk=False).ratio() > 0.97


def write_script(idea: str, seconds: int | None = None, language: str = "en", log=print, save_to: Path | None = None) -> dict:
    log("writing the story (pass 1)...")
    script = _extract_json(_claude(build_script_prompt(idea, seconds, language), 900, SCRIPT_SYSTEM))
    log("editing it hard (pass 2)...")
    script = _extract_json(_claude(build_edit_prompt(script, seconds, language), 900, SCRIPT_SYSTEM))
    def keep(x: dict) -> dict:                               # a draft on disk survives a failed check
        if save_to:
            save_to.write_text(json.dumps(x, ensure_ascii=False, indent=1), encoding="utf-8")
        return x
    keep(script)
    for rnd in (1, 2, 3):                                    # a cold reader finds what the author can't see (3rd = verdict only)
        log(f"a first-time viewer reads it (pass 3, round {rnd})...")
        try:
            report = _extract_json(_claude(build_coldread_prompt(script), 600, SCRIPT_SYSTEM))
        except (ValueError, RuntimeError) as e:
            log(f"  cold read failed ({e}); skipping")
            break
        log(f"  clarity {report.get('clarity')}, grip {report.get('grip')}, lost {len(report.get('lost') or [])}, "
            f"bored {len(report.get('bored') or [])}, left at {report.get('swipe_at') or 'never'}")
        if coldread_ok(report) or rnd == 3:
            break
        log("  rewriting what failed...")
        script = keep(_extract_json(_claude(build_fix_prompt(script, report), 900, SCRIPT_SYSTEM)))
    bad = script_problems(script)
    if bad:
        log(f"script needs {len(bad)} fixes...")
        script = _extract_json(_claude("Fix only these problems in the script:\n- " + "\n- ".join(bad) + "\n\nSCRIPT:\n" +
                                       json.dumps(script, ensure_ascii=False) +
                                       f"\n\nReply with the full corrected JSON object only:\n{SCRIPT_SHAPE}",
                                       900, SCRIPT_SYSTEM))
        bad = script_problems(script)
        if bad:
            raise ValueError("the script still has problems:\n" + "\n".join(bad))
    return script


def script_markdown(script: dict) -> str:
    """The script as a page to read (stories/<name>/script.md)."""
    names = {c.get("key"): c.get("name") for c in script.get("cast") or []}
    body = "\n\n".join(x["text"] if x.get("who", "narrator") == "narrator"
                       else f"**{names.get(x['who'], x['who'])}:** {x['text']}" for x in script["lines"])
    return (f"# {script.get('title', '')}\n\n{body}\n\n---\n\n- Rule: {script.get('rule', '')}\n"
            f"- Price: {script.get('price', '')}\n- Planted: {script.get('planted', '')}\n"
            f"- Payoff: {script.get('payoff', '')}\n")


def build_prompt_roblox_board(script: dict, idea: str) -> str:
    """Pass 3: the finished script -> story.json. The words are locked; this pass only directs."""
    return f"""Turn this finished script into a story.json for the ROBLOX engine. You are the director: the words are final.

SCRIPT:
{json.dumps(script, ensure_ascii=False, indent=1)}

Rules:
- Use every word of every line, in order, unchanged. Split a line over several shots at a comma or full stop; never
  rewrite, drop or add words. A line by a cast member keeps them as the shot's "speaker".
- A new picture about every 1.5-2 seconds: 4-9 words per shot, and any shot over 7 words gets a second framing with
  "cuts". Never two pictures in a row with the same subject, size and angle. Change place as often as the script does.
- Each shot SHOWS its words: the thing named is on screen as it is named. When the narrator describes kinds of people,
  show one of each kind in their own place, with the mark that makes them that kind.
- "sets": one per place in the script, each its own "toolbox" set built as the schema says ("Sets found by description"):
  "ground" slabs first (land, water, floor, walls of a room), then 3-7 "models" by "find" words, then 4-7 spots. Keep
  every spot and the camera in front of it clear of every model's "fit" box. Use a ready kit only where it truly fits.
- Characters: everyone in the script's cast, plus 2-3 unnamed townspeople when a shot needs a crowd (8 at most). Each has
  "note", "studio" and "avatar"; skin may be any [r, g, b], which is how to mark a kind of person. Distinct colours and
  hair. Someone whose look changes for good is two characters (before and after), the first one "hidden" from then on.
- Only who is in the shot may be near the camera's line: everyone else is at another spot, in another set, or "hidden".
- Be easy to follow. The first shot in every place is an ESTABLISHING shot (the whole place with the people in it,
  dist 12-16, a slow push or pan); then go closer. Never open a place or a line on a body part or an object detail
  (boots, feet, a chimney): always a face or a whole figure. The first time a person is named, that shot shows them
  clearly, alone, face visible (dist 6-8). Aim cameras at a character or a set part ("target") in at least 80% of the
  shots; "from"/"look" points only for an establishing shot or a reveal.
- Frame for a vertical phone screen: the subject fills most of the height (dist 4-7). Shot 1 shows the rule happening.
  A close-up (dist 4-5) for every emotional beat, low angles for power, high angles for being small. Over a lying
  character use a higher camera ("height" 3-5).
- Sound design (see "Sound" in the schema). Each place gets a "bed" from the script's places. Put a "mood" on shot 1
  and wherever the story turns (the script marks some; add the rest): 6-10 mood changes in the whole story, never two
  in a row the same, "none" (silence) on the last line's shot. Effects: at least 14 different types across the story,
  none on more than 4 shots, each matched to what is visible (footsteps when walking, splash at water, creak at a door,
  chime_up for good news, chime_down for bad, swell or riser before a reveal, heartbeat in danger, cheer for a crowd).
  Not every shot needs one: leave quiet shots quiet.
- Set a face whenever a mood changes; a villain smirks, not shouts. Move people with "walk" and "float".
- Use "flash" and "shake" only for the one or two biggest moments. Before the last line, go quiet: no sfx, a slow
  push, mood "none", "hold": 0.8 on the last shot.
- Lighting and effects follow each place and beat (see "Lighting and effects" in the schema): give every set its own
  "lighting" and "effects", and change them on the shots where the feeling turns (dread: eerie or overcast + desaturate;
  danger or the big moment: contrast, sunrays, glow; night: moonlight + cold; the happy ending: golden + warm + glow).
  For towns use the "buildings", "roads" and "props" pieces, never store houses.
{_roblox_models()}
- Include "engine": "roblox", "title" (the script's), "format": "narrated_story", "seed", "voice" (a calm young
  narrator that fits who tells it, such as "en-US-AndrewNeural" or "en-US-BrianNeural"), "rate": "+34%",
  "tight": true, "ambient", "lighting", "idea": {json.dumps(idea, ensure_ascii=False)}, "sets", "characters" (speakers also with
  "voice" and "rate" "+15%"), and "shots" with ids s01, s02, ... (each with "location", "note", "cast", "camera").
- Use only the faces, poses, effects, camera moves, camera keys and sfx in the schema below.

SCHEMA:
{_schema("roblox")}

EXAMPLE roblox story.json (JSON structure only; its short lines, small story and single kit are NOT the goal):
{ROBLOX_EXAMPLE.read_text(encoding="utf-8")}

Reply with the new story.json object only."""


def build_prompt_roblox(idea: str, fmt: str, seconds: int | None = None) -> str:
    if fmt not in ROBLOX_FORMATS:
        raise ValueError(f"the roblox engine films characters: use one of {ROBLOX_FORMATS}, not {fmt}")
    return f"""Write a new story.json for this idea, for the ROBLOX engine.

IDEA: {idea}

FORMAT: {fmt} ({FORMATS[fmt]})
{_length_rule(fmt, seconds)}

Rules:
- Fully original writing, characters and situations. Do not copy any existing creator, story, show, game or Roblox
  experience, and no real people or brands.
- What gets views in this genre (researched 2026-12): "In this town, [one impossible rule]" or "In this world, ..."
  stories that are BRIGHT and relatable (family, siblings, school, friends, a crush), not horror. The rule must be
  VISIBLE on screen (floating, shrinking, glowing, growing, sparkles: use the cast effects), shown in the first shot.
- Shot 1's line states the rule in under 12 words ("In this town, you float when you're happy."). The title is
  "In This Town, [the rule]" (or "In This World, ...").
- Conflict within 5 seconds: who is the exception to the rule, and why does it hurt? Pay it off at the end with a
  warm twist or a part-2 cliffhanger ("Tomorrow, I'm finding out why.").
- Cut fast or viewers leave (measured 2026-12 on a well-performing short: a new picture every 1.2-1.4 s). Set
  "tight": true and "rate" "+12%" to "+16%"; 3-9 words per line, one idea per shot, 20-30 shots; give any line over
  about 4 words a second framing with "cuts" (at 0.5: a close-up, a high angle, a low angle). Never two shots in a row
  with the same framing, and change the background often (different spots, a second set). Escalate: a quick run of
  examples ("Not my teacher. Not the bus driver.") beats one long sentence. Mix narration with a few short
  spoken lines from the characters ("speaker", each speaking character with their own "voice"). Plain words for TTS,
  no symbols or emoji.
- Places come from the set kits in the schema ("sets", built automatically): 1-2 sets, characters at named spots.
  Every character gets an "avatar" from the listed catalog names and a "start" spot. 2-4 characters. Dress them in
  the 3D clothing ("top"/"jacket"/"bottom"): it reads as modern Roblox; give each character a distinct colour.
- Faces are the main acting tool: give each character in "cast" a face whenever their mood changes. Move people with
  "at"/"walk", and keep anyone who isn't in a shot out of the camera's line (another spot, or "hidden").
- Use only the faces, poses, effects, camera moves, camera keys and sfx in the schema below. No kit props or "models".
{_roblox_models()}
- Frame for a vertical 9:16 phone screen: one subject per shot (two only side by side). Fill the frame: the subject
  takes up most of its height (character dist 4-7, never small in a wide empty view), including shot 1. Give every
  emotional beat a face close-up (dist 4-5). At most one wide shot, and not the first.
- Sound sells the picture: an "sfx" on nearly every shot, timed to what is seen (see the schema's list).
- Include "engine": "roblox", "title", "format": "{fmt}", "seed", "voice" (an upbeat narrator such as
  "en-US-BrianNeural" or "en-US-AndrewNeural"), "rate" ("+12%" to "+16%"), "tight": true, "ambient" ("bright" for daytime),
  "lighting", "sets", "characters" (each with "note", "studio" and "avatar"), and "shots" with ids s01, s02, ...
  (each with "location", "note", "cast", "camera").

SCHEMA:
{_schema("roblox")}

EXAMPLE roblox story.json (structure and level of detail only; do not reuse its topic):
{ROBLOX_EXAMPLE.read_text(encoding="utf-8")}

Reply with the new story.json object only."""


def build_prompt_drama(idea: str, fmt: str = "drama", seconds: int | None = None) -> str:
    if fmt != "drama":
        raise ValueError(f"the drama engine writes the 'drama' format, not {fmt}")
    length = (_length_rule("narrated_story", seconds) if seconds else
              "LENGTH: as long as the drama needs to land its twist and no longer: every shot moves it forward. "
              f"Usually 30-60 seconds, 10-18 shots. (Speech runs about {validate.WORDS_PER_SEC} words per second.)")
    return f"""Write a new story.json for this idea, for the DRAMA engine (photoreal AI pictures).

IDEA: {idea}

FORMAT: drama ({FORMATS['drama']})
{length}

Rules:
- Fully original writing, characters and situations. Do not copy any existing creator, story, show or film, and no
  real or famous people or brands.
- A diverse cast: give each character their own heritage and country (vary them across stories: Nigeria, Kenya,
  India, the Philippines, Mexico, Ireland, Korea, Brazil, Lebanon, Jamaica, ...), a matching English accent voice,
  and a fixed detailed "look". Write people as individuals with real motives, never as stereotypes.
- Shot 1's line is the hook: under 14 words, lands the conflict (betrayal, secret, humiliation, mystery).
- Build tension shot by shot and pay it off in the last shot with a twist that recolours the story, or a
  cliffhanger line.
- Lines are SPOKEN: narration in the lead's inner voice (no speaker) mixed with dialogue (speaker = the character).
  3-16 words per line, plain words, no symbols, emoji or stage directions in the line.
- Shoot it like TV, not a slideshow of portraits (see "TV coverage" in the schema): open each new place with a wide
  or medium establishing shot; vary framing every cut (close, over_shoulder, two_shot, insert, wide); show what
  people DO (walking in, standing up, putting something down), not only faces; cover dialogue as shot/reverse-shot
  and use "react" so the listener's face appears while the line plays; inserts of key objects; 1.5-4 s per shot
  (split long speeches into several shots); "handheld" camera for tense moments; "ambient": "tension".
- Pictures: 0-2 people per picture. Readable text only where the story needs it (a receipt, a note, a phone message):
  put the exact words in the shot's "text" (max 6 words, no dashes); never signs or screens otherwise. Use only
  the shot kinds, camera moves and sfx in the schema below.
- Mark the 1-2 most spectacular shots (the hook and the climax: big motion or a reveal) with "flow": true; the user
  makes those few in Google Flow by hand. Every other shot must work without Flow.
- A character whose name isn't said the way it is spelled (Siobhan, Niamh, Saoirse, Xochitl, Nguyen) gets a "say"
  spelling of its sound ("Shiv-awn"); Google Flow's voice mispronounces such names otherwise.
- Include "engine": "drama", "title", "format": "drama", "seed", "voice" (the narrator, usually the lead's voice),
  "rate", "ambient", "look", "characters" (each with "name", "look", "voice"), "locations", and "shots" with ids
  s01, s02, ... (each with "line", "location", "shot", "cast", "camera"; "speaker" on dialogue lines; "image" when
  the picture needs more than the cast).

SCHEMA:
{_schema("drama")}

EXAMPLE drama story.json (structure and level of detail only; do not reuse its topic, names or cast):
{DRAMA_EXAMPLE.read_text(encoding="utf-8")}

Reply with the new story.json object only."""


def build_prompt_real(idea: str, seconds: int | None = None) -> str:
    """Blender explainer in the realistic mid-poly style (docs/real-story-schema.md)."""
    return f"""Write a new story.json for this idea.

IDEA: {idea}

FORMAT: explainer in the REAL style: a "how it works" explainer shown with realistic mid-poly 3D scenes (textured
ground, real sky, smooth props) where things drop, pop, slide, grow, fall and glow on cue, one-word captions, no
text in the scene. Fast: a new picture every ~2 seconds.
{_length_rule("explainer", seconds)}

Rules:
- Fully original writing and situations. Do not copy any existing creator, story, show or game.
- Shot 1's line is the hook: under 8 words, makes the viewer need the answer (question, bold claim or strange fact).
- Build a curiosity loop: each shot adds one concrete visual step; escalate; pay it off in the last shot with a short,
  satisfying line (a practical takeaway, a reveal or a "so that's why").
- Facts must be correct and simple; never invent numbers.
- Lines are 4-12 words, spoken by a TTS narrator: plain words, no symbols or emoji (write "CO2" as CO2, numbers as
  words). A long sentence may run across two or three shots, each with its own picture.
- Show, don't label: never use "label" props or any text in the scene. Turn numbers and ideas into objects and
  motion (towers of cubes, plots that glow, a balance scale, gas puffing out, things falling).
- Every number the narrator says also appears on screen as an overlay (not part of the scene): shot "stats" (a
  number card pinned to the prop that shows it, "on" = the spoken number word) or, for a comparison of 2-4
  values, a "chart". Same values as the line, short labels (max ~20 characters), 1-3 cards per shot. Give the
  prop an "id" so the card can point at it.
- Make the IMPACT obvious, not just the number: "tone" bad (red) or good (green) on every card; "means" = a short
  plain-language meaning (max ~28 characters) that lands after the count: a well-established, correct equivalent
  or contrast ("but only 18% of our calories", "CO2 lingers for centuries"), never a made-up figure; or "vs" =
  the "at" of another card in the shot, which prints a computed ratio ("60x less than beef"). Charts: "delta": true
  shows the change from the first bar to the highlighted one as a badge, "insight" = one short takeaway line.
- Something enters or changes in every shot ("moves", gas, co2 build, algae), timed to the word that names it, with
  a matching sfx. Mark 1-2 "keywords" per shot.
- Use only the sets, props, moves, camera fields and sfx in the schema below. Every string camera target must be the
  id of a prop in that same shot (or "table" in a room set). Frame one subject tight for the 9:16 screen.
- No clipping: things that sit on something rest exactly on its top surface (table top z = 0.78); props keep
  clearance from each other. Blender checks this on every stills run.
- Include "style": "real", "title", "format": "explainer", "seed", "voice": "en-US-AndrewNeural", "rate" ("+8%" to
  "+12%"), "tight": true, "ambient", "characters": {{}}, and "shots" with ids s01, s02, ...

SCHEMA:
{_schema("blender", real=True)}

EXAMPLE story.json of a good real-style explainer (structure, pacing and level of detail only; do not reuse its topic):
{REAL_EXAMPLE.read_text(encoding="utf-8")}

Reply with the new story.json object only."""


def build_prompt(idea: str, fmt: str, seconds: int | None = None, engine: str = "blender",
                 language: str = "en", style: str = "real") -> str:
    """The writer prompt for any engine; a non-English story gets the language rules (sm/languages.py) added.
    Blender explainers use the real style unless style="blocky"."""
    prompt = build_prompt_real(idea, seconds) if is_real(engine, fmt, style) else _engine_prompt(idea, fmt, seconds,
                                                                                                engine)
    rule = languages.writer_rule(language)
    if not rule:
        return prompt
    tail = "Reply with the new story.json object only."
    return prompt[: prompt.rindex(tail)] + rule.strip() + "\n\n" + tail


def _engine_prompt(idea: str, fmt: str, seconds: int | None, engine: str) -> str:
    if engine == "drama":
        return build_prompt_drama(idea, fmt, seconds)
    if engine == "roblox":
        return build_prompt_roblox(idea, fmt, seconds)
    example =(ROOT / "stories" / EXAMPLES.get(fmt, "last-lamp") / "story.json").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    return f"""Write a new story.json for this idea.

IDEA: {idea}

FORMAT: {fmt} ({FORMATS.get(fmt, '')})
{_length_rule(fmt, seconds)}

Rules:
- Fully original writing, characters and situations. Do not copy any existing creator, story, show or game.
- Shot 1's line is the hook: under 14 words, makes the viewer need the answer (question, bold claim or strange fact).
- Build a curiosity loop and pay it off in the last shot (twist, reveal or satisfying "so that's why").
- Facts in explainers must be correct and simple; never invent numbers.
- One idea per shot, 6-16 words per line. Lines are spoken by a TTS narrator: plain words, no symbols or emoji.
- Use only the sets, props, poses, faces, camera moves and sfx in the schema below. Every string camera target must be
  the id of a prop or cast member in that same shot (or hero_door/hero_window on a street with hero_house).
- Frame for a vertical 9:16 phone screen (see the framing rule in the schema). Keep the subject centred, labels
  above or below it, and the bottom third clear for captions.
- Make it look high effort, not like generic placeholder shapes: declare the 2-{story_models.MAX_MODELS} hero
  objects or characters the viewer must recognise in "models" (see "Story models" in the schema): a real tractor,
  fish, sack, machine or person instead of cones and boxes standing in for them. Each takes ~12 minutes to
  generate, so pick the ones that matter most and reuse them across shots (turn, tint, height). Keep kit
  primitives for diagram parts (arrows, labels, flows, cutaways, water, ground).
- No clipping: objects must not cut into each other. Leave clearance (a model is roughly as wide as it is tall
  unless described otherwise); things that sit on something rest exactly on its top surface; things inside water
  or a cutaway stay clear of its walls, floor and top. Blender checks this on every stills run.
- Include "title", "format": "{fmt}", "seed", "voice": "en-US-AndrewNeural", "rate", "ambient", "characters" (may be
  empty for explainers), optional "groups", optional "models", and "shots" with ids s01, s02, ...

SCHEMA (README):
{readme}

CUSTOM MODELS available in the model library (use them when they fit the idea; never invent model names):
{models.describe_for_writer()}

EXAMPLE story.json of a good {fmt} (structure and level of detail only; do not reuse its topic):
{example}

Reply with the new story.json object only."""


def write_story(idea: str, fmt: str = "explainer", seconds: int | None = None, log=print,
                engine: str = "blender", language: str = "en", style: str = "real",
                script: dict | None = None) -> tuple[Path, dict, list[str]]:
    """Returns (story_dir, story, warnings). Raises on failure. Never overwrites an existing story.
    seconds=None lets the script decide its own length. engine = a key of sm/engines.ENGINES,
    language = a key of sm/languages.LANGUAGES, style = a key of STYLES (Blender explainers only)."""
    engines.get(engine)
    if language not in languages.LANGUAGES:
        raise ValueError(f"unknown language '{language}' (have {sorted(languages.LANGUAGES)})")
    real = is_real(engine, fmt, style)

    def stamp(s: dict) -> dict:                    # validation, voice and rendering key off these
        if engine != "blender":
            s["engine"] = engine
        if language != "en":
            s["language"] = language
        if real:
            s["style"] = "real"
        return s

    if engine == "roblox" and fmt == "narrated_story":      # story first, then a hard edit, then the shots
        script = script or write_script(idea, seconds, language, log)
        log("turning it into shots (final pass)...")
        prompt = build_prompt_roblox_board(script, idea)
    else:
        script = None
        log("asking Claude for a script...")
        prompt = build_prompt(idea, fmt, seconds, engine, language, style)

    def check(s: dict) -> tuple[list[str], list[str]]:
        errs, warns = validate.check(s)
        if script and not script_kept(script, s):
            errs.append("the shots' lines don't match the script word for word. The lines, in order, must be: " +
                        " ".join(x["text"] for x in script["lines"]))
        return errs, warns

    story = stamp(_extract_json(_claude(prompt, 1800 if script else 600)))
    errors, warnings = check(story)
    if errors:
        log(f"{len(errors)} schema problems, asking Claude to fix them...")
        fix = ("This story.json has problems:\n- " + "\n- ".join(errors) +
               "\n\nFix them using only what the schema allows and reply with the full corrected JSON only.\n\n"
               f"SCHEMA{' (README)' if engine == 'blender' and not real else ''}:\n{_schema(engine, real)}\n"
               f"{languages.writer_rule(language)}\nJSON:\n{json.dumps(story, ensure_ascii=False)}")
        story = stamp(_extract_json(_claude(fix, 1800 if script else 600)))
        errors, warnings = check(story)
        if errors:
            raise ValueError("Claude's script still has problems:\n" + "\n".join(errors))
    story.setdefault("idea", idea)
    base = slugify(story.get("title", idea))
    d, n = ROOT / "stories" / base, 2
    while d.exists():
        d, n = ROOT / "stories" / f"{base}-{n}", n + 1
    d.mkdir(parents=True)
    (d / "story.json").write_text(json.dumps(story, indent=1, ensure_ascii=False), encoding="utf-8")
    if script:
        (d / "script.md").write_text(script_markdown(script), encoding="utf-8")
    log(f"saved {d / 'story.json'}")
    return d, story, warnings
