#!/usr/bin/env bash
# Create (or complete) a modeling project from the template.
#
#   new_project.sh <dir>
#
# Existing files are never overwritten, so it is safe to run inside a folder
# that already holds references or source.
set -eu
if [ $# -ne 1 ]; then echo "usage: new_project.sh <dir>" >&2; exit 2; fi
SKILL=$(cd "$(dirname "$0")/.." && pwd)
DEST=$1
mkdir -p "$DEST"
DEST=$(cd "$DEST" && pwd)
for d in reference/crops src/components renders/latest renders/history checkpoints output; do
  mkdir -p "$DEST/$d"
done
( cd "$SKILL/templates/project" && find . -type f ! -name '__pycache__' ! -name '*.pyc' -print ) | while IFS= read -r f; do
  f=${f#./}
  if [ ! -e "$DEST/$f" ]; then
    mkdir -p "$(dirname "$DEST/$f")"
    sed "s|{{SKILL}}|$SKILL|g" "$SKILL/templates/project/$f" > "$DEST/$f"
    echo "created  $f"
  else
    echo "kept     $f"
  fi
done
if [ ! -e "$DEST/progress.md" ]; then
  sed "s|{{SKILL}}|$SKILL|g" "$SKILL/templates/progress.md" > "$DEST/progress.md"
  echo "created  progress.md"
else
  echo "kept     progress.md"
fi
echo "project ready: $DEST"
