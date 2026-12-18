"""Report what this Blender can do, and what the current project holds.

Covers: Blender and Python versions, bundled image libraries, render engines,
Cycles devices, a real test render that is read back from disk, and (when run
inside a project) the reference images, .blend files and landmark file found.
"""

import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bmk import cli, paths  # noqa: E402


def build_parser():
    return cli.parser("env_check", __doc__)


def main(args):
    import importlib
    import bpy

    out = {"blender": bpy.app.version_string, "python": sys.version.split()[0],
           "executable": cli.host(bpy.app.binary_path), "platform": sys.platform}
    if cli.IS_WIN and cli.WSL_ROOT:
        out["bridge"] = "Windows Blender driven from WSL; POSIX paths are translated through " + cli.WSL_ROOT

    libs = {}
    for m in ("numpy", "OpenImageIO", "PIL", "cv2", "scipy"):
        try:
            libs[m] = getattr(importlib.import_module(m), "__version__", "present")
        except Exception:  # noqa: BLE001
            libs[m] = None
    out["python_modules"] = libs
    problems = []
    if not libs["numpy"] or not libs["OpenImageIO"]:
        problems.append("numpy and OpenImageIO are required by the image tools and are missing from this build")

    engines = []  # the enum's static item list under-reports, so try each one
    for e in ("BLENDER_WORKBENCH", "BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "CYCLES"):
        try:
            bpy.context.scene.render.engine = e
            engines.append(e)
        except TypeError:
            pass
    out["engines"] = engines
    devices = []
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA", "METAL", "HIP", "ONEAPI"):
            try:
                prefs.compute_device_type = kind
            except TypeError:
                continue
            if hasattr(prefs, "refresh_devices"):
                prefs.refresh_devices()
            else:
                prefs.get_devices()
            devices += ["%s: %s" % (d.type, d.name) for d in prefs.devices if d.type == kind]
    except Exception as e:  # noqa: BLE001
        problems.append("could not query Cycles devices: %s" % str(e)[:100])
    out["cycles_gpu_devices"] = devices or "none (final renders will use the CPU)"

    # A real render, written and read back: proves rendering and image I/O work.
    try:
        from bmk import img
        scene = bpy.context.scene
        bpy.ops.mesh.primitive_uv_sphere_add()
        bpy.ops.object.camera_add(location=(0, -5, 0), rotation=(1.5708, 0, 0))
        scene.camera = bpy.context.object
        scene.render.engine = "BLENDER_WORKBENCH"
        scene.render.resolution_x = scene.render.resolution_y = 64
        scene.render.film_transparent = True
        scene.render.filepath = os.path.join(bpy.app.tempdir, "bmk_env.png")
        bpy.ops.render.render(write_still=True)
        a = img.load(scene.render.filepath)
        covered = float((a[..., 3] > 0.5).mean())
        out["test_render"] = "ok" if 0.05 < covered < 0.95 else "suspicious (coverage %.2f)" % covered
        if out["test_render"] != "ok":
            problems.append("the test render did not show the expected sphere")
    except Exception as e:  # noqa: BLE001
        out["test_render"] = "failed"
        problems.append("test render failed: %s: %s" % (type(e).__name__, str(e)[:160]))

    proj = paths.Project(need_variant=False)
    project = {"root": cli.host(proj.root) if cli.host(proj.root) != "." else os.path.basename(proj.root)}
    from bmk import modelconfig
    if proj.config is None:
        project["model_config"] = "none: create it with model_config.py --init and ask the user for each value"
    else:
        project["model_config"] = {"style": proj.config["style"]["id"], "subject": proj.config["subject"],
                                   "modular": proj.modular, "engine": proj.config["target"]["engine"],
                                   "skeletons": list(proj.config["skeletons"]),
                                   "undecided": modelconfig.undecided(proj.config)}
        if proj.modular:
            project["variants"] = modelconfig.variants(proj.root)
    # per-variant files: of the variant named with --variant, else of every variant
    homes = [proj.vroot]
    if proj.modular and not proj.variant:
        homes = [os.path.join(proj.root, "variants", n) for n in modelconfig.variants(proj.root)]
    refs = []
    for home in homes:
        for ext in paths.IMAGE_EXTS:
            refs += glob.glob(os.path.join(home, "reference", "*" + ext))
    project["reference_images"] = sorted(cli.host(p) for p in refs)
    project["blend_files"] = sorted(cli.host(p) for p in glob.glob(proj.path("**", "*.blend"), recursive=True)
                                    if "checkpoints" not in p)[:20]
    project["landmarks_json"] = any(os.path.isfile(os.path.join(h, "reference", "landmarks.json")) for h in homes)
    project["progress_md"] = sorted(cli.host(os.path.join(h, "progress.md")) for h in homes
                                    if os.path.isfile(os.path.join(h, "progress.md")))
    project["build_script"] = os.path.isfile(proj.path("src", "main.py"))
    out["project"] = project
    out["image_inspection"] = ("renders are PNG files; open them with your image-reading tool. If you cannot "
                               "view images in this session, say so instead of describing them.")
    if problems:
        out["problems"] = problems
    return out


cli.run("env_check", build_parser, main)
