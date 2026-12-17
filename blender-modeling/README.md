# blender-modeling

A [Claude Code](https://claude.com/claude-code) skill: model in Blender through headless Blender Python. Claude builds the model from source, renders it, opens the render, compares it with the reference image, measures the difference, and repeats. The skill bundles the tools for that loop: renders in a dozen modes, reference crops with a pixel grid, landmark and silhouette error, pixel-to-3D placement, mesh inspection, checkpoints and export.

It shares this repository with the teamwork skill but is independent of it. Neither needs the other.

## Requirements

- Blender. Written and tested with Blender 5.2 LTS; other versions are untested. `scripts/blender.sh` looks for it in `$BLENDER`, then `blender` on `PATH`, then the macOS app bundle, then a Windows install seen from WSL.
- A shell with `bash`: Linux, macOS, or Windows through WSL. Tested only on WSL2 driving Windows Blender.
- Python 3 for `checkpoint.py` and `selftest.py`. Nothing to `pip install`: image work runs in Blender's own Python.
- A Claude Code session that can open images. The skill depends on Claude looking at every render.

## Install

If you already have the teamwork skill, this folder is inside it after a pull. Claude Code does not load a skill nested in another skill's folder, so link it:

```bash
git -C ~/.claude/skills/teamwork pull
~/.claude/skills/teamwork/blender-modeling/install.sh
```

Without the teamwork skill, clone the repository anywhere and run the same script:

```bash
git clone https://github.com/BenChaimowicz/teamwork-skill.git ~/teamwork-skill
~/teamwork-skill/blender-modeling/install.sh
```

`install.sh` links this folder to `~/.claude/skills/blender-modeling`. It leaves an existing `blender-modeling` skill alone and says so. Restart Claude Code afterwards.

## Check

```bash
python3 ~/.claude/skills/blender-modeling/scripts/selftest.py
```

It runs every tool against a throwaway project and takes a few minutes. The last line should read `0 failed`.

## Use

Ask for a model: "model this character from the attached image", "block out a low-poly cabin", "this model looks off, fix it". Claude loads the skill on its own, or invoke it with `/blender-modeling`.

## Update

```bash
git -C ~/.claude/skills/teamwork pull     # or the folder you cloned into
```

The link follows the checkout, so there is nothing to reinstall.

## What has been tried

The workflow and the tools are general. The recipes with tried starting values come from one real run: a low-poly, flat-shaded character matched to a single front-view image. Hard-surface models, smooth or realistic characters, and texture-based materials have guidance but no tried recipes yet.
