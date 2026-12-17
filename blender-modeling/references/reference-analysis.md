# Reference analysis, landmarks and camera

Do this before generating geometry. A model built on a misread reference is
wrong in ways no later iteration fixes cheaply.

## Contents

- [Look first](#look-first)
- [What to analyse](#what-to-analyse)
- [Reconstruction uncertainty](#reconstruction-uncertainty)
- [Crops](#crops)
- [Landmarks](#landmarks)
- [Camera calibration](#camera-calibration)

## Look first

Open the reference image and study it. Do not rely only on the user's
description of it: descriptions omit exactly the proportions and shapes that
make a subject recognisable.

```bash
$BM/blender.sh $BM/crop.py --grid        # reference/crops/grid.png, labelled in pixels
```

Write what you find in `reference/analysis.md` (the project template has the
headings). Do not start detailed modeling until the reference is understood.

## What to analyse

**Composition**: image dimensions; subject bounding box and centre; negative
space; ground contact; camera elevation and orientation; perspective distortion
and apparent focal length; orthographic versus perspective.

**Shape language**: primary masses, secondary forms, tertiary details;
dominant curves; angular versus rounded surfaces; exaggerated proportions;
symmetry and intentional asymmetry; the characteristic silhouette; where the
visual weight sits.

**Artistic direction**: realistic versus stylized; low-poly versus high-poly;
flat versus smooth shading; sculpted versus procedural look; painted versus
physically based materials; deliberate imperfections; detail density; edge
treatment; colour palette.

**Lighting**: key light direction; fill intensity; rim light; shadow softness;
ambient level; contact shadows; specular highlights; what the background
contributes.

## Reconstruction uncertainty

One image does not determine 3D geometry. Sort every feature into:

- directly visible
- partially occluded
- ambiguous
- entirely inferred

Infer hidden geometry from plausible construction and the subject's own shape
language, and never present an inference as an observation. Record the sorting
in `analysis.md`; it is what tells the user which parts of the back view are
your design decisions.

## Crops

Enlarge the regions that carry identity and inspect each one:

```bash
$BM/blender.sh $BM/crop.py --box 0.30,0.08,0.70,0.46 --name head
$BM/blender.sh $BM/crop.py --box 0.36,0.20,0.64,0.32 --name eyes --grid
```

For characters this usually means: the whole head, eyes and eyebrows, nose and
mouth, hair, clothing, hands, feet, accessories. For objects: each distinct
component, every joint between parts, and anything with a characteristic
profile.

Later, compare the same region of reference and render with a matched crop
(`render.py --mode comparison --crop ...`), never two crops framed separately.

## Landmarks

Turn observations into numbers that can be re-measured after every change.

1. Read pixel positions off the gridded image or gridded crops. Grid labels are
   always in the original image's pixel coordinates.
2. Write `reference/landmarks.json` (format in [toolkit.md](toolkit.md#landmarkspy)).
   Include `subject_bbox`, give identity-critical points a weight of 4 or more,
   and add `proportions` for the ratios that define the subject (head to body,
   shoulder width to height, wheelbase to length).
3. Choose landmarks that exist unambiguously in both image and model: extremes
   of the silhouette, feature centres, corners, joints, ground contact points.
   Avoid points on smooth featureless surfaces.
4. In the build script, add an `LM_<name>` empty for each, positioned from the
   same parameters that place the geometry.
5. Run `landmarks.py` and open its image. Confirm each `+` sits on the feature
   you meant in the reference, and each `x` on the same feature of the model.
6. To place or correct geometry from a measurement, convert it with
   `px2world.py` ([toolkit.md](toolkit.md#px2worldpy)): `--landmarks all` gives
   each landmark's correction in world units, and a pixel with a depth rule
   gives a position for a new part.

Do not invent measurements. If a position cannot be read reliably, leave the
landmark out or give it a low weight and note the uncertainty. Positional
errors are normalised by the subject's size, so they compare across images.

Targets (guidelines, not acceptance criteria):

| Metric | Blockout | Refinement |
|---|---:|---:|
| Major landmark error | < 5% | < 2% |
| Critical landmark error | < 3% | < 1% |
| Major proportion error | < 10% | < 3% |
| Silhouette IoU | > 0.80 | > 0.92 |

Always pair the numbers with looking. A model can score well on eight points
and still have the wrong character.

## Camera calibration

Establish the reference-matching camera before detailed modeling.

1. **Choose the simplest projection that explains the image.** Parallel
   verticals and no size falloff with depth suggest orthographic or a long
   lens. Visible convergence, or near features noticeably larger than far ones,
   means perspective; strong distortion means a wide lens close to the subject.
   Stylized character turnarounds and icons are often effectively orthographic.
2. **Set the frame.** `REFERENCE_RESOLUTION` in `config.py` is the reference
   image's size, so the render has its aspect ratio.
3. **Set the camera** in `config.CAMERA`: type, location, target, and lens or
   orthographic scale. Estimate elevation from how much of top or bottom
   surfaces is visible and from where the horizon or ground line sits.
4. **Fit against a blockout**, not against nothing. With rough masses in place,
   use `render.py --mode comparison --style clay`, `silhouette.py` (bounding
   boxes, width and height ratios, centre offsets) and `landmarks.py` on a few
   extreme points to match framing, subject scale, ground position and
   perspective. Bounding-box offsets fix position; ratios fix distance or lens.
5. **Lock it.** Once the framing matches, stop editing the camera.

Match: subject framing, camera elevation, horizon position, apparent
perspective, ground position, relative scale, aspect ratio.

After the lock, a mismatch means the geometry is wrong. Adjusting the camera to
hide it only moves the error to every other view. If recalibration really is
needed (the projection type was misjudged, say), record the reason in
`progress.md` and re-run every measurement, because all earlier numbers are
void.

Inspection views (`--view`, `--mode multiview`) use their own cameras and never
touch `CAM_reference`.
