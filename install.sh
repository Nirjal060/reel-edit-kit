#!/bin/sh
# Install the reel-edit kit into Claude Code (~/.claude/skills). Run from the unzipped folder:
#   sh install.sh
# The kit is password-locked: a pop-up (or the terminal) asks for the kit password once. Then it asks
# Yes / Not now for each missing tool: ffmpeg, Node.js, Pillow, Whisper, caption2 tools, Coolvetica.
# Safe to run again: your previous copies go to ~/.claude/.reel-edit-kit-backup, installed tools and your fonts are kept.
set -e
cd "$(dirname "$0")"
if [ "$(uname)" = Darwin ] && ! xcode-select -p >/dev/null 2>&1; then
  xcode-select --install 2>/dev/null || true
  echo "macOS needs its command line tools first (they include Python). Click Install in Apple's pop-up, then run this again."
  exit 1
fi
command -v python3 >/dev/null || { echo "Needs python3."; exit 1; }
if [ -f kit.enc ]; then python3 unlock.py install --file kit.enc "$@"; else python3 unlock.py install "$@"; fi
