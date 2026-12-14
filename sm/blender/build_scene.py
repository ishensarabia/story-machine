"""Blender entry point: build + render shots from a story.

    blender -b --factory-startup -P sm/blender/build_scene.py -- --story S --out DIR
            [--timeline T] [--quality preview|final] [--shots s01,s02] [--still]
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
import kit  # noqa: E402
import terrain  # noqa: E402
import real  # noqa: E402
import real_props  # noqa: E402
import toon  # noqa: E402

kit.PROPS.update(terrain.PROPS)
REAL = False         # story "style": "real" (docs/real-look.md): textures, HDRI sky, mid-poly props, moves
TOON = False         # story "style": "toon": the real scene re-shaded as a cel-shaded cartoon (toon.py)


def use_real():
    global REAL
    REAL = True
    kit.SETS.update(real.SETS)
    kit.PROPS.update(real.PROPS)
    kit.PROPS.update(real_props.PROPS)
    kit.TEXMAT = real.pbr

FPS = 30


def expand_props(story: dict, shot: dict) -> list:
    """Props with {"use": "<group>"} entries replaced by story["groups"][group] (shared sets for explainers)."""
    out = []
    for p in shot.get("props", []):
        if "use" in p:
            if p["use"] not in story.get("groups", {}):
                raise KeyError(f"prop group '{p['use']}' not in story groups {sorted(story.get('groups', {}))}")
            out += story["groups"][p["use"]]
        else:
            out.append(p)
    return out


def _label(spec: dict, i: int) -> str:
    what = spec.get("id") or spec.get("model") or spec.get("kind") or spec.get("who") or str(spec.get("text", ""))[:14]
    kind = spec.get("type", "cast")
    return (f"{kind} '{what}' #{i}" if what else f"{kind} #{i}").replace(chr(10), " ")


ID_OBJS: dict = {}     # prop id -> the objects it built (for on-screen number anchors)


def write_anchors(shot: dict, cam, frames: int, path: str, still: bool) -> None:
    """Screen position (0..1, from bottom-left, + depth) of each stat's "at" (prop id: top centre of its box, or a
    world point) every 2nd frame, for the overlay cards drawn at assembly (sm/overlays.py)."""
    from bpy_extras.object_utils import world_to_camera_view
    want = {}
    for st in shot.get("stats", []):
        at = st.get("at")
        if isinstance(at, str) and at in ID_OBJS:
            want[at] = ("id", at, st.get("anchor", "top"))
        elif isinstance(at, list) and len(at) == 3:
            want[json.dumps(at)] = ("pt", at, None)
    if not want:
        return
    sc = bpy.context.scene
    keep = sc.frame_current
    fr = [keep] if still else sorted(set(range(1, frames + 1, 2)) | {frames})
    out = {"frames": fr, "points": {k: [] for k in want}}
    for f in fr:
        sc.frame_set(f)
        for k, (kind, at, where) in want.items():
            if kind == "id":
                lo, hi = kit._world_bbox(ID_OBJS[at])
                co = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, hi.z if where == "top" else (lo.z + hi.z) / 2))
            else:
                co = Vector(at)
            v = world_to_camera_view(sc, cam, co)
            out["points"][k].append([round(v.x, 4), round(v.y, 4), round(v.z, 3)])
    sc.frame_set(keep)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f)


def build_shot(story: dict, shot: dict, groups: list | None = None) -> tuple[dict, list]:
    """groups (optional) collects (label, objects) per prop / cast member for the clipping check."""
    targets = {}
    set_spec = shot.get("set", {"type": "street"})
    kit.SETS[set_spec.get("type", "street")](set_spec, story, targets)
    groups = [] if groups is None else groups
    for i, p in enumerate(expand_props(story, shot)):
        if p["type"] not in kit.PROPS:
            raise KeyError(f"unknown prop type '{p['type']}'; have {sorted(kit.PROPS)}")
        before = set(bpy.data.objects)
        root, focus = kit.PROPS[p["type"]](p)
        groups.append((_label(p, i), [o for o in bpy.data.objects if o not in before]))
        if p.get("id"):
            targets[p["id"]] = focus
            ID_OBJS[p["id"]] = groups[-1][1]
        if p.get("appear") and not (p["type"] == "arrow" and p.get("anim") == "grow"):
            kit.appear(root, p["appear"])
        if p.get("moves"):
            real.animate(root, p)
    actors = []
    for i, c in enumerate(shot.get("cast", [])):
        before = set(bpy.data.objects)
        look = story.get("characters", {}).get(c["who"], {})
        if look.get("model"):                      # custom-model character: clips stand in for poses
            clips = look.get("clips", {})
            clip = c.get("clip") or clips.get(c.get("anim") or c.get("pose", "stand"))
            spec = {"model": look["model"], "pos": c.get("pos", [0, 0]), "turn": c.get("turn", 0), "anim": clip}
            if look.get("height"):
                spec["height"] = look["height"]
            root, focus = kit.model(spec)
            limbs = None if clip else kit.rig_limbs(root, c.get("pose", "stand"))
            if limbs:                              # auto-rigged: kit poses + walk/wave animation drive its bones
                actors.append((root, limbs, c))
            else:
                actors.append((root, None, {**c, "_has_clip": bool(clip)}))
        else:
            root, limbs, focus = kit.character(c, look)
            actors.append((root, limbs, c))
        targets[c.get("id", c["who"])] = focus
        groups.append((_label({**c, "type": "cast"}, i), [o for o in bpy.data.objects if o not in before]))
    return targets, actors


def _surface(objs, tol):
    """World-space triangles of a group's visible meshes, pulled `tol` inward along the normals so surfaces that
    merely touch (a cone standing on a box) don't count. Returns (BVHTree, lo, hi) or None."""
    import numpy as np
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    verts, tris, off = [], [], 0
    for o in objs:
        if o.type != "MESH" or o.hide_render:
            continue
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        n = len(me.vertices)
        if n and len(me.loop_triangles):
            co = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", co)
            nr = np.empty(n * 3, np.float32); me.vertices.foreach_get("normal", nr)
            mw = np.array(ev.matrix_world, np.float64)
            co = co.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]
            nr = nr.reshape(-1, 3) @ np.linalg.inv(mw[:3, :3])        # normals: inverse-transpose
            nr /= np.maximum(np.linalg.norm(nr, axis=1, keepdims=True), 1e-9)
            t = np.empty(len(me.loop_triangles) * 3, np.int64); me.loop_triangles.foreach_get("vertices", t)
            verts.append(co - nr * tol)
            tris.append(t.reshape(-1, 3) + off)
            off += n
        ev.to_mesh_clear()
    if not verts:
        return None
    v, t = np.concatenate(verts), np.concatenate(tris)
    lo, hi = v.min(axis=0), v.max(axis=0)
    if (hi - lo).max() < 0.05:                     # not popped in yet (appear) or too small to matter
        return None
    return BVHTree.FromPolygons(v.tolist(), t.tolist(), all_triangles=True), lo, hi


def _is_clear(material) -> bool:
    if material is None:
        return False
    if getattr(material, "surface_render_method", "") == "BLENDED" or getattr(material, "blend_method", "") == "BLEND":
        return True
    b = material.node_tree.nodes.get("Principled BSDF") if material.use_nodes else None
    return bool(b and b.inputs["Alpha"].default_value < 0.999)


def _faces(objs):
    """World triangles of a group: (verts, tris, normals, areas, clear-per-tri, BVHTree) or None."""
    import numpy as np
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    V, T, C, off = [], [], [], 0
    for o in objs:
        if o.type != "MESH" or o.hide_render:
            continue
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        n, nt = len(me.vertices), len(me.loop_triangles)
        if n and nt:
            co = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", co)
            mw = np.array(ev.matrix_world, np.float64)
            V.append(co.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3])
            t = np.empty(nt * 3, np.int64); me.loop_triangles.foreach_get("vertices", t)
            T.append(t.reshape(-1, 3) + off)
            mi = np.empty(nt, np.int64); me.loop_triangles.foreach_get("material_index", mi)
            clear = np.array([_is_clear(s.material) for s in ev.material_slots] or [False])
            C.append(clear[np.clip(mi, 0, len(clear) - 1)])
            off += n
        ev.to_mesh_clear()
    if not V:
        return None
    v, t, c = np.concatenate(V), np.concatenate(T), np.concatenate(C)
    cr = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    area = np.linalg.norm(cr, axis=1) / 2
    keep = area > 1e-6
    if not keep.any() or (v.max(0) - v.min(0)).max() < 0.05:
        return None
    t, c, cr, area = t[keep], c[keep], cr[keep], area[keep]
    nrm = cr / (2 * area[:, None])
    return v, t, nrm, area, c, BVHTree.FromPolygons(v.tolist(), t.tolist(), all_triangles=True)


def find_flicker(groups, samples=1500, eps=0.004) -> list:
    """Pairs of props / cast members with faces in the same plane that the camera can see fighting: both facing
    the same way, or facing each other with one see-through (water + a layer lying on it). Sampled on the surface,
    area-weighted. Those z-fight and flicker in the video."""
    import numpy as np
    from mathutils import Vector
    rng = np.random.default_rng(1)
    data = [(name, _faces(objs)) for name, objs in groups]
    data = [(n, f) for n, f in data if f]
    hits = []
    for i in range(len(data)):
        for j in range(i + 1, len(data)):
            (na, A), (nb, B) = data[i], data[j]
            if (A[0].min(0) > B[0].max(0) + eps).any() or (B[0].min(0) > A[0].max(0) + eps).any():
                continue
            bad = 0
            for (X, Y) in ((A, B), (B, A)):
                v, t, nrm, area, clear, _ = X
                pick = rng.choice(len(t), size=min(samples, len(t) * 4), p=area / area.sum())
                r1, r2 = rng.random(len(pick)), rng.random(len(pick))
                flip = r1 + r2 > 1
                r1[flip], r2[flip] = 1 - r1[flip], 1 - r2[flip]
                tri = t[pick]
                pts = v[tri[:, 0]] + (v[tri[:, 1]] - v[tri[:, 0]]) * r1[:, None] + (v[tri[:, 2]] - v[tri[:, 0]]) * r2[:, None]
                bvh, yclear = Y[5], Y[4]
                for k, pt in enumerate(pts):
                    loc, n2, idx, dist = bvh.find_nearest(Vector(pt), eps)
                    if loc is None:
                        continue
                    dot = float(np.dot(nrm[pick[k]], (n2.x, n2.y, n2.z)))
                    if abs(dot) > 0.995 and (dot > 0 or clear[pick[k]] or bool(yclear[idx])):
                        bad += 1
            if bad >= 4:
                hits.append({"a": na, "b": nb, "samples": bad})
    return sorted(hits, key=lambda h: -h["samples"])


def find_clipping(groups, tol=0.03) -> list:
    """Pairs of props / cast members whose surfaces cut into each other by more than ~2*tol (at the current frame)."""
    surf = [(name, _surface(objs, tol)) for name, objs in groups]
    surf = [(n, s) for n, s in surf if s]
    hits = []
    for i in range(len(surf)):
        for j in range(i + 1, len(surf)):
            (na, (ba, la, ha)), (nb, (bb, lb, hb)) = surf[i], surf[j]
            if (la > hb).any() or (lb > ha).any():
                continue
            n = len(ba.overlap(bb))
            if n:
                hits.append({"a": na, "b": nb, "tris": n})
    return sorted(hits, key=lambda h: -h["tris"])


def animate_model_actor(root, spec, frames):
    """Walk for a model character: slide to `to`; bob if the model has no walk clip of its own."""
    if spec.get("anim") != "walk":
        return
    start = root.location.copy()
    to = spec.get("to", [start.x, start.y])
    root.keyframe_insert("location", frame=1)
    root.location = (to[0], to[1], start.z)
    root.keyframe_insert("location", frame=frames)
    if not spec.get("_has_clip"):
        for f in range(1, frames + 1, 6):
            root.location.z = start.z + (0.07 if (f // 6) % 2 else 0.0)
            root.keyframe_insert("location", index=2, frame=f)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--story", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--timeline")
    ap.add_argument("--quality", default="preview")
    ap.add_argument("--shots")
    ap.add_argument("--still", action="store_true")
    a = ap.parse_args(argv)

    story = json.load(open(a.story, encoding="utf-8"))
    if story.get("style") in ("real", "toon"):
        use_real()
    global TOON
    TOON = story.get("style") == "toon"
    assets =Path(__file__).resolve().parents[2] / "assets" / "models"
    kit.ASSETS = assets
    if (assets / "catalog.json").exists():
        kit.CATALOG = json.load(open(assets / "catalog.json", encoding="utf-8"))
    sname = Path(a.story).resolve().parent.name           # models generated for this story answer to local names
    for e in list(kit.CATALOG.values()):
        if e.get("story") == sname and e.get("local"):
            kit.CATALOG[e["local"]] = e
    gone = [m for m in story.get("models", {}) if m not in kit.CATALOG]
    if gone:
        raise KeyError(f"story models not generated yet: {gone}. Run: python run.py models {sname}")
    frames_by_id = {}
    if a.timeline and os.path.exists(a.timeline):
        frames_by_id = {s["id"]: s["frames"] for s in json.load(open(a.timeline, encoding="utf-8"))["shots"]}
    only = set(a.shots.split(",")) if a.shots else None

    clip_report, flicker_report = {}, {}
    for shot in story["shots"]:
        sid = shot["id"]
        if only and sid not in only:
            continue
        frames = frames_by_id.get(sid, 90)
        t_build = time.time()
        kit.reset()
        ID_OBJS.clear()
        kit.FRAMES, kit.FPS, kit.STILL = frames, FPS, a.still
        kit.LOOK = {**(real.REAL_LOOK if REAL else {}), **(toon.TOON_LOOK if TOON else {}), **(story.get("look") or {})}
        groups = []
        targets, actors = build_shot(story, shot, groups)
        for root, limbs, spec in actors:
            if limbs is None:
                animate_model_actor(root, spec, frames)
            else:
                kit.animate_character(root, limbs, spec, frames)
        cam = kit.camera(shot.get("camera", {}), targets, frames)
        kit.face_camera(cam)
        if REAL:
            cs = shot.get("camera", {})
            real.aim_sun(cam, real.finish_camera(cam, cs), cs.get("sun", 40))
            real.setup_render(a.quality, frames, FPS)
            if TOON:
                toon.apply()
        else:
            kit.setup_render(a.quality, frames, FPS, story.get("look"))
        sc = bpy.context.scene
        if a.still:
            sc.frame_set(max(1, frames // 2))
            hits = find_clipping(groups)
            for h in hits[:6]:
                print(f"[sm] clipping {sid}: {h['a']} cuts into {h['b']} ({h['tris']} triangle pairs)", flush=True)
            clip_report[sid] = hits
            flick = find_flicker(groups)
            for h in flick[:6]:
                print(f"[sm] flicker {sid}: {h['a']} and {h['b']} share a plane ({h['samples']} spots)", flush=True)
            flicker_report[sid] = flick
            write_anchors(shot, cam, frames, os.path.join(a.out, f"{sid}.anchors.json"), True)
            sc.render.filepath = os.path.join(a.out, f"{sid}.jpg")
            bpy.ops.render.render(write_still=True)
        else:
            write_anchors(shot, cam, frames, os.path.join(a.out, sid, "anchors.json"), False)
            sc.render.filepath = os.path.join(a.out, sid, "f_")
            t_render = time.time()
            bpy.ops.render.render(animation=True)
            t_end = time.time()
            print(f"[sm] timing {sid}: build {t_render - t_build:.1f}s, render {t_end - t_render:.1f}s "
                  f"({(t_end - t_render) / max(1, frames):.2f}s/frame)", flush=True)
        print(f"[sm] rendered {sid} ({frames} frames)", flush=True)
    if a.still:
        path = os.path.join(a.out, "clipping.json")
        old = json.load(open(path, encoding="utf-8")) if only and os.path.exists(path) else {}
        with open(path, "w", encoding="utf-8") as f:
            json.dump({**old, **clip_report}, f, indent=1)
        path = os.path.join(a.out, "flicker.json")
        old = json.load(open(path, encoding="utf-8")) if only and os.path.exists(path) else {}
        with open(path, "w", encoding="utf-8") as f:
            json.dump({**old, **flicker_report}, f, indent=1)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        print("[sm] FAILED", flush=True)
        sys.exit(1)
