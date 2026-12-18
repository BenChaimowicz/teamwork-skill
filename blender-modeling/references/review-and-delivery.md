# Critique, completion and delivery

## Contents

- [Critique protocol](#critique-protocol)
- [Regression check](#regression-check)
- [Iteration scope](#iteration-scope)
- [Completion checklist](#completion-checklist)
- [Final inspection set](#final-inspection-set)
- [Deliverables](#deliverables)

## Critique protocol

After opening each meaningful render, review it critically, in this order:

1. overall silhouette
2. relative proportions
3. pose and orientation
4. primary volumes
5. subject identity
6. critical features
7. expression or functional structure
8. surface transitions
9. secondary details
10. materials
11. lighting
12. presentation

The order matters: a proportion error makes feature placement unjudgeable, and
a volume error makes material work wasted.

For each discrepancy, identify:

- the observed problem
- the corresponding reference feature
- the likely geometric or artistic cause
- the proposed correction
- how improvement will be verified

Be concrete.

> Weak: "The face needs improvement."
>
> Useful: "The jaw is approximately 15% wider than the reference. The chin
> lacks the tapered transition visible below the mouth. Reduce the lower three
> cross-section widths and move the chin slightly forward."

> Weak: "The eyes look better now."
>
> Useful: "The pupil spacing now matches the reference more closely, but the
> upper eyelids remain too open, producing a surprised rather than worried
> expression."

Do not manufacture precision. Say which figures came from `landmarks.py` or
`silhouette.py` and which are estimates by eye.

## Regression check

Before accepting an iteration:

- Did the intended feature actually improve?
- Did previously correct geometry become worse?
- Did the silhouette change unintentionally?
- Did the alternate views degrade?
- Did the new topology introduce shading artifacts?
- Is the result closer to the reference, or merely different?

`compare.py --previous <render>` and `contact_sheet.py --progress <render>`
answer most of these in one image. Keep the best known version, which is not
automatically the newest one.

## Iteration scope

Modeling is iterative optimisation. There is no fixed number of renders; use as
many meaningful iterations as time, tools and the user's instructions allow,
largest visible errors first.

Good iterations are focused:

- adjust head width and jaw taper
- correct eye placement
- refine eyebrow curvature
- improve nose projection
- adjust shoulder slope
- refine garment thickness
- correct material roughness

Avoid rebuilding the face, body, materials, lighting and camera in one step:
when the result changes, you cannot tell what caused it.

## Completion checklist

**Visual quality**

- The overall silhouette matches the intended reference.
- Major proportions are correct.
- Important features are recognisable.
- The intended artistic style is preserved.
- Expression or functional identity is correct.
- Materials support the intended appearance.
- Lighting supports the intended presentation.
- No obvious placeholder geometry remains.
- The model is convincing from multiple angles.

**Geometry quality** (`inspect_mesh.py`, `clay`, `normals`, `wireframe`)

- Normals are correct.
- No unintended floating components.
- No major unintended intersections.
- No obvious shading artifacts.
- Mesh density is appropriate.
- Object organisation is understandable.
- Important components remain editable.
- Geometry suits the requested downstream use.

**Technical quality**

- The project builds from source without errors.
- The `.blend` opens.
- Required textures are present.
- External dependencies are documented.
- Rendering is reproducible.
- Output files are present.
- The best checkpoint is preserved.

**Rig quality**, for rigged models (`pose_sheet.py`, `rig_check.py`, the engine check)

- Every test pose was opened and reads correctly from each of its views.
- `rig_check.py` is clean against what `model-config.json` records for the
  skeleton: its naming, bone budget and bones per vertex.
- The rest pose still matches the reference as it did before rigging.
- The export was opened in the project's engine, and a posed render from the
  engine agrees with the same pose in Blender. Say who checked: the Godot
  check, or the user in another engine. If nobody did, say that.
- Poses that hit a limit of the character or the rig are listed.

If substantial discrepancies remain, keep improving within the available
budget. If further improvement is blocked, report the specific limitation.
All parts existing is not completion.

## Final inspection set

Render, then open, every one of these:

```bash
$BM/blender.sh src/main.py
$BM/blender.sh $BM/render.py --mode final                                   # 1 beauty, reference camera
$BM/blender.sh $BM/render.py --mode comparison                              # 2 reference comparison
$BM/blender.sh $BM/render.py --mode clay                                    # 3 neutral clay
$BM/blender.sh $BM/render.py --mode preview --view three_quarter --res 768  # 4 three-quarter
$BM/blender.sh $BM/render.py --mode preview --view right --res 768          # 5 side profile
$BM/blender.sh $BM/render.py --mode preview --view back --res 768           # 6 back
$BM/blender.sh $BM/render.py --mode detail --focus <component>              # 7 close-ups, one per key feature
$BM/blender.sh $BM/render.py --mode multiview --style preview --name contact_sheet
$BM/blender.sh $BM/inspect_mesh.py
$BM/blender.sh $BM/landmarks.py --phase refinement
$BM/blender.sh $BM/silhouette.py
python3 $BM/checkpoint.py save --label final --best
```

## Deliverables

Unless the user specifies otherwise:

| Deliverable | Where |
|---|---|
| Editable `.blend` | `output/model.blend` |
| Reproducible source | `src/`, and `model-config.json` with no decision left `null` that the work depended on |
| Final high-quality render | `renders/latest/final.png` |
| Reference comparison | `renders/latest/comparison.png` |
| Multiview contact sheet | `renders/latest/contact_sheet.png` |
| Textures and resources | alongside the `.blend`, with relative paths |
| Build and render instructions | `README.md` |
| Rigged models: the engine file, test poses, pose sheets | `output/model.glb`, `rig/poses.json`, `renders/latest/pose_*.png`; for Godot also `post_import.gd` beside the model when it is painted |
| Remaining limitations | a brief, honest list in the final message and `progress.md` |

On request, export other formats and verify them:

```bash
$BM/blender.sh $BM/export.py --format glb,fbx
```

`export.py` re-imports each file and compares triangle count, size and material
count with the source. A model that renders correctly in Blender does not
necessarily export correctly; report any `mismatch` rather than assuming it is
harmless.

In the final message, state what was verified by looking, what was measured,
which parts were inferred because the reference did not show them, and what
still differs.
