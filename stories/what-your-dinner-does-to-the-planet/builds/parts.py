"""Shared bits for this story's build scripts (asset-forge's build_kit is imported read-only via AF_KIT)."""
import math
import os
import sys

sys.path.insert(0, os.environ["AF_KIT"])
import bmesh  # noqa: E402
import build_kit as k  # noqa: E402
from mathutils import Euler, Vector  # noqa: E402


def ell(name, c, r, mat, rot=(0, 0, 0), u=12, v=8):
    """Smooth ellipsoid, radii r=(x,y,z) in metres, rotated (degrees, XYZ) about its own centre."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=k.seg(u), v_segments=k.seg(v), radius=1.0)
    bmesh.ops.scale(bm, vec=Vector(r), verts=bm.verts)
    if any(rot):
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Euler([math.radians(a) for a in rot]).to_matrix(), verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector(c), verts=bm.verts)
    return k._finish(name, bm, mat, 0.0, smooth=True)


def cone(name, c, r0, r1, h, mat, segs=20, smooth=True):
    """Truncated cone standing on z=c[2]: radius r0 at the bottom, r1 at the top."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=k.seg(segs), radius1=r0, radius2=r1, depth=h)
    bmesh.ops.translate(bm, vec=Vector((c[0], c[1], c[2] + h / 2)), verts=bm.verts)
    return k._finish(name, bm, mat, 0.0, smooth=smooth)
