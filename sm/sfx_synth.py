"""Layered sound-effect synthesis (numpy only, nothing to download).

The single-expression ffmpeg sounds in assemble.SFX are thin: one oscillator, no transient, no room. Here the
important types are rebuilt from layers, the way a sound designer would:

  click / transient   a few ms of filtered noise so the hit has an attack
  body                pitched, with a fast pitch drop (thuds, drums) or inharmonic partials (bells, glass)
  texture / tail      filtered noise that decays or sweeps (whooshes, risers, splashes)
  room                a generated stereo impulse response: early reflections + a tail that darkens as it decays

Every other type keeps its old ffmpeg sound as the source and only gets the room + clean fades.
`variants(kind, legacy)` -> list of rendered wav Paths (cached in build/sfx_cache/v<VERSION>/), used by assemble.py in
place of the aevalsrc tuples. Recorded files in assets/sfx/<type>/ still join the variants.

    python -m sm.sfx_synth            # render everything, print a level/spectrum table
    python -m sm.sfx_synth audition   # + output/sfx_audition.wav (every variant in turn) and sfx_audition.txt (order)
    SM_SFX=legacy                     # env: use the old ffmpeg sounds (A/B)
"""
from __future__ import annotations

import os
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

SR = 44100
VERSION = 2                                      # bump to re-render the cache
ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "build" / "sfx_cache"


# ------------------------------------------------------------------------------------------ primitives
def _t(d: float) -> np.ndarray:
    return np.arange(int(d * SR)) / SR


def _noise(n: int, rng: np.random.Generator) -> np.ndarray:
    return rng.standard_normal(n)


def _filt(x: np.ndarray, lo: float | None = None, hi: float | None = None, order: int = 2) -> np.ndarray:
    """Zero-phase Butterworth-shaped band limit (FFT): `lo` = high-pass corner, `hi` = low-pass corner."""
    n = len(x)
    X = np.fft.rfft(x, n * 2)
    f = np.fft.rfftfreq(n * 2, 1 / SR)[1:]
    H = np.ones(len(X))
    if hi:
        H[1:] *= 1 / np.sqrt(1 + (f / hi) ** (2 * order))
    if lo:
        H[1:] *= 1 / np.sqrt(1 + (lo / f) ** (2 * order))
        H[0] = 0
    return np.fft.irfft(X * H)[:n]


def _sweep(f0: float, f1: float, d: float, k: float) -> np.ndarray:
    """Sine whose frequency glides f0 -> f1 (exponential approach, rate k per second)."""
    t = _t(d)
    f = f1 + (f0 - f1) * np.exp(-k * t)
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


def _tone(f: float, d: float, decay: float, amp: float = 1.0) -> np.ndarray:
    t = _t(d)
    return amp * np.sin(2 * np.pi * f * t) * np.exp(-decay * t)


def _partials(f: float, d: float, ratios: list, amps: list, decays: list) -> np.ndarray:
    """Inharmonic modes (bells, glass, wood): each ratio rings with its own decay."""
    out = np.zeros(int(d * SR))
    for r, a, k in zip(ratios, amps, decays):
        if f * r < SR / 2.2:
            out += _tone(f * r, d, k, a)
    return out


def _bump(n: int, peak: float = 0.5, power: float = 2.0) -> np.ndarray:
    """Rise to a peak at `peak` (0..1 of the length) then fall: whoosh / swell envelope."""
    x = np.linspace(0, 1, n)
    return np.where(x < peak, np.sin(0.5 * np.pi * x / max(peak, 1e-3)),
                    np.cos(0.5 * np.pi * (x - peak) / max(1 - peak, 1e-3))) ** power


def _sat(x: np.ndarray, drive: float) -> np.ndarray:
    """Soft saturation: harmonics so low hits still read on a phone speaker."""
    return np.tanh(x * drive) / np.tanh(drive)


def _shape(x: np.ndarray, centre, width, n: int = 1024, hop: int = 256) -> np.ndarray:
    """Moving band-pass for noise (whoosh, wind, riser): STFT, gaussian band in log-frequency around
    centre(t) Hz, `width` octaves (both are callables of time in seconds or constants), overlap-add."""
    win = np.hanning(n)
    pad = np.pad(x, (n, n + hop))
    starts = np.arange(0, len(pad) - n, hop)
    f = np.fft.rfftfreq(n, 1 / SR)
    f[0] = 1.0
    y = np.zeros(len(pad))
    norm = np.zeros(len(pad))
    for s in starts:
        tc = (s + n / 2 - n) / SR
        fc = centre(tc) if callable(centre) else centre
        w = width(tc) if callable(width) else width
        g = np.exp(-0.5 * (np.log2(f / fc) / w) ** 2)
        y[s:s + n] += np.fft.irfft(np.fft.rfft(pad[s:s + n] * win) * g) * win
        norm[s:s + n] += win ** 2
    return (y / np.maximum(norm, 1e-6))[n:n + len(x)]


def _ir(rt: float, rng: np.random.Generator, bright: float = 0.6, predelay: float = 0.004) -> np.ndarray:
    """One channel of a generated room: early reflections, then a noise tail that gets darker as it decays."""
    n = int((rt * 1.25 + predelay + 0.05) * SR)
    t = np.arange(n) / SR
    h = np.zeros(n)
    for k in range(9):                                       # early reflections
        i = int((predelay + rng.uniform(0.003, 0.05)) * SR)
        if i < n:
            h[i] += rng.uniform(0.35, 0.8) * (0.82 ** k) * rng.choice([-1, 1])
    tail = _noise(n, rng) * np.exp(-6.91 * t / rt) * np.clip((t - predelay - 0.012) / 0.03, 0, 1)
    dark = _filt(tail, hi=900 + 700 * bright)
    bri = _filt(tail, hi=3000 + 6000 * bright)
    w = np.clip(t / rt, 0, 1) ** 0.7                         # later = darker
    h += bri * (1 - w) * 0.8 + dark * w
    return h / np.sqrt(np.sum(h ** 2) + 1e-12)


def _conv(x: np.ndarray, h: np.ndarray) -> np.ndarray:
    n = len(x) + len(h) - 1
    m = 1 << (n - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(h, m), m)[:n]


def _verb(x: np.ndarray, rt: float, wet: float, rng: np.random.Generator, bright: float = 0.6,
          predelay: float = 0.004) -> np.ndarray:
    """Mono dry + decorrelated stereo room -> (n, 2). `wet` is the room's level against the dry hit (0.3 subtle,
    0.8 roomy, 1.5 hall)."""
    L, R = _conv(x, _ir(rt, rng, bright, predelay)), _conv(x, _ir(rt, rng, bright, predelay))
    n = max(len(L), len(R), len(x))
    out = np.zeros((n, 2))
    out[:len(x), 0] += x
    out[:len(x), 1] += x
    out[:len(L), 0] += L * wet
    out[:len(R), 1] += R * wet
    return out


def _finish(x: np.ndarray, peak: float) -> np.ndarray:
    """Trim the silent end, fade the last 30 ms, normalise to `peak` (stereo)."""
    env = np.abs(x).max(axis=1)
    live = np.nonzero(env > env.max() * 10 ** (-60 / 20))[0]
    x = x[:live[-1] + 1]
    f = min(int(0.03 * SR), len(x))
    x[-f:] *= np.linspace(1, 0, f)[:, None]
    i = min(int(0.0015 * SR), len(x))
    x[:i] *= np.linspace(0, 1, i)[:, None]
    return x * (peak / (np.abs(x).max() + 1e-12))


def _write(path: Path, x: np.ndarray) -> None:
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def _read(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as w:
        raw = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float64) / 32768
        return raw.reshape(-1, w.getnchannels())


def _add(out: np.ndarray, sig: np.ndarray, at: float) -> None:
    """Mix `sig` into `out` starting at `at` seconds (clipped to the buffer)."""
    i = int(at * SR)
    if 0 <= i < len(out):
        m = min(len(sig), len(out) - i)
        out[i:i + m] += sig[:m]


# ------------------------------------------------------------------------------------------ recipes
# Each recipe: (rng) -> (dry mono signal, rt, wet, bright). One function per variant, listed per type.
def _thud(f0, f1, k, decay, sub=0.5, thump=0.5):
    def make(rng):
        d = 0.7
        t = _t(d)
        body = _sweep(f0, f1, d, k) * np.exp(-decay * t)
        low = np.sin(2 * np.pi * f1 * 0.5 * t) * np.exp(-decay * 0.6 * t) * sub
        th = _filt(_noise(len(t), rng), hi=500) * np.exp(-45 * t) * thump
        click = _filt(_noise(len(t), rng), lo=900, hi=4500) * np.exp(-320 * t) * 0.22
        return _sat(body + low + th + click, 1.7), 0.35, 0.5, 0.35
    return make


def _knock(f, ratios=(1, 2.37, 3.9), amps=(1, .6, .35), decays=(34, 50, 80), n_hits=1, gap=0.22):
    def make(rng):
        out = np.zeros(int((0.5 + gap * (n_hits - 1)) * SR))
        for h in range(n_hits):
            body = _partials(f * (1 + rng.uniform(-0.03, 0.03)), 0.5, list(ratios), list(amps), list(decays))
            click = _filt(_noise(int(0.5 * SR), rng), lo=1000, hi=4000) * np.exp(-420 * _t(0.5)) * 0.5
            _add(out, (body + click) * rng.uniform(0.85, 1.0), h * gap)
        return _sat(out, 1.3), 0.4, 0.55, 0.45
    return make


def _ding(notes, ratios=(1, 2.76, 5.4), amps=(1, .35, .12), decays=(2.6, 5, 9), d=1.9):
    def make(rng):
        out = np.zeros(int(d * SR))
        for f, at in notes:
            for det in (1.0, 1.0025):                        # two slightly detuned copies = shimmer
                _add(out, _partials(f * det, d, list(ratios), list(amps), list(decays)) * 0.5, at)
            _add(out, _filt(_noise(int(0.04 * SR), rng), lo=2500) * np.exp(-200 * _t(0.04)) * 0.15, at)
        return out, 1.4, 0.8, 0.85
    return make


def _pop(f0, f1, k, decay, extra=0.0, d=0.3):
    def make(rng):
        t = _t(d)
        body = _sweep(f0, f1, d, k) * np.exp(-decay * t)
        harm = _sweep(f0 * 2, f1 * 2, d, k) * np.exp(-decay * 1.4 * t) * 0.25
        click = _filt(_noise(len(t), rng), lo=3000) * np.exp(-700 * t) * 0.3
        air = _filt(_noise(len(t), rng), lo=2000, hi=7000) * np.exp(-60 * t) * extra
        return body + harm + click + air, 0.25, 0.4, 0.8
    return make


def _tick(f, decay, d=0.12, noise=0.25):
    def make(rng):
        t = _t(d)
        body = np.sin(2 * np.pi * f * t) * np.exp(-decay * t)
        body += 0.4 * np.sin(2 * np.pi * f * 2.43 * t) * np.exp(-decay * 1.5 * t)
        click = _filt(_noise(len(t), rng), lo=1500, hi=9000) * np.exp(-600 * t) * noise
        return body + click, 0.18, 0.35, 0.8
    return make


def _whoosh(f0, f1, d, width=0.9, peak=0.5, air=0.18):
    def make(rng):
        n = int(d * SR)
        x = _noise(n, rng)
        band = _shape(x, lambda t: f0 * (f1 / f0) ** min(max(t / d, 0), 1), width)
        band /= np.abs(band).max() + 1e-9
        hiss = _filt(x, lo=4500) * air
        return (band + hiss * 0.6) * _bump(n, peak, 1.6), 0.7, 0.5, 0.6
    return make


def _spray(puffs):
    """Trigger bottle: a short mist hiss per squeeze."""
    def make(rng):
        out = np.zeros(int((0.3 + 0.28 * puffs) * SR))
        for k in range(puffs):
            t = _t(0.28)
            hiss = _filt(_noise(len(t), rng), lo=1800, hi=7500) * np.clip(t / 0.015, 0, 1) * np.exp(-11 * t)
            _add(out, hiss * rng.uniform(0.85, 1), k * 0.28)
        return out, 0.2, 0.2, 0.6
    return make


def _boom(f0, f1, decay, d=1.6, crack=0.5):
    def make(rng):
        t = _t(d)
        body = _sweep(f0, f1, d, 6) * np.exp(-decay * t)
        rumble = _filt(_noise(len(t), rng), hi=160) * np.exp(-(decay * 0.9) * t) * 0.7
        cr = _filt(_noise(len(t), rng), lo=300, hi=3500) * np.exp(-26 * t) * crack
        return _sat(body + rumble + cr, 1.8), 1.8, 0.7, 0.3
    return make


def _riser(f0, f1, d, g0, g1):
    def make(rng):
        n = int(d * SR)
        noise = _shape(_noise(n, rng), lambda t: f0 * (f1 / f0) ** min(max(t / d, 0), 1), 1.1)
        noise /= np.abs(noise).max() + 1e-9
        t = _t(d)
        ph = 2 * np.pi * np.cumsum(g0 * (g1 / g0) ** (t / d)) / SR
        tone = (np.sin(ph) + 0.6 * np.sin(2 * ph * 1.004) + 0.3 * np.sin(3 * ph)) * 0.3
        return (noise * 0.7 + tone) * (t / d) ** 2.2, 0.8, 0.45, 0.6
    return make


def _gasp(d=0.45, f1=900, f2=2600):
    def make(rng):
        n = int(d * SR)
        x = _noise(n, rng)
        y = _filt(_shape(x, f1, 0.55) + 0.8 * _shape(x, f2, 0.45), lo=350)
        e = np.minimum(np.linspace(0, 1, n) / 0.25, 1) * np.linspace(1, 0.25, n) ** 1.5
        return y / (np.abs(y).max() + 1e-9) * e, 0.3, 0.3, 0.5
    return make


def _sparkle(freqs, step=0.07, d=1.3, decay=5.0):
    def make(rng):
        out = np.zeros(int(d * SR))
        for k, f in enumerate(freqs):
            v = _partials(f, d, [1, 2.76, 5.4], [1, .3, .1], [decay, decay * 1.9, decay * 3.2])
            _add(out, v * (0.7 + 0.3 * rng.random()) * 0.35, max(k * step + rng.uniform(-0.008, 0.008), 0))
        glit = _filt(_noise(len(out), rng), lo=6000) * np.exp(-9 * _t(d)) * 0.03
        return out + glit, 1.5, 0.9, 0.95
    return make


def _bell(f, ratios, amps, decays, d=3.0):
    def make(rng):
        v = _partials(f, d, ratios, amps, decays) * 0.4
        strike = _filt(_noise(int(d * SR), rng), lo=1200, hi=7000) * np.exp(-120 * _t(d)) * 0.35
        return v + strike, 2.0, 0.75, 0.7
    return make


def _chime(freqs, gap, ratios=(1, 2.0, 3.0, 4.2), amps=(1, .4, .2, .08), decays=(3.2, 5, 7, 10), d=1.7):
    def make(rng):
        out = np.zeros(int(d * SR))
        for k, f in enumerate(freqs):
            _add(out, _partials(f, d, list(ratios), list(amps), list(decays)) * 0.5, k * gap)
        return out, 1.3, 0.8, 0.85
    return make


def _magic(f0, f1, d=1.2, sparkles=14):
    def make(rng):
        t = _t(d)
        f = f0 * (f1 / f0) ** (t / d)
        ph = 2 * np.pi * np.cumsum(f * (1 + 0.012 * np.sin(2 * np.pi * 6 * t))) / SR
        tone = (np.sin(ph) + 0.5 * np.sin(2 * ph)) * _bump(len(t), 0.55, 1.4) * 0.25
        glit = np.zeros(len(t))
        for _ in range(sparkles):
            _add(glit, _tone(rng.uniform(3500, 9000), 0.25, 30, 0.12), rng.uniform(0.05, d * 0.85))
        return tone + glit, 1.3, 0.9, 0.9
    return make


def _zap(f0, f1, k, decay, fm=110, depth=900, d=0.5):
    def make(rng):
        t = _t(d)
        f = f1 + (f0 - f1) * np.exp(-k * t)
        ph = 2 * np.pi * np.cumsum(f + depth * np.sin(2 * np.pi * fm * t) * np.exp(-decay * t)) / SR
        burst = _filt(_noise(len(t), rng), lo=1500) * np.exp(-60 * t) * 0.3
        return np.sin(ph) * np.exp(-decay * t) * 0.7 + burst, 0.3, 0.3, 0.8
    return make


def _splash(decay, lo, hi, bubbles=4, d=0.9):
    def make(rng):
        t = _t(d)
        out = _filt(_noise(len(t), rng), lo=lo, hi=hi) * np.exp(-decay * t) * np.clip(t / 0.006, 0, 1) * 0.9
        for _ in range(bubbles):
            fr = rng.uniform(500, 1400)
            _add(out, _sweep(fr, fr * 2.2, 0.15, 25) * np.exp(-34 * _t(0.15)) * rng.uniform(0.15, 0.3),
                 rng.uniform(0.03, 0.45))
        return out, 0.5, 0.5, 0.7
    return make


def _crash(decay, lo, d=1.8):
    def make(rng):
        t = _t(d)
        body = _filt(_noise(len(t), rng), lo=lo, hi=11000) * np.exp(-decay * t) * np.clip(t / 0.003, 0, 1)
        metal = np.zeros(len(t))
        for _ in range(14):
            metal += _tone(rng.uniform(2500, 9500), d, rng.uniform(3, 7), rng.uniform(0.02, 0.06))
        thump = _filt(_noise(len(t), rng), hi=220) * np.exp(-18 * t) * 0.5
        return body * 0.6 + metal + thump, 1.2, 0.65, 0.7
    return make


def _steps(count, gap, f0=140, f1=68):
    def make(rng):
        out = np.zeros(int((gap * count + 0.25) * SR))
        for k in range(count):
            t = _t(0.25)
            body = _sweep(f0 * rng.uniform(0.9, 1.12), f1, 0.25, 55) * np.exp(-32 * t)
            th = _filt(_noise(len(t), rng), hi=450) * np.exp(-40 * t) * 0.5
            sc = _filt(_noise(len(t), rng), lo=1200, hi=5000) * np.exp(-75 * t) * 0.18
            _add(out, (body + th + sc) * rng.uniform(0.75, 1.0), max(k * gap + rng.uniform(-0.01, 0.01), 0))
        return _sat(out, 1.4), 0.35, 0.45, 0.4
    return make


def _drum(f0, f1, k, decay, ring=110):
    def make(rng):
        t = _t(0.9)
        body = _sweep(f0, f1, 0.9, k) * np.exp(-decay * t)
        skin = _filt(_noise(len(t), rng), lo=300, hi=2500) * np.exp(-34 * t) * 0.3
        rg = np.sin(2 * np.pi * ring * t) * np.exp(-11 * t) * 0.3
        return _sat(body + skin + rg, 1.5), 0.8, 0.7, 0.4
    return make


def _heartbeat(f=90):
    def make(rng):
        out = np.zeros(int(0.8 * SR))
        for at, g in ((0.0, 1.0), (0.23, 0.75)):
            t = _t(0.4)
            b = _sweep(f, 46, 0.4, 40) * np.exp(-17 * t) * g
            b += _filt(_noise(len(t), rng), hi=300) * np.exp(-50 * t) * 0.3 * g
            _add(out, b, at)
        return _sat(out, 1.5), 0.4, 0.4, 0.3
    return make


def _rumble(d, hi):
    def make(rng):
        n = int(d * SR)
        x = _filt(_noise(n, rng), lo=22, hi=hi)
        x = x * (0.7 + 0.3 * np.sin(2 * np.pi * 7 * _t(d) + rng.uniform(0, 6))) * _bump(n, 0.4, 1.3)
        return _sat(x / (np.abs(x).max() + 1e-9), 1.6), 1.0, 0.35, 0.2
    return make


def _wind(d, base, spread):
    def make(rng):
        n = int(d * SR)
        x = _noise(n, rng)
        wob = _filt(_noise(int(d * 100) + 8, rng), hi=1.2)         # slow random drift of the band
        wob = wob / (np.abs(wob).max() + 1e-9)

        def centre(t):
            return base * 2 ** (spread * wob[min(int(t * 100), len(wob) - 1)])

        y = _shape(x, centre, 0.9)
        y /= np.abs(y).max() + 1e-9
        return y * _bump(n, 0.45, 2.0), 0.6, 0.35, 0.4
    return make


def _swell(freqs, d, lp):
    def make(rng):
        t = _t(d)
        out = np.zeros(len(t))
        for f in freqs:
            for det in (0.994, 1.0, 1.007):
                ph = 2 * np.pi * f * det * t + rng.uniform(0, 6)
                out += (np.sin(ph) + 0.4 * np.sin(2 * ph) + 0.2 * np.sin(3 * ph)) * 0.12
        return _filt(out, hi=lp) * (t / d) ** 2, 1.5, 0.8, 0.5
    return make


_BELL_R = [0.5, 1, 1.19, 1.56, 2, 2.51, 3.01, 4.1]
_BELL_A = [.5, 1, .6, .4, .5, .25, .2, .1]

# type -> (variant recipes, peak level of the finished file). Types not listed keep their ffmpeg sound + the room.
RECIPES: dict[str, tuple[list, float]] = {
    "thud": ([_thud(120, 52, 35, 14), _thud(150, 60, 45, 18), _thud(95, 45, 25, 10, 0.7),
              _thud(185, 72, 60, 26, 0.3)], 0.9),
    "knock": ([_knock(190), _knock(250, (1, 2.1, 3.4), (1, .5, .3), (40, 60, 90)), _knock(170, n_hits=2, gap=0.2)],
              0.85),
    "ding": ([_ding([(1318.5, 0)]), _ding([(1046.5, 0)], decays=(3.2, 6, 10)), _ding([(1175, 0), (1568, 0.13)])], 0.6),
    "pop": ([_pop(380, 1900, 60, 28, 0.1), _pop(900, 320, 50, 24), _pop(300, 1500, 40, 35, 0.15),
             _pop(700, 1100, 80, 38, 0.05)], 0.75),
    "tick": ([_tick(2400, 110), _tick(1900, 130, noise=0.35)], 0.7),
    "click": ([_tick(1700, 220, 0.08, 0.3), _tick(1200, 260, 0.08, 0.4)], 0.7),
    "whoosh": ([_whoosh(260, 1300, 0.5, 1.3, 0.45, 0.06), _whoosh(1200, 300, 0.45, 1.3, 0.35, 0.06),
                _whoosh(350, 900, 0.6, 1.4, 0.5, 0.05)], 0.6),
    "spray": ([_spray(1), _spray(2)], 0.4),
    "boom": ([_boom(80, 30, 2.6), _boom(65, 26, 2.2, 1.8, 0.7)], 0.95),
    "riser": ([_riser(250, 7000, 1.2, 110, 440), _riser(180, 6000, 1.4, 82, 330)], 0.6),
    "gasp": ([_gasp()], 0.75),
    "sparkle": ([_sparkle([1568, 2093, 2637]), _sparkle([2637, 2093, 1568], 0.07),
                 _sparkle([2093, 2349, 2637, 3136], 0.05, decay=6)], 0.55),
    "bell": ([_bell(880, _BELL_R, _BELL_A, [1.1, 1.6, 2, 2.4, 3, 3.6, 4.4, 6]),
              _bell(660, _BELL_R, _BELL_A, [0.9, 1.4, 1.8, 2.2, 2.8, 3.4, 4.2, 6], 3.2)], 0.6),
    "chime_up": ([_chime([523, 659, 784], 0.1), _chime([392, 494, 659], 0.12)], 0.55),
    "chime_down": ([_chime([784, 659, 523], 0.12)], 0.55),
    "magic": ([_magic(700, 2200), _magic(1000, 3000, 1.3)], 0.55),
    "zap": ([_zap(3200, 300, 14, 8), _zap(2400, 200, 10, 6, 70, 700, 0.55)], 0.7),
    "splash": ([_splash(9, 1500, 7000), _splash(6, 1000, 6000, 5, 1.0)], 0.8),
    "crash": ([_crash(5, 1500), _crash(3.5, 900, 2.0)], 0.85),
    "footsteps": ([_steps(3, 0.28), _steps(4, 0.22, 170, 80)], 0.85),
    "drum": ([_drum(160, 66, 22, 7), _drum(130, 55, 18, 6, 90)], 0.9),
    "heartbeat": ([_heartbeat()], 0.9),
    "rumble": ([_rumble(2.5, 110), _rumble(3.2, 90)], 0.8),
    "wind": ([_wind(1.8, 480, 0.7), _wind(2.4, 330, 0.8)], 0.7),
    "swell": ([_swell([196, 247, 294], 1.6, 1800), _swell([147, 175, 220], 2.0, 1500)], 0.5),
}
# legacy ffmpeg sounds that only get the room: type -> (rt seconds, wet)
LEGACY_ROOM = {"default": (0.45, 0.3), "sting": (1.4, 0.5), "sad": (1.0, 0.45), "whistle": (0.6, 0.35),
               "fall": (0.7, 0.35), "creak": (0.5, 0.3), "burp": (0.25, 0.15), "alarm": (0.3, 0.15),
               "cheer": (0.8, 0.35), "roar": (1.2, 0.4), "bubbles": (0.4, 0.3)}


# ------------------------------------------------------------------------------------------ rendering
def _legacy_wav(expr: str, dur: float, post: str) -> np.ndarray:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
                        f"aevalsrc='{expr}':d={dur}:s={SR},{post}", "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                       capture_output=True)
    if r.returncode or not r.stdout:
        raise SystemExit(f"ffmpeg could not render a legacy sfx: {r.stderr.decode(errors='replace')[-500:]}")
    return np.frombuffer(r.stdout, dtype="<f4").astype(np.float64)


def _render(kind: str, i: int, legacy: list) -> np.ndarray:
    seed = sum(ord(c) * 31 ** k for k, c in enumerate(f"{kind}|{i}|{VERSION}")) % (2 ** 32)
    rng = np.random.default_rng(seed)
    if kind in RECIPES:
        makers, peak = RECIPES[kind]
        dry, rt, wet, bright = makers[i](rng)
        return _finish(_verb(dry, rt, wet, rng, bright), peak)
    expr, dur, post = legacy[i]
    dry = _legacy_wav(expr, dur, post)
    rt, wet = LEGACY_ROOM.get(kind, LEGACY_ROOM["default"])
    return _finish(_verb(dry, rt, wet, rng, 0.5), min(max(float(np.abs(dry).max()), 0.5), 0.9))


def variants(kind: str, legacy: list) -> list[Path]:
    """Rendered wav Paths for one sfx type (the recipe's variants, else one per legacy ffmpeg variant)."""
    count = len(RECIPES[kind][0]) if kind in RECIPES else len(legacy)
    out = []
    for i in range(count):
        p = CACHE / f"v{VERSION}" / f"{kind}_{i}.wav"
        if not p.exists():
            _write(p, _render(kind, i, legacy))
        out.append(p)
    return out


def enabled() -> bool:
    return os.environ.get("SM_SFX", "").lower() != "legacy"


# ------------------------------------------------------------------------------------------ report / audition
def _report(kind: str, i: int, x: np.ndarray) -> str:
    m = x.mean(axis=1)
    rms = 20 * np.log10(np.sqrt(np.mean(m ** 2)) + 1e-9)
    sp = np.abs(np.fft.rfft(m)) ** 2
    f = np.fft.rfftfreq(len(m), 1 / SR)
    cen = float((f * sp).sum() / (sp.sum() + 1e-12))
    return f"{kind + '_' + str(i):<16}{len(m) / SR:5.2f}s  peak {np.abs(x).max():.2f}  rms {rms:6.1f} dB  centroid {cen:6.0f} Hz"


def main(argv: list[str]) -> None:
    from sm import assemble
    audition = "audition" in argv
    seq, names = [], []
    for kind in sorted(assemble.SFX):
        for i, p in enumerate(variants(kind, assemble.SFX[kind])):
            x = _read(p)
            print(_report(kind, i, x))
            if audition:
                seq += [x * 0.8, np.zeros((int(0.5 * SR), 2))]
                names.append(f"{len(names) + 1:>3}  {kind}_{i}")
    if audition:
        out = ROOT / "output"
        out.mkdir(exist_ok=True)
        _write(out / "sfx_audition.wav", np.concatenate(seq))
        (out / "sfx_audition.txt").write_text("\n".join(names), encoding="utf-8")
        print(f"wrote {out / 'sfx_audition.wav'} ({len(names)} sounds, 0.5 s apart, order in sfx_audition.txt)")


if __name__ == "__main__":
    main(sys.argv[1:])
