"""Join rendered shots, mix narration + ambient bed + synthesized SFX, burn captions.

Caption styles (story `"captions"`, else the engine's default in sm/engines.py):
  words      one big word at a time, popping in (narrated shorts: blender, roblox)
  subtitles  short phrases of the spoken line, drama-style subtitles (drama)"""
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Synthesized sounds (ffmpeg aevalsrc) so nothing has to be downloaded.
# Each sound effect has several synthesized variants (expr, seconds, post-filter). Every hit picks a variant (never the
# same one twice in a row for a type) and gets its own pitch/volume jitter, so repeated thuds/pops don't sound cloned.
# Recorded sounds dropped into assets/sfx/<type>/ (wav/ogg/mp3/flac, own or CC0) join the variants automatically.
# ffmpeg bandpass: width_type=h, else w is a Q and a wide band is near silent.
SFX = {
    "knock": [("0.9*sin(2*PI*105*t)*exp(-38*t)+0.6*(random(0)*2-1)*exp(-70*t)", 0.3, "lowpass=f=900"),
              ("0.8*sin(2*PI*140*t)*exp(-45*t)+0.5*(random(0)*2-1)*exp(-90*t)", 0.25, "lowpass=f=1200")],
    "ding": [("0.5*sin(2*PI*1318*t)*exp(-3*t)+0.2*sin(2*PI*2636*t)*exp(-5*t)", 1.6, "anull"),
             ("0.45*sin(2*PI*1046.5*t)*exp(-3.5*t)+0.2*sin(2*PI*1568*t)*exp(-5*t)", 1.4, "anull"),
             ("0.4*sin(2*PI*1175*t)*exp(-6*t)+0.4*gt(t,0.12)*sin(2*PI*1568*(t-0.12))*exp(-3.5*(t-0.12))", 1.5,
              "anull")],
    "sting": [("0.45*(sin(2*PI*55*t)+0.7*sin(2*PI*58.3*t)+0.4*sin(2*PI*110*t))*min(1,t/0.5)*exp(-0.9*t)",
               3.0, "lowpass=f=1200")],
    "burp": [("0.8*sin(2*PI*(70+25*sin(2*PI*17*t))*t)*min(1,t/0.03)*(1-t/0.55)*(1+0.5*sin(2*PI*31*t))", 0.55,
              "lowpass=f=700")],
    "thud": [("1.0*sin(2*PI*60*t)*exp(-12*t)", 0.6, "lowpass=f=300"),
             ("0.9*sin(2*PI*(90*t-60*t*t))*exp(-16*t)+0.25*(random(0)*2-1)*exp(-40*t)", 0.5, "lowpass=f=450"),
             ("0.8*(sin(2*PI*48*t)+0.4*sin(2*PI*96*t))*exp(-9*t)+0.2*(random(0)*2-1)*exp(-60*t)", 0.7,
              "lowpass=f=260"),
             ("0.7*sin(2*PI*120*t)*exp(-25*t)+0.4*(random(0)*2-1)*exp(-35*t)", 0.35, "lowpass=f=800")],
    "whoosh": [("0.6*(random(0)*2-1)*sin(PI*t/0.8)", 0.8, "bandpass=f=900:width_type=h:w=600"),
               ("0.6*(random(0)*2-1)*sin(PI*t/0.6)^2", 0.6, "bandpass=f=1500:width_type=h:w=1000"),
               ("0.7*(random(0)*2-1)*sin(PI*t/1.0)^1.5", 1.0, "bandpass=f=550:width_type=h:w=450")],
    "pop": [("0.55*sin(2*PI*(520*t+2600*t*t))*exp(-22*t)", 0.22, "anull"),          # label pops in
            ("0.5*sin(2*PI*(900*t-1800*t*t))*exp(-25*t)", 0.18, "anull"),
            ("0.6*sin(2*PI*(350*t+1200*t*t))*exp(-30*t)+0.15*(random(0)*2-1)*exp(-120*t)", 0.18, "lowpass=f=3000"),
            ("0.4*sin(2*PI*880*t)*exp(-40*t)+0.4*gt(t,0.06)*sin(2*PI*1320*(t-0.06))*exp(-40*(t-0.06))", 0.25,
             "anull")],
    "tick": [("0.5*sin(2*PI*2200*t)*exp(-90*t)", 0.08, "highpass=f=800"),
             ("0.45*sin(2*PI*1700*t)*exp(-110*t)+0.2*(random(0)*2-1)*exp(-200*t)", 0.07, "highpass=f=900")],
    "roar": [("0.7*(sin(2*PI*(85*t-14*t*t))+0.5*sin(2*PI*(171*t-28*t*t))+0.7*(random(0)*2-1))"
              "*(0.65+0.35*sin(2*PI*27*t))*min(1,t/0.15)*exp(-1.5*t)", 1.8, "lowpass=f=900,highpass=f=45")],
    "boom": [("0.9*sin(2*PI*(75*t-20*t*t))*exp(-3*t)+0.5*(random(0)*2-1)*exp(-18*t)", 1.4, "lowpass=f=500"),
             ("0.9*sin(2*PI*(60*t-12*t*t))*exp(-2.5*t)+0.6*(random(0)*2-1)*exp(-10*t)", 1.6, "lowpass=f=400")],
    "riser": [("0.3*(random(0)*2-1)*(t/1.2)^2+0.2*sin(2*PI*(220*t+260*t*t))*(t/1.2)", 1.2, "highpass=f=300"),
              ("0.3*(random(0)*2-1)*(t/1.4)^2+0.18*sin(2*PI*(165*t+300*t*t))*(t/1.4)", 1.4, "highpass=f=250")],
    "gasp": [("0.9*(random(0)*2-1)*sin(PI*t/0.45)^2*(t/0.45)", 0.45, "highpass=f=900,lowpass=f=3500")],
    "sparkle": [("0.18*(sin(2*PI*1568*t)+gt(t,0.08)*sin(2*PI*2093*t)+gt(t,0.16)*sin(2*PI*2637*t))*exp(-4*t)",
                 1.0, "anull"),
                ("0.18*(sin(2*PI*2637*t)+gt(t,0.07)*sin(2*PI*2093*t)+gt(t,0.14)*sin(2*PI*1568*t))*exp(-4*t)",
                 1.0, "anull"),
                ("0.15*(sin(2*PI*2093*t)+gt(t,0.05)*sin(2*PI*2349*t)+gt(t,0.1)*sin(2*PI*2637*t)"
                 "+gt(t,0.15)*sin(2*PI*3136*t))*exp(-5*t)", 0.9, "anull")],
    "sad": [("0.35*sin(2*PI*(440*t-70*t*t))*min(1,t/0.05)*exp(-1.8*t)", 1.2, "lowpass=f=2000")],
}
SFX_DIR = ROOT / "assets" / "sfx"
SFX_EXT = (".wav", ".ogg", ".mp3", ".flac")
SFX_PITCH, SFX_GAIN = (0.88, 1.12), (0.85, 1.05)     # per-hit jitter ranges


def _sfx_variants(kind: str) -> list:
    """Synth variants (tuples) + recorded files (Paths) for one sfx type."""
    folder = SFX_DIR / kind
    files = sorted(f for f in folder.iterdir() if f.suffix.lower() in SFX_EXT) if folder.is_dir() else []
    return list(SFX[kind]) + files


def _sfx_plan(story: dict, events: list) -> list:
    """One (variant, pitch, gain) per event: seeded by the story, no type repeats its previous variant."""
    import random
    rng = random.Random(f"{story.get('title', '')}|{story.get('seed', 0)}")
    last, out = {}, []
    for kind, _at, _vol in events:
        vs = _sfx_variants(kind)
        idx = [i for i in range(len(vs)) if i != last.get(kind)] or [0]
        i = rng.choice(idx)
        last[kind] = i
        out.append((vs[i], rng.uniform(*SFX_PITCH), rng.uniform(*SFX_GAIN)))
    return out


AMBIENT = {
    "night": ["anoisesrc=c=brown:a=0.6:d={T},lowpass=f=260,highpass=f=40,volume=0.35",
              "aevalsrc='0.06*sin(2*PI*55*t)*(0.6+0.4*sin(2*PI*0.08*t))':d={T}"],
    "room": ["anoisesrc=c=pink:a=0.2:d={T},lowpass=f=500,volume=0.15"],
    # explainers: soft major pad that breathes slowly, sits well under the voice
    "bright": ["aevalsrc='0.035*(sin(2*PI*220*t)+0.8*sin(2*PI*277.18*t)+0.7*sin(2*PI*329.63*t)"
               "+0.4*sin(2*PI*440*t))*(0.65+0.35*sin(2*PI*0.2*t))':d={T},lowpass=f=1500"],
    # dramas: dark dissonant drone that swells slowly + a soft heartbeat pulse + air; sits under dialogue
    "tension": ["aevalsrc='0.05*(sin(2*PI*73.4*t)+0.6*sin(2*PI*77.8*t)+0.4*sin(2*PI*146.8*t))"
                "*(0.55+0.45*sin(2*PI*0.07*t))':d={T},lowpass=f=700",
                "aevalsrc='0.09*sin(2*PI*52*t)*(exp(-11*mod(t,1.3))+0.6*exp(-11*mod(t-0.28,1.3)))':d={T},"
                "lowpass=f=160",
                "anoisesrc=c=pink:a=0.05:d={T},highpass=f=2500,volume=0.05"],
    "none": [],
}


def ff(args: list, cwd: Path | None = None) -> None:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], cwd=cwd,
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"ffmpeg failed: {r.stderr[-1500:]}")


def _sfx_events(story: dict, tl: dict) -> list[tuple[str, float, float]]:
    shots = {s["id"]: s for s in tl["shots"]}
    events = []
    for s in story["shots"]:
        t = shots[s["id"]]
        for e in s.get("sfx", []):
            at = e.get("at", 0)
            if isinstance(at, str) and at.startswith("end"):
                at = t["dur"] + float(at[3:] or 0)
            for k in range(e.get("count", 1)):
                events.append((e["type"], t["start"] + float(at) + k * e.get("gap", 0.3), e.get("volume", 1.0)))
    return events


def _clean(word: str) -> str:
    return re.sub(r"[^\w'’-]", "", word)


SUB_WORDS, SUB_CHARS = 7, 34        # subtitle phrase: at most this many words / characters (two short lines)


def _phrases(words: list[dict]) -> list[list[dict]]:
    """Split a line's timed words into subtitle phrases, breaking after punctuation when possible."""
    out, cur = [], []
    for w in words:
        cur.append(w)
        text = " ".join(x["word"] for x in cur)
        ends = w["word"].rstrip("\"'”’)").endswith((".", "!", "?", ",", ";", ":", "…"))
        if len(cur) >= SUB_WORDS or len(text) >= SUB_CHARS or (ends and len(cur) >= 3):
            out.append(cur)
            cur = []
    if cur:
        if out and len(cur) <= 2 and len(" ".join(x["word"] for x in out[-1] + cur)) <= SUB_CHARS + 8:
            out[-1] += cur                       # don't leave one or two words dangling on their own
        else:
            out.append(cur)
    return out


KEY_COLOUR = r"{\c&H2AD4FF&}"      # ASS is BGR: #FFD42A yellow, the explainer-reel key-word colour
NUMBER_WORDS = {"one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
                "fifteen", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety", "hundred",
                "thousand", "million", "billion", "half", "percent", "eighteen", "fourteen", "seventy-seven"}


def _keyword_set(story: dict) -> set | None:
    """Real-style stories colour key words yellow: every number + each shot's "keywords" (case-insensitive)."""
    if story.get("style") not in ("real", "toon"):
        return None
    return NUMBER_WORDS | {_clean(k).lower() for s in story.get("shots", []) for k in s.get("keywords", [])}


def write_captions(tl: dict, path: Path, style: str = "words", keys: set | None = None) -> None:
    # W = one-word pop captions, S = subtitle phrases (wrapped smartly onto up to two lines)
    head = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n"
            f"WrapStyle: {0 if style == 'subtitles' else 2}\n\n"
            "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
            "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, "
            "Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            "Style: W,Arial Black,108,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,7,3,2,"
            "40,40,560,1\n"
            + ("Style: S,Arial,66,&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,1,0,0,0,100,100,0,0,1,4.5,2,2,"
               "90,90,600,1\n" if style == "subtitles" else "")
            + "\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")

    def ts(x: float) -> str:
        cs = int(round(x * 100))
        return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"

    lines = []
    for s in tl["shots"]:
        ws = [w for w in s["words"] if _clean(w["word"])]
        shot_end = s["start"] + s["dur"]
        if style == "subtitles":
            groups = _phrases(ws)
            for i, g in enumerate(groups):
                end = groups[i + 1][0]["start"] if i + 1 < len(groups) else min(g[-1]["end"] + 0.4, shot_end)
                text = " ".join(w["word"] for w in g).replace("{", "(").replace("}", ")")
                end = end if i + 1 < len(groups) else max(end, g[0]["start"] + 0.3)   # never under the next phrase
                lines.append(f"Dialogue: 0,{ts(g[0]['start'])},{ts(end)},S,,0,0,0,,{text}")
            continue
        starts = []                     # one word on screen at a time: each shows >= 0.1 s, the next waits its turn
        for w in ws:
            starts.append(max(w["start"], starts[-1] + 0.1) if starts else w["start"])
        for i, w in enumerate(ws):
            end = starts[i + 1] if i + 1 < len(ws) else max(min(w["end"] + 0.35, shot_end), starts[i] + 0.12)
            w = {**w, "start": starts[i]}
            word = _clean(w["word"])
            text = r"{\fscx82\fscy82\t(0,70,\fscx100\fscy100)}" + word
            if keys is not None and (word.lower() in keys or any(c.isdigit() for c in word)):
                text = KEY_COLOUR + text
            lines.append(f"Dialogue: 0,{ts(w['start'])},{ts(end)},W,,0,0,0,,{text}")
    path.write_text(head + "\n".join(lines) + "\n", encoding="utf-8")


def _frame_height(frames_root: Path, tl: dict) -> int:
    """Height of the first rendered frame (JPEG SOF marker), 0 if it can't be read."""
    f = frames_root / tl["shots"][0]["id"] / "f_0001.jpg"
    try:
        b = f.read_bytes()
    except OSError:
        return 0
    i = 2
    while i + 9 < len(b):
        if b[i] != 0xFF:
            return 0
        marker, size = b[i + 1], int.from_bytes(b[i + 2:i + 4], "big")
        if marker in (0xC0, 0xC1, 0xC2):
            return int.from_bytes(b[i + 5:i + 7], "big")
        i += 2 + size
    return 0


def assemble(story_dir: Path, quality: str) -> Path:
    story = json.loads((story_dir / "story.json").read_text(encoding="utf-8"))
    tl = json.loads((story_dir / "build" / "timeline.json").read_text(encoding="utf-8"))
    frames_root = story_dir / "build" / quality
    work = story_dir / "build" / f"assemble_{quality}"
    work.mkdir(parents=True, exist_ok=True)
    fps, total = tl["fps"], tl["total"]

    # 1) video: one segment per shot (pad by cloning the last frame if a render came up short)
    concat = []
    # final videos are always 1080x1920: frames rendered smaller (real style renders 720x1280) are upscaled here
    up = ",scale=1080:1920:flags=lanczos" if quality == "final" and _frame_height(frames_root, tl) < 1920 else ""
    for s in tl["shots"]:
        seg = work / f"{s['id']}.mp4"
        if not (frames_root / s["id"] / "f_0001.jpg").exists():
            raise SystemExit(f"missing frames for {s['id']} in {frames_root}; run render first")
        ff(["-framerate", str(fps), "-i", str(frames_root / s["id"] / "f_%04d.jpg"),
            "-vf", "tpad=stop_mode=clone:stop_duration=2" + up, "-t", f"{s['dur']:.4f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", "-r", str(fps), seg.name],
           cwd=work)
        concat.append(f"file '{seg.name}'")
    (work / "concat.txt").write_text("\n".join(concat) + "\n", encoding="utf-8")
    ff(["-f", "concat", "-safe", "0", "-i", "concat.txt", "-c", "copy", "video.mp4"], cwd=work)

    # 2) audio: narration lines at their shot times + ambient bed + sfx, then loudness-normalize
    inputs, filters, mix = [], [], []
    for k, s in enumerate(tl["shots"]):
        inputs += ["-i", s["audio"]]
        ms = int((s["start"] + s["lead"]) * 1000)
        filters.append(f"[{k}:a]aresample=44100,aformat=channel_layouts=stereo,adelay={ms}|{ms}[n{k}]")
        mix.append(f"[n{k}]")
    events = _sfx_events(story, tl)
    for j, ((kind, at, vol), (var, pitch, gain)) in enumerate(zip(events, _sfx_plan(story, events))):
        ms = int(at * 1000)
        shift = f"asetrate={44100 * pitch:.0f},aresample=44100"
        if isinstance(var, Path):                      # recorded sound: its own input
            inputs += ["-i", str(var)]
            src = f"[{len(inputs) // 2 - 1}:a]aresample=44100,{shift}"
        else:
            expr, dur, post = var
            src = f"aevalsrc='{expr}':d={dur}:s=44100,{post},{shift}"
        filters.append(f"{src},aformat=channel_layouts=stereo,volume={0.7 * vol * gain:.3f},adelay={ms}|{ms}[x{j}]")
        mix.append(f"[x{j}]")
    for j, src in enumerate(AMBIENT.get(story.get("ambient", "night"), [])):
        filters.append(src.format(T=f"{total:.2f}") + f",aformat=sample_rates=44100:channel_layouts=stereo[a{j}]")
        mix.append(f"[a{j}]")
    filters.append("".join(mix) + f"amix=inputs={len(mix)}:normalize=0:duration=longest,"
                   f"atrim=0:{total:.3f},loudnorm=I=-14:TP=-1.5:LRA=11[out]")
    ff([*inputs, "-filter_complex", ";".join(filters), "-map", "[out]", "-ar", "44100", "mix.wav"], cwd=work)

    # 3) captions + final mux
    from sm import engines
    write_captions(tl, work / "captions.ass", story.get("captions") or engines.of_story(story).captions,
                   _keyword_set(story))
    from sm import overlays
    if overlays.has_overlays(story):            # number cards / bar charts (layers 11+, above the captions' 0)
        ass = (work / "captions.ass").read_text(encoding="utf-8")
        ass = ass.replace("\n[Events]", overlays.STYLES + "\n[Events]", 1)
        ass += "\n".join(overlays.ass_events(story, tl, frames_root)) + "\n"
        (work / "captions.ass").write_text(ass, encoding="utf-8")
    out_dir = ROOT / "output"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"{story_dir.name}_{quality}.mp4"
    ff(["-i", "video.mp4", "-i", "mix.wav", "-vf", "ass=captions.ass", "-c:v", "libx264", "-preset", "medium",
        "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
        str(out)], cwd=work)
    return out
