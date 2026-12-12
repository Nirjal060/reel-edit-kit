#!/bin/sh
# One-command install of the reel-edit kit (latest version) on a Mac (Windows: see get.ps1):
#   curl -fsSL https://raw.githubusercontent.com/Nirjal060/reel-edit-kit/main/get.sh | sh
# The kit is password-locked: a pop-up (or the terminal) asks for the kit password once.
set -e
REPO="Nirjal060/reel-edit-kit"
if [ "$(uname)" = Darwin ] && ! xcode-select -p >/dev/null 2>&1; then
  xcode-select --install 2>/dev/null || true
  echo "macOS needs its command line tools first (they include Python). Click Install in Apple's pop-up, then run this again."
  exit 1
fi
command -v python3 >/dev/null || { echo "Needs python3."; exit 1; }
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
echo "Downloading reel-edit kit from github.com/$REPO ..."
for f in unlock.py popup.py; do curl -fsSL "https://raw.githubusercontent.com/$REPO/main/$f" -o "$TMP/$f"; done
python3 "$TMP/unlock.py" install "$@"
