# Model project

Built from source by Blender's Python; the `.blend` is an output, not the source of truth.

## Layout

| Path | Holds |
|---|---|
| `reference/` | `original.*` (the reference), `crops/`, `analysis.md`, `landmarks.json`, optional `mask.png` |
| `src/` | Build scripts. `config.py` holds every tunable number; `components/` one module per part |
| `output/` | `model.blend` and exports |
| `renders/latest/` | Most recent render of each kind |
| `renders/history/NNNN/` | The same renders, kept per iteration |
| `checkpoints/` | Saved states of `src/`, the `.blend` and renders |
| `progress.md` | Where the work stands |
| `model-config.json` | The project's decisions: subject, style, modular, target engine, rig choices |

## Build

Needs only Blender:

```bash
blender --background --factory-startup --python-exit-code 1 --python src/main.py
```

## Inspect

The inspection tools live in the blender-modeling skill:

```bash
BM={{SKILL}}/scripts
$BM/blender.sh src/main.py
$BM/blender.sh $BM/render.py --mode clay
$BM/blender.sh $BM/render.py --mode multiview
$BM/blender.sh $BM/render.py --mode comparison
$BM/blender.sh $BM/render.py --mode final
```

## Conventions

- The asset's objects live in the `Subject` collection; camera, lights and ground in `Stage`.
- The subject faces -Y and stands on Z = 0.
- `CAM_reference` is the camera calibrated against the reference.
- Empties named `LM_<name>` mark the 3D positions of the landmarks in `reference/landmarks.json`.
