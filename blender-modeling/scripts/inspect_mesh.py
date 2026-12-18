"""Report mesh statistics and likely defects for the subject. Changes nothing.

Per object (evaluated, modifiers applied): counts, face types, boundary and
non-manifold edges, loose geometry, degenerate faces, duplicate vertices,
faces whose normal disagrees with a consistent outward orientation, islands,
stretched faces, self-intersections, shading and transform problems.
Across objects: intersecting pairs, coplanar overlaps (z-fighting risk) and
parts whose bounding box touches nothing else.

"warn" items are almost always defects. "info" items are facts that may be
intended: open boundaries on cloth, parts that pass through each other,
several islands in one object. Judge them against the design; do not weld,
remesh or decimate just to make a count go to zero.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bmk import cli, paths  # noqa: E402

BVH_FACE_LIMIT = 60000


def build_parser():
    p = cli.parser("inspect_mesh", __doc__)
    p.add_argument("--blend", help="default output/model.blend")
    p.add_argument("--objects", help="comma-separated objects or collections (default: the Subject)")
    p.add_argument("--no-intersections", action="store_true", help="skip the BVH intersection tests")
    p.add_argument("--stretch", type=float, default=40.0, help="longest/shortest edge ratio that counts as stretched")
    return p


def _inverted_shells(bm):
    """(inside-out shells, shells) by signed volume. Only meaningful for a watertight mesh."""
    seen, inverted, shells = set(), 0, 0
    for start in bm.faces:
        if start.index in seen:
            continue
        stack, group = [start], []
        seen.add(start.index)
        while stack:
            f = stack.pop()
            group.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g.index not in seen:
                        seen.add(g.index)
                        stack.append(g)
        origin = group[0].verts[0].co
        vol = 0.0
        for f in group:
            vs = [v.co - origin for v in f.verts]
            for i in range(1, len(vs) - 1):
                vol += vs[0].dot(vs[i].cross(vs[i + 1]))
        shells += 1
        if vol < 0:
            inverted += 1
    return inverted, shells


def _islands(bm):
    seen = set()
    count = 0
    for v in bm.verts:
        if v.index in seen:
            continue
        count += 1
        stack = [v]
        seen.add(v.index)
        while stack:
            cur = stack.pop()
            for e in cur.link_edges:
                o = e.other_vert(cur)
                if o.index not in seen:
                    seen.add(o.index)
                    stack.append(o)
    return count


def main(args):
    import bmesh
    import bpy
    from mathutils.bvhtree import BVHTree
    from bmk import scene as sc

    proj = paths.Project()
    blend = proj.blend(args.blend)
    scene = sc.open_blend(blend)
    subject = sc.subject_objects(scene, cli.csv(args.objects) or None)
    lo, hi = sc.bounds(subject)
    diag = max((hi - lo).length, 1e-9)
    dg = sc.depsgraph()

    issues, table, world = [], [], []

    def issue(level, obj, text):
        issues.append({"level": level, "object": obj, "issue": text})

    for o in subject:
        row = {"object": o.name, "type": o.type}
        s = o.matrix_world.to_scale()
        if min(s) < 0 or o.matrix_world.determinant() < 0:
            issue("warn", o.name, "negative scale flips normals; apply the scale")
        elif max(s) / max(min(s), 1e-12) > 1.001:
            issue("info", o.name, "non-uniform object scale %s; bevels and modifiers will be skewed unless it is applied"
                  % [round(v, 3) for v in s])
        row["modifiers"] = [m.type for m in o.modifiers] if hasattr(o, "modifiers") else []
        row["materials"] = [sl.material.name if sl.material else None for sl in o.material_slots]

        oe = o.evaluated_get(dg)
        try:
            me = oe.to_mesh()
        except RuntimeError:
            me = None
        if me is None:
            row["note"] = "no mesh data"
            table.append(row)
            continue
        bm = bmesh.new()
        bm.from_mesh(me)
        oe.to_mesh_clear()
        bm.transform(o.matrix_world)
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        bm.normal_update()

        nf = len(bm.faces)
        tris = sum(1 for f in bm.faces if len(f.verts) == 3)
        quads = sum(1 for f in bm.faces if len(f.verts) == 4)
        row.update({"verts": len(bm.verts), "edges": len(bm.edges), "faces": nf,
                    "tris": tris, "quads": quads, "ngons": nf - tris - quads,
                    "triangles_total": sum(len(f.verts) - 2 for f in bm.faces)})
        size = oe.dimensions
        row["dimensions"] = [round(v, 4) for v in size]
        if nf == 0:
            issue("warn", o.name, "object has no faces")
            table.append(row)
            bm.free()
            continue

        boundary = sum(1 for e in bm.edges if e.is_boundary)
        wire = sum(1 for e in bm.edges if e.is_wire)
        nonman = sum(1 for e in bm.edges if not e.is_manifold and not e.is_boundary and not e.is_wire)
        loose = sum(1 for v in bm.verts if not v.link_edges)
        eps_area = (diag * 1e-5) ** 2
        degenerate = sum(1 for f in bm.faces if f.calc_area() < eps_area)
        zero_edges = sum(1 for e in bm.edges if e.calc_length() < diag * 1e-6)
        doubles = len(bmesh.ops.find_doubles(bm, verts=bm.verts, dist=diag * 1e-6)["targetmap"])
        islands = _islands(bm)
        smooth = sum(1 for f in bm.faces if f.smooth)
        stretched = 0
        lengths = []
        for f in bm.faces:
            ls = [e.calc_length() for e in f.edges]
            lengths.extend(ls)
            if min(ls) > 0 and max(ls) / min(ls) > args.stretch:
                stretched += 1
        lengths.sort()

        # Faces that a consistent outward orientation would flip.
        before = [f.normal.copy() for f in bm.faces]
        probe = bm.copy()
        probe.faces.ensure_lookup_table()
        bmesh.ops.recalc_face_normals(probe, faces=probe.faces)
        probe.normal_update()
        flipped = sum(1 for i, f in enumerate(probe.faces) if f.normal.dot(before[i]) < 0)
        probe.free()

        row.update({"islands": islands, "boundary_edges": boundary, "non_manifold_edges": nonman,
                    "shading": "smooth" if smooth == nf else "flat" if smooth == 0 else "mixed (%d smooth)" % smooth,
                    "edge_min_median_max": [lengths[0], lengths[len(lengths) // 2], lengths[-1]]})

        if nonman:
            issue("warn", o.name, "%d non-manifold edge(s) shared by more than two faces" % nonman)
        if wire or loose:
            issue("warn", o.name, "%d wire edge(s), %d loose vert(s)" % (wire, loose))
        if degenerate or zero_edges:
            issue("warn", o.name, "%d zero-area face(s), %d zero-length edge(s)" % (degenerate, zero_edges))
        if doubles:
            issue("warn", o.name, "%d duplicate vert(s) at the same position (unwelded seam?)" % doubles)
        watertight = not (boundary or nonman or wire)
        if watertight:
            # A closed shell has a definite inside: signed volume decides, and it is
            # right where recalculation guesses wrong (thin twisted ribbons, helices).
            inverted, shells = _inverted_shells(bm)
            row["inverted_shells"] = inverted
            if inverted:
                issue("warn", o.name, "%d of %d closed shell(s) are inside out; flip their normals" % (inverted, shells))
        elif flipped:
            if flipped == nf:
                issue("warn", o.name, "every face normal points inward; flip the normals")
            else:
                issue("warn" if not boundary else "info", o.name,
                      "%d of %d face normals disagree with a consistent outward orientation%s"
                      % (flipped, nf, " (open mesh: confirm with --mode normals)" if boundary else ""))
        if boundary:
            issue("info", o.name, "%d boundary edge(s): the mesh is open" % boundary)
        if islands > 1:
            issue("info", o.name, "%d disconnected islands in one object" % islands)
        if nf - tris - quads:
            issue("info", o.name, "%d n-gon(s); they shade unpredictably on curved surfaces" % (nf - tris - quads))
        if stretched:
            issue("info", o.name, "%d face(s) stretched beyond %g:1" % (stretched, args.stretch))

        tree = None
        if not args.no_intersections and nf <= BVH_FACE_LIMIT:
            tree = BVHTree.FromBMesh(bm, epsilon=0.0)
            selfhits = 0
            for a, b in tree.overlap(tree):
                if a >= b:
                    continue
                va = {v.index for v in bm.faces[a].verts}
                if va.isdisjoint(v.index for v in bm.faces[b].verts):
                    selfhits += 1
            if selfhits:
                issue("info", o.name, "%d self-intersecting face pair(s)" % selfhits)
                row["self_intersections"] = selfhits
        elif not args.no_intersections:
            row["note"] = "intersection tests skipped (over %d faces)" % BVH_FACE_LIMIT
        world.append((o, bm, tree, [oe.matrix_world @ __import__("mathutils").Vector(c) for c in oe.bound_box]))
        table.append(row)

    # --- across objects -------------------------------------------------------
    def box(pts):
        return ([min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)])

    boxes = {o.name: box(pts) for o, _, _, pts in world}
    margin = diag * 0.005
    if len(world) > 1:
        for name, (alo, ahi) in boxes.items():
            touching = False
            for other, (blo, bhi) in boxes.items():
                if other == name:
                    continue
                if all(alo[i] - margin <= bhi[i] and blo[i] - margin <= ahi[i] for i in range(3)):
                    touching = True
                    break
            if not touching:
                issue("info", name, "bounding box touches no other part: possibly floating")

    pairs = []
    if not args.no_intersections:
        for i in range(len(world)):
            for j in range(i + 1, len(world)):
                oa, bma, ta, _ = world[i]
                ob, bmb, tb, _ = world[j]
                if ta is None or tb is None:
                    continue
                (alo, ahi), (blo, bhi) = boxes[oa.name], boxes[ob.name]
                if not all(alo[k] <= bhi[k] and blo[k] <= ahi[k] for k in range(3)):
                    continue
                hits = ta.overlap(tb)
                if not hits:
                    continue
                coplanar = 0
                for fa, fb in hits:
                    A, B = bma.faces[fa], bmb.faces[fb]
                    if abs(A.normal.dot(B.normal)) > 0.999 and \
                            abs((A.calc_center_median() - B.calc_center_median()).dot(A.normal)) < diag * 1e-4:
                        coplanar += 1
                pairs.append({"a": oa.name, "b": ob.name, "face_pairs": len(hits), "coplanar": coplanar})
                if coplanar:
                    issue("warn", oa.name, "%d coplanar overlapping face pair(s) with %s: z-fighting"
                          % (coplanar, ob.name))
    for _, bm, _, _ in world:
        bm.free()

    totals = {k: sum(r.get(k, 0) for r in table) for k in ("verts", "faces", "triangles_total")}
    order = {"warn": 0, "info": 1}
    issues.sort(key=lambda x: order[x["level"]])
    result = {
        "blend": cli.host(blend),
        "subject": {"objects": len(subject), "dimensions": list(hi - lo), "min": list(lo), "max": list(hi)},
        "totals": totals,
        "warn": sum(1 for x in issues if x["level"] == "warn"),
        "info": sum(1 for x in issues if x["level"] == "info"),
        "issues": issues,
        "objects": table,
    }
    if pairs:
        result["intersecting_pairs"] = pairs
    from bmk import modelconfig
    budget = modelconfig.budget(proj.config)
    if budget:
        result["triangle_budget"] = {"budget": budget, "used": totals["triangles_total"],
                                     "over": totals["triangles_total"] > budget}
        if totals["triangles_total"] > budget:
            issues.insert(0, {"level": "warn", "object": "(all)",
                              "issue": "%d triangles, over the budget of %d in model-config.json"
                                       % (totals["triangles_total"], budget)})
            result["warn"] += 1
    return result


cli.run("inspect_mesh", build_parser, main)
