"""Narration: one TTS clip per shot (free Microsoft neural voices via edge-tts), exact word timings,
and the timeline every other stage follows (shot length = its narration + a short hold).

Voices: the story's `voice`/`rate` read every line, unless a shot names a `speaker` (a character key) whose character
has its own `voice` (and optional `rate`): dialogue then switches voices line by line (any engine)."""
import asyncio
import json
import math
import subprocess
import time
from pathlib import Path

import aiohttp
import edge_tts

from sm import languages

FPS = 30
LEAD = 0.12      # silence before the line starts (not on shot 1: the hook starts instantly)
HOLD = 0.45      # silence after the line before the cut
MIN_DUR = 1.8
TIGHT_TAIL = 0.15   # story "tight": s kept after the last word (story "tail" overrides it)


async def _synth(text: str, voice: str, rate: str, mp3: Path) -> None:
    # edge-tts' WordBoundary mode currently returns no audio, so timings come from whisper instead.
    comm = edge_tts.Communicate(text, voice, rate=rate)
    with open(mp3, "wb") as f:
        async for ch in comm.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])


_whisper = None


def _letters(s: str) -> str:
    return "".join(c for c in s.lower() if c.isalnum())


def word_timings(mp3: Path, text: str, language: str = "en") -> list[dict]:
    """Time the SCRIPT's words (exact spelling) using whisper's word timestamps. Each script word is
    mapped by its letter position onto whisper's letter timeline, so small mishearings don't matter."""
    global _whisper
    if _whisper is None:
        from faster_whisper import WhisperModel
        _whisper = WhisperModel("base", device="cpu", compute_type="int8")   # ~140MB, already cached
    segs, _ = _whisper.transcribe(str(mp3), language=language, word_timestamps=True, vad_filter=False)
    heard = [w for s in segs for w in (s.words or [])]
    timeline = []                                   # one (time) per heard letter
    for w in heard:
        n = len(_letters(w.word)) or 1
        timeline += [w.start + (w.end - w.start) * k / n for k in range(n)]
    ends = [w.end for w in heard]
    tokens = text.split()
    total = sum(len(_letters(t)) for t in tokens) or 1
    if not timeline:
        dur = media_duration(mp3)
        timeline, ends = [dur * k / total for k in range(total)], [dur]
    out, pos = [], 0
    for t in tokens:
        n = len(_letters(t))
        if not n:
            continue
        a = timeline[min(len(timeline) - 1, int(pos / total * len(timeline)))]
        b_idx = int((pos + n) / total * len(timeline))
        b = timeline[b_idx] if b_idx < len(timeline) else ends[-1]
        out.append({"word": t, "start": round(a, 3), "end": round(max(b, a + 0.08), 3)})
        pos += n
    return out


def media_duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                          str(path)], capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def shot_voice(story: dict, shot: dict) -> tuple[str, str]:
    """(voice, rate) for one shot's line: the speaking character's own voice, else the story narrator's."""
    voice, rate = story.get("voice") or languages.default_voice(story), story.get("rate", "+0%")
    who = (story.get("characters") or {}).get(shot.get("speaker") or "", {})
    if not who.get("voice"):
        return voice, rate
    return who["voice"], who.get("rate", rate)


def build_voice(story_dir: Path) -> dict:
    story = json.loads((story_dir / "story.json").read_text(encoding="utf-8"))
    vdir = story_dir / "build" / "voice"
    vdir.mkdir(parents=True, exist_ok=True)
    t, shots = 0.0, []
    from sm import flow
    for i, s in enumerate(story["shots"]):
        if flow.uses_flow_audio(story, s, story_dir):
            # A clip made in Google Flow for this shot: its lips match Veo's own voice, so that voice IS the line,
            # the shot lasts as long as the clip, and the captions are timed to it (sm/flow.py).
            clip = flow.clip_for(story_dir, s["id"])
            mp3, meta = vdir / f"{s['id']}.flow.mp3", vdir / f"{s['id']}.flow.json"
            stt = clip.stat()
            key = {"flow": [stt.st_size, int(stt.st_mtime)], "line": s["line"]}
            cached = json.loads(meta.read_text(encoding="utf-8")) if meta.exists() else None
            if mp3.exists() and cached and cached.get("key") == key:
                words = cached["words"]
            else:
                print(f"  voice {s['id']}: from the Flow clip", flush=True)
                subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(clip), "-vn",
                                "-ac", "2", "-ar", "44100", str(mp3)], check=True)
                words = word_timings(mp3, s["line"], languages.of(story))
                meta.write_text(json.dumps({"key": key, "words": words}, indent=1), encoding="utf-8")
            audio_dur = media_duration(mp3)
            frames = math.ceil(max(MIN_DUR, audio_dur) * FPS)
            shots.append({"id": s["id"], "start": round(t, 4), "dur": frames / FPS, "frames": frames, "lead": 0.0,
                          "audio": str(mp3), "audio_dur": audio_dur, "flow": True,
                          "words": [{"word": w["word"], "start": round(t + w["start"], 3),
                                     "end": round(t + w["end"], 3)} for w in words]})
            t += frames / FPS
            continue
        voice, rate = shot_voice(story, s)
        mp3, meta = vdir / f"{s['id']}.mp3", vdir / f"{s['id']}.json"
        key = {"line": s["line"], "voice": voice, "rate": rate}
        cached = json.loads(meta.read_text(encoding="utf-8")) if meta.exists() else None
        if mp3.exists() and cached and cached.get("key") == key:
            words = cached["words"]
        else:
            print(f"  voice {s['id']}: {s['line']}", flush=True)
            # The free TTS service drops requests now and then, sometimes for a minute or more:
            # back off ~2 minutes in total before giving up.
            waits = [3, 6, 12, 20, 30, 45]
            for attempt in range(len(waits) + 1):
                try:
                    asyncio.run(_synth(s["line"], voice, rate, mp3))
                    break
                except (edge_tts.exceptions.EdgeTTSException, aiohttp.ClientError, asyncio.TimeoutError) as e:
                    mp3.unlink(missing_ok=True)
                    if attempt == len(waits):
                        raise RuntimeError(
                            f"edge-tts gave no audio for shot {s['id']} after {attempt + 1} tries "
                            f"({type(e).__name__}). Microsoft's free TTS service is probably down for a "
                            f"while; rerun later (finished shots are cached).") from e
                    print(f"    TTS failed ({type(e).__name__}), retrying in {waits[attempt]}s", flush=True)
                    time.sleep(waits[attempt])
            words = word_timings(mp3, s["line"], languages.of(story))
            meta.write_text(json.dumps({"key": key, "words": words}, indent=1), encoding="utf-8")
        audio_dur = media_duration(mp3)
        lead = 0.0 if i == 0 else LEAD
        said = audio_dur
        if story.get("tight") and words:        # fast cutting: end right after the last word, not after the silence
            said = min(audio_dur, words[-1]["end"] + float(story.get("tail", TIGHT_TAIL)))
        frames = math.ceil(max(0.8 if story.get("tight") else MIN_DUR, lead + said + s.get("hold", 0 if story.get("tight") else HOLD)) * FPS)
        if s.get("stats") or s.get("chart") or s.get("title"):    # hold the picture until every number card has been read
            from sm import overlays
            probe = {"start": t, "dur": frames / FPS,
                     "words": [{"word": w["word"], "start": t + lead + w["start"], "end": t + lead + w["end"]}
                               for w in words]}
            frames = max(frames, math.ceil(overlays.min_shot_dur(s, probe) * FPS))
        dur = frames / FPS
        shots.append({"id": s["id"], "start": round(t, 4), "dur": dur, "frames": frames, "lead": lead,
                      "audio": str(mp3), "audio_dur": audio_dur,
                      "words": [{"word": w["word"], "start": round(t + lead + w["start"], 3),
                                 "end": round(t + lead + w["end"], 3)} for w in words]})
        t += dur
    tl = {"fps": FPS, "total": round(t, 3), "shots": shots}
    (story_dir / "build" / "timeline.json").write_text(json.dumps(tl, indent=1), encoding="utf-8")
    print(f"  timeline: {len(shots)} shots, {t:.1f}s total", flush=True)
    return tl
