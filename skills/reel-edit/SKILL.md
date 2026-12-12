---
name: reel-edit
description: The reel-edit kit (password-locked). Use when the user types /reel-edit, gives raw footage and says "edit this reel", or asks to choose B-roll and caption styles. This copy still has to be unlocked.
---

# reel-edit: unlock the kit first

The reel-edit kit is now password-locked, and this copy is not unlocked yet.

1. Run (timeout 600000):
   ```bash
   python3 ~/.claude/skills/reel-edit/scripts/update.py --force
   ```
   (On Windows: `python "%USERPROFILE%\.claude\skills\reel-edit\scripts\update.py" --force`.)
   A password pop-up opens on the user's screen. Tell the user in one line: "Type the kit password in the pop-up."
   Never ask the user to tell you the password, and never type it yourself.
2. If it says "Wrong password three times" or "Cancelled", stop and tell the user to ask the kit's author for the password.
3. If no pop-up can open, ask the user to run that command in their own Terminal, where it asks for the password.
4. When it says "updated to", read `~/.claude/skills/reel-edit/SKILL.md` again (it is the full skill now) and carry on with what the user asked.
