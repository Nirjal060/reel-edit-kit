#!/usr/bin/env python3
"""Publish the password-locked reel-edit kit from this machine's skills to GitHub.

    python3 tools/publish.py -m "Added neon captions"     # build, check, encrypt, bump version, commit, push, release
    python3 tools/publish.py --dry-run                     # build + check + show what would change, publish nothing
    python3 tools/publish.py --major -m "..."              # force a major version
    python3 tools/publish.py --set-password                # set or change the kit password (asks for it, hidden)

What it builds: ~/.claude/skills/reel-edit + every skill there that holds a reel-styles.json, into build/skills
(never committed). Patterns in private-files.txt are left out; scrub.txt rewrites private names; publishing stops
if a word from private-words.txt is still there, if a font sits outside a fonts/free folder, or anything looks
like a key.
What goes public: only kit.enc (the skills, encrypted with the kit password) as a release file, plus the
installer (unlock.py, get.sh, install.sh) and a small skills/reel-edit stub that moves 1.0.x copies to the lock.
The password itself is never stored: ~/.config/reel-edit-kit/key.json keeps the key derived from it (chmod 600).
Changing the password makes every installed copy ask for the new one at its next update.
Version: new style -> minor bump (1.2.0 -> 1.3.0); other changes -> patch (1.2.0 -> 1.2.1).
"""
import argparse, datetime, getpass, hashlib, io, json, os, pathlib, re, secrets, shutil, subprocess, sys, zipfile

REPO = pathlib.Path(__file__).resolve().parent.parent
SKILLS = pathlib.Path.home() / ".claude" / "skills"
BUILD = REPO / "build"
OUT = BUILD / "skills"
KEYCONF = pathlib.Path.home() / ".config" / "reel-edit-kit" / "key.json"
UNLOCK = SKILLS / "reel-edit" / "scripts" / "unlock.py"
GH = shutil.which("gh") or str(pathlib.Path.home() / ".local/bin/gh")
SECRETS = re.compile(r"(ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY)")
FONT_EXT = {".otf", ".ttf", ".woff", ".woff2"}
MAX_MB = 50
COAUTHOR = "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"

sys.path.insert(0, str(UNLOCK.parent))
import unlock as lock                                     # the same code that installed copies use to unlock


def run(*cmd, check=True, cwd=REPO, capture=True):
    r = subprocess.run(cmd, cwd=cwd, text=True, capture_output=capture)
    if check and r.returncode:
        sys.exit(f"failed: {' '.join(map(str, cmd))}\n{r.stdout}{r.stderr}")
    return r.stdout.strip() if capture else ""


def lines(name):
    p = REPO / name
    return [l.strip() for l in p.read_text().splitlines() if l.strip() and not l.startswith("#")] if p.exists() else []


def vtuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def style_ids(root):
    ids = {}
    for f in list(root.glob("*/reel-styles.json")) + list(root.glob("*/styles/*/reel-styles.json")):
        try:
            for s in json.loads(f.read_text()).get("styles", []):
                ids[s["id"]] = s.get("label", s["id"])
        except Exception:
            pass
    return ids


def text_files(root):
    for p in root.rglob("*"):
        if p.is_file() and p.stat().st_size < 2_000_000:
            try:
                yield p, p.read_text()
            except (UnicodeDecodeError, ValueError):
                pass


def set_password():
    if sys.stdin.isatty():
        pw = getpass.getpass("New kit password: ")
        if getpass.getpass("Again: ") != pw:
            sys.exit("The two didn't match; nothing changed.")
    else:
        pw = sys.stdin.read().rstrip("\n")
    if len(pw) < 6:
        sys.exit("Use at least 6 characters.")
    salt = secrets.token_bytes(16)
    KEYCONF.parent.mkdir(parents=True, exist_ok=True)
    KEYCONF.write_text(json.dumps({"salt": salt.hex(), "keys": lock.derive(pw, salt).hex()}))
    KEYCONF.chmod(0o600)
    print(f"Kit password set (key saved to {KEYCONF}; the password itself is not stored).")


def tree_hash(root):
    h = hashlib.sha256()
    for p in sorted(x for x in root.rglob("*") if x.is_file()):
        h.update(str(p.relative_to(root)).encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()


def kit_zip(version, changelog):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(x for x in OUT.rglob("*") if x.is_file()):
            z.write(p, "skills/" + str(p.relative_to(OUT)))
        z.writestr("kit-info.json", json.dumps({"version": version, "changelog": changelog}))
    return buf.getvalue()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-m", "--message", default="")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--major", action="store_true")
    ap.add_argument("--set-password", action="store_true")
    a = ap.parse_args()
    if a.set_password:
        set_password(); return
    if not KEYCONF.exists():
        sys.exit("No kit password set yet: run  python3 tools/publish.py --set-password")
    key = json.loads(KEYCONF.read_text())
    salt, keys = bytes.fromhex(key["salt"]), bytes.fromhex(key["keys"])

    # 1. build: reel-edit + every style skill
    names = ["reel-edit"] + sorted(p.parent.name for p in SKILLS.glob("*/reel-styles.json") if p.parent.name != "reel-edit")
    before_ids = style_ids(OUT)
    OUT.mkdir(parents=True, exist_ok=True)
    excludes = sum([["--exclude", pat] for pat in lines("private-files.txt")], [])
    for n in names:
        run("rsync", "-a", "--delete", *excludes, f"{SKILLS / n}/", f"{OUT / n}/")
    for gone in [p for p in OUT.iterdir() if p.is_dir() and p.name not in names]:
        print(f"removing {gone.name} (no longer a style skill on this machine)"); shutil.rmtree(gone)
    (OUT / "reel-edit" / "kit.json").unlink(missing_ok=True)          # each install writes its own

    # 2. scrub private names in the built copy
    pairs = [l.split(" => ", 1) for l in lines("scrub.txt") if " => " in l]
    for p, txt in text_files(OUT):
        new = txt
        for old, rep in pairs:
            new = new.replace(old, rep)
        if new != txt:
            p.write_text(new)

    # 3. checks (the kit is locked, but the people with the password still get it)
    problems = []
    words = [w.lower() for w in lines("private-words.txt")]
    public = [REPO / f for f in ("README.md", "CLAUDE.md", "AGENTS.md", "get.sh", "get.ps1", "install.sh", "install.cmd", "unlock.py", "popup.py")] + list((REPO / "skills").rglob("*"))
    for p, txt in list(text_files(OUT)) + [(p, p.read_text()) for p in public if p.is_file()]:
        low = txt.lower()
        problems += [f"private word '{w}' in {p.relative_to(REPO)}" for w in words if w in low]
        if SECRETS.search(txt):
            problems.append(f"something like a key or token in {p.relative_to(REPO)}")
    for p in OUT.rglob("*"):
        if p.is_file() and p.suffix.lower() in FONT_EXT and "free" not in p.parts:
            problems.append(f"font outside a fonts/free folder (licence?): {p.relative_to(REPO)}")
        if p.is_file() and p.stat().st_size > MAX_MB * 1e6:
            problems.append(f"file over {MAX_MB} MB: {p.relative_to(REPO)}")
    chk = subprocess.run([sys.executable, str(OUT / "reel-edit/scripts/styles.py"), "check"], text=True, capture_output=True,
                         env=dict(os.environ, REEL_SKILLS_DIR=str(OUT), HOME="/nonexistent"))
    print(chk.stdout.strip())
    if chk.returncode:
        problems.append("style check failed:\n" + chk.stderr.strip())
    if problems:
        sys.exit("NOT PUBLISHED. Fix these first (or add a replacement to scrub.txt):\n- " + "\n- ".join(problems))

    # 4. public files that travel with the lock: the installer and the 1.0.x bridge stub
    for f in ("unlock.py", "popup.py"):
        shutil.copy2(UNLOCK.parent / f, REPO / f)
    stub = REPO / "skills" / "reel-edit" / "scripts"
    stub.mkdir(parents=True, exist_ok=True)
    for f in ("unlock.py", "popup.py", "update.py"):
        shutil.copy2(UNLOCK.parent / f, stub / f)

    # 5. version
    after_ids = style_ids(OUT)
    added = [after_ids[i] for i in after_ids if i not in before_ids]
    removed = [before_ids[i] for i in before_ids if i not in after_ids]
    digest = tree_hash(OUT) + key["salt"]
    last = BUILD / "last-published.sha"
    run("git", "add", "-A")
    public_changed = run("git", "diff", "--cached", "--name-only").splitlines()
    if last.exists() and last.read_text() == digest and not public_changed:
        print("Nothing changed since the last publish."); return
    old = (REPO / "VERSION").read_text().strip()
    M, m, p = vtuple(old)
    new = f"{M + 1}.0.0" if a.major else f"{M}.{m + 1}.0" if (added or removed) else f"{M}.{m}.{p + 1}"
    prev = BUILD / "last-published"
    touched = sorted(n for n in names if not (prev / n).exists() or tree_hash(prev / n) != tree_hash(OUT / n))

    entry = [f"## {new} ({datetime.date.today().isoformat()})"]
    if a.message: entry.append(f"- {a.message}")
    if added: entry.append(f"- New styles: {', '.join(added)}")
    if removed: entry.append(f"- Removed styles: {', '.join(removed)}")
    if touched: entry.append(f"- Updated: {', '.join(touched)}")
    print("\n".join(entry))
    if a.dry_run:
        run("git", "reset", "-q", check=False)
        print(f"\n(dry run: would publish {new}, nothing committed)"); return

    cl = REPO / "CHANGELOG.md"
    body = cl.read_text().split("\n", 2)[2] if cl.exists() else ""
    changelog = "# Changelog\n\n" + "\n".join(entry) + "\n\n" + body

    # 6. encrypt, and check that it unlocks
    (REPO / "dist").mkdir(exist_ok=True)
    plain = kit_zip(new, changelog)
    enc = lock.encrypt(plain, keys, salt)
    assert lock.decrypt(enc, keys) == plain and lock.decrypt(enc, secrets.token_bytes(64)) is None
    encf = REPO / "dist" / "kit.enc"
    encf.write_bytes(enc)
    share = REPO / "dist" / f"reel-edit-kit-{new}.zip"            # the zip to share: installer + locked kit
    with zipfile.ZipFile(share, "w", zipfile.ZIP_DEFLATED) as z:
        for f in ("install.sh", "install.cmd", "get.ps1", "unlock.py", "popup.py", "README.md", "LICENSE"):
            z.write(REPO / f, f"reel-edit-kit/{f}")
        z.write(encf, "reel-edit-kit/kit.enc")

    # 7. release first (so the new VERSION never points at an older kit.enc), then push VERSION
    (REPO / "VERSION").write_text(new + "\n")
    cl.write_text(changelog)
    run("git", "add", "-A")
    run("git", "commit", "-q", "-m", f"reel-edit kit {new}" + (f": {a.message}" if a.message else "") + f"\n\n{COAUTHOR}")
    sha = run("git", "rev-parse", "HEAD")
    run("git", "push", "-q", "origin", f"{sha}:refs/heads/release-staging", "--force", capture=False)
    run(GH, "release", "create", f"v{new}", str(encf), str(share), "--target", sha,
        "--title", f"reel-edit kit {new}", "--notes", ("\n".join(entry[1:]) or "Update") + "\n\nInstall: see the README. You need the kit password.")
    run("git", "push", "-q", "-u", "origin", "main", capture=False)
    run("git", "push", "-q", "origin", "--delete", "release-staging", check=False)

    last.write_text(digest)
    if prev.exists():
        shutil.rmtree(prev)
    shutil.copytree(OUT, prev)
    mine = SKILLS / "reel-edit" / "kit.json"                      # keep the author's own label in step
    if mine.exists():
        k = json.loads(mine.read_text()); k.update(version=new, author=True)
        mine.write_text(json.dumps(k, indent=2) + "\n")
    slug = lock.REPO
    print(f"\nPublished {new} (locked): https://github.com/{slug}\nZip to share: {share}\nRelease: https://github.com/{slug}/releases/latest")


if __name__ == "__main__":
    main()
