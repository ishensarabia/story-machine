"""Post text for a finished story: title, description and hashtags per platform -> stories/<name>/post.json.

Written by Claude (`claude -p`, like the script writer) from the story's own lines, in the story's language, without
giving the twist away. The per-platform layout matches clip-machine (`src/gameplay.build_posts`), so a hand-off to
its queue can copy `posts` as is. Nothing is posted from here: the review page shows the text with copy buttons.

post.json: {"title", "post_caption", "hashtags": ["#..."], "posts": {"youtube"|"tiktok"|"instagram": {"title",
"description"}}, "written": "YYYY-MM-DD HH:MM", "edited": bool}
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from sm import languages

# always included, per engine and format (Claude adds 3-5 specific ones)
BASE_TAGS = {"roblox": ["#roblox", "#robloxstory"], "drama": ["#drama", "#minidrama"], "blender": ["#animation"]}
FORMAT_TAGS = {"explainer": ["#howitworks"], "narrated_story": ["#story"], "skit": ["#funny"]}
SYSTEM = ("You write post titles, descriptions and hashtags for short vertical videos. Reply with the JSON object "
          "only: no prose, no markdown fences.")


# YouTube "made for kids" (COPPA): our stories are made for a general/teen audience, so they're posted as NOT made for
# kids, and the post text must not target children (kid-targeting words are one of the FTC's factors).
KID_WORDS = re.compile(
    r"\b(kids?|kiddos?|children|childrens|toddlers?|preschool\w*|kindergarten|nursery|baby ?shark|"
    r"(?:kid|family|child)[- ]?friendly|for (?:little ones|boys and girls)|bedtime stor\w*|ni[ñn]os|ni[ñn]as|"
    r"infantil\w*|para peques)\b", re.I)


def audience_flags(data: dict) -> list[str]:
    """Words/hashtags in the post text that read as aimed at children (empty = fine to post as not made for kids)."""
    found = []
    for field, text in (("title", data.get("title", "")), ("description", data.get("post_caption", "")),
                        ("hashtags", " ".join(t.lstrip("#") for t in data.get("hashtags", [])))):
        for m in KID_WORDS.finditer(text):
            found.append(f"{field}: “{m.group(0)}”")
        if field == "hashtags":                    # hashtags are glued words: #kidsstory, #forkids, #cuentosparaniños
            for t in data.get("hashtags", []):
                if re.search(r"kid|child|toddler|nursery|preschool|ni[ñn]o|infantil", t, re.I) and \
                        not KID_WORDS.search(t.lstrip("#")):
                    found.append(f"hashtags: “{t}”")
    return found


def path(story_dir: Path) -> Path:
    return story_dir / "post.json"


def load(story_dir: Path) -> dict | None:
    p = path(story_dir)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def clean_tags(tags, base=()) -> list[str]:
    """'#Roblox Story', 'roblox', '#a #b' -> '#RobloxStory', '#roblox', '#a', '#b'; base tags first, no duplicates."""
    flat = []
    for t in list(base) + list(tags or []):
        t = str(t)
        flat += t.split() if t.count("#") > 1 else [t]
    out, seen = [], set()
    for t in flat:
        t = "#" + re.sub(r"\W", "", t)
        if len(t) > 1 and t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
    return out


def build_posts(title: str, caption: str, hashtags: list[str], cta: str = "") -> dict:
    """Ready-to-paste title + description per platform (same layout as clip-machine)."""
    body = "\n\n".join(x for x in (caption, cta) if x)
    tags = [t for t in hashtags if t.lower() != "#shorts"]
    short = " ".join(x for x in (title.rstrip(".!?") + ".", cta) if x)
    return {
        # YouTube shows the first 3 description hashtags above the title: specific ones first, #Shorts last
        "youtube": {"title": title[:100], "description": f"{body}\n\n{' '.join(tags[:4] + ['#Shorts'])}"},
        "tiktok": {"title": title, "description": f"{short} {caption} {' '.join(tags[:5])}"[:2200]},
        "instagram": {"title": title, "description": f"{title}\n\n{body}\n\n{' '.join(tags[:5])}"},
    }


def base_tags(story: dict) -> list[str]:
    return BASE_TAGS.get(story.get("engine", "blender"), []) + FORMAT_TAGS.get(story.get("format", ""), [])


def build_prompt(story: dict) -> str:
    lang = languages.LANGUAGES[languages.of(story)]["name"]
    lines = "\n".join(f"- {s.get('line', '')}" for s in story.get("shots", []))
    last = (story.get("shots") or [{}])[-1].get("line", "")
    ending = ("End with a question that invites comments." if story.get("format") == "explainer" else
              f"If the last line ({last!r}) leaves the story open, end with a line that invites comments or "
              f"promises part 2; otherwise end with a question that invites comments.")
    return f"""Write the post text for this vertical short (YouTube Shorts, TikTok, Instagram Reels).

STORY TITLE: {story.get('title', '')}
FORMAT: {story.get('format', '')}   ENGINE: {story.get('engine', 'blender')}
IDEA: {story.get('idea', '')}
NARRATION, shot by shot:
{lines}

Rules:
- Write everything in {lang}.
- "title": max 70 characters, curiosity-driven, makes people need to watch; it may restate the hook. Never give away
  the twist or ending. No hashtags, no emoji, no false claims. If the first line is an "In this town/world, ..." rule,
  the title starts with that rule ("In This Town, You Float When You're Happy"): it's what people search for.
- "post_caption": 1-2 short sentences for the description that tease the mystery without spoiling it. {ending}
  No hashtags in it.
- "hashtags": 3-5 specific hashtags people really search for this kind of video (topic, genre, mood). Leave out
  {', '.join(base_tags(story) + ['#shorts'])} (added automatically).
- Original wording; don't name other creators, shows or games.
- The video is for a general/teen audience and is posted as NOT made for kids: never address or target children
  (no "kids", "for kids", "family friendly", #kids, #forkids or similar, in any language).

Reply with JSON only: {{"title": "...", "post_caption": "...", "hashtags": ["#...", "#..."]}}"""


def save(story_dir: Path, title: str, caption: str, hashtags, edited: bool = False, cta: str = "") -> dict:
    story = json.loads((story_dir / "story.json").read_text(encoding="utf-8"))
    # engine tags first, then the specific ones, broad format tags last (YouTube only shows the first few)
    eng = BASE_TAGS.get(story.get("engine", "blender"), [])
    tags = clean_tags(list(hashtags if not isinstance(hashtags, str) else hashtags.split())
                      + FORMAT_TAGS.get(story.get("format", ""), []), eng)
    data = {"title": title.strip(), "post_caption": caption.strip(), "hashtags": tags,
            "posts": build_posts(title.strip(), caption.strip(), tags, cta),
            "written": time.strftime("%Y-%m-%d %H:%M"), "edited": edited}
    path(story_dir).write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    return data


def write(story_dir: Path, log=print) -> dict:
    """Ask Claude for title/caption/hashtags and save post.json (overwrites)."""
    from sm import writer
    story = json.loads((story_dir / "story.json").read_text(encoding="utf-8"))
    log("asking Claude for the post text...")
    out = writer._extract_json(writer._claude(build_prompt(story), timeout=300, system=SYSTEM))
    if not out.get("title") or not out.get("post_caption"):
        raise ValueError(f"Claude's post text is missing a title or caption: {out}")
    data = save(story_dir, out["title"], out["post_caption"], out.get("hashtags", []))
    log(f"post text saved: {data['title']}")
    return data
