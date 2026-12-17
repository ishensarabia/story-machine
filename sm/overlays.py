"""Animated data overlays for explainers, drawn as ASS events in the same pass as the captions.

Shot fields (docs/real-story-schema.md "Numbers on screen"):
  "stats": [{"value": 60, "unit": "kg", "label": "CO2 per kg beef", "at": "beef", "on": "sixty", "highlight": true}]
      a number card pinned to a prop (by id, or a world point [x, y, z]) with a leader line and a dot; it pops in on
      the word "on" (default: the first number word of the line), counts up, and follows the prop as the camera moves.
      value may be a number or [low, high] (a range, "9-16"); "count": false shows it without counting.
  "chart": {"title": "kg CO2 per kg of food", "items": [{"label": "Beef", "value": 60, "highlight": true}, ...],
            "on": "beef", "place": "top" | "middle"}
      a bar-chart card whose bars grow in one after another while the values count up.
  "title": {"lines": ["Habits.", {"text": "Social norms.", "color": "#c9dc7a", "size": 70}], "on": "word" | "after": true
            | "sec": 1.2, "key": ["norms"], "place": "top" | "middle", "size": 92}
      big animated typography: the words rise in one after another ("after" = once the line has been spoken).
Blender writes where each "at" prop is on screen (build/<q>/<shot>/anchors.json, every 2nd frame; stills:
build/stills/<shot>.anchors.json); without it a card sits in the top third of the frame.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

W, H = 1080, 1920
TOP, BOTTOM = 150, 1210            # cards stay above the caption band (one-word captions sit at ~1290-1400)
SEG = 2                            # frames per overlay step (positions/counters update every 2 frames)
ORANGE, YELLOW, WHITE, INK = "&H1E8CFF&", "&H2AD4FF&", "&HFFFFFF&", "&H231F1C&"
GREY = "&HB4ADA7&"                 # #A7ADB4 small context text
CARD_ALPHA = 0x14                  # charcoal card #1C1F23, ~92% opaque, thin light rim (explainer-reel look)
FONT = Path("C:/Windows/Fonts/ARLRDBD.TTF")
_FONTS: dict = {}
K = 0.5523                         # bezier circle constant

STYLES = ("Style: N,Arial Rounded MT Bold,84,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1\n"
          "Style: L,Arial Rounded MT Bold,40,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1\n"
          "Style: D,Arial Rounded MT Bold,20,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1\n")

NUMBER_WORDS = {"zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven",
                "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty",
                "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety", "hundred", "thousand", "million",
                "billion", "half", "percent"}


def read_time(spec: dict, chart: bool = False) -> float:
    """Seconds an overlay must stay on screen to be read: pop + count + reading the number (+ its meaning line)."""
    if chart:
        t = 2.2 + 0.2 * len(spec.get("items", []))
        return t + (1.0 if spec.get("insight") or spec.get("delta") else 0.0)
    return 1.5 + (1.0 if spec.get("means") or spec.get("vs") else 0.0)


def _title_lines(spec: dict) -> list[dict]:
    return [ln if isinstance(ln, dict) else {"text": ln} for ln in spec.get("lines", [])]


def title_start(spec: dict, tl_shot: dict | None) -> float:
    """When a title comes in: "sec", after the last spoken word ("after"), or on its word / 25% like the cards."""
    if spec.get("sec") is not None:
        return float(spec["sec"])
    if spec.get("after") and tl_shot and tl_shot.get("words"):
        return tl_shot["words"][-1]["end"] - tl_shot["start"] + 0.05
    return start_time(spec, tl_shot)


def title_read_time(spec: dict) -> float:
    n = sum(len(ln["text"].split()) for ln in _title_lines(spec))
    return float(spec.get("read") or max(1.5, 0.9 + 0.24 * n))


def min_shot_dur(shot: dict, tl_shot: dict) -> float:
    """Shortest shot (s) that keeps every stat/chart of it on screen for its read_time."""
    need = 0.0
    for sp in shot.get("stats", []):
        need = max(need, start_time(sp, tl_shot) + read_time(sp))
    if shot.get("chart"):
        need = max(need, start_time(shot["chart"], tl_shot) + read_time(shot["chart"], chart=True))
    if shot.get("title"):
        need = max(need, title_start(shot["title"], tl_shot) + title_read_time(shot["title"]))
    return need


def has_overlays(story: dict) -> bool:
    return any(s.get("stats") or s.get("chart") or s.get("title") for s in story.get("shots", []))


# ---------------------------------------------------------------- small helpers
def _clamp(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def _out_cubic(p):
    p = _clamp(p, 0.0, 1.0)
    return 1 - (1 - p) ** 3


def _out_back(p):
    p = _clamp(p, 0.0, 1.0)
    c = 1.9
    return 1 + (c + 1) * (p - 1) ** 3 + c * (p - 1) ** 2


def _alpha(opacity: float, base: int = 0) -> str:
    a = int(round(255 - (255 - base) * _clamp(opacity, 0.0, 1.0)))
    return f"&H{a:02X}&"


def _decimals(v) -> int:
    s = repr(float(v))
    return 0 if float(v).is_integer() else min(2, len(s.split(".")[1]))


def _fmt(v: float, dec: int) -> str:
    return f"{v:,.{dec}f}"


def _width(text: str, size: float, black: bool = False, bold: bool = True) -> float:
    """Rendered width in the overlay font (Arial Rounded MT Bold, measured with PIL); rough estimate without it."""
    if FONT.exists():
        try:
            from PIL import ImageFont
            key = round(size)
            if key not in _FONTS:
                _FONTS[key] = ImageFont.truetype(str(FONT), key)
            return _FONTS[key].getlength(text) * size / key
        except Exception:
            pass
    w = 0.0
    for c in text:
        if c == " ":
            w += 0.28
        elif c in ",.:;'":
            w += 0.3
        elif c.isdigit():
            w += 0.68 if black else 0.56
        elif c.isupper():
            w += 0.8 if black else (0.7 if bold else 0.66)
        elif c.isalpha():
            w += 0.64 if black else (0.56 if bold else 0.5)
        else:
            w += 0.6
    return w * size


def _sep(unit: str) -> str:
    return "" if unit.startswith(("%", "x", "\u00d7", "+")) else " "


def _num(v: float) -> str:
    return str(int(round(v)))


def rrect(w: float, h: float, r: float) -> str:
    """Rounded rectangle drawing with its bounding box at (0, 0)-(w, h)."""
    r = min(r, w / 2, h / 2)
    k = K * r
    n = _num
    return (f"m {n(r)} 0 l {n(w - r)} 0 b {n(w - r + k)} 0 {n(w)} {n(r - k)} {n(w)} {n(r)} "
            f"l {n(w)} {n(h - r)} b {n(w)} {n(h - r + k)} {n(w - r + k)} {n(h)} {n(w - r)} {n(h)} "
            f"l {n(r)} {n(h)} b {n(r - k)} {n(h)} 0 {n(h - r + k)} 0 {n(h - r)} "
            f"l 0 {n(r)} b 0 {n(r - k)} {n(r - k)} 0 {n(r)} 0")


def circle(r: float) -> str:
    """Circle drawing with its bounding box at (0, 0)-(2r, 2r)."""
    k, n, d = K * r, _num, 2 * r
    return (f"m {n(r)} 0 b {n(r + k)} 0 {n(d)} {n(r - k)} {n(d)} {n(r)} b {n(d)} {n(r + k)} {n(r + k)} {n(d)} "
            f"{n(r)} {n(d)} b {n(r - k)} {n(d)} 0 {n(r + k)} 0 {n(r)} b 0 {n(r - k)} {n(r - k)} 0 {n(r)} 0")


def _line(x1, y1, x2, y2, thick=4.0):
    """A straight segment as a thin quad: returns (left, top, drawing) with the drawing's box at (0, 0)."""
    dx, dy = x2 - x1, y2 - y1
    ln = max((dx * dx + dy * dy) ** 0.5, 1e-6)
    nx, ny = -dy / ln * thick / 2, dx / ln * thick / 2
    pts = [(x1 + nx, y1 + ny), (x2 + nx, y2 + ny), (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)]
    lx, ty = min(p[0] for p in pts), min(p[1] for p in pts)
    q = [(_num(x - lx), _num(y - ty)) for x, y in pts]
    return lx, ty, f"m {q[0][0]} {q[0][1]} l {q[1][0]} {q[1][1]} l {q[2][0]} {q[2][1]} l {q[3][0]} {q[3][1]}"


def _shape(x, y, drawing, colour, opacity, base_alpha=0, an=7, scale=1.0):
    return (f"{{\\an{an}\\pos({x:.1f},{y:.1f})\\bord0\\shad0\\1c{colour}\\1a{_alpha(opacity, base_alpha)}"
            f"\\fscx{scale * 100:.1f}\\fscy{scale * 100:.1f}\\p1}}{drawing}")


def _text(x, y, text, colour, opacity, scale=1.0):
    return (f"{{\\an5\\pos({x:.1f},{y:.1f})\\1c{colour}\\1a{_alpha(opacity)}"
            f"\\fscx{scale * 100:.1f}\\fscy{scale * 100:.1f}}}{text}")


# ---------------------------------------------------------------- timing + anchors
def _clean(w: str) -> str:
    return re.sub(r"[^a-z0-9\-]", "", w.lower())


def start_time(spec: dict, tl_shot: dict | None) -> float:
    """Seconds into the shot when an overlay appears: on its word "on", else the first number word, else 25%."""
    if not tl_shot:
        return 0.0
    words = tl_shot.get("words", [])
    on = _clean(str(spec.get("on", "")))
    for w in words:
        cw = _clean(w["word"])
        if (on and cw.startswith(on)) or (not on and (any(c.isdigit() for c in cw)
                                                      or any(p in NUMBER_WORDS for p in cw.split("-")))):
            return max(0.0, w["start"] - tl_shot["start"] - 0.05)
    if spec.get("from") is not None:
        return float(spec["from"]) * tl_shot["dur"]
    return 0.25 * tl_shot["dur"]


def anchor_key(at) -> str:
    return at if isinstance(at, str) else json.dumps(at)


def anchor_at(anchors: dict | None, key: str, frame: float):
    """Screen point (px) of anchor `key` at (fractional) frame, or None (not tracked / behind the camera)."""
    if not anchors or key not in anchors.get("points", {}):
        return None
    fr, pts = anchors["frames"], anchors["points"][key]
    if len(fr) == 1 or frame <= fr[0]:
        p = pts[0]
    elif frame >= fr[-1]:
        p = pts[-1]
    else:
        i = next(i for i in range(1, len(fr)) if fr[i] >= frame)
        u = (frame - fr[i - 1]) / max(fr[i] - fr[i - 1], 1e-6)
        p = [a + (b - a) * u for a, b in zip(pts[i - 1], pts[i])]
    if p[2] <= 0:
        return None
    return p[0] * W, (1 - p[1]) * H


# ---------------------------------------------------------------- stat callouts
def _stat_text(spec: dict, c: float) -> tuple[str, str]:
    """(number text at count progress c, final number text) incl. prefix; the unit is drawn smaller."""
    v = spec.get("value", 0)
    vals = v if isinstance(v, list) else [v]
    dec = max(_decimals(x) for x in vals)
    counting = spec.get("count", True)
    cur = "–".join(_fmt(x * (c if counting else 1), dec) for x in vals)
    fin = "–".join(_fmt(x, dec) for x in vals)
    pre = spec.get("prefix", "")
    return pre + cur, pre + fin


TONES = {"bad": "&H3C5AFF&", "good": "&H84DC3D&"}      # #FF5A3C red-orange / #3DDC84 green (ASS is BGR)


def _hex(c: str) -> str:
    """#RRGGBB -> ASS &HBBGGRR&"""
    c = c.lstrip("#")
    return f"&H{c[4:6]}{c[2:4]}{c[0:2]}&".upper()


def _accent(spec: dict) -> str:
    if spec.get("color"):
        return _hex(spec["color"])
    return TONES.get(spec.get("tone"), ORANGE)


def _top_value(v) -> float:
    return max(v) if isinstance(v, list) else v


def _icon(spec: dict) -> str | None:
    """Left-hand picture of the number: a ring that fills for a plain percentage, an arrow for a trend."""
    if spec.get("trend") in ("up", "down"):
        return spec["trend"]
    v = spec.get("value")
    if spec.get("unit") == "%" and not spec.get("prefix") and not isinstance(v, list) and 0 < v <= 100:
        return "ring"
    return None


def resolve_means(stats: list) -> None:
    """Fill each stat's plain-language line: its own "means", else a ratio against the stat named by "vs"
    (an "at" id in the same shot), computed from the two values ("10x more than chicken")."""
    by_at = {st.get("at"): st for st in stats if isinstance(st.get("at"), str)}
    for st in stats:
        st["_means"] = st.get("means", "")
        o = by_at.get(st.get("vs"))
        if st["_means"] or not o:
            continue
        mine, theirs = _top_value(st.get("value", 0)), _top_value(o.get("value", 0))
        if not mine or not theirs:
            continue
        r = mine / theirs
        name = o.get("label") or st["vs"]
        if r >= 1.5:
            st["_means"] = f"{r:.0f}× more than {name}" if r >= 3 else f"{r:.1f}× more than {name}"
        elif r <= 1 / 1.5:
            st["_means"] = f"{1 / r:.0f}× less than {name}" if 1 / r >= 3 else f"{1 / r:.1f}× less than {name}"


TILE, PAD = 112, 32                  # icon tile size, card padding


def _stat_box(spec: dict) -> tuple[float, float]:
    """Card: [icon tile] small grey label / big white number, then a progress-bar row (percentages) or a
    meaning line under both, full width."""
    _, fin = _stat_text(spec, 1.0)
    unit = spec.get("unit", "")
    nw = _width(fin, 88) + (_width(_sep(unit) + unit, 52) if unit else 0)
    lw = _width(_label(spec), 38)
    top_w = TILE + 26 + max(nw, lw)
    bar = _icon(spec) == "ring"
    bw = (_width(spec.get("_means") or "", 36) + 50 + _width(fin + " %", 36)) if bar else 0
    mw = _width(spec.get("_means", ""), 40) if spec.get("_means") and not bar else 0
    w = 2 * PAD + max(top_w, bw, mw, 340 if bar else 0)
    h = PAD + max(TILE, (46 if lw else 0) + 88) + (80 if bar else 0) + (64 if mw else 0) + PAD
    return w, h


def _label(spec: dict) -> str:
    """Small context line in sentence case ("protein per cup")."""
    t = spec.get("label", "")
    return t[:1].upper() + t[1:].lower() if t.isupper() else t


def _glyph(kind: str, size: float) -> str:
    """White glyph for the icon tile: arrow for trends, three rising bars otherwise."""
    if kind in ("up", "down"):
        return _arrow(size, kind == "up")
    u = size / 9
    n = _num
    return " ".join(f"m {n(x * 3.2 * u)} {n(size)} l {n(x * 3.2 * u + 2.2 * u)} {n(size)} "
                    f"l {n(x * 3.2 * u + 2.2 * u)} {n(size - hh * u)} l {n(x * 3.2 * u)} {n(size - hh * u)}"
                    for x, hh in ((0, 4), (1, 6.5), (2, 9)))


def _arc(cx, cy, r_out, r_in, frac, steps=72):
    """Filled ring segment from 12 o'clock clockwise over frac of a turn: (left, top, drawing)."""
    import math
    n = max(2, int(steps * frac) + 1)
    angs = [-math.pi / 2 + math.tau * frac * i / (n - 1) for i in range(n)]
    pts = [(cx + r_out * math.cos(a), cy + r_out * math.sin(a)) for a in angs]
    pts += [(cx + r_in * math.cos(a), cy + r_in * math.sin(a)) for a in reversed(angs)]
    lx, ty = min(q[0] for q in pts), min(q[1] for q in pts)
    d = "m " + " l ".join(f"{_num(x - lx)} {_num(y - ty)}" for x, y in pts)
    return lx, ty, d


def _arrow(size: float, up: bool) -> str:
    """Block arrow (shaft + head) in a size x size box."""
    n, sz = _num, size
    head, shaft = sz * 0.55, sz * 0.36
    if up:
        return (f"m {n(sz / 2)} 0 l {n(sz)} {n(head)} l {n(sz / 2 + shaft / 2)} {n(head)} l {n(sz / 2 + shaft / 2)} {n(sz)} "
                f"l {n(sz / 2 - shaft / 2)} {n(sz)} l {n(sz / 2 - shaft / 2)} {n(head)} l 0 {n(head)}")
    return (f"m {n(sz / 2)} {n(sz)} l {n(sz)} {n(sz - head)} l {n(sz / 2 + shaft / 2)} {n(sz - head)} "
            f"l {n(sz / 2 + shaft / 2)} 0 l {n(sz / 2 - shaft / 2)} 0 l {n(sz / 2 - shaft / 2)} {n(sz - head)} "
            f"l 0 {n(sz - head)}")


def stat_layout(stats: list, t: float, frame: float, anchors: dict | None) -> list:
    """Card centre + anchor point for each visible stat; cards placed above their anchors, pushed apart."""
    out = []
    for spec, t0 in stats:
        if t < t0:
            continue
        w, h = _stat_box(spec)
        a, vis, side = None, 1.0, False
        if spec.get("at") is not None and anchors:
            key = anchor_key(spec["at"])

            def on(f):
                q = anchor_at(anchors, key, f)
                return q if q is not None and 0 <= q[0] <= W and 0 <= q[1] <= H else None
            a = on(frame)
            vis = sum(on(frame - k) is not None for k in range(7)) / 7    # fades out as its prop leaves the frame
            if vis == 0:
                continue
            if a is None:                                  # just left: slide to the edge while fading, no line
                q = anchor_at(anchors, key, frame) or (W / 2, 430)
                a_pos = (_clamp(q[0], 0, W), _clamp(q[1], 0, H))
            else:
                a_pos = a
        if a is None and not (spec.get("at") is not None and anchors):
            cx, cy = W / 2, 430
        else:
            ax, ay = a_pos
            cx = _clamp(ax, w / 2 + 30, W - w / 2 - 30)
            cy = ay - 150 - h / 2
            if cy - h / 2 < TOP:                           # no room above: beside the object, not over it
                d = 1 if ax < W / 2 else -1
                cx = ax + d * (w / 2 + 80)
                cy = _clamp(ay + h / 2 + 10, TOP + h / 2, BOTTOM - h / 2)
                side = w / 2 + 30 <= cx <= W - w / 2 - 30
                if not side:                               # no room beside either: below
                    cx = _clamp(ax, w / 2 + 30, W - w / 2 - 30)
                    cy = ay + 150 + h / 2
            cy = _clamp(cy, TOP + h / 2, BOTTOM - h / 2)
        out.append({"spec": spec, "t0": t0, "w": w, "h": h, "cx": cx, "cy": cy, "a": a, "vis": vis, "side": side})
    out.sort(key=lambda c: c["cx"])
    for i in range(1, len(out)):                       # no overlapping cards: push right, else stack upward
        p, c = out[i - 1], out[i]
        gap = (p["cx"] + p["w"] / 2 + 18) - (c["cx"] - c["w"] / 2)
        if gap > 0 and abs(p["cy"] - c["cy"]) < (p["h"] + c["h"]) / 2 + 12:
            c["cx"] += gap
            over = c["cx"] + c["w"] / 2 + 24 - W
            if over > 0:
                c["cx"] -= over
                p["cx"] -= over
                if p["cx"] - p["w"] / 2 < 24:          # no room side by side: stack
                    p["cx"] += over
                    c["cx"] = _clamp(c["cx"], c["w"] / 2 + 24, W - c["w"] / 2 - 24)
                    c["cy"] = p["cy"] - (p["h"] + c["h"]) / 2 - 16
    return out


def _ltext(x, y, text, colour, opacity, scale=1.0):
    """Left-aligned (vertically centred) text."""
    return (f"{{\\an4\\pos({x:.1f},{y:.1f})\\1c{colour}\\1a{_alpha(opacity)}"
            f"\\fscx{scale * 100:.1f}\\fscy{scale * 100:.1f}}}{text}")


def stat_events(c: dict, t: float, t_end: float) -> list[tuple[int, str, str]]:
    spec, dt = c["spec"], t - c["t0"]
    fade = min(_clamp(dt / 0.15, 0, 1), _clamp((t_end - t) / 0.2, 0, 1)) * c.get("vis", 1.0)
    pop = 0.88 + 0.12 * _out_back(dt / 0.35)
    accent = _accent(spec)
    ncol = TONES.get(spec.get("tone")) or WHITE
    ev = []
    cx, cy, w, h = c["cx"], c["cy"], c["w"], c["h"]
    if c["a"] is not None:                             # thin white leader line + small dot on the object
        ax, ay = c["a"]
        if c.get("side"):
            tx, ty = (cx - w / 2 if ax < cx else cx + w / 2), cy
        else:
            tx, ty = cx, (cy + h / 2 if ay > cy else cy - h / 2)
        grow = _out_cubic(dt / 0.25)
        ex, ey2 = ax + (tx - ax) * grow, ay + (ty - ay) * grow
        if abs(ey2 - ay) + abs(ex - ax) > 6:
            lx, ly, d = _line(ax, ay, ex, ey2, 3)
            ev.append((1, "D", _shape(lx, ly, d, WHITE, fade * 0.95)))
        ring = _clamp(dt / 0.7, 0, 1)
        if ring < 1:
            ev.append((1, "D", _shape(ax, ay, circle(8 + 26 * _out_cubic(ring)), WHITE, fade * (1 - ring) * 0.6, an=5)))
        ev.append((2, "D", _shape(ax, ay, circle(12), WHITE, fade, an=5, scale=pop)))
        ev.append((3, "D", _shape(ax, ay, circle(8), accent, fade, an=5, scale=pop)))
    s = pop

    def P(x, y):
        return cx + (x - cx) * s, cy + (y - cy) * s

    left, top = cx - w / 2, cy - h / 2
    ev.append((2, "D", _shape(cx, cy, rrect(w + 5, h + 5, 37), WHITE, fade, 0xD8, an=5, scale=s)))   # light rim
    ev.append((2, "D", _shape(cx, cy, rrect(w, h, 34), INK, fade, CARD_ALPHA, an=5, scale=s)))
    span = _clamp(t_end - c["t0"] - 0.4, 0.2, 0.9)
    prog = _out_cubic(dt / span)
    icon = _icon(spec)
    tx0, ty0 = P(left + PAD, top + PAD)
    ev.append((3, "D", _shape(tx0, ty0, rrect(TILE, TILE, 28), accent, fade, scale=s)))
    gsz = 54
    gx, gy = P(left + PAD + TILE / 2, top + PAD + TILE / 2 + (0 if icon in ("up", "down") else 0))
    ev.append((4, "D", _shape(gx, gy, _glyph(icon or "bars", gsz), WHITE, fade, an=5, scale=s)))
    x_text = left + PAD + TILE + 26
    lab = _label(spec)
    block = (46 if lab else 0) + 88
    y = top + PAD + max(0, (TILE - block) / 2)
    if lab:
        px, py = P(x_text, y + 20)
        ev.append((5, "L", _ltext(px, py, "{\\fs38}" + lab, GREY, fade, s)))
        y += 46
    cur, fin = _stat_text(spec, prog)
    unit = spec.get("unit", "")
    num = "{\\fs88}" + cur + (f"{{\\fs52}}{_sep(unit)}{unit}" if unit else "")
    px, py = P(x_text, y + 58)
    ev.append((5, "N", _ltext(px, py, num, ncol, fade, s)))
    y = top + PAD + max(TILE, block)
    if icon == "ring":                                 # progress row: meaning left, percent right, slim bar
        frac = _clamp(spec["value"] / 100 * (prog if spec.get("count", True) else 1), 0, 1)
        px, py = P(left + PAD, y + 28)
        ev.append((5, "L", _ltext(px, py, "{\\fs36}" + (spec.get("_means") or ""), GREY, fade, s)))
        pct = f"{_fmt(spec['value'] * (prog if spec.get('count', True) else 1), _decimals(spec['value']))} %"
        px, py = P(left + w - PAD - _width(pct, 36), y + 28)
        ev.append((5, "L", _ltext(px, py, "{\\fs36}" + pct, WHITE, fade, s)))
        bw = w - 2 * PAD
        px, py = P(left + PAD, y + 58)
        ev.append((3, "D", _shape(px, py, rrect(bw, 14, 7), WHITE, fade, 0xD0, scale=s)))
        if frac > 0.01:
            ev.append((4, "D", _shape(px, py, rrect(max(14, bw * frac), 14, 7), accent, fade, scale=s)))
    elif spec.get("_means"):
        tm = min(span + 0.1, max(0.0, t_end - c["t0"] - 0.8))
        m = _clamp((dt - tm) / 0.3, 0, 1)
        if m > 0:
            px, py = P(left + PAD + 16 * (1 - _out_cubic(m)), y + 38)
            ev.append((5, "L", _ltext(px, py, "{\\fs40}" + spec["_means"], WHITE, fade * m, s)))
    return ev


# ---------------------------------------------------------------- bar chart card
def _delta(spec: dict) -> str:
    """Change from the first bar to the highlighted one, e.g. "-75%"."""
    items = spec.get("items", [])
    hl = next((it for it in items if it.get("highlight")), None)
    if not spec.get("delta") or not items or hl is None or hl is items[0]:
        return ""
    f, v = _top_value(items[0]["value"]), _top_value(hl["value"])
    if not f:
        return ""
    pct = (v - f) / f * 100
    return ("+" if pct > 0 else "−") + f"{abs(pct):.0f}%"


def chart_events(spec: dict, t0: float, t: float, t_end: float) -> list[tuple[int, str, str]]:
    if t < t0:
        return []
    dt = t - t0
    items = spec.get("items", [])
    if not items:
        return []
    fade = min(_clamp(dt / 0.2, 0, 1), _clamp((t_end - t) / 0.2, 0, 1))
    s = 0.92 + 0.08 * _out_cubic(dt / 0.3)
    accent = _accent(spec)
    title, delta, insight = spec.get("title", ""), _delta(spec), spec.get("insight", "")
    row, x0c, wc = 96, 70, W - 140
    hc = 56 + (70 if title or delta else 0) + row * len(items) + (62 if insight else 0)
    yc = {"top": 190, "middle": 560}.get(spec.get("place", "top"), 190)
    cx, cy = W / 2, yc + hc / 2
    ev = [(2, "D", _shape(cx, cy, rrect(wc + 4, hc + 4, 32), WHITE, fade, 0xD8, an=5, scale=s)),
          (2, "D", _shape(cx, cy, rrect(wc, hc, 30), INK, fade, CARD_ALPHA, an=5, scale=s))]

    def P(x, y):                                   # card-space point -> screen (scaled about the card centre)
        return cx + (x - cx) * s, cy + (y - cy) * s

    grow_t = [_clamp(t_end - t0 - 0.15 * i - 0.4, 0.2, 0.8) for i in range(len(items))]
    done = max(0.15 * i + g for i, g in enumerate(grow_t))      # when the last bar has finished growing
    after = _clamp((dt - done) / 0.3, 0, 1)
    y = yc + 34
    if title or delta:
        if title:
            tx, ty = P(x0c + 40, y + 22)
            ev.append((4, "L", _ltext(tx, ty, "{\\fs36}" + title, GREY, fade, s)))
        if delta and after > 0:                    # the change itself, as a badge, once the bars are in
            bw_, bh_ = _width(delta, 46, True) + 40, 62
            bx, by = P(x0c + wc - 30 - bw_ / 2, y + 22)
            pop = _out_back(after)
            ev.append((4, "D", _shape(bx, by, rrect(bw_, bh_, 31), accent, fade, an=5, scale=s * pop)))
            ev.append((5, "N", _text(bx, by, "{\\fs46}" + delta, INK, fade, s * pop)))
        y += 70
    lab_w = max(_width(it.get("label", ""), 44, False) for it in items) + 34
    vmax = max(_top_value(it["value"]) for it in items) or 1
    bx0, bx1 = x0c + 36 + lab_w, x0c + wc - 200
    for i, it in enumerate(items):
        ti = dt - 0.15 * i
        if ti < 0:
            y += row
            continue
        g = _out_cubic(ti / grow_t[i])
        v = _top_value(it["value"])
        ry = y + row / 2
        lx, ly = P(x0c + 36 + lab_w / 2 - 17, ry)
        ev.append((4, "L", _text(lx, ly, "{\\fs44}" + it.get("label", ""), WHITE, fade * _clamp(ti / 0.2, 0, 1), s)))
        bw = max(10.0, (bx1 - bx0) * v / vmax * g)
        hl = it.get("highlight", False)
        px, py = P(bx0, ry - 22)
        ev.append((3, "D", _shape(px, py, rrect(bw, 44, 12), accent if hl else WHITE, fade,
                                  0 if hl else 0x30, scale=s)))
        cur, _ = _stat_text(it, g)
        unit = it.get("unit", spec.get("unit", ""))
        txt = cur + (f"{{\\fs34}}{_sep(unit)}{unit}" if unit else "")
        vx, vy = P(bx0 + bw + 20 + _width(cur, 50, True) / 2 + (_width(_sep(unit) + unit, 34, True) / 2 if unit else 0), ry)
        ev.append((4, "N", _text(vx, vy, "{\\fs50}" + txt, (TONES.get(spec.get("tone")) or YELLOW) if hl else WHITE,
                                 fade, s)))
        y += row
    if insight and after > 0:                      # one-line takeaway under the bars
        tx, ty = P(x0c + 40 + 20 * (1 - _out_cubic(after)), y + 26)
        ev.append((4, "L", _ltext(tx, ty, "{\\fs38\\b0}" + insight, WHITE, fade * after, s)))
    return ev


# ---------------------------------------------------------------- big animated titles
IVORY, LIME = "#f6f0df", "#c9dc7a"
ASS_W = 0.864                       # libass sizes a font by its cell height: drawn width / PIL width at the same size


def title_events(spec: dict, t0: float, t: float, t_end: float) -> list[tuple[int, str, str]]:
    if t < t0:
        return []
    out = 1.0 if spec.get("stay") else _clamp((t_end - t) / 0.2, 0, 1)
    keys = {_clean(k) for k in spec.get("key", [])}
    ev, i = [], 0
    rows = []
    for ln in _title_lines(spec):
        size = ln.get("size", spec.get("size", 92))
        size *= min(1.0, 960 / max(1.0, _width(ln["text"], size) * ASS_W))
        rows.append((ln, size))
    y = {"top": 250, "middle": 620}.get(spec.get("place", "top"), 250) if not isinstance(spec.get("y"), (int, float)) \
        else spec["y"]
    for ln, size in rows:
        words = ln["text"].split()
        gap = (_width("n n", size) - 2 * _width("n", size)) * ASS_W
        x = W / 2 - (sum(_width(w, size) * ASS_W for w in words) + gap * (len(words) - 1)) / 2
        y = ln["y"] if "y" in ln else y + size * 0.62      # "y": this line's own height on the 1920 px frame
        i += ln.get("wait", 0)                             # "wait": extra beats before this line
        for w in words:
            ww = _width(w, size) * ASS_W
            p = _clamp((t - t0 - i * spec.get("beat", 0.11)) / 0.28, 0, 1)
            i += 1
            if p > 0:
                e = _out_cubic(p)
                col = _hex(ln.get("color") or (LIME if _clean(w) in keys else IVORY))
                a = _alpha(p * out)
                ev.append((6, "N", f"{{\\an5\\pos({x + ww / 2:.1f},{y + (1 - e) * 34:.1f})\\fs{size:.0f}\\1c{col}\\1a{a}"
                                   f"\\3c{_hex(ln.get('outline', '#1c1f23'))}\\3a{_alpha(p * out, 0x30)}\\bord{max(3, size * 0.055):.1f}\\blur1.2}}{w}"))
            x += ww + gap
        y += size * 0.62
    return ev


# ---------------------------------------------------------------- one moment / whole video
def shot_events(shot: dict, tl_shot: dict | None, anchors: dict | None, t: float, dur: float, fps: float):
    """All overlay events of one shot at t seconds into it."""
    specs = [dict(sp) for sp in shot.get("stats", [])]
    resolve_means(specs)
    stats = [(sp, start_time(sp, tl_shot)) for sp in specs]
    ev = []
    for c in stat_layout(stats, t, t * fps + 1, anchors):
        ev += stat_events(c, t, dur)
    if shot.get("chart"):
        ev += chart_events(shot["chart"], start_time(shot["chart"], tl_shot), t, dur)
    if shot.get("title"):
        ev += title_events(shot["title"], title_start(shot["title"], tl_shot), t, dur)
    return ev


def _ts(x: float) -> str:
    cs = int(round(x * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def ass_events(story: dict, tl: dict, frames_root: Path) -> list[str]:
    """Dialogue lines for every shot's overlays, one step per SEG frames (positions + counters change per step)."""
    shots = {s["id"]: s for s in story.get("shots", [])}
    fps, lines = tl["fps"], []
    for ts in tl["shots"]:
        shot = shots.get(ts["id"], {})
        if not (shot.get("stats") or shot.get("chart") or shot.get("title")):
            continue
        ap = frames_root / ts["id"] / "anchors.json"
        anchors = json.loads(ap.read_text(encoding="utf-8")) if ap.exists() else None
        n = int(round(ts["dur"] * fps))
        for k in range(0, n, SEG):
            t, t2 = k / fps, min(k + SEG, n) / fps
            for layer, style, text in shot_events(shot, ts, anchors, t, ts["dur"], fps):
                lines.append(f"Dialogue: {10 + layer},{_ts(ts['start'] + t)},{_ts(ts['start'] + t2)},{style},,0,0,0,,{text}")
    return lines


def burn_stills(story_dir: Path, stills_dir: Path, only: set | None = None) -> None:
    """Draw each shot's overlays (fully counted in) onto its still: <shot>.jpg keeps the clean render as
    <shot>.clean.jpg so a rerun of this step never stacks overlays."""
    story = json.loads((story_dir / "story.json").read_text(encoding="utf-8"))
    tlp = story_dir / "build" / "timeline.json"
    tl = json.loads(tlp.read_text(encoding="utf-8")) if tlp.exists() else {"shots": []}
    tls = {s["id"]: s for s in tl["shots"]}
    for shot in story.get("shots", []):
        sid = shot["id"]
        if (only and sid not in only) or not (shot.get("stats") or shot.get("chart") or shot.get("title")):
            continue
        img = stills_dir / f"{sid}.jpg"
        if not img.exists():
            continue
        clean = stills_dir / f"{sid}.clean.jpg"
        img.replace(clean)
        ap = stills_dir / f"{sid}.anchors.json"
        anchors = json.loads(ap.read_text(encoding="utf-8")) if ap.exists() else None
        dur = tls.get(sid, {}).get("dur", 3.0)
        t = dur - 0.25                                        # everything in, counters finished
        ev = shot_events(shot, tls.get(sid), anchors, t, dur, 30)
        head = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n[V4+ Styles]\n"
                "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
                "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
                "MarginL, MarginR, MarginV, Encoding\n" + STYLES
                + "\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
        ass = stills_dir / f"{sid}.overlay.ass"
        ass.write_text(head + "\n".join(f"Dialogue: {10 + l},0:00:00.00,0:00:05.00,{st},,0,0,0,,{tx}"
                                        for l, st, tx in ev) + "\n", encoding="utf-8")
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", clean.name, "-vf", f"ass={ass.name}", "-q:v", "2",
                            img.name], cwd=stills_dir, capture_output=True, text=True)
        ass.unlink(missing_ok=True)
        if r.returncode != 0:
            clean.replace(img)
            print(f"  [sm] overlay on still {sid} failed: {r.stderr.strip()[:300]}")
