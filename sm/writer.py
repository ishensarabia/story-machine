"""Idea -> stories/<slug>/story.json, written by Claude through the logged-in Claude Code CLI (`claude -p`),
so no API key is needed. The result is checked with sm.validate; on errors Claude gets one repair pass."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

from sm import models, story_models, validate

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = {"explainer": "water-tower", "narrated_story": "last-lamp", "skit": "last-lamp"}
FORMATS = {
    "explainer": "a 'how it works' explainer: void set, explainer kit (gears, pipes, arrows, labels, cutaways), "
                 "one idea per shot, labels pop in as the narrator names things, ambient 'bright'",
    "narrated_story": "a calm first-person narrated story with a twist: street/room sets, posed characters, "
                      "slow camera pushes, ambient 'night' or 'room', a sting or ding on the payoff",
    "skit": "a short funny skit: 2-3 characters, quick shots, expressive poses and faces, a punchline at the end",
}
SYSTEM = ("You write story.json files for an automated short-video pipeline. Reply with the JSON object only: "
          "no prose, no markdown fences.")
# Engines: "blender" (default, everything above) or "roblox" (docs/roblox-story-schema.md: real Roblox avatars filmed in
# Studio; sets and avatars are built by hand, so only story formats with characters)
ENGINES = {"blender": "blocky 3D built automatically in Blender (all formats)",
           "roblox": "real Roblox avatars filmed in Roblox Studio (set and avatars are built in Studio first)"}
ROBLOX_FORMATS = ("narrated_story", "skit")
ROBLOX_SCHEMA = ROOT / "docs" / "roblox-story-schema.md"
ROBLOX_EXAMPLE = ROOT / "stories" / "roblox-test" / "story.json"


def formats_for(engine: str) -> list[str]:
    return list(ROBLOX_FORMATS) if engine == "roblox" else list(FORMATS)


def _schema(engine: str) -> str:
    """The schema text the writer and its repair pass follow."""
    if engine == "roblox":
        return (f"{ROBLOX_SCHEMA.read_text(encoding='utf-8')}\n\nShared parts (narration, voice, ambient, sfx) from "
                f"README:\n{(ROOT / 'README.md').read_text(encoding='utf-8')}")
    return (ROOT / "README.md").read_text(encoding="utf-8")


def _claude(prompt: str, timeout: int = 600) -> str:
    exe = shutil.which("claude")
    if not exe:
        raise RuntimeError("the `claude` CLI is not on PATH (install Claude Code and log in once)")
    r = subprocess.run([exe, "-p", "--output-format", "json", "--tools", "", "--no-session-persistence",
                        "--system-prompt", SYSTEM], input=prompt, capture_output=True, text=True,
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
- Shot 1's line is the hook: under 14 words, makes the viewer need the answer (question, bold claim or strange fact).
- Build a curiosity loop and pay it off in the last shot (twist, reveal or punchline).
- One idea per shot, 6-16 words per line. Lines are spoken by a TTS narrator: plain words, no symbols or emoji.
- The set and avatars are built by hand in Roblox Studio from your descriptions, so keep production small: 1-4
  characters, 1-2 locations in "scene", described concretely (layout, key objects, light, where everyone is).
  Name every object a camera aims at as a part in the description, e.g. "a lit window (part LitWindow)", and target
  it as "SM_Set/LitWindow".
- Faces are the main acting tool: give each character in "cast" a face whenever their mood changes. Poses only from
  the list; leave "pose" out to keep the pose a character was built in.
- Use only the faces, poses, camera moves, camera keys and sfx in the schema below. No kit sets, props or "models".
- Frame for a vertical 9:16 phone screen: one subject per shot, close-ups for emotion, at most one wide shot; reveal
  something far away with "fov_end", never by pushing through walls.
- Include "engine": "roblox", "title", "format": "{fmt}", "seed", "voice": "en-US-AndrewNeural", "rate", "ambient",
  "characters" (each with "note" and "studio"), "scene", and "shots" with ids s01, s02, ... (each with "location",
  "note", "cast", "camera").

SCHEMA:
{_schema("roblox")}

EXAMPLE roblox story.json (structure and level of detail only; do not reuse its topic):
{ROBLOX_EXAMPLE.read_text(encoding="utf-8")}

Reply with the new story.json object only."""


def build_prompt(idea: str, fmt: str, seconds: int | None = None, engine: str = "blender") -> str:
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
                engine: str = "blender") -> tuple[Path, dict, list[str]]:
    """Returns (story_dir, story, warnings). Raises on failure. Never overwrites an existing story.
    seconds=None lets the script decide its own length. engine="roblox" writes for the Roblox Studio backend."""
    log("asking Claude for a script...")
    story = _extract_json(_claude(build_prompt(idea, fmt, seconds, engine)))
    if engine == "roblox":
        story["engine"] = "roblox"                 # validation and rendering key off this
    errors, warnings = validate.check(story)
    if errors:
        log(f"{len(errors)} schema problems, asking Claude to fix them...")
        fix = ("This story.json has problems:\n- " + "\n- ".join(errors) +
               "\n\nFix them using only what the schema allows and reply with the full corrected JSON only.\n\n"
               f"SCHEMA{'' if engine == 'roblox' else ' (README)'}:\n{_schema(engine)}\n\nJSON:\n{json.dumps(story)}")
        story = _extract_json(_claude(fix))
        if engine == "roblox":
            story["engine"] = "roblox"
        errors, warnings = validate.check(story)
        if errors:
            raise ValueError("Claude's script still has problems:\n" + "\n".join(errors))
    story.setdefault("idea", idea)
    base = slugify(story.get("title", idea))
    d, n = ROOT / "stories" / base, 2
    while d.exists():
        d, n = ROOT / "stories" / f"{base}-{n}", n + 1
    d.mkdir(parents=True)
    (d / "story.json").write_text(json.dumps(story, indent=1), encoding="utf-8")
    log(f"saved {d / 'story.json'}")
    return d, story, warnings
