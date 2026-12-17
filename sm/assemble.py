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
SFX.update({
    "creak": [("0.5*sin(2*PI*(180+60*sin(2*PI*5*t)+40*t)*t)*(0.55+0.45*sin(2*PI*9*t))*sin(PI*t/0.9)", 0.9,
               "highpass=f=120,lowpass=f=1800"),
              ("0.5*sin(2*PI*(130+50*sin(2*PI*3.5*t))*t)*(0.5+0.5*sin(2*PI*13*t))*sin(PI*t/1.2)^0.7", 1.2,
               "highpass=f=90,lowpass=f=1400")],
    "wind": [("0.8*(random(0)*2-1)*sin(PI*t/1.8)^2", 1.8, "bandpass=f=500:width_type=h:w=400,lowpass=f=1200"),
             ("0.8*(random(0)*2-1)*sin(PI*t/2.4)^1.5", 2.4, "bandpass=f=350:width_type=h:w=300,lowpass=f=900")],
    "splash": [("0.9*(random(0)*2-1)*exp(-9*t)+0.5*sin(2*PI*(300*t-250*t*t))*exp(-10*t)", 0.7,
                "bandpass=f=2200:width_type=h:w=3000"),
               ("0.8*(random(0)*2-1)*exp(-6*t)*(1-exp(-60*t))", 0.9, "bandpass=f=1500:width_type=h:w=2400")],
    "bubbles": [("0.5*sin(2*PI*(500+900*mod(t,0.11)/0.11)*t)*exp(-30*mod(t,0.11))*lt(t,0.6)", 0.7, "anull"),
                ("0.5*sin(2*PI*(380+700*mod(t,0.15)/0.15)*t)*exp(-24*mod(t,0.15))*lt(t,0.75)", 0.8, "anull")],
    "zap": [("0.6*sin(2*PI*(3000*t-9000*t*t))*exp(-9*t)+0.3*(random(0)*2-1)*exp(-30*t)", 0.35, "anull"),
            ("0.6*sin(2*PI*(2200*t-5000*t*t))*exp(-7*t)*(1+0.5*sin(2*PI*60*t))", 0.45, "highpass=f=300")],
    "heartbeat": [("0.9*sin(2*PI*55*t)*exp(-14*t)+0.7*gt(t,0.22)*sin(2*PI*50*(t-0.22))*exp(-14*(t-0.22))", 0.7,
                   "lowpass=f=200")],
    "bell": [("0.4*(sin(2*PI*880*t)*exp(-2.2*t)+0.5*sin(2*PI*2428.8*t)*exp(-3*t)+0.3*sin(2*PI*4752*t)*exp(-5*t))",
              2.5, "anull"),
             ("0.4*(sin(2*PI*660*t)*exp(-1.8*t)+0.5*sin(2*PI*1821.6*t)*exp(-2.6*t)+0.3*sin(2*PI*3564*t)*exp(-4*t))",
              2.8, "anull")],
    "chime_up": [("0.3*(sin(2*PI*523*t)*exp(-3*t)+gt(t,0.1)*sin(2*PI*659*(t-0.1))*exp(-3*(t-0.1))"
                  "+gt(t,0.2)*sin(2*PI*784*(t-0.2))*exp(-2.6*(t-0.2)))", 1.3, "anull"),
                 ("0.3*(sin(2*PI*392*t)*exp(-3*t)+gt(t,0.12)*sin(2*PI*494*(t-0.12))*exp(-3*(t-0.12))"
                  "+gt(t,0.24)*sin(2*PI*659*(t-0.24))*exp(-2.6*(t-0.24)))", 1.4, "anull")],
    "chime_down": [("0.3*(sin(2*PI*784*t)*exp(-3*t)+gt(t,0.12)*sin(2*PI*659*(t-0.12))*exp(-3*(t-0.12))"
                    "+gt(t,0.24)*sin(2*PI*523*(t-0.24))*exp(-2.6*(t-0.24)))", 1.4, "anull")],
    "drum": [("0.9*sin(2*PI*(110*t-60*t*t))*exp(-7*t)", 0.5, "lowpass=f=400"),
             ("0.9*sin(2*PI*(90*t-40*t*t))*exp(-6*t)+0.2*(random(0)*2-1)*exp(-50*t)", 0.55, "lowpass=f=500")],
    "swell": [("0.3*(sin(2*PI*196*t)+sin(2*PI*247*t)+sin(2*PI*294*t))*(t/1.6)^2", 1.6, "lowpass=f=1500"),
              ("0.3*(sin(2*PI*147*t)+sin(2*PI*175*t)+sin(2*PI*220*t))*(t/2.0)^2", 2.0, "lowpass=f=1200")],
    "click": [("0.6*sin(2*PI*1800*t)*exp(-250*t)", 0.05, "anull"),
              ("0.5*sin(2*PI*1200*t)*exp(-300*t)+0.3*(random(0)*2-1)*exp(-500*t)", 0.05, "anull")],
    "rumble": [("0.8*(random(0)*2-1)*sin(PI*t/2.5)", 2.5, "lowpass=f=120"),
               ("0.8*(random(0)*2-1)*sin(PI*t/3.2)^2", 3.2, "lowpass=f=90")],
    "crash": [("0.8*(random(0)*2-1)*exp(-5*t)", 1.2, "highpass=f=1500"),
              ("0.8*(random(0)*2-1)*exp(-3.5*t)*(1-exp(-80*t))", 1.6, "highpass=f=900,lowpass=f=9000")],
    "magic": [("0.25*sin(2*PI*(800*t+1800*t*t))*sin(PI*t/1.0)+0.12*sin(2*PI*(1600*t+3600*t*t))*sin(PI*t/1.0)", 1.0,
               "anull"),
              ("0.22*sin(2*PI*(1200*t+1400*t*t))*sin(PI*t/1.2)^0.8+0.1*sin(2*PI*(2400*t+2800*t*t))*sin(PI*t/1.2)", 1.2,
               "anull")],
    "fall": [("0.4*sin(2*PI*(1800*t-1000*t*t))*(1-t/0.9)", 0.9, "anull"),
             ("0.4*sin(2*PI*(1400*t-700*t*t))*(1-t/1.0)^1.5", 1.0, "anull")],
    "footsteps": [("0.8*sin(2*PI*85*t)*exp(-40*mod(t,0.28))*lt(t,0.84)", 0.9, "lowpass=f=300"),
                  ("0.7*sin(2*PI*110*t)*exp(-45*mod(t,0.22))*lt(t,0.88)", 0.9, "lowpass=f=400")],
    "alarm": [("0.4*sin(2*PI*(800+400*gt(sin(2*PI*4*t),0))*t)", 1.0, "anull")],
    "whistle": [("0.4*sin(2*PI*(1500+400*sin(2*PI*6*t))*t)*sin(PI*t/0.8)", 0.8, "anull"),
                ("0.4*sin(2*PI*(1100+600*t)*t)*sin(PI*t/0.6)", 0.6, "anull")],
    "cheer": [("0.7*(random(0)*2-1)*(0.6+0.4*sin(2*PI*7*t))*sin(PI*t/1.5)", 1.5,
               "bandpass=f=1800:width_type=h:w=1800")],
})
# nature / paper / kitchen sounds: the recordings in assets/sfx/<type>/ are used; these are only the fallback
SFX.update({
    "buzz": [("0.3*(mod(t*205,1)-0.5)*(0.7+0.3*sin(2*PI*9*t))", 1.5, "lowpass=f=1400,highpass=f=120")],
    "birds": [("0*t", 1.0, "anull")],
    "book": [("0.8*sin(2*PI*90*t)*exp(-22*t)+0.4*(random(0)*2-1)*exp(-40*t)", 0.4, "lowpass=f=1500")],
    "paper": [("0.3*(random(0)*2-1)*sin(PI*t/0.3)", 0.3, "highpass=f=1500")],
    "dishes": [("0.3*(random(0)*2-1)*exp(-60*t)", 0.2, "highpass=f=1500")],
    "spray": [("0.4*(random(0)*2-1)*min(1,t/0.02)*exp(-5*t)", 0.5, "highpass=f=2500")],
})
SFX_DIR = ROOT / "assets" / "sfx"
SFX_EXT = (".wav", ".ogg", ".mp3", ".flac")
SFX_PITCH, SFX_GAIN = (0.88, 1.12), (0.85, 1.05)     # per-hit jitter ranges


def _sfx_variants(kind: str) -> list:
    """Recorded files (Paths) when the type has any, else the synth variants."""
    folder = SFX_DIR / kind
    files = sorted(f for f in folder.iterdir() if f.suffix.lower() in SFX_EXT) if folder.is_dir() else []
    if files:
        return files
    from sm import sfx_synth                          # layered numpy versions (cached wavs); SM_SFX=legacy = old ffmpeg ones
    return (sfx_synth.variants(kind, SFX[kind]) if sfx_synth.enabled() else list(SFX[kind]))


# Sound kits: each video gets its own "character" so the same pop / whoosh / thud doesn't sound alike in every video.
# A kit = a pitch scale, an ffmpeg tone/room filter applied to every hit, and a swap table: the sfx type a shot asks
# for is replaced by one of the alternatives (picked once per story, so a video stays consistent with itself).
# Story "sfx_kit": <name> forces one; otherwise it is picked from the title + seed. "classic" = the original sound.
KITS = {
    "classic": {"pitch": 1.0, "fx": "anull", "swap": {}},
    "natural": {"pitch": 1.0, "fx": "anull", "swap": {}, "jitter": (0.95, 1.05)},    # default for real / toon explainers
    "soft": {"pitch": 0.85, "fx": "lowpass=f=2600,aecho=0.7:0.5:60:0.25",
             "swap": {"pop": ["bubbles", "click"], "whoosh": ["wind"], "thud": ["knock", "drum"],
                      "ding": ["chime_up"]}},
    "glass": {"pitch": 1.25, "fx": "highpass=f=200,aecho=0.8:0.6:120:0.3",
              "swap": {"ding": ["bell", "chime_up"], "sparkle": ["magic", "chime_up"], "pop": ["tick", "click"]}},
    "deep": {"pitch": 0.72, "fx": "lowpass=f=1800,aecho=0.8:0.7:200:0.3",
             "swap": {"whoosh": ["wind"], "pop": ["drum", "knock"], "thud": ["drum", "boom"], "sparkle": ["bell"],
                      "ding": ["bell"]}},
    "retro": {"pitch": 1.1, "fx": "acrusher=bits=8:mix=0.6:mode=lin",
              "swap": {"whoosh": ["zap", "whistle"], "pop": ["zap", "click"], "ding": ["chime_up"],
                       "thud": ["drum"], "sparkle": ["magic"]}},
    "wood": {"pitch": 1.0, "fx": "bandpass=f=1400:width_type=h:w=2400,aecho=0.6:0.4:35:0.2",
             "swap": {"pop": ["knock", "click"], "ding": ["bell"], "thud": ["knock"], "whoosh": ["wind"],
                      "sparkle": ["chime_up"]}},
}


KIT_POOL = ["deep", "glass", "soft", "wood"]       # picked at random; "retro" (8-bit, whistles) only when asked for


def _sfx_kit(story: dict) -> tuple[str, dict]:
    import random
    name = story.get("sfx_kit")
    if name not in KITS:
        if story.get("style") in ("real", "toon"):
            name = "natural"
        else:
            name = random.Random(f"kit|{story.get('title', '')}|{story.get('seed', 0)}").choice(KIT_POOL)
    return name, KITS[name]


def _sfx_plan(story: dict, events: list) -> list:
    """One (variant, pitch, gain, fx) per event: seeded by the story, no type repeats its previous variant."""
    import random
    seed = f"{story.get('title', '')}|{story.get('seed', 0)}"
    rng = random.Random(seed)
    _, kit = _sfx_kit(story)
    last, out = {}, []
    for kind, *_ in events:
        alts = [a for a in kit["swap"].get(kind, []) if a in SFX]
        if alts:                                           # one stand-in per type for the whole video
            kind = random.Random(f"{seed}|{kind}").choice(alts)
        vs = _sfx_variants(kind)
        idx = [i for i in range(len(vs)) if i != last.get(kind)] or [0]
        i = rng.choice(idx)
        last[kind] = i
        out.append((vs[i], rng.uniform(*kit.get("jitter", SFX_PITCH)) * kit["pitch"], rng.uniform(*SFX_GAIN), kit["fx"]))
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


def _sfx_events(story: dict, tl: dict) -> list[tuple[str, float, float, float | None]]:
    """(type, time, volume, length) per hit; "dur" cuts a long sound (a buzz that stops when the bee vanishes)."""
    shots = {s["id"]: s for s in tl["shots"]}
    events = []
    for s in story["shots"]:
        t = shots[s["id"]]
        for e in s.get("sfx", []):
            at = e.get("at", 0)
            if isinstance(at, str) and at.startswith("end"):
                at = t["dur"] + float(at[3:] or 0)
            for k in range(e.get("count", 1)):
                events.append((e["type"], t["start"] + float(at) + k * e.get("gap", 0.3), e.get("volume", 1.0),
                               e.get("dur")))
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


def write_captions(tl: dict, path: Path, style: str = "words", keys: set | None = None,
                   key_color: str | None = None) -> None:
    key_tag = KEY_COLOUR
    if key_color:                        # story "key_color": "#rrggbb" instead of yellow
        c = key_color.lstrip("#")
        key_tag = r"{\c&H" + (c[4:6] + c[2:4] + c[0:2]).upper() + "&}"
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
                text = key_tag + text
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


def _mix_audio(story: dict, tl: dict, work: Path, total: float) -> Path:
    """Narration lines at their shot times + the score + place ambience + sfx, loudness-normalized -> mix.wav."""
    inputs, filters, mix = [], [], []
    for k, s in enumerate(tl["shots"]):
        inputs += ["-i", s["audio"]]
        ms = int((s["start"] + s["lead"]) * 1000)
        filters.append(f"[{k}:a]aresample=44100,aformat=channel_layouts=stereo,adelay={ms}|{ms}[n{k}]")
        mix.append(f"[n{k}]")
    events = _sfx_events(story, tl)
    for j, ((kind, at, vol, cut), (var, pitch, gain, fx)) in enumerate(zip(events, _sfx_plan(story, events))):
        ms = int(at * 1000)
        shift = f"asetrate={44100 * pitch:.0f},aresample=44100"
        if isinstance(var, Path):                      # recorded sound: its own input
            inputs += ["-i", str(var)]
            src = f"[{len(inputs) // 2 - 1}:a]aresample=44100,{shift}"
        else:
            expr, dur, post = var
            src = f"aevalsrc='{expr}':d={dur}:s=44100,{post},{shift}"
        if cut:
            fx += f",atrim=0:{cut:.3f},afade=t=out:st={max(0, cut - 0.06):.3f}:d=0.06"
        filters.append(f"{src},{fx},aformat=channel_layouts=stereo,volume={0.7 * vol * gain:.3f},"
                       f"adelay={ms}|{ms}[x{j}]")
        mix.append(f"[x{j}]")
    from sm import music                              # procedural score + place ambience (sm/music.py)
    music_wav, bed_wav = music.build(story, tl, work)
    for j, wav in enumerate(w for w in (music_wav, bed_wav) if w):
        inputs += ["-i", str(wav)]
        filters.append(f"[{len(inputs) // 2 - 1}:a]aresample=44100,aformat=channel_layouts=stereo[s{j}]")
        mix.append(f"[s{j}]")
    for j, src in enumerate([] if music.enabled(story) else AMBIENT.get(story.get("ambient", "night"), [])):  # the old drone only without music
        filters.append(src.format(T=f"{total:.2f}") + f",aformat=sample_rates=44100:channel_layouts=stereo[a{j}]")
        mix.append(f"[a{j}]")
    filters.append("".join(mix) + f"amix=inputs={len(mix)}:normalize=0:duration=longest,"
                   f"atrim=0:{total:.3f},loudnorm=I=-14:TP=-1.5:LRA=11[out]")
    # the graph goes in a file: 70+ shots with sfx overflow Windows' 32k command-line limit (ffmpeg 7+: -/option file)
    (work / "mix_filters.txt").write_text(";\n".join(filters), encoding="utf-8")
    ff([*inputs, "-/filter_complex", "mix_filters.txt", "-map", "[out]", "-ar", "44100", "mix.wav"], cwd=work)
    return work / "mix.wav"


def assemble_audio(story_dir: Path) -> Path:
    """Just the sound (no frames needed): output/<story>_audio.m4a, to judge music and sfx without rendering."""
    story = json.loads((story_dir / "story.json").read_text(encoding="utf-8"))
    tl = json.loads((story_dir / "build" / "timeline.json").read_text(encoding="utf-8"))
    work = story_dir / "build" / "assemble_audio"
    work.mkdir(parents=True, exist_ok=True)
    wav = _mix_audio(story, tl, work, tl["total"])
    out = ROOT / "output" / f"{story_dir.name}_audio.m4a"
    out.parent.mkdir(exist_ok=True)
    ff(["-i", str(wav), "-c:a", "aac", "-b:a", "192k", str(out)])
    return out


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

    mix_wav = _mix_audio(story, tl, work, total)

    # 3) captions + final mux
    from sm import engines
    write_captions(tl, work / "captions.ass", story.get("captions") or engines.of_story(story).captions,
                   _keyword_set(story), story.get("key_color"))
    from sm import overlays
    if overlays.has_overlays(story):            # number cards / bar charts (layers 11+, above the captions' 0)
        ass = (work / "captions.ass").read_text(encoding="utf-8")
        ass = ass.replace("\n[Events]", overlays.STYLES + "\n[Events]", 1)
        ass += "\n".join(overlays.ass_events(story, tl, frames_root)) + "\n"
        (work / "captions.ass").write_text(ass, encoding="utf-8")
    out_dir = ROOT / "output"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"{story_dir.name}_{quality}.mp4"
    from sm import sources                      # study reference badges (shot "source")
    badges, steps = sources.ffmpeg_layers(story, tl, story_dir, work, 2)
    graph = ";".join(["[0:v]ass=captions.ass[v0]", *steps])
    ff(["-i", "video.mp4", "-i", mix_wav.name, *badges, "-filter_complex", graph, "-map", f"[v{len(steps) // 2}]",
        "-map", "1:a", "-c:v", "libx264", "-preset", "medium",
        "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
        str(out)], cwd=work)
    return out
