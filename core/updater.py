# SPDX-License-Identifier: GPL-3.0-or-later
"""oncord's auto-updater: checks GitHub soon after Discord is opened (at most every 10 minutes), else every 6 hours.

Linux and macOS build a new copy beside the old one and swap the two; on Windows windows/oncord.py runs the setup at the
next start. A git checkout on Linux waits for a click (git_update.py), on other systems it's only told. With "Get beta
versions" off, a beta goes back to the newest full release.
A download has to match SHA256SUMS. The check is an anonymous GET; nothing about the user is sent.
"""

import contextlib
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import paths

REPO = "orqz/oncord"
API = f"https://api.github.com/repos/{REPO}/releases/latest"  # never a pre-release
API_ALL = f"https://api.github.com/repos/{REPO}/releases?per_page=30"
CHECK_EVERY = 6 * 3600
SOON = 600  # the shortest time between two checks nobody asked for

FROZEN = getattr(sys, "frozen", False)
# the install folder; on Windows the proxy runs from its proxy\ subfolder
_EXE_DIR = Path(sys.executable).resolve().parent
ROOT = (_EXE_DIR.parent if _EXE_DIR.name == "proxy" else _EXE_DIR) if FROZEN else Path(__file__).resolve().parent.parent
BUNDLE = Path(getattr(sys, "_MEIPASS", ROOT))  # holds VERSION in a PyInstaller build

DATA = paths.program_data_dir()
UPDATE_DIR = DATA / "update"
BLOCKED = UPDATE_DIR / "blocked.txt"  # Windows: the version whose setup Windows refused to start
PENDING = UPDATE_DIR / "pending.json"  # Windows: {"version": "0.1.3", "installer": "..."}
REPAIRED = UPDATE_DIR / "repaired.txt"  # Windows: the version whose setup ran again, see start_repair()
OPENED = UPDATE_DIR / "opened"  # the launchers touch it each time someone opens Discord
LAST_CHECK = UPDATE_DIR / "last-check.json"  # {"at": seconds, "latest": "0.1.3"}

hooks = {
    "enabled": lambda: True,  # the "Update automatically" setting
    "test_versions": lambda: False,  # the "Get beta versions" setting
    "notify": lambda text, *button: None,  # tell the user; button: ((label, function), what to do without it)
    "restart": lambda: None,  # restart Discord through oncord
    "changed": lambda: None,  # status changed: redraw the About tab
    "log": None,
}

RUNNING = None  # the version this process started with

# shown on the About tab
status = {"state": "checking", "latest": None, "error": None}


def current_version():
    for d in (BUNDLE, ROOT):
        try:
            return (d / "VERSION").read_text(encoding="utf-8").strip()
        except OSError:
            pass
    return "0.0.0"


def parse(v):
    """'v0.1.10' -> (0, 1, 10). Anything odd sorts as oldest."""
    try:
        return tuple(int(x) for x in str(v).strip().lstrip("vV").split("."))
    except ValueError:
        return (0,)


BETA = re.compile(r"[vV]?(\d+(?:\.\d+)*)-beta\.(\d+)")


def order(v):
    """Sorts as 0.2.1, 0.2.2-beta.1, 0.2.2-beta.2, 0.2.2."""
    beta = BETA.fullmatch(str(v).strip())
    return (parse(beta[1]), 0, int(beta[2])) if beta else (parse(v), 1, 0)


def newer(latest, current):
    return order(latest) > order(current)


def is_beta(v):
    return bool(BETA.fullmatch(str(v).strip()))


def git_click():
    """Is this a git checkout that can be updated from here?"""
    return install_kind() == "git" and sys.platform.startswith("linux") and (ROOT / ".git").exists()


def install_kind():
    if os.environ.get("ONCORD_NO_UPDATE") == "1":
        return "off"
    if (ROOT / ".git").exists():
        return "git"
    if os.name == "nt":
        return "windows" if FROZEN else "git"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


# The release files to install, best first. "oncord-update-" keeps people from taking them for the installer;
# releases up to v0.1.4 used the second names.
ASSETS = {
    "linux": ("oncord-update-linux.tar.gz", "oncord-linux.tar.gz"),
    "macos": ("oncord-update-macos.zip", "oncord-macos.zip"),
    "windows": ("oncord-update-windows.exe", "oncord-setup.exe"),
}
# The setup with an ARM64 proxy. Older releases don't have it; there the x64 one runs emulated.
WINDOWS_ARM64_ASSET = "oncord-update-windows-arm64.exe"


SUMS = "SHA256SUMS"  # in each release: "<sha256>  <file name>" per line
LAST_WITHOUT_SUMS = "0.2.1"


class BadDownload(RuntimeError):
    """The file isn't the one the release was published with."""


def windows_arm64():
    """IsWow64Process2 tells the real machine, so an emulated x64 oncord also moves to the ARM build."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        from ctypes import wintypes

        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        proc, native = wintypes.USHORT(), wintypes.USHORT()
        if k32.IsWow64Process2(wintypes.HANDLE(-1), ctypes.byref(proc), ctypes.byref(native)):
            return native.value == 0xAA64
    except (AttributeError, OSError):  # an older Windows
        pass
    arch = os.environ.get("PROCESSOR_ARCHITEW6432") or os.environ.get("PROCESSOR_ARCHITECTURE", "")
    return arch.upper() == "ARM64"


def asset_names(kind):
    """The release files for this install, best first."""
    if kind == "windows" and windows_arm64():
        return (WINDOWS_ARM64_ASSET,) + ASSETS[kind]
    return ASSETS[kind]


def _log(msg, *args):
    if hooks["log"]:
        hooks["log"].info("updater: " + msg, *args)


def _get(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "oncord-updater", "Accept": "application/vnd.github+json"})
    return urllib.request.urlopen(req, timeout=timeout)


def newest(releases):
    """The newest of GitHub's releases, betas too, or None."""
    fit = [r for r in releases if not r.get("draft") and (is_beta(r["tag_name"]) or not r.get("prerelease"))]
    return max(fit, key=lambda r: order(r["tag_name"]), default=None)


release_notes = {}  # version -> [change], from the answers of latest_release()


def listed(text):
    """The list items of a release's text, without Markdown."""
    items = (line.strip()[2:] for line in str(text or "").splitlines() if line.strip().startswith(("- ", "* ")))
    plain = (html.unescape(re.sub(r"\*\*|`|\u2060|\[(?=[^]]*\]\()|(?<=\w)\]\([^)]*\)", "", item)) for item in items)
    return [" ".join(item.split())[:160] for item in plain if item.strip()][:40]


def latest_release():
    """-> (version, {asset name: download url})"""
    data = None
    if hooks["test_versions"]():
        with _get(API_ALL) as r:
            data = newest(json.load(r))
    if not data:
        try:
            with _get(API) as r:
                data = json.load(r)
        except urllib.error.HTTPError as e:
            if e.code not in (403, 429):
                raise
            return latest_from_page()
    assets = {a["name"]: a["browser_download_url"] for a in data.get("assets", [])}
    release_notes[data["tag_name"].lstrip("vV")] = listed(data.get("body"))
    return data["tag_name"].lstrip("vV"), assets


def latest_from_page():
    """Without GitHub's API, which allows 60 requests an hour per address (shared by everyone behind one
    VPN): github.com's "latest release" page leads to the version."""
    with _get(f"https://github.com/{REPO}/releases/latest") as r:
        found = re.search(r"/releases/tag/v([^/?#]+)$", r.geturl())
    if not found:
        raise ValueError("no release on that page")
    files = f"https://github.com/{REPO}/releases/download/v{found[1]}/"
    kind = install_kind()
    return found[1], {name: files + name for name in ((*asset_names(kind), SUMS) if kind in ASSETS else ())}


def published_sha256(assets, name, version):
    """None for a release from before there was a list."""
    try:
        with _get(assets[SUMS]) as r:
            lines = r.read().decode("utf-8").splitlines()
    except (KeyError, urllib.error.HTTPError) as e:
        if getattr(e, "code", 404) != 404:  # (404: latest_from_page() can't know which files there are)
            raise
        if newer(version, LAST_WITHOUT_SUMS):
            raise BadDownload(f"v{version} has no {SUMS}") from e
        return None
    for line in lines:
        digest, _, file = line.partition("  ")
        if file == name:
            return digest.lower()
    raise BadDownload(f"{SUMS} doesn't list {name}")


def _sha256(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _download(url, dest, sha256=None):
    tmp = dest.with_name(dest.name + ".part")
    try:
        with _get(url, timeout=60) as r, open(tmp, "wb") as f:
            size, got = int(r.headers.get("Content-Length") or 0), 0
            while part := r.read(256 * 1024):
                f.write(part)
                got += len(part)
                _progress(got, size)
        if sha256 and _sha256(tmp) != sha256:
            raise BadDownload(f"{dest.name} doesn't match {SUMS}")
        tmp.replace(dest)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def _progress(got, size):
    """For the page, in steps of 5 %."""
    percent = got * 20 // size * 5 if size else 0
    if status["state"] == "updating" and percent > (status.get("percent") or 0):
        _set(percent=percent)


def _fail(title, hint, error, install=True):
    """title and hint: for the page. install: Try Again also installs, whatever "Update automatically" says."""
    _set(state="error", title=title, hint=hint, error=error, install=install, clicked=False)


def check_now(force=False):
    """The page's button: shows at once that it's looking."""
    if status["state"] in ("current", "available", "error"):
        _set(state="checking")
    check_once(force)


def try_again():
    if status.get("clicked"):
        _install_and_restart()
    else:
        check_now(force=bool(status.get("install")))


def _set(**kw):
    status.update(kw)
    try:
        hooks["changed"]()
    except Exception as e:
        _log("couldn't redraw the Updater page: %s", e)


# Linux and macOS


@contextlib.contextmanager
def _update_lock():
    """One update at a time. The programs an update starts hold the lock too: they go on when the proxy
    stops."""
    import fcntl

    DATA.mkdir(parents=True, exist_ok=True)
    with open(DATA / "update.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield lock


def swap(installed, new, spare):
    """Exchanges two folders in one step, so there is a whole oncord at any moment."""
    import ctypes

    libc = ctypes.CDLL(None)
    names = os.fsencode(installed), os.fsencode(new)
    try:
        if sys.platform == "darwin":
            failed = libc.renamex_np(*names, 2)  # RENAME_SWAP
        else:
            failed = libc.renameat2(-100, names[0], -100, names[1], 2)  # AT_FDCWD, RENAME_EXCHANGE
    except AttributeError:
        failed = True
    if failed:  # an old libc, or a file system that can't
        installed.rename(spare)
        try:
            new.rename(installed)
        except OSError:
            spare.rename(installed)
            raise
        spare.rename(new)


def _unpack(archive, folder):
    if archive.suffix == ".zip":  # macOS: ditto keeps file permissions, zipfile doesn't
        subprocess.run(["ditto", "-x", "-k", str(archive), str(folder)], check=True, timeout=120)
    else:
        with tarfile.open(archive) as t:
            t.extractall(folder, filter="data")


def _work_folder():
    """Beside the install: only a folder on the same file system can be swapped with it."""
    return ROOT.with_name(ROOT.name + ".oncord-update")


def clear_interrupted():
    """Deletes what an update that was cut short left behind."""
    if os.name != "nt" and _work_folder().exists():
        with _update_lock():
            if not (_work_folder() / "git-update.json").exists():  # (the launcher undoes that one)
                shutil.rmtree(_work_folder(), ignore_errors=True)


def apply_linux(url, version, sha256=None):
    work = _work_folder()
    new = work / "oncord"
    with _update_lock() as lock:

        def install_sh(folder, *options):
            subprocess.run(
                ["bash", str(folder / "install.sh"), *options],
                cwd=folder,
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                timeout=600,
                pass_fds=[lock.fileno()],
            )

        shutil.rmtree(work, ignore_errors=True)
        work.mkdir()
        try:
            archive = work / ("oncord.zip" if url.endswith(".zip") else "oncord.tar.gz")
            _download(url, archive, sha256)
            _unpack(archive, work)
            if not (new / "VERSION").exists() or not (new / "oncord").exists():
                raise RuntimeError("the download doesn't look like an oncord release")
            install_sh(new, "--prepare", str(ROOT))
            # whatever else is in the folder isn't ours to delete
            others = [str(p) for p in ROOT.iterdir() if p.name != ".venv" and not os.path.lexists(new / p.name)]
            if others:
                subprocess.run(["cp", "-a", *others, str(new)], check=True, timeout=600)
            os.sync()  # a power cut must not leave the new names with empty files
            swap(ROOT, new, work / "old")
            try:
                install_sh(ROOT, "--update", "--prepared")
            except BaseException:
                swap(ROOT, new, work / "old")
                raise
        finally:
            shutil.rmtree(work, ignore_errors=True)


# Windows


def apply_windows(url, version, sha256=None):
    UPDATE_DIR.mkdir(parents=True, exist_ok=True)
    exe = UPDATE_DIR / f"oncord-setup-{version}.exe"
    if not exe.exists() or (sha256 and _sha256(exe) != sha256):
        _download(url, exe, sha256)
    back = not newer(version, current_version())  # from a beta to the last full release
    PENDING.write_text(json.dumps({"version": version, "installer": str(exe), "back": back}))
    for old in UPDATE_DIR.glob("oncord-setup-*.exe"):  # betas would pile up
        if old != exe:
            with contextlib.suppress(OSError):
                old.unlink()


def drop_pending():
    """Forgets a waiting setup that the "Get beta versions" switch no longer allows."""
    try:
        p = json.loads(PENDING.read_text(encoding="utf-8"))
        unwanted = p.get("back") if hooks["test_versions"]() else is_beta(p["version"])
        if unwanted:
            PENDING.unlink()
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass


def pending_windows_update():
    """The installer the Windows launcher should run before starting, or None."""
    try:
        p = json.loads(PENDING.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    exe = Path(p.get("installer", ""))
    version, current = p.get("version"), current_version()
    if (newer(version, current) or (p.get("back") and version != current)) and exe.exists():
        return exe
    PENDING.unlink(missing_ok=True)  # already installed, or gone
    return None


def start_pending(options):
    """Starts the waiting setup. False if there is none or Windows won't start it; then oncord goes on as
    it is."""
    exe = pending_windows_update()
    if not exe:
        return False
    version = json.loads(PENDING.read_text(encoding="utf-8"))["version"]
    PENDING.unlink(missing_ok=True)  # one try: a failed install won't loop
    try:
        subprocess.Popen([str(exe), *options], creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))
    except OSError as e:
        if getattr(e, "winerror", None) in (4551, 1260):  # Smart App Control, a group policy
            BLOCKED.write_text(version, encoding="utf-8")
        return False
    return True


def start_repair(options):
    """Runs this version's own setup again, because its files don't belong together. False if it isn't here any more,
    or did that before and it didn't help."""
    version = current_version()
    exe = UPDATE_DIR / f"oncord-setup-{version}.exe"
    try:
        if not exe.exists() or (REPAIRED.exists() and REPAIRED.read_text(encoding="utf-8") == version):
            return False
        REPAIRED.write_text(version, encoding="utf-8")
        subprocess.Popen([str(exe), *options], creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))
    except OSError:
        return False
    return True


def blocked(version):
    """Did Windows refuse this version's setup within a day? After that it's worth another try."""
    try:
        return BLOCKED.read_text(encoding="utf-8") == version and time.time() - BLOCKED.stat().st_mtime < 86400
    except OSError:
        return False


BETA_WARNING = (
    "Beta versions are new and barely tested. Discord could break or not start. "
    "If it doesn't start, run the oncord installer: it brings the normal version back."
)
BETA_WARNING_GIT = (
    "Beta versions are new and barely tested. Discord could break or not start. "
    "To go back, switch this off and click Update Now."
)


def test_versions_changed(on):
    """The "Get beta versions" switch: gets the newest beta, or the newest full release again, for the next
    start."""
    if on:
        hooks["notify"](BETA_WARNING_GIT if install_kind() == "git" else BETA_WARNING)
    drop_pending()  # now, as check_once() may have to wait for a download
    check_once()


_one_check = threading.Lock()  # so the last click on a switch is also the last to install


def check_once(force=False):
    """force: also with automatic updates off."""
    with _one_check:
        _check(force)


def _check(force, again=False):
    global _checked_at
    _checked_at = time.time()
    kind = install_kind()
    if kind == "off":
        _set(state="off")
        return
    try:
        latest, assets = latest_release()
    except Exception as e:
        _log("couldn't check for updates: %s", e)
        _fail("Can't reach GitHub", "Check your internet connection", "GitHub couldn't be reached", install=False)
        return
    with contextlib.suppress(OSError):
        LAST_CHECK.parent.mkdir(parents=True, exist_ok=True)
        LAST_CHECK.write_text(json.dumps({"at": int(_checked_at), "latest": latest}))
    if kind == "windows":
        drop_pending()
    current = current_version()
    back = is_beta(current) and not is_beta(latest) and not hooks["test_versions"]()
    if not back and not newer(latest, current) and not (git_click() and _other_commit(latest, current)):
        clear_interrupted()
        _set(state="current", latest=latest, error=None, checked=time.strftime("%H:%M"))
        return
    if kind == "git":
        if force and git_click():
            _update_git(latest)
        else:
            _set(state="available", latest=latest)
            _offer(latest)
        return
    if not hooks["enabled"]() and not force and not back:  # (back: switching betas off asked for it)
        _set(state="available", latest=latest)
        return
    if status.get("state") == "ready" and status.get("latest") == latest:
        return
    if kind == "windows" and blocked(latest) and not force:
        _set(latest=latest)
        error = f"Windows (Smart App Control) blocked the update to v{latest}"
        _fail("Windows blocked the update", f"Smart App Control stopped v{latest}", error)
        return
    asset = next((a for a in asset_names(kind) if a in assets), None)
    if not asset:
        _set(state="available", latest=latest)
        return
    _set(state="updating", latest=latest, percent=None)
    _log("updating %s -> %s", current, latest)
    try:
        sha256 = published_sha256(assets, asset, latest)
        if not sha256:
            _log("v%s has no %s, so the download can't be checked", latest, SUMS)
        (apply_windows if kind == "windows" else apply_linux)(assets[asset], latest, sha256)
    except Exception as e:
        # a beta is deleted once the next one is out, maybe during the download
        gone = is_beta(latest) and getattr(e.__cause__ or e, "code", None) == 404
        _log("update %s: %s", "refused" if isinstance(e, BadDownload) else "failed", e)
        if gone and not again:
            return _check(force, again=True)
        if isinstance(e, BadDownload) and not gone:
            title = "The download was broken"
            error = f"The download of v{latest} isn't the file that was released, so it wasn't installed"
        else:
            title, error = "The update didn't work", f"The update to v{latest} didn't work"
        _fail(title, f"v{latest} wasn't installed", error)
        return
    _set(state="ready", latest=latest)
    hooks["notify"](
        f"oncord v{latest} is installed. Restart Discord to use it.", ("Restart Discord", apply_from_notification)
    )


def _other_commit(latest, current):
    """In a git checkout: does VERSION alone not tell that this is something else?"""
    if hooks["test_versions"]() and parse(BETA.sub(r"\1", latest)) != parse(current):
        return False
    import git_update

    try:
        return git_update.is_new(ROOT, latest)
    except (OSError, subprocess.SubprocessError) as e:
        _log("couldn't compare with v%s: %s", latest, e)
        return False


def _update_git(latest):
    import git_update

    _set(state="updating", latest=latest, percent=None)
    try:
        git_update.apply(latest)
    except git_update.Refused as e:
        _log("v%s not installed: %s", latest, e)
        _fail(f"v{latest} wasn't installed", str(e), f"oncord v{latest} wasn't installed. {e}")
    except Exception as e:
        _log("update failed: %s", git_update._why(e))
        hint = "Setting it up failed, so nothing was changed. The reason is in oncord.log"
        _fail(f"v{latest} wasn't installed", hint, f"oncord v{latest} wasn't installed. {hint}")
    else:
        _set(state="ready", latest=latest)


def _offer(latest):
    """A git checkout: one notification a day until it's updated."""
    told = DATA / "update-told"
    try:
        if told.read_text(encoding="utf-8") == latest and time.time() - told.stat().st_mtime < 86400:
            return
    except OSError:
        pass
    if hooks["enabled"]() and git_click():
        DATA.mkdir(parents=True, exist_ok=True)
        told.write_text(latest, encoding="utf-8")
        how = "Click Update Now on oncord's Updater page, or run oncord update in a terminal."
        hooks["notify"](f"oncord v{latest} is out.", ("Update Now", apply_from_notification), how)


def can_apply():
    """Can the page's button install the update, or restart Discord on it?"""
    return (install_kind() in ("linux", "windows") or git_click()) and status["state"] in ("available", "ready")


def apply_now():
    """Install the newest version if needed, then restart Discord through oncord."""
    if can_apply():
        _install_and_restart()


def apply_from_notification():
    """Its button: works whatever a later check found, and tells what went wrong without the page."""
    if status["state"] in ("updating", "restarting"):
        return
    _install_and_restart()
    if status["state"] == "error":
        hooks["notify"](f"{status['error']}.")
    elif status["state"] == "current":
        hooks["notify"](f"You have the newest version, oncord v{current_version()}.")


def _install_and_restart():
    if status["state"] != "ready":
        check_now(force=True)
    if status["state"] == "current" and RUNNING not in (None, current_version()):
        _set(state="ready")  # it was installed in another way meanwhile
    if status["state"] == "error":
        _set(clicked=True)  # Try Again finishes this
    if status["state"] == "ready":
        _set(state="restarting")
        _log("restarting Discord on v%s", status.get("latest"))
        hooks["restart"]()


CHECK = ("check_updates", "Check for Updates")
AGAIN = ("try_again", "Try Again")


def strip():
    """The top of the Updater page: (bunny, headline, small line, the button's action, its label)."""
    s, latest = status["state"], f"v{status.get('latest')}"
    if s == "checking":
        return "think", "Looking for updates\u2026", "", "", ""
    if s == "current":
        return "party", "You're up to date", f"checked at {status['checked']}" if status.get("checked") else "", *CHECK
    if s == "available":
        how = {
            "git": "" if git_click() else "Get it with git pull",
            "macos": "Switch on Update automatically to get it",
        }
        button = ("apply_update", "Update Now") if can_apply() else CHECK
        return "hype", f"{latest} is here", how.get(install_kind(), ""), *button
    if s == "updating":
        done = status.get("percent")
        if done == 100:
            return "nom", f"Installing {latest}\u2026", "", "", ""
        return "nom", f"Downloading {latest}\u2026" + (f" {done}%" if done else ""), "", "", ""
    if s == "ready":
        button = ("apply_update", "Restart Discord") if can_apply() else ("", "")
        return "dance", "Restart Discord to finish", f"{latest} is ready", *button
    if s == "restarting":
        return "dance", "Restarting Discord\u2026", f"{latest} is next", "", ""
    if s == "off":
        return "sleep", "Updates are off", "This install doesn't update itself", "", ""
    return "confused", status.get("title") or "That didn't work", status.get("hint") or "", *AGAIN


def about_lines():
    """The Updater page's lines: the version, the status in one sentence, then what the page is made of."""
    v = current_version()
    s, latest = status["state"], status.get("latest")
    kind = install_kind()
    lines = [f"oncord v{v}"]
    if s == "checking":
        lines.append("Asking GitHub for the newest version...")
    elif s == "current":
        lines.append(
            "You have the newest version" + (f", checked at {status['checked']}." if status.get("checked") else ".")
        )
    elif s == "available" and kind == "git" and not git_click():
        lines.append(f"v{latest} is out. Update this checkout with git pull.")
    elif s == "available":
        lines.append(f"v{latest} is out.")
    elif s == "updating":
        lines.append(f"Downloading v{latest}...")
    elif s == "ready":
        lines.append(f"v{latest} is ready. Restart Discord to use it.")
    elif s == "restarting":
        lines.append(f"Restarting Discord with v{latest}...")
    elif s == "off":
        lines.append("Updates are off for this install.")
    else:
        lines.append(f"{status.get('error')}.")
    if can_apply():
        lines.append("!apply")  # an update waits: the button in the strip gets it
    lines += [
        f"!{key} {text}" for key, text in zip(("bunny", "title", "line", "do", "button"), strip(), strict=True) if text
    ]
    if is_beta(v):
        lines.append("!beta")
    waits = s in ("ready", "restarting") and latest
    for version, changes in (
        coming(latest) if waits else news(v)
    ):  # the page shows "*" as a heading and "-" as a list item
        lines.append(f"*What's new in v{version}")
        lines += ["-" + c for c in changes]
    return lines


def _changelog():
    """core/changelog.txt as [(version, [change])], newest first."""
    for d in (Path(__file__).resolve().parent, BUNDLE / "core", ROOT / "core"):
        try:
            text = (d / "changelog.txt").read_text(encoding="utf-8")
        except OSError:
            continue
        out = []
        for line in map(str.strip, text.splitlines()):
            if line.startswith("v") and line[1:2].isdigit():
                out.append((line[1:], []))
            elif line and not line.startswith("#") and out:
                out[-1][1].append(line)
        return out
    return []


def news(version, most=2):
    """[(version, its changes)], this one and the one before. A beta has the changes of the release it's for."""
    log, beta = _changelog(), BETA.fullmatch(version)
    release = beta[1] if beta else version
    at = next((i for i, (v, _) in enumerate(log) if v == release), len(log))
    return [(version if v == release else v, changes) for v, changes in log[at : at + most]]


def coming(version):
    """As news(), for the version a restart brings. On Linux and macOS its changelog.txt is already in place. A Windows
    setup can't be read, so there it's the release's own text; [] without one."""
    if install_kind() != "windows":
        return news(version, most=1)
    return [(version, release_notes[version])] if release_notes.get(version) else []


_checked_at = 0.0


def _opened():
    try:
        return OPENED.stat().st_mtime_ns
    except OSError:
        return 0


def _known():
    """The proxy ends with Discord, so it may have looked a moment ago. If this version was the newest then, that still
    counts and GitHub isn't asked again."""
    global _checked_at
    try:
        last = json.loads(LAST_CHECK.read_text(encoding="utf-8"))
        at, latest = last["at"], last["latest"]
        if install_kind() == "off" or latest != current_version() or not 0 <= time.time() - at < SOON:
            return False
        checked = time.strftime("%H:%M", time.localtime(at))
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        return False
    _checked_at = at
    _set(state="current", latest=latest, error=None, checked=checked)
    return True


def _due(seen):
    """Time to look again? seen: _opened() at the last look."""
    passed = time.time() - _checked_at
    offline = status["state"] == "error" and not status.get("install")
    wait = SOON if offline or _opened() != seen else CHECK_EVERY
    return passed >= wait or passed < 0  # (below 0: the clock was set back)


def _loop():
    seen = 0 if _known() else _opened()  # 0: this start still gets its look, once SOON is over
    while True:
        time.sleep(5)  # at first: let Discord connect
        if not _due(seen):
            continue
        seen = _opened()
        try:
            check_once()
        except Exception as e:
            _log("check failed: %s", e)


def start():
    global RUNNING
    RUNNING = current_version()
    threading.Thread(target=_loop, daemon=True, name="oncord-updater").start()
