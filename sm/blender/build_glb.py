"""Run inside Blender: execute a story's build script (written against asset-forge's build_kit, which is only
imported, never written to) and export the result as a .glb.

    blender -b --factory-startup -P sm/blender/build_glb.py -- --script stories/<s>/builds/cow.py --out cow.glb

The script is the usual `k.run(build)` kind; the AF_KIT env var (set by sm/story_models.py) points at
asset-forge/af/blender so the script can `import build_kit as k`. Materials must be flat colours (k.flat): node
textures such as k.wood/k.stone do not survive glTF."""
import os
import runpy
import sys
import traceback

import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
arg = lambda k: argv[argv.index(k) + 1] if k in argv else None   # noqa: E731
script, out = arg("--script"), arg("--out")
try:
    sys.argv = [script, "--", "--out", os.path.splitext(out)[0] + ".blend"]
    try:
        runpy.run_path(script, run_name="__main__")      # k.run() saves the .blend and sys.exit(1)s on failure
    except SystemExit as e:
        if e.code:
            raise
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_apply=True, export_yup=True,
                              use_selection=False, export_animations=False)
    print(f"[sm] exported {out}", flush=True)
except BaseException:
    traceback.print_exc()
    print("[sm] FAILED", flush=True)
    sys.exit(1)
