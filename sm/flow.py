"""Google Flow, by hand: prepare shots for Flow (Veo) in the browser and bring the downloaded clips back.

Flow has no API, and driving its website from a script would be fragile and against its terms, so the user makes the
clips in Flow ("Frames to Video": start picture + prompt) with their own free/plan credits, and this module does the
rest: a Veo-style prompt per shot (framing, acting, the spoken line in quotes, 9:16, no subtitles), the start picture,
and import of the clip they download. An imported clip REPLACES that shot's picture/talking clip:
  - video: its frames, scaled/cropped to 9:16 (sm/drama_render.py)
  - audio: when the shot has a speaker, Veo's own voice replaces our TTS line (the lips were made for it), and the
    captions are re-timed to it (sm/voice.py); narration shots keep our narrator.
Clips live in stories/<name>/build/flow/<shot>.mp4 (kept by cleanup.trim; Discard deletes them with the story).
The review page's "🎬 Flow" tab is the front end.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

FRAMING = {"close": "Close-up on the face", "medium": "Medium shot, waist up", "two_shot": "Medium two-shot",
           "over_shoulder": "Over-the-shoulder shot", "wide": "Wide shot", "insert": "Extreme close-up detail shot",
           "establishing": "Wide establishing shot of the location, no people"}


def flow_dir(story_dir: Path) -> Path:
    return story_dir / "build" / "flow"


def clip_for(story_dir: Path, shot_id: str) -> Path | None:
    p = flow_dir(story_dir) / f"{shot_id}.mp4"
    return p if p.exists() else None


def uses_flow_audio(story: dict, shot: dict, story_dir: Path) -> bool:
    """Veo's voice replaces our TTS when the shot has a speaker and a Flow clip with sound."""
    clip = clip_for(story_dir, shot["id"])
    return bool(clip and shot.get("speaker") and story.get("flow_audio", True) and has_audio(clip))


def has_audio(clip: Path) -> bool:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                          "-of", "csv=p=0", str(clip)], capture_output=True, text=True).stdout.strip()
    return bool(out)


def duration(clip: Path) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                 str(clip)], capture_output=True, text=True, check=True).stdout.strip())


def _clean(t) -> str:
    return " ".join(str(t or "").split()).strip().rstrip(".")


def veo_prompt(story: dict, shot: dict) -> str:
    """A prompt to paste into Flow for this shot (with its start picture)."""
    chars = story.get("characters") or {}
    locs = story.get("locations") or {}
    parts = [f"Vertical 9:16 raw live-action footage, realistic, natural light, on-set sound only. "
             f"{FRAMING.get(shot.get('shot', 'medium'), 'Medium shot')}"]
    if shot.get("image"):
        parts.append(_clean(shot["image"]))
    cast = shot.get("cast") or []
    for c in cast:
        ch = chars.get(c.get("who"), {})
        bit = _clean(ch.get("look"))
        if len(cast) > 1:                      # ep1 s05: "Mauro says" with two unnamed men -> the wrong one talked
            bit = f"{ch.get('name') or c.get('who')}: {bit}"
        if c.get("expression"):
            bit += f", {_clean(c['expression'])}"
        if c.get("action"):
            bit += f", {_clean(c['action'])}"
        parts.append(bit)
    if shot.get("location") in locs:
        parts.append("Setting: " + _clean(locs[shot["location"]]))
    spk = shot.get("speaker")
    if spk:
        ch = chars.get(spk, {})
        who = ch.get("name") or spk
        lang = " in Spanish" if story.get("language") == "es" else ""
        others = [chars.get(c.get("who"), {}).get("name") or c.get("who") for c in shot.get("cast") or []
                  if c.get("who") != spk]
        # Veo improvises a reply when two people are in frame (s03 test: an unscripted line that contradicted the
        # next shot), says unusual names wrong ("Siobhan" came out like "Simon") and lets props drift once the line
        # is over (glasses duplicated). Pin all three down, and keep the after-line part short and silent so the
        # clip can be cut right after the line (import_clip trims what is left).
        if shot.get("voiceover") and spk in [c.get("who") for c in shot.get("cast") or []]:
            # inner voice over the speaker's own face: her lips stay closed (a narrated close-up, not a spoken line)
            parts.append(f"{who} stays silent with {_poss(ch)} lips closed and never speaks aloud; only {_poss(ch)} "
                         f"quiet inner voice is heard{lang} over the picture, saying exactly this one line and "
                         f"nothing else: {_spoken(shot['line'], chars)}")
        elif spk in [c.get("who") for c in shot.get("cast") or []] or not shot.get("cast") and not shot.get("image"):
            parts.append(f"{who} talks{lang} in a plain, natural conversational speaking voice and says exactly "
                         f"this one line and nothing else: {_spoken(shot['line'], chars)}")
        else:                                  # off-screen voice: don't let Veo add the speaker to the picture
            parts.append(f"{who} is off screen and never appears; only {_poss(ch)} plain talking voice is heard{lang}, "
                         f"saying exactly this one line and nothing else: {_spoken(shot['line'], chars)}")
        if others:
            s = "s" if len(others) == 1 else ""
            parts.append(f"{' and '.join(others)} only listen{s} and react{s} with their face, "
                         f"silently; nobody else speaks or makes a sound")
        parts.append("The line starts within the first second; after it, everyone holds still in silence")
    else:
        parts.append("Nobody speaks; quiet natural room sound only")
    parts.append("Every face, hairstyle, outfit and object stays exactly as in the start frame; nothing appears, "
                 "disappears or duplicates")
    if shot.get("motion"):                     # all-video episodes: what moves in this clip
        parts.append(_clean(shot["motion"]))
    sync = "" if (shot.get("voiceover") or not (shot.get("speaker") in [c.get("who") for c in cast])) \
        else ", accurate lip sync"             # inner-voice / off-screen shots have no moving lips to sync
    parts.append(f"Subtle natural camera movement, believable acting{sync}. "
                 "No subtitles, no captions, no text on screen")
    # el-sepulturero-ep1 s03/s04: Veo added a film score and the line came out SUNG, even with "no music" at the end,
    # and a longer ban ("no song, no singing, ...") didn't help s03: naming music seems to invite it, and "short
    # drama" reads as a film with a score. So: raw footage, a plain talking voice, and the audio described as what
    # IS heard (shot `sound`, else the room), with one short "no score".
    sound = _clean(shot.get("sound")) or "the quiet natural sound of the room"
    voice = "the spoken line and " if spk else ""
    parts.append(f"Audio: live on-set sound only: {voice}{sound}; silence underneath, no score")
    # ep1 s05: the quoted line came back as burned-in gibberish subtitles ("no subtitles" was ignored); Veo is known to
    # caption quoted dialogue, so the line follows a colon without quotes (and no stray "." after its own ? or !).
    return re.sub(r"([?!.])\. ", r"\1 ", ". ".join(p for p in parts if p) + ".")


def _poss(ch: dict) -> str:
    """her / his / their for a character: optional `gender` ("f"/"m"), else guessed from the `look` text."""
    g = (ch.get("gender") or "").lower()[:1]
    look = (ch.get("look") or "").lower()
    if g == "f" or (not g and re.search(r"\b(woman|girl|lady)\b", look)):
        return "her"
    if g == "m" or (not g and re.search(r"\b(man|boy|guy)\b", look)):
        return "his"
    return "their"


def _spoken(line: str, chars: dict) -> str:
    """The line as Veo should SAY it: names with a character `say` spelling (e.g. Siobhan -> Shiv-awn) swapped in.
    Only the prompt changes; captions keep the script's spelling."""
    for ch in chars.values():
        if ch.get("say") and ch.get("name"):
            line = re.sub(rf"\b{re.escape(ch['name'])}\b", ch["say"], line)
    return line


LANG_NAMES = {"en": "English", "es": "Spanish"}
_REF_RANK = {"close": 0, "medium": 1, "over_shoulder": 2, "wide": 3}


def flow_characters(story: dict) -> list[str]:
    """Characters seen or heard in a Flow-clip shot (needs a Flow character so every clip shows the same person)."""
    from sm import drama_render as dr
    out: list[str] = []
    for s in story.get("shots", []):
        if not (dr.is_talking(s) or s.get("flow")):
            continue
        for who in [c.get("who") for c in s.get("cast") or []] + [s.get("speaker")]:
            if who and who in (story.get("characters") or {}) and who not in out:
                out.append(who)
    return out


def character_refs(story: dict, story_dir: Path, who: str, n: int = 3) -> list[Path]:
    """Reference pictures for a Flow character: shots with ONLY this person in frame, the character's most-used
    (locked) seed first, one close-up and one waist-up before more of the same. A character `flow_refs`
    (shot ids) picks them by hand instead."""
    chosen = ((story.get("characters") or {}).get(who) or {}).get("flow_refs")
    if chosen:
        return [p for p in (start_picture(story_dir, sid) for sid in chosen) if p][:n]
    solo =[s for s in story.get("shots", []) if [c.get("who") for c in s.get("cast") or []] == [who]
            and s.get("shot", "medium") in _REF_RANK and start_picture(story_dir, s["id"])]
    seeds = [s.get("seed") for s in solo if s.get("seed") is not None]
    locked = max(set(seeds), key=seeds.count) if seeds else None
    solo.sort(key=lambda s: (s.get("seed") != locked, _REF_RANK[s.get("shot", "medium")]))
    picked, kinds = [], set()
    for s in solo:                              # first pass: one per framing
        if s.get("shot", "medium") not in kinds:
            picked.append(s)
            kinds.add(s.get("shot", "medium"))
    picked += [s for s in solo if s not in picked]
    return [start_picture(story_dir, s["id"]) for s in picked[:n]]


def character_prompt(story: dict, who: str) -> str:
    """Description to paste when creating the character in Flow: the fixed look plus how they sound
    (a character `flow_voice` overrides the default 'Speaks <language> with a natural <nationality> accent')."""
    ch = (story.get("characters") or {}).get(who, {})
    look = _clean(ch.get("look"))
    voice = _clean(ch.get("flow_voice"))
    if not voice:
        lang = LANG_NAMES.get(story.get("language", "en"), "English")
        m = re.match(r"an? ([A-Z]\w+) (man|woman|boy|girl)\b", look)
        voice = f"Speaks {lang}" + (f" with a natural {m.group(1)} accent" if m and m.group(1) != lang else "")
    return f"{ch.get('name') or who}: {look[:1].upper() + look[1:]}. {voice}."


def character_acting(story: dict, who: str) -> str:
    """Text for Flow's optional character info panel: how the person behaves, moves and sounds (character
    `acting`). Empty when the story has none."""
    acting = _clean(((story.get("characters") or {}).get(who) or {}).get("acting"))
    return acting + "." if acting else ""


def start_picture(story_dir: Path, shot_id: str) -> Path | None:
    """The shot's full-size picture (drama: build/images), else its still."""
    for p in (story_dir / "build" / "images" / f"{shot_id}.png", story_dir / "build" / "stills" / f"{shot_id}.jpg"):
        if p.exists():
            return p
    return None


def import_clip(story_dir: Path, shot_id: str, data: bytes | Path) -> Path:
    """Store a clip downloaded from Flow for this shot (replaces an earlier one)."""
    d = flow_dir(story_dir)
    d.mkdir(parents=True, exist_ok=True)
    dest = d / f"{shot_id}.mp4"
    tmp = d / f"{shot_id}.incoming"
    if isinstance(data, Path):
        shutil.copy2(data, tmp)
    else:
        tmp.write_bytes(data)
    try:
        duration(tmp)                   # raises if it isn't a readable video
    except Exception:
        tmp.unlink(missing_ok=True)
        raise ValueError("that file isn't a readable video")
    raw = d / f"{shot_id}.raw.mp4"            # the download as it came, so a bad trim can be redone by hand
    tmp.replace(raw)
    story = json.loads((story_dir / "story.json").read_text(encoding="utf-8"))
    shot = next((s for s in story.get("shots", []) if s.get("id") == shot_id), {})
    cut = trim_span(raw, shot, story) if shot.get("speaker") else None
    if cut:
        a, b = cut
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{a:.3f}", "-to", f"{b:.3f}",
                        "-i", str(raw), "-c:v", "libx264", "-crf", "15", "-preset", "slow", "-pix_fmt", "yuv420p",
                        "-af", f"afade=t=in:d=0.05,afade=t=out:st={max(0.0, b - a - 0.08):.3f}:d=0.08",
                        "-c:a", "aac", "-b:a", "192k", "-f", "mp4", str(tmp)], check=True)
        tmp.replace(dest)
    else:
        shutil.copy2(raw, dest)
    last_import[str(dest)] = cut
    return dest


last_import: dict[str, tuple[float, float] | None] = {}   # clip path -> (start, end) kept by the last import


def trim_span(clip: Path, shot: dict, story: dict) -> tuple[float, float] | None:
    """(start, end) of the clip to keep: from ~0.7 s before the scripted line to just after it, dropping a slow
    silent start and anything said after the line (Veo likes to add a reply). None = keep the whole clip."""
    from sm import languages, voice
    if voice._whisper is None:
        from faster_whisper import WhisperModel
        voice._whisper = WhisperModel("base", device="cpu", compute_type="int8")
    segs, _ = voice._whisper.transcribe(str(clip), language=languages.of(story), word_timestamps=True,
                                        vad_filter=False)
    words = [w for s in segs for w in (s.words or []) if voice._letters(w.word)]
    total = len(voice._letters(shot.get("line", "")))
    if not words or not total:
        return None
    dur = duration(clip)
    # The scripted line = heard words until their letters add up to ~the script's (whisper mishears names, so
    # count loosely), then any words that follow without a real pause.
    cum, i = 0, 0
    for i, w in enumerate(words):
        cum += len(voice._letters(w.word))
        if cum >= 0.8 * total:
            break
    while (i + 1 < len(words) and words[i + 1].start - words[i].end < 0.35
           and cum + len(voice._letters(words[i + 1].word)) <= 1.25 * total):
        i += 1
        cum += len(voice._letters(words[i].word))
    start = max(0.0, words[0].start - 0.7) if words[0].start > 1.2 else 0.0
    end = dur
    if i + 1 < len(words):                     # someone keeps talking after the line: cut before it
        end = min(words[i].end + 0.3, words[i + 1].start - 0.05)
    elif dur - words[i].end > 1.5:             # a long silent tail
        end = words[i].end + 1.0
    if start < 0.05 and end > dur - 0.05:
        return None
    return round(float(start), 3), round(float(end), 3)


def remove_clip(story_dir: Path, shot_id: str) -> None:
    (flow_dir(story_dir) / f"{shot_id}.mp4").unlink(missing_ok=True)
    (flow_dir(story_dir) / f"{shot_id}.raw.mp4").unlink(missing_ok=True)


def clip_frames(clip: Path, out_dir: Path, n: int, size: tuple[int, int]) -> None:
    """Exactly n frames at 30 fps, scaled to cover `size` and centre-cropped (Flow may return 9:16 or 16:9)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("f_*.jpg"):
        old.unlink()
    w, h = size
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(clip), "-vf",
                    f"fps=30,scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
                    f"tpad=stop_mode=clone:stop_duration=10", "-frames:v", str(n), "-q:v", "2",
                    str(out_dir / "f_%04d.jpg")], check=True)


def status(story_dir: Path) -> dict:
    story = json.loads((story_dir / "story.json").read_text(encoding="utf-8"))
    return {s["id"]: bool(clip_for(story_dir, s["id"])) for s in story.get("shots", [])}
