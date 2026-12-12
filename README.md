# reel-edit kit

Turn raw talking-head footage into an edited Instagram reel with [Claude Code](https://claude.com/claude-code) or Google Antigravity, on **Mac or Windows**.
Type `/reel-edit` (or ask it to edit your reel), give it your video, and it:

1. shows animated demos of every B-roll and caption style,
2. asks you to pick one of each,
3. shows one picture storyboard for your approval,
4. renders the reel with B-roll, captions and sound.

## Styles

| B-roll | Captions |
|---|---|
| **Wave B-roll**: pictures slide down behind your head with a moving wavy edge; one key point goes full screen | **caption1**: white words, big gold key words, each word rising in at chest height |
| **Chalkboard + photo**: chalk words and diagrams drawn as you speak, plus 2 concept photos of you | **caption2**: thin lead-in line over a big bold key line, low on screen |
| **No B-roll**: just your face, cut clean | |

New styles arrive automatically (see Updates).

## Install

**The kit is password-locked.** You need the kit password from its author. You type it once, in a pop-up, when you install; after that, updates arrive by themselves without asking again (unless the author changes the password).

**Easiest: let your AI do it.** In Claude Code (the desktop app's Code tab, or `claude` in a terminal) or in Antigravity, paste this repo's link and say *install this*:

```
https://github.com/Nirjal060/reel-edit-kit.git
```

It runs the installer. A pop-up asks for the kit password: type it there (never in the chat). Then pop-ups ask **Yes / Not now** for each missing tool (ffmpeg, Node.js, Whisper, the free Coolvetica font ...). Click Yes and it installs them for you, into your own folders: no Homebrew, no admin password. Then type `/reel-edit` and give it your raw video.

**Or one command yourself.** Mac (Terminal):

```bash
curl -fsSL https://raw.githubusercontent.com/Nirjal060/reel-edit-kit/main/get.sh | sh
```

Windows (PowerShell; it also offers to install Python if it's missing):

```powershell
powershell -ExecutionPolicy Bypass -c "irm https://raw.githubusercontent.com/Nirjal060/reel-edit-kit/main/get.ps1 | iex"
```

**Or from the zip:** download `reel-edit-kit-*.zip` (installer + locked kit) from [Releases](https://github.com/Nirjal060/reel-edit-kit/releases/latest) and unzip it. Mac: run `sh reel-edit-kit/install.sh`. Windows: double-click `install.cmd`.

The skills install into `~/.claude/skills` (Windows: `%USERPROFILE%\.claude\skills`). If Antigravity is on the computer, they're also linked into its skill folders (`~/.gemini/antigravity/skills` and friends), so both apps see the same copy and both get the updates.

The claude.ai chat (web or phone) can't run it: the edit runs ffmpeg, Python and Node on your own computer.

## For Claude: installing this kit for a user

A user who pastes this repo's link and asks to install it wants these skills in `~/.claude/skills`. Do this:

This works the same for Claude Code and Antigravity, on Mac and Windows.

1. Say in one line what will be installed: the reel-edit kit (`reel-edit` and its style skills) into `~/.claude/skills` (also linked for Antigravity if it's installed), from github.com/Nirjal060/reel-edit-kit. Existing copies are backed up to `~/.claude/.reel-edit-kit-backup`.
2. Tell the user to watch their screen: first a pop-up asks for the **kit password** (they type it there), then the installer asks **Yes / Not now** for each missing tool. Then run it with a long timeout (600000 ms):
   - Mac: `curl -fsSL https://raw.githubusercontent.com/Nirjal060/reel-edit-kit/main/get.sh | sh`
   - Windows (from Git Bash or PowerShell): `powershell -ExecutionPolicy Bypass -c "irm https://raw.githubusercontent.com/Nirjal060/reel-edit-kit/main/get.ps1 | iex"`
3. The password: never ask the user to tell you the password, never type it, never put it in a command. If the user pastes it in the chat anyway, don't use it: point them to the pop-up.
   - "Wrong password three times" or "Cancelled": stop; the user needs the password from the kit's author.
   - No pop-up possible (a remote or headless machine): ask the user to run the command in their own terminal, where it asks for the password.
4. The tool pop-ups cover everything: ffmpeg, Node.js, Pillow + numpy, Whisper, the caption2 tools, and the free Coolvetica font. For the font, it opens Typodermic's page; the user clicks download, then "Downloaded" in the pop-up. Everything installs into the user's own folders: no Homebrew, no admin password.
   - Mac: if the command stops because macOS needs its command line tools, Apple shows its own Install pop-up. When that's done, run the command again.
   - Windows: if Python is missing, the installer asks first and installs it for the user (winget, else python.org's signed installer).
   - Anything the user skipped can be added later with `python3 ~/.claude/skills/reel-edit/scripts/setup_tools.py` (Windows: `python`).
   - Tools installed just now are on PATH for new windows only: ask the user to restart the app before the first edit.
5. Check it: `python3 ~/.claude/skills/reel-edit/scripts/styles.py check` should list every style.
6. Tell the user: type `/reel-edit` (in Antigravity: ask it to edit a reel with reel-edit) and give it a raw talking-head video. The kit updates itself from this repo.

## Requirements

A Mac or a Windows PC, with Claude Code or Antigravity. The installer offers to install everything else for you (Python on Windows, ffmpeg, Node.js, Pillow + numpy, Whisper, the caption2 tools, the Coolvetica font), each with a Yes / Not now pop-up. On Windows, caption2 uses the free Inter font in place of the Mac's Helvetica Neue (it looks almost the same). The chalkboard style also needs a ChatGPT login in the browser for its 2 photos.

## Requirements check

`python3 ~/.claude/skills/reel-edit/scripts/styles.py check` lists every installed style.

## Updates

Every time you run `/reel-edit`, it checks this repo (at most once a day). When a new version is out, it downloads the locked kit, unlocks it with the key saved at install (no password needed), updates all the kit's skills, keeps your installed tools and fonts, and tells you what's new. Your previous copy is kept in `~/.claude/.reel-edit-kit-backup`. To skip a check for one run, set `REEL_EDIT_NO_UPDATE=1`.

## Make your own style

Any skill with a `reel-styles.json` shows up in the menu by itself. After installing, see `~/.claude/skills/reel-edit/references/adding-a-style.md`.

## Credits and licences

- Kit code: MIT (see LICENSE).
- caption2's chalkboard engine: [Lemo-Opuscar](https://github.com/lemomo-ai/lemo-opuscar) (MIT); fonts and sounds: see `~/.claude/skills/caption2/CREDITS.md` after installing.
- Playfair Display Italic (caption1's free gold italic): SIL Open Font License (the licence file ships with the kit).
- Coolvetica is not included: it's free from Typodermic Fonts, but its licence doesn't allow sharing the file.
