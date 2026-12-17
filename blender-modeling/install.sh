#!/usr/bin/env bash
# Link this folder into Claude Code's personal skills as "blender-modeling".
#
#   install.sh
#
# The link points at this checkout, so `git pull` here updates the skill.
# An existing blender-modeling skill is left alone: move it away, then rerun.
set -eu

SRC=$(cd "$(dirname "$0")" && pwd -P)
SKILLS="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills"
DEST="$SKILLS/blender-modeling"

if [ -e "$DEST" ] && [ "$(cd "$DEST" && pwd -P)" = "$SRC" ]; then
  echo "blender-modeling is already installed: $DEST -> $SRC"
  exit 0
fi
if [ -e "$DEST" ] || [ -L "$DEST" ]; then
  echo "install.sh: $DEST already exists and is not this checkout. Move it away, then rerun." >&2
  exit 1
fi

mkdir -p "$SKILLS"
ln -s "$SRC" "$DEST"
echo "Installed: $DEST -> $SRC"
echo "Restart Claude Code. Check the toolkit with: python3 $DEST/scripts/selftest.py"
