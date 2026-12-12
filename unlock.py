#!/usr/bin/env python3
"""reel-edit kit: unlock and install (or update) the password-locked kit.

    python3 unlock.py install [--file kit.enc] [--no-setup]   ask for the password once, install the kit into ~/.claude/skills
    python3 unlock.py update [--force]           check GitHub and update, using the key saved at install

The skill files are published only inside kit.enc, encrypted with the kit password (PBKDF2-SHA256, 600k rounds;
BLAKE2b keystream; HMAC-SHA256 check). The password is typed into a hidden pop-up (or the terminal); it is never
stored. What is stored, at ~/.claude/.reel-edit-kit-key (readable only by you), is the unlock key derived from it,
so later updates need no password. If the author changes the password, the next update asks again.
Uses only Python's standard library.
"""
import hashlib, hmac, io, json, os, pathlib, re, secrets, shutil, subprocess, sys, tempfile, time, urllib.request, zipfile

REPO = "Nirjal060/reel-edit-kit"
MAGIC = b"RKIT1\n"
ROUNDS = 600_000
HOME = pathlib.Path.home()
SKILLS = HOME / ".claude" / "skills"
KEYFILE = HOME / ".claude" / ".reel-edit-kit-key"
BACKUP = HOME / ".claude" / ".reel-edit-kit-backup"
STAMP = SKILLS / "reel-edit" / ".last-update-check"
KEEP = [".venv", "node_modules", "engine/node_modules", ".installed", "fonts/sans.otf", "fonts/sans.ttf",
        "fonts/serif-italic.otf", "fonts/serif-italic.ttf", ".last-update-check"]
NAME_OK = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
DAY = 20 * 3600


# ---------- crypto ----------
def derive(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ROUNDS, dklen=64)


def _stream(data, ek, nonce):
    out = bytearray()
    for off in range(0, len(data), 1 << 20):                      # 1 MB at a time
        chunk = data[off:off + (1 << 20)]
        first = off // 64
        ks = b"".join(hashlib.blake2b(nonce + (first + i).to_bytes(8, "big"), key=ek, digest_size=64).digest()
                      for i in range((len(chunk) + 63) // 64))[:len(chunk)]
        out += (int.from_bytes(chunk, "big") ^ int.from_bytes(ks, "big")).to_bytes(len(chunk), "big")
    return bytes(out)


def encrypt(data, keys, salt):
    nonce = secrets.token_bytes(16)
    head = MAGIC + salt + nonce
    body = _stream(data, keys[:32], nonce)
    return head + body + hmac.new(keys[32:], head + body, hashlib.sha256).digest()


def salt_of(blob):
    if not blob.startswith(MAGIC):
        raise ValueError("not a reel-edit kit file")
    return blob[len(MAGIC):len(MAGIC) + 16]


def decrypt(blob, keys):
    """Returns the plain bytes, or None if the key (password) is wrong or the file is damaged."""
    n = len(MAGIC)
    head, body, tag = blob[:n + 32], blob[n + 32:-32], blob[-32:]
    if not hmac.compare_digest(hmac.new(keys[32:], head + body, hashlib.sha256).digest(), tag):
        return None
    return _stream(body, keys[:32], head[n + 16:n + 32])


# ---------- asking for the password ----------
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import popup                                                      # same pop-ups on Mac and Windows


def ask_password(again=False):
    text = ("Wrong password. Try again:" if again else
            "This reel-edit kit is locked. Enter the kit password you were given:")
    return popup.password("password", text)


def saved_keys(salt):
    try:
        k = json.loads(KEYFILE.read_text())
        if bytes.fromhex(k["salt"]) == salt:
            return bytes.fromhex(k["keys"])
    except Exception:
        pass


def save_keys(salt, keys):
    KEYFILE.parent.mkdir(parents=True, exist_ok=True)
    KEYFILE.write_text(json.dumps({"salt": salt.hex(), "keys": keys.hex()}))
    KEYFILE.chmod(0o600)                                          # (no effect on Windows; the file is in your own profile)


def unlock(blob):
    salt = salt_of(blob)
    keys = saved_keys(salt)
    if keys:
        plain = decrypt(blob, keys)
        if plain is not None:
            return plain
    for attempt in range(3):
        pw = ask_password(again=attempt > 0)
        if pw is None:
            sys.exit("Cancelled: the kit was not installed.")
        keys = derive(pw, salt)
        plain = decrypt(blob, keys)
        if plain is not None:
            save_keys(salt, keys)
            return plain
    sys.exit("Wrong password three times: the kit was not installed. Ask the kit's author for the password.")


# ---------- installing ----------
def get(url, timeout=120):
    req = urllib.request.Request(url, headers={"User-Agent": "reel-edit-kit"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def vtuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def put_skills(plain_zip):
    """Put every skill from the unlocked zip into ~/.claude/skills, keeping each one's local-only files."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        with zipfile.ZipFile(io.BytesIO(plain_zip)) as z:
            for m in z.namelist():
                if m.startswith("/") or ".." in pathlib.PurePosixPath(m).parts:
                    sys.exit(f"Refused: bad path in the kit: {m}")
            z.extractall(tmp)
        info = json.loads((tmp / "kit-info.json").read_text())
        BACKUP.mkdir(parents=True, exist_ok=True)
        SKILLS.mkdir(parents=True, exist_ok=True)
        mine = SKILLS / "reel-edit" / "kit.json"
        if mine.exists() and json.loads(mine.read_text()).get("author"):
            sys.exit("This machine has the author's copy of the kit; not installing over it.")
        changed = []
        for src in sorted(p for p in (tmp / "skills").iterdir() if p.is_dir() and NAME_OK.match(p.name)):
            dst = SKILLS / src.name
            if dst.exists():
                for rel in KEEP:
                    old = dst / rel
                    if old.exists() and not (src / rel).exists():
                        (src / rel).parent.mkdir(parents=True, exist_ok=True)
                        shutil.move(str(old), str(src / rel))
                bak = BACKUP / src.name
                if bak.exists():
                    shutil.rmtree(bak)
                shutil.move(str(dst), str(bak))
            shutil.move(str(src), str(dst))
            changed.append(src.name)
        (SKILLS / "reel-edit" / "kit.json").write_text(json.dumps(
            {"repo": REPO, "branch": "main", "version": info["version"], "author": False, "locked": True}, indent=2) + "\n")
        STAMP.touch()
        notes = info.get("changelog", "")
    return info["version"], changed, notes


GEMINI_DIRS = [HOME / ".gemini" / "antigravity" / "skills", HOME / ".gemini" / "config" / "skills", HOME / ".gemini" / "skills"]


def link_for_antigravity(names):
    """Antigravity reads skills from ~/.gemini/...: point its folders at the installed skills (only if Antigravity is there)."""
    if not (HOME / ".gemini").exists():
        return []
    made = []
    for d in GEMINI_DIRS:
        d.mkdir(parents=True, exist_ok=True)
        for n in names:
            link, target = d / n, SKILLS / n
            if link.is_symlink() or (link.exists() and _is_junction(link)):
                continue                                          # already points at ~/.claude/skills
            if link.exists():
                continue                                          # a real folder of the user's own: leave it
            try:
                if os.name == "nt":
                    import _winapi
                    _winapi.CreateJunction(str(target), str(link))   # junction: no admin rights needed
                else:
                    link.symlink_to(os.path.relpath(target, d))
                made.append(str(link))
            except OSError:
                shutil.copytree(target, link)                     # last resort: a copy (refreshed at each update)
                (link / ".reel-edit-copy").touch()
                made.append(str(link))
    return made


def _is_junction(p):
    try:
        return os.name == "nt" and bool(os.lstat(p).st_file_attributes & 0x400)   # FILE_ATTRIBUTE_REPARSE_POINT
    except (OSError, AttributeError):
        return False


def refresh_copies(names):
    for d in GEMINI_DIRS:
        for n in names:
            c = d / n
            if (c / ".reel-edit-copy").exists():
                shutil.rmtree(c); shutil.copytree(SKILLS / n, c); (c / ".reel-edit-copy").touch()


def install(path=None):
    blob = pathlib.Path(path).read_bytes() if path else get(f"https://github.com/{REPO}/releases/latest/download/kit.enc")
    version, changed, _ = put_skills(unlock(blob))
    print(f"Installed reel-edit kit {version}: {', '.join(changed)}")
    if link_for_antigravity(changed):
        print("Also available in Antigravity (linked into ~/.gemini/.../skills).")
    setup = SKILLS / "reel-edit" / "scripts" / "setup_tools.py"
    if setup.exists() and "--no-setup" not in sys.argv:
        subprocess.run([sys.executable, str(setup)])
    print("\nDone. In Claude Code (or Antigravity), type /reel-edit or ask to edit a reel, and give it your raw video. It updates itself from GitHub.")


def update(force=False):
    kit_file = SKILLS / "reel-edit" / "kit.json"
    kit = json.loads(kit_file.read_text()) if kit_file.exists() else {}
    if kit.get("author") or os.environ.get("REEL_EDIT_NO_UPDATE"):
        print("reel-edit: update check off (author copy)."); return
    if not kit.get("locked"):
        print("reel-edit: the kit is now password-locked; unlocking the latest version ...")
        force, kit["notes_from"], kit["version"] = True, kit.get("version", "0"), "0"
    if not force and STAMP.exists() and time.time() - STAMP.stat().st_mtime < DAY:
        print(f"reel-edit {kit.get('version')}: checked recently."); return
    old = kit.get("version", "0")
    try:
        latest = get(f"https://raw.githubusercontent.com/{REPO}/main/VERSION", 15).decode().strip()
    except Exception as e:
        print(f"reel-edit: couldn't check for updates ({e.__class__.__name__}); carrying on with {old}."); return
    STAMP.parent.mkdir(parents=True, exist_ok=True); STAMP.touch()
    if vtuple(latest) <= vtuple(old):
        print(f"reel-edit {old}: up to date."); return
    print(f"reel-edit: updating {old} -> {latest} ...")
    try:
        blob = get(f"https://github.com/{REPO}/releases/latest/download/kit.enc")
    except Exception as e:
        print(f"reel-edit: download failed ({e.__class__.__name__}); carrying on with {old}."); return
    version, changed, notes = put_skills(unlock(blob))
    print(f"reel-edit: updated to {version} ({', '.join(changed)}). Previous copies: {BACKUP}")
    link_for_antigravity(changed); refresh_copies(changed)
    if vtuple(version) < vtuple(latest):                          # the release was still uploading: check again next run
        STAMP.unlink(missing_ok=True)
    sect = re.split(r"\n(?=## )", notes)
    new = [x for x in sect if x.startswith("## ") and vtuple(kit.get("notes_from", old)) < vtuple(x.split("\n", 1)[0]) <= vtuple(version)]
    if new:
        print("What's new:\n" + "\n".join(x.strip() for x in new[:3]))
    print("reel-edit: re-read SKILL.md before continuing (it may have changed).")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "install"
    if cmd == "install":
        install(sys.argv[sys.argv.index("--file") + 1] if "--file" in sys.argv else None)
    elif cmd == "update":
        update("--force" in sys.argv)
    else:
        sys.exit(__doc__)
