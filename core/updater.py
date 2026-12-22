# SPDX-License-Identifier: GPL-3.0-or-later

import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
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
PENDING = UPDATE_DIR / "pending.json"  # Windows: {"version": "0.1.3", "installer": "..."}

hooks = {
    "enabled": lambda: True,  # the "Update automatically" setting
    "test_versions": lambda: False,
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
    except Exception:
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
    fit = [r for r in releases if not r.get("draft") and (BETA.fullmatch(r["tag_name"]) or not r.get("prerelease"))]
    return max(fit, key=lambda r: order(r["tag_name"]), default=None)


def latest_release():
    """-> (version, {asset name: download url})"""
    data = None
    if hooks["test_versions"]():
        with _get(API_ALL) as r:
            data = newest(json.load(r))
    if not data:
        with _get(API) as r:
            data = json.load(r)
    assets = {a["name"]: a["browser_download_url"] for a in data.get("assets", [])}
    return data["tag_name"].lstrip("vV"), assets


def _download(url, dest):
    tmp = dest.with_name(dest.name + ".part")
    with _get(url, timeout=60) as r, open(tmp, "wb") as f:
        shutil.copyfileobj(r, f)
    tmp.replace(dest)


def _set(**kw):
    status.update(kw)
    try:
        hooks["changed"]()
    except Exception:
        pass


# ---------------------------------------------------------- Linux and macOS


def apply_linux(url, version):
    with tempfile.TemporaryDirectory(prefix="oncord-update-") as tmp:
        tmp = Path(tmp)
        if url.endswith(".zip"):
            # macOS: ditto keeps file permissions, zipfile doesn't
            _download(url, tmp / "oncord.zip")
            subprocess.run(["ditto", "-x", "-k", str(tmp / "oncord.zip"), str(tmp)], check=True, timeout=120)
        else:
            _download(url, tmp / "oncord.tar.gz")
            with tarfile.open(tmp / "oncord.tar.gz") as t:
                t.extractall(tmp, filter="data")
        new = tmp / "oncord"
        if not (new / "VERSION").exists() or not (new / "oncord").exists():
            raise RuntimeError("the download doesn't look like an oncord release")
        for entry in new.iterdir():
            dest = ROOT / entry.name
            if dest.is_dir() and not dest.is_symlink():
                shutil.rmtree(dest)
            elif dest.exists() or dest.is_symlink():
                dest.unlink()
            shutil.move(str(entry), str(dest))
    subprocess.run(
        ["bash", str(ROOT / "install.sh"), "--update"],
        cwd=ROOT,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        timeout=600,
    )


# ---------------------------------------------------------------- Windows


def apply_windows(url, version):
    UPDATE_DIR.mkdir(parents=True, exist_ok=True)
    exe = UPDATE_DIR / f"oncord-setup-{version}.exe"
    if not exe.exists():
        _download(url, exe)
    PENDING.write_text(json.dumps({"version": version, "installer": str(exe)}))


def pending_windows_update():
    """The installer the Windows launcher should run before starting, or None."""
    try:
        p = json.loads(PENDING.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    exe = Path(p.get("installer", ""))
    if newer(p.get("version"), current_version()) and exe.exists():
        return exe
    PENDING.unlink(missing_ok=True)  # already installed, or gone
    return None


def test_versions_changed(on):
    if not on:
        try:
            if BETA.fullmatch(json.loads(PENDING.read_text(encoding="utf-8"))["version"]):
                PENDING.unlink()
        except (OSError, ValueError, KeyError, TypeError):
            pass
    check_once()


def check_once(force=False):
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
    current = current_version()
    if not newer(latest, current):
        _set(state="current", latest=latest, error=None, checked=time.strftime("%H:%M"))
        return
    if kind == "git":
        _set(state="available", latest=latest)
        return
    if not hooks["enabled"]() and not force:
        _set(state="available", latest=latest)
        return
    if status.get("state") == "ready" and status.get("latest") == latest:
        return
    asset = next((a for a in asset_names(kind) if a in assets), None)
    if not asset:
        _set(state="available", latest=latest)
        return
    _set(state="updating", latest=latest)
    _log("updating %s -> %s", current, latest)
    try:
        (apply_windows if kind == "windows" else apply_linux)(assets[asset], latest)
    except Exception as e:
        _log("update failed: %s", e)
        _set(state="error", error=f"The update to v{latest} didn't work")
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
