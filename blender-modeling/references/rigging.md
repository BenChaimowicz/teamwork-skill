# Rigging: a skeleton and skin weights written from source

A model built by script already knows where every joint is and which part each
vertex belongs to. The rig uses that: bones are placed from the same numbers
that built the model, and weights are stated as rules per object. Nothing is
painted and nothing is left to automatic weights. The rig rebuilds with the
model every time `src/main.py` runs.

The posed render is the source of truth, exactly as the rest render is for
modeling. A rig that binds, passes `rig_check.py` and exports can still fold a
sleeve through an arm. Only a pose sheet you opened says it bends well.

The engine, the number of skeletons and the bones of each are the project's
own: the user decides them when the project starts and `model-config.json`
records them. The method and the tools take any bone list. Nothing here
assumes a humanoid, a bone count or an engine, and each engine-specific part
says which engine it is for.

**What this has been tried on:** one low-poly humanoid of separate, overlapping
parts, rigged for Godot 4.7 with a 52-bone deform skeleton, a bone-driven face
and 30 test poses. Everything marked *tried* below comes from that run. The
toolkit's self-test also covers a four-bone skeleton with free naming, a
naming read from a profile file, a bone budget, and two skeletons in one
modular project. Not tried on a real model: non-humanoid skeletons and any
engine other than Godot. Not tried at all: animation clips, control rigs and
IK, shape keys, Blender's automatic weights, Godot's retargeting import.

## Contents

- [Decide with the user first](#decide-with-the-user-first)
- [Model for the rig](#model-for-the-rig)
- [Steps](#steps)
- [Bones](#bones)
- [Weight rules](#weight-rules)
- [Test poses](#test-poses)
- [A face rig from bones](#a-face-rig-from-bones)
- [Godot](#godot)
- [Another engine](#another-engine)
- [When a pose looks wrong](#when-a-pose-looks-wrong)

## Decide with the user first

These change the bone list and the model, so ask before building, and ask at
the start of a modeling project whether the model will be rigged at all. Ask;
do not carry an answer over from another project or from the examples here.
Record each answer in `model-config.json`:

```bash
python3 $BM/model_config.py --set rig.rigged=true --set "target.engine=godot 4"
python3 $BM/model_config.py --add-skeleton humanoid          # once per skeleton, any name
python3 $BM/model_config.py --set skeletons.humanoid.naming=godot-humanoid
```

For the project:

| Decision | Key | Why it matters |
|---|---|---|
| Target engine | `target.engine`, `target.format` | Any engine, by name. It sets the bone naming to offer, the export format and how the export gets checked ([Godot](#godot), [Another engine](#another-engine)). |
| How many skeletons, and a name for each | `skeletons` | One skeleton serves every model that shares its bones. A project with a humanoid and a four-legged creature has two. A single-model project has one. |
| Test poses or animation clips | `rig.animation` | Only test poses were tried. |

For each skeleton (`skeletons.<name>.<key>`):

| Decision | Key | Why it matters |
|---|---|---|
| Bone names | `naming` | A built-in convention (`godot-humanoid`), a profile file of the project for any other convention, or `free` when no convention applies ([Bones](#bones)). |
| What gets bones, and how finely | `bones` | The user's words: body only, fingers one by one or grouped, toes, tail, ears, cloth, face. Each adds bones and modeling requirements. |
| Bone budget | `max_bones` | A number when the engine or platform limits bones per skeleton, else `none`. `rig_check.py` reports a skeleton over it. |
| Bones per vertex | `max_influences` | Engines and platforms differ; 4 is common. `rig_check.py` reports vertices over it. |
| Face by bones, shape keys, or none | `face` | Bones export as part of the skeleton and need no extra engine support. Shape keys were not tried here. |
| Rest pose | `rest_pose` | Keeping the reference pose keeps every reference comparison valid. A T-pose or A-pose suits retargeted animation but the model no longer overlays the reference. |
| How far variants may differ | `across_variants` | Modular projects only: [modular-characters.md](modular-characters.md#the-skeleton-across-variants). |

## Model for the rig

Geometry decides how well a joint bends before any weight is written. Build
these in while modeling, or go back and add them:

- **Three rings at a hinge** (elbow, knee): one at the joint and one a short
  distance either side. One ring gives a hard fold that collapses; three give a
  bevelled bend. *Tried:* bevel distances of 0.036 at the elbow and 0.028 at the
  knee on a figure 2.0 tall.
- **Parts that slide into others continue inside them.** A leg that ends at the
  coat hem opens a gap as soon as it swings. *Tried:* the leg tube extended up
  into the coat to the hip joint.
- **Give every object a name that no bone has.** Godot renames a bone that
  shares a name with a mesh (`Head` became `Head_2`), which breaks anything
  that finds bones by name. `rig_check.py` reports the clash.
- **Keep construction data.** `scene_utils.loft_group` records each vertex's
  `loft` and `ring` index, and a hand-placed mesh has named vertices. Weight
  rules read these, so a finger is weighted ring by ring without measuring.
- **Eyes need a ball behind the lids**, as a mesh separate from the face, and
  flat iris layers stacked as close to the ball as possible (*tried:* 0.0008
  apart), or they poke through a closing lid.

## Steps

1. **Add the rig starter.** `$BM/new_project.sh . --rig` copies
   `src/rig_utils.py`, `src/rig.py` and `rig/poses.json` into the project
   without overwriting anything. In `src/main.py` add `import rig` and call
   `rig.build(subject)` after `materials.apply()`. Save a checkpoint first.
   Done when the build prints `rig: N bones` and `rig_check.py` says `clean`.
   In a project with several skeletons each one gets its own module and pose
   file: `$BM/new_project.sh . --rig --skeleton <name>` copies
   `src/rig_<name>.py` and `rig/<name>/poses.json`, and `src/main.py` builds
   the one the variant names
   ([modular-characters.md](modular-characters.md#the-skeleton-across-variants)).
2. **Write the bone list** in the rig module from the model's own numbers
   ([Bones](#bones)). Done when `rig_check.py` lists no missing required bone
   for the skeleton's naming, the bone count is within its budget, and every
   left bone has its twin.
3. **Write one weight rule per object** ([Weight rules](#weight-rules)), the
   body first, then limbs, hands, head, face. Rebuild after each. `skin()` stops
   the build on a vertex with no weight or a bone that does not exist. Done when
   `rig_check.py` is `clean` and only bones that should carry nothing (`Root`)
   are listed under `bones_without_weights`.
4. **Write test poses** for every joint in `rig/poses.json`
   ([Test poses](#test-poses)) as each part is weighted.
5. **Look.** `$BM/blender.sh $BM/pose_sheet.py --poses <new poses>`, open the
   sheets, and fix what bends badly at its cause
   ([When a pose looks wrong](#when-a-pose-looks-wrong)). Done when every pose
   reads correctly from every view in its sheet.
6. **Confirm the rest pose did not change**: `render.py --mode comparison`,
   `landmarks.py`, `silhouette.py` and `inspect_mesh.py` give the results they
   gave before rigging, apart from the geometry added on purpose for the rig.
7. **Export and check in the engine**: `export.py --format <target.format>`,
   then the check for the project's engine. For Godot that is
   `python3 $BM/godot_check.py --pose <a body pose>,<a face pose>`: open the
   engine's renders next to the same poses from `pose_sheet.py`. Done when the
   verdict is `clean` and the pictures agree ([Godot](#godot)). For any other
   engine see [Another engine](#another-engine).
8. Save a checkpoint and record in `progress.md` the bone count, the poses that
   were looked at, and the limits found.

## Bones

`build_armature` takes `[(name, parent, head, tail, up)]`, parents first.
`mirrored()` adds the `Right*` twin of every `Left*` bone, so only one side is
written.

- **Sides.** "Left" is the character's own left. A subject that faces -Y has
  its left side at +X, which is image-right in the front view. Landmark names
  ending in `_L` may mean image-left: check which side an object is on before
  naming its bones.
- **Positions come from the model.** A joint is the centre of the ring built
  for it; a finger joint is a point on the path that lofted the finger. Put the
  numbers the rig needs beside the model's in `config.py`.
- **`up` fixes the roll**: the bone's local Z faces that way. With a consistent
  `up` per chain, the bone-axis steps of a pose (`bx`, `bz`) mean the same thing
  on every bone of the chain. *Tried:* front (-Y) for spine and limbs, the hand's
  normal for fingers, +Z for feet and face bones.
- **Names follow the skeleton's `naming`**, and `rig_check.py` compares the
  bones with it:
  - `godot-humanoid` is built in: the names of Godot's
    `SkeletonProfileHumanoid`, for a humanoid that should work with Godot's
    retargeting. *Tried.*
  - Any other convention (another engine's humanoid, a studio's own, an
    existing animation set's) goes in a profile file of the project, e.g.
    `rig/humanoid.names.json`, and `naming` holds its path. Write the list
    from the engine's or the animation set's documentation with the user:
    `{"bones": [["Hips", null, true], ["Spine", "Hips", true], ["Tail", "Hips", false]]}`,
    each row a bone, its parent and whether it is required. The file check is
    *tried* in the self-test only, with no engine behind it.
  - `free` compares with nothing: the names are whatever suits the model.
    Use it for creatures, props and machines that no convention covers.

  Bones a convention does not know (face bones on a humanoid) are reported as
  extra, which is fine. The convention sets no bone count: a skeleton has the
  bones its `bones` decision calls for.
- **A chain can drive several parts.** *Tried:* middle, ring and little finger
  on the `Middle*` chain, its joints at the average of the three finger paths.

## Weight rules

`ru.skin(obj, armature, rule)` binds one object. A rule is a bone name, or a
function `(vertex index, world position) -> {bone: weight}`; weights are
normalised and cut to four bones per vertex.

| Part | Rule | Notes |
|---|---|---|
| Rigid part (hat, glasses, hair, ears) | `"Head"` | One bone, weight 1. |
| Part that bends along a line (torso, sleeve, leg, shoe) | `ru.Chain(joints, end, blend)` | A vertex is projected on the chain. At a joint it gets half of each bone; `blend` away it has one. Set `blend` to the bevel distance of the joint's rings. |
| Lofted pieces (fingers, thumb) | a table by `loft` and `ring` index from `ru.vertex_ints` | *Tried* per finger tube of five rings: bone 1, half 1 and 2, half 2 and 3, bone 3, bone 3. |
| Hand-placed face | a table of shares by vertex name | Unlisted vertices copy the nearest listed one. |
| Detail lying on a skinned surface (lines, buttons, stubble) | `ru.per_face(obj, ru.from_surface(base))` | Evaluated once per face, so a thin stroke moves as one piece. |
| Part sitting on another part's edge (lash strip, lower lid rim) | `ru.from_vertices(base)` | Copies the nearest vertex. |
| One object, several behaviours | choose by `ru.vertex_materials(obj)` | *Tried:* iris, pupil and glint follow the eye bone, the eye white stays on the head. |
| Both sides in one object | one rule per side, chosen by `p.x >= 0` | The left rule names `Left*` bones, the right one `Right*`. |

Skin the base object before the objects whose rules copy from it.

## Test poses

Poses live in `rig/poses.json`; the format is in
[toolkit.md](toolkit.md#pose-files). Write at least one pose per joint and
direction, and give small parts their own framing with `focus`, `views` and
`hide`.

*Tried set:* arms out, forward, up; elbows bent; wave; head turn, down, up,
tilt; bow, twist, lean; step, knee up, tiptoe; fist, point; and for the face
blink, half blink, look side, look up, jaw open, smile, brows up, angry, sad,
surprised, wink.

- Find a step's sign by rendering it. A finger that bends backward needs the
  opposite sign; nothing else is wrong.
- `pose_sheet.py` reports the most stretched and most squashed edge per pose.
  Use them to find where to look, not to judge: a bevelled elbow bent 90° shows
  a stretch near 2.4 and looks right.
- Use `--style preview` for the face, where colour carries the result, and clay
  for the body.
- A pose can be right for the rig and still collide, like raised arms against
  an oversized head. That is a limit of the character: report it.

## A face rig from bones

*Tried* on one stylised face with painted features. All face bones are
children of `Head`.

| Bone | Placement | Drives |
|---|---|---|
| `Jaw` | On the centre line at hinge height, pointing to the chin | Chin, lower lip, part of the mouth corners, by vertex table. Opens by turning about X. |
| `LeftEye`, `RightEye` | Pivot behind the front of the ball, pointing out of the eye | Iris, pupil and glint. The pivot distance sets how far the iris slides per degree. |
| `LeftBrow`, `RightBrow` | Under the brow, pointing forward | The brow object and the forehead vertices under it. Poses move and tilt it. |
| `LeftMouthCorner`, `RightMouthCorner` | At the corner, pointing forward | The corner and its neighbours with falling shares. Poses move it. |
| `LeftLowerLid`, `RightLowerLid` | Pivot inside the eye | The lower lid edge, for the squint of a smile. |
| `LeftUpperLid`, `RightUpperLid` | Pivot just in front of the ball centre, axis across the eye | A rigid lid shell: see below. |

**The upper lid is a rigid shell, not weighted face skin.** Weighting the lid
vertices of the face to a lid bone was tried first and fails on a bulging eye:
partly weighted corners sink onto the chord and show eye white, the flat iris
pokes through, and painted fold lines shear. What worked:

1. Leave the face mesh around the eye unweighted to the lid.
2. Build a shell of narrow rows hanging from the lash line, at rest tucked
   behind the upper lid and the eyeball where it cannot be seen.
3. Weight the lash strip and the shell 1.0 to the upper lid bone, whose axis
   runs across the eye through a pivot slightly in front of the ball centre
   (*tried:* 0.010 in front, on an eyeball 0.16 wide and 0.05 deep).
4. Compute the turn that brings the lash line to just above the lower lid
   (*tried:* 85.7°, leaving a 0.004 gap) and use it in the blink pose.
5. Keep the shell just inside the lid's own radius (*tried:* 0.001) so it stays
   outside the ball while turning, and paint its first row dark: that row is
   the lash line of the closed eye.

Limit: the eye cannot open wider than its rest pose, because the shell only
turns down.

## Godot

*Tried* with Godot 4.7.2 and glb.

- `export.py --format glb` keeps the armature and skin, resets the pose first,
  and reports the bones and skinned meshes that came back.
- `godot_check.py` runs Godot's own importer and reports the skeleton, whether
  every mesh is skinned, the humanoid bones missing, and painted surfaces the
  engine draws unpainted. With `--pose` it renders the pose inside Godot.
- Painted colour must be wired so the exporter can read it: see
  [materials.md](materials.md#building-materials).
- Godot 4.7.2 left "Vertex Color > Use as Albedo" off on the first surface of
  each mesh. `templates/godot/post_import.gd` turns it on for every painted
  surface; ship it with the model and set it as the file's import script.
  `godot_check.py --post-import <that file>` confirms it (*tried:* 35 of 46
  surfaces painted without it, 46 of 46 with it).
- Pose steps mean the same in Godot as in Blender: `godot_check.py` converts
  axes (Blender Z up and -Y front, Godot Y up and +Z front).

## Another engine

Not tried. The toolkit has an automated check for Godot only, so for any other
engine the check is the user's eyes:

1. Export in the project's format: `export.py --format <target.format>` (glb
   and fbx carry the skeleton). The re-import it reports shows the file holds
   the bones and the skin; it says nothing about the engine.
2. Ask the user to import the file in their engine, pose or play it, and say
   or show what they see. Give them two or three poses from `rig/poses.json`
   to reproduce, with the pose sheets beside them.
3. Record what they report in `progress.md`, and state in the delivery that
   the engine check was done by the user, or not done.

Check the engine's own documentation for its import rules (axis, scale, bone
naming, bones per vertex) before exporting, and record what you find in the
skeleton's `notes`. The Godot notes above (the renamed bone, the vertex colour
flag) are observations about Godot and may not hold elsewhere.

## When a pose looks wrong

| What you see | Cause | Fix |
|---|---|---|
| A joint folds flat or pinches | One ring at the joint | Three rings, and `blend` equal to their spacing. |
| A gap opens where a limb leaves a garment | The limb ends at the garment's edge | Continue the limb inside. |
| The whole part moves but should bend, or the reverse | Wrong rule kind | Rigid name for stiff parts, `Chain` for bending ones. |
| A thin painted line shears or tears | Its two sides got different weights | `per_face(...)`. |
| A detail stays behind when the surface moves | It is weighted to one bone | `from_surface(base)`. |
| The closed lid shows white at the corners or the iris through it | Weighted lid skin over a bulging eye | The rigid shell above; flatten the iris stack. |
| A finger or limb turns the wrong way | Sign of the step | Flip the sign in the pose. |
| The right side does the opposite of the left | The pose names both sides by hand | Use `*Name`: it mirrors the step. |
| Godot shows `Head_2`, or reports `Head` missing | A mesh shares the bone's name | Rename the mesh. |
| Materials are white in the engine | Base colour wired through nodes the exporter cannot follow | The Multiply wiring in materials.md. |
| Some surfaces lose their painted shading in Godot | Importer flag | `post_import.gd`. |
