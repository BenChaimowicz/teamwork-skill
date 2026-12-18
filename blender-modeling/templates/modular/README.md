# Modular model project

Several variants of one model, built from shared source by Blender's Python. The `.blend` files are outputs, not the source of truth.

## Layout

| Path | Holds |
|---|---|
| `model-config.json` | The project's decisions: subject, style, modular, target engine, skeletons |
| `src/` | Shared build scripts. `config.py` holds the base numbers; `components/` one module per part; `geometry.py` lists the part slots; `variants.py` loads a variant |
| `rig/poses.json` | Test poses, shared by every variant (rigged projects). With several skeletons: `rig/<skeleton>/poses.json` each |
| `variants/<name>/variant.py` | What that variant changes: `PARTS` (slot choices) and `OVERRIDES` (config values); `SKELETON` when the project has several |
| `variants/<name>/reference/` | That variant's reference image, crops, landmarks |
| `variants/<name>/output/`, `renders/`, `progress.md` | That variant's `.blend`, exports, renders and notes |
| `checkpoints/` | Saved states of the whole project: shared source and every variant |

## Build

Needs only Blender:

```bash
blender --background --factory-startup --python-exit-code 1 --python src/main.py -- --variant <name>
```

## Inspect

The inspection tools live in the blender-modeling skill. Each takes `--variant`:

```bash
BM={{SKILL}}/scripts
$BM/blender.sh src/main.py --variant <name>
$BM/blender.sh $BM/render.py --variant <name> --mode clay
$BM/blender.sh $BM/render.py --variant <name> --mode comparison
$BM/new_project.sh . --variant <new name>        # add a variant
```

## Conventions

- The asset's objects live in the `Subject` collection; camera, lights and ground in `Stage`.
- The subject faces -Y and stands on Z = 0.
- One part per slot and per module, so a variant can swap or drop it.
- A change to `src/` changes every variant: rebuild and look at each one.
