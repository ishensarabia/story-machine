"""Procedural score + ambience beds, synthesized with numpy (nothing to download, nothing copyrighted).

Every story gets its own score, seeded by its title + seed: key, tempo, a short theme (motif) and which instruments carry
it. The score follows the story's mood: a shot's `"mood"` switches the music from there on (it crossfades), so a story
can open in wonder, turn to dread, and end in triumph or silence. The same theme returns in every mood, in that mood's
voice, so the music feels like one piece. The music ducks under the narration.

Story:  "music": "none" | {"style": "auto", "volume": 1.0, "bpm": 84, "recorded": true}   (default: auto)
Recorded: tracks in assets/music/<mood>/ (own, CC0 or licensed) replace the synthesized score for that mood; moods
          without files stay synthesized. One is picked per mood change (seeded, no repeats), looped if short.
Shot:   "mood": one of MOODS, or "none" (silence) -- carries over to later shots
Places: sets[...]["bed"] / shot "bed" / story "bed": one of BEDS -- a quiet ambience under the place

`build(story, tl, work)` -> (music.wav or None, bed.wav or None); assemble.py mixes them in.
"""
from __future__ import annotations

import functools
import hashlib
import json
import math
import random
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 44100
VERSION = 3                      # bump to invalidate cached scores
MUSIC_DB = -27.0                 # bed loudness (rms, dBFS) before ducking
BED_DB = -37.0
DUCK = 0.42                      # music gain while someone speaks

MODES = {"major": [0, 2, 4, 5, 7, 9, 11], "minor": [0, 2, 3, 5, 7, 8, 10], "dorian": [0, 2, 3, 5, 7, 9, 10],
         "lydian": [0, 2, 4, 6, 7, 9, 11], "phrygian": [0, 1, 3, 5, 7, 8, 10], "mixolydian": [0, 2, 4, 5, 7, 9, 10]}

# mood -> mode, chord progressions (scale degrees, one chord per `per` bars), layers, level
MOODS = {
    "wonder": dict(mode="lydian", per=1, level=1.0, layers=("pad", "arp", "bell", "bass"),
                   progs=[[0, 4, 5, 3], [0, 2, 3, 4], [0, 3, 0, 4]]),
    "warm": dict(mode="major", per=1, level=1.0, layers=("pad", "pluck", "hat", "bass"),
                 progs=[[0, 4, 5, 3], [0, 5, 3, 4], [0, 3, 4, 0]]),
    "playful": dict(mode="mixolydian", per=1, level=1.0, layers=("marimba", "pizz", "shaker"),
                    progs=[[0, 3, 0, 4], [0, 4, 3, 4], [0, 6, 3, 4]]),
    "mystery": dict(mode="dorian", per=2, level=1.0, layers=("pad", "ostinato", "bell", "sub"),
                    progs=[[0, 5, 3, 4], [0, 3, 0, 6], [0, 6, 5, 4]]),
    "tense": dict(mode="phrygian", per=1, level=1.05, layers=("drone", "ostinato_bass", "tom", "cluster", "riser"),
                  progs=[[0, 0, 1, 0], [0, 1, 0, 6], [0, 0, 6, 1]]),
    "dread": dict(mode="phrygian", per=2, level=0.95, layers=("drone", "bell_sparse", "swell", "cluster"),
                  progs=[[0, 1], [0, 6], [0, 3]]),
    "sad": dict(mode="minor", per=2, level=0.95, layers=("pad", "piano", "bell_sparse"),
                progs=[[0, 5, 3, 6], [0, 3, 5, 4], [0, 6, 5, 3]]),
    "triumph": dict(mode="major", per=1, level=1.1, layers=("pad", "stab", "arp", "kick", "hat", "bass", "bell"),
                    progs=[[0, 4, 5, 3], [0, 3, 4, 0], [3, 4, 0, 0]]),
    "action": dict(mode="minor", per=1, level=1.1, layers=("ostinato_bass", "kick", "hat", "stab", "arp"),
                   progs=[[0, 5, 3, 4], [0, 0, 6, 4], [0, 3, 4, 4]]),
}
LIB = Path(__file__).resolve().parent.parent / "assets" / "music"      # recorded tracks: assets/music/<mood>/*.mp3|wav|ogg|flac
EXTS = {".wav", ".mp3", ".ogg", ".flac", ".m4a"}
SILENT = {"none", "silence", "off"}
ALL_MOODS = sorted(MOODS) + sorted(SILENT)
AUTO_MOOD = {"bright": "wonder", "night": "mystery", "tension": "tense", "room": "warm"}
PALETTES = ("bell", "pluck", "marimba", "piano")


# ------------------------------------------------------------------------------------------ voices
def _f(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def _t(n: int) -> np.ndarray:
    return np.arange(n) / SR


def _fade(n: int, a: float, r: float) -> np.ndarray:
    e = np.ones(n)
    na, nr = min(n, int(a * SR)), min(n, int(r * SR))
    if na:
        e[:na] = np.linspace(0, 1, na) ** 1.5
    if nr:
        e[-nr:] *= np.linspace(1, 0, nr) ** 1.5
    return e


@functools.lru_cache(maxsize=2048)
def _voice(kind: str, midi: float, dur: float) -> np.ndarray:
    """One mono note. Cached: repeated pitches and lengths are the same array."""
    n = max(64, int(dur * SR))
    t = _t(n)
    f = _f(midi)
    if kind == "pad":
        s = 0
        for det in (-0.004, 0.005):
            for k, a in ((1, 1.0), (2, 0.45), (3, 0.25), (4, 0.12)):
                s = s + a * np.sin(2 * np.pi * f * k * (1 + det) * t + k * 1.3 + det * 90)
        return s / 4.5 * (1 + 0.08 * np.sin(2 * np.pi * 0.23 * t)) * _fade(n, 0.9, 1.1)
    if kind == "swell":
        s = sum(a * np.sin(2 * np.pi * f * k * t) for k, a in ((1, 1.0), (2, 0.4), (3, 0.2))) / 1.6
        return s * (np.linspace(0, 1, n) ** 2.2) * _fade(n, 0, 0.5)
    if kind in ("pluck", "piano"):
        slow = 0.55 if kind == "piano" else 1.0
        s = sum(a * np.sin(2 * np.pi * f * k * (1 + 0.0004 * k * k) * t) * np.exp(-(1.2 + 1.3 * k) * slow * t)
                for k, a in ((1, 1.0), (2, 0.55), (3, 0.32), (4, 0.2), (5, 0.12), (6, 0.07)))
        if f < 800:
            s = s + 0.3 * np.random.default_rng(int(midi)).standard_normal(n) * np.exp(-90 * t)
        return s * 0.6 * _fade(n, 0.002, 0.05)
    if kind == "bell":
        parts = ((1.0, 1.0, 1.2), (2.0, 0.45, 1.7), (2.76, 0.55, 2.1), (5.4, 0.22, 3.2), (8.93, 0.1, 4.5))
        s = sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-d * t) for r, a, d in parts)
        return s * 0.5 * _fade(n, 0.001, 0.2)
    if kind == "marimba":
        s = sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-d * t) for r, a, d in ((1, 1.0, 7), (4, 0.4, 16), (9.9, 0.12, 30)))
        return s * 0.7 * _fade(n, 0.001, 0.03)
    if kind == "stab":
        s = sum(np.sin(2 * np.pi * f * k * t) / k * np.exp(-0.35 * k * t) for k in range(1, 9))
        return s * 0.45 * np.exp(-3.5 * t) * _fade(n, 0.015, 0.1)
    if kind == "bass":
        s = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) + 0.12 * np.sin(2 * np.pi * 3 * f * t)
        return s * 0.7 * np.exp(-1.6 * t) * _fade(n, 0.01, 0.08)
    if kind == "sub":
        return np.sin(2 * np.pi * f * t) * 0.8 * _fade(n, 0.3, 0.5)
    if kind == "drone":
        s = sum(a * np.sin(2 * np.pi * f * k * (1 + d) * t) for k, a, d in ((1, 1.0, 0), (1, 0.7, 0.007), (2, 0.35, 0.003), (3, 0.15, 0)))
        return s / 2.2 * (0.75 + 0.25 * np.sin(2 * np.pi * 0.11 * t)) * _fade(n, 0.8, 0.9)
    raise ValueError(kind)


def _noise(n: int, seed: int) -> np.ndarray:
    return np.random.default_rng(seed).standard_normal(n)


def _band(n: int, lo: float, hi: float, seed: int) -> np.ndarray:
    """Band-limited noise (FFT mask with soft edges), rms about 1."""
    spec = np.fft.rfft(_noise(n, seed))
    fr = np.fft.rfftfreq(n, 1 / SR)
    mask = np.clip((fr - lo * 0.7) / (lo * 0.3 + 1e-9), 0, 1) * np.clip((hi * 1.3 - fr) / (hi * 0.3 + 1e-9), 0, 1)
    out = np.fft.irfft(spec * mask, n)
    return out / (np.sqrt(np.mean(out ** 2)) + 1e-9)


def _kick(dur: float = 0.3) -> np.ndarray:
    t = _t(int(dur * SR))
    return np.sin(2 * np.pi * (48 * t + 90 * (1 - np.exp(-30 * t)) / 30)) * np.exp(-9 * t) * 0.9


def _tom(f: float = 70.0, dur: float = 0.5) -> np.ndarray:
    t = _t(int(dur * SR))
    return np.sin(2 * np.pi * (f * t + 40 * (1 - np.exp(-18 * t)) / 18)) * np.exp(-6 * t)


def _hat(dur: float = 0.09, seed: int = 1) -> np.ndarray:
    n = int(dur * SR)
    x = np.diff(_noise(n + 1, seed))
    return x * np.exp(-60 * _t(n)) * 0.5


def _riser(dur: float, seed: int = 2) -> np.ndarray:
    n = int(dur * SR)
    t = _t(n)
    sweep = _band(n, 600, 9000, seed) * (t / dur) ** 2.2
    tone = np.sin(2 * np.pi * (200 * t + 420 * t * t / dur)) * (t / dur) ** 1.5 * 0.4
    return (sweep * 0.5 + tone) * _fade(n, 0, 0.04)


# ------------------------------------------------------------------------------------------ the score
class Ctx:
    """Everything that makes a story's score its own."""

    def __init__(self, story: dict):
        cfg = story.get("music") if isinstance(story.get("music"), dict) else {}
        self.rng = random.Random(f"{story.get('title', '')}|{story.get('seed', 0)}|music")
        r = self.rng
        pc = r.randrange(12)
        self.root = 48 + pc - (12 if pc > 6 else 0)
        self.bpm = float(cfg.get("bpm") or r.choice(range(74, 108, 2)))
        self.beat = 60.0 / self.bpm
        self.bar = 4 * self.beat
        self.arp_voice = r.choice(PALETTES)
        self.lead_voice = r.choice([v for v in ("bell", "pluck", "piano") if v != self.arp_voice] or ["bell"])
        self.volume = float(cfg.get("volume", 1.0))
        self.recorded = cfg.get("recorded", True) is not False       # music {"recorded": false} = synthesized only
        self.motif = self._motif()

    def _motif(self) -> list[tuple[float, int, float]]:
        """Two bars: [(start beat, scale degree, length in beats)]."""
        r = self.rng
        rhythm: list[float] = []
        while sum(rhythm) < 8:
            rhythm.append(r.choice([0.5, 1, 1, 1.5, 2]))
        rhythm[-1] = 8 - sum(rhythm[:-1])
        d = r.choice([0, 2, 4])
        out, at = [], 0.0
        for ln in rhythm:
            out.append((at, d, ln))
            at += ln
            d = max(-2, min(8, d + r.choice([-2, -1, -1, 1, 1, 2])))
        out[-1] = (out[-1][0], r.choice([0, 4, 2]), out[-1][2])      # settle on a chord tone
        return out


def _deg(ctx: Ctx, mode: str, d: int) -> int:
    return ctx.root + MODES[mode][d % 7] + 12 * (d // 7)


def _chord(ctx: Ctx, mode: str, d: int) -> list[int]:
    return [_deg(ctx, mode, d + k) for k in (0, 2, 4)]


def _put(buf: np.ndarray, t: float, sig: np.ndarray, gain: float, pan: float = 0.0) -> None:
    a = int(t * SR)
    if a >= len(buf):
        return
    seg = sig[:len(buf) - a]
    ang = (pan + 1) * math.pi / 4
    buf[a:a + len(seg), 0] += seg * gain * math.cos(ang)
    buf[a:a + len(seg), 1] += seg * gain * math.sin(ang)


def _segment(ctx: Ctx, mood: str, length: float) -> np.ndarray:
    """The mood's music for `length` seconds, starting at 0 (plus a tail). Stereo float."""
    spec = MOODS[mood]
    mode, layers, per = spec["mode"], spec["layers"], spec["per"]
    r = random.Random(f"{ctx.rng.random()}|{mood}")
    prog = r.choice(spec["progs"])
    buf = np.zeros((int((length + 3.5) * SR), 2))
    bar, beat = ctx.bar, ctx.beat
    arp_style = r.choice(["up", "updown", "skip"])
    ost = r.choice(["x.x.x.xx", "x..x.x..", "xxxxxxxx", "x.xx.xx."])
    play = [r.random() < 0.7 for _ in range(8)]           # playful: which eighths sound
    for b in range(int(length / bar) + 1):
        bt = b * bar
        deg = prog[(b // per) % len(prog)]
        tones = _chord(ctx, mode, deg)
        tonic = ctx.root + MODES[mode][deg % 7]
        for layer in layers:
            if layer == "pad" and b % per == 0:
                for i, m in enumerate(tones):
                    _put(buf, bt, _voice("pad", m + 12, per * bar + 1.0), 0.5, (i - 1) * 0.5)
            elif layer == "drone" and b % per == 0:
                _put(buf, bt, _voice("drone", tonic - 12, per * bar + 1.2), 0.9)
            elif layer == "cluster" and b % per == 0:
                _put(buf, bt, _voice("pad", tonic + 12, per * bar + 1.0), 0.18, -0.3)
                _put(buf, bt, _voice("pad", tonic + 13, per * bar + 1.0), 0.14, 0.3)
            elif layer == "swell" and b % 2 == 0:
                _put(buf, bt, _voice("swell", tonic + 12, 2 * bar), 0.35, r.uniform(-.5, .5))
            elif layer == "bass":
                for k in (0, 2):
                    _put(buf, bt + k * beat, _voice("bass", tones[0] - 12, beat * 1.9), 0.9)
            elif layer == "sub" and b % per == 0:
                _put(buf, bt, _voice("sub", tones[0] - 12, per * bar + 0.6), 0.8)
            elif layer == "arp":
                seq = tones + [tones[0] + 12, tones[1] + 12]
                order = {"up": [0, 1, 2, 3, 4, 3, 2, 1], "updown": [0, 1, 2, 3, 2, 1, 2, 1],
                         "skip": [0, 2, 1, 3, 2, 4, 3, 1]}[arp_style]
                for i, ix in enumerate(order):
                    acc = 1.0 if i % 2 == 0 else 0.6
                    _put(buf, bt + i * beat / 2, _voice(ctx.arp_voice, seq[ix] + 12, 1.6), 0.42 * acc,
                         ((i % 4) - 1.5) * 0.35)
            elif layer == "pluck":
                v = ctx.arp_voice if ctx.arp_voice != "bell" else "pluck"
                for i, ix in enumerate((0, 2, 1, 2)):
                    _put(buf, bt + i * beat, _voice(v, tones[ix] + 12, 1.8), 0.5, (i - 1.5) * 0.3)
            elif layer == "piano":
                for k, ix, oct_ in ((0, 0, 0), (1, 2, 12), (2, 1, 12), (3, 2, 12)):
                    _put(buf, bt + k * beat, _voice("piano", tones[ix] + oct_, 3.0), 0.5 if k else 0.7, -0.15 + k * 0.1)
            elif layer == "marimba":
                for i in range(8):
                    if i == 0 or play[i]:
                        _put(buf, bt + i * beat / 2, _voice("marimba", tones[(i * 2 + b) % 3] + 12, 0.5), 0.55,
                             ((i % 3) - 1) * 0.4)
            elif layer == "pizz":
                for k in (0, 2):
                    _put(buf, bt + k * beat, _voice("pluck", tones[0] - 12 if k == 0 else tones[2] - 12, 0.5), 0.8)
            elif layer == "ostinato":
                for i in range(8):
                    _put(buf, bt + i * beat / 2, _voice("pluck", tones[[0, 1, 2, 1][i % 4]] + 12, 0.7), 0.3,
                         ((i % 2) - 0.5) * 0.5)
            elif layer == "ostinato_bass":
                for i, c in enumerate(ost):
                    if c == "x":
                        m = tones[0] - 12 + (1 if (mode == "phrygian" and b % 4 == 3 and i > 5) else 0)
                        _put(buf, bt + i * beat / 2, _voice("pluck", m, 0.45), 0.85)
            elif layer == "tom":
                _put(buf, bt, _tom(62), 0.7)
                if b % 2:
                    _put(buf, bt + 2.5 * beat, _tom(55), 0.5)
            elif layer == "kick":
                for k in ((0, 1, 2, 3) if mood in ("action", "triumph") else (0, 2)):
                    _put(buf, bt + k * beat, _kick(), 0.65 if k % 2 == 0 else 0.4)
            elif layer == "hat":
                for i in range(1, 8, 2):
                    _put(buf, bt + i * beat / 2, _hat(seed=i + b), 0.5, 0.25)
            elif layer == "shaker":
                for i in range(8):
                    _put(buf, bt + i * beat / 2, _hat(0.07, seed=i + 3 * b), 0.4 if i % 2 else 0.22, -0.25)
            elif layer == "stab":
                for h in ((0, 1.5, 2.5) if mood == "action" else (0,)):
                    for i, m in enumerate(tones):
                        _put(buf, bt + h * beat, _voice("stab", m + 12, 0.8), 0.4, (i - 1) * 0.4)
            elif layer == "riser" and b % 4 == 3:
                _put(buf, bt, _riser(bar, seed=b), 0.6)
            elif layer == "bell" and (b % 8 == 0 or (mood == "mystery" and b % 4 == 0)):
                for st, d, _ln in ctx.motif:
                    v = "bell" if mood == "wonder" else ctx.lead_voice
                    _put(buf, bt + st * beat, _voice(v, _deg(ctx, mode, d) + 24, 3.0), 0.55, 0.3)
            elif layer == "bell_sparse" and b % 2 == 0:
                _put(buf, bt + r.randrange(8) * beat / 2, _voice("bell", tones[r.randrange(3)] + 24, 3.5), 0.3,
                     r.uniform(-.7, .7))
    return buf


def _reverb(x: np.ndarray, wet: float = 0.22, rt: float = 2.0) -> np.ndarray:
    n_ir = int(rt * SR)
    out = np.zeros_like(x)
    size = 1 << int(math.ceil(math.log2(len(x) + n_ir)))
    fr = np.fft.rfftfreq(size, 1 / SR)
    tone = 1 / (1 + (fr / 3800) ** 2)
    for c in range(2):
        ir = _noise(n_ir, 100 + c) * np.exp(-_t(n_ir) * 6.9 / rt)
        ir[:int(0.012 * SR)] *= np.linspace(0, 1, int(0.012 * SR))
        spec = np.fft.rfft(x[:, c], size) * np.fft.rfft(ir, size) * tone
        out[:, c] = np.fft.irfft(spec, size)[:len(x)] * (0.06 * wet * 5)
    return x * (1 - wet * 0.5) + out


def _write(path: Path, x: np.ndarray) -> None:
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def _speech_mask(tl: dict, n: int) -> np.ndarray:
    """1 while someone speaks, smoothed so the music ducks and comes back gently."""
    m = np.zeros(n)
    for s in tl["shots"]:
        a = int((s["start"] + s.get("lead", 0) - 0.05) * SR)
        b = int((s["start"] + s.get("lead", 0) + s.get("audio_dur", s["dur"])) * SR)
        m[max(a, 0):max(min(b, n), 0)] = 1
    k = int(0.35 * SR)
    c = np.cumsum(np.pad(m, (k + 1, k), mode="edge"))       # moving average via cumulative sums (np.convolve is O(n*k))
    return (c[k + k:k + k + n] - c[:n]) / (2 * k)


def _rms_db(x: np.ndarray, active: np.ndarray | None = None) -> float:
    v = x[active] if active is not None and active.any() else x
    return 20 * math.log10(float(np.sqrt(np.mean(v ** 2))) + 1e-9)


# ------------------------------------------------------------------------------------------ recorded tracks
def tracks(mood: str) -> list[Path]:
    """Recorded (own / CC0 / licensed) tracks the user dropped into assets/music/<mood>/."""
    d = LIB / mood
    return sorted(p for p in d.iterdir() if p.suffix.lower() in EXTS) if d.is_dir() else []


@functools.lru_cache(maxsize=16)
def _load(path: str, mtime: float) -> np.ndarray:
    """Decode a track to stereo float at SR (ffmpeg)."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", path, "-f", "f32le", "-ac", "2",
                        "-ar", str(SR), "-"], capture_output=True)
    if r.returncode or not r.stdout:
        raise SystemExit(f"ffmpeg could not read music track {path}: {r.stderr.decode(errors='replace')[-500:]}")
    return np.frombuffer(r.stdout, dtype="<f4").reshape(-1, 2).astype(np.float64)


def _recorded(path: Path, length: float, xfade: float = 3.0) -> np.ndarray:
    """The track trimmed to `length` seconds, looped with a crossfade when it is shorter, level-matched to the
    procedural score's loudness so moods switch without a jump."""
    x = _load(str(path), path.stat().st_mtime)
    n = int(length * SR)
    k = min(int(xfade * SR), len(x) // 3)
    out = x
    while len(out) < n and k > 0:                                  # loop: fade the end into the start
        head = out[-k:] * np.linspace(1, 0, k)[:, None] + x[:k] * np.linspace(0, 1, k)[:, None]
        out = np.concatenate([out[:-k], head, x[k:]])
    out = out[:n]
    if len(out) < n:
        out = np.pad(out, ((0, n - len(out)), (0, 0)))
    live = np.abs(out).max(axis=1) > 1e-4
    out = out * 10 ** ((MUSIC_DB - _rms_db(out, live)) / 20)
    fi = min(int(0.4 * SR), len(out))
    out[:fi] *= np.linspace(0, 1, fi)[:, None]
    return out


def credits(story: dict) -> list[str]:
    """Names of recorded tracks a story picked (assets/music/CREDITS.md has the license / attribution for each)."""
    f = LIB / ".picked" / f"{story.get('title', '')}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []


def moods_by_shot(story: dict) -> list[tuple[str, str]]:
    """[(shot id, mood)] with moods carried over; the first shot defaults from the story's ambient."""
    cur = "none" if story.get("ambient") == "none" else AUTO_MOOD.get(story.get("ambient", "bright"), "wonder")
    out = []
    for s in story.get("shots", []):
        cur = s.get("mood", cur)
        out.append((s["id"], cur))
    return out


def enabled(story: dict) -> bool:
    return story.get("music") not in ("none", False)


def build_score(story: dict, tl: dict, path: Path) -> Path | None:
    if not enabled(story):
        return None
    ctx = Ctx(story)
    total = tl["total"]
    start = {s["id"]: s["start"] for s in tl["shots"]}
    cues: list[list] = []                                    # [t0, mood]
    for sid, mood in moods_by_shot(story):
        if not cues or cues[-1][1] != mood:
            cues.append([start[sid], mood])
    n = int((total + 2.5) * SR)
    master = np.zeros((n, 2))                                # synthesized parts (get the reverb)
    rec = np.zeros((n, 2))                                   # recorded tracks (already have their own space)
    pick = random.Random(f"{story.get('title', '')}|{story.get('seed', 0)}|tracks")
    used: list[str] = []
    for i, (t0, mood) in enumerate(cues):
        t1 = cues[i + 1][0] if i + 1 < len(cues) else total
        if mood in SILENT:
            continue
        if mood not in MOODS:
            raise ValueError(f"unknown mood '{mood}' (have {ALL_MOODS})")
        files = tracks(mood)
        if files and ctx.recorded:
            fresh = [f for f in files if f.name not in used] or files    # never the same track twice while others remain
            f = pick.choice(fresh)
            used.append(f.name)
            seg = _recorded(f, t1 - t0 + 2.5)
            target = rec
        else:
            seg = _segment(ctx, mood, t1 - t0) * MOODS[mood]["level"]
            target = master
        env = np.ones(len(seg))
        if i:                                                # crossfade in (the first mood starts at once)
            fin = int(1.0 * SR)
            env[:fin] = np.linspace(0, 1, fin)
        end = int((t1 - t0) * SR)
        fout = int(1.2 * SR)
        s0 = max(end - int(0.3 * SR), 0)
        env[s0:s0 + fout] *= np.linspace(1, 0, len(env[s0:s0 + fout]))
        env[s0 + fout:] = 0
        a0 = int(t0 * SR)
        m = min(len(seg), n - a0)
        target[a0:a0 + m] += (seg * env[:, None])[:m]
    if used:
        (LIB / ".picked").mkdir(exist_ok=True)
        (LIB / ".picked" / f"{story.get('title', '')}.json").write_text(json.dumps(used), encoding="utf-8")
        print(f"[sm] music: recorded tracks {used}")
    if not np.any(master) and not np.any(rec):
        return None
    master = (_reverb(master) if np.any(master) else master) + rec
    cut = int(total * SR)
    master = master[:cut]
    fade = min(int(2.0 * SR), cut)
    master[-fade:] *= np.linspace(1, 0.15, fade)[:, None]    # the score settles under the last words
    live = np.abs(master).max(axis=1) > 1e-4
    master *= 10 ** ((MUSIC_DB - _rms_db(master, live)) / 20) * ctx.volume
    master *= (1 - (1 - DUCK) * _speech_mask(tl, len(master)))[:, None]
    master = np.tanh(master * 1.4) / 1.4
    _write(path, master)
    return path


# ------------------------------------------------------------------------------------------ ambience beds
def _lfo(n: int, rate: float, seed: int, lo: float = 0.4, hi: float = 1.0) -> np.ndarray:
    k = max(2, int(n / SR * rate) + 2)
    pts = np.random.default_rng(seed).uniform(lo, hi, k)
    return np.interp(np.linspace(0, k - 1, n), np.arange(k), pts)


def _chirp(f0: float, f1: float, dur: float) -> np.ndarray:
    n = int(dur * SR)
    t = _t(n)
    return np.sin(2 * np.pi * (f0 * t + (f1 - f0) * t * t / (2 * dur))) * np.sin(np.pi * t / dur) ** 1.5


def _scatter(n: int, seed: int, gap: tuple[float, float], make) -> np.ndarray:
    """Sparse events (birds, drips, crackles) at random times; make(rng) -> mono array."""
    rng = random.Random(seed)
    out = np.zeros(n)
    t = rng.uniform(0, gap[1])
    while t < n / SR - 0.5:
        ev = make(rng)
        a = int(t * SR)
        seg = ev[:max(0, n - a)]
        out[a:a + len(seg)] += seg
        t += rng.uniform(*gap)
    return out


def _song(r: random.Random) -> np.ndarray:
    """A short bird phrase: 2-4 chirps."""
    gap = np.zeros(int(0.07 * SR))
    parts = []
    for _ in range(r.randint(2, 4)):
        parts += [_chirp(r.uniform(2600, 4200), r.uniform(3200, 5200), r.uniform(0.05, 0.11)) * 0.7, gap]
    return np.concatenate(parts)


def _cricket(r: random.Random) -> np.ndarray:
    n = int(0.5 * SR)
    t = _t(n)
    return np.sin(2 * np.pi * r.uniform(4000, 4600) * t) * (np.sin(2 * np.pi * 24 * t) > 0) * np.sin(np.pi * t / 0.5) * 0.6


def _drip(r: random.Random) -> np.ndarray:
    t = _t(int(0.25 * SR))
    return np.sin(2 * np.pi * r.uniform(900, 1500) * t) * np.exp(-t * 22) * 0.6


def _crackle(r: random.Random) -> np.ndarray:
    t = _t(int(0.012 * SR))
    return _noise(len(t), r.randrange(10 ** 6)) * np.exp(-t * 300) * r.uniform(0.3, 1.0) * 2


def _bubble(r: random.Random) -> np.ndarray:
    return _chirp(r.uniform(300, 500), r.uniform(700, 1200), 0.12) * 0.5


def _bed(kind: str, n: int, seed: int) -> np.ndarray:
    """One ambience, stereo, any length."""
    chans = []
    for c in (0, 1):
        s = seed * 7 + c
        if kind == "wind":
            x = _band(n, 60, 700, s) * _lfo(n, 0.25, s) + 0.25 * _band(n, 700, 2500, s + 1) * _lfo(n, 0.3, s + 2, 0.1, 1)
        elif kind == "water":
            x = (_band(n, 250, 2600, s) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.23 * _t(n) + c)) * _lfo(n, 0.8, s, 0.5, 1)
                 + 0.5 * _band(n, 60, 250, s + 3))
        elif kind == "birds":
            x = _scatter(n, s, (0.6, 3.5), _song) * 1.2 + 0.4 * _band(n, 100, 900, s + 1) * _lfo(n, 0.2, s)
        elif kind == "room":
            x = _band(n, 80, 600, s) * 0.8 + 0.12 * np.sin(2 * np.pi * 100 * _t(n))
        elif kind == "night":
            x = _scatter(n, s, (0.4, 1.4), _cricket) + 0.5 * _band(n, 50, 500, s + 1) * _lfo(n, 0.15, s)
        elif kind == "underwater":
            x = _band(n, 40, 420, s) * _lfo(n, 0.3, s, 0.5, 1) + _scatter(n, s + 5, (0.8, 3.0), _bubble)
        elif kind == "crowd":
            x = _band(n, 250, 2400, s) * _lfo(n, 4.0, s, 0.3, 1) * _lfo(n, 0.4, s + 1, 0.6, 1)
        elif kind == "fire":
            x = _band(n, 40, 260, s) * 0.6 + _scatter(n, s, (0.03, 0.25), _crackle)
        elif kind == "cave":
            x = _band(n, 35, 180, s) * _lfo(n, 0.2, s, 0.6, 1) + _scatter(n, s + 9, (2.0, 6.0), _drip)
        elif kind == "rain":
            x = _band(n, 2500, 9000, s) * 0.8 + 0.5 * _band(n, 100, 500, s + 1) * _lfo(n, 0.1, s)
        else:
            raise ValueError(f"unknown bed '{kind}' (have {BEDS})")
        chans.append(x / (np.sqrt(np.mean(x ** 2)) + 1e-9))
    return np.stack(chans, axis=1)


BEDS = ["wind", "water", "birds", "room", "night", "underwater", "crowd", "fire", "cave", "rain"]


def sounds_by_shot(story: dict) -> list[tuple[str, str | None]]:
    sets = story.get("sets") or {}
    out = []
    for s in story.get("shots", []):
        k = s.get("bed") or (sets.get(s.get("location")) or {}).get("bed") or story.get("bed")
        out.append((s["id"], None if k in (None, "none") else k))
    return out


def build_bed(story: dict, tl: dict, path: Path) -> Path | None:
    span = {s["id"]: (s["start"], s["start"] + s["dur"]) for s in tl["shots"]}
    runs: list[list] = []                                    # [t0, t1, kind]
    for sid, kind in sounds_by_shot(story):
        if not kind:
            continue
        if runs and runs[-1][2] == kind and abs(runs[-1][1] - span[sid][0]) < 1e-3:
            runs[-1][1] = span[sid][1]
        else:
            runs.append([span[sid][0], span[sid][1], kind])
    if not runs:
        return None
    total = tl["total"]
    n = int(total * SR)
    master = np.zeros((n, 2))
    seed = int(hashlib.sha1(f"{story.get('title')}|{story.get('seed', 0)}".encode()).hexdigest()[:6], 16)
    pad = 0.8
    for i, (t0, t1, kind) in enumerate(runs):
        a, b = int(max(t0 - pad, 0) * SR), min(int((t1 + pad) * SR), n)
        x = _bed(kind, b - a, seed + i)
        env = np.ones(b - a)
        f = min(int(pad * 2 * SR), (b - a) // 2)
        env[:f] = np.linspace(0, 1, f)
        env[-f:] = np.minimum(env[-f:], np.linspace(1, 0, f))
        master[a:b] += x * env[:, None]
    master *= 10 ** (BED_DB / 20)
    _write(path, master)
    return path


def build(story: dict, tl: dict, work: Path) -> tuple[Path | None, Path | None]:
    """(music.wav, bed.wav) for this story's timeline; cached while nothing that shapes them has changed."""
    key = hashlib.sha1(json.dumps({
        "v": VERSION, "music": story.get("music"), "title": story.get("title"), "seed": story.get("seed"),
        "moods": moods_by_shot(story), "tracks": [(m, f.name, int(f.stat().st_mtime)) for m in sorted(MOODS) for f in tracks(m)],
        "sounds": sounds_by_shot(story),
        "tl": [(s["id"], round(s["start"], 2), round(s["dur"], 2), round(s.get("audio_dur", 0), 2),
                round(s.get("lead", 0), 2)) for s in tl["shots"]], "total": tl["total"]},
        sort_keys=True).encode()).hexdigest()
    stamp, mp, bp = work / "audio_bed.key", work / "music.wav", work / "bed.wav"
    if stamp.exists() and stamp.read_text() == key:
        return (mp if mp.exists() else None), (bp if bp.exists() else None)
    for p in (mp, bp):
        p.unlink(missing_ok=True)
    music = build_score(story, tl, mp)
    bed = build_bed(story, tl, bp)
    stamp.write_text(key)
    return music, bed
