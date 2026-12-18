#!/usr/bin/env bash
# Create (or complete) a modeling project from the template.
#
#   new_project.sh <dir>                       one model
#   new_project.sh <dir> --modular --variant A [--variant B]
#                                              several variants of one shared source
#   new_project.sh <dir> --variant C           add a variant to a modular project
#   new_project.sh <dir> --rig                 also add the rig starter (new or existing project)
#   new_project.sh <dir> --rig --skeleton S    ... as the rig of skeleton S, for a project with several:
#                                              src/rig_S.py, rig/S/poses.json, and S in model-config.json
#
# Existing files are never overwritten, so it is safe to run inside a folder
# that already holds references or source. An existing single-model project is
# not turned into a modular one: references/modular-characters.md has the steps.
set -eu
usage() { echo "usage: new_project.sh <dir> [--modular] [--variant NAME]... [--rig [--skeleton NAME]]" >&2; exit 2; }
RIG=0
SKELETON=
MODULAR=0
DEST=
VARIANTS=
while [ $# -gt 0 ]; do
  case "$1" in
    --rig) RIG=1 ;;
    --modular) MODULAR=1 ;;
    --variant) [ $# -ge 2 ] || usage; VARIANTS="$VARIANTS $2"; shift ;;
    --variant=*) VARIANTS="$VARIANTS ${1#--variant=}" ;;
    --skeleton) [ $# -ge 2 ] || usage; SKELETON=$2; shift ;;
    --skeleton=*) SKELETON=${1#--skeleton=} ;;
    -*) usage ;;
    *) [ -z "$DEST" ] || usage; DEST=$1 ;;
  esac
  shift
done
[ -n "$DEST" ] || usage
for v in $VARIANTS; do
  case "$v" in
    *[!A-Za-z0-9_-]*) echo "new_project.sh: variant names use letters, digits, - and _ only: $v" >&2; exit 2 ;;
  esac
done
case "$SKELETON" in
  *[!A-Za-z0-9_]*) echo "new_project.sh: a skeleton that names a rig module uses letters, digits and _ only: $SKELETON" >&2; exit 2 ;;
esac
if [ -n "$SKELETON" ] && [ "$RIG" = 0 ]; then echo "new_project.sh: --skeleton goes with --rig" >&2; exit 2; fi
SKILL=$(cd "$(dirname "$0")/.." && pwd)
mkdir -p "$DEST"
DEST=$(cd "$DEST" && pwd)

# place <template file> <path in the project>: copy unless it exists
place() {
  if [ ! -e "$DEST/$2" ]; then
    mkdir -p "$(dirname "$DEST/$2")"
    sed "s|{{SKILL}}|$SKILL|g" "$1" > "$DEST/$2"
    echo "created  $2"
  else
    echo "kept     $2"
  fi
}
config() { ( cd "$DEST" && python3 "$SKILL/scripts/model_config.py" "$@" ); }

# Is the project modular already? (model-config.json, if it has one)
WAS_MODULAR=0
if [ -e "$DEST/model-config.json" ] && config | grep -q '"enabled": true'; then WAS_MODULAR=1; fi
if [ "$MODULAR" = 1 ] && [ "$WAS_MODULAR" = 0 ] && [ -e "$DEST/src/main.py" ]; then
  echo "new_project.sh: $DEST is already a single-model project; converting it by hand is described in" >&2
  echo "  $SKILL/references/modular-characters.md" >&2
  exit 2
fi
if [ "$WAS_MODULAR" = 1 ]; then MODULAR=1; fi
if [ -n "$VARIANTS" ] && [ "$MODULAR" = 0 ]; then
  echo "new_project.sh: --variant needs a modular project: add --modular for a new one" >&2
  exit 2
fi

if [ "$MODULAR" = 1 ]; then
  mkdir -p "$DEST/src/components" "$DEST/checkpoints" "$DEST/variants"
  # the modular flavour of the files that differ goes down first, so the base template keeps them
  ( cd "$SKILL/templates/modular" && find src -type f ! -name '*.pyc' -print ) | while IFS= read -r f; do
    place "$SKILL/templates/modular/$f" "$f"
  done
  place "$SKILL/templates/modular/README.md" "README.md"
  ( cd "$SKILL/templates/project" && find src -type f ! -name '*.pyc' -print ) | while IFS= read -r f; do
    place "$SKILL/templates/project/$f" "$f"
  done
  for v in $VARIANTS; do
    for d in reference/crops renders/latest renders/history output; do mkdir -p "$DEST/variants/$v/$d"; done
    place "$SKILL/templates/modular/variant.py" "variants/$v/variant.py"
    ( cd "$SKILL/templates/project" && find reference -type f -print ) | while IFS= read -r f; do
      place "$SKILL/templates/project/$f" "variants/$v/$f"
    done
    place "$SKILL/templates/progress.md" "variants/$v/progress.md"
  done
else
  for d in reference/crops src/components renders/latest renders/history checkpoints output; do
    mkdir -p "$DEST/$d"
  done
  ( cd "$SKILL/templates/project" && find . -type f ! -name '__pycache__' ! -name '*.pyc' -print ) | while IFS= read -r f; do
    f=${f#./}
    place "$SKILL/templates/project/$f" "$f"
  done
  place "$SKILL/templates/progress.md" "progress.md"
fi

if [ ! -e "$DEST/model-config.json" ]; then
  if [ "$MODULAR" = 1 ]; then config --init --set modular.enabled=true > /dev/null
  else config --init > /dev/null; fi
  echo "created  model-config.json"
else
  echo "kept     model-config.json"
fi

if [ "$RIG" = 1 ] && [ -n "$SKELETON" ]; then
  place "$SKILL/templates/rig/rig_utils.py" "src/rig_utils.py"
  place "$SKILL/templates/rig/rig.py" "src/rig_$SKELETON.py"
  place "$SKILL/templates/rig/poses.example.json" "rig/$SKELETON/poses.json"
  if config --add-skeleton "$SKELETON" > /dev/null 2>&1; then   # fails when the entry is there already
    echo "added    skeleton $SKELETON to model-config.json"
  fi
  if ! grep -q "rig_" "$DEST/src/main.py"; then
    echo "next: in src/main.py build the rig of the variant's skeleton after materials.apply():"
    echo "        importlib.import_module(\"rig_\" + VARIANT.skeleton).build(subject)"
  fi
elif [ "$RIG" = 1 ]; then
  mkdir -p "$DEST/rig"
  for pair in "rig_utils.py:src/rig_utils.py" "rig.py:src/rig.py" "poses.example.json:rig/poses.json"; do
    place "$SKILL/templates/rig/${pair%%:*}" "${pair#*:}"
  done
  if ! grep -q "rig.build" "$DEST/src/main.py"; then
    echo "next: in src/main.py add 'import rig' and call 'rig.build(subject)' after materials.apply()"
  fi
fi
echo "next: ask the user about each undecided value in model-config.json (python3 $SKILL/scripts/model_config.py)"
echo "project ready: $DEST"
