"""Animated data overlays for explainers, drawn as ASS events in the same pass as the captions.

Shot fields (docs/real-story-schema.md "Numbers on screen"):
  "stats": [{"value": 60, "unit": "kg", "label": "CO2 per kg beef", "at": "beef", "on": "sixty", "highlight": true}]
      a number card pinned to a prop (by id, or a world point [x, y, z]) with a leader line and a dot; it pops in on
      the word "on" (default: the first number word of the line), counts up, and follows the prop as the camera moves.
      value may be a number or [low, high] (a range, "9-16"); "count": false shows it without counting.
  "chart": {"title": "kg CO2 per kg of food", "items": [{"label": "Beef", "value": 60, "highlight": true}, ...],
            "on": "beef", "place": "top" | "middle"}
      a bar-chart card whose bars grow in one after another while the values count up.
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
ORANGE, YELLOW, WHITE, INK = "&H1E8CFF&", "&H2AD4FF&", "&HFFFFFF&", "&H141414&"
CARD_ALPHA = 0x40                  # dark card, ~75% opaque
K = 0.5523                         # bezier circle constant

STYLES = ("Style: N,Arial Black,84,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1\n"
          "Style: L,Arial,40,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1\n"
          "Style: D,Arial,20,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1\n")

NUMBER_WORDS = {"zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven",
                "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty",
                "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety", "hundred", "thousand", "million",
                "billion", "half", "percent"}


def has_overlays(story: dict) -> bool:
    return any(s.get("stats") or s.get("chart") for s in story.get("shots", []))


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


def _width(text: str, size: float, black: bool) -> float:
    """Rough rendered width (Arial / Arial Black): good enough to size a card around the text."""
    w = 0.0
    for c in text:
        if c == " ":
            w += 0.28
        elif c in ",.":
            w += 0.32
        elif c.isdigit():
            w += 0.68 if black else 0.56
        elif c.isupper():
            w += 0.8 if black else 0.7
        else:
            w += 0.66 if black else 0.55
    return w * size


def _sep(unit: str) -> str:
    return "" if unit.startswith(("%", "x", "\u00d7")) else " "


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


def _stat_box(spec: dict) -> tuple[float, float]:
    _, fin = _stat_text(spec, 1.0)
    unit = spec.get("unit", "")
    nw = _width(fin, 84, True) + (_width(_sep(unit) + unit, 46, True) if unit else 0)
    lw = _width(spec.get("label", "").upper(), 34, False) * 1.08 if spec.get("label") else 0
    w = max(nw, lw) + 64
    h = 112 + (46 if spec.get("label") else 0)
    return w, h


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


def stat_events(c: dict, t: float, t_end: float) -> list[tuple[int, str, str]]:
    spec, dt = c["spec"], t - c["t0"]
    fade = min(_clamp(dt / 0.15, 0, 1), _clamp((t_end - t) / 0.2, 0, 1)) * c.get("vis", 1.0)
    pop = _out_back(dt / 0.35)
    hi = spec.get("highlight", False)
    accent = ORANGE
    ev = []
    cx, cy, w, h = c["cx"], c["cy"], c["w"], c["h"]
    if c["a"] is not None:                             # leader line + dot on the object
        ax, ay = c["a"]
        if c.get("side"):                              # card beside the object: line to its near edge
            tx, ty = (cx - w / 2 if ax < cx else cx + w / 2), cy
        else:
            tx, ty = cx, (cy + h / 2 if ay > cy else cy - h / 2)
        grow = _out_cubic(dt / 0.25)
        ex, ey2 = ax + (tx - ax) * grow, ay + (ty - ay) * grow
        if abs(ey2 - ay) + abs(ex - ax) > 6:
            lx, ty, d = _line(ax, ay, ex, ey2, 4)
            ev.append((1, "D", _shape(lx, ty, d, WHITE, fade * 0.9)))
        ring = _clamp(dt / 0.7, 0, 1)                  # one pulse ring when it lands
        if ring < 1:
            r = 12 + 34 * _out_cubic(ring)
            ev.append((1, "D", _shape(ax, ay, circle(r), accent, fade * (1 - ring) * 0.8, an=5)))
        ev.append((2, "D", _shape(ax, ay, circle(13), WHITE, fade, an=5, scale=pop)))
        ev.append((3, "D", _shape(ax, ay, circle(9), accent, fade, an=5, scale=pop)))
    s = pop
    ev.append((2, "D", _shape(cx, cy, rrect(w, h, 26), INK, fade, CARD_ALPHA, an=5, scale=s)))
    ev.append((3, "D", _shape(cx - (w / 2 - 6) * s, cy - (h / 2 - 22) * s, rrect(8, h - 44, 4), accent, fade,
                              scale=s)))                                     # accent bar on the card's left edge
    span = _clamp(t_end - c["t0"] - 0.4, 0.2, 0.9)      # the count always lands before the cut
    cur, _ = _stat_text(spec, _out_cubic(dt / span))
    unit = spec.get("unit", "")
    num = cur + (f"{{\\fs46}}{_sep(unit)}{unit}" if unit else "")
    ny = cy - (22 if spec.get("label") else 0) * s
    ev.append((4, "N", _text(cx + 4 * s, ny, num, YELLOW if hi else WHITE, fade, s)))
    if spec.get("label"):
        ev.append((4, "L", _text(cx + 4 * s, cy + (h / 2 - 40) * s,
                                 "{\\fs34\\fsp2}" + spec["label"].upper(), accent, fade, s)))
    return ev


# ---------------------------------------------------------------- bar chart card
def chart_events(spec: dict, t0: float, t: float, t_end: float) -> list[tuple[int, str, str]]:
    if t < t0:
        return []
    dt = t - t0
    items = spec.get("items", [])
    if not items:
        return []
    fade = min(_clamp(dt / 0.2, 0, 1), _clamp((t_end - t) / 0.2, 0, 1))
    s = 0.92 + 0.08 * _out_cubic(dt / 0.3)
    title = spec.get("title", "")
    row, x0c, wc = 96, 70, W - 140
    hc = 56 + (70 if title else 0) + row * len(items)
    yc = {"top": 190, "middle": 560}.get(spec.get("place", "top"), 190)
    cx, cy = W / 2, yc + hc / 2
    ev = [(2, "D", _shape(cx, cy, rrect(wc, hc, 30), INK, fade, CARD_ALPHA, an=5, scale=s))]

    def P(x, y):                                   # card-space point -> screen (scaled about the card centre)
        return cx + (x - cx) * s, cy + (y - cy) * s

    y = yc + 34
    if title:
        tx, ty = P(cx, y + 22)
        ev.append((4, "L", _text(tx, ty, "{\\fs36\\fsp2}" + title.upper(), ORANGE, fade, s)))
        y += 70
    lab_w = max(_width(it.get("label", ""), 44, False) for it in items) + 34
    vmax = max(max(it["value"]) if isinstance(it["value"], list) else it["value"] for it in items) or 1
    bx0, bx1 = x0c + 36 + lab_w, x0c + wc - 200
    for i, it in enumerate(items):
        ti = dt - 0.15 * i
        if ti < 0:
            y += row
            continue
        g = _out_cubic(ti / _clamp(t_end - t0 - 0.15 * i - 0.4, 0.2, 0.8))
        v = max(it["value"]) if isinstance(it["value"], list) else it["value"]
        ry = y + row / 2
        lx, ly = P(x0c + 36 + lab_w / 2 - 17, ry)
        ev.append((4, "L", _text(lx, ly, "{\\fs44}" + it.get("label", ""), WHITE, fade * _clamp(ti / 0.2, 0, 1), s)))
        bw = max(10.0, (bx1 - bx0) * v / vmax * g)
        hl = it.get("highlight", False)
        px, py = P(bx0, ry - 22)
        ev.append((3, "D", _shape(px, py, rrect(bw, 44, 12), ORANGE if hl else WHITE, fade,
                                  0 if hl else 0x30, scale=s)))
        cur, _ = _stat_text(it, g)
        unit = it.get("unit", spec.get("unit", ""))
        txt = cur + (f"{{\\fs34}}{_sep(unit)}{unit}" if unit else "")
        vx, vy = P(bx0 + bw + 20 + _width(cur, 50, True) / 2 + (_width(_sep(unit) + unit, 34, True) / 2 if unit else 0), ry)
        ev.append((4, "N", _text(vx, vy, "{\\fs50}" + txt, YELLOW if hl else WHITE, fade, s)))
        y += row
    return ev


# ---------------------------------------------------------------- one moment / whole video
def shot_events(shot: dict, tl_shot: dict | None, anchors: dict | None, t: float, dur: float, fps: float):
    """All overlay events of one shot at t seconds into it."""
    stats = [(sp, start_time(sp, tl_shot)) for sp in shot.get("stats", [])]
    ev = []
    for c in stat_layout(stats, t, t * fps + 1, anchors):
        ev += stat_events(c, t, dur)
    if shot.get("chart"):
        ev += chart_events(shot["chart"], start_time(shot["chart"], tl_shot), t, dur)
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
        if not (shot.get("stats") or shot.get("chart")):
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
        if (only and sid not in only) or not (shot.get("stats") or shot.get("chart")):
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
