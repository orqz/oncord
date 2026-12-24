# SPDX-License-Identifier: GPL-3.0-or-later
"""One click updates for a git checkout, on Linux (core/updater.py calls apply()).

It never loses anyone's work: it only moves a branch without changed files, forward to the release's commit, or from one
published commit to another. Otherwise it raises Refused before anything changes.

The new version is set up beside the checkout first. The change itself is noted in NOTE, so that one that was cut short is
undone, by the launcher: python3 core/git_update.py FOLDER, run from that new copy.
"""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import updater

URL = f"https://github.com/{updater.REPO}.git"
OURS = re.compile(
    r"(?:\w+://)?(?:[^/@]+@)?(?:www\.|ssh\.)?github\.com(?::\d+)?[:/]+" + re.escape(updater.REPO) + r"(?:\.git)?/*",
    re.I,
)
NOTE = "git-update.json"
# refs of our own: the commit the last update installed, and the one from before it
INSTALLED, BEFORE = "refs/oncord/installed", "refs/oncord/before"
MOVED = "The branch moved meanwhile, so nothing was changed"


class Refused(Exception):
    """Nothing was changed. The text says why and what to do."""


# No hooks, no questions, nothing in the background.
_CONFIG = {
    "core.hooksPath": "/dev/null",
    "core.fsmonitor": "false",
    "core.askPass": "",
    "credential.helper": "",
    "gc.auto": "0",
    "maintenance.auto": "false",
    "submodule.recurse": "false",
    "http.lowSpeedLimit": "1000",
    "http.lowSpeedTime": "30",
}


def _run(root, args, config, timeout, lock):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "SSH_ASKPASS"}
    env.update(GIT_TERMINAL_PROMPT="0", GIT_SSH_COMMAND="ssh -oBatchMode=yes", LC_ALL="C")
    env["GIT_CEILING_DIRECTORIES"] = str(root.parent)  # not a repository around this one
    options = [part for key, value in config.items() for part in ("-c", f"{key}={value}")]
    return subprocess.run(
        ["git", "-C", str(root), *options, *args],
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=timeout,
        start_new_session=True,  # no terminal to ask in, and it finishes when the proxy is stopped
        pass_fds=[lock.fileno()] if lock else [],
    )


def _git(root, *args, timeout=120, lock=None):
    """Its output, as bytes. CalledProcessError if it fails."""
    config = dict(_CONFIG)
    if args[0] in ("fetch", "read-tree", "update-ref"):  # hooks can be in the configuration too
        for line in _run(
            root, ["config", "--name-only", "--get-regexp", r"^hook\..*\.event$"], {}, 10, None
        ).stdout.split(b"\n"):
            if line:
                config[os.fsdecode(line)] = ""
    r = _run(root, args, config, timeout, lock)
    if r.returncode:
        raise subprocess.CalledProcessError(r.returncode, ["git", *args], r.stdout, r.stderr)
    return r.stdout


def _line(root, *args):
    """What git answers in one line, or None."""
    try:
        return os.fsdecode(_git(root, *args)).rstrip("\n")
    except subprocess.CalledProcessError:
        return None


def _paths(root, *args):
    return [os.fsdecode(p) for p in _git(root, *args).split(b"\0") if p]


def published():
    """{version: commit} of the tags on GitHub, without its API."""
    with updater._get(f"{URL}/info/refs?service=git-upload-pack") as r:
        text = r.read().decode("utf-8", "replace")
    found = {}
    for commit, version, peeled in re.findall(r"([0-9a-f]{40}) refs/tags/v([\w.-]+?)(\^\{\})?\n", text):
        if peeled or version not in found:
            found[version] = commit
    return found


def _contains(root, commit, other):
    """Is `other` in the history of `commit`? False if this checkout doesn't have it."""
    return _line(root, "merge-base", "--is-ancestor", other, commit) is not None


def _installed(root):
    return _line(root, "rev-parse", "-q", "--verify", INSTALLED)


def is_new(root, version):
    """Is this release something else than what is checked out? A beta's VERSION is that of the coming release, so with
    the same number only the commits tell. An older release is only for leaving a beta that an update brought."""
    if updater.newer(updater.current_version(), re.sub("-.*", "", version)):
        return _installed(root) is not None and _installed(root) == _line(root, "rev-parse", "HEAD")
    tags = published()
    commit, head = tags.get(version), _line(root, "rev-parse", "HEAD")
    if not commit or _contains(root, "HEAD", commit):
        return False
    if _line(root, "rev-parse", "--is-shallow-repository") == "true":
        # HEAD may well have it in the history that isn't here, unless it's a version of its own
        return head in (_installed(root), *tags.values())
    return True


def _look(root):
    """(branch, commit) of a checkout that can be changed."""
    if not shutil.which("git"):
        raise Refused("git isn't installed. Install it, then try again")
    top = _line(root, "rev-parse", "--show-toplevel")
    head = _line(root, "rev-parse", "--verify", "HEAD^{commit}")
    if not top or not head or Path(top).resolve() != Path(root).resolve():
        raise Refused("git can't read oncord's folder. Run git status there to see why")
    for name in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply", "index.lock"):
        if (root / _line(root, "rev-parse", "--git-path", name)).exists():
            raise Refused("git isn't finished with something there. Run git status to see what")
    branch = _line(root, "symbolic-ref", "-q", "HEAD")
    if not branch:
        raise Refused("No branch is checked out. Run git switch main, then try again")
    remote = _line(root, "config", f"branch.{branch.removeprefix('refs/heads/')}.remote")
    if not remote or remote == ".":
        remote = "origin"
    if not OURS.fullmatch(_line(root, "remote", "get-url", remote) or ""):
        raise Refused("This copy is from a fork. Update it with git")
    changed = [p[3:] for p in _paths(root, "status", "--porcelain", "-z", "--no-renames", "--untracked-files=no")]
    # files git was told not to look at; an "S" that isn't there is only left out (sparse checkout)
    changed += [
        p[2:]
        for p in _paths(root, "ls-files", "-v", "-z")
        if p[0].islower() or p[0] == "S" and os.path.lexists(root / p[2:])
    ]
    if changed:
        more = f" and {len(changed) - 1} more" if len(changed) > 1 else ""
        raise Refused(f"You changed {changed[0]}{more}. Commit or undo that, then try again")
    return branch, head


def _in_the_way(root, old, new):
    """The first file of yours that the new version would replace, ignored ones too."""
    for path in _paths(root, "diff", "--name-only", "--no-renames", "--diff-filter=A", "-z", old, new):
        parts = [root / path, *(root / path).parents][: len(Path(path).parts)]
        for p in parts:
            blocks = os.path.lexists(p) if p == parts[0] else p.is_symlink() or p.is_file()
            if blocks and not _paths(root, "ls-files", "-z", "--", str(p.relative_to(root))):
                return str(p.relative_to(root))
    return None


def _fetch(root, version, commit, lock):
    if _line(root, "cat-file", "-e", commit + "^{commit}") is None:
        try:
            _git(
                root,
                "fetch",
                "--no-tags",
                "--no-write-fetch-head",
                URL,
                f"refs/tags/v{version}",
                timeout=600,
                lock=lock,
            )
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            updater._log("git fetch: %s", _why(e))
            raise Refused("The download didn't work. Check your internet connection, then try again") from e
    # git checks what it gets against its names, so this commit is the published one
    says = _line(root, "show", f"{commit}:VERSION")
    beta = updater.BETA.fullmatch(version)
    if says is None or says.strip() != (beta[1] if beta else version):
        raise Refused(f"What GitHub sent isn't v{version}. Try again later")


def _why(e):
    text = os.fsdecode(getattr(e, "stderr", None) or b"").strip()
    return text[-600:] or str(e)


def _install_sh(folder, *options, lock):
    subprocess.run(
        ["bash", str(folder / "install.sh"), *options],
        cwd=folder,
        check=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        timeout=600,
        pass_fds=[lock.fileno()],
    )


def _prepare(root, work, commit, lock):
    """The whole new version in work/oncord, with its packages and its library."""
    work.mkdir()
    new = work / "oncord"
    _git(root, "archive", "--format=tar", "--prefix=oncord/", "-o", str(work / "oncord.tar"), commit, lock=lock)
    updater._unpack(work / "oncord.tar", work)
    try:
        _install_sh(new, "--prepare", str(root), lock=lock)
    except subprocess.CalledProcessError as e:
        updater._log("install.sh --prepare: %s", _why(e))
        said = re.search(r"^oncord: (install .+)$", _why(e), re.M)  # a missing compiler, for example
        if said:
            raise Refused(f"{said[1][0].upper()}{said[1][1:]}, then try again") from e
        raise
    return new


def _is_the_installed_one(root):
    """Do `oncord` and the app entry open this checkout? Then install.sh keeps them up to date. Otherwise they
    belong to another oncord."""
    bin_ = Path(os.environ.get("XDG_BIN_HOME") or Path.home() / ".local/bin")
    return (bin_ / "oncord").resolve() == root / "oncord"


def _move(root, old, new, lock):
    """Files, index and branch from one commit to the other. git refuses if a file differs from `old`, or the
    branch isn't there any more."""
    _git(root, "read-tree", "-m", "-u", old, new, lock=lock)
    _git(root, "update-ref", "-m", "oncord: update", "HEAD", new, old, lock=lock)


def _swap_venv(root, new, work):
    if os.path.lexists(root / ".venv"):
        updater.swap(root / ".venv", new / ".venv", work / "venv")
    else:
        (new / ".venv").rename(root / ".venv")


def apply(version):
    """Update the checkout to this release. Refused, or another exception: it is as it was."""
    root, work = updater.ROOT, updater._work_folder()
    try:
        tags = published()
        commit = tags[version]
    except (OSError, KeyError) as e:
        raise Refused("GitHub couldn't be reached. Check your internet connection, then try again") from e
    with updater._update_lock() as lock:
        undo(root, work, lock)
        shutil.rmtree(work, ignore_errors=True)
        _look(root)
        _fetch(root, version, commit, lock)
        if not is_new(root, version) and _contains(root, "HEAD", commit):
            return  # another update was quicker
        branch, old = _look(root)
        known = {*tags.values(), _installed(root)}
        if not _contains(root, commit, old) and old not in known:
            raise Refused(f"Your branch has commits that v{version} doesn't have. Update it with git")
        if yours := _in_the_way(root, old, commit):
            raise Refused(f"Your file {yours} is in the way. Move it, then try again")
        updater._set(percent=100)  # "Installing"
        try:
            new = _prepare(root, work, commit, lock)
            if _look(root) != (branch, old) or _in_the_way(root, old, commit):
                raise Refused("Files changed during the update, so it stopped. Try again")
            _switch(root, work, new, old, commit, lock)
        finally:
            if not (work / NOTE).exists():
                shutil.rmtree(work, ignore_errors=True)


def _switch(root, work, new, old, commit, lock):
    _git(root, "update-ref", BEFORE, old, lock=lock)
    venv = (new / ".venv").stat().st_ino
    os.sync()
    note = work / (NOTE + ".new")
    note.write_text(json.dumps({"old": old, "new": commit, "venv": venv}))
    os.sync()  # a power cut must find all of the new copy with the note
    note.rename(work / NOTE)
    try:
        _move(root, old, commit, lock)
        if _look(root)[1] != commit or (root / "VERSION").read_bytes() != (new / "VERSION").read_bytes():
            raise RuntimeError("the checkout isn't the released version")
        _swap_venv(root, new, work)
        for lib in (new / "preload").glob("*.so"):
            os.utime(lib)  # newer than the sources, or the launcher builds it again
            lib.replace(root / "preload" / lib.name)
        if _is_the_installed_one(root):
            _install_sh(root, "--update", "--prepared", lock=lock)
        _git(root, "update-ref", INSTALLED, commit, lock=lock)
        os.sync()
    except BaseException:
        undo(root, work, lock)
        raise
    (work / NOTE).unlink()


def undo(root, work, lock):
    """Puts back what an update that failed or was cut short has changed. True if there was one."""
    try:
        note = json.loads((work / NOTE).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return False
    old, new = note["old"], note["new"]
    head = _line(root, "rev-parse", "HEAD")
    if head == new and not _paths(root, "status", "--porcelain", "-z", "--untracked-files=no"):
        _move(root, new, old, lock)
    elif head == old:
        _undo_files(root, work / "oncord", old, new, lock)
    else:
        raise Refused(f"An update was cut short, and {root} changed since. Run git status there")
    if (root / ".venv").exists() and (root / ".venv").lstat().st_ino == note["venv"]:
        _swap_venv(root, work / "oncord", work)
    os.sync()
    (work / NOTE).unlink()
    return True


def _undo_files(root, copy, old, new, lock):
    """The cut came while git wrote the files: each is the old one, the new one or the start of it. Any other is
    someone's work."""

    def content(path):
        try:
            return os.fsencode(os.readlink(path)) if path.is_symlink() else path.read_bytes()
        except (FileNotFoundError, NotADirectoryError):
            return None

    before = set(_paths(root, "ls-tree", "-r", "-z", "--name-only", old))
    back, added = [], []
    for name in _paths(root, "diff", "--name-only", "--no-renames", "-z", old, new):
        is_now = content(root / name)
        if name in before:
            if is_now is not None and is_now != _git(root, "cat-file", "blob", f"{old}:{name}"):
                if not (content(copy / name) or b"").startswith(is_now):
                    raise Refused(f"An update was cut short, and {name} changed since. Run git status in {root}")
            back.append(name)
        elif is_now is not None and (content(copy / name) or b"").startswith(is_now):
            added.append(root / name)
    # ours: every git of the update holds the lock we have now
    (root / _line(root, "rev-parse", "--git-path", "index.lock")).unlink(missing_ok=True)
    for path in added:
        path.unlink()
        for folder in path.parents:
            if folder == root or any(folder.iterdir()):
                break
            folder.rmdir()
    _git(root, "read-tree", old, lock=lock)
    if back:
        _git(root, "checkout-index", "-f", "-u", "--", *back, lock=lock)


def main(folder):
    """For the launcher, after a cut."""
    root = Path(folder)
    work = root.with_name(root.name + ".oncord-update")
    try:
        with updater._update_lock() as lock:
            if undo(root, work, lock):
                shutil.rmtree(work, ignore_errors=True)
                print("The last update was cut short, so the version from before is back")
    except Refused as e:
        print(e)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as e:
        print(f"An update was cut short and couldn't be undone. Run git status in {root}")
        print(_why(e), file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1])
