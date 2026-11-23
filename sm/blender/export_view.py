"""Export a library model as a GLB the browser viewer can load (rigged .blend, .fbx, .obj, .ply, .stl).

    blender -b --factory-startup -P sm/blender/export_view.py -- --src rigged.blend --out view.rigged.glb

Keeps the skeleton + skin weights (the viewer can bend bones to check the weights) and any animation clips.
Meshes are Draco-compressed so a 40 MB TRELLIS model loads quickly in the page."""
import argparse
import os
import sys

import bpy


def log(msg):
    print(f"[sm] {msg}", flush=True)


def load(src: str):
    ext = os.path.splitext(src)[1].lower()
    if ext == ".blend":                       # same as kit.import_model: bring the objects into a clean scene
        with bpy.data.libraries.load(src, link=False) as (s, d):
            d.objects = list(s.objects)
        for o in d.objects:
            if o is not None:
                bpy.context.scene.collection.objects.link(o)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=src)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=src, forward_axis="NEGATIVE_Y", up_axis="Z")
    elif ext == ".ply":
        bpy.ops.wm.ply_import(filepath=src)
    elif ext == ".stl":
        bpy.ops.wm.stl_import(filepath=src)
    elif ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=src)
    else:
        raise SystemExit(f"unsupported model file type {ext}")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--no_draco", action="store_true")
    a = ap.parse_args(argv)
    for o in list(bpy.data.objects):          # factory startup cube/camera/light
        bpy.data.objects.remove(o, do_unlink=True)
    load(os.path.abspath(a.src))
    keep = {"MESH", "ARMATURE", "EMPTY"}
    for o in list(bpy.data.objects):
        if o.type not in keep:
            bpy.data.objects.remove(o, do_unlink=True)
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    if not meshes:
        raise SystemExit("no mesh in the model file")
    faces = sum(len(o.data.polygons) for o in meshes)
    bones = sum(len(o.data.bones) for o in bpy.data.objects if o.type == "ARMATURE")
    log(f"export view: {len(meshes)} mesh(es), {faces} faces, {bones} bones")
    out = os.path.abspath(a.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    tmp = out[:-4] + ".part.glb"
    kw = dict(filepath=tmp, export_format="GLB", use_selection=False, export_skins=True,
              export_animations=True, export_apply=False)
    if not a.no_draco:
        kw.update(export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6)
    bpy.ops.export_scene.gltf(**kw)
    os.replace(tmp, out)
    log(f"saved {out} ({os.path.getsize(out) / 1e6:.1f} MB)")


try:
    main()
except SystemExit:
    raise
except Exception:
    import traceback
    traceback.print_exc()
    sys.exit(1)
