#!/usr/bin/env python3
"""Exercise the whole toolkit against a throwaway project.

    python3 selftest.py [--keep] [--skip-final]

Builds the template project, makes a synthetic reference from a deliberately
different build of it, then checks that every tool runs and that the numbers
behave: an identical model scores ~perfect, a different one does not.
Run it after changing the toolkit or upgrading Blender. --keep leaves the
project on disk and prints its path so the images can be looked at.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile

BM = os.path.dirname(os.path.abspath(__file__))
SH = os.path.join(BM, "blender.sh")
results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print("%s  %s%s" % ("PASS" if cond else "FAIL", name, ("  -- " + str(detail)) if detail and not cond else ""), flush=True)
    return bool(cond)


def tool(script, *args, expect_ok=True, python=False):
    cmd = (["python3"] if python else [SH]) + [os.path.join(BM, script)] + [str(a) for a in args]
    p = subprocess.run(cmd, capture_output=True, text=True)
    try:
        data = json.loads(p.stdout)
    except ValueError:
        data = {"ok": False, "error": "unparseable output", "stdout": p.stdout[-600:], "stderr": p.stderr[-600:]}
    label = "%s %s" % (script, " ".join(str(a) for a in args))
    if expect_ok:
        check(label, p.returncode == 0 and data.get("ok"), data.get("error") or data)
        img = data.get("image")
        if img and not (os.path.isfile(img) and os.path.getsize(img) > 500):
            check(label + " wrote its image", False, img)
    return data


def build(label):
    p = subprocess.run([SH, "src/main.py"], capture_output=True, text=True)
    check("build (%s)" % label, p.returncode == 0 and os.path.isfile("output/model.blend"), p.stderr[-400:] + p.stdout[-400:])


def main():
    keep = "--keep" in sys.argv
    work = tempfile.mkdtemp(prefix="bmk-selftest-")
    proj = os.path.join(work, "proj")
    p = subprocess.run([os.path.join(BM, "new_project.sh"), proj], capture_output=True, text=True)
    check("new_project.sh", p.returncode == 0 and os.path.isfile(os.path.join(proj, "src", "main.py")), p.stderr)
    os.chdir(proj)

    env = tool("env_check.py")
    check("env: numpy + OpenImageIO present", env.get("python_modules", {}).get("numpy") and env["python_modules"].get("OpenImageIO"))
    check("env: test render ok", env.get("test_render") == "ok", env.get("problems"))

    # --- synthetic reference: a taller, wider build of the same placeholder ----
    cfg_path = os.path.join("src", "config.py")
    original = open(cfg_path).read()
    grey = original.replace('"height": 2.0', '"height": 2.2').replace('"width": 0.8', '"width": 1.0')
    target = grey.replace("(0.60, 0.60, 0.62)", "(0.85, 0.30, 0.08)")
    assert target != grey != original

    # A grey subject on the grey backdrop cannot be keyed cleanly; the tool must say so.
    open(cfg_path, "w").write(grey)
    build("grey target variant")
    tool("render.py", "--mode", "preview", "--res", 1024, "--out", "reference/original.png")
    sil = tool("silhouette.py", "--no-history")
    check("silhouette: refuses an IoU when the key leaks into the subject",
          sil.get("reference_mask", {}).get("reliable") is False and sil.get("metrics") is None, sil.get("reference_mask"))

    open(cfg_path, "w").write(target)
    build("target variant")
    tool("render.py", "--mode", "preview", "--res", 1024, "--out", "reference/original.png")
    check("reference image written", os.path.isfile("reference/original.png"))

    sil = tool("silhouette.py")
    m = sil.get("metrics") or {}
    check("silhouette: flat background keyed reliably", sil.get("reference_mask", {}).get("reliable"), sil.get("reference_mask"))
    check("silhouette: identical model scores IoU > 0.97", (m.get("iou") or 0) > 0.97, m.get("iou"))
    bbox = [round(v * 1024) for v in (m.get("reference_bbox") or [0, 0, 1, 1])]

    boot = {"resolution": [1024, 1024], "landmarks": {"subject_top": {"pixel": [0, 0]}, "subject_bottom": {"pixel": [0, 0]}}}
    json.dump(boot, open("reference/landmarks.json", "w"))
    lm = tool("landmarks.py", "--no-render")
    pos = {r["name"]: r["model"] for r in lm.get("landmarks", [])}
    check("landmarks: both LM_ empties projected", set(pos) == {"subject_top", "subject_bottom"}, pos)
    ref = {"resolution": [1024, 1024], "subject_bbox": bbox,
           "landmarks": {"subject_top": {"pixel": pos.get("subject_top", [0, 0]), "weight": 2},
                         "subject_bottom": {"pixel": pos.get("subject_bottom", [0, 0]), "weight": 5}},
           "proportions": {"unit": {"num": ["subject_top", "subject_bottom"], "den": ["subject_top", "subject_bottom"]}}}
    json.dump(ref, open("reference/landmarks.json", "w"), indent=1)
    lm = tool("landmarks.py")
    err = lm.get("weighted_mean_error_pct")
    check("landmarks: identical model has ~0 error", err is not None and err < 0.2, err)
    top_y, bottom_y = pos.get("subject_top", [0, 0])[1], pos.get("subject_bottom", [0, 0])[1]
    check("landmarks: top projects above bottom, inside the subject bbox",
          top_y < bottom_y and bbox[1] - 3 <= top_y and bottom_y <= bbox[3] + 3, (pos, bbox))

    # --- the model under test: the original proportions -------------------------
    open(cfg_path, "w").write(original)
    build("model under test")

    for mode in ("clay", "preview", "reference", "silhouette", "wireframe", "normals", "depth", "ids", "multiview"):
        tool("render.py", "--mode", mode)
    tool("render.py", "--mode", "wireframe", "--cage", "--view", "three_quarter")
    tool("render.py", "--mode", "clay", "--view", "orbit:120:10")
    tool("render.py", "--mode", "detail", "--focus", "subject_top", "--style", "clay")
    tool("render.py", "--mode", "detail", "--focus", "Placeholder")
    tool("render.py", "--mode", "multiview", "--style", "preview", "--views", "front,right,top")
    cmp_ = tool("render.py", "--mode", "comparison", "--style", "clay")
    check("comparison: no aspect warning", not cmp_.get("warnings"), cmp_.get("warnings"))
    tool("render.py", "--mode", "comparison")
    tool("render.py", "--mode", "overlay", "--crop", "0.25,0.0,0.75,0.5")

    sil = tool("silhouette.py")
    iou = (sil.get("metrics") or {}).get("iou") or 0
    check("silhouette: different model scores 0.5 < IoU < 0.95", 0.5 < iou < 0.95, iou)
    hr = ((sil.get("metrics") or {}).get("bbox") or {}).get("height_ratio") or 0
    check("silhouette: model reads as shorter than the reference", 0.85 < hr < 0.97, hr)

    lm = tool("landmarks.py", "--phase", "refinement")
    rows = {r["name"]: r for r in lm.get("landmarks", [])}
    check("landmarks: shorter model's top sits lower (dy > 0) and is over the limit",
          rows.get("subject_top", {}).get("dy", 0) > 5 and "subject_top" in lm.get("over_limit", []), rows.get("subject_top"))
    check("landmarks: bottom still matches", rows.get("subject_bottom", {}).get("error_pct", 99) < 0.5, rows.get("subject_bottom"))

    # --- pixels to 3D -------------------------------------------------------------
    w = tool("px2world.py", "--world", "p=0.1,0.0,1.0")
    px = ((w.get("projected") or [{}])[0].get("pixel") or [0, 0])
    spot = "p=%s,%s" % (px[0], px[1])
    back = tool("px2world.py", spot, "--plane", "y=0")
    hit = ((back.get("points") or [{}])[0].get("world") or [9, 9, 9])
    check("px2world: world -> pixel -> world round-trips", max(abs(a - b) for a, b in zip(hit, (0.1, 0.0, 1.0))) < 0.003, hit)
    surf = tool("px2world.py", spot, "--surface")
    row = (surf.get("points") or [{}])[0]
    check("px2world: a ray into the model hits its surface in front of the plane",
          row.get("object") == "Placeholder" and (row.get("world") or [0, 0, 0])[1] < 0, row)
    tilt = tool("px2world.py", spot, "--plane-point", "0,0,0", "--plane-normal", "-0.0,-1,0", "--local", "1,0,0;0,0,1")
    loc = ((tilt.get("points") or [{}])[0].get("local") or [9, 9])
    check("px2world: tilted plane reports local offsets (and a value may start with a minus sign)",
          abs(loc[0] - 0.1) < 0.003 and abs(loc[1] - 1.0) < 0.003, tilt.get("error") or loc)
    fix = tool("px2world.py", "--landmarks", "all")
    moves = {r["name"]: r.get("delta") or [0, 0, 0] for r in fix.get("landmarks", [])}
    check("px2world: the shorter model's top landmark needs to move up, the bottom stays",
          moves.get("subject_top", [0, 0, 0])[2] > 0.1 and abs(moves.get("subject_bottom", [0, 0, 9])[2]) < 0.01, moves)

    # --- template tube helpers ------------------------------------------------------
    open("tube.py", "w").write(
        "import os, sys\n"
        "sys.path.insert(0, os.path.join(os.getcwd(), 'src'))\n"
        "import scene_utils as su\n"
        "su.reset_scene()\n"
        "c = su.ensure_collection('Subject')\n"
        "finger = su.tube_rings([(0, 0, 1.0), (0, 0, 0.7), (0, -0.2, 0.5), (0, -0.4, 0.55)],\n"
        "                       [(0.2, 0.2), (0.2, 0.18), (0.18, 0.16), (0.16, 0.14)], (1, 0, 0), section=su.OCT, tip=(0.5, 0.04))\n"
        "thumb = su.tube_rings([(0.6, 0, 0.4), (0.6, 0, 0.7), (0.6, 0, 1.0)], [(0.2, 0.2)] * 3, (0, 1, 0))\n"
        "su.loft_group('Tubes', [finger, thumb], c)\n"
        "su.save_blend(os.path.join(os.getcwd(), 'output', 'tube.blend'))\n")
    p = subprocess.run([SH, "tube.py"], capture_output=True, text=True)
    check("template: tube_rings + loft_group build", p.returncode == 0 and os.path.isfile("output/tube.blend"), p.stderr[-300:] + p.stdout[-300:])
    tb = tool("inspect_mesh.py", "--blend", "output/tube.blend")
    check("template: tubes are closed and face outward whichever way their path runs", tb.get("warn") == 0, tb.get("issues"))
    os.remove("output/tube.blend")
    os.remove("tube.py")

    shutil.copyfile(os.path.join(BM, "..", "templates", "components", "hand.py"), os.path.join("src", "components", "hand.py"))
    open("hands.py", "w").write(
        "import os, sys\n"
        "sys.path.insert(0, os.path.join(os.getcwd(), 'src'))\n"
        "import scene_utils as su\n"
        "from components import hand\n"
        "su.reset_scene()\n"
        "c = su.ensure_collection('Subject')\n"
        "for side, tag in ((-1, 'L'), (1, 'R')):\n"
        "    obj, marks = hand.build('Hand_' + tag, c, (side * 0.4, 0.0, 1.0), side, 0.1)\n"
        "    assert set(marks) == {'hand_bottom', 'thumb_tip', 'knuckle_outer'}, marks\n"
        "    assert marks['hand_bottom'][2] < marks['thumb_tip'][2] < 1.0, marks\n"
        "    hand.paint_planes(obj, hand.frame(side, hand.SPEC['turn_deg'], hand.SPEC['tilt_deg'])[1])\n"
        "    for name, at in marks.items():\n"
        "        su.add_landmark(name + '_' + tag, at, c, parent=obj)\n"
        "su.save_blend(os.path.join(os.getcwd(), 'output', 'hands.blend'))\n")
    p = subprocess.run([SH, "hands.py"], capture_output=True, text=True)
    check("component: hand.py builds both hands with landmarks", p.returncode == 0 and os.path.isfile("output/hands.blend"), p.stderr[-400:] + p.stdout[-400:])
    hb = tool("inspect_mesh.py", "--blend", "output/hands.blend")
    check("component: hands are closed, outward-facing shells", hb.get("warn") == 0, hb.get("issues"))
    sizes = sorted((o.get("dimensions") or [0, 0, 0])[2] for o in hb.get("objects", []) if str(o.get("object", "")).startswith("Hand_"))
    check("component: a hand is about 2.6 palm lengths tall and the two are mirror images",
          len(sizes) == 2 and abs(sizes[0] - sizes[1]) < 1e-3 and 0.22 < sizes[0] < 0.30, sizes)
    os.remove("output/hands.blend")
    os.remove("hands.py")
    os.remove(os.path.join("src", "components", "hand.py"))

    tool("compare.py")
    tool("compare.py", "--crop", "0.3,0.05,0.7,0.5", "--panels", "reference,render,checker,diff,edges", "--name", "compare_crop")
    tool("compare.py", "--previous", "silhouette")
    tool("contact_sheet.py", "--progress", "silhouette", "--with-reference")
    tool("contact_sheet.py", "--glob", "renders/latest/*.png", "--tile", 256, "--name", "everything")

    ins = tool("inspect_mesh.py")
    check("inspect: clean placeholder has no warnings", ins.get("warn") == 0, ins.get("issues"))

    # --- a deliberately broken mesh ---------------------------------------------
    open("bad.py", "w").write(
        "import bpy, bmesh\n"
        "bpy.ops.wm.read_factory_settings(use_empty=True)\n"
        "c = bpy.data.collections.new('Subject'); bpy.context.scene.collection.children.link(c)\n"
        "v = [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1),(1,1,1),(5,5,5)]\n"
        "f = [(0,1,2,3),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,8),(3,0,4,7)]\n"
        "m = bpy.data.meshes.new('Bad'); m.from_pydata(v, [], f); m.update()\n"
        "o = bpy.data.objects.new('Bad', m); c.objects.link(o)\n"
        "m2 = bpy.data.meshes.new('Far'); m2.from_pydata([(9,9,9),(10,9,9),(9,10,9)], [], [(0,1,2)]); m2.update()\n"
        "o2 = bpy.data.objects.new('Far', m2); c.objects.link(o2)\n"
        "import os; bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.getcwd(), 'output', 'bad.blend'))\n")
    p = subprocess.run([SH, "bad.py"], capture_output=True, text=True)
    check("built the broken test mesh", p.returncode == 0 and os.path.isfile("output/bad.blend"), p.stderr[-300:])
    bad = tool("inspect_mesh.py", "--blend", "output/bad.blend")
    text = json.dumps(bad.get("issues", []))
    check("inspect: finds duplicate verts", "duplicate vert" in text, text)
    check("inspect: finds loose vert", "loose vert" in text, text)
    check("inspect: finds inconsistent normals", "face normals" in text or "points inward" in text, text)
    check("inspect: finds the floating part", "possibly floating" in text, text)
    os.remove("output/bad.blend")
    os.remove("bad.py")

    # --- checkpoints (plain python) ----------------------------------------------
    tool("checkpoint.py", "save", "--label", "First state", "--best", python=True)
    open(cfg_path, "w").write(target)
    tool("checkpoint.py", "save", "--label", "second", python=True)
    lst = tool("checkpoint.py", "list", python=True)
    check("checkpoint: two saved, first is best", len(lst.get("checkpoints", [])) == 2 and lst.get("best") == "001-first-state", lst)
    res = tool("checkpoint.py", "restore", "1", python=True)
    check("checkpoint: restore brought the source back", open(cfg_path).read() == original, res)
    check("checkpoint: restore saved the previous state first", res.get("previous_state_saved_as", "").startswith("003-"), res)
    pr = tool("checkpoint.py", "prune", "--keep", "1", python=True)
    lst = tool("checkpoint.py", "list", python=True)
    ids = [c["id"] for c in lst.get("checkpoints", [])]
    check("checkpoint: prune keeps the best and the newest", "001-first-state" in ids and len(ids) == 2, (pr, ids))
    tool("checkpoint.py", "list")  # also runnable through Blender

    # --- reference helpers, export, non-square frames ---------------------------
    g = tool("crop.py", "--grid")
    check("crop: reports the source size", g.get("source_size") == [1024, 1024], g)
    tool("crop.py", "--box", "0.3,0.0,0.7,0.4", "--name", "top", "--grid")
    tool("crop.py", "--box", "300,0,720,410", "--name", "top_px")
    ex = tool("export.py", "--format", "glb,obj,stl,fbx")
    for e in ex.get("exports", []):
        check("export: %s round-trips" % e.get("format"), e.get("ok"), e)

    open(cfg_path, "w").write(original.replace("REFERENCE_RESOLUTION = (1024, 1024)", "REFERENCE_RESOLUTION = (800, 1200)"))
    build("portrait frame")
    r = tool("render.py", "--mode", "reference", "--no-history")
    check("portrait frame renders 512x768", r.get("resolution") == [512, 768], r.get("resolution"))
    check("reference mode warns about the aspect mismatch", any("aspect" in w for w in r.get("warnings", [])), r.get("warnings"))
    r = tool("render.py", "--mode", "comparison", "--no-history", "--out", os.path.join(work, "abs_path_test.png"))
    check("comparison warns that it is not registered", any("NOT registered" in w for w in r.get("warnings", [])), r.get("warnings"))
    check("absolute --out path is honoured", os.path.isfile(os.path.join(work, "abs_path_test.png")), r.get("image"))
    r = tool("render.py", "--mode", "clay", "--no-history", "--blend", os.path.abspath("output/model.blend"))
    open(cfg_path, "w").write(original)

    bad = tool("render.py", "--mode", "detail", expect_ok=False)
    check("usage errors are reported as JSON", bad.get("ok") is False and "usage" in str(bad.get("error")), bad)

    if "--skip-final" not in sys.argv:
        fin = tool("render.py", "--mode", "final", "--res", 256, "--samples", 16)
        print("      final device:", fin.get("device"))

    failed = [r for r in results if not r[1]]
    print("\n%d checks, %d failed" % (len(results), len(failed)))
    if keep or failed:
        print("project kept at: %s" % proj)
    else:
        os.chdir(BM)
        shutil.rmtree(work, ignore_errors=True)
    sys.exit(1 if failed else 0)


main()
