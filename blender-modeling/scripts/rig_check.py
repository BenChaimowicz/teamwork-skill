"""Check a rigged model's skeleton and skin weights. Never modifies the .blend.

  rig_check.py                              structure, weights, and what model-config.json records for the skeleton
  rig_check.py --profile godot-humanoid     compare bone names with a built-in naming convention
  rig_check.py --profile rig/names.json     ... or with a profile file of the project

The skeleton's entry in model-config.json supplies the naming convention, the
bone budget and the bones allowed per vertex; the options override it.

Problems are things an engine will show as broken: a vertex no bone moves,
weights that do not add up to 1, more bones on a vertex than the engine
takes, a mesh not bound to the armature, Left and Right swapped. Warnings are
worth a look. Numbers cannot say whether a joint bends well: for that render
the test poses with pose_sheet.py and look.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bmk import cli, paths  # noqa: E402


def build_parser():
    p = cli.parser("rig_check", __doc__)
    p.add_argument("--blend", help="default output/model.blend")
    p.add_argument("--profile", help="naming convention to compare with: a built-in profile (godot-humanoid), a "
                                     "profile file (.json), or 'free' for none (default: the skeleton's naming "
                                     "in model-config.json)")
    p.add_argument("--max-influences", type=int, help="bones allowed per vertex (default: the skeleton's "
                                                      "max_influences in model-config.json, else 4)")
    p.add_argument("--max-bones", type=int, help="bone budget (default: the skeleton's max_bones in model-config.json)")
    p.add_argument("--left", default="Left", help="prefix of left-side bone names")
    p.add_argument("--right", default="Right", help="prefix of right-side bone names")
    return p


def main(args):
    from bmk import rig
    from bmk import scene as sc

    from bmk import modelconfig

    proj = paths.Project()
    sk_name, sk = proj.skeleton()
    sk = sk or {}
    if args.max_influences is None:
        args.max_influences = sk.get("max_influences") or 4
    if args.max_bones is None and isinstance(sk.get("max_bones"), int):
        args.max_bones = sk["max_bones"]
    blend = proj.blend(args.blend)
    scene = sc.open_blend(blend)
    subject = [o for o in sc.subject_objects(scene) if o.type == "MESH"]
    arm = rig.armature(scene, subject)
    bones = {b.name: b for b in arm.data.bones}
    problems, warnings = [], []

    # --- the armature -------------------------------------------------------
    mw = arm.matrix_world
    if any(abs(s - 1.0) > 1e-4 for s in mw.to_scale()) or mw.to_quaternion().angle > 1e-4:
        warnings.append("the armature object is scaled or rotated: apply its transform, or exported bones come out skewed")
    roots = [b.name for b in arm.data.bones if b.parent is None]
    if len(roots) > 1:
        warnings.append("%d root bones (%s): most engines want one" % (len(roots), ", ".join(roots[:6])))
    head = lambda b: mw @ b.head_local
    side_x, swapped, unpaired, lopsided = [], [], [], []
    for name, b in bones.items():
        for mine, other, sign in ((args.left, args.right, 1.0), (args.right, args.left, -1.0)):
            if not name.startswith(mine):
                continue
            x = head(b).x
            if abs(x) > 1e-4:
                side_x.append(sign * x)
                if sign * x < 0:
                    swapped.append(name)
            twin = bones.get(other + name[len(mine):])
            if twin is None:
                unpaired.append(name)
            elif mine == args.left:
                a, c = head(b), head(twin)
                if abs(a.x + c.x) > 1e-3 or abs(a.y - c.y) > 1e-3 or abs(a.z - c.z) > 1e-3:
                    lopsided.append(name)
    if side_x and len(swapped) > len(side_x) / 2:
        problems.append("%s bones are on -X and %s bones on +X. Left is the character's own left: +X for a "
                        "character that faces -Y" % (args.left, args.right))
    elif swapped:
        warnings.append("bones on the wrong side of the centre line for their name: %s" % ", ".join(sorted(swapped)[:8]))
    if unpaired:
        warnings.append("side bones without a twin: %s" % ", ".join(sorted(unpaired)[:8]))
    if lopsided:
        warnings.append("left and right twins are not mirror images: %s" % ", ".join(sorted(lopsided)[:8]))

    clash = sorted(o.name for o in scene.objects if o.name in bones and o is not arm)
    if clash:
        problems.append("objects named like bones: %s. An engine keeps one of each name and renames the other "
                        "(Godot turns the bone into %s_2), which breaks the mapping of bones by name: rename the object"
                        % (", ".join(clash[:6]), clash[0]))

    # --- the skin ----------------------------------------------------------
    used = set()
    meshes = []
    for o in subject:
        entry = {"object": o.name, "vertices": len(o.data.vertices)}
        if rig.skinned(o) is not arm:
            entry["bound"] = False
            problems.append("%s is not bound to the armature: it will not move with the skeleton" % o.name)
            meshes.append(entry)
            continue
        rel = arm.matrix_world.inverted() @ o.matrix_world
        if any(abs(rel[i][j] - (1.0 if i == j else 0.0)) > 1e-4 for i in range(3) for j in range(4)):
            warnings.append("%s has its own transform under the armature: apply it before export" % o.name)
        names = {g.index: g.name for g in o.vertex_groups}
        none, off, many, stray, most = [], 0, 0, set(), 0
        for v in o.data.vertices:
            ws = [(names.get(g.group, "?"), g.weight) for g in v.groups if g.weight > 1e-5]
            deform = [(n, w) for n, w in ws if n in bones]
            stray.update(n for n, w in ws if n not in bones)
            used.update(n for n, w in deform)
            if not deform:
                none.append(v.index)
                continue
            most = max(most, len(deform))
            if len(deform) > args.max_influences:
                many += 1
            if abs(sum(w for n, w in deform) - 1.0) > 1e-3:
                off += 1
        entry.update({"bones": len(set(names.values()) & set(bones)), "max_influences": most})
        if none:
            entry["unweighted_vertices"] = len(none)
            p = o.matrix_world @ o.data.vertices[none[0]].co
            problems.append("%s: %d vertices have no bone (first at %s): they stay behind when the model moves"
                            % (o.name, len(none), [round(c, 3) for c in p]))
        if off:
            entry["weights_not_summing_to_1"] = off
            problems.append("%s: %d vertices have weights that do not add up to 1" % (o.name, off))
        if many:
            entry["vertices_over_max_influences"] = many
            problems.append("%s: %d vertices have more than %d bones" % (o.name, many, args.max_influences))
        if stray:
            warnings.append("%s has vertex groups that match no bone: %s" % (o.name, ", ".join(sorted(stray)[:6])))
        meshes.append(entry)
    idle = sorted(n for n in bones if n not in used)

    result = {"blend": cli.host(blend), "armature": arm.name, "bones": len(bones), "meshes": meshes,
              "bones_without_weights": idle}
    if sk_name:
        result["skeleton"] = sk_name
    if args.max_bones:
        result["bone_budget"] = {"budget": args.max_bones, "used": len(bones), "over": len(bones) > args.max_bones}
        if len(bones) > args.max_bones:
            problems.append("%d bones, and the budget is %d" % (len(bones), args.max_bones))

    # --- other variants of a modular project --------------------------------
    if proj.variant and not args.blend:
        import json
        mine = {n: [b.parent.name if b.parent else None, [round(c, 4) for c in head(b)]] for n, b in bones.items()}
        os.makedirs(proj.path("output"), exist_ok=True)
        with open(proj.path("output", "skeleton.json"), "w", encoding="utf-8") as f:
            json.dump(mine, f, indent=1)
        rule = sk.get("across_variants") or "same-bones"
        same, unchecked, elsewhere = [], [], {}
        for other in modelconfig.variants(proj.root):
            if other == proj.variant:
                continue
            try:
                theirs_name = modelconfig.skeleton_for(proj.config, proj.root, other)[0]
            except cli.ToolError as e:
                warnings.append(str(e))
                continue
            if theirs_name != sk_name:                      # another skeleton, or none: nothing to compare
                elsewhere[other] = theirs_name
                continue
            path = os.path.join(proj.root, "variants", other, "output", "skeleton.json")
            if not os.path.isfile(path):
                unchecked.append(other)
                continue
            with open(path, encoding="utf-8") as f:
                theirs = json.load(f)
            diffs = []
            only_here, only_there = sorted(set(mine) - set(theirs)), sorted(set(theirs) - set(mine))
            if only_here:
                diffs.append("only here: %s" % ", ".join(only_here[:8]))
            if only_there:
                diffs.append("only in %s: %s" % (other, ", ".join(only_there[:8])))
            parents = sorted(n for n in set(mine) & set(theirs) if mine[n][0] != theirs[n][0])
            if parents:
                diffs.append("different parent: %s" % ", ".join(parents[:8]))
            if rule == "identical" and not diffs:
                moved = sorted(n for n in mine if max(abs(a - b) for a, b in zip(mine[n][1], theirs[n][1])) > 1e-3)
                if moved:
                    diffs.append("joints in another place: %s" % ", ".join(moved[:8]))
            if diffs and rule != "free":
                problems.append("the skeleton differs from variant %s (%s), and model-config.json says variants on "
                                "%s are %s" % (other, "; ".join(diffs),
                                               ("skeleton %s" % sk_name) if sk_name else "one skeleton", rule))
            elif not diffs:
                same.append(other)
        result["variant"] = proj.variant
        result["skeleton_rule"] = rule
        result["same_skeleton_as"] = same
        if elsewhere:
            result["variants_on_another_skeleton"] = elsewhere
        if unchecked:
            result["not_compared"] = unchecked
            warnings.append("no skeleton on record for variant(s) %s: run rig_check.py --variant <name> on each"
                            % ", ".join(unchecked))

    # --- profile ----------------------------------------------------------
    profile = args.profile or sk.get("naming")
    if profile in modelconfig.FREE:
        profile = None
    if profile:
        args.profile = profile
        prof = rig.profile(args.profile, proj.root)
        missing_req = [b for b, parent, req in prof if req and b not in bones]
        missing_opt = [b for b, parent, req in prof if not req and b not in bones]
        wrong = []
        for b, parent, req in prof:
            if b in bones and parent:
                up, ancestors = bones[b].parent, []
                while up is not None:
                    ancestors.append(up.name)
                    up = up.parent
                nearest = next((a for a in ancestors if a in dict((x[0], 1) for x in prof)), None)
                want = parent
                while want and want not in bones:                 # an optional parent that is left out
                    want = dict((x[0], x[1]) for x in prof).get(want)
                if nearest != want:
                    wrong.append("%s hangs from %s, the profile wants %s" % (b, nearest, want))
        known = set(x[0] for x in prof)
        result["profile"] = {"name": args.profile, "matched": len([b for b in bones if b in known]),
                             "missing_required": missing_req, "missing_optional": missing_opt,
                             "extra_bones": sorted(b for b in bones if b not in known)}
        if missing_req:
            problems.append("bones the %s naming requires are missing: %s" % (args.profile, ", ".join(missing_req)))
        if wrong:
            problems.append("parents differ from the %s naming: %s" % (args.profile, "; ".join(wrong[:6])))

    result["problems"] = problems
    if warnings:
        result["warnings"] = warnings
    result["verdict"] = "clean" if not problems else "%d problem(s)" % len(problems)
    return result


cli.run("rig_check", build_parser, main)
