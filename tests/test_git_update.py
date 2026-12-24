# SPDX-License-Identifier: GPL-3.0-or-later
"""One click updates of a git checkout (core/git_update.py), `oncord update`, and the notifications' buttons. With real git
repositories in temporary folders, one of which plays GitHub. No network, and no git in this checkout."""

import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest import mock

from own_processes import only_ours

only_ours()

REPO = Path(__file__).resolve().parent.parent
if not sys.platform.startswith("linux") or not shutil.which("git"):
    print("skip: git checkouts are updated on Linux")
    sys.exit(0)

tmp = Path(tempfile.mkdtemp(prefix="oncord-git-"))
home, hub = tmp / "home", tmp / "hub"
home.mkdir()
for name in [n for n in os.environ if n.startswith(("GIT_", "XDG_"))]:
    del os.environ[name]
os.environ.update(HOME=str(home), XDG_DATA_HOME=str(tmp / "data"), XDG_CONFIG_HOME=str(tmp / "config"))
sys.path.insert(0, str(REPO / "core"))
import git_update

import desktop
import notices
import updater

OURS = "https://github.com/orqz/oncord.git"
INSTALL = """set -e
cd "$(dirname "$0")"
echo "$PWD $*" >> "$HOME/runs"
if [ "$1" = --prepare ]; then
  [ -z "$SLOW" ] || sleep 1
  [ ! -e "$HOME/no-compiler" ] || { echo "oncord: install make first" >&2; exit 1; }
  mkdir .venv preload/x; rmdir preload/x; cat VERSION > .venv/packages; cat VERSION > preload/oncord_preload.so
else [ ! -e "$HOME/no-links" ]; fi
"""


def git(folder, *args):
    who = ("-c", "user.name=a", "-c", "user.email=a@example.test", "-c", "init.defaultBranch=main")
    r = subprocess.run(["git", "-C", str(folder), *who, *args], capture_output=True, text=True)
    assert r.returncode == 0, (args, r.stderr)
    return r.stdout.strip()


def write(folder, files):
    for name, text in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text)


def commit(version, tag=None, **files):
    write(hub, {"VERSION": f"{version}\n", "core/code.py": f"MADE = '{tag or version}'\n" * 50, **files})
    git(hub, "add", "-A")
    git(hub, "commit", "-qm", tag or version)
    git(hub, "tag", f"v{tag or version}")


def make_hub():
    """0.1.0, then 0.2.0. 0.3.0-beta.1 and .2 on dev, and 0.3.0 without them in its history."""
    hub.mkdir()
    git(hub, "init", "-q")
    base = {
        "install.sh": INSTALL,
        ".gitignore": ".venv/\n*.so\n*.log\n",
        "preload/a.c": "a",
        "plugins/a.py": "",
        "gone/old.py": "old",
    }
    base["oncord"] = (REPO / "oncord").read_text(encoding="utf-8")
    for name in (
        "core/updater.py",
        "core/git_update.py",
        "core/update_command.py",
        "core/paths.py",
        "launchers/common.sh",
    ):
        base[name] = (REPO / name).read_text(encoding="utf-8")
    write(hub, base)
    commit("0.1.0")
    shutil.rmtree(hub / "gone")
    commit("0.2.0", **{"plugins/new/plugin.py": "NEW = 1\n", "plugins/new/native.c": "", "is/ignored.log": "ours\n"})
    git(hub, "add", "-f", "is/ignored.log")
    git(hub, "commit", "-q", "--amend", "--no-edit")
    git(hub, "tag", "-f", "v0.2.0")
    git(hub, "switch", "-qc", "dev")
    commit("0.3.0", "0.3.0-beta.1", **{"plugins/beta/plugin.py": "1\n"})
    commit("0.3.0", "0.3.0-beta.2")
    git(hub, "switch", "-q", "main")
    commit("0.3.0", **{"plugins/final/plugin.py": "1\n"})


def checkout(name="oncord", at="v0.1.0", *options):
    """A clone as someone would have it, on main at that release."""
    root = tmp / "homes" / name
    shutil.rmtree(root.parent, ignore_errors=True)
    root.parent.mkdir()
    options = options or ("--branch", at, "--single-branch")  # it doesn't have the newer commits
    subprocess.run(
        ["git", "-c", "advice.detachedHead=false", "clone", "-q", *options, hub.as_uri(), str(root)], check=True
    )
    git(root, "remote", "set-url", "origin", OURS)
    git(root, "switch", "-qC", "main", at)
    git(root, "config", "branch.main.remote", "origin")
    setup(root)
    return root


def setup(root):
    write(root, {".venv/packages": "old\n", "preload/oncord_preload.so": "old\n", "plugins/mine/plugin.py": "mine\n"})
    updater.ROOT = updater.BUNDLE = root
    updater.RUNNING = updater.current_version()
    updater.status.clear()
    updater.status.update(state="checking", latest=None, error=None)
    (home / "runs").unlink(missing_ok=True)


def files(root):
    skip = (".git", "__pycache__")
    found = {}
    for p in sorted(root.rglob("*")):
        if p.is_file() and not any(part in skip for part in p.relative_to(root).parts):
            found[str(p.relative_to(root))] = p.read_text(encoding="utf-8")
    return found


def everything(root):
    return (
        files(root),
        git(root, "status", "--porcelain"),
        git(root, "for-each-ref"),
        git(root, "log", "-1", "--format=%H %D"),
    )


def is_at(root, version):
    """Is it exactly that version, with its packages and with my own plugin?"""
    want = git(hub, "ls-tree", "-r", "--name-only", f"v{version}").split("\n")
    found = files(root)
    assert found.pop("plugins/mine/plugin.py") == "mine\n"
    number = version.partition("-")[0]
    old = version == "0.1.0"
    assert found.pop(".venv/packages") == ("old\n" if old else f"{number}\n"), version
    library = found.pop("preload/oncord_preload.so")
    assert old or library == f"{number}\n"
    assert sorted(found) == sorted(want) and found["core/code.py"].startswith(f"MADE = '{version}'"), sorted(found)
    assert git(root, "rev-parse", "HEAD") == git(hub, "rev-parse", f"v{version}")
    assert git(root, "status", "--porcelain") == "?? plugins/mine/", git(root, "status", "--porcelain")
    assert not root.with_name(root.name + ".oncord-update").exists()
    return True


newest = {"version": "0.2.0", "online": True}
notes, restarts = [], []


def answer(url, timeout=15):
    assert "info/refs" in url, url
    if not newest["online"]:
        raise OSError("no network")
    refs = git(hub, "for-each-ref", "--format=%(objectname) %(refname)", "refs/tags").split("\n")
    return io.BytesIO("".join(f"003e{line}\n" for line in refs).encode())


def notify(text, button=None, otherwise=""):
    notes.append((text, button, otherwise))


def play_github():
    git_update.URL = hub.as_uri()
    updater._get = answer
    updater.latest_release = lambda: (newest["version"], {})
    updater.hooks.update(notify=notify, restart=lambda: restarts.append(updater.status["latest"]))


def click(button="apply_update"):
    """Check, then the page's button."""
    if updater.status["state"] == "checking":
        updater.check_once()
    assert updater.strip()[3] == button, updater.strip()
    notes.clear()
    restarts.clear()
    updater.apply_now() if button == "apply_update" else updater.try_again()
    return updater.status


def refused(root, text):
    """The click changes nothing, and says this."""
    before = everything(root)
    assert click()["state"] == "error" and not restarts, updater.status
    assert everything(root) == before
    assert not root.with_name(root.name + ".oncord-update").exists()
    bunny, title, line, do, label = updater.strip()
    assert (bunny, title, do, label) == ("confused", "v0.2.0 wasn't installed", "try_again", "Try Again")
    assert text in line and not line.endswith("."), line
    assert updater.about_lines()[1] == f"oncord v0.2.0 wasn't installed. {line}."


def check_one_click():
    root = checkout()
    write(root, {"notes.log": "ignored, but mine"})
    updater.check_once()
    assert updater.strip() == ("hype", "v0.2.0 is here", "", "apply_update", "Update Now")
    assert updater.about_lines()[1] == "v0.2.0 is out." and "!apply" in updater.about_lines()
    # without a click only this, once a day
    (note,) = notes
    assert note[0] == "oncord v0.2.0 is out." and note[1][0] == "Update Now"
    assert note[2] == "Click Update Now on oncord's Updater page, or run oncord update in a terminal."
    updater.check_once()
    assert len(notes) == 1 and git(root, "rev-parse", "HEAD") == git(hub, "rev-parse", "v0.1.0")
    os.utime(updater.DATA / "update-told", (1, 1))
    updater.check_once()
    assert len(notes) == 2
    assert click()["state"] == "restarting" and restarts == ["0.2.0"], updater.status
    (root / "notes.log").unlink()
    assert is_at(root, "0.2.0") and git(root, "symbolic-ref", "HEAD") == "refs/heads/main"
    assert git(root, "rev-parse", git_update.BEFORE) == git(hub, "rev-parse", "v0.1.0")
    # `oncord` and the app entry belong to another copy: they stay
    assert (home / "runs").read_text(encoding="utf-8").count("\n") == 1
    updater.check_once()
    assert updater.status["state"] == "current"
    # the button of the notification does it all as well, whatever a later check said
    root = checkout()
    updater.check_once()
    newest["online"] = False
    updater.latest_release, real = lambda: answer("info/refs"), updater.latest_release
    updater.check_once()
    assert updater.status["title"] == "Can't reach GitHub"
    newest["online"], updater.latest_release = True, real
    restarts.clear()
    note[1][1]()
    assert restarts == ["0.2.0"] and is_at(root, "0.2.0")
    # the copy that `oncord` opens gets its links again
    (home / ".local/bin").mkdir(parents=True)
    root = checkout()
    (home / ".local/bin/oncord").symlink_to(root / "oncord")
    assert click()["state"] == "restarting"
    assert (home / "runs").read_text(encoding="utf-8").endswith("--update --prepared\n")
    (home / ".local/bin/oncord").unlink()
    print("one click ok")


def check_kinds_of_checkouts():
    # a branch of one's own without commits, a worktree (.git is a file), a shallow clone, ssh as the remote
    root = checkout()
    git(root, "switch", "-qc", "try-things")
    assert click()["state"] == "restarting" and is_at(root, "0.2.0")
    assert git(root, "rev-parse", "main") == git(hub, "rev-parse", "v0.1.0")

    main = checkout("main-copy")
    tree = main.with_name("tree")
    git(main, "worktree", "add", "-q", "-b", "other", str(tree))
    setup(tree)
    before = everything(main)[0]
    assert (tree / ".git").is_file() and click()["state"] == "restarting" and is_at(tree, "0.2.0")
    assert everything(main)[0] == before

    git(hub, "switch", "-qC", "shallow", "v0.1.0")
    root = checkout("oncord", "origin/shallow", "--depth", "1", "--branch", "shallow")
    git(hub, "switch", "-q", "main")
    git(hub, "branch", "-qD", "shallow")
    git(root, "update-ref", "-d", "refs/remotes/origin/shallow")
    assert git(root, "rev-parse", "--is-shallow-repository") == "true"
    assert click()["state"] == "restarting" and is_at(root, "0.2.0"), updater.status

    root = checkout()
    git(root, "remote", "set-url", "origin", "git@github.com:Orqz/oncord")
    # hooks and settings that would get in the way
    write(root, {".git/hooks/reference-transaction": f"#!/bin/sh\ntouch {tmp}/hooked\nexit 1\n"})
    (root / ".git/hooks/reference-transaction").chmod(0o755)
    git(root, "config", "hook.mine.command", f"touch {tmp}/hooked; false")
    git(root, "config", "hook.mine.event", "reference-transaction")
    git(root, "config", "merge.ff", "false")
    assert click()["state"] == "restarting", updater.status
    assert not (tmp / "hooked").exists()
    (root / ".git/hooks/reference-transaction").unlink()
    git(root, "config", "--unset", "hook.mine.event")
    assert is_at(root, "0.2.0")
    # packages shared through a link: those of the other copy stay as they are
    root = checkout()
    (root / ".venv").rename(tmp / "shared")
    (root / ".venv").symlink_to(tmp / "shared")
    write(root, {".git/info/exclude": ".venv\n"})
    assert click()["state"] == "restarting" and is_at(root, "0.2.0")
    assert (tmp / "shared/packages").read_text(encoding="utf-8") == "old\n"
    print("kinds of checkouts ok")


def check_refused():
    root = checkout()
    write(root, {"core/code.py": "my change"})
    refused(root, "You changed core/code.py. Commit or undo that, then try again")
    write(root, {"preload/a.c": "b"})
    updater.status["state"] = "checking"
    refused(root, "You changed core/code.py and 1 more.")
    git(root, "add", "-A", "core", "preload")
    updater.status["state"] = "checking"
    refused(root, "You changed core/code.py and 1 more.")
    # Try Again does the whole click once that is solved
    git(root, "reset", "-q", "--hard")
    assert click("try_again")["state"] == "restarting" and restarts == ["0.2.0"] and is_at(root, "0.2.0")

    root = checkout()
    git(root, "update-index", "--assume-unchanged", "core/code.py")
    write(root, {"core/code.py": "hidden from git"})
    refused(root, "You changed core/code.py.")

    root = checkout()
    write(root, {"core/mine.py": "1"})
    git(root, "add", "core/mine.py")
    git(root, "commit", "-qm", "mine")
    refused(root, "Your branch has commits that v0.2.0 doesn't have. Update it with git")

    root = checkout()
    git(root, "checkout", "-q", "--detach", "v0.1.0")
    refused(root, "No branch is checked out. Run git switch main, then try again")

    root = checkout()
    git(root, "remote", "set-url", "origin", "https://github.com/someone/oncord.git")
    git(root, "remote", "add", "upstream", OURS)
    refused(root, "This copy is from a fork. Update it with git")

    for name in ("plugins/new/plugin.py", "is/ignored.log", "plugins/new"):
        root = checkout()
        write(root, {name: "mine"})
        refused(root, f"Your file {name} is in the way. Move it, then try again")
    root = checkout()
    (root / "plugins/new").symlink_to(root / "plugins/mine")
    refused(root, "Your file plugins/new is in the way.")

    root = checkout()
    write(root, {".git/index.lock": ""})
    refused(root, "git isn't finished with something there. Run git status to see what")
    (root / ".git/index.lock").rename(root / ".git/MERGE_HEAD")
    write(root, {".git/MERGE_HEAD": git(root, "rev-parse", "HEAD") + "\n"})
    updater.status["state"] = "checking"
    refused(root, "git isn't finished with something there.")

    root = checkout()
    updater.check_once()
    newest["online"] = False
    refused(root, "GitHub couldn't be reached. Check your internet connection, then try again")
    newest["online"] = True
    updater.status["state"] = "checking"
    updater.check_once()
    git_update.URL = str(tmp / "nowhere")
    refused(root, "The download didn't work. Check your internet connection, then try again")
    git_update.URL = hub.as_uri()

    # not the release: another VERSION, or a commit that GitHub's list doesn't name
    published = git_update.published
    git_update.published = lambda: {**published(), "0.2.0": published()["0.3.0"]}
    updater.status["state"] = "checking"
    refused(root, "What GitHub sent isn't v0.2.0. Try again later")
    git_update.published = lambda: {**published(), "0.2.0": "1" * 40}
    updater.status["state"] = "checking"
    refused(root, "What GitHub sent isn't v0.2.0. Try again later")
    git_update.published = published

    updater.status["state"] = "checking"
    with mock.patch.object(git_update.shutil, "which", lambda name: None):
        refused(root, "git isn't installed. Install it, then try again")
    # a broken .git: never the repository around it
    git(root.parent, "init", "-q")
    (root / ".git").rename(root.parent / "kept")
    (root / ".git").mkdir()
    updater.status["state"] = "checking"
    updater.check_once()
    updater.apply_from_notification()
    assert updater.status["hint"] == "git can't read oncord's folder. Run git status there to see why"
    assert notes[-1][0] == f"oncord v0.2.0 wasn't installed. {updater.status['hint']}."  # told without the page
    print("refused ok")


def check_a_step_fails():
    # before anything changed
    root = checkout()
    write(home, {"no-compiler": ""})
    refused(root, "Install make first, then try again")
    (home / "no-compiler").unlink()
    # after the files changed: all of it goes back
    root = checkout()
    (home / ".local/bin/oncord").symlink_to(root / "oncord")
    write(home, {"no-links": ""})
    updater.check_once()
    before = everything(root)[0]
    updater.apply_now()
    assert updater.strip()[2] == "Setting it up failed, so nothing was changed. The reason is in oncord.log"
    now = everything(root)[0]
    now["preload/oncord_preload.so"] = "old\n"  # (the launcher builds it again)
    assert now == before and is_at(root, "0.1.0") and not restarts
    (home / "no-links").unlink()
    (home / ".local/bin/oncord").unlink()
    print("a step fails ok")


def check_betas():
    root = checkout("oncord", "v0.2.0")
    beta = {"on": True}
    updater.hooks["test_versions"] = lambda: beta["on"]
    notes.clear()
    newest["version"] = "0.3.0-beta.1"
    updater.test_versions_changed(True)
    assert notes[0][0].endswith("To go back, switch this off and click Update Now.")
    assert click()["state"] == "restarting" and is_at(root, "0.3.0-beta.1")
    # both say 0.3.0 in VERSION
    updater.check_once()
    assert updater.status["state"] == "current"
    newest["version"] = "0.3.0-beta.2"
    updater.check_once()
    assert click()["state"] == "restarting" and is_at(root, "0.3.0-beta.2")
    # switched off: back to the release, though it's older and not a fast forward
    beta["on"], newest["version"] = False, "0.2.0"
    updater.check_once()
    assert updater.status["state"] == "available" and click()["state"] == "restarting" and is_at(root, "0.2.0")
    updater.check_once()
    assert updater.status["state"] == "current"
    # the final one was made without the betas' commits, and their tags are gone
    beta["on"], newest["version"] = True, "0.3.0-beta.2"
    updater.check_once()
    assert click()["state"] == "restarting"
    last = git(hub, "rev-parse", "v0.3.0-beta.2")
    git(hub, "tag", "-d", "v0.3.0-beta.2")
    newest["version"] = "0.3.0"
    updater.check_once()
    assert click()["state"] == "restarting" and is_at(root, "0.3.0")
    git(hub, "tag", "v0.3.0-beta.2", last)
    # someone's own commit on a beta stays
    newest["version"] = "0.3.0"
    root = checkout("oncord", "v0.3.0-beta.2")
    write(root, {"core/mine.py": "1"})
    git(root, "add", "core/mine.py")
    git(root, "commit", "-qm", "mine")
    updater.check_once()
    head = git(root, "rev-parse", "HEAD")
    assert click()["state"] == "error" and "has commits" in updater.status["hint"]
    assert git(root, "rev-parse", "HEAD") == head
    # a checkout of the coming version, as a developer has it, is left alone
    newest["version"] = "0.2.0"
    updater.check_once()
    assert updater.status["state"] == "current"
    updater.hooks["test_versions"] = lambda: False
    # without its history: main after a release isn't something else than the release, a beta is
    git(hub, "switch", "-qC", "after", "v0.2.0")
    write(hub, {"docs.md": "new"})
    git(hub, "add", "docs.md")
    git(hub, "commit", "-qm", "docs")
    git(hub, "switch", "-q", "main")
    for branch, at, version, state in (
        ("after", "after", "0.2.0", "current"),
        ("beta", "v0.3.0-beta.2", "0.3.0", "available"),
    ):
        git(hub, "branch", "-f", branch, at)
        root = checkout("oncord", f"origin/{branch}", "--depth", "1", "--branch", branch)
        assert git(root, "rev-parse", "--is-shallow-repository") == "true"
        newest["version"] = version
        updater.check_once()
        assert updater.status["state"] == state, (branch, updater.status)
        git(hub, "branch", "-qD", branch)
    newest["version"] = "0.2.0"
    print("betas ok")


CHILD = """
import os, signal, sys
sys.path.insert(0, sys.argv[1])
import git_update, updater
from pathlib import Path
updater.ROOT = updater.BUNDLE = Path(sys.argv[2])
git_update.URL, stop, steps = sys.argv[3], int(sys.argv[4]), 0
git_update.published = lambda: dict(line.split() for line in sys.argv[5].splitlines())
if sys.argv[6:]:
    import update_command
    updater.latest_release = lambda: ("0.2.0", {})
    print(update_command.main(), update_command.main())
    sys.exit()
def step(event, args):
    global steps
    if event.startswith(("os.", "shutil.", "subprocess.Popen", "ctypes.dlsym")) and event not in (
        "os.listdir", "os.scandir", "os.walk", "os.putenv", "os.unsetenv") or (
        event == "open" and isinstance(args[1], str) and "w" in args[1]):
        steps += 1
        if steps == stop:
            os.kill(os.getpid(), signal.SIGKILL)
sys.addaudithook(step)
git_update.apply("0.2.0")
print(steps)
"""


def child(root, stop=0, *command, **env):
    tags = git(hub, "for-each-ref", "--format=%(refname:lstrip=2) %(objectname)", "refs/tags").replace("v0", "0")
    args = [sys.executable, "-c", CHILD, str(REPO / "core"), str(root), hub.as_uri(), str(stop), tags, *command]
    return subprocess.Popen(
        args, env=dict(os.environ, **env), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )


def repair(root):
    """What the launcher does at the next start."""
    work = root.with_name(root.name + ".oncord-update")
    if (work / git_update.NOTE).exists():
        script = work / "oncord/core/git_update.py"
        r = subprocess.run(["/usr/bin/python3", str(script), str(root)], capture_output=True, text=True)
        assert r.returncode == 0 and not (work / git_update.NOTE).exists(), r
        return r.stdout
    return None


def check_cut_anywhere():
    out, err = child(checkout()).communicate()
    steps = int(out or 0)
    assert steps > 30, err
    seen = {"0.1.0": 0, "0.2.0": 0}
    undone = 0
    for stop in range(1, steps + 1):
        root = checkout()
        assert child(root, stop).wait() == -9, stop
        time.sleep(0.02)
        said = repair(root)
        undone += said is not None
        shutil.rmtree(root.with_name("oncord.oncord-update"), ignore_errors=True)
        version = (root / "VERSION").read_text(encoding="utf-8").strip()
        assert is_at(root, version), stop
        seen[version] += 1
        updater.ROOT = updater.BUNDLE = root
        git_update.apply("0.2.0")  # and the next click works
        assert is_at(root, "0.2.0"), stop
    assert seen["0.1.0"] > 10 and seen["0.2.0"] > 0 and undone > 5, (seen, undone)
    print("cut anywhere ok:", steps, "places,", undone, "undone")


def check_linked_packages():
    """launchers/environment.sh with a .venv that is a link: the new one is a copy that runs its own packages."""
    shared, dest, new = tmp / "env/shared", tmp / "env/oncord", tmp / "env/new"
    for folder in (shared, dest, new):
        folder.mkdir(parents=True)
    subprocess.run(["/usr/bin/python3", "-m", "venv", str(shared / ".venv")], check=True)
    write(shared, {".venv/bin/tool": f"#!{shared}/.venv/bin/python\n"})
    (dest / ".venv").symlink_to(shared / ".venv")
    write(new, {"requirements.txt": ""})
    before = {p: p.read_bytes() for p in shared.rglob("*") if p.is_file()}
    script = f". '{REPO}/launchers/environment.sh'; setup_environment python3 '{dest}'"
    env = {"PATH": "/usr/bin:/bin", "HOME": str(home), "PIP_NO_INDEX": "1", "PIP_DISABLE_PIP_VERSION_CHECK": "1"}
    subprocess.run(["bash", "-euc", script], cwd=new, env=env, check=True)
    assert (new / ".venv/bin/tool").read_text(encoding="utf-8") == f"#!{dest}/.venv/bin/python\n"
    assert all(p.read_bytes() == old for p, old in before.items())
    print("linked packages ok")


def cut_inside_git(root):
    """As if the PC lost power while git wrote the files: some are new, one is half, one is missing."""
    old, new = (git(root, "rev-parse", "HEAD"), git(hub, "rev-parse", "v0.2.0"))
    git(root, "fetch", "-q", hub.as_uri(), "refs/tags/v0.2.0")
    work = root.with_name(root.name + ".oncord-update")
    copy = work / "oncord"
    copy.mkdir(parents=True)
    subprocess.run(f"git -C '{hub}' archive v0.2.0 | tar x -C '{copy}'", shell=True, check=True)
    write(copy, {".venv/packages": "0.2.0\n"})
    (work / git_update.NOTE).write_text(json.dumps({"old": old, "new": new, "venv": (copy / ".venv").stat().st_ino}))
    half = (copy / "core/code.py").read_text(encoding="utf-8")[:70]
    write(root, {"core/code.py": half, "plugins/new/plugin.py": "NEW", ".git/index.lock": "half"})
    (root / "gone/old.py").unlink()
    (root / "VERSION").unlink()


def check_cut_inside_git():
    root = checkout()
    cut_inside_git(root)
    assert repair(root) == "The last update was cut short, so the version from before is back\n"
    assert is_at(root, "0.1.0") and not (root / "plugins/new").exists()
    # after git's index was written
    root = checkout()
    cut_inside_git(root)
    (root / ".git/index.lock").unlink()
    git(root, "read-tree", "FETCH_HEAD")
    assert repair(root) and is_at(root, "0.1.0")
    # someone worked on after the cut: nothing is touched
    root = checkout()
    cut_inside_git(root)
    write(root, {"core/code.py": "my work"})
    before = files(root)
    script = root.with_name("oncord.oncord-update") / "oncord/core/git_update.py"
    r = subprocess.run(["/usr/bin/python3", str(script), str(root)], capture_output=True, text=True)
    assert r.stdout == f"An update was cut short, and core/code.py changed since. Run git status in {root}\n", r
    assert files(root) == before
    print("cut inside git ok")


def check_two_at_once():
    root = checkout()
    both = [child(root, SLOW="1") for _ in range(2)]
    for p in both:
        out, err = p.communicate()
        assert p.returncode == 0, err
    assert is_at(root, "0.2.0")
    assert (home / "runs").read_text(encoding="utf-8").count("--prepare ") == 1
    print("two at once ok")


def check_command():
    """The real launcher: `oncord update`, and a start after a cut."""
    root = checkout()
    env = {"PATH": "/usr/bin:/bin", "HOME": str(home), "XDG_DATA_HOME": str(tmp / "data"), "ONCORD_PORT": "9"}

    def oncord(*args):
        return subprocess.run(["bash", str(root / "oncord"), *args], env=env, capture_output=True, text=True)

    out, err = child(root, 0, "command").communicate()
    assert out == (
        "oncord: Downloading v0.2.0\noncord: Installing v0.2.0\noncord: v0.2.0 is installed\n"
        "oncord: v0.2.0 is the newest version\n0 0\n"
    ), (out, err)
    assert is_at(root, "0.2.0")
    # a cut, then a start: it is undone first, and goes on with the launcher that is there then
    root = checkout()
    cut_inside_git(root)
    r = oncord("status")
    assert "oncord: The last update was cut short" in r.stderr and "not injected" not in r.stderr, r
    assert is_at(root, "0.1.0")
    # it says why when it can't
    env["ONCORD_NO_UPDATE"] = "1"
    r = oncord("update")
    assert r.returncode == 1 and r.stderr == "oncord: Updates are off for this install.\n", r
    print("command ok")


def check_command_restarts():
    """`oncord update` restarts Discord only if its proxy runs older code. The launcher's own functions, with a stand-in
    for Phoenix and for the proxy."""
    root, data = checkout(), tmp / "data/oncord"
    script = (REPO / "oncord").read_text(encoding="utf-8")
    start, end = script.index('if [[ "${1:-}" == "update" ]]'), script.index('if [[ "${1:-}" == "--restart" ]]')
    write(root, {"core/update_command.py": "print('updated')\n", "oncord": 'echo "started $*"\n'})
    lines = f"""set -euo pipefail
ONCORD_DIR='{root}'; . "$ONCORD_DIR/launchers/common.sh"
phoenix_pids() {{ echo $OPEN; }}
port_open() {{ true; }}
[ "$1" != stamp ] || {{ code_stamp; exit; }}
{script[start:end]}"""

    def run(what, open_=""):
        env = {"PATH": "/usr/bin:/bin", "HOME": str(home), "XDG_DATA_HOME": str(data.parent), "OPEN": open_}
        r = subprocess.run(["bash", "-c", lines, "oncord", what], env=env, capture_output=True, text=True)
        assert r.returncode == 0, r
        return r.stdout

    same = run("stamp").strip()
    for stamp, open_, restarted in ((same, "7", False), ("1-1", "7", True), ("1-1", "", False), (None, "7", False)):
        (data / "proxy-stamp").unlink(missing_ok=True)
        if stamp:
            (data / "proxy-stamp").write_text(f"999999 {stamp}\n")
        out = run("update", open_)
        want = "updated\n" + ("oncord: restarting Discord\nstarted --restart\n" if restarted else "")
        assert out == want, (stamp, open_, out)
    print("command restarts ok")


def check_buttons():
    """Which notifications get a button, by what the desktop can do."""
    bin_ = tmp / "bin"
    write(bin_, {"notify-send": f"""#!/bin/sh
[ "$1" != --help ] || {{ echo "$HELP"; exit; }}
trap 'echo closed >> {tmp}/told; exit 0' INT
echo "$*" >> {tmp}/told
case "$ANSWER" in wait) while :; do sleep .05; done ;; *) echo "$ANSWER" ;; esac
""", "gdbus": '#!/bin/sh\necho "$CAN"\n'})  # fmt: skip
    for p in bin_.iterdir():
        p.chmod(0o755)
    path = os.environ["PATH"]
    os.environ.update(
        PATH=f"{bin_}:{path}", HELP="  -A, --action=[NAME=]Text...", CAN="(['body', 'actions'],)", ANSWER="go"
    )
    alerts, notices.DESKTOP_ALERTS = notices.DESKTOP_ALERTS, True
    told = tmp / "told"
    clicked = []

    def said(**env):
        os.environ.update(env)
        told.write_text("")
        clicked.clear()
        assert notices.notify("A is out.", ("Do It", lambda: clicked.append(1)), "Do it yourself.")
        end = time.time() + 5
        while not told.read_text(encoding="utf-8") or (env.get("ANSWER") == "go" and not clicked):
            assert time.time() < end
            time.sleep(0.02)
        return told.read_text(encoding="utf-8")

    assert said(ANSWER="go") == "-a oncord --wait --action go=Do It oncord A is out.\n" and clicked == [1]
    said(ANSWER="")  # closed
    time.sleep(0.2)
    assert not clicked
    assert said(CAN="(['body'],)") == "-a oncord oncord A is out. Do it yourself.\n"
    assert said(CAN="") == "-a oncord oncord A is out. Do it yourself.\n"  # nobody shows notifications
    assert said(CAN="(['actions'],)", HELP="an old one") == "-a oncord oncord A is out. Do it yourself.\n"
    # when oncord stops, its open notifications go: nobody would answer the button
    signal.signal(signal.SIGINT, signal.default_int_handler)  # ignored in a shell's background job, and sh keeps that
    said(HELP="--action", ANSWER="wait")
    desktop._close_open()
    end = time.time() + 5
    while desktop._open:
        assert time.time() < end
        time.sleep(0.02)
    assert told.read_text(encoding="utf-8").endswith("closed\n") and not clicked
    os.environ["PATH"], notices.DESKTOP_ALERTS = path, alerts
    # macOS and Windows: no question, no button, all of the text
    was = sys.platform
    for sys.platform in ("darwin", "win32"):
        assert not desktop.buttons_work()
    sys.platform = was
    # and a checkout there is told to use git
    sys.platform = "darwin"
    updater.status.update(state="available", latest="0.2.0")
    assert updater.strip()[2:4] == ("Get it with git pull", "check_updates") and not updater.can_apply()
    sys.platform = was
    print("buttons ok")


if __name__ == "__main__":
    make_hub()
    play_github()
    try:
        for test in (
            check_one_click,
            check_kinds_of_checkouts,
            check_refused,
            check_a_step_fails,
            check_betas,
            check_linked_packages,
            check_cut_anywhere,
            check_cut_inside_git,
            check_two_at_once,
            check_command,
            check_command_restarts,
            check_buttons,
        ):
            newest["version"] = "0.2.0"
            (updater.DATA / "update-told").unlink(missing_ok=True)
            notes.clear()
            test()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
