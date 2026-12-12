"""Writes stories/what-your-dinner-does-to-the-planet/story.json in the new real style."""
import json
import random
import sys
from pathlib import Path

out = Path(sys.argv[1])
old = json.loads((out.parent / "story.v1-blocky.json").read_text(encoding="utf-8"))
rng = random.Random(4)

LAND = {"type": "land", "sky": "day"}
ROOM = {"type": "room"}
T = 0.78  # table top


def cam(target, dist, angle=0, height=None, move="push_in", amount=0.12, lens=32, **kw):
    c = {"target": target, "distance": dist, "angle": angle, "move": move, "amount": amount, "lens": lens}
    if height is not None:
        c["height"] = height
    c.update(kw)
    return c


shots = []


def shot(line, set_, props, camera, sfx=(), keywords=(), **kw):
    s = {"id": f"s{len(shots) + 1:02d}", "line": line, "set": set_, "props": props, "camera": camera,
         "sfx": [dict(x) for x in sfx]}
    if keywords:
        s["keywords"] = list(keywords)
    s.update(kw)
    shots.append(s)


# 1 hook
shot("Your burger has a dirty secret.", ROOM,
     [{"type": "plate", "pos": [0, 0, T]},
      {"type": "burger", "id": "burger", "pos": [0, 0, T + 0.012], "moves": [{"do": "drop", "at": 0.15, "height": 0.4,
                                                                            "dust": False}]}],
     cam("burger", 0.5, 25, T + 0.1, amount=0.15, lens=35),
     [{"type": "whoosh", "at": 0}, {"type": "thud", "at": 0.45}], ["secret"])
# 2 cow
shot("It starts with a cow.", {**LAND, "tufts": [0, 0, 9]},
     [{"type": "cow", "id": "cow", "pos": [0, 0], "turn": 20, "moves": [{"do": "drop", "at": 0.25, "height": 5}]}],
     cam("cow", 5.0, -12, 0.7, amount=0.15, look_up=-0.2),
     [{"type": "whoosh", "at": 0.1}, {"type": "thud", "at": 0.6}], ["cow"])
# 3 burps
MOUTH = [0.78, -1.35, 1.15]
shot("And cows burp. A lot.", {**LAND, "tufts": [0, 0, 8]},
     [{"type": "cow", "id": "cow", "pos": [0, 0], "turn": 30},
      {"type": "gas", "pos": MOUTH, "dir": [0.12, -0.12, 0.75], "bursts": [0.45, 1.05, 1.6], "per": 3,
       "size": 0.6, "life": 1.8, "density": 16, "color": "#b5c77f"}],
     cam([0.6, -1.2, 1.75], 3.2, 0, 1.5, move="orbit", amount=14),
     [{"type": "burp", "at": 0.45}, {"type": "burp", "at": 1.05}, {"type": "burp", "at": 1.6}], ["burp"])
# 4 methane
shot("That burp is methane. It traps far more heat than CO2.", {**LAND, "tufts": [0, 0, 8]},
     [{"type": "cow", "pos": [0, 0], "turn": 30},
      {"type": "gas", "id": "gas", "pos": MOUTH, "dir": [0.15, -0.25, 0.9], "rate": 5, "size": 1.1, "life": 3.0,
       "glow_at": 1.6, "glow": 4.0, "seed": 3}],
     cam("gas", 6.0, -35, 1.2, move="tilt_up", amount=1.5),
     [{"type": "riser", "at": 0.6}], ["methane", "heat"])
# 5 herd
herd = []
for i in range(14):
    x, y = rng.uniform(-9, 9), rng.uniform(-1, 16)
    herd.append({"type": "cow", "pos": [round(x, 2), round(y, 2)], "turn": rng.randint(-60, 60),
                 "moves": [{"do": "drop", "at": round(0.1 + i * 0.12, 2), "height": 6}]})
shot("Now add up every farm animal on Earth.", {**LAND, "tufts": [0, 4, 14]},
     herd + [{"type": "cow", "id": "lead", "pos": [0, -3], "turn": 10}],
     cam("lead", 9, -20, 3.5, move="pull_out", amount=0.25),
     [{"type": "thud", "at": 0.4}, {"type": "thud", "at": 0.9}, {"type": "thud", "at": 1.4}], ["every"])
# 6 balance
pan = 1.31
shot("Their gases warm the planet about as much as every car, plane and ship.", {**LAND, "tufts": [0, 0, 8]},
     [{"type": "balance", "id": "scale", "pos": [0, 0], "tilt": 0},
      {"type": "cow", "pos": [-1.5, 0, pan], "turn": 70, "scale": 0.38, "moves": [{"do": "drop", "at": 0.2,
                                                                                    "height": 3}]},
      {"type": "car", "pos": [1.35, -0.2, pan], "turn": 70, "scale": 0.2, "moves": [{"do": "drop", "at": 1.6,
                                                                                    "height": 3}]},
      {"type": "plane", "pos": [1.6, 0.15, pan + 0.28], "turn": 100, "scale": 0.09,
       "moves": [{"do": "drop", "at": 2.1, "height": 3}]},
      {"type": "ship", "pos": [1.45, 0.25, pan], "turn": 60, "scale": 0.06,
       "moves": [{"do": "drop", "at": 2.6, "height": 3}]}],
     cam("scale", 5.0, 40, 2.0, amount=0.08, look_up=-0.1),
     [{"type": "thud", "at": 0.6}, {"type": "pop", "at": 2.0}, {"type": "pop", "at": 2.5}, {"type": "pop", "at": 3.0}],
     ["car", "plane", "ship"])
# 7 land
shot("Then there's the land.", {**LAND, "tufts": False},
     [{"type": "plots", "id": "plots", "pos": [0, 0, 0.01], "n": 5, "size": 2.2, "share": 0.77,
       "moves": [{"do": "pop", "at": 0.1}]}],
     cam("plots", 11, -15, 10, move="orbit", amount=20), [{"type": "whoosh", "at": 0}], ["land"])
# 8 77%
shot("Seventy-seven percent of farmland feeds animals.", {**LAND, "tufts": False},
     [{"type": "plots", "id": "plots", "pos": [0, 0, 0.01], "n": 5, "size": 2.2, "share": 0.77, "glow": 0.6},
      {"type": "pointer", "pos": [-1.1, -1.1, 0.8], "scale": 1.6, "moves": [{"do": "pop", "at": 0.6}]}],
     cam("plots", 9, 20, 7, move="push_in", amount=0.12),
     [{"type": "sparkle", "at": 0.6}], ["animals"])
# 9 18% calories
shot("But they give us just eighteen percent of our calories.", ROOM,
     [{"type": "plate", "id": "plate", "pos": [0, 0, T], "scale": 2.2},
      {"type": "burger", "pos": [0.12, 0.05, T + 0.027], "scale": 0.7,
       "moves": [{"do": "pop", "at": 0.6}, {"do": "glow", "at": 1.2}]}],
     cam("plate", 0.9, 10, T + 0.75, move="push_in", amount=0.1, lens=35), [{"type": "pop", "at": 0.6}],
     ["calories"])
# 10 Amazon
trees = []
for i in range(10):
    x, y = -4 + (i % 5) * 2.0 + rng.uniform(-0.4, 0.4), 1.5 + (i // 5) * 2.4 + rng.uniform(-0.4, 0.4)
    trees.append({"type": "tree", "pos": [round(x, 2), round(y, 2)], "height": round(rng.uniform(6, 8), 1),
                  "seed": i, "moves": [{"do": "fall", "at": round(0.5 + i * 0.18, 2), "dir": rng.choice([60, 90, 120])}]})
shot("Cattle ranching is the top driver of Amazon deforestation.",
     {**LAND, "ground": "forest_floor", "tufts": [0, 0, 7]},
     trees + [{"type": "cow", "id": "cow", "pos": [0.5, -1.5], "turn": -20,
               "moves": [{"do": "drop", "at": 2.6, "height": 5}]}],
     cam("cow", 9, -10, 1.8, move="pull_out", amount=0.15, look_up=1.5),
     [{"type": "thud", "at": 1.2}, {"type": "thud", "at": 1.8}, {"type": "boom", "at": 2.4}], ["Amazon"])
# 11 runoff
shot("Manure and fertiliser wash into rivers,", {**LAND, "ground": "mud", "tufts": [0, -3, 6]},
     [{"type": "water_surface", "id": "river", "pos": [0, 4, 0.02], "size": [40, 6]},
      {"type": "cloud", "pos": [-1.2, 1.4, 0.05], "size": 0.7, "color": "#6b4a2a", "alpha": 0.9,
       "moves": [{"do": "slide", "from": [0, -3, 0], "dur": 1.2, "at": 0.3}]},
      {"type": "cloud", "pos": [1.0, 1.2, 0.05], "size": 0.6, "color": "#7a5a30", "alpha": 0.9, "seed": 7,
       "moves": [{"do": "slide", "from": [0, -3, 0], "dur": 1.2, "at": 0.8}]}],
     cam("river", 9, -10, 2.2, move="push_in", amount=0.1, look_up=-0.8), [{"type": "whoosh", "at": 0.3}],
     ["rivers"])
# 12 dead zones
shot("feeding algae that create dead zones in the ocean.", {**LAND, "ground": "sand", "tufts": False,
                                                            "treeline": False},
     [{"type": "water_surface", "id": "sea", "pos": [0, 0, 0.05], "size": [200, 200], "color": "#174a5e",
       "algae": 1.0, "algae_at": 0.2}],
     cam("sea", 10, 0, 3.5, move="push_in", amount=0.1, look_up=-1.0), [{"type": "sad", "at": 1.6}],
     ["dead", "zones"])
# 13 beef tower
shot("Per kilo, beef makes about sixty kilos of CO2.", ROOM,
     [{"type": "plate", "pos": [0, -0.25, T]},
      {"type": "burger", "pos": [0, -0.25, T + 0.012]},
      {"type": "co2", "id": "tower", "pos": [0, 0.1, T], "count": 60, "cols": 2, "size": 0.06, "build": 2.4,
       "at": 0.4}],
     cam("tower", 1.6, -20, T + 0.35, move="tilt_up", amount=0.45, lens=32),
     [{"type": "riser", "at": 0.4}], ["beef"])
# 14 chicken + peas
shot("Chicken? About six. Peas? Just one.", ROOM,
     [{"type": "co2", "pos": [-0.45, 0.15, T], "count": 60, "cols": 2, "size": 0.06},
      {"type": "plate", "pos": [-0.45, -0.2, T]}, {"type": "burger", "pos": [-0.45, -0.2, T + 0.012]},
      {"type": "co2", "pos": [0, 0.15, T], "count": 6, "cols": 2, "size": 0.06, "build": 0.4, "at": 0.3},
      {"type": "plate", "pos": [0, -0.2, T]},
      {"type": "chicken", "pos": [0, -0.2, T + 0.012], "scale": 0.22, "turn": 20, "moves": [{"do": "pop", "at": 0.2}]},
      {"type": "co2", "pos": [0.45, 0.15, T], "count": 1, "size": 0.06, "build": 0.1, "at": 1.7},
      {"type": "peas", "id": "peas", "pos": [0.45, -0.2, T], "moves": [{"do": "pop", "at": 1.5}]}],
     cam([0, 0, T + 0.2], 1.45, 0, T + 0.38, move="pan_right", amount=0.5, lens=32),
     [{"type": "pop", "at": 0.3}, {"type": "pop", "at": 1.6}, {"type": "tick", "at": 1.8}], ["chicken", "peas"])
# 15 no need to quit
shot("You don't have to quit burgers.", ROOM,
     [{"type": "plate", "pos": [0, 0, T]}, {"type": "burger", "id": "burger", "pos": [0, 0, T + 0.012],
                                            "moves": [{"do": "pop", "at": 0.1}]}],
     cam("burger", 0.55, -30, T + 0.12, move="orbit", amount=25, lens=35), [{"type": "pop", "at": 0.1}],
     ["quit"])
# 16 swap
shot("Swap beef for chicken or beans a few meals a week,", ROOM,
     [{"type": "plate", "pos": [-0.15, 0, T]},
      {"type": "burger", "pos": [-0.15, 0, T + 0.012], "moves": [{"do": "out", "at": 0.5}]},
      {"type": "burger", "patty": "bean", "pos": [-0.15, 0, T + 0.012], "moves": [{"do": "drop", "at": 0.8,
                                                                                  "height": 0.4, "dust": False}]},
      {"type": "beans", "id": "beans", "pos": [0.2, 0.08, T], "moves": [{"do": "pop", "at": 1.4}]}],
     cam([0.02, 0.03, T + 0.06], 0.8, 15, T + 0.25, amount=0.1, lens=35),
     [{"type": "whoosh", "at": 0.5}, {"type": "pop", "at": 1.0}, {"type": "pop", "at": 1.4}], ["beans"])
# 17 payoff
shot("and your dinner's footprint shrinks the most.", ROOM,
     [{"type": "plate", "pos": [0, -0.25, T]},
      {"type": "burger", "patty": "bean", "pos": [0, -0.25, T + 0.012]},
      {"type": "co2", "id": "tower", "pos": [0, 0.1, T], "count": 60, "cols": 2, "size": 0.06,
       "moves": [{"do": "out", "at": 0.5, "dur": 1.2}]}],
     cam("tower", 1.6, -20, T + 0.4, move="tilt_down", amount=0.4, lens=32),
     [{"type": "whoosh", "at": 0.5}, {"type": "ding", "at": "end-1.0"}], ["shrinks"])

story = {
    "title": old["title"], "format": "explainer", "style": "real", "seed": 21,
    "voice": "en-US-AndrewNeural", "rate": "+10%", "tight": True, "ambient": "bright",
    "characters": {}, "shots": shots, "idea": old["idea"],
}
out.write_text(json.dumps(story, indent=1), encoding="utf-8")
print(len(shots), "shots")
