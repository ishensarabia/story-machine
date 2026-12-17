"""Library explainer prop: stylised globe, radius 1 m, raised green land from real coastlines (Natural Earth, public domain), white ice, blue ocean; the Americas face -Y; spin it with the spin move.
Built with asset-forge's build_kit (read-only via AF_KIT) + the library's parts.py."""
import math  # noqa: F401
import os
import random  # noqa: F401
import sys

from mathutils import Matrix, Vector  # noqa: F401

sys.path[:0] = [os.environ["AF_KIT"], os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
import build_kit as k  # noqa: E402
import parts as P  # noqa: E402

V = int(os.environ.get("AF_VARIANT", "0"))

import json  # noqa: E402

import bmesh  # noqa: E402
import numpy as np  # noqa: E402

LON0 = -60.0                                             # longitude that faces -Y


def on_land(lon, lat):
    """Even-odd point-in-polygon test against every coastline ring."""
    rings = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "land.json")))
    hit = np.zeros(len(lon), bool)
    for r in rings:
        a = np.array(r)
        box = (lon >= a[:, 0].min()) & (lon <= a[:, 0].max()) & (lat >= a[:, 1].min()) & (lat <= a[:, 1].max())
        ix = np.nonzero(box)[0]
        if not len(ix):
            continue
        x, y, c = lon[ix], lat[ix], np.zeros(len(ix), bool)
        for (x1, y1), (x2, y2) in zip(a[:-1], a[1:]):
            if y1 == y2:
                continue
            c ^= ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / (y2 - y1) + x1)
        hit[ix] |= c
    return hit


def build():
    k.reset()
    sea, land, land2, ice = k.flat("e_sea", "#2f7f9e", 0.8), k.flat("e_land", "#6fa04a", 0.8), \
        k.flat("e_land2", "#8db552", 0.8), k.flat("e_ice", "#f4f3ea", 0.6)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=7, radius=1.0)
    co = np.array([v.co[:] for v in bm.verts])
    lat = np.degrees(np.arcsin(np.clip(co[:, 2], -1, 1)))
    lon = (np.degrees(np.arctan2(co[:, 1], co[:, 0])) + 90 + LON0 + 180) % 360 - 180
    hit = on_land(lon, lat)
    bm.verts.ensure_lookup_table()
    for i in np.nonzero(hit)[0]:                         # only inland points rise: no spikes along the coast
        if all(hit[v.index] for e in bm.verts[i].link_edges for v in e.verts):
            bm.verts[i].co *= 1.016
    for f in bm.faces:
        ids = [v.index for v in f.verts]
        n = int(hit[ids].sum())
        la = abs(lat[ids[0]])
        wob = 4 * math.sin(math.radians(lon[ids[0]] * 5))
        if n == 3:
            f.material_index = 3 if (la > 72 + wob or lat[ids[0]] < -60) else (2 if 12 + wob < la < 33 + wob else 1)
        elif la > 80 + wob / 2:
            f.material_index = 3
    ob = k._finish("globe", bm, sea, 0.0, smooth=True)
    for m in (land, land2, ice):
        ob.data.materials.append(m)
    return k.join_all("earth")


if __name__ == "__main__":
    k.run(build)
