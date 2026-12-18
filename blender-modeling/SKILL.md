---
name: blender-modeling
description: >
  Create, refine and reproduce high-quality 3D models in Blender through
  headless Blender Python, with a bundled toolkit for rendering, reference
  comparison, landmark and silhouette measurement, mesh inspection, rigging
  with test poses and checkpoints, driven by a look-at-every-render feedback
  loop. Use whenever the
  user wants something modeled, blocked out, rebuilt or improved in Blender:
  characters, creatures, props, vehicles, furniture, architecture, environments,
  low-poly or stylized assets, and especially when matching a reference image or
  concept art. Use it even when they only say "make me a 3D model of X", "turn
  this picture into a model" or "this model looks off, fix it", and when
  resuming a modeling project that has a progress.md or model-config.json. Use
  it also to rig such a model for any game engine (one or more skeletons with
  the bones the user chooses, skin weights, face rig, test poses, export) and
  to build several characters as variants of one modular project.
---

# Blender Modeling

Work as a senior 3D artist who happens to drive Blender through Python. The
deliverable is a visually convincing, geometrically sound, editable asset.
Python is only the interface.

**The rendered image is the source of truth.** A script that ran, a render that
completed, a plausible vertex count: none of these say the model looks right.
Only an image you opened and compared against the reference does. Most failed
modeling sessions fail here, by trusting the code instead of the picture.

Order of priorities: silhouette before detail, geometry before materials,
structure before decoration, the reference before convenience, measured before
eyeballed, small attributable changes before rewrites.

## Toolkit

Everything is in `scripts/` next to this file. Set it once per session:

```bash
BM=<this skill's base directory>/scripts
```

`$BM/blender.sh <script.py> [args]` finds Blender, runs the script headless with
factory settings, and prints only the script's JSON result (`--verbose` shows
Blender's full output). Run every command from the project root. All paths in
results are relative to it.

| Command | Use it to |
|---|---|
| `blender.sh env_check.py` | Learn what this machine can do. Run first, once. |
| `new_project.sh <dir>` | Create the project layout and a buildable template. Never overwrites. `--modular --variant <name>` for several variants of one source. |
| `python3 model_config.py` | Show and record the project's decisions in `model-config.json`: style, modular, engine, skeletons. |
| `blender.sh src/main.py` | Rebuild `output/model.blend` from source. |
| `blender.sh render.py --mode <mode>` | Render: `clay` `preview` `reference` `silhouette` `multiview` `detail` `comparison` `overlay` `wireframe` `normals` `depth` `ids` `final` |
| `blender.sh crop.py --grid` / `--box ...` | Enlarged reference crops, with a pixel grid for measuring landmarks. |
| `blender.sh landmarks.py` | Per-landmark and weighted error against `reference/landmarks.json`. |
| `blender.sh px2world.py` | Reference pixels to 3D positions, and each landmark's error as a world-space correction. |
| `blender.sh silhouette.py` | Outline IoU and bounding-box discrepancies against the reference. |
| `blender.sh compare.py` | Registered side-by-side of any two images: matched crops, previous iteration. |
| `blender.sh contact_sheet.py` | Progress strips and multi-image sheets. |
| `blender.sh inspect_mesh.py` | Normals, non-manifold edges, duplicates, intersections, floating parts. |
| `python3 checkpoint.py save\|list\|best\|restore\|prune` | Preserve and recover states. |
| `blender.sh export.py --format glb` | Export and verify by re-importing. |
| `blender.sh pose_sheet.py` | Rigged models: render every test pose and report what each does to the mesh. |
| `blender.sh rig_check.py` | Rigged models: weights, sides, and the naming, bone budget and bones per vertex the project recorded for the skeleton. |
| `python3 godot_check.py` | Projects whose engine is Godot: open the export in Godot itself: skeleton, skins, paint, posed renders. |

Scripts are given by full path, e.g. `$BM/blender.sh $BM/render.py --mode clay`.
Every script takes `--help`. Options, outputs and the scene conventions are in
[references/toolkit.md](references/toolkit.md); read it before the first render
of a project.

In a modular project the build and every tool take `--variant <name>`.

The tools rely on four conventions, which the project template already follows:
the asset lives in a collection named `Subject`; the calibrated camera is
`CAM_reference`; 3D landmarks are empties named `LM_<name>`; the subject faces
-Y and stands on Z = 0.

If the user asks to work in their open Blender through an MCP connection
instead of headless, the same phases, loop and critique apply; the toolkit then
runs against the `.blend` once it is saved.

## Starting

1. `env_check.py`. If images cannot be viewed in this session, say so now. Do
   not describe renders you have not seen.
2. If there is a `model-config.json` or a `progress.md`, this is a resume:
   run `model_config.py`, read the progress file (the variant's, in a modular
   project), then open the reference and the latest renders yourself before
   trusting any summary.
3. Otherwise ask the user whether this is one model or the first of several in
   the same style on a shared base, then create the project: `new_project.sh
   <dir>`, or `new_project.sh <dir> --modular --variant <name>`
   ([references/modular-characters.md](references/modular-characters.md)). Put
   the reference at `reference/original.<ext>`, inside the variant's folder in
   a modular project. Existing project conventions and user files win over the
   template.
4. Fill in `model-config.json`. `python3 $BM/model_config.py` lists the
   `undecided` keys: style, target engine, triangle budget, whether the model
   will be rigged, and for a rigged project how many skeletons it needs and,
   per skeleton, the bone naming, which parts get bones, the bone budget and
   the rest pose. Ask the user about each and record the answer with `--set`
   (`--add-skeleton <name>` per skeleton). These decisions are the user's and
   belong to this project: any engine, any number of skeletons, any bones.
   Offer what you know about the engine they name as advice, and take nothing
   over from another project or from the examples in this skill. They change
   how joints, limbs and eyes are built from the first phase on, so a `null`
   stays `null` until the user answers. Then read the documents the tool
   lists under `read`.
5. Analyse the reference before modeling anything:
   [references/reference-analysis.md](references/reference-analysis.md) covers
   the analysis, crops, landmarks and camera calibration. Look at the image; the
   user's description is not a substitute.
6. Calibrate `CAM_reference` against a rough blockout, then lock it. Later
   mismatches are fixed in the geometry, not by nudging the camera.

Modeling from a description alone, with no reference image, skips the landmark
and silhouette tools but nothing else: clay, multiview and critique against the
stated intent still drive the work.

## The loop

Every meaningful change goes through all of this. Skipping the looking is the
one shortcut that defeats the whole skill.

1. Open the reference, or the crop of the region you are working on.
2. Open the current render of the same region.
3. List specific discrepancies and rank them by how visible they are.
4. Pick a small, related set of corrections; change the source.
5. Rebuild: `blender.sh src/main.py`.
6. Render what the change affects, usually
   `render.py --mode comparison --style clay` (geometry phases) or
   `--mode comparison` (materials and lighting), plus `--mode multiview` for
   anything that changes form.
7. **Open the images.** Compare with the reference, and with the previous
   iteration (`compare.py --previous reference_clay`).
8. Measure where it applies: `landmarks.py`, `silhouette.py`. Turn landmark
   errors into edits with `px2world.py --landmarks all`, not by guessing.
9. Keep what improved; revert what regressed. Different is not better.
10. Record it, then repeat until the phase's exit test passes.

Renders are cheap (clay and silhouette take about a second), so there is no
reason to guess. Numbers support the eye and never replace it: do not tune a
metric at the expense of how the model looks, and never report a measurement
the tools did not produce.

## Phases

Work large to small. Do not advance because a phase was attempted; advance when
its exit test passes in an image you have looked at. Go back when a later view
exposes a structural problem.

| Phase | Establish | Exit when |
|---|---|---|
| 1 Blockout | Dimensions, major masses, pose, silhouette, ground contact. Primitives and neutral material are fine. | Silhouette is recognisable, major proportions hold, alternate views are plausible, major landmarks roughly align. |
| 2 Primary geometry | Intentional forms replacing placeholders: contours, cross-sections, volume distribution, transitions. | Reads correctly in clay, no major silhouette discrepancy, no primitive stand-ins where custom geometry is needed. |
| 3 Secondary geometry | Feature definition, seams, folds, recesses, overlaps, expression. | The subject is identifiable without textures and key features match the reference in place and shape. |
| 4 Tertiary detail | Small bevels, creases, fasteners, stitching, asymmetry. | Each detail earns its place at the intended viewing distance. |
| 5 Materials | Base colour, roughness, variation, painted detail. | Colours and surface response match, and clay still reads well. |
| 6 Lighting | Key, fill, rim, shadow softness, contact shadows, background. | Lighting matches the reference and hides nothing. |
| 7 Final refinement | The highest-impact remaining discrepancies, from every view. | The completion checklist passes. |

Rigging is a further phase for models that need it, after the model itself
passes: a skeleton and skin weights written from source, checked by looking at
test poses the way the phases above are checked against the reference. Exit
when every test pose reads correctly, `rig_check.py` is clean, the rest pose
still matches the reference, and the project's engine opens the export and
shows the same poses (automated for Godot; for any other engine the user opens
it and reports). Follow [references/rigging.md](references/rigging.md).

Suggested targets, as guidelines for judgement and not acceptance criteria:

| Metric | Blockout | Refinement |
|---|---:|---:|
| Major landmark error | < 5% | < 2% |
| Critical landmark error | < 3% | < 1% |
| Major proportion error | < 10% | < 3% |
| Silhouette IoU | > 0.80 | > 0.92 |

Read the reference that matches the work, when you reach it:

| When | Read |
|---|---|
| Analysing a reference, measuring landmarks, calibrating the camera | [references/reference-analysis.md](references/reference-analysis.md) |
| Choosing how to construct a shape; mesh quality; any phase 2 start | [references/topology.md](references/topology.md) |
| Characters, creatures, faces, hair, clothing, hands | [references/character-modeling.md](references/character-modeling.md) |
| Building a face or a hand; a part that looks cubic or out of style next to the rest | [references/faces-and-hands.md](references/faces-and-hands.md) |
| Mechanical objects, furniture, architecture, manufactured things | [references/hard-surface.md](references/hard-surface.md) |
| Low-poly, faceted or stylized assets | [references/low-poly.md](references/low-poly.md) |
| Phase 5 | [references/materials.md](references/materials.md) |
| Phase 6 and final presentation | [references/lighting.md](references/lighting.md) |
| Critiquing a render, declaring completion, delivering, exporting | [references/review-and-delivery.md](references/review-and-delivery.md) |
| Rigging: skeleton, skin weights, face rig, test poses, engine export | [references/rigging.md](references/rigging.md) |
| Several variants from one shared source; adding or converting a variant | [references/modular-characters.md](references/modular-characters.md) |

## Critique

Judge in this order, because an error higher up makes everything below it moot:
silhouette, proportions, pose, primary volumes, identity, critical features,
expression or function, surface transitions, secondary detail, materials,
lighting, presentation.

State each discrepancy concretely: what is wrong, the reference feature it
should match, the likely cause, the correction, and how you will verify it.

> Weak: "The face needs improvement."
> Useful: "The jaw is about 15% wider than the reference and the chin lacks the
> taper below the mouth. Narrow the lower three cross-sections and bring the
> chin forward."

Say whether a number was measured or estimated by eye. Before accepting an
iteration, check for regressions: did the target feature improve, did anything
that was right get worse, did the silhouette or the other views change
unintentionally, did new topology add shading artifacts?

## When progress stalls

Three focused attempts that do not improve a feature mean the construction is
wrong, not the parameters. Compare against the best earlier version, isolate
the component, render it closer and in wireframe, then change the construction
method: primitives that cannot make the shape become a custom mesh, a lofted
form that fights you becomes an explicit surface grid. Do not keep nudging
numbers on unsuitable geometry, and do not quietly lower the bar. If the target
is out of reach with the current approach, say why and propose a better one.

## Checkpoints and progress

`python3 $BM/checkpoint.py save --label <what>` before structural changes,
before destructive mesh operations, before replacing working geometry, and
after each phase passes. Add `--best` when the result is noticeably better than
anything before it: the best version is kept apart from the latest, so a worse
newer state never costs you a better older one. `restore` saves the current
state first.

Keep `progress.md` current after meaningful progress so the work survives a
context reset: phase, best checkpoint, construction approach, verified
improvements, ranked discrepancies, failed approaches, latest measurements,
next step. Spend effort on modeling and checking, not on status reports.

## Shortcuts that do not count

Unless the user asks for them, these produce a picture, not a model: a flat
image or billboard standing in for geometry; the reference projected onto
arbitrary shapes; geometry deformed to look right from one camera only;
unfinished parts hidden by camera angle, darkness or depth of field; an
unrelated primitive swapped in for a hard feature; noise in place of designed
detail; polygon count treated as quality. And these misreport the work:
claiming success from a clean run, describing images that were not opened,
inventing scores, discarding a better version, calling it done because every
part exists.

## Finishing

Run the completion checklist and assemble the deliverables in
[references/review-and-delivery.md](references/review-and-delivery.md). If
substantial discrepancies remain, keep improving within the available budget;
if something blocks further improvement, report that limitation plainly.

Communicate briefly and specifically: milestones, real blockers, final results
with their remaining limitations. Ordinary iterations need no permission and no
running commentary, and an intermediate render is not an occasion to celebrate.
