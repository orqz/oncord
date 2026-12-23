# SPDX-License-Identifier: GPL-3.0-or-later

import contextlib
import hashlib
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

FROZEN = getattr(sys, "frozen", False)
_EXE_DIR = Path(sys.executable).resolve().parent
ROOT = (_EXE_DIR.parent if _EXE_DIR.name == "proxy" else _EXE_DIR) if FROZEN else Path(__file__).resolve().parent.parent
BUNDLE = Path(getattr(sys, "_MEIPASS", ROOT))  # holds VERSION in a PyInstaller build

DATA = paths.program_data_dir()
UPDATE_DIR = DATA / "update"
BLOCKED = UPDATE_DIR / "blocked.txt"  # Windows: the version whose setup Windows refused to start
PENDING = UPDATE_DIR / "pending.json"  # Windows: {"version": "0.1.3", "installer": "..."}

hooks = {
    "enabled": lambda: True,  # the "Update automatically" setting
    "test_versions": lambda: False,  # the "Get beta versions" setting
    "notify": lambda text: None,  # tell the user
    "restart": lambda: None,  # restart Discord through oncord
    "changed": lambda: None,  # status changed: redraw the About tab
    "log": None,
}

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
    beta = BETA.fullmatch(str(v).strip())
    return (parse(beta[1]), 0, int(beta[2])) if beta else (parse(v), 1, 0)


def newer(latest, current):
    return order(latest) > order(current)


def is_beta(v):
    return bool(BETA.fullmatch(str(v).strip()))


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


ASSETS = {
    "linux": ("oncord-update-linux.tar.gz", "oncord-linux.tar.gz"),
    "macos": ("oncord-update-macos.zip", "oncord-macos.zip"),
    "windows": ("oncord-update-windows.exe", "oncord-setup.exe"),
}
WINDOWS_ARM64_ASSET = "oncord-update-windows-arm64.exe"


SUMS = "SHA256SUMS"  # in each release: "<sha256>  <file name>" per line
LAST_WITHOUT_SUMS = "0.2.1"


class BadDownload(RuntimeError):
    """The file isn't the one the release was published with."""


def windows_arm64():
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
    return data["tag_name"].lstrip("vV"), assets


def latest_from_page():
    with _get(f"https://github.com/{REPO}/releases/latest") as r:
        found = re.search(r"/releases/tag/v([^/?#]+)$", r.geturl())
    if not found:
        raise ValueError("no release on that page")
    files = f"https://github.com/{REPO}/releases/download/v{found[1]}/"
    kind = install_kind()
    return found[1], {name: files + name for name in ((*asset_names(kind), SUMS) if kind in ASSETS else ())}


def published_sha256(assets, name, version):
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
            shutil.copyfileobj(r, f)
        if sha256 and _sha256(tmp) != sha256:
            raise BadDownload(f"{dest.name} doesn't match {SUMS}")
        tmp.replace(dest)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def _set(**kw):
    status.update(kw)
    try:
        hooks["changed"]()
    except Exception as e:
        _log("couldn't redraw the Updater page: %s", e)


# Linux and macOS


@contextlib.contextmanager
def _update_lock():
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


def test_versions_changed(on):
    if on:
        hooks["notify"](BETA_WARNING)
    drop_pending()  # now, as check_once() may have to wait for a download
    check_once()


_one_check = threading.Lock()  # so the last click on a switch is also the last to install


def check_once(force=False):
    with _one_check:
        _check(force)


def _check(force, again=False):
    kind = install_kind()
    if kind == "off":
        _set(state="off")
        return
    try:
        latest, assets = latest_release()
    except Exception as e:
        _log("couldn't check for updates: %s", e)
        _set(state="error", error="GitHub couldn't be reached")
        return
    if kind == "windows":
        drop_pending()
    current = current_version()
    back = is_beta(current) and not is_beta(latest) and not hooks["test_versions"]()
    if not back and not newer(latest, current):
        clear_interrupted()
        _set(state="current", latest=latest, error=None, checked=time.strftime("%H:%M"))
        return
    if kind == "git":
        _set(state="available", latest=latest)
        return
    if not hooks["enabled"]() and not force and not back:  # (back: switching betas off asked for it)
        _set(state="available", latest=latest)
        return
    if status.get("state") == "ready" and status.get("latest") == latest:
        return
    if kind == "windows" and blocked(latest) and not force:
        _set(state="error", latest=latest, error=f"Windows (Smart App Control) blocked the update to v{latest}")
        return
    asset = next((a for a in asset_names(kind) if a in assets), None)
    if not asset:
        _set(state="available", latest=latest)
        return
    _set(state="updating", latest=latest)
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
            error = f"The download of v{latest} isn't the file that was released, so it wasn't installed"
        else:
            error = f"The update to v{latest} didn't work"
        _set(state="error", error=error)
        return
    _set(state="ready", latest=latest)
    hooks["notify"](f"oncord v{latest} is installed. Restart Discord to use it.")


def can_apply():
    return install_kind() in ("linux", "windows") and status["state"] in ("available", "ready")


def apply_now():
    if not can_apply():
        return
    if status["state"] == "available":
        check_once(force=True)
    if status["state"] == "ready":
        _set(state="restarting")
        _log("restarting Discord on v%s", status.get("latest"))
        hooks["restart"]()


def about_lines():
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
    elif s == "available" and kind == "git":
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
        lines.append("!apply")
    changes = whats_new(v)
    if changes:  # the page shows "*" as a heading and "-" as a list item
        lines.append(f"*What's new in v{v}")
        lines += ["-" + c for c in changes]
    return lines


def whats_new(version):
    beta = BETA.fullmatch(version)
    version = beta[1] if beta else version
    for d in (Path(__file__).resolve().parent, BUNDLE / "core", ROOT / "core"):
        try:
            text = (d / "changelog.txt").read_text(encoding="utf-8")
        except OSError:
            continue
        out, mine = [], False
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("v") and line[1:2].isdigit():
                if mine:
                    break
                mine = line[1:] == version
            elif mine:
                out.append(line)
        return out
    return []


def _loop():
    time.sleep(5)  # let Discord connect first
    while True:
        try:
            check_once()
        except Exception as e:
            _log("check failed: %s", e)
        time.sleep(CHECK_EVERY)


def start():
    threading.Thread(target=_loop, daemon=True, name="oncord-updater").start()
