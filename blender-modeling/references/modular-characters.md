# Modular projects: several variants from one shared source

A modular project builds a family of models from one source: what they share
lives in `src/`, and each variant states only what it changes. A fix to a
shared part reaches every variant on its next build. Use it when the user
wants more characters or props in the same style. Variants may share one
skeleton or be spread over several: the project records each skeleton by name
and each variant says which one it is built on.

Whether a project is modular is the user's decision, recorded in
`model-config.json` (`modular.enabled`). Ask at the start: the layout is cheap
to choose then and takes work to change later.

**What this has been tried on:** one low-poly rigged character converted to a
modular project, plus a second variant made only to test the mechanism: two
parts left out, colours changed, larger hands. Both built, posed, passed
`rig_check.py` on the same 52 bones, exported, and opened in Godot 4.7.2. A
second character designed from its own reference image has not been built this
way yet, and neither have modular props. Several skeletons in one project are
tried in the toolkit's self-test only (three placeholder variants on two
small skeletons), not on real models.

## Contents

- [Layout](#layout)
- [Working on a variant](#working-on-a-variant)
- [What a variant can change](#what-a-variant-can-change)
- [Building parts that swap](#building-parts-that-swap)
- [The skeleton across variants](#the-skeleton-across-variants)
- [Converting a single-model project](#converting-a-single-model-project)

## Layout

```
project/
  model-config.json            decisions: subject, style, modular, engine, rig
  src/                         shared: config.py, components/, geometry.py, rig.py, variants.py, main.py
  rig/poses.json               shared test poses
  src/rig_<skeleton>.py        with several skeletons: one rig module per skeleton, in place of rig.py
  rig/<skeleton>/poses.json    ... and one pose file per skeleton
  checkpoints/                 the whole project: shared source and every variant
  variants/
    <name>/variant.py          what this variant changes
    <name>/<own part>.py       parts only this variant has
    <name>/reference/          its reference image, crops, landmarks
    <name>/output/  renders/  progress.md
```

`new_project.sh <dir> --modular --variant <name>` creates it;
`new_project.sh <dir> --variant <name>` adds a variant later. The variants of a
project are the folders that hold a `variant.py`.

## Working on a variant

The build and every tool take `--variant <name>`, and refuse to guess when it
is missing:

```bash
$BM/blender.sh src/main.py --variant <name>
$BM/blender.sh $BM/render.py --variant <name> --mode comparison --style clay
python3 $BM/checkpoint.py save --label <what>        # no --variant: it covers them all
```

The modeling loop, the phases and the critique are per variant, each against
its own reference. Two rules are added:

1. **A change in `src/` is a change to every variant.** Rebuild each one and
   open its render before keeping the change. `contact_sheet.py` per variant, or
   one multiview each, is enough for a change that should be invisible.
2. **Decide where a change belongs before making it.** If it is true of the
   whole family (a better elbow, a fixed normal), change `src/`. If it is this
   character's own, put it in the variant.

## What a variant can change

`variants/<name>/variant.py` holds two tables:

```python
PARTS = {
    "hat": None,                    # leave the slot empty
    "hair": "hair_short",           # another module of src/components/
    "coat": "own:jacket",           # jacket.py in this variant's folder
}
OVERRIDES = {
    "MATERIALS": {"hair": {"color": (0.20, 0.15, 0.11)}},
    "HAND": {"palm_len": 0.125},
}
```

- **`PARTS`** chooses the component for each slot. The slots and their base
  components are the `PARTS` table in `src/geometry.py`, in build order. A slot
  the variant does not name keeps the base's component. A slot the base does
  not have is refused: add it to `geometry.py` first.
- **`OVERRIDES`** changes values of `src/config.py`. A dict is merged into the
  base's dict key by key, so one colour or one length can change alone. Any
  other value, including a list or tuple, replaces the base's whole value.
- The base is a complete model. *Tried:* the first character is the base, and
  its `variant.py` is empty.

`main.py` applies the overrides before it imports the modules that read
`config`, because many of them copy values at import time. Keep that order.

## Building parts that swap

- **One part per slot and per module**, with a `build(subject)` that creates
  its own objects and landmarks. A part that must be replaced together with
  another belongs in the same slot.
- **Each part is complete without its neighbours.** *Tried:* leaving out the
  hat exposed a bare crown, because the hair had been modeled only where the
  hat left it visible. Model what a neighbour hides if the neighbour can be
  absent, or give the bare variant its own hair part.
- **Parts meet at agreed places.** Derive the seam (neck ring, wrist, hat line
  on the skull) from shared `config` values so every part that touches it reads
  the same numbers.
- **Read numbers from `config` when the part is built.** A value a module
  copies at import is safe only because overrides are applied first; a number
  typed into a component cannot be overridden at all.
- **Other code must cope with an empty slot.** *Tried:* the rig skins only the
  objects that exist and still builds every bone; a pose's `hide` list may name
  a part the variant lacks. A rule for an object that is never built is fine; a
  mesh without a rule stops the build.
- **Object names stay the same across variants** for the same slot (`Hat`,
  `Coat`), so rig rules, poses and the engine find them.

## The skeleton across variants

`model-config.json` lists the project's skeletons by name under `skeletons`.
How many there are, and what bones each has, is the user's decision at the
start of the project ([rigging.md](rigging.md#decide-with-the-user-first)).

**Which skeleton a variant is built on.** With one skeleton in the project,
every variant is on it. With several, each variant says so in its
`variant.py`, as a plain string the tools can read:

```python
SKELETON = "hound"        # a name under "skeletons" in model-config.json; None for a variant without a rig
```

The tools refuse a variant that leaves it out, and name the skeletons to
choose from. `src/main.py` builds the rig the variant names, from one module
per skeleton:

```python
importlib.import_module("rig_" + VARIANT.skeleton).build(subject)
```

`new_project.sh <dir> --rig --skeleton <name>` adds the starter for one:
`src/rig_<name>.py`, `rig/<name>/poses.json` and the entry in the config.
Pose tools use `rig/<skeleton>/poses.json` when it exists and `rig/poses.json`
otherwise.

**How far variants on one skeleton may differ** is that skeleton's
`across_variants` rule. `rig_check.py --variant <name>` enforces it against
every other variant on the same skeleton that it has already checked, and
lists variants on other skeletons under `variants_on_another_skeleton` without
comparing them:

| Rule | Meaning | Use when |
|---|---|---|
| `same-bones` | Same bone names and parents; joints follow each variant's proportions. | Characters differ in build. Rotation-based animation carries over; motion measured in distance does not. *Tried.* |
| `identical` | Same bones in the same places, within 0.001. | Meshes are swapped on one skeleton at run time. Not tried. |
| `free` | No comparison. | Variants add or drop bones of their own, such as a tail on one of them. Not tried. |

Run `rig_check.py` on every variant after a change to a rig: a variant is
compared only with the others' last recorded skeletons, and the result lists
the ones not yet checked under `not_compared`.

Proportions can vary only where the rig derives its joints from the model's
numbers. *Tried:* enlarging the hand moved the finger joints with it, because
they come from the hand's own construction. Joint positions typed into a
separate rig table do not follow an override and must be overridden with it.
The same holds for a pose angle computed from the model, such as a blink:
`rig/poses.json` is shared, so a variant with a different eye needs that pose
checked.

## Converting a single-model project

*Tried once.* Save a checkpoint first; checkpoints from before the conversion
cannot be restored into the new layout, only copied from by hand.

1. Move `reference/`, `output/`, `renders/` and `progress.md` into
   `variants/<name>/`.
2. Copy `templates/modular/src/variants.py` into `src/`, and write
   `variants/<name>/variant.py` with empty `PARTS` and `OVERRIDES`.
3. In `src/main.py`: import `config` and call `variants.load(ROOT, config)`
   before the other project imports, pass the variant to `geometry.build`, and
   save to `VARIANT.path("output", "model.blend")`
   (`templates/modular/src/main.py` shows the result).
4. In `src/geometry.py`: replace the list of build calls with a `PARTS` table
   and `variants.build_parts(variant, PARTS, subject)`.
5. Make the rig skip objects that are absent.
6. `python3 $BM/model_config.py --set modular.enabled=true`, and for a rigged
   project ask the user for the skeleton's `across_variants` rule and record
   it.
7. Rebuild the variant and confirm it measures exactly as before:
   `landmarks.py`, `silhouette.py`, `inspect_mesh.py`, `rig_check.py`.
   Done when the numbers are unchanged.
