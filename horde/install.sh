#!/usr/bin/env bash
# Link this folder into your agents' personal skills as "horde".
#
#   install.sh
#
#   Claude Code   ~/.claude/skills/horde   (or $CLAUDE_CONFIG_DIR/skills/horde)
#   Codex         ~/.agents/skills/horde
#
# Each agent is linked only when it is installed on this machine.
# The links point at this checkout, so `git pull` here updates the skill.
# An existing horde skill is left alone: move it away, then rerun.
set -eu

SRC=$(cd "$(dirname "$0")" && pwd -P)
found=0
status=0

link() { # link <agent name> <skills directory>
  found=1
  dest="$2/horde"
  if [ -e "$dest" ] && [ "$(cd "$dest" && pwd -P)" = "$SRC" ]; then
    echo "$1: already installed: $dest -> $SRC"
    return
  fi
  if [ -e "$dest" ] || [ -L "$dest" ]; then
    echo "install.sh: $dest already exists and is not this checkout. Move it away, then rerun." >&2
    status=1
    return
  fi
  mkdir -p "$2"
  ln -s "$SRC" "$dest"
  echo "$1: installed: $dest -> $SRC"
}

CLAUDE_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
if command -v claude >/dev/null 2>&1 || [ -d "$CLAUDE_DIR" ]; then
  link "Claude Code" "$CLAUDE_DIR/skills"
fi
if command -v codex >/dev/null 2>&1 || [ -d "${CODEX_HOME:-$HOME/.codex}" ]; then
  link "Codex" "$HOME/.agents/skills"
fi

if [ "$found" -eq 0 ]; then
  echo "install.sh: found neither Claude Code nor Codex. Copy this folder into your agent's skills directory by hand." >&2
  exit 1
fi
[ "$status" -eq 0 ] && echo "Restart your agent, then start a T3 Code thread and run /horde (Claude Code) or \$horde (Codex)."
exit "$status"
