# Toolkit reference

How the bundled scripts behave. Read once per project; return for options.

## Contents

- [Running scripts](#running-scripts)
- [Scene conventions](#scene-conventions)
- [Project layout and history](#project-layout-and-history)
- [model-config.json and model_config.py](#model-configjson-and-model_configpy)
- [Modular projects and --variant](#modular-projects-and---variant)
- [render.py](#renderpy)
- [crop.py](#croppy)
- [landmarks.py](#landmarkspy)
- [px2world.py](#px2worldpy)
- [silhouette.py](#silhouettepy)
- [compare.py](#comparepy)
- [contact_sheet.py](#contact_sheetpy)
- [inspect_mesh.py](#inspect_meshpy)
- [checkpoint.py](#checkpointpy)
- [export.py](#exportpy)
- [Rig tools: pose_sheet.py, rig_check.py, godot_check.py](#rig-tools-pose_sheetpy-rig_checkpy-godot_checkpy)
- [Pose files](#pose-files)
- [env_check.py, new_project.sh, selftest.py](#env_checkpy-new_projectsh-selftestpy)
- [Writing build scripts](#writing-build-scripts)
- [Troubleshooting](#troubleshooting)

## Running scripts

```bash
BM=<skill base directory>/scripts
cd <project root>
$BM/blender.sh $BM/render.py --mode clay
```

`blender.sh` locates Blender (`$BLENDER`, then `blender` on PATH, then the macOS
app, then the newest Windows install when under WSL) and runs:

```
blender --background --factory-startup --python-exit-code 1 --python <script> -- <args>
```

- Toolkit scripts print one JSON object. `"ok": false` comes with an `"error"`
  that says what to do, and a non-zero exit code.
- Other scripts, such as a project's `src/main.py`, print their own output with
  Blender's startup noise removed. On failure the tail of the log is shown.
- `blender.sh --verbose <script>` streams everything. `blender.sh --where`
  prints the executable in use.
- Factory startup means no user preferences and no add-ons beyond Blender's
  defaults. That is deliberate: results do not depend on this machine's setup.
- Paths may be relative to the project root or absolute. When Windows Blender is
  driven from WSL, POSIX paths are translated for it and results are translated
  back, so you never write a Windows path.
- Blender's bundled Python has numpy and OpenImageIO but not Pillow, OpenCV or
  SciPy. The toolkit needs only what is bundled. Do not assume the system
  Python has the same packages as Blender's.

Every script accepts `--help`.

## Scene conventions

| Convention | Meaning |
|---|---|
| Collection `Subject` | The asset. Everything the tools frame, measure, inspect and export. Without it, every visible geometry object counts. |
| Other collections (`Stage`) | Camera, lights, ground, backdrop. Hidden in diagnostic renders. |
| Object `CAM_reference` | The camera calibrated to the reference. Falls back to the scene camera. |
| Objects `LM_<name>` | 3D landmarks, normally empties, matched by name to `reference/landmarks.json`. |
| Orientation | The subject faces -Y and stands on +Z, so `front` is Blender's own front view. |
| Scene resolution | Same aspect ratio as the reference image. Tools render at their own size but keep this aspect. |

View names follow Blender's viewport: `front` puts the camera at -Y, `right` at
+X (showing the subject's left side), `back` at +Y, `left` at -X.

## Project layout and history

```
project/
├── reference/   original.<ext>, crops/, analysis.md, landmarks.json, mask.png (optional)
├── src/         main.py, config.py, scene_utils.py, geometry.py, materials.py,
│                lighting.py, camera.py, components/
├── output/      model.blend, exports
├── renders/
│   ├── latest/        newest render of each name
│   └── history/NNNN/  the same names, one folder per iteration
├── checkpoints/ NNN-label/, index.json
├── progress.md
└── README.md
```

An **iteration** is one distinct state of `output/model.blend` that has been
rendered. The first render after a rebuild starts a new numbered folder; further
renders of the same build join it. Nothing needs to be numbered by hand.
`--no-history` writes only to `latest/`. `--out <path>` writes one file exactly
there and touches neither.

## model-config.json and model_config.py

`model-config.json` at the project root records the decisions that shape the
project. `new_project.sh` creates it with every value `null`. A `null` is a
decision the user has not made: ask them, then record the answer. The engine,
the number of skeletons and the bones of each are among those decisions: the
toolkit accepts any engine name and any bone list.

```bash
python3 $BM/model_config.py                      # the config, what is undecided, what to read
python3 $BM/model_config.py --set style.id=low-poly-faceted --set rig.rigged=true
python3 $BM/model_config.py --add-skeleton humanoid      # one entry per skeleton, any name
python3 $BM/model_config.py --set skeletons.humanoid.naming=godot-humanoid
python3 $BM/model_config.py --remove-skeleton humanoid
python3 $BM/model_config.py --styles             # style ids, subjects, built-in namings, rules between variants
python3 $BM/model_config.py --init               # add the file to a project that has none
```

| Key | Holds |
|---|---|
| `name` | The project's name. |
| `subject` | `character creature prop vehicle furniture architecture environment other` |
| `style.id` | `low-poly-faceted` (flat shaded, the planes are the look), `low-poly-smooth`, `stylized`, `realistic`, `voxel`, `other` |
| `style.notes` | The specifics in words: palette, shading, how detail is carried. |
| `modular.enabled` | `true` when the project builds several variants from shared source. |
| `modular.notes` | Free text, such as the slots. |
| `target.engine` | The engine the model goes to, as the user names it: `godot 4`, `unity`, `unreal 5`, an in-house engine, or `none`. A value that starts with `godot` selects the Godot check; no other engine has an automated check. |
| `target.format` | The export format, e.g. `glb`. |
| `target.triangle_budget` | A whole number, or `"none"`. |
| `rig.rigged` | `true`, `false`. The keys below matter only when it is `true`. |
| `rig.animation` | Test poses only, or clips, in words. |
| `skeletons` | One entry per skeleton, by a name the user chooses. A single-model project has one; a modular project has as many as its variants need. |

Each skeleton entry (`skeletons.<name>.<key>`):

| Key | Holds |
|---|---|
| `naming` | The bone-name convention: `godot-humanoid` (built in), the path of a profile file in the project (`rig/humanoid.names.json`), or `free` for none. |
| `bones` | Which parts get bones and how finely, in words. |
| `max_bones` | The bone budget: a whole number, or `"none"`. |
| `max_influences` | Bones allowed on one vertex. |
| `face` | `bones`, `shape keys` or `none`. |
| `rest_pose` | In words: the reference pose, T-pose, A-pose. |
| `across_variants` | Modular projects: `same-bones`, `identical` or `free`, how far variants on this skeleton may differ. |
| `notes` | Free text, such as the engine's import rules. |

A profile file is `{"bones": [[name, parent or null, required], ...]}`.

Values given to `--set` are JSON (`true`, `6000`, `"none"`); bare text is a
string. A value of the wrong kind is refused: an unknown style id or subject,
a naming that is neither built in, a `.json` path nor `free`. The result
lists `undecided` keys, `engine_check` (how the export gets checked for this
engine), `read` (the reference documents of this skill that match the config)
and `problems`. `skeletons` among the undecided keys means the project is to
be rigged and has no skeleton on record: ask how many it needs and a name for
each.

Tools that use it: every tool reads `modular.enabled` to know whether it needs
`--variant`; `rig_check.py` takes the naming, the bone budget, the bones per
vertex and the rule between variants from the model's skeleton entry; the
pose tools pick that skeleton's pose file; `godot_check.py` reports missing
Godot humanoid bones only for a skeleton with that naming; `inspect_mesh.py`
warns when the triangle count is over `target.triangle_budget`; `env_check.py`
summarises the config; `checkpoint.py` saves the file.

## Modular projects and --variant

In a modular project ([modular-characters.md](modular-characters.md)) the
shared source is in `src/` and each variant has its own folder:

```
project/
├── model-config.json
├── src/  rig/  checkpoints/          shared
└── variants/<name>/
    ├── variant.py                    what this variant changes
    └── reference/  output/  renders/  progress.md
```

```bash
$BM/blender.sh src/main.py --variant hero
$BM/blender.sh $BM/render.py --variant hero --mode comparison
```

- Every tool takes `--variant <name>` (or `$BMK_VARIANT`) and works on that
  variant's `reference/`, `output/` and `renders/`. Without it, a tool in a
  modular project stops and lists the variants.
- A relative path typed as an option that starts with `reference/`, `output/`
  or `renders/` means the variant's folder of that name:
  `--glob "renders/latest/pose_*.png"`. Other relative paths are taken from the
  project root.
- `checkpoint.py` and `model_config.py` work on the whole project and need no
  variant.
- `rig_check.py --variant <name>` records the variant's skeleton in its
  `output/skeleton.json` and compares it with the records of the other
  variants on the same skeleton.
- With several skeletons in the config, a variant names its own with
  `SKELETON = "<name>"` in `variant.py` (a plain string: the tools read the
  line without running the file).

## render.py

Opens the `.blend`, changes what the mode needs in memory, renders, and never
saves the file.

| Mode | Engine | Shows |
|---|---|---|
| `preview` | EEVEE | Project materials, lights and background. Fast general look. |
| `reference` | EEVEE | `preview` through `CAM_reference`. |
| `clay` | Workbench | Geometry only: uniform grey, studio light, cavity shading. |
| `silhouette` | Workbench | White subject on black. |
| `wireframe` | Workbench | Evaluated topology as drawn edges. `--cage` hides subdivision modifiers. |
| `normals` | EEVEE | Camera-space normals. Facing the camera is light blue; sudden colour jumps mean flipped or broken normals. |
| `depth` | EEVEE | Distance from the camera, near is bright. |
| `ids` | Workbench | One colour per object: shows how the asset is split into parts. |
| `detail` | per `--style` | Close-up framed on `--focus`. |
| `multiview` | per `--style` (default `clay`) | Labelled sheet: front, right, back, left, three_quarter, three_quarter_back. Orthographic tiles are fitted to the subject's box as seen from each side, so a wide flat part (a hat brim, a table top) does not shrink the figure. |
| `comparison` | per `--style` | reference, render, 50% overlay, through `CAM_reference`. |
| `overlay` | per `--style` | overlay, checkerboard, edge comparison. |
| `final` | Cycles | Full quality, GPU when available, at the scene's own resolution. |

Diagnostic modes (`clay silhouette wireframe normals depth ids`) show the
`Subject` alone on a flat backdrop with a fixed view transform, so they look the
same in every project. `preview`, `reference` and `final` keep the project's
materials, lights, world and colour management; if the scene has no lights yet
they add a neutral key and fill and say so in `"lighting"`.

Options:

| Option | Effect |
|---|---|
| `--style <style>` | Shading for `reference`, `comparison`, `overlay`, `detail`, `multiview`. `--mode comparison --style clay` is the geometry-phase workhorse. |
| `--view <name>` | Inspection camera: `front right back left top bottom three_quarter three_quarter_left three_quarter_back three_quarter_back_left high low`, or `orbit:AZIMUTH:ELEVATION` in degrees. Square frame, all views at one scale. |
| `--focus a,b` | Frame on objects, collections or landmark names. Without `--view` it looks from the reference camera's direction. |
| `--focus-size 0.15` | Radius around a focused landmark, as a fraction of the subject's radius. |
| `--views a,b,c` | Views for `multiview`. |
| `--res N` | Long side in pixels. Defaults: 512, or 768 for reference/comparison/overlay/detail, 384 per multiview tile. |
| `--samples N` | Preview 16, final 256. |
| `--camera NAME` | Use another camera instead of `CAM_reference`. |
| `--reference PATH`, `--panels`, `--crop x0,y0,x1,y1`, `--panel-size N` | For `comparison` and `overlay`. Panels: `reference render overlay checker diff edges`. The crop is normalised and applied to both images. |
| `--cage`, `--wire-thickness F` | For `wireframe`. |
| `--pose NAME`, `--poses-file PATH` | Rigged models: render in a test pose from `rig/poses.json`. Works with every mode; the pose name is added to the file name. |
| `--name`, `--out`, `--no-history` | Output control. |

Output names: `<mode>.png`, with `_<style>`, `_<view>` and `_<focus>` appended
when given, e.g. `comparison_clay.png`, `clay_front.png`, `detail_Head.png`.
`comparison` and `overlay` also save the plain render as `reference.png` or
`reference_<style>.png`, which is what progress strips and `compare.py
--previous` use.

Typical timings on a desktop GPU: Workbench modes under a second, EEVEE one to
a few seconds (longer the first time shaders compile), `final` seconds to
minutes. Use the cheap modes for geometry work and save `final` for the end.

A matched close-up of reference and render is a crop of the reference camera's
frame (`--mode comparison --crop ...`, raise `--res` for more pixels), not a
`detail` render: `detail` uses its own camera and cannot be laid over the
reference. With `--crop` each panel grows up to 768 pixels to show what was
rendered; `--panel-size N` sets it outright. Two panels (`--panels
reference,render`) give the largest view of each.

Shape renders (`clay wireframe normals depth ids`) leave out faces whose
material is see-through (Principled alpha below 0.5), so lenses and glass do
not hide what is behind them. The result reports `transparent_faces_hidden`.

## crop.py

```bash
$BM/blender.sh $BM/crop.py --grid                              # reference/crops/grid.png
$BM/blender.sh $BM/crop.py --box 0.30,0.08,0.70,0.46 --name head
$BM/blender.sh $BM/crop.py --box 310,80,716,470 --name head --grid
```

Enlarges a region of the reference (or `--image`) to `reference/crops/`. Boxes
are normalised, or pixels when any value exceeds 1. `--grid` overlays lines
labelled in the original image's pixel coordinates; read landmark positions off
it instead of estimating them. The result reports `source_size` and
`box_pixels`.

## landmarks.py

`reference/landmarks.json`:

```json
{
  "resolution": [1024, 1024],
  "subject_bbox": [212, 60, 812, 980],
  "landmarks": {
    "subject_top": {"pixel": [512, 60], "weight": 2},
    "left_eye": {"pixel": [451, 374], "weight": 5},
    "chin": {"normalized": [0.5, 0.539], "weight": 3}
  },
  "proportions": {
    "head_to_height": {"num": ["subject_top", "chin"], "den": ["subject_top", "subject_bottom"]}
  }
}
```

These numbers are an illustration of the format. Measure the real reference.

- `resolution` is the reference image's size; pixels have their origin at the
  top-left.
- `subject_bbox` (x0, y0, x1, y1 in pixels) sets the scale that errors are
  normalised by: its longer side. Without it the image's long side is used and
  the tool warns, because that understates errors when the subject is small in
  frame.
- `weight` expresses importance. Weight 4 or more marks a landmark as critical.
- `proportions` compare the ratio of two landmark distances between reference
  and model.

Each landmark is matched to the scene object `LM_<name>`, projected through
`CAM_reference` after updating the dependency graph. Output per landmark:
reference and model pixel positions, `dx`/`dy` (model minus reference, +x
right, +y down, in reference pixels), `error_pct`, and `within` against the
limit for `--phase blockout|refinement`. Also `weighted_mean_error_pct`,
`over_limit`, `missing_3d` (measured but no `LM_` object) and `unmeasured_3d`.

The image shows the reference and a clay render side by side with `+` at the
measured position, `x` at the model's, and a line between them. Look at it:
a landmark placed on the wrong feature produces a confident, meaningless
number.

Create the 3D side in the build script, next to the geometry it describes, with
`scene_utils.add_landmark(name, location, collection, parent=obj)`, so
landmarks move when the geometry does. For a point on a surface, compute its
position from the same parameters that build the surface.

The projection uses the full camera frame and ignores any render border.

## px2world.py

Turns reference pixels into 3D positions under `CAM_reference`, and back. A
pixel fixes a ray, so each answer needs a depth rule:

```bash
$BM/blender.sh $BM/px2world.py --landmarks all                    # corrections for measured landmarks
$BM/blender.sh $BM/px2world.py nose=512,402 chin=512,455 --plane y=-0.31
$BM/blender.sh $BM/px2world.py cuff=371,610 --surface --objects Sleeves
$BM/blender.sh $BM/px2world.py knuckle=350,640 --depth-of wrist_L
$BM/blender.sh $BM/px2world.py a=336,750 b=357,772 --plane-point -0.36,-0.07,0.44 \
    --plane-normal -0.31,0.95,0 --local "-0.94,-0.31,0.15;-0.14,-0.05,-0.99"
$BM/blender.sh $BM/px2world.py --world tip=0,-0.31,1.05           # 3D point -> pixel
```

Points are `[name=]px,py` in reference pixels, origin top-left, as read off a
`crop.py --grid` sheet (`--normalized` for 0..1).

| Rule | Places the point |
|---|---|
| `--surface` (default) | Where its ray first hits the `Subject`, or only `--objects a,b`. Reports the object and the surface normal. A ray that hits nothing returns `"world": null` with a `miss` note. |
| `--plane y=-0.3` | On a world plane: axis `x`, `y` or `z`. One point can override the rule: `thumb=362,655@y=-0.08`. |
| `--depth-of NAME` | On the plane facing the camera through an object or landmark: "as deep as that". |
| `--plane-point P --plane-normal N` | On any plane. With `--local "A;B[;C]"` each point is also given as offsets from `P` along those axes: the numbers a build script takes for a part that is turned in space. |

`--landmarks all` (or names) reads the pixels from `reference/landmarks.json`
and places each on the camera-facing plane through its own `LM_<name>` object.
The result's `delta` is the world-space move that puts that landmark on its
measured pixel, sorted largest first: apply it to the config value that owns
the feature instead of converting pixel errors by hand. A move along the
camera's depth cannot be seen from one image, so `delta` never contains one.

Every point carries `units_per_100px`, the world size of 100 reference pixels
at its depth: a feature 30 px wide there is 0.3 times that wide.

## silhouette.py

Renders the subject's mask through `CAM_reference` and compares it with the
reference's. The reference mask comes from the first available of:

1. `--ref-mask FILE`
2. `reference/mask.png` (white subject on black, or an alpha channel)
3. the reference image's own alpha
4. keying a flat background colour sampled from the image border
   (`--tolerance`, `--key-color r,g,b`)

Metrics (`iou`, areas, `reference_only`, `model_only`, both bounding boxes,
width and height ratios, centre offsets) are reported only when the mask is
trusted. Keying is trusted only if the border is one flat colour, the subject
covers a plausible area, and the outline sits on a crisp colour step. A subject
close to the background colour, a cast shadow, a gradient or a busy background
all fail that test, and the result then has `"metrics": null` and says why.
Options at that point: adjust the tolerance, paint `reference/mask.png`, or
pass `--force` after confirming by eye that the keyed mask is right.

Always open the image. It shows the reference, both masks, and their overlap:
white where they agree, red where only the reference has subject, blue where
only the model does. Red on one side and blue on the other means an offset;
red all around means the model is too small.

## compare.py

```bash
$BM/blender.sh $BM/compare.py                                   # reference vs renders/latest/reference.png
$BM/blender.sh $BM/compare.py --crop 0.3,0.1,0.7,0.45 --name compare_face
$BM/blender.sh $BM/compare.py --previous reference_clay         # last iteration vs this one
$BM/blender.sh $BM/compare.py --reference a.png --render b.png --panels reference,render,checker,diff,edges
```

Brings two images onto one pixel grid without cropping or re-framing either on
its own, so offsets and scale errors stay visible. If the aspect ratios differ
it warns that the comparison is not registered; fix the scene resolution rather
than reading that image. `mean_abs_diff` mixes shape, material and lighting
error and is only useful as a trend.

Panels: `reference`, `render`, `overlay` (50% blend), `checker` (alternating
tiles, good for judging alignment at edges), `diff` (amplified absolute
difference), `edges` (reference edges red, render edges cyan, white where they
coincide).

## contact_sheet.py

```bash
$BM/blender.sh $BM/contact_sheet.py --progress reference_clay --last 4 --with-reference
$BM/blender.sh $BM/contact_sheet.py --images a.png,b.png --labels "before,after"
$BM/blender.sh $BM/contact_sheet.py --glob "renders/latest/clay_*.png" --name views
```

Labelled sheets from existing images. `--progress NAME` lines up the same
render across recent iterations, which is the quickest honest answer to "is
this actually getting closer?".

## inspect_mesh.py

Reports, for the evaluated geometry of each `Subject` object: vertex, edge and
face counts, triangles/quads/n-gons, islands, boundary and non-manifold edges,
shading mode, edge length (min, median, max), modifiers and materials. Across objects:
intersecting pairs, coplanar overlaps, and parts whose bounding box touches no
other part.

- `warn`: non-manifold edges, wire edges and loose vertices, zero-area faces,
  duplicate vertices, closed shells that are inside out (decided by signed
  volume), faces of a non-manifold mesh whose normal disagrees with a consistent
  outward orientation, negative scale, coplanar overlaps (z-fighting). Nearly
  always defects.
- `info`: open boundaries, normals of an open sheet that disagree with a
  recalculated orientation (an open sheet has no inside; check `--mode normals`),
  several islands, n-gons, stretched faces,
  self-intersections, non-uniform scale, intersecting parts, possibly floating
  parts. Often intended. Judge each against the design.

It changes nothing. Fix causes in the source; do not weld, remesh or decimate
merely to clear a count. `--objects a,b` limits the scope;
`--no-intersections` skips the slower tests.

When `model-config.json` sets `target.triangle_budget`, the result carries
`triangle_budget` (budget, used, over) and going over it is a `warn`.

## checkpoint.py

Standard-library Python; run it with `python3` (it also runs through
`blender.sh`).

```bash
python3 $BM/checkpoint.py save --label "blockout ok" --best --note "proportions verified"
python3 $BM/checkpoint.py list
python3 $BM/checkpoint.py best            # show; `best 4` marks checkpoint 4
python3 $BM/checkpoint.py restore 4       # saves the current state first
python3 $BM/checkpoint.py prune --keep 8  # old checkpoints and render history; never the best
```

A checkpoint is `checkpoints/NNN-label/` holding `src/`, `rig/` when there is
one, `model-config.json`, `output/*.blend`, `renders/latest/` and
`progress.md`. In a modular project one checkpoint covers the shared source
and, for every variant, its own source, `.blend`, latest renders and
`progress.md`. A checkpoint saved before a project became modular is refused by
`restore`: copy from its folder by hand. After a restore, rebuild and render again:
`renders/latest/` still shows the state from before.

## export.py

```bash
$BM/blender.sh $BM/export.py --format glb,fbx
```

Exports the `Subject` with modifiers applied to `output/<name>.<ext>` (glb,
fbx, obj, stl), re-imports each file into an empty scene, and compares triangle
count, bounding-box size and material count with the source. A `mismatch` entry
names what changed. Sizes are compared sorted, so an axis swap is not reported.

A rigged model is exported in its rest pose with its armature and skin (glb and
fbx; obj and stl cannot carry a skeleton and say so). The check then also
compares bone names and the number of skinned meshes, and names any material
that came back white because the exporter could not read its colour
([materials.md](materials.md#building-materials)). Blender reading its own file
says little about a game engine: follow it with `godot_check.py`.

## Rig tools: pose_sheet.py, rig_check.py, godot_check.py

For models with an armature; the method is in [rigging.md](rigging.md).

```bash
$BM/blender.sh $BM/pose_sheet.py                         # every pose in rig/poses.json
$BM/blender.sh $BM/pose_sheet.py --poses blink,smile --style preview --res 640
$BM/blender.sh $BM/rig_check.py                          # against the skeleton's entry in model-config.json
$BM/blender.sh $BM/rig_check.py --profile godot-humanoid --max-bones 60
python3 $BM/godot_check.py --pose wave,blink --views front,three_quarter
```

**`pose_sheet.py`** renders each pose from its views as one labelled sheet,
`renders/latest/pose_<name>[_<style>].png`, plus `poses_overview[_<style>].png`
with the first view of every pose. Per pose it reports how many vertices moved
and the most stretched and most squashed edge against the rest pose, with the
object and position. Those numbers point at where to look; a clean bend can
exceed them. A pose that moves no vertex is reported as a warning. Options:
`--poses a,b`, `--views`, `--focus`, `--hide` (each overriding the pose file),
`--style clay|preview|wireframe|normals|ids`, `--res` (per tile, default 384),
`--poses-file`, `--blend`, `--no-history`.

**`rig_check.py`** checks what cannot be seen in a render: one armature with
no transform of its own, every mesh bound to it and untransformed, no vertex
without weights, weights summing to 1, no vertex group without a bone, every
`Left*` bone with a `Right*` twin, and no object sharing a name with a bone.
It lists `bones_without_weights`, which should hold only bones meant to carry
nothing. Three checks take their limits from the model's skeleton entry in
`model-config.json`, and an option overrides each:

| Check | From the config | Option | Without either |
|---|---|---|---|
| Bones per vertex | `max_influences` | `--max-influences N` | 4 |
| Bone count (`bone_budget`) | `max_bones` | `--max-bones N` | not checked |
| Bone names and parents (`profile`) | `naming` | `--profile <built-in, file.json or free>` | not checked |

For the naming, `missing_required` is a problem; `missing_optional` and
`extra_bones` are information. In a modular project it also compares the
skeleton with the other variants on the same skeleton under that skeleton's
`across_variants` rule (`same_skeleton_as`, `not_compared`,
`variants_on_another_skeleton`). The result ends in `verdict`: `clean` or a
count of problems.

**`godot_check.py`** needs Godot 4 (`$GODOT`, or `godot` / `godot4` on `PATH`)
and plain `python3`. It copies the exported file into a throwaway Godot
project at `output/godot_check/`, runs Godot's importer, and reports the
skeleton Godot built, the meshes that came in skinned, painted surfaces the
engine draws in the flat material colour, and, for a skeleton whose naming is
`godot-humanoid` or not on record, the humanoid bones that are missing.
`--pose a,b` renders those poses inside Godot to
`renders/latest/godot_<pose>_<view>.png` (a Godot window opens for a moment);
`rest` needs no pose file. `--post-import <script.gd>` imports with a Godot
post-import script, to confirm that `templates/godot/post_import.gd` restores
the painted surfaces. A pose's `focus` frames meshes only in Godot; landmark
names fall back to the whole model with a warning, and `--focus <mesh>`
overrides. Other options: `--file`, `--views`, `--res`, `--poses-file`.

## Pose files

`rig/poses.json` names the test poses of a rigged model. In a project with
several skeletons each has its own file, `rig/<skeleton>/poses.json`, and the
pose tools use it for models on that skeleton, falling back to
`rig/poses.json` when it does not exist:

```json
{"views": ["front", "three_quarter", "right", "back"],
 "poses": {
   "arms_out": {"bones": {"*UpperArm": [["y", -60]]}},
   "blink":    {"bones": {"*UpperLid": [["bx", -85]]},
                "focus": "Eyes", "views": ["front", "right"], "hide": ["Glasses"]}
 }}
```

Each bone takes a list of steps, applied in order:

| Step | Meaning |
|---|---|
| `["x", deg]`, `["y", deg]`, `["z", deg]` | Turn about that axis of the armature, as the bone lies in the rest pose. `x` nods forward and back, `z` turns left and right, `y` tilts sideways, for a subject facing -Y. |
| `["bx", deg]`, `["by", deg]`, `["bz", deg]` | Turn about the bone's own axis. `by` runs along the bone: a twist. |
| `["move", [dx, dy, dz]]` | Shift, in armature axes. |

A name starting with `*` stands for the `Left` and `Right` bone together: the
left one moves as written and the right one mirrored (`x` and `bx` angles kept,
the others negated, the move's x negated). Per pose, `focus` frames objects,
collections or landmarks, `views` replaces the default views and `hide` leaves
objects out of the picture. `templates/rig/poses.example.json` is a starting
file.

## env_check.py, new_project.sh, selftest.py

- `env_check.py`: Blender and Python versions, bundled modules, engines, Cycles
  GPU devices, a real test render read back from disk, and what the current
  folder already holds (references, `.blend` files, landmarks, progress).
- `new_project.sh <dir>`: creates the layout and a template that builds as is.
  Existing files are kept, so it is safe in a folder that already has content.
  `new_project.sh <dir> --rig` also adds the rig starter (`src/rig_utils.py`,
  `src/rig.py`, `rig/poses.json`) to a new or existing project.
  `new_project.sh <dir> --rig --skeleton S` adds it as the rig of skeleton S
  instead (`src/rig_S.py`, `rig/S/poses.json`, and the entry `S` in
  `model-config.json`), for a project with several skeletons.
  `new_project.sh <dir> --modular --variant A --variant B` creates a modular
  project; `new_project.sh <dir> --variant C` adds a variant to one. Every new
  project gets a `model-config.json` with all decisions open.
- `python3 selftest.py [--keep]`: runs every tool against a throwaway project
  and checks the numbers behave. Use it after editing the toolkit or upgrading
  Blender.

## Writing build scripts

The template's `src/` builds with Blender alone and is the model's source of
truth:

- `main.py` resets to an empty scene, builds everything, saves
  `output/model.blend`. Starting empty each time keeps the build reproducible.
- `config.py` holds every dimension, proportion, camera value and colour.
  Geometry reads from it, so one edit moves a proportion everywhere.
- `scene_utils.py` has the basics: `new_mesh_object`, `ring` + `loft`
  (cross-section skinning), `lathe`, `tube_rings` + `loft_group` (faceted
  tubes along a bent path, several joined into one object), `add_mirror`,
  `add_subsurf`, `add_bevel`, `set_smooth`, `add_landmark`,
  `ensure_collection`, `save_blend`.
- One module per component under `components/`, so a part can be rebuilt and
  judged on its own.
- Ready-made components live in the skill's `templates/components/` and are
  copied into `src/components/` when needed. `hand.py` is a relaxed low-poly
  hand; [faces-and-hands.md](faces-and-hands.md#hands) explains its settings.

An option value may start with a minus sign (`--plane-point -0.3,0,1`).

Blender API habits that avoid version trouble:

- Find shader nodes by type, not by name: `next(n for n in nodes if n.type == "BSDF_PRINCIPLED")`.
- Colours go on shader node inputs. `material.diffuse_color` only drives solid
  viewports and the `ids` render.
- Prefer data-level construction (`mesh.from_pydata`, `bmesh`, modifiers) over
  `bpy.ops` calls that depend on selection and context.
- After moving objects, call `bpy.context.view_layer.update()` before reading
  `matrix_world`.
- The EEVEE engine is `BLENDER_EEVEE` (it was `BLENDER_EEVEE_NEXT` in 4.2 to
  4.5). When unsure of an enum value, assign it in `try/except TypeError`; the
  message lists the valid ones.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `no .blend to work on` | Build first: `$BM/blender.sh src/main.py`. |
| `no subject geometry found` | Objects are not in `Subject`, or are hidden from render. |
| `the subject does not appear in frame` | The camera misses the subject. Check `CAM_reference` and the subject's position. |
| Aspect warnings | Scene resolution and reference image have different aspect ratios. Set `REFERENCE_RESOLUTION` in `config.py` to the image's size. |
| `metrics: null` from silhouette | The reference mask is not trustworthy; see [silhouette.py](#silhouettepy). |
| A script fails with a traceback | The JSON carries the last lines; the full log path is printed. Rerun with `--verbose` for everything. |
| Blender not found | Set `BLENDER=/path/to/blender`. |
