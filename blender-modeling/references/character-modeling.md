# Organic and character modeling

Organic modeling needs deliberate control over volume, surface transitions and
anatomy. A character is not an assembly of unrelated primitives.

## Contents

- [Head](#head)
- [Eyes](#eyes)
- [Expression](#expression)
- [Mouth](#mouth)
- [Hair](#hair)
- [Clothing](#clothing)
- [Hands](#hands)
- [Identity](#identity)
- [Characters that will be rigged](#characters-that-will-be-rigged)
- [Checking characters with the toolkit](#checking-characters-with-the-toolkit)

## Head

Prefer:

- an existing appropriate base topology
- custom horizontal cross-section loops
- controlled facial surface grids
- anatomical landmarks
- mirrored construction
- deliberately placed facial planes
- integrated shape deformation

Construct meaningful volumes for the cranium, forehead, temples, brow ridge,
eye sockets, cheekbones, cheeks, nasal bridge, nose tip, mouth region, jaw and
chin.

A scaled sphere is acceptable for blockout and is not a finished head. Do not
attach a separate cone as a nose when the reference calls for an integrated
nasal structure: build the bridge and tip as part of the face surface.

Step-by-step face construction, with what goes wrong for each feature, is in
[faces-and-hands.md](faces-and-hands.md#face).

A workable scripted approach: loft the cranium and jaw from horizontal
cross-sections whose widths and depths come from the front and (inferred) side
profiles, with more points at the front than a plain ellipse gives; then shape
the facial region as an explicit grid of vertices so that sockets, bridge,
cheeks and mouth mound are real surface, mirrored across X.

## Eyes

Consider socket depth, eyeball placement, upper and lower eyelids, eyelid
thickness, iris size, pupil size, gaze direction, sclera visibility, corneal
highlights, and the facial planes around the eye.

Eyes that read as spheres glued onto a face are a defect unless that is the
reference's intended style. Sockets recess; lids wrap the ball and have
thickness; the ball sits behind the lid line.

## Expression

Expression is a major structural feature, not a finishing touch. Analyse:

- eyebrow angle, and inner versus outer eyebrow height
- eyelid openness
- pupil direction
- mouth curvature and opening
- lip tension
- cheek deformation
- forehead compression
- chin position

Small changes here alter the perceived identity and emotion of the whole
character. Inspect expression in dedicated facial close-ups, and compare the
same crop of reference and render.

## Mouth

Give geometry to lip volume, mouth corners, a recessed opening, the contours of
upper and lower lips, interior darkness, and teeth and tongue when visible.

A single line is not a mouth unless the reference's style draws it that way.

## Hair

Prefer shaped clumps, tapered cross-sections, a controlled silhouette,
directional flow, layered volumes, varied thickness and deliberate angularity.

Avoid uniform cylindrical strands unless the style explicitly calls for them.
Lofted clumps with a flattened, tapering section, laid in overlapping layers
that follow the flow, work well when scripted; the outline of the hair mass is
a silhouette feature and deserves landmarks.

## Clothing

Clothing has its own construction. Consider thickness, garment layering, seams,
collars, lapels, cuffs, compression, tension, gravity, folds and overlapping
fabric.

Recolouring the body underneath is not clothing. A garment sits off the body,
has an edge with thickness wherever it ends, and changes the silhouette.

## Hands

Establish palm volume, finger taper, thumb placement, knuckles, finger
curvature, pose and the negative space between fingers.

Five identical cylinders on a sphere is the classic failure. The thumb leaves
the palm from the side and lower down; fingers differ in length and taper; the
palm is a wedge, not a ball.

A ready-made hand component and the recipe for fitting it are in
[faces-and-hands.md](faces-and-hands.md#hands). Start from it.

## Identity

Preserve distinctive exaggerations. When a reference deliberately pushes
proportions (a huge head, tiny feet, a long neck), do not normalise them toward
realistic anatomy. The exaggeration is the character.

## Characters that will be rigged

Ask at the start whether the character will be rigged. It changes the model:
three rings at each hinge joint, limbs that continue inside the garments they
leave, eyeballs behind the lids, object names no bone will use.
[rigging.md](rigging.md#model-for-the-rig) has the list and the method.

Ask too whether more characters will follow in the same style, and whether
they share this one's skeleton or need their own. If more will follow, set the
project up as modular from the start:
[modular-characters.md](modular-characters.md).

## Checking characters with the toolkit

- Landmarks worth measuring: top of head, chin, both pupils, brow inner and
  outer ends, nose tip, mouth corners, ear tops, shoulder points, elbows,
  wrists, hips, knees, feet. Weight the facial ones 4 or more.
- Proportions worth tracking: head height to total height, eye line position
  within the head, shoulder width to head width, arm and leg length to height.
- Close-ups: `render.py --mode comparison --style clay --crop <face box> --res 1536`
  for a registered face comparison; `--mode detail --focus Head` for a free
  look at the construction.
- Expression: compare eye and mouth crops side by side at high resolution.
  Read the emotion of each crop separately before comparing; if they differ,
  the brows, lids or mouth corners are off even when landmarks agree.
- Inferred sides: check `--mode multiview` every few iterations. A face that
  matches from the front and is flat in profile is not a reconstruction.
