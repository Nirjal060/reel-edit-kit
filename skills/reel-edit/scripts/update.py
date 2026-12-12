#!/usr/bin/env python3
"""Keep the reel-edit kit up to date from GitHub (reel-edit runs this at the start of every edit).

Checks at most once a day (--force to check now). The kit is password-locked: updates arrive as kit.enc and are
unlocked with the key saved at install, so no password is asked again unless the author changes it.
"author": true in kit.json (the person who publishes the kit) turns updating off. REEL_EDIT_NO_UPDATE=1 for one run.
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from unlock import update

if __name__ == "__main__":
    update("--force" in sys.argv)
