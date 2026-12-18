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

    # --- rigging: the starter rig through every rig tool ---------------------------
    p = subprocess.run([os.path.join(BM, "new_project.sh"), proj, "--rig"], capture_output=True, text=True)
    check("new_project.sh --rig adds the rig starter and keeps the rest",
          p.returncode == 0 and all(os.path.isfile(f) for f in ("src/rig.py", "src/rig_utils.py", "rig/poses.json"))
          and "kept     src/main.py" in p.stdout, p.stdout[-300:] + p.stderr)
    main_path = os.path.join("src", "main.py")
    main_src = open(main_path).read()
    rigged = main_src.replace("import materials  # noqa: E402", "import materials  # noqa: E402\nimport rig  # noqa: E402")
    rigged = rigged.replace("    materials.apply()\n", "    materials.apply()\n    rig.build(subject)\n")
    assert "rig.build(subject)" in rigged and "import rig " in rigged
    open(main_path, "w").write(rigged)
    build("rig starter")
    rc = tool("rig_check.py")
    check("rig_check: starter rig is clean with 4 bones, Root alone unweighted",
          rc.get("verdict") == "clean" and rc.get("bones") == 4 and rc.get("bones_without_weights") == ["Root"], rc)
    rc = tool("rig_check.py", "--profile", "godot-humanoid")
    check("rig_check: the humanoid profile names the required bones a spine-only rig lacks",
          "Head" in ((rc.get("profile") or {}).get("missing_required") or []) and rc.get("verdict") != "clean", rc.get("profile"))
    # the skeleton's entry in model-config.json: any engine, any bones, the project's own naming
    mc = tool("model_config.py", "--set", "rig.rigged=true", python=True)
    check("model_config: a rigged project with no skeleton on record asks for its skeletons",
          "skeletons" in (mc.get("undecided") or []), mc.get("undecided"))
    mc = tool("model_config.py", "--add-skeleton", "spine", "--set", "skeletons.spine.naming=free",
              "--set", "skeletons.spine.max_bones=3", "--set", "target.engine=some other engine", python=True)
    und = mc.get("undecided") or []
    check("model_config: a skeleton is added by name with its decisions open, and any engine name is taken",
          "skeletons.spine.bones" in und and "skeletons.spine.naming" not in und and "skeletons.spine.across_variants" not in und
          and "no automated check" in str(mc.get("engine_check")) and not mc.get("problems"), mc)
    rc = tool("rig_check.py")
    check("rig_check: the bone budget comes from the skeleton's entry, and free naming compares with nothing",
          rc.get("skeleton") == "spine" and (rc.get("bone_budget") or {}).get("over") is True and "profile" not in rc
          and rc.get("verdict") != "clean", rc)
    json.dump({"bones": [["Root", None, False], ["Hips", "Root", True], ["Tail", "Hips", True]]}, open("rig/names.json", "w"))
    tool("model_config.py", "--set", "skeletons.spine.naming=rig/names.json", "--set", "skeletons.spine.max_bones=none", python=True)
    rc = tool("rig_check.py")
    check("rig_check: a profile file of the project is a naming convention like the built-in one",
          (rc.get("profile") or {}).get("missing_required") == ["Tail"] and "bone_budget" not in rc, rc)
    refused = tool("model_config.py", "--set", "skeletons.spine.naming=mixamo", expect_ok=False, python=True)
    check("model_config: refuses a naming that is neither built in, a profile file, nor free",
          refused.get("ok") is False and "naming must be" in str(refused.get("error")), refused)
    mc = tool("model_config.py", "--remove-skeleton", "spine", "--set", "rig.rigged=null", "--set", "target.engine=null", python=True)
    check("model_config: a skeleton's entry can be removed", (mc.get("config") or {}).get("skeletons") == {}, mc.get("config"))
    os.remove("rig/names.json")
    ps = tool("pose_sheet.py")
    rows = {r["pose"]: r for r in ps.get("poses", [])}
    check("pose_sheet: rest moves nothing, bending moves the upper body without tearing it",
          rows.get("rest", {}).get("moved_vertices") == 0 and rows.get("bend_forward", {}).get("moved_vertices", 0) > 20
          and rows["bend_forward"]["max_stretch"]["ratio"] < 1.5, rows)
    check("pose_sheet: wrote a sheet per pose and an overview",
          all(os.path.isfile("renders/latest/pose_%s.png" % n) for n in rows) and os.path.isfile(ps.get("overview") or "-"), ps.get("overview"))
    cp = tool("checkpoint.py", "save", "--label", "rigged", python=True)
    check("checkpoint: keeps the pose file with the source",
          os.path.isfile(os.path.join((cp.get("saved") or {}).get("path") or "-", "rig", "poses.json")), cp)
    r = tool("render.py", "--mode", "clay", "--pose", "bend_forward", "--view", "right")
    check("render --pose: names the image after the pose", "bend_forward" in (r.get("image") or ""), r.get("image"))
    ex = tool("export.py", "--format", "glb,fbx")
    for e in ex.get("exports", []):
        back = (e.get("reimported") or {}).get("skeleton") or {}
        check("export: %s keeps the skeleton and the skin" % e.get("format"),
              e.get("ok") and back.get("bones") == 4 and back.get("skinned_meshes") == 1, e)
    if shutil.which("godot") or shutil.which("godot4") or os.environ.get("GODOT"):
        gd = tool("godot_check.py", "--pose", "bend_forward", python=True)
        check("godot_check: Godot imports one skinned mesh on a 4-bone skeleton and renders the pose",
              (gd.get("skeleton") or {}).get("bones") == 4 and gd.get("skinned_meshes") == 1
              and all(os.path.isfile(i) for i in gd.get("images") or ["-"]), gd)
    else:
        print("SKIP  godot_check.py (no Godot on PATH; set GODOT=/path/to/godot to include it)", flush=True)

    # --- rigging: every kind of weight rule, and mirrored poses ---------------------
    open("rigparts.py", "w").write(
        "import os, sys\n"
        "import numpy as np\n"
        "sys.path.insert(0, os.path.join(os.getcwd(), 'src'))\n"
        "sys.path.insert(0, %r)\n"
        "import materials, rig_utils as ru, scene_utils as su\n"
        "from bmk import rig as poses\n"
        "su.reset_scene()\n"
        "c = su.ensure_collection('Subject')\n"
        "F, U = (0, -1, 0), (0, 0, 1)\n"
        "body = su.loft('Body', [su.ring(0, 0, z, 0.3, 0.2) for z in (0.0, 0.5, 1.0, 1.5)], c)\n"
        "col = body.data.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER')\n"
        "for i, d in enumerate(col.data):\n"
        "    d.color = (0.8 + 0.4 * (i %% 2),) * 3 + (1.0,)\n"
        "body.data.materials.append(materials.principled('painted', (0.8, 0.3, 0.1), paint='Col'))\n"
        "arms = {}\n"
        "for s, tag in ((1, 'L'), (-1, 'R')):\n"
        "    path = [(s * x, 0, 1.4) for x in (0.3, 0.55, 0.6, 0.65, 0.9)]\n"
        "    arms[tag] = su.loft_group('Arm_' + tag, [su.tube_rings(path, [(0.12, 0.12)] * 5, (0, 1, 0), up=U)], c)\n"
        "decal = su.new_mesh_object('Decal', [(-0.05, -0.21, 0.95), (0.05, -0.21, 0.95), (0.05, -0.21, 1.05), (-0.05, -0.21, 1.05)], [(0, 1, 2, 3)], c)\n"
        "band = su.new_mesh_object('Band', [(0.88, -0.07, 1.4), (0.88, 0.07, 1.4), (0.88, 0, 1.47)], [(0, 1, 2)], c)\n"
        "hat = su.loft('Hat', [su.ring(0, 0, z, 0.2, 0.2, n=8) for z in (1.5, 1.7)], c)\n"
        "bones = ru.mirrored([('Hips', None, (0, 0, 0), (0, 0, 0.5), F), ('Spine', 'Hips', (0, 0, 0.5), (0, 0, 1.0), F),\n"
        "                     ('Chest', 'Spine', (0, 0, 1.0), (0, 0, 1.5), F),\n"
        "                     ('LeftUpperArm', 'Chest', (0.3, 0, 1.4), (0.6, 0, 1.4), U),\n"
        "                     ('LeftLowerArm', 'LeftUpperArm', (0.6, 0, 1.4), (0.9, 0, 1.4), U)])\n"
        "arm = ru.build_armature('Armature', bones, c)\n"
        "assert len(arm.data.bones) == 7 and arm.data.bones['RightLowerArm'].parent.name == 'RightUpperArm'\n"
        "ru.skin(body, arm, ru.Chain([('Hips', (0, 0, 0)), ('Spine', (0, 0, 0.5)), ('Chest', (0, 0, 1.0))], end=(0, 0, 1.5), blend=0.1))\n"
        "for s, tag, side in ((1, 'L', 'Left'), (-1, 'R', 'Right')):\n"
        "    ru.skin(arms[tag], arm, ru.Chain([(side + 'UpperArm', (s * 0.3, 0, 1.4)), (side + 'LowerArm', (s * 0.6, 0, 1.4))],\n"
        "                                     end=(s * 0.9, 0, 1.4), blend=0.05))\n"
        "ru.skin(decal, arm, ru.per_face(decal, ru.from_surface(body)))\n"
        "ru.skin(band, arm, ru.from_vertices(arms['L']))\n"
        "ru.skin(hat, arm, 'Chest')\n"
        "ring, w = ru.vertex_ints(arms['L'], 'ring'), ru.weights_of(arms['L'])\n"
        "assert all(abs(w[i].get('LeftUpperArm', 0) - 0.5) < 0.02 for i, r in enumerate(ring) if r == 2), 'joint ring is not half and half'\n"
        "assert all(list(w[i]) == ['LeftUpperArm'] for i, r in enumerate(ring) if r <= 1), 'ring a blend away is not one bone'\n"
        "assert all(list(w[i]) == ['LeftLowerArm'] for i, r in enumerate(ring) if r >= 3)\n"
        "dw = ru.weights_of(decal)\n"
        "assert all(set(x) <= {'Spine', 'Chest'} and abs(sum(x.values()) - 1) < 1e-6 for x in dw), dw\n"
        "assert all(abs(x.get('Chest', 0) - dw[0].get('Chest', 0)) < 1e-6 for x in dw), 'per_face gave one face two weightings'\n"
        "assert all(list(x) == ['LeftLowerArm'] for x in ru.weights_of(band))\n"
        "assert ru.blend((0.5, {'a': 2.0}), (0.5, {'b': 1.0})) == {'a': 0.5, 'b': 0.5}\n"
        "try:\n"
        "    ru.skin(hat, arm, 'Nose')\n"
        "    raise SystemExit('skin() accepted a bone that does not exist')\n"
        "except ValueError:\n"
        "    ru.skin(hat, arm, 'Chest')\n"
        "rest = poses.snapshot([arms['L'], arms['R']])\n"
        "poses.apply(arm, {'*UpperArm': [['y', -40], ['x', 20]], '*LowerArm': [['bx', 30], ['bz', 15], ['move', [0.02, 0, 0.01]]]})\n"
        "posed = poses.snapshot([arms['L'], arms['R']])\n"
        "L, R = posed['Arm_L'][0], posed['Arm_R'][0]\n"
        "assert np.abs(L - rest['Arm_L'][0]).max() > 0.1, 'the pose moved nothing'\n"
        "gap = np.abs((L * np.array([-1, 1, 1]))[:, None, :] - R[None, :, :]).sum(-1).min(1).max()\n"
        "assert gap < 1e-4, 'a * pose is not mirror symmetric: %%g' %% gap\n"
        "assert L[:, 2].max() > rest['Arm_L'][0][:, 2].max() + 0.05, 'a negative y turn should raise the left arm'\n"
        "poses.reset(arm)\n"
        "su.save_blend(os.path.join(os.getcwd(), 'output', 'rigparts.blend'))\n" % BM)
    p = subprocess.run([SH, "rigparts.py"], capture_output=True, text=True)
    check("rig_utils: chain, rigid, surface, per-face and nearest-vertex rules weight as documented; * poses mirror",
          p.returncode == 0 and os.path.isfile("output/rigparts.blend"), (p.stderr[-500:] + p.stdout[-500:]))
    rc = tool("rig_check.py", "--blend", "output/rigparts.blend")
    check("rig_check: the parts rig is clean, 7 bones, 6 skinned meshes",
          rc.get("verdict") == "clean" and rc.get("bones") == 7 and len(rc.get("meshes") or []) == 6, rc)
    ex = tool("export.py", "--blend", "output/rigparts.blend", "--name", "rigparts", "--format", "glb")
    e = (ex.get("exports") or [{}])[0]
    check("export: a painted material keeps its colour (Color Attribute x colour through a Multiply mix)",
          e.get("ok") and not e.get("notes") and not ex.get("notes"), ex)
    for f in ("output/rigparts.blend", "output/rigparts.glb", "rigparts.py"):
        if os.path.isfile(f):
            os.remove(f)
    open(main_path, "w").write(main_src)
    build("rig removed again")

    # --- model-config.json ----------------------------------------------------------
    mc = tool("model_config.py", python=True)
    und = mc.get("undecided") or []
    check("model_config: a new project has its config, with every decision open",
          (mc.get("config") or {}).get("style", {}).get("id") is None and "style.id" in und and "modular.enabled" in und, mc)
    mc = tool("model_config.py", "--set", "style.id=low-poly-faceted", "--set", "subject=character",
              "--set", "target.triangle_budget=100", "--set", "modular.enabled=false", python=True)
    check("model_config: --set records decisions and names the references that match them",
          mc.get("saved") and "references/low-poly.md" in (mc.get("read") or []) and "style.id" not in (mc.get("undecided") or ["style.id"]), mc)
    refused = tool("model_config.py", "--set", "style.id=cartoon", expect_ok=False, python=True)
    check("model_config: refuses a style id it does not know", refused.get("ok") is False and "not a known style" in str(refused.get("error")), refused)
    ins = tool("inspect_mesh.py")
    check("inspect: warns when the model is over the triangle budget of the config",
          (ins.get("triangle_budget") or {}).get("over") is True and ins.get("warn", 0) >= 1, ins.get("triangle_budget"))
    tool("model_config.py", "--set", "target.triangle_budget=null", python=True)
    over = tool("render.py", "--mode", "clay", "--variant", "x", "--no-history", expect_ok=False)
    check("a single-model project refuses --variant", over.get("ok") is False and "modular" in str(over.get("error")), over)

    # --- a modular project: two variants of one shared source --------------------------
    mod = os.path.join(work, "mod")
    p = subprocess.run([os.path.join(BM, "new_project.sh"), mod, "--modular", "--variant", "tall", "--variant", "short", "--rig"],
                       capture_output=True, text=True)
    check("new_project.sh --modular lays out shared source and a folder per variant",
          p.returncode == 0 and all(os.path.isfile(os.path.join(mod, f)) for f in
                                    ("model-config.json", "src/variants.py", "variants/tall/variant.py", "variants/short/progress.md"))
          and not os.path.exists(os.path.join(mod, "reference")), p.stdout[-300:] + p.stderr)
    os.chdir(mod)
    open("variants/tall/wide.py", "w").write(
        "import config\nfrom components import placeholder\n\n\ndef build(subject):\n"
        "    config.DIMENSIONS['width'] = 1.6\n    return placeholder.build(subject)\n")
    spec = open("variants/tall/variant.py").read()
    open("variants/tall/variant.py", "w").write(
        spec.replace("PARTS = {}", 'PARTS = {"body": "own:wide"}').replace("OVERRIDES = {}", 'OVERRIDES = {"DIMENSIONS": {"height": 2.6}}'))
    src = open("src/main.py").read()
    src = src.replace("import materials  # noqa: E402", "import materials  # noqa: E402\nimport rig  # noqa: E402")
    open("src/main.py", "w").write(src.replace("    materials.apply()\n", "    materials.apply()\n    rig.build(subject)\n"))
    p = subprocess.run([SH, "src/main.py"], capture_output=True, text=True)
    check("modular build: refuses to guess the variant", p.returncode != 0 and "say which variant" in p.stdout + p.stderr, p.stdout[-300:])
    for v in ("tall", "short"):
        p = subprocess.run([SH, "src/main.py", "--variant", v], capture_output=True, text=True)
        check("modular build: variant %s" % v, p.returncode == 0 and os.path.isfile("variants/%s/output/model.blend" % v), p.stderr[-300:] + p.stdout[-300:])
    r = tool("render.py", "--mode", "clay", expect_ok=False)
    check("modular tools: ask for --variant and list the variants", r.get("ok") is False and "short, tall" in str(r.get("error")), r)
    r = tool("render.py", "--variant", "tall", "--mode", "clay")
    check("modular tools: renders go to the variant's own folder", (r.get("image") or "").startswith("variants/tall/renders/latest/"), r.get("image"))
    dims = {v: (tool("inspect_mesh.py", "--variant", v).get("subject") or {}).get("dimensions") or [0, 0, 0] for v in ("tall", "short")}
    check("variants: OVERRIDES and an own part change one variant and leave the other at the base",
          abs(dims["tall"][2] - 2.6) < 1e-3 and abs(dims["tall"][0] - 1.6) < 1e-3
          and abs(dims["short"][2] - 2.0) < 1e-3 and abs(dims["short"][0] - 0.8) < 1e-3, dims)
    p = subprocess.run(["python3", "-c",
                        "import sys; sys.path.insert(0, 'src'); import variants as v\n"
                        "x = v.Variant('x', '.', {'hat': None})\n"
                        "assert v.chosen(x, {'body': 'b', 'hat': 'h'}) == {'body': 'b', 'hat': None}\n"
                        "try:\n    v.chosen(v.Variant('x', '.', {'tail': 't'}), {'body': 'b'})\n    raise AssertionError('accepted an unknown slot')\n"
                        "except SystemExit:\n    pass\n"
                        "d = {'a': {'b': 1, 'c': 2}, 'e': (1, 2)}; v.merge(d, {'a': {'b': 5}, 'e': (3,)})\n"
                        "assert d == {'a': {'b': 5, 'c': 2}, 'e': (3,)}, d\n"], capture_output=True, text=True)
    check("variants: a slot can be emptied, an unknown slot is refused, overrides merge dicts and replace the rest",
          p.returncode == 0, p.stderr[-400:])
    rc = tool("rig_check.py", "--variant", "tall")
    check("rig_check: says which variants it could not compare yet", rc.get("not_compared") == ["short"], rc)
    rc = tool("rig_check.py", "--variant", "short")
    check("rig_check: a taller variant with the same bones passes the same-bones rule",
          rc.get("same_skeleton_as") == ["tall"] and rc.get("verdict") == "clean", rc)
    sk = json.load(open("variants/tall/output/skeleton.json"))
    sk["Tail"] = ["Hips", [0, 0, 0]]
    json.dump(sk, open("variants/tall/output/skeleton.json", "w"))
    rc = tool("rig_check.py", "--variant", "short")
    check("rig_check: a variant with different bones is a problem", "only in tall: Tail" in json.dumps(rc.get("problems")), rc.get("problems"))
    ps = tool("pose_sheet.py", "--variant", "short", "--poses", "bend_forward")
    check("pose_sheet: shared poses, the variant's own renders",
          ((ps.get("poses") or [{}])[0].get("image") or "").startswith("variants/short/renders/latest/"), ps)
    # several skeletons in one project: each variant names its own
    p = subprocess.run([os.path.join(BM, "new_project.sh"), mod, "--variant", "blob", "--rig", "--skeleton", "stub"],
                       capture_output=True, text=True)
    mc = tool("model_config.py", "--add-skeleton", "spine", "--set", "rig.rigged=true", python=True)
    check("new_project.sh --rig --skeleton adds that skeleton's rig module, pose file and config entry",
          p.returncode == 0 and os.path.isfile("src/rig_stub.py") and os.path.isfile("rig/stub/poses.json")
          and sorted((mc.get("config") or {}).get("skeletons") or {}) == ["spine", "stub"], p.stdout[-300:] + p.stderr)
    shutil.copyfile("src/rig.py", "src/rig_spine.py")
    open("src/rig_stub.py", "w").write(open("src/rig_spine.py").read().replace('"Chest"', '"Top"'))
    json.dump({"poses": {"rest": {"bones": {}}, "nod": {"bones": {"Top": [["x", 25]]}}}}, open("rig/stub/poses.json", "w"))
    src = open("src/main.py").read()
    src = src.replace("import rig  # noqa: E402", "import importlib  # noqa: E402")
    src = src.replace("    rig.build(subject)\n", '    importlib.import_module("rig_" + VARIANT.skeleton).build(subject)\n')
    assert "rig_" in src
    open("src/main.py", "w").write(src)
    r = tool("rig_check.py", "--variant", "short", expect_ok=False)
    check("several skeletons: a variant that does not name its skeleton is asked to",
          r.get("ok") is False and "SKELETON" in str(r.get("error")), r)
    for v, s in (("tall", "spine"), ("short", "spine"), ("blob", "stub")):
        with open("variants/%s/variant.py" % v, "a") as f:
            f.write('\nSKELETON = "%s"\n' % s)
        p = subprocess.run([SH, "src/main.py", "--variant", v], capture_output=True, text=True)
        check("several skeletons: variant %s builds on %s" % (v, s), p.returncode == 0, p.stderr[-300:] + p.stdout[-300:])
    tool("rig_check.py", "--variant", "tall")
    rc = tool("rig_check.py", "--variant", "blob")
    check("several skeletons: a variant on another skeleton may have other bones",
          rc.get("verdict") == "clean" and rc.get("skeleton") == "stub" and rc.get("same_skeleton_as") == []
          and sorted(rc.get("variants_on_another_skeleton") or {}) == ["short", "tall"], rc)
    rc = tool("rig_check.py", "--variant", "short")
    check("several skeletons: variants on one skeleton are still compared with each other",
          rc.get("verdict") == "clean" and rc.get("same_skeleton_as") == ["tall"]
          and rc.get("variants_on_another_skeleton") == {"blob": "stub"}, rc)
    ps = tool("pose_sheet.py", "--variant", "blob", "--poses", "nod")
    check("several skeletons: a skeleton's own pose file is used for its variants",
          [(r.get("pose"), r.get("moved_vertices", 0) > 0) for r in ps.get("poses") or []] == [("nod", True)], ps)
    ps = tool("pose_sheet.py", "--variant", "short", "--poses", "bend_forward")
    check("several skeletons: a skeleton without its own pose file uses rig/poses.json",
          [r.get("pose") for r in ps.get("poses") or []] == ["bend_forward"], ps)
    cp = tool("checkpoint.py", "save", "--label", "both", python=True)
    saved = (cp.get("saved") or {}).get("path") or "-"
    check("checkpoint: covers the config, the shared source and every variant",
          all(os.path.exists(os.path.join(saved, f)) for f in
              ("model-config.json", "src/variants.py", "rig/poses.json", "variants/tall/variant.py", "variants/tall/wide.py",
               "variants/tall/output/model.blend", "variants/short/output/model.blend")), sorted(os.listdir(saved)) if os.path.isdir(saved) else saved)
    open("variants/tall/variant.py", "w").write(spec)
    os.remove("variants/tall/wide.py")
    res = tool("checkpoint.py", "restore", "1", python=True)
    check("checkpoint: restore brings a variant's own source back",
          "own:wide" in open("variants/tall/variant.py").read() and os.path.isfile("variants/tall/wide.py"), res)
    os.chdir(proj)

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
