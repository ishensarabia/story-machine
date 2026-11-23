"""Blender entry point: clean up and auto-rig a humanoid model (e.g. a ComfyUI/TRELLIS mesh) for the kit's poses.

    blender -b --factory-startup -P sm/blender/autorig.py -- --src in.glb --out rigged.blend --height 2.1
            [--turn_fix 0] [--faces 40000] [--report r.json]

Steps: import -> join meshes -> turn/scale/centre/ground -> decimate -> drop a flat ground slab -> find body
landmarks from the mesh's silhouette -> build a simple skeleton (hips, spine, chest, head, arms, legs) ->
skin it (bone heat, proximity fallback) -> pack textures -> save .blend. Bone names match kit.character's
limbs (armL/armR/legL/legR; L = -X side), so kit.POSES and kit.animate_character drive it directly.
Works for upright humanoids standing on the ground with arms hanging, in A-pose or in T-pose.
"""
import argparse
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import kit  # noqa: E402


def log(msg):
    print(f"[sm] {msg}", flush=True)


def verts_np(ob):
    co = np.empty(len(ob.data.vertices) * 3, dtype=np.float64)
    ob.data.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


def select_only(obs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]


def import_and_join(src):
    objs = kit._import_file(src)
    if any(o.type == "ARMATURE" for o in objs):
        log("note: file already has an armature; it is replaced by the auto-rig")
    meshes = [o for o in objs if o.type == "MESH"]
    if not meshes:
        raise SystemExit("no mesh in the file")
    for o in meshes:                                   # bake parent transforms into the meshes
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
    for o in objs:
        if o.type != "MESH":
            bpy.data.objects.remove(o, do_unlink=True)
    select_only(meshes)
    if len(meshes) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    for mod in list(ob.modifiers):
        ob.modifiers.remove(mod)
    if ob.data.shape_keys:
        ob.shape_key_clear()
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    ob.name = "body"
    return ob


def weld(ob, height):
    """Generated meshes are often triangle soup: neighbouring triangles carry their own copies of shared corners,
    so half the edges are open. Reducing such a mesh tears holes in it. Merge vertices closer than ~0.03% of the
    model's height (0.5 mm on a person); UVs live on face corners, so textures are unaffected."""
    v = verts_np(ob)
    size = float(np.ptp(v[:, 2])) or 1.0
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    before = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=size * 0.00025)
    bm.to_mesh(ob.data)
    ob.data.update()
    after = len(bm.verts)
    bm.free()
    return before, after


def normalise(ob, height, turn_fix):
    """Rotate so the front faces -Y, scale to `height`, centre on X/Y, stand on z=0. Applied to the mesh."""
    v = verts_np(ob)
    lo, hi = v.min(0), v.max(0)
    k = height / max(hi[2] - lo[2], 1e-6)
    c = (lo + hi) / 2
    m = (Matrix.Rotation(math.radians(turn_fix), 4, "Z") @ Matrix.Scale(k, 4)
         @ Matrix.Translation(Vector((-c[0], -c[1], -lo[2]))))
    ob.data.transform(m)
    ob.data.update()


def straighten(ob, height):
    """Generated models keep the angle of the reference photo. The shoulder line is the widest horizontal
    direction of the upper body: turn it onto X (smallest turn, so the front stays roughly at -Y)."""
    v = verts_np(ob)
    band = v[(v[:, 2] > 0.45 * height) & (v[:, 2] < 0.8 * height)][:, :2]
    if len(band) < 50:
        return 0.0
    band = band - band.mean(0)
    w, vec = np.linalg.eigh(np.cov(band.T))
    ax = vec[:, np.argmax(w)]
    if w.max() < 1.3 * w.min():                         # nearly round from above: no clear shoulder line
        return 0.0
    ang = math.degrees(math.atan2(ax[1], ax[0]))
    ang = (ang + 90) % 180 - 90                         # -90..90
    if abs(ang) < 2:
        return 0.0
    ob.data.transform(Matrix.Rotation(math.radians(-ang), 4, "Z"))
    ob.data.update()
    return -ang


def _delete_faces(ob, keep_face):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    doomed = [f for f in bm.faces if not keep_face[f.index]]
    bmesh.ops.delete(bm, geom=doomed, context="FACES")
    loose = [x for x in bm.verts if not x.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(ob.data)
    ob.data.update()
    bm.free()
    return len(doomed)


def drop_ground_slab(ob, height, force=False):
    """Image-to-3D models often keep a thin floor plate under the feet. Two cases:
    a separate flat, wide, low part (deleted whole), or a plate fused to the feet (low faces outside the
    footprint of the legs are cut)."""
    v = verts_np(ob)
    nf = len(ob.data.polygons)
    fv = np.empty(len(ob.data.loops), dtype=np.int64)
    ob.data.loops.foreach_get("vertex_index", fv)
    starts = np.empty(nf, dtype=np.int64)
    ob.data.polygons.foreach_get("loop_start", starts)
    first = fv[starts]                                  # one vertex per face is enough to classify parts
    # loose parts with union-find over edges
    ev = np.empty(len(ob.data.edges) * 2, dtype=np.int64)
    ob.data.edges.foreach_get("vertices", ev)
    ev = ev.reshape(-1, 2)
    parent = np.arange(len(v))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for a, b in ev:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    H = height
    # footprint of the legs (the body between 12% and 30% of the height), padded; feet stick out forward/back
    legs = (v[:, 2] > 0.12 * H) & (v[:, 2] < 0.3 * H)
    if not legs.any():
        return 0, 0
    flo, fhi = v[legs, :2].min(0), v[legs, :2].max(0)
    pad = 0.08 * (fhi - flo) + np.array([0.03, 0.12]) * H
    flo, fhi = flo - pad, fhi + pad
    # Is there a plate at all? Only if the bottom layer spreads well beyond the padded footprint. Without this
    # check, shoe soles and toes of a clean model would be cut.
    band = v[:, 2] < 0.04 * H
    if band.sum() < 20:
        return 0, 0
    blo, bhi = np.percentile(v[band, :2], 1, axis=0), np.percentile(v[band, :2], 99, axis=0)
    band_area = np.prod(np.maximum(bhi - blo, 1e-6))
    foot_area = np.prod(fhi - flo)
    if not force and band_area < 1.6 * foot_area and (blo >= flo - 0.05 * H).all() and (bhi <= fhi + 0.05 * H).all():
        return 0, 0
    roots = np.array([find(i) for i in range(len(v))])
    outside = ((v[:, :2] < flo) | (v[:, :2] > fhi)).any(1)
    keep_v = np.ones(len(v), dtype=bool)
    parts = 0
    for r in np.unique(roots):
        m = roots == r
        p = v[m]
        if p[:, 2].mean() > 0.2 * H:
            continue
        sd = np.sqrt(np.maximum(np.linalg.eigvalsh(np.cov(p.T)) if len(p) > 3 else np.zeros(3), 0))
        flat = sd[0] < 0.015 * H and sd[2] > 0.04 * H and outside[m].mean() > 0.3   # plate (any tilt), not a sole
        stray = outside[m].mean() > 0.8                         # beside the feet, not under them
        crumb = p[:, 2].mean() < 0.06 * H and len(p) < 0.002 * len(v) and outside[m].mean() > 0.5
        if flat or stray or crumb:
            keep_v[m] = False
            parts += 1
    # plate fused to the feet: low, beside-the-feet vertices
    low = v[:, 2] < 0.1 * H
    out = low & outside & keep_v
    if out.sum() > 0.001 * len(v):
        keep_v &= ~out
    # what is left of the plate right around the shoes (it can be tilted, so trace the ankles/shoe tops at 6-12%
    # of the height on a 1%-of-height grid), grow that outline 3% sideways/back and 8% forward (toes, front = -Y),
    # and drop everything below 6% that falls outside it
    cell = 0.01 * H
    shoes = keep_v & (v[:, 2] > 0.06 * H) & (v[:, 2] < 0.12 * H)
    floor = keep_v & (v[:, 2] < 0.06 * H)
    if shoes.sum() > 50 and floor.any():
        occ = {tuple(c) for c in np.floor(v[shoes, :2] / cell).astype(np.int64).tolist()}
        grown = {(x + dx, y + dy) for x, y in occ for dx in range(-3, 4) for dy in range(-8, 4)}
        fc = np.floor(v[floor, :2] / cell).astype(np.int64).tolist()
        idx = np.nonzero(floor)[0]
        beside = np.array([tuple(c) not in grown for c in fc])
        keep_v[idx[beside]] = False
    if keep_v.all():
        return 0, 0
    cut = _delete_faces(ob, keep_v[first])
    return parts, cut


FLOOR_BLOBS = False


def drop_floaters(ob, height, res=80):
    """Keep only what is spatially joined to the body. Generated meshes can be thousands of pieces, so pieces
    are grouped through a voxel grid (cell = height/res): the largest connected blob of cells is the body;
    other blobs (background leftovers floating beside it) are deleted unless they are big (>15%)."""
    v = verts_np(ob)
    cell = height / res
    vox = np.floor(v / cell).astype(np.int64)
    keys, inv = np.unique(vox, axis=0, return_inverse=True)
    inv = inv.ravel()
    index = {tuple(k): i for i, k in enumerate(keys.tolist())}
    comp = -np.ones(len(keys), dtype=np.int64)
    nbrs = [(dx, dy, dz) for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1) if (dx, dy, dz) != (0, 0, 0)]
    n_comp = 0
    for s in range(len(keys)):
        if comp[s] >= 0:
            continue
        comp[s] = n_comp
        stack = [s]
        while stack:
            i = stack.pop()
            x, y, z = keys[i]
            for dx, dy, dz in nbrs:
                j = index.get((x + dx, y + dy, z + dz))
                if j is not None and comp[j] < 0:
                    comp[j] = n_comp
                    stack.append(j)
        n_comp += 1
    if n_comp == 1:
        return 0, 0
    vcomp = comp[inv]
    sizes = np.bincount(vcomp, minlength=n_comp)
    keep_c = (sizes == sizes.max()) | (sizes > 0.15 * len(v))
    keep_v = keep_c[vcomp]
    fv = np.empty(len(ob.data.loops), dtype=np.int64)
    ob.data.loops.foreach_get("vertex_index", fv)
    starts = np.empty(len(ob.data.polygons), dtype=np.int64)
    ob.data.polygons.foreach_get("loop_start", starts)
    if keep_v.all():
        return 0, 0
    dropped = int((~keep_c).sum())
    global FLOOR_BLOBS
    FLOOR_BLOBS = bool(((~keep_v) & (v[:, 2] < 0.06 * height)).sum() > 0.002 * len(v))
    return dropped, _delete_faces(ob, keep_v[fv[starts]])


def drop_invisible(ob):
    """Generators sometimes leave geometry their texture makes fully transparent (a ghost the renderer hides but
    the measurements see). Delete faces whose base-colour texture alpha at the face centre is < 0.25."""
    me = ob.data
    if not me.uv_layers.active or not me.polygons:
        return 0
    alpha_imgs = {}
    for mi, m in enumerate(me.materials):
        if not m or not m.use_nodes:
            continue
        for n in m.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED" and n.inputs["Alpha"].is_linked:
                src = n.inputs["Alpha"].links[0].from_node
                if src.type == "TEX_IMAGE" and src.image:
                    alpha_imgs[mi] = src.image
    if not alpha_imgs:
        return 0
    nl, nf = len(me.loops), len(me.polygons)
    uv = np.empty(nl * 2)
    me.uv_layers.active.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    start = np.empty(nf, dtype=np.int64)
    total = np.empty(nf, dtype=np.int64)
    mat_i = np.empty(nf, dtype=np.int64)
    me.polygons.foreach_get("loop_start", start)
    me.polygons.foreach_get("loop_total", total)
    me.polygons.foreach_get("material_index", mat_i)
    centre = np.add.reduceat(uv, start, axis=0) / total[:, None]
    keep = np.ones(nf, dtype=bool)
    for mi, img in alpha_imgs.items():
        w, h = img.size
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        a = px.reshape(h, w, 4)[:, :, 3]
        sel = mat_i == mi
        xs = np.clip((centre[sel, 0] % 1.0) * (w - 1), 0, w - 1).astype(int)
        ys = np.clip((centre[sel, 1] % 1.0) * (h - 1), 0, h - 1).astype(int)
        keep[np.nonzero(sel)[0]] = a[ys, xs] >= 0.25
    if keep.all() or keep.mean() < 0.3:              # nothing to drop, or the alpha looks unreliable
        return 0
    return _delete_faces(ob, keep)


def decimate(ob, faces):
    n = len(ob.data.polygons)
    if faces <= 0 or n <= faces:                     # 0: keep full detail (reducing can smear textures)
        return n, n
    mod = ob.modifiers.new("dec", "DECIMATE")
    mod.ratio = faces / n
    select_only([ob])
    bpy.ops.object.modifier_apply(modifier=mod.name)
    return n, len(ob.data.polygons)


def landmarks(ob, height):
    """Joint positions from the vertex cloud, with body-proportion fallbacks for anything it can't see."""
    v = verts_np(ob)
    x, y, z = v[:, 0], v[:, 1], v[:, 2]
    H = height
    bins = 80
    edges = np.linspace(0, H, bins + 1)
    width = np.zeros(bins)
    centre_frac = np.zeros(bins)
    gap = 0.025 * H
    for i in range(bins):
        m = (z >= edges[i]) & (z < edges[i + 1])
        if m.any():
            width[i] = np.percentile(np.abs(x[m]), 99.5) if m.sum() > 200 else np.abs(x[m]).max()
            centre_frac[i] = (np.abs(x[m]) < gap).mean()
    zc = (edges[:-1] + edges[1:]) / 2
    notes = []

    # crotch: going up from the ankles, the first bands with mesh across the middle (legs leave a gap at x=0)
    crotch = None
    for i in range(int(0.08 * bins), int(0.7 * bins) - 1):
        if centre_frac[i] > 0.02 and centre_frac[i + 1] > 0.02:
            crotch = zc[i]
            break
    legs_touch = crotch is None or crotch < 0.2 * H

    # arms: widest part of the upper body; shoulder = top of that wide region, hand = bottom
    up = (zc > 0.25 * H) & (zc < 0.9 * H)
    arm_w = width[up].max()
    wide = [i for i in range(bins) if up[i] and width[i] > 0.75 * arm_w]
    shoulder, hand = zc[max(wide)], zc[min(wide)]
    tpose = (shoulder - hand) < 0.12 * H
    if legs_touch:                                      # legs pressed together: hips sit just above the hands
        crotch = hand + 0.05 * H if not tpose else 0.45 * H
        crotch = min(max(crotch, 0.25 * H), 0.55 * H)
        notes.append("legs touch: hips placed from the hand height")
    # legs: centre between their inner and outer edges (touching legs have no inner faces)
    legs = (z < crotch * 0.6) & (z > crotch * 0.15)
    if legs.any():
        ax_l = np.abs(x[legs])
        leg_in, leg_out = np.percentile(ax_l, 2), np.percentile(ax_l, 98)
        leg_x = float((leg_in + leg_out) / 2)
        leg_y = float(np.median(y[legs]))
    else:
        leg_out, leg_x, leg_y = 0.2 * H, 0.1 * H, 0.0
    leg_x = min(max(leg_x, 0.04 * H), 0.2 * H)
    torso = (z > crotch + 0.05 * H) & (z < crotch + 0.15 * H) & (np.abs(x) < arm_w * 0.55)
    torso_x = float(np.abs(x[torso]).max()) if torso.any() else 0.18 * H
    if tpose:
        arm_root = [torso_x, 0.0, shoulder - 0.02 * H]
        arm_tip = [arm_w * 0.97, 0.0, shoulder - 0.02 * H]
        split = torso_x + 0.01 * H
        notes.append("arms out (T-pose)")
    else:
        # between the hands and the hips only legs and hands exist: the hands' inner edge = the arms' inner edge
        hb = (z > hand + 0.005 * H) & (z < max(crotch - 0.005 * H, hand + 0.03 * H)) & (np.abs(x) > leg_out + 0.005 * H)
        if hb.sum() > 20:
            inner = float(np.percentile(np.abs(x[hb]), 2))
            notes.append("arm edge measured at the hands")
        else:
            inner = max(arm_w - 0.12 * H, torso_x * 0.8)
            notes.append("arm edge guessed from the body width")
        ax = (inner + arm_w) / 2
        sel = (z > hand) & (z < shoulder) & (np.abs(x) > inner)
        ay = float(np.median(y[sel])) if sel.any() else 0.0
        arm_root = [ax, ay, shoulder - 0.04 * H]
        arm_tip = [ax, ay, hand + 0.02 * H]
        split = inner - 0.004 * H
    neck = min(shoulder + 0.03 * H, 0.92 * H)
    body = (z > crotch) & (z < shoulder) & (np.abs(x) < torso_x)
    body_y = float(np.median(y[body])) if body.any() else 0.0
    return {"H": H, "crotch": float(crotch), "leg_x": leg_x, "leg_y": leg_y, "shoulder": float(shoulder),
            "neck": float(neck), "hand": float(hand), "tpose": bool(tpose), "torso_x": torso_x,
            "arm_root": arm_root, "arm_tip": arm_tip, "body_y": body_y, "split": float(split), "notes": notes}


def build_armature(L):
    H, cz, by = L["H"], L["crotch"], L["body_y"]
    arm_data = bpy.data.armatures.new("rig")
    rig = bpy.data.objects.new("rig", arm_data)
    kit._link(rig)
    select_only([rig])
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def bone(name, head, tail, parent=None, connect=False):
        b = eb.new(name)
        b.head, b.tail = Vector(head), Vector(tail)
        if parent:
            b.parent = eb[parent]
            b.use_connect = connect
        return b

    mid = cz + (L["shoulder"] - cz) * 0.5
    bone("hips", (0, by, cz - 0.05 * H), (0, by, cz + 0.05 * H))
    bone("spine", (0, by, cz + 0.05 * H), (0, by, mid), "hips", True)
    bone("chest", (0, by, mid), (0, by, L["neck"]), "spine", True)
    bone("head", (0, by, L["neck"]), (0, by, H), "chest", True)
    for side, sx in (("L", -1), ("R", 1)):
        lx, ly = L["leg_x"] * sx, L["leg_y"]
        knee = cz * 0.5
        bone(f"leg{side}", (lx, ly, cz), (lx, ly - 0.005 * H, knee), "hips")
        bone(f"leg{side}_low", (lx, ly - 0.005 * H, knee), (lx, ly, 0.04 * H), f"leg{side}", True)
        r, t = Vector(L["arm_root"]), Vector(L["arm_tip"])
        r.x, t.x = r.x * sx, t.x * sx
        elbow = (r + t) / 2 + Vector((0, 0.005 * H, 0))
        bone(f"arm{side}", r, elbow, "chest")
        bone(f"arm{side}_low", elbow, t, f"arm{side}", True)
    bpy.ops.object.mode_set(mode="OBJECT")
    rig["hips_z"] = float(cz)                      # kit.rig_limbs lowers the body by this for the sit pose
    return rig


def _seg_dist(p, a, b):
    ab = b - a
    t = np.clip(((p - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
    return np.linalg.norm(p - (a + t[:, None] * ab), axis=1)


def allowed_bones(p, names, L):
    """Region rules so blocky bodies (arms pressed against the torso, legs touching) don't smear:
    torso-side vertices never follow an arm, arm-side ones never follow the body, each side only its own limbs."""
    H, split = L["H"], L["split"]
    x, z = p[:, 0], p[:, 2]
    ok = np.ones((len(p), len(names)), dtype=bool)
    in_arm_band = (z < L["shoulder"] + 0.03 * H) & (z > L["hand"] - 0.06 * H)
    arm_side = (np.abs(x) >= split) & in_arm_band
    body_side = ~arm_side
    below_hips = z < L["crotch"] - 0.03 * H
    for j, n in enumerate(names):
        if n.startswith("arm"):
            ok[:, j] &= arm_side & (np.sign(x) == (-1 if "L" in n else 1))
        else:
            ok[:, j] &= body_side | (z > L["shoulder"] - 0.02 * H)       # shoulder tops may blend into chest
        if n.startswith("leg"):
            ok[:, j] &= np.sign(x) == (-1 if "L" in n else 1)
            ok[:, j] &= z < L["crotch"] + 0.04 * H
        if n in ("spine", "chest", "head"):
            ok[:, j] &= ~below_hips
        if n == "head":
            ok[:, j] &= z > L["neck"] - 0.04 * H
    empty = ~ok.any(1)
    ok[empty] = True                                                       # never leave a vertex unweighted
    return ok


def proximity_weights(ob, rig, L, only=None):
    """Weights from distance to each allowed bone segment (inverse 4th power, best 2 bones)."""
    v = verts_np(ob)
    idx = np.arange(len(v)) if only is None else np.asarray(only)
    p = v[idx]
    bones = list(rig.data.bones)
    names = [b.name for b in bones]
    d = np.stack([_seg_dist(p, np.array(b.head_local), np.array(b.tail_local)) for b in bones], 1)
    w = 1.0 / np.maximum(d, 1e-4) ** 4
    w[~allowed_bones(p, names, L)] = 0.0
    keep = np.argsort(-w, 1)[:, :2]
    for g in names:
        if g not in ob.vertex_groups:
            ob.vertex_groups.new(name=g)
    gi = [ob.vertex_groups[g].index for g in names]
    tot = w[np.arange(len(idx)), keep[:, 0]] + w[np.arange(len(idx)), keep[:, 1]]
    w0 = w[np.arange(len(idx)), keep[:, 0]] / np.maximum(tot, 1e-12)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    dl = bm.verts.layers.deform.verify()
    for row, vi in enumerate(idx.tolist()):
        d = bm.verts[vi][dl]
        d.clear()
        a_, b_ = keep[row]
        d[gi[a_]] = float(w0[row])
        if w0[row] < 0.999:
            d[gi[b_]] = float(1 - w0[row])
    bm.to_mesh(ob.data)
    bm.free()


def skin(ob, rig, L, heat=True):
    if not heat:
        ob.parent = rig
        ob.modifiers.new("rig", "ARMATURE").object = rig
        proximity_weights(ob, rig, L)
        return "proximity"
    select_only([ob, rig])
    bpy.context.view_layer.objects.active = rig
    method = "bone heat"
    try:
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    except RuntimeError as e:
        log(f"bone heat failed ({e}); using proximity weights")
        method = "proximity"
    if not any(m.type == "ARMATURE" for m in ob.modifiers):
        ob.parent = rig
        mod = ob.modifiers.new("rig", "ARMATURE")
        mod.object = rig
        method = "proximity"
    if method == "proximity" or not ob.vertex_groups:
        for g in list(ob.vertex_groups):
            ob.vertex_groups.remove(g)
        proximity_weights(ob, rig, L)
        return "proximity"
    unweighted = [vx.index for vx in ob.data.vertices if not any(g.weight > 1e-3 for g in vx.groups)]
    frac = len(unweighted) / max(len(ob.data.vertices), 1)
    if frac > 0.25:
        log(f"bone heat left {frac:.0%} of the mesh unweighted; using proximity weights everywhere")
        for g in list(ob.vertex_groups):
            ob.vertex_groups.remove(g)
        proximity_weights(ob, rig, L)
        return "proximity"
    if unweighted:
        proximity_weights(ob, rig, L, unweighted)
        method += f" (+proximity for {frac:.1%} unweighted)"
    return method


def cleanup(ob, a):
    """Shared clean-up for every rigger: decimate, drop floaters / invisible faces / ground slab, straighten."""
    normalise(ob, a.height, a.turn_fix)
    vb, va = weld(ob, a.height)
    if vb != va:
        log(f"welded {vb - va} duplicate vertices (triangle soup -> connected surface)")
    before, after = decimate(ob, a.faces)
    log(f"faces {before} -> {after}")
    prop = getattr(a, "prop", False)                    # props: wheels/fins are separate pieces, there are no
    blobs, bf = (0, 0) if prop else drop_floaters(ob, a.height)   # shoulders and their base is not a slab
    if blobs:
        log(f"removed {blobs} floating blobs beside the body ({bf} faces)")
        normalise(ob, a.height, 0)
    ghost = drop_invisible(ob)
    if ghost:
        log(f"removed {ghost} invisible (fully transparent) faces")
        normalise(ob, a.height, 0)
    turned = 0.0 if (a.no_straighten or prop) else straighten(ob, a.height)
    if turned:
        log(f"straightened by {turned:.0f} deg (shoulders onto X)")
    parts, cut = (0, 0) if prop else drop_ground_slab(ob, a.height, force=FLOOR_BLOBS)   # floater step saw a plate
    if parts or cut:
        log(f"removed ground slab ({parts} loose parts, {cut} faces)")
    if parts or cut or turned:
        normalise(ob, a.height, 0)
    return {"faces_before": before, "faces_after": after, "slab_parts": parts, "slab_faces": cut,
            "blobs": blobs, "turned": turned}


# Mixamo bone names -> kit limbs. kit's "L" limbs sit on the -X side, so the side is decided by position.
MIXAMO_LIMBS = {"arm": ("mixamorig:LeftArm", "mixamorig:RightArm"), "leg": ("mixamorig:LeftUpLeg", "mixamorig:RightUpLeg")}


def fill_unweighted(ob):
    """AI riggers can leave vertices (often fingers) with no weights; those stay frozen in the rest pose and
    stretch when the limb moves. Copy each one's weights from the nearest weighted vertex."""
    from mathutils import kdtree
    vs = ob.data.vertices
    weighted = [v.index for v in vs if any(g.weight > 1e-4 for g in v.groups)]
    empty = [v.index for v in vs if not any(g.weight > 1e-4 for g in v.groups)]
    if not empty or not weighted:
        return 0
    tree = kdtree.KDTree(len(weighted))
    for i in weighted:
        tree.insert(vs[i].co, i)
    tree.balance()
    groups = ob.vertex_groups
    for i in empty:
        _, j, _ = tree.find(vs[i].co)
        for g in vs[j].groups:
            if g.weight > 1e-4:
                groups[g.group].add([i], g.weight, "REPLACE")
    return len(empty)


def cut_limb_bridges(ob):
    """Image-to-3D fuses hands to the hips/thighs they rest against. Once rigged, raising the arm stretches those
    faces into long spikes from hand to hip. Delete faces that join forearm/hand vertices to hip/spine/leg
    vertices (and upper arm to hip/leg), judged by each vertex's strongest bone."""
    names = {g.index: g.name.split(":")[-1] for g in ob.vertex_groups}

    def region(v):
        best = max(v.groups, key=lambda g: g.weight, default=None)
        if best is None or best.weight < 1e-4:
            return None
        n = names.get(best.group, "")
        if "ForeArm" in n or "Hand" in n:
            return "lower_arm"
        if n.endswith("Arm"):
            return "upper_arm"
        if n.startswith("Hips") or "UpLeg" in n or n.endswith("Leg") or "Foot" in n or "Toe" in n:
            return "hip_leg"
        if n in ("Spine", "Spine1"):
            return "lower_spine"
        return "other"
    reg = [region(v) for v in ob.data.vertices]
    bad_pairs = {frozenset(p) for p in (("lower_arm", "hip_leg"), ("lower_arm", "lower_spine"),
                                        ("upper_arm", "hip_leg"))}
    keep = [True] * len(ob.data.polygons)
    n_bad = 0
    for p in ob.data.polygons:
        rs = {reg[i] for i in p.vertices}
        if any(pair <= rs for pair in bad_pairs):
            keep[p.index] = False
            n_bad += 1
    if n_bad:
        _delete_faces(ob, keep)
    return n_bad


def name_by_shape(rig, meshes):
    """UniRig's "Mixamo names" mode can hand out the names in the wrong order (hips called LeftHandThumb1, the
    legs LeftHandPinky3 / RightHandThumb1...), so nothing matches MIXAMO_LIMBS. Find hips, spine, neck/head,
    arms (shoulder, arm, forearm, hand) and legs (upleg, leg, foot, toe) from the skeleton's shape instead
    (rest pose, Z up, armature space = world after transform_apply; skin weights pick between rival chains)
    and rename those bones and their vertex groups. Returns {new name: old name}, empty if not a humanoid."""
    bones = list(rig.data.bones)
    if len(bones) < 8:
        return {}
    zs = [(o.matrix_world @ Vector(c)).z for o in meshes for c in o.bound_box]
    lo_z, H = min(zs), (max(zs) - min(zs)) or 1.0
    rz = lambda v: (v.z - lo_z) / H                                       # noqa: E731
    weight = {b.name: 0.0 for b in bones}
    for o in meshes:
        gname = {g.index: g.name for g in o.vertex_groups}
        for v in o.data.vertices:
            for g in v.groups:
                n = gname.get(g.group)
                if n in weight:
                    weight[n] += g.weight

    def d(b):
        return (b.tail_local - b.head_local).normalized()

    def aligned_child(b, min_dot=0.0):
        kids = [c for c in b.children if c.length > 1e-4]
        if not kids:
            return None
        best = max(kids, key=lambda c: d(c).dot(d(b)))
        return best if d(best).dot(d(b)) > min_dot else None

    def chain(b, n):
        out = [b]
        while len(out) < n:
            c = aligned_child(out[-1], -0.2)
            if c is None:
                break
            out.append(c)
        return out

    def w(bs):
        return sum(weight[b.name] for b in bs)

    def side(b):
        return "p" if (b.head_local.x + b.tail_local.x) > 0 else "n"

    leg_c = {"p": [], "n": []}                     # legs: start of a downward chain around hip height
    for b in bones:
        if d(b).z < -0.7 and 0.3 < rz(b.head_local) < 0.75 and abs(b.head_local.x) > 0.02 * H:
            p = b.parent                           # skip a bone continuing a leg (not one below a down-pointing hips)
            if p and d(p).z < -0.7 and rz(p.head_local) > rz(b.head_local) and abs(p.head_local.x) > 0.02 * H:
                continue
            ch = chain(b, 2)
            if len(ch) == 2 and d(ch[1]).z < -0.5 and rz(ch[1].tail_local) < 0.25:
                leg_c[side(b)].append(ch)
    def arm_like(b):                               # outward (T-pose) or hanging down from the shoulder
        dd = d(b)
        if rz(b.head_local) < 0.55 or not (abs(b.head_local.x) > 0.02 * H or abs(b.tail_local.x) > 0.06 * H):
            return False
        return abs(dd.x) > 0.6 or (dd.z < -0.6 and abs(b.head_local.x) > 0.1 * H)

    arm_c = {"p": [], "n": []}                     # arms: chains that start at the chest
    for b in bones:
        if not arm_like(b) or (b.parent and arm_like(b.parent) and side(b.parent) == side(b)):
            continue
        ch = chain(b, 4)
        shoulder = None
        if len(ch) >= 3 and ch[0].length < 0.6 * ch[1].length:
            shoulder, ch = ch[0], ch[1:]
        if len(ch) >= 2 and ch[0].length + ch[1].length > 0.2 * H:
            arm_c[side(b)].append((shoulder, ch))
    if not all(leg_c.values()) or not all(arm_c.values()):
        log(f"shape match: legs {[len(leg_c[s]) for s in 'pn']} arms {[len(arm_c[s]) for s in 'pn']} "
            f"(need one each side; model height {H:.2f})")
        return {}
    legs = {s: max(leg_c[s], key=w) for s in "pn"}
    arms = {s: max(arm_c[s], key=lambda sc: w(sc[1][:2])) for s in "pn"}

    def seg_dist(p, b):
        a, t = b.head_local, b.tail_local
        ab = t - a
        k = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
        return (a + ab * k - p).length

    def subtree(b):
        return [b] + [c for c in b.children_recursive]

    # UniRig can build two parallel chains for one limb and split the skin between them, so posing the chosen
    # chain moves only part of the arm. Fold a rival chain lying along the chosen one (and its fingers) into the
    # nearest bone of the chosen chain.
    merge = {}                                     # rival bone name -> chosen bone name
    for s in "pn":
        win = ([arms[s][0]] if arms[s][0] else []) + arms[s][1]
        win_names = {b.name for b in win}
        for sh2, ch2 in arm_c[s]:
            start = sh2 or ch2[0]
            if start.name in win_names or any(start.name == x.name for x in subtree(win[0])):
                continue
            if min(seg_dist(ch2[0].tail_local, b) for b in win) > 0.06 * H:
                continue                               # a separate limb-like part, not a duplicate
            for r in subtree(start):
                if r.name not in win_names:
                    merge[r.name] = min(win, key=lambda b: seg_dist((r.head_local + r.tail_local) / 2, b)).name
    if merge:
        for o in meshes:
            vg = o.vertex_groups
            src = {vg[n].index: n for n in merge if n in vg}
            if not src:
                continue
            tgt = {n: (vg.get(merge[n]) or vg.new(name=merge[n])) for n in src.values()}
            adds = []
            for v in o.data.vertices:
                for g in v.groups:
                    if g.group in src and g.weight > 0:
                        adds.append((tgt[src[g.group]], v.index, g.weight))
            for g, i, wt in adds:
                g.add([i], wt, "ADD")
            for n in src.values():
                vg.remove(vg[n])
        log(f"folded {len(merge)} duplicate arm bones' skin into the main arm chain")

    def ancestors(b):
        out = []
        while b:
            out.append(b)
            b = b.parent
        return out

    def common(a, b):
        anc = ancestors(a)
        return next((x for x in ancestors(b) if x in anc), None)

    hips = common(legs["p"][0], legs["n"][0])
    chest = common(arms["p"][0] or arms["p"][1][0], arms["n"][0] or arms["n"][1][0])
    if hips is None or chest is None or hips not in ancestors(chest):
        return {}
    spine = [b for b in ancestors(chest) if b.name != hips.name and hips in ancestors(b)][::-1]
    used = {b for s in "pn" for b in legs[s] + arms[s][1] + ([arms[s][0]] if arms[s][0] else [])}
    up = [c for c in chest.children if c not in used and d(c).z > 0.6]
    neck_head = chain(max(up, key=lambda c: c.length), 2) if up else []

    def foot_of(shin):
        return aligned_child(shin, -1.0) if shin.children else None

    # Mixamo "Left" = the character's left: +X when it faces -Y (the kit camera side), -X when it faces away.
    # UniRig keeps the face-away orientation sm sends it (feet point +Y); MIA hands it back facing -Y.
    f0 = foot_of(legs["p"][1])
    faces_away = f0 is not None and d(f0).y > 0.3
    left = "n" if faces_away else "p"
    names = {"Hips": hips}
    for i, b in enumerate(spine):
        names["Spine" if i == 0 else f"Spine{i}"] = b
    if len(neck_head) == 2:
        names["Neck"], names["Head"] = neck_head
    elif neck_head:
        names["Head"] = neck_head[0]
    for s in "pn":
        lr = "Left" if s == left else "Right"
        sh, ch = arms[s]
        if sh:
            names[f"{lr}Shoulder"] = sh
        for n, b in zip(("Arm", "ForeArm", "Hand"), ch):
            names[f"{lr}{n}"] = b
        names[f"{lr}UpLeg"], names[f"{lr}Leg"] = legs[s]
        f = foot_of(legs[s][1])
        if f:
            names[f"{lr}Foot"] = f
            toe = aligned_child(f, 0.3)            # a toe continues the foot (UniRig adds stray bones there)
            if toe:
                names[f"{lr}ToeBase"] = toe
    final = {b.name: b.name for b in bones}
    for n, b in names.items():
        final[b.name] = f"mixamorig:{n}"
    taken = set(final[b.name] for b in names.values())
    for i, b in enumerate(bones):                  # other bones keep their name unless it now belongs to a match
        if b not in names.values() and final[b.name] in taken:
            final[b.name] = f"bone_extra_{i}"
    # rename via temporary names (targets may be held by other bones); vertex groups explicitly, in case
    # Blender doesn't carry them along with the bone
    groups = [(o, g) for o in meshes for g in o.vertex_groups if g.name in final]
    tmp = {}
    for i, b in enumerate(bones):
        tmp[b.name] = f"__sm_tmp_{i}"
    for o, g in groups:
        g.name = tmp[g.name] + "_g"
    for b in bones:
        b.name = tmp[b.name]
    back = {t: final[o] for o, t in tmp.items()}
    for b in bones:
        b.name = back[b.name]
    for o in meshes:
        for g in o.vertex_groups:
            if g.name.startswith("__sm_tmp_"):
                g.name = back[g.name[:-2] if g.name.endswith("_g") else g.name]
    log(f"bone names didn't match Mixamo; matched {len(names)} bones by shape"
        + (" (model faced away)" if faces_away else ""))
    return {new: old for old, new in final.items() if new.startswith("mixamorig:") and new != old}


def finish_external(fbx, height):
    """Import a rig made outside (MIA / UniRig in ComfyUI, Mixamo FBX): bake its axis/scale fix into the data,
    scale to `height`, stand it on the ground, record which bones are the kit limbs."""
    objs = kit._import_file(fbx)
    rigs = [o for o in objs if o.type == "ARMATURE"]
    meshes = [o for o in objs if o.type == "MESH"]
    if not rigs or not meshes:
        raise SystemExit("rigged file has no armature or no mesh")
    rig = rigs[0]
    for o in objs:
        if o.type not in ("ARMATURE", "MESH"):
            bpy.data.objects.remove(o, do_unlink=True)
    select_only([rig] + meshes)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    renamed = {}
    if not all(n in rig.data.bones for pair in MIXAMO_LIMBS.values() for n in pair):
        renamed = name_by_shape(rig, meshes)
    toe, foot = rig.data.bones.get("mixamorig:LeftToeBase"), rig.data.bones.get("mixamorig:LeftFoot")
    if foot and not toe:
        toe = foot.children[0] if foot.children else None
    facing_away = (toe and foot and toe.head_local.y > foot.head_local.y) or \
                  (foot and not toe and foot.tail_local.y > foot.head_local.y + 0.3 * foot.length)
    if facing_away:                                                 # toes point +Y: it faces away from camera
        rig.rotation_euler.z = math.pi
        select_only([rig] + meshes)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
        log("turned 180 deg so it faces the camera")
    lo, hi = kit._world_bbox(meshes)
    k = height / max(hi.z - lo.z, 1e-6)
    c = (lo + hi) / 2
    rig.scale = (k, k, k)
    rig.location = (-c.x * k, -c.y * k, -lo.z * k)
    select_only([rig] + meshes)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for m in meshes:
        n_fixed = fill_unweighted(m)
        if n_fixed:
            log(f"gave {n_fixed} unweighted vertices the weights of their nearest neighbour")
        n_cut = cut_limb_bridges(m)
        if n_cut:
            log(f"cut {n_cut} faces fusing hands/arms to the hips and legs")
    names = {b.name for b in rig.data.bones}
    limbs = {}
    for part, pair in MIXAMO_LIMBS.items():
        if all(n in names for n in pair):
            a_, b_ = (rig.data.bones[n] for n in pair)
            neg, pos = (a_, b_) if a_.head_local.x < b_.head_local.x else (b_, a_)
            limbs[f"{part}L"], limbs[f"{part}R"] = neg.name, pos.name
    if len(limbs) == 4:
        rig["sm_limbs"] = json.dumps(limbs)
        hips = rig.data.bones.get("mixamorig:Hips")
        rig["hips_z"] = float(hips.head_local.z) if hips else 0.45 * height
        log(f"limbs mapped: {limbs}")
    else:
        log("note: not a Mixamo humanoid skeleton; story poses won't move it (it stays a rigged prop)")
    for m in meshes:
        m.name = "body"
    rig.name = "rig"
    return {"bones": len(names), "limbs": limbs, "weights": "external",
            **({"renamed_by_shape": renamed} if renamed else {})}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--mode", default="rig", choices=["rig", "clean", "finish"],
                    help="rig: full Blender auto-rig -> .blend; clean: clean-up only -> .glb (for MIA/UniRig); "
                         "finish: rigged FBX from MIA/UniRig -> .blend")
    ap.add_argument("--height", type=float, default=2.1)
    ap.add_argument("--turn_fix", type=float, default=0.0)
    ap.add_argument("--faces", type=int, default=0, help="reduce to this many faces (0 = keep all)")
    ap.add_argument("--report")
    ap.add_argument("--heat", action="store_true", help="try Blender bone-heat weights first")
    ap.add_argument("--no_straighten", action="store_true")
    ap.add_argument("--face_away", action="store_true", help="clean: export turned 180 deg (front towards +Y)")
    ap.add_argument("--prop", action="store_true", help="clean a prop: weld + drop invisible faces only")
    a = ap.parse_args(argv)
    try:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        kit.reset()
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        if a.mode == "finish":
            rep = finish_external(a.src, a.height)
        else:
            ob = import_and_join(a.src)
            rep = cleanup(ob, a)
        if a.mode == "clean":
            if a.face_away:                                # MIA/UniRig expect the front at glTF -Z (Blender +Y)
                ob.data.transform(Matrix.Rotation(math.pi, 4, "Z"))
                ob.data.update()
            select_only([ob])
            bpy.ops.export_scene.gltf(filepath=os.path.abspath(a.out), export_format="GLB", use_selection=True)
        else:
            if a.mode == "rig":
                L = landmarks(ob, a.height)
                log(f"landmarks: hips {L['crotch']:.2f} shoulder {L['shoulder']:.2f} hand {L['hand']:.2f} "
                    f"leg_x {L['leg_x']:.2f} arm_x {L['arm_root'][0]:.2f} {'T-pose' if L['tpose'] else 'arms down'}")
                for n in L["notes"]:
                    log("note: " + n)
                rig = build_armature(L)
                rep.update(L, weights=skin(ob, rig, L, a.heat))
                log(f"weights: {rep['weights']}")
            bpy.ops.file.pack_all()
            bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out), compress=True)
        if a.report:
            with open(a.report, "w", encoding="utf-8") as f:
                json.dump(rep, f, indent=1, default=str)
        log(f"saved {a.out}")
    except Exception:
        import traceback
        traceback.print_exc()
        print("[sm] FAILED", flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
