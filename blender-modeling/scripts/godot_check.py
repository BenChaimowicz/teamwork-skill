"""Open an exported model in Godot itself and report what the engine sees.

  godot_check.py                         import output/model.glb, report skeleton and meshes
  godot_check.py --pose wave             also render that test pose in Godot
  godot_check.py --pose blink --views front,three_quarter
  godot_check.py --post-import <skill>/templates/godot/post_import.gd

Blender re-importing its own export proves little about a game engine. This
runs Godot's importer on the file and reports the skeleton it built, whether
every mesh came in skinned, which humanoid bones Godot's retargeting would
miss, and which painted surfaces the engine draws without their paint. With --pose it also renders the model posed inside Godot, to
renders/latest/godot_<pose>_<view>.png: open it and compare with the same
pose from pose_sheet.py. A render opens a Godot window for a moment.

The throwaway Godot project is left in output/godot_check/, so it can be
opened in the editor. Godot is found through $GODOT, then godot or godot4 on
PATH. Needs only the Python standard library: run it with plain python3.
"""

import json
import math
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bmk import cli, paths, rig  # noqa: E402

VIEWS = {"front": (0, 0), "right": (90, 0), "back": (180, 0), "left": (-90, 0), "three_quarter": (35, 20),
         "three_quarter_left": (-35, 20), "three_quarter_back": (145, 20), "high": (35, 50), "low": (35, -15)}

IMPORT = '[remap]\n\nimporter="scene"\ntype="PackedScene"\n\n[params]\n\nimport_script/path="res://post_import.gd"\n'

PROJECT = 'config_version=5\n\n[application]\n\nconfig/name="blender-modeling check"\n'

COMMON = r'''
func conv(v):
    # Blender axes (Z up, front -Y) to Godot axes (Y up, front +Z)
    return Vector3(v[0], v[2], -v[1])

func load_model():
    var packed = load("res://model.glb")
    if packed == null:
        return null
    return packed.instantiate()
'''

CHECK = r'''extends SceneTree
''' + COMMON + r'''
func varied(colours):
    # true when a surface's vertex colours are more than plain white
    if colours == null:
        return false
    for c in colours:
        if abs(c.r - 1.0) > 0.01 or abs(c.g - 1.0) > 0.01 or abs(c.b - 1.0) > 0.01:
            return true
    return false

func _init():
    var out = {"godot": Engine.get_version_info()["string"]}
    var root = load_model()
    if root == null:
        out["error"] = "Godot could not load the file"
        print("BMK_JSON " + JSON.stringify(out))
        quit()
        return
    var skels = root.find_children("*", "Skeleton3D", true, false)
    out["skeletons"] = skels.size()
    var bones = []
    if skels.size() > 0:
        var sk = skels[0]
        for i in sk.get_bone_count():
            var p = sk.get_bone_parent(i)
            var o = sk.get_bone_global_rest(i).origin
            bones.append([sk.get_bone_name(i), sk.get_bone_name(p) if p >= 0 else "", [o.x, o.y, o.z]])
        var profile = SkeletonProfileHumanoid.new()
        var missing = []
        for i in profile.bone_size:
            if profile.is_required(i) and sk.find_bone(profile.get_bone_name(i)) < 0:
                missing.append(profile.get_bone_name(i))
        out["humanoid_required_missing"] = missing
    out["bones"] = bones
    var meshes = []
    for mi in root.find_children("*", "MeshInstance3D", true, false):
        var surfaces = mi.mesh.get_surface_count() if mi.mesh else 0
        var painted = 0
        var weighted = 0
        var lost = []
        for s in surfaces:
            var mat = mi.mesh.surface_get_material(s)
            var uses = mat is BaseMaterial3D and mat.vertex_color_use_as_albedo
            if uses:
                painted += 1
            elif mat is BaseMaterial3D and varied(mi.mesh.surface_get_arrays(s)[Mesh.ARRAY_COLOR]):
                lost.append(mat.resource_name)
            if mi.mesh.surface_get_format(s) & Mesh.ARRAY_FORMAT_BONES:
                weighted += 1
        meshes.append({"name": String(mi.name), "surfaces": surfaces, "skinned": mi.skin != null and weighted == surfaces,
                       "surfaces_using_vertex_colour": painted, "paint_not_shown": lost})
    out["meshes"] = meshes
    print("BMK_JSON " + JSON.stringify(out))
    root.free()
    quit()
'''

SHOT = r'''extends SceneTree
''' + COMMON + r'''
var job = {}
var shots = []
var frame = 0
var cam: Camera3D
var model: Node
var center = Vector3.ZERO
var radius = 1.0

func _initialize():
    job = JSON.parse_string(FileAccess.get_file_as_string("res://job.json"))
    model = load_model()
    root.add_child(model)
    var env = Environment.new()
    env.background_mode = Environment.BG_COLOR
    env.background_color = Color(0.11, 0.11, 0.12)
    env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
    env.ambient_light_color = Color(1, 1, 1)
    env.ambient_light_energy = 0.55
    var we = WorldEnvironment.new()
    we.environment = env
    root.add_child(we)
    var sun = DirectionalLight3D.new()
    sun.rotation_degrees = Vector3(-40, 30, 0)
    sun.light_energy = 1.1
    root.add_child(sun)
    cam = Camera3D.new()
    cam.fov = 30.0
    root.add_child(cam)
    cam.make_current()
    shots = job["views"]

func prepare():
    # once the scene is in the tree: hide, frame and pose
    for n in job["hide"]:
        var node = model.find_child(n, true, false)
        if node:
            node.visible = false
    var box = null
    var names = job["focus"]
    for mi in model.find_children("*", "MeshInstance3D", true, false):
        if names.size() > 0 and not (String(mi.name) in names):
            continue
        var b = mi.global_transform * mi.get_aabb()
        box = b if box == null else box.merge(b)
    if box == null:
        for mi in model.find_children("*", "MeshInstance3D", true, false):
            var b = mi.global_transform * mi.get_aabb()
            box = b if box == null else box.merge(b)
    center = box.get_center()
    radius = box.size.length() / 2.0
    var skels = model.find_children("*", "Skeleton3D", true, false)
    if skels.size() > 0:
        pose(skels[0], job["bones"])

func pose(sk, bones):
    for bone in bones:
        var i = sk.find_bone(bone)
        if i < 0:
            continue
        var rest_g = sk.get_bone_global_rest(i).basis.orthonormalized()
        var q = Quaternion.IDENTITY
        var move = Vector3.ZERO
        for step in bones[bone]:
            var kind = step[0]
            if kind == "move":
                move += conv(step[1])
            elif kind.length() == 1:
                var axis = conv([1.0 if kind == "x" else 0.0, 1.0 if kind == "y" else 0.0, 1.0 if kind == "z" else 0.0])
                q = (rest_g.inverse() * Basis(axis, deg_to_rad(step[1])) * rest_g).get_rotation_quaternion() * q
            else:
                var local = Vector3(1.0 if kind == "bx" else 0.0, 1.0 if kind == "by" else 0.0, 1.0 if kind == "bz" else 0.0)
                q = q * Quaternion(local, deg_to_rad(step[1]))
        var rest = sk.get_bone_rest(i)
        var parent = sk.get_bone_parent(i)
        var pb = sk.get_bone_global_rest(parent).basis.orthonormalized() if parent >= 0 else Basis.IDENTITY
        sk.set_bone_pose_rotation(i, rest.basis.get_rotation_quaternion() * q)
        sk.set_bone_pose_position(i, rest.origin + pb.inverse() * move)

func aim(view):
    var a = deg_to_rad(view[1])
    var e = deg_to_rad(view[2])
    var dir = Vector3(sin(a) * cos(e), sin(e), cos(a) * cos(e))
    var dist = radius * 1.08 / sin(deg_to_rad(cam.fov / 2.0))
    cam.position = center + dir * dist
    cam.look_at(center, Vector3.UP)

func _process(_delta):
    # a few frames to settle, then one view per few frames: aim, let it draw, save
    frame += 1
    if frame == 3:
        prepare()
    if frame < 6:
        return false
    var k = (frame - 6) / 4
    if k >= shots.size():
        return true
    if (frame - 6) % 4 == 0:
        aim(shots[k])
    if (frame - 6) % 4 == 3:
        root.get_texture().get_image().save_png("res://shots/" + shots[k][0] + ".png")
    return false
'''


def find_godot():
    env = os.environ.get("GODOT")
    if env:
        return env
    for name in ("godot", "godot4"):
        found = shutil.which(name)
        if found:
            return found
    raise cli.ToolError("Godot not found: install it or set GODOT=/path/to/godot")


def run_godot(godot, folder, args, timeout=240):
    try:
        done = subprocess.run([godot] + args, cwd=folder, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise cli.ToolError("Godot did not finish within %d s: %s" % (timeout, " ".join(args)))
    return (done.stdout or "") + (done.stderr or "")


def build_parser():
    p = cli.parser("godot_check", __doc__)
    p.add_argument("--file", help="exported file (default output/model.glb)")
    p.add_argument("--pose", help="comma-separated test poses from rig/poses.json to render in Godot ('rest' needs no pose file)")
    p.add_argument("--poses-file", help="default rig/poses.json")
    p.add_argument("--views", help="comma-separated views (default: the pose's first view, or front)")
    p.add_argument("--post-import", help="a Godot post-import script (EditorScenePostImport) to import the file with, "
                                         "e.g. the skill's templates/godot/post_import.gd")
    p.add_argument("--focus", help="comma-separated mesh names to frame, overriding the pose file")
    p.add_argument("--res", type=int, default=768, help="pixels per image")
    return p


def main(args):
    proj = paths.Project()
    src = proj.typed(args.file) if args.file else proj.path("output", "model.glb")
    if not os.path.isfile(src):
        raise cli.ToolError("no exported file at %s: run export.py --format glb first" % cli.host(src))
    godot = find_godot()
    folder = proj.path("output", "godot_check")
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(os.path.join(folder, "shots"))
    shutil.copyfile(src, os.path.join(folder, "model.glb"))
    for name, text in (("project.godot", PROJECT), ("check.gd", CHECK), ("shot.gd", SHOT)):
        with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
            f.write(text)

    if args.post_import:
        script = proj.typed(args.post_import)
        if not os.path.isfile(script):
            raise cli.ToolError("no post-import script at %s" % args.post_import)
        shutil.copyfile(script, os.path.join(folder, "post_import.gd"))
        with open(os.path.join(folder, "model.glb.import"), "w", encoding="utf-8") as f:
            f.write(IMPORT)

    log = run_godot(godot, folder, ["--headless", "--path", ".", "--import"])
    log += run_godot(godot, folder, ["--headless", "--path", ".", "--script", "check.gd"])
    line = next((ln for ln in log.splitlines() if ln.startswith("BMK_JSON ")), None)
    if line is None:
        raise cli.ToolError("Godot gave no report. Its output ended: %s" % " | ".join(log.strip().splitlines()[-6:]))
    seen = json.loads(line[len("BMK_JSON "):])
    if seen.get("error"):
        raise cli.ToolError(seen["error"])
    problems = []
    meshes = seen["meshes"]
    unskinned = [m["name"] for m in meshes if not m["skinned"]]
    if seen["skeletons"] and unskinned:
        problems.append("meshes Godot imported without a skin: %s" % ", ".join(unskinned))
    if seen["skeletons"] > 1:
        problems.append("Godot built %d skeletons: bind every mesh to one armature" % seen["skeletons"])
    lost = ["%s/%s" % (m["name"], s) for m in meshes for s in m.get("paint_not_shown") or []]
    if lost:
        problems.append("Godot draws %d painted surface(s) in the flat material colour, because the importer left "
                        "'vertex colour as albedo' off: %s. Import with a post-import script that turns it on "
                        "(templates/godot/post_import.gd in the skill; check it here with --post-import)"
                        % (len(lost), ", ".join(lost)))
    missing = seen.get("humanoid_required_missing") or []
    engine_errors = [ln.strip() for ln in log.splitlines() if ln.strip().startswith(("ERROR", "SCRIPT ERROR"))
                     and "at exit" not in ln]
    result = {"file": cli.host(src), "godot": seen["godot"], "project": cli.host(folder),
              "skeleton": {"bones": len(seen["bones"]), "roots": [b[0] for b in seen["bones"] if not b[1]]},
              "meshes": len(meshes), "skinned_meshes": len(meshes) - len(unskinned),
              "surfaces": sum(m["surfaces"] for m in meshes),
              "surfaces_using_vertex_colour": sum(m["surfaces_using_vertex_colour"] for m in meshes)}
    if args.post_import:
        result["post_import"] = cli.host(proj.typed(args.post_import))
    naming = (proj.skeleton()[1] or {}).get("naming")
    if seen["skeletons"] and naming in (None, "godot-humanoid"):    # other namings are not meant to match it
        result["humanoid_required_missing"] = missing
    if args.pose:
        poses, default_views = ({}, ["front"])
        wanted = cli.csv(args.pose)
        if wanted != ["rest"]:
            poses, default_views = rig.load_poses(proj, args.poses_file)
        names = set(b[0] for b in seen["bones"])
        mesh_names = set(m["name"] for m in meshes)
        images, notes = [], []
        for name in wanted:
            if name != "rest" and name not in poses:
                raise cli.ToolError("no pose %r in the pose file. Poses: %s" % (name, ", ".join(poses)))
            pose = poses.get(name) or {"bones": {}, "focus": None, "views": None, "hide": None}
            views = cli.csv(args.views) or (pose["views"] or default_views)[:1]
            for v in views:
                if v not in VIEWS:
                    raise cli.UsageError("unknown view %r. Views: %s" % (v, " ".join(VIEWS)))
            focus = cli.csv(args.focus) or cli.csv(pose["focus"])
            if focus and not mesh_names & set(focus):
                notes.append("%s: framed on the whole model, because Godot can only frame meshes and none of %s is one "
                             "(use --focus <mesh>)" % (name, ", ".join(focus)))
            job = {"bones": rig.expand(pose["bones"], names), "focus": focus, "hide": list(pose["hide"] or []),
                   "views": [[v, VIEWS[v][0], VIEWS[v][1]] for v in views]}
            with open(os.path.join(folder, "job.json"), "w", encoding="utf-8") as f:
                json.dump(job, f)
            log = run_godot(godot, folder, ["--path", ".", "--resolution", "%dx%d" % (args.res, args.res), "--script", "shot.gd"])
            engine_errors += [ln.strip() for ln in log.splitlines() if ln.strip().startswith(("ERROR", "SCRIPT ERROR"))
                              and "at exit" not in ln and ln.strip() not in engine_errors]
            for v in views:
                shot = os.path.join(folder, "shots", v + ".png")
                if not os.path.isfile(shot):
                    raise cli.ToolError("Godot rendered no image for %s %s. Its output ended: %s"
                                        % (name, v, " | ".join(log.strip().splitlines()[-6:])))
                target = os.path.join(proj.latest, "godot_%s_%s.png" % (name, v))
                os.makedirs(proj.latest, exist_ok=True)
                shutil.move(shot, target)
                images.append(cli.host(target))
        result["images"] = images
        if notes:
            result["warnings"] = notes
    if engine_errors:
        result["godot_errors"] = engine_errors[:8]
    result["problems"] = problems
    result["verdict"] = "clean" if not problems else "%d problem(s)" % len(problems)
    return result


cli.run("godot_check", build_parser, main)
