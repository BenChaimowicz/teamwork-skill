#!/usr/bin/env bash
# Run a Python script in headless Blender and print only what matters.
#
#   blender.sh [--verbose] <script.py> [script args...]
#   blender.sh --where            print the Blender executable that would be used
#
# Blender is located in this order: $BLENDER, `blender` on PATH, the macOS app
# bundle, then the newest Windows install when running under WSL.
#
# Toolkit scripts write a JSON result to $BMK_RESULT_FILE; that result is the
# only thing printed on success. Other scripts (a project's src/main.py) get
# their own output with Blender's startup noise filtered out. On failure the
# tail of the full log is printed and the log is kept.
set -u

VERBOSE=0
WHERE=0
while [ $# -gt 0 ]; do
  case "$1" in
    -v|--verbose) VERBOSE=1; shift ;;
    --where) WHERE=1; shift ;;
    -h|--help) sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) break ;;
  esac
done

find_blender() {
  local c
  if [ -n "${BLENDER:-}" ]; then printf '%s\n' "$BLENDER"; return 0; fi
  if command -v blender >/dev/null 2>&1; then command -v blender; return 0; fi
  c="/Applications/Blender.app/Contents/MacOS/Blender"
  if [ -x "$c" ]; then printf '%s\n' "$c"; return 0; fi
  if [ -d "/mnt/c/Program Files/Blender Foundation" ]; then
    c=$(ls -d "/mnt/c/Program Files/Blender Foundation"/Blender*/blender.exe 2>/dev/null | sort -V | tail -n 1)
    if [ -n "$c" ]; then printf '%s\n' "$c"; return 0; fi
  fi
  return 1
}

BL=$(find_blender) || {
  echo "blender.sh: Blender not found. Install it or set BLENDER=/path/to/blender" >&2
  exit 127
}
if [ "$WHERE" -eq 1 ]; then printf '%s\n' "$BL"; exit 0; fi

if [ $# -lt 1 ]; then echo "usage: blender.sh [--verbose] <script.py> [args...]" >&2; exit 2; fi
SCRIPT=$1; shift
if [ "${1:-}" = "--" ]; then shift; fi   # tolerate `script.py -- args`
if [ ! -f "$SCRIPT" ]; then echo "blender.sh: script not found: $SCRIPT" >&2; exit 2; fi
SCRIPT_ABS=$(realpath "$SCRIPT")

TMP=$(mktemp -d "${TMPDIR:-/tmp}/bmk.XXXXXX") || exit 1
LOG="$TMP/blender.log"
export BMK_RESULT_FILE="$TMP/result.json"

case "$BL" in
  *.exe)
    # Windows Blender driven from WSL: it needs Windows paths for the script
    # and the result file, and the UNC root to translate any /abs/path argument.
    SCRIPT_ARG=$(wslpath -w "$SCRIPT_ABS")
    BMK_WSL_ROOT=$(wslpath -w /)
    export BMK_WSL_ROOT
    export WSLENV="BMK_RESULT_FILE/p:BMK_WSL_ROOT:${WSLENV:-}"
    ;;
  *) SCRIPT_ARG="$SCRIPT_ABS" ;;
esac

if [ "$VERBOSE" -eq 1 ]; then
  "$BL" --background --factory-startup --python-exit-code 1 --python "$SCRIPT_ARG" -- "$@" 2>&1 | tr -d '\r' | tee "$LOG"
  rc=${PIPESTATUS[0]}
else
  "$BL" --background --factory-startup --python-exit-code 1 --python "$SCRIPT_ARG" -- "$@" >"$LOG" 2>&1
  rc=$?
fi

NOISE='^(Blender [0-9]|Read blend|Fra:|Saved: |Saved "| *Time: |Blender quit|Info: |[0-9][0-9]:[0-9][0-9]\.[0-9]+ |[[:space:]]*$)'

if [ -s "$BMK_RESULT_FILE" ]; then
  cat "$BMK_RESULT_FILE"; echo
elif [ "$rc" -eq 0 ] && [ "$VERBOSE" -eq 0 ]; then
  tr -d '\r' <"$LOG" | grep -v -E "$NOISE" | tail -n 40
fi

if [ "$rc" -ne 0 ] && [ -s "$BMK_RESULT_FILE" ] && ! grep -q '"traceback"' "$BMK_RESULT_FILE"; then
  rm -rf "$TMP"   # the tool explained the failure itself; the log adds nothing
  exit "$rc"
fi
if [ "$rc" -ne 0 ]; then
  {
    echo "--- blender exited with code $rc ---"
    if [ "$VERBOSE" -eq 0 ]; then tr -d '\r' <"$LOG" | grep -v -E '^[[:space:]]*$' | tail -n 30; fi
    echo "--- full log: $LOG ---"
  } >&2
  exit "$rc"
fi
rm -rf "$TMP"
exit 0
