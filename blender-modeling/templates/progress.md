# Modeling progress

Written so the work can resume after a context reset or in a new session.
Update it after meaningful progress, not after every render. When resuming,
open the reference and the latest renders as well: this file is a guide to
them, not a substitute.

## Objective

<!-- The target asset. Style, engine, rig and modular decisions are in model-config.json: point to it, do not repeat them. -->

## Reference

<!-- Paths, plus the observations that drive decisions. Details: reference/analysis.md -->

## Environment

<!-- Blender version, engine and device, anything unusual about this machine. -->

## Current phase

<!-- camera | blockout | primary | secondary | tertiary | materials | lighting | final -->

## Best checkpoint

<!-- checkpoints/NNN-label, and why it is the best so far. -->

## Current implementation

<!-- How each component is constructed (loft, lathe, explicit mesh, modifiers...). -->

## Verified improvements

<!-- Changes confirmed by looking at renders. Say which render showed it. -->

## Outstanding discrepancies

<!-- Ranked, most visible first. Observed problem -> reference feature -> likely cause. -->

## Failed approaches

<!-- What was tried, why it failed, so it is not tried again. -->

## Measurements

<!-- Latest landmark, proportion and silhouette numbers. Mark estimates as estimates. -->

## Next iteration

<!-- The specific changes to attempt next, and how each will be verified. -->

## Commands

```bash
BM={{SKILL}}/scripts
$BM/blender.sh src/main.py                      # rebuild output/model.blend
$BM/blender.sh $BM/render.py --mode comparison --style clay
$BM/blender.sh $BM/render.py --mode multiview
$BM/blender.sh $BM/landmarks.py
$BM/blender.sh $BM/silhouette.py
python3 $BM/checkpoint.py save --label <label> [--best]
```
