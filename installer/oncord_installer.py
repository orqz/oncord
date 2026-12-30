# SPDX-License-Identifier: GPL-3.0-or-later
"""oncord's installer: a small window with Install, Repair and Uninstall. Backend has no window in it, so tests can
drive it; ONCORD_INSTALLER_SOURCE=<folder> replaces GitHub there."""

import base64
import hashlib
import json
import os
import queue
import re
import shutil
import signal
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

if not getattr(sys, "frozen", False):
    sys.path.append(str(Path(__file__).resolve().parent.parent / "core"))
import windows_processes

import discord_installs
import install_folder
import launcher
import phoenix_download
import updater

REPO = "orqz/oncord"
WINDOWS = sys.platform == "win32"
MAC = sys.platform == "darwin"
HERE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SUMS = "SHA256SUMS"  # in each release: "<sha256>  <file name>" per line
LAST_WITHOUT_SUMS = "0.2.1"
# for one of Discord's test versions
NOTES = {
    discord_installs.CANARY: "This is Discord Canary, Discord's test version. It changes almost every day, so oncord's "
    "own pages, buttons and menus can be missing there. Everything works in the normal Discord.",
    discord_installs.PTB: "This is Discord PTB, which gets updates before the normal Discord. After an update, parts of "
    "oncord can be missing there for a while.",
}


# where a Linux keeps the certificates it trusts, as in launchers/common.sh
CERTIFICATES = (
    "/etc/ssl/certs/ca-certificates.crt",
    "/etc/pki/tls/certs/ca-bundle.crt",
    "/etc/ssl/ca-bundle.pem",
    "/etc/ssl/cert.pem",
)


def use_system_certificates():
    """The bundled Python has no CA list, and a fresh Windows only fetches a root certificate when Windows itself
    verifies: plain urllib fails with CERTIFICATE_VERIFY_FAILED."""
    try:
        import truststore

        truststore.inject_into_ssl()
    except ImportError:
        file = next((f for f in CERTIFICATES if Path(f).is_file()), None)
        if file and not os.environ.get("SSL_CERT_FILE"):
            ssl._create_default_https_context = lambda: ssl.create_default_context(cafile=file)


def use_system_libraries():
    """Programs we start must not use the libraries packed in this one."""
    for name in ("LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH"):
        before = os.environ.pop(name + "_ORIG", None)
        if getattr(sys, "frozen", False):
            os.environ.pop(name, None)
        if before:
            os.environ[name] = before
    if WINDOWS and getattr(sys, "frozen", False):  # PyInstaller has Windows look for DLLs in our folder too
        import ctypes

        ctypes.windll.kernel32.SetDllDirectoryW(None)


def windows_arm64():
    """Asks Windows, as this x64 program may run emulated."""
    if not WINDOWS:
        return False
    try:
        import ctypes
        from ctypes import wintypes

        proc, native = wintypes.USHORT(), wintypes.USHORT()
        if ctypes.windll.kernel32.IsWow64Process2(wintypes.HANDLE(-1), ctypes.byref(proc), ctypes.byref(native)):
            return native.value == 0xAA64
    except (AttributeError, OSError):  # an older Windows
        pass
    arch = os.environ.get("PROCESSOR_ARCHITEW6432") or os.environ.get("PROCESSOR_ARCHITECTURE", "")
    return arch.upper() == "ARM64"


def why_offline(error):
    reason = getattr(error, "reason", error)
    if isinstance(error, urllib.error.HTTPError):
        return f"GitHub answered with error {error.code}"
    if isinstance(reason, ssl.SSLError):
        return "the secure connection failed (an antivirus, a VPN or a wrong clock can cause this)"
    if isinstance(reason, TimeoutError):
        return "GitHub took too long to answer"
    return "no connection to github.com"


def blocked_by_windows(error):
    """1260 is a group policy, the others Smart App Control or a company's rule: 4556 to 4559 and 4580 to 4582 say what
    Microsoft's servers think of the file, as "malicious" (4556)."""
    return getattr(error, "winerror", None) in (1260, 4551, *range(4556, 4560), *range(4580, 4583))


BLOCKED = (
    "Windows blocked oncord's setup. Smart App Control does this to programs without a paid signature, "
    "and oncord doesn't have one yet. Nothing on this PC was changed by the setup."
)


def windows_setup_names():
    """Best first: ARM64 on Windows on ARM, then x64 (new name, then old)."""
    names = ("oncord-update-windows.exe", "oncord-setup.exe")
    return ("oncord-update-windows-arm64.exe",) + names if windows_arm64() else names


def version_key(path):
    return [int(n) for n in re.findall(r"\d+", Path(path).name)] or [0]


class Backend:
    def __init__(self, log=print, step=None):
        self.log = log
        self.step = step or (lambda text, pct=None: None)
        home = Path.home()
        if WINDOWS:
            local = Path(os.environ.get("LOCALAPPDATA", home))
            self.data = local / "oncord"
        else:
            self.data = Path(os.environ.get("XDG_DATA_HOME") or home / ".local/share") / "oncord"
        self.wanted = None  # a folder the user chose, until oncord is in it
        self.bin = Path(os.environ.get("XDG_BIN_HOME") or home / ".local/bin")
        self.cancelled = threading.Event()
        self.newest = ""  # the newest normal version: "" isn't looked up yet, None can't be found out

    @property
    def dest(self):
        if WINDOWS or MAC:
            return self.data / "app"
        return self.wanted or install_folder.current()

    def choose(self, folder):
        """For the next install. Refused if oncord can't go there."""
        wanted = install_folder.choose(folder)
        self.wanted = wanted if wanted != install_folder.current() or install_folder.missing() else None

    def _check_folder(self):
        """Again right before an install: a disk can be gone since."""
        if WINDOWS or MAC or self.from_source(self.root()):
            return
        self._finish_move()
        install_folder.ready(install_folder.current())
        gone = None if self.wanted else install_folder.missing()
        if gone:
            raise install_folder.Refused(gone)
        if not install_folder.is_default(self.dest):
            install_folder.check(self.dest)
            self.look_up()
            if self._too_old():
                raise install_folder.Refused(f"{install_folder.NOT_YET} Nothing was changed.")

    def look_up(self):
        try:
            self.newest = None if os.environ.get("ONCORD_INSTALLER_SOURCE") else self.latest_release()
        except Exception:  # the download says why
            self.newest = None

    def _too_old(self):
        """Does the newest normal version only work in the default folder?"""
        return bool(self.newest) and updater.newer(updater.FIRST_IN_FOLDER, self.newest)

    def _finish_move(self):
        """One that was cut short."""
        if WINDOWS or MAC or not install_folder.moving():
            return
        with updater._update_lock():
            try:
                install_folder.finish(self.log)
            except install_folder.Refused as e:  # both copies stay
                self.log(str(e))

    def discord(self):
        """The normal one if it has Phoenix, else Discord PTB, else None."""
        return discord_installs.used()

    def latest_release(self):
        """The newest release's version, e.g. "0.1.1".

        From where github.com's "latest release" page leads: the API allows 60 requests an hour per address, which
        people behind one VPN share.
        """
        req = urllib.request.Request(
            f"https://github.com/{REPO}/releases/latest", headers={"User-Agent": "oncord-installer"}
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            found = re.search(r"/releases/tag/v([^/?#]+)$", r.geturl())
        if not found:
            raise ValueError("no release on that page")
        return found[1]

    def phoenix(self):
        """(version, path), or None."""
        discord = self.discord()
        if not discord:
            return None
        folder = discord_installs.phoenixes(discord)[0][0]
        return discord_installs.version(folder), folder

    def root(self):
        if WINDOWS:
            try:
                import winreg

                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\oncord") as k:
                    root = Path(winreg.QueryValueEx(k, "InstallDir")[0])
            except OSError:
                root = self.dest
            return root if (root / "oncord.exe").exists() else None
        scripts = [self.bin / "oncord"]
        # or the folder the launcher entries run (a checkout used without the link)
        apps = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "applications"
        for entry in (apps / "discord.desktop", apps / "oncord.desktop"):
            try:
                for line in entry.read_text(encoding="utf-8").splitlines():
                    if line.startswith("Exec="):
                        scripts.append(Path(line[5:].split(" --")[0].strip().strip('"')))
            except OSError:
                pass
        for script in scripts:
            if script.name == "oncord" and script.exists():
                target = script.resolve()
                root = target.parent.parent if target.parent.name == "macos" else target.parent
                if (root / "VERSION").exists():
                    return root
        return self.dest if (self.dest / "VERSION").exists() else None

    def from_source(self, root):
        """A developer's git checkout: never downloaded over or deleted."""
        return root is not None and (root / ".git").exists()

    def version(self, root):
        try:
            return (root / "VERSION").read_text(encoding="utf-8").strip()
        except OSError:
            return "?"

    def injected(self):
        return (self.data / "launcher.json").exists()

    def leave_betas(self):
        """Or oncord would soon go back to a beta."""
        (self.data / "update" / "pending.json").unlink(missing_ok=True)
        settings = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "oncord/settings.json"
        try:
            data = json.loads(settings.read_bytes())
            if not data.get("test_versions"):
                return
            data["test_versions"] = False
            fd, new = tempfile.mkstemp(dir=settings.parent)  # only this user may read it
            with open(fd, "w", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
            os.replace(new, settings)
        except FileNotFoundError:
            return
        except (OSError, ValueError, AttributeError) as e:
            self.log(f"couldn't switch beta versions off: {e}")
            return
        self.log("switched beta versions off")

    def state(self):
        root, discord = self.root(), self.discord()
        return {
            "phoenix": self.phoenix(),
            "discord": discord.label if discord else None,
            "note": NOTES.get(discord),
            "root": root,
            "version": self.version(root) if root else None,
            "injected": self.injected(),
            "source": self.from_source(root),
            **self._folder_state(root),
        }

    def _folder_state(self, root):
        """folder: None if there is no choice. from: where oncord is, if that's another folder."""
        if WINDOWS or MAC or self.from_source(root):
            return {"folder": None, "default": True, "from": None, "missing": None, "unlisted": False, "choice": False}
        now = install_folder.current()
        moves = self.wanted and not install_folder.same(self.wanted, now) and root
        return {
            "folder": self.dest,
            "default": install_folder.is_default(self.dest),
            "from": root if moves else None,
            "missing": None if self.wanted else install_folder.missing(),
            "unlisted": not self.wanted and install_folder.unlisted(now),
            "choice": self.newest != "" and not self._too_old(),
        }

    def open_discord(self):
        root = self.root()
        if WINDOWS and root:
            cmd = [root / "oncord.exe"]
        elif MAC:
            app = Path.home() / "Applications/oncord.app"
            name = (self.discord() or discord_installs.STABLE).label
            cmd = ["open", app if app.exists() else "-a", *([] if app.exists() else [name])]
        else:
            command = (self.discord() or discord_installs.STABLE).command
            wrapper = self.bin / command
            cmd = [wrapper] if wrapper.exists() else ([root / "oncord", "--discord"] if root else [command])
        subprocess.Popen(
            [str(c) for c in cmd],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=NO_WINDOW,
            start_new_session=not WINDOWS,
        )

    def close_discord(self):
        """By their exact names: of Discord, Discord PTB and Discord Canary only those oncord uses or used close."""
        before = discord_installs.recorded(self.data / "launcher.json")
        ours = dict.fromkeys(d for d in (self.discord() or discord_installs.STABLE, before) if d)
        if WINDOWS:
            names = [f"{d.program}.exe" for d in ours]
            names += ["oncord.exe", "oncord-proxy.exe", "oncord-inject.exe", "oncord-inject-arm64.exe"]
            closed = [windows_processes.end(pid) for name in names for pid in windows_processes.called(name)]
            return self._closed(any(closed))
        elif MAC:
            cmds = [["pkill", "-9", "-x", d.label] for d in ours]
            cmds.append(["pkill", "-9", "-f", "oncord.app/Contents/MacOS/"])
        else:
            cmds = [["pkill", "-9", "-x", d.program] for d in ours]  # the classic clients
            pids = phoenix_download.phoenix_pids([d for d in discord_installs.ALL if d not in ours])
            if pids:
                cmds.insert(0, ["kill", "-9", *map(str, pids)])
        closed = False
        for c in cmds:
            try:
                r = subprocess.run(
                    c,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    stdin=subprocess.DEVNULL,
                    timeout=15,
                )
                closed |= r.returncode == 0
            except (OSError, subprocess.TimeoutExpired):
                pass
        return self._closed(closed)

    def _closed(self, closed):
        if closed:
            self.log("closed Discord")
            time.sleep(1)  # let Windows release the files
        return closed

    def run(self, cmd, **kw):
        self.log("$ " + " ".join(str(c) for c in cmd))
        p = subprocess.Popen(
            [str(c) for c in cmd],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            text=True,
            errors="replace",
            creationflags=NO_WINDOW,
            **kw,
        )
        for line in p.stdout:
            line = line.rstrip()
            if line:
                self.log("  " + line)
        if p.wait() != 0:
            raise RuntimeError(f"{Path(str(cmd[0])).name} failed (exit {p.returncode})")

    def fetch(self, names, folder):
        source = os.environ.get("ONCORD_INSTALLER_SOURCE")
        if source:
            name = next((n for n in names if (Path(source) / n).exists()), names[0])
            dest = Path(folder) / name
            shutil.copy(Path(source) / name, dest)
            sums = Path(source) / SUMS
            self._check(dest, sums.read_text(encoding="utf-8") if sums.exists() else None)
            return dest
        for name in names:
            try:
                dest = self._download(name, Path(folder) / name)
            except urllib.error.HTTPError as e:
                if e.code != 404 or name == names[-1]:
                    raise
            else:
                self._check(dest, self._sums())
                return dest

    def _sums(self):
        """None for a release from before there was one."""
        url = f"https://github.com/{REPO}/releases/latest/download/{SUMS}"
        req = urllib.request.Request(url, headers={"User-Agent": "oncord-installer"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
        version = self.latest_release()
        if version_key(version) > version_key(LAST_WITHOUT_SUMS):
            raise RuntimeError(
                f"oncord v{version} has no {SUMS}, so its files can't be checked. Nothing was installed."
            )
        return None

    def _check(self, file, sums):
        if sums is None:
            self.log(f"this release has no {SUMS}: {file.name} wasn't checked")
            return
        listed = {
            name.strip().lstrip("*"): digest.lower()
            for digest, _, name in (x.partition(" ") for x in sums.splitlines())
        }
        digest = hashlib.sha256(file.read_bytes()).hexdigest()
        if listed.get(file.name) != digest:
            file.unlink()
            raise RuntimeError(
                f"{file.name} isn't the file oncord released, so it wasn't installed. Try again in a while."
            )
        self.log(f"checked {file.name}")

    def _download(self, name, dest):
        url = f"https://github.com/{REPO}/releases/latest/download/{name}"
        self.log(f"downloading {name}")
        self.step("Downloading oncord", 0)
        req = urllib.request.Request(url, headers={"User-Agent": "oncord-installer"})
        with urllib.request.urlopen(req, timeout=60) as r, open(dest, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            done, shown = 0, -1
            while chunk := r.read(1 << 16):
                f.write(chunk)
                done += len(chunk)
                if total and done * 10 // total != shown:
                    shown = done * 10 // total
                    self.log(f"  {done * 100 // total}%")
                if total:
                    self.step(f"Downloading oncord  ·  {done >> 20} / {total >> 20} MB", done * 100 // total)
        return dest

    def launcher(self, root, cmd):
        if WINDOWS:
            self.run([root / "oncord.exe", cmd])
            return
        own = (root / "python/bin/python", root / ".venv/bin/python")
        self.run([next((p for p in own if p.exists()), "python3"), "-s", root / "core/launcher.py", cmd])

    # the buttons

    def get_phoenix(self, force=False, downloaded=lambda: None):
        """downloaded() runs before oncord is installed: from there on it can't be cancelled."""
        self._check_folder()
        self.cancelled.clear()
        self.step("Closing Discord")
        phoenix_download.close(force)
        folder = phoenix_download.download(self.log, self.step, self.cancelled)
        self.log(f"Discord downloaded {folder}")
        phoenix_download.close()
        downloaded()
        try:
            self.install()
        except Exception as e:
            raise RuntimeError(
                f"Phoenix is downloaded, but oncord couldn't be installed: {e}. Discord opens as it did before."
            ) from e

    def install(self):
        self._check_folder()
        if WINDOWS or MAC or install_folder.is_default(self.dest):  # else once the release is known to work there
            self.close_discord()
        if not self.phoenix():
            self.log(
                "note: no Discord Phoenix found yet. oncord installs anyway; open Discord once so it downloads Phoenix."
            )
        root = self.root()
        if WINDOWS:
            self.leave_betas()
            return self._install_windows()
        if self.from_source(root):
            self.log(
                f"oncord runs from a source folder ({root}); update it with git. Only setting up the Discord launcher."
            )
        else:
            root = self._install_posix()
        self.step("Connecting Discord to oncord")
        self.launcher(root, "inject")
        self.log("done: starting Discord now opens it with oncord.")

    repair = install

    def _install_windows(self):
        with tempfile.TemporaryDirectory() as tmp:
            setup = self.fetch(windows_setup_names(), tmp)
            self.log("installing")
            self.step("Installing")
            try:
                self.run([setup, "/S"])
            except OSError as e:
                if blocked_by_windows(e):
                    raise RuntimeError(BLOCKED) from e
                raise
        root = self.root()
        if not root:
            raise RuntimeError("the setup finished but oncord.exe isn't there")
        self.step("Connecting Discord's shortcuts to oncord")
        self.launcher(root, "inject")
        self.log("done: Discord's shortcuts now open it with oncord.")

    def _install_posix(self):
        """The new version is set up beside the one that is there, then the two change places in one step."""
        dest, before = self.dest, None if MAC else install_folder.current()
        chosen = not MAC and not install_folder.is_default(dest)
        work = self._beside("oncord-update")
        new = work / "oncord"
        with updater._update_lock() as lock:  # not while oncord is updating itself
            if not chosen:
                self._put_back()
            install_folder.clear(dest)
            if before:
                install_folder.begin(before, dest)
            work.mkdir()
            try:
                archive = self.fetch(updater.asset_names("macos" if MAC else "linux"), work)
                self.log("unpacking")
                self.step("Unpacking")
                updater._unpack(archive, work)
                if not (new / "VERSION").exists():
                    raise RuntimeError(f"{archive.name} doesn't look like an oncord release")
                if chosen:
                    if not (new / "core/install_folder.py").exists():
                        raise install_folder.Refused(f"{install_folder.NOT_YET} Nothing was changed.")
                    self.close_discord()
                    install_folder.relist(dest)
                self.log("setting up (install.sh)")
                self.step("Setting up")
                self.run(["bash", new / "install.sh", "--prepare", dest], cwd=new, pass_fds=[lock.fileno()])
                if before and not (new / install_folder.LIST).exists():
                    install_folder.carry(dest, new)
                self.leave_betas()
                os.sync()  # a power cut must not leave the new names with empty files
                self._swap(dest, new, work / "old", before)
            except Exception:
                if before and not install_folder.same(before, dest):  # else it's of a move before this
                    install_folder.end()
                raise
            finally:
                install_folder.clear(dest)
            if before:
                self._moved(before, dest)
        return dest

    def _swap(self, dest, new, spare, before):
        first = not dest.exists() or not any(dest.iterdir())
        if first:
            new.rename(dest)
        else:
            updater.swap(dest, new, spare)
        try:
            if before:
                install_folder.record(dest)
            self.run(["bash", dest / "install.sh", "--update", "--prepared"], cwd=dest)
        except BaseException:
            if first:
                shutil.rmtree(dest, ignore_errors=True)
            else:
                updater.swap(dest, new, spare)
                self.log("put the oncord you had back")
            if before:
                self._stay(before, dest)
            raise

    def _stay(self, before, dest):
        """The move didn't work: the shortcuts open the one in the old folder again."""
        install_folder.record(before)
        if not install_folder.same(before, dest) and (before / "install.sh").exists():
            try:
                self.run(["bash", before / "install.sh", "--update", "--prepared"], cwd=before)
            except (OSError, RuntimeError) as e:
                self.log(f"couldn't connect the oncord in {before} again: {e}")

    def _moved(self, before, dest):
        self.wanted = None
        if not install_folder.moving():
            return
        self._stop_proxy()  # it runs from the old folder
        try:
            install_folder.finish(self.log)
        except install_folder.Refused as e:  # the new one works, and the next run tries again
            self.log(f"The old oncord wasn't removed. {e}")

    def _beside(self, what):
        return self.dest.with_name(f"{self.dest.name}.{what}")

    def _put_back(self):
        """Undoes an install by an installer up to v0.2.5 that was cut off. True if there was an oncord to put
        back."""
        old = self._beside("old")
        for what in ("new", "done"):
            shutil.rmtree(self._beside(what), ignore_errors=True)
        if not old.exists():
            return False
        if (self.dest / ".venv").exists() and not (old / ".venv").exists():
            (self.dest / ".venv").rename(old / ".venv")
        shutil.rmtree(self.dest, ignore_errors=True)
        old.rename(self.dest)
        return True

    def uninstall(self):
        if not (WINDOWS or MAC):
            self._finish_move()
            install_folder.put_back(install_folder.current())
            install_folder.ready(install_folder.current())
            install_folder.ready(self.data)
        self.close_discord()
        root = self.root()
        self.wanted = None
        self.step("Putting Discord back")
        if self.injected() and root:
            self.launcher(root, "uninject")
        elif self.injected() and not (WINDOWS or MAC):  # its disk isn't there
            for line in launcher.uninject():
                self.log(line)
        self.step("Removing oncord's files")
        if WINDOWS:
            return self._uninstall_windows(root)
        if self.from_source(root):
            self.log(f"oncord runs from a source folder ({root}): left as it is. Discord opens normally again.")
            return
        dest = self.dest  # found through the link that goes now
        self._remove_posix_entries(dest)
        self._stop_proxy()
        if not MAC and not install_folder.is_default(dest):
            install_folder.remove(dest, self.log, last=True)
        if self.data.exists():
            self._remove_data()
        self.log(
            "done: oncord is removed and Discord opens normally. "
            "Your settings stay in ~/.config/oncord. Restart Discord if it's open."
        )

    def _stop_proxy(self):
        """It would go on for half a minute, and write files into the folder that is being removed."""
        try:
            pid = int((self.data / "proxy-stamp").read_text(encoding="utf-8").split()[0])
            ask = ["ps", "-o", "args=", "-p", str(pid)]
            for _ in range(50):
                if "--proxy-daemon" not in subprocess.run(ask, capture_output=True, text=True).stdout:
                    break
                os.kill(pid, signal.SIGTERM)
                time.sleep(0.1)
        except (OSError, ValueError, IndexError):
            pass

    def saved_gifs(self):
        shared = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "oncord"
        gifs = shared / "petpet"
        return gifs if gifs.is_dir() and any(gifs.iterdir()) else None

    def _remove_data(self):
        """Everything but petpet's GIFs, and shortcuts `oncord uninject` couldn't put back."""
        keep = {
            folder: what
            for folder, what in (
                (self.saved_gifs(), "petpet GIFs"),
                (self.data / "launcher-backup", "old Discord shortcuts"),
            )
            if folder and folder.is_dir() and any(folder.iterdir())
        }
        for item in self.data.iterdir():
            if item not in keep:
                shutil.rmtree(item) if item.is_dir() and not item.is_symlink() else item.unlink()
        for folder, what in keep.items():
            self.log(f"kept your {what} in {folder}")
        if not keep:
            self.data.rmdir()
        self.log(f"removed {self.data}" + (" except those" if keep else ""))

    def _remove_posix_entries(self, dest):
        home = Path.home()
        link = self.bin / "oncord"
        if link.is_symlink() and any(link.resolve().is_relative_to(d) for d in (dest, dest.resolve())):
            link.unlink()
            self.log(f"removed {link}")
        entries = [
            Path(os.environ.get("XDG_DATA_HOME") or home / ".local/share") / "applications/oncord.desktop",
            home / "Applications/oncord.app",
        ]
        for e in entries:
            try:
                text = (
                    (e / "Contents/MacOS/oncord").read_text(encoding="utf-8")
                    if e.is_dir()
                    else e.read_text(encoding="utf-8")
                )
            except OSError:
                continue
            if str(dest) in text or f"Exec={launcher._desktop_quote(str(dest / 'oncord'))}\n" in text:
                shutil.rmtree(e) if e.is_dir() else e.unlink()
                self.log(f"removed {e}")

    def _uninstall_windows(self, root):
        if not root:
            self.log("oncord isn't installed")
            return
        subprocess.run([str(root / "oncord.exe"), "stop"], creationflags=NO_WINDOW)
        uninst = root / "uninstall.exe"
        if uninst.exists():
            # _?= runs it in place and waits (NSIS)
            self.run([uninst, "/S", f"_?={root}"])
            uninst.unlink(missing_ok=True)
            try:
                root.rmdir()
            except OSError:
                pass
        self.log("done: oncord is removed and Discord's shortcuts are back. Restart Discord if it's open.")


INSTALLED = "Open Discord the way you always do, and turn plugins on in Settings → oncord."
BG, NIGHT, TEXT, MUTED, LINK, BLUE = "#01000b", "#0d0a38", "#f4f3fa", "#a9a7c6", "#8b8dff", "#4043ee"


class Api:
    """What the page (installer/ui.html) can call, as window.pywebview.api.*

    pywebview hands every public attribute to the page: the window and the backend must stay private (_window,
    _backend), or the page never gets its API and shows "…" forever.
    """

    def __init__(self):
        self._window = None
        self._owner, self._deciding = None, threading.Lock()
        self._busy = False
        self._latest = "checking"  # "checking", a version, or None (couldn't ask)
        self._offline = None
        self._checking = False
        self._backend = Backend(
            log=lambda line: self._js("log", line), step=lambda text, pct=None: self._js("step", text, pct)
        )

    def _belongs_to(self, who):
        """The first to ask gets this window: "page" once it has loaded, or "simple" when it took too long. So a
        window that works is never closed, and a page that comes too late does nothing."""
        with self._deciding:
            self._owner = self._owner or who
            return self._owner == who

    def _js(self, fn, *args):
        if self._window:
            self._window.evaluate_js(f"window.oncord.{fn}(" + ",".join(json.dumps(a) for a in args) + ")")

    def _check_latest(self):
        try:
            self._latest = self._backend.latest_release()
        except Exception as e:
            self._latest, self._offline = None, why_offline(e)
            self._js("log", f"couldn't check the newest version: {e}")
        self._checking = False
        self._show()

    def refresh(self):
        if not self._belongs_to("page"):
            return
        if self._latest in ("checking", None) and not self._checking:
            self._checking, self._latest = True, "checking"
            threading.Thread(target=self._check_latest, daemon=True).start()
        self._show()

    def _show(self):
        s = self._backend.state()
        logo = HERE / "assets" / "logo.svg"
        home = str(Path.home())
        self._js(
            "state",
            {
                "path": str(s["phoenix"][1]).replace(home, "~", 1) if s["phoenix"] else None,
                "discord": s["discord"],
                "note": s["note"],
                "latest": self._latest,
                "offline": self._offline,
                "phoenix": s["phoenix"][0] if s["phoenix"] else None,
                "offer": phoenix_download.offer(),
                "why_not": None if s["phoenix"] else phoenix_download.why_not(),
                "installed": s["root"] is not None,
                "version": s["version"],
                "injected": s["injected"],
                "source": s["source"],
                "installer_version": (HERE / "VERSION").read_text(encoding="utf-8").strip()
                if (HERE / "VERSION").exists()
                else "",
                "logo": "data:image/svg+xml;base64," + base64.b64encode(logo.read_bytes()).decode()
                if logo.exists()
                else "",
            },
        )

    def run(self, action):
        if self._busy or action not in ("install", "repair", "uninstall") or not self._belongs_to("page"):
            return
        self._busy = True
        self._js("log", f"--- {action}")

        def work():
            try:
                getattr(self._backend, action)()
                self._js("done", True, self._uninstalled() if action == "uninstall" else INSTALLED)
            except Exception as e:
                self._js("log", f"error: {e}")
                self._js("done", False, str(e))
            finally:
                self._busy = False

        threading.Thread(target=work, daemon=True).start()

    def _uninstalled(self):
        gifs = self._backend.saved_gifs()
        kept = f" Your petpet GIFs are still in {gifs}." if gifs else ""
        return "Discord opens normally again." + kept

    def get_phoenix(self, answer=""):
        """answer: "" at first, "close" once the user agreed to close Discord, "force" if it had to be ended."""
        if self._busy or not self._belongs_to("page"):
            return
        self._busy = True

        def work():
            try:
                if not answer and phoenix_download.running():
                    return self._js("discord_open", False)
                self._js("getting")
                self._backend.get_phoenix(answer == "force", lambda: self._js("downloaded"))
                self._js("done", True, INSTALLED)
            except phoenix_download.StillOpen:
                self._js("discord_open", True)
            except phoenix_download.Cancelled:
                self._js("cancelled")
            except Exception as e:
                self._js("log", f"error: {e}")
                self._js("done", False, str(e))
            finally:
                self._busy = False

        threading.Thread(target=work, daemon=True).start()

    def cancel(self):
        self._backend.cancelled.set()

    def open_discord(self):
        try:
            self._backend.open_discord()
        except Exception as e:
            self._js("log", f"error: {e}")

    def open_url(self, url):
        if url.startswith("https://"):
            import webbrowser

            webbrowser.open(url)

    def minimize(self):
        self._window.minimize()

    def close(self):
        self._window.destroy()


class NoPage(Exception):
    pass


PAGE_SECONDS = 20  # a slow PC's first WebView2 can need a while


def run_webview():
    import webview

    api = Api()
    api._window = webview.create_window(
        "oncord Installer",
        html=(HERE / "installer" / "ui.html").read_text(encoding="utf-8"),
        js_api=api,
        width=860,
        height=540,
        min_size=(720, 500),
        background_color=BG,
    )
    api._window.events.loaded += api.refresh
    if not WINDOWS:
        return webview.start()

    # Without WebView2 pywebview takes the old Internet Explorer, which can't show our page. False: no window opens
    engines = []
    api._window.events.initialized += lambda renderer: engines.append(renderer) or renderer != "mshtml"

    def look():
        if api._belongs_to("simple"):
            api._window.destroy()

    timer = threading.Timer(PAGE_SECONDS, look)
    timer.daemon = True
    api._window.events.shown += timer.start
    try:
        webview.start()
    finally:
        timer.cancel()
    if "mshtml" in engines:
        raise NoPage("there is no WebView2")
    if api._owner == "simple":
        raise NoPage(f"its page didn't load in {PAGE_SECONDS} s")


def run_app():
    """The HTML window, or the plain Tk one when that can't start."""
    try:
        run_webview()
    except Exception as e:
        print(f"oncord installer: the new window can't start ({e}); using the simple one", file=sys.stderr)
        run_tk()


def run_tk():
    TkWindow().run()


class TkWindow:
    """The plain window. Work runs in a thread and reports through `events`: only Tk's own thread may touch
    the window."""

    def __init__(self):
        import tkinter as tk
        from tkinter import font as tkfont

        self.tk = tk
        self.root = tk.Tk()
        self.root.title("oncord installer")
        self.root.configure(bg=BG)
        self.root.resizable(False, False)
        self.base = tkfont.nametofont("TkDefaultFont").actual()["family"]
        self.mono = tkfont.nametofont("TkFixedFont").actual()["family"]
        self.events = queue.Queue()
        self.backend = Backend(
            log=lambda line: self.events.put(("log", line)),
            step=lambda text, pct=None: self.events.put(("step", text)),
        )
        self.busy = self.getting = False
        self.draw_head()
        self.draw_rows()
        self.draw_buttons()
        self.draw_log()

    def run(self):
        self.refresh()
        threading.Thread(target=self.look_up, daemon=True).start()
        self.pump()
        self.root.mainloop()

    def look_up(self):
        """Only a new enough version can go into a folder of your choice."""
        if self.backend.state()["folder"]:
            self.backend.look_up()
            self.events.put(("looked up", None))

    def label(self, parent, text, colour, size, **options):
        return self.tk.Label(parent, text=text, fg=colour, bg=BG, font=(self.base, size), **options)

    def draw_head(self):
        tk = self.tk
        head = tk.Frame(self.root, bg=BG)
        head.pack(fill="x", padx=24, pady=(22, 10))
        logo_file = HERE / "assets" / "icon-256.png"
        if logo_file.exists():
            self.logo = tk.PhotoImage(file=str(logo_file)).subsample(4)  # Tk needs it kept
            tk.Label(head, image=self.logo, bg=BG).pack(side="left")
            self.root.iconphoto(True, tk.PhotoImage(file=str(logo_file)))
        names = tk.Frame(head, bg=BG)
        names.pack(side="left", padx=14)
        word = tk.Frame(names, bg=BG)
        word.pack(anchor="w")
        for part, colour in ("on", TEXT), ("cord", LINK):
            tk.Label(word, text=part, fg=colour, bg=BG, font=(self.base, 24, "bold"), padx=0, bd=0).pack(side="left")
        self.label(names, "Plugins and themes for Discord Phoenix", MUTED, 11).pack(anchor="w")

    def draw_rows(self):
        info = self.tk.Frame(self.root, bg=BG)
        info.pack(fill="x", padx=24, pady=6)
        self.rows = {}
        for i, key in enumerate(("Discord", "oncord", "Folder", "Starting Discord")):
            name = self.label(info, key, MUTED, 10)
            name.grid(row=2 * i, column=0, sticky="nw", pady=3)
            self.rows[key] = self.label(info, "", TEXT, 10, anchor="w", justify="left", wraplength=400)
            self.rows[key].grid(row=2 * i, column=1, sticky="nw", padx=14, pady=3)
            if key == "Folder":
                self.folder_row = [name, self.rows[key], self.draw_folder_links(info, 2 * i + 1)]

    def draw_folder_links(self, info, row):
        links = self.tk.Frame(info, bg=BG)
        links.grid(row=row, column=1, sticky="nw", padx=14, pady=(0, 3))
        self.change_b = self.link(links, "Change", self.change_folder)
        self.default_b = self.link(links, "Use the default", lambda: self.choose(install_folder.default()))
        return links

    def link(self, parent, text, command):
        b = self.tk.Button(
            parent,
            text=text,
            command=command,
            relief="flat",
            bd=0,
            font=(self.base, 10),
            padx=0,
            pady=0,
            cursor="hand2",
            bg=BG,
            fg=LINK,
            activebackground=BG,
            activeforeground=TEXT,
            disabledforeground=MUTED,
            highlightthickness=0,
        )
        b.pack(side="left", padx=(0, 14))
        return b

    def change_folder(self):
        from tkinter import filedialog

        start = self.backend.dest.parent
        folder = filedialog.askdirectory(
            title="Where should oncord go?",
            initialdir=start if start.is_dir() else Path.home(),
            mustexist=True,
            parent=self.root,
        )
        if folder:
            self.choose(folder)

    def choose(self, folder):
        from tkinter import messagebox

        try:
            self.backend.choose(str(folder))
        except install_folder.Refused as e:
            messagebox.showerror("oncord can't go there", str(e), parent=self.root)
        self.refresh()

    def show_folder(self, s):
        shown = s["folder"] and (s["choice"] or not s["default"])
        for part in self.folder_row:
            part.grid() if shown else part.grid_remove()
        if not shown:
            return
        short = lambda path: str(path).replace(str(Path.home()), "~", 1)  # noqa: E731
        lines = [short(s["folder"])]
        if s["from"]:
            lines.append(f"oncord moves here from {short(s['from'])}. You also get the newest normal version.")
        if s["unlisted"]:
            lines.append("The list of oncord's files there is gone. Press Reinstall to make a new one.")
        self.rows["Folder"]["text"] = s["missing"] or "\n".join(lines)
        for b in (self.change_b, self.default_b):
            b["state"] = "disabled" if self.busy else "normal"
            b.pack_forget()
        if s["choice"]:
            self.change_b.pack(side="left", padx=(0, 14))
        if not s["default"]:
            self.default_b.pack(side="left")

    def draw_buttons(self):
        self.buttons = self.tk.Frame(self.root, bg=BG)
        self.buttons.pack(fill="x", padx=24, pady=(10, 8))
        self.get_b = self.button("Get Phoenix", self.get_phoenix)
        self.install_b = self.button("Install oncord", lambda: self.start("Install oncord", self.backend.install))
        self.repair_b = self.button("Reinstall", lambda: self.start("Reinstall", self.backend.repair))
        self.refresh_b = self.button("Refresh", self.refresh)
        self.remove_b = self.button("Uninstall", self.uninstall, primary=False)

    def button(self, text, command, primary=True):
        b = self.tk.Button(
            self.buttons,
            text=text,
            command=command,
            relief="flat",
            bd=0,
            font=(self.base, 11, "bold" if primary else "normal"),
            padx=18,
            pady=7,
            cursor="hand2",
            bg=BLUE if primary else BG,
            fg="#ffffff" if primary else LINK,
            activebackground="#5356f5" if primary else BG,
            activeforeground="#ffffff" if primary else TEXT,
            disabledforeground=MUTED,
            highlightthickness=0,
        )
        b.pack(side="left", padx=(0, 10))
        return b

    def draw_log(self):
        self.log = self.tk.Text(
            self.root,
            height=11,
            width=70,
            bg=NIGHT,
            fg=MUTED,
            insertbackground=TEXT,
            relief="flat",
            highlightthickness=0,
            font=(self.mono, 9),
            wrap="word",
            padx=10,
            pady=8,
            state="disabled",
        )
        warning = (
            "Only oncord.dev and github.com/orqz/oncord are official.\n"
            "Client mods break Discord's terms, so use it at your own risk."
        )
        self.note = self.label(self.root, warning, MUTED, 9, justify="left")
        self.note.pack(anchor="w", padx=24, pady=(6, 20))

    def refresh(self):
        s = self.backend.state()
        rows = self.rows
        why_not = None if s["phoenix"] else phoenix_download.why_not()
        if s["phoenix"]:
            version, path = s["phoenix"]
            name = "" if s["discord"] == "Discord" else s["discord"] + ", "
            lines = [f"{name}Phoenix {version}", str(path).replace(str(Path.home()), "~", 1)]
            rows["Discord"]["text"] = "\n".join(lines + ([s["note"]] if s["note"] else []))
        else:
            rows["Discord"]["text"] = why_not or phoenix_download.offer()
        if s["root"]:
            where = " (source folder)" if s["source"] else ""
            rows["oncord"]["text"] = f"installed, v{s['version']}{where}"
        else:
            rows["oncord"]["text"] = "not installed"
        rows["Starting Discord"]["text"] = (
            "opens Discord with oncord" if s["injected"] and not s["missing"] else "opens the normal Discord"
        )
        installed = s["root"] is not None
        offered = not s["phoenix"] and not why_not
        done = installed and s["injected"]
        self.repair_b["text"] = "Leave the beta" if "-beta" in (s["version"] or "") else "Reinstall"
        if s["from"]:
            self.repair_b["text"] = "Move oncord"
        self.show_folder(s)
        busy, getting = self.busy, self.getting
        self.get_b["text"] = "Cancel" if getting else "Get Phoenix"
        for b, shown, on in (
            (self.get_b, offered or getting, getting or not busy),
            (self.install_b, s["phoenix"] and not getting and not done, not busy),
            (self.repair_b, s["phoenix"] and not getting and done, not busy),
            (self.refresh_b, why_not, not busy),
            (self.remove_b, installed or s["injected"] or s["missing"], not busy),
        ):
            b.pack_forget()
            if shown:
                b.pack(side="left", padx=(0, 10))
            b["state"] = "normal" if on else "disabled"

    def write(self, line):
        if not self.log.winfo_ismapped():
            self.log.pack(fill="both", padx=24, pady=(6, 14), before=self.note)
        self.log["state"] = "normal"
        self.log.insert("end", line + "\n")
        self.log.see("end")
        self.log["state"] = "disabled"

    def start(self, name, action):
        self.busy = True
        self.refresh()
        self.write(f"--- {name}")

        def work():
            try:
                action()
            except Exception as e:
                self.events.put(("log", f"error: {e}"))
            self.events.put(("done", None))

        threading.Thread(target=work, daemon=True).start()

    def uninstall(self):
        from tkinter import messagebox

        # the same words as in ui.html. A Mac doesn't show a title
        text = "Discord closes, and opens normally again after that."
        if messagebox.askokcancel("Uninstall", "Remove oncord?", detail=text, parent=self.root):
            self.start("Uninstall", self.backend.uninstall)

    def get_phoenix(self, force=False):
        from tkinter import messagebox

        if self.getting:
            self.backend.cancelled.set()
            return
        if not force and phoenix_download.running():
            if not messagebox.askokcancel("Get Phoenix", "Discord has to close first. Close it now?", parent=self.root):
                return
        self.getting = True

        def action():
            try:
                self.backend.get_phoenix(force, lambda: self.events.put(("downloaded", None)))
            except phoenix_download.StillOpen:
                self.events.put(("still open", None))
            except phoenix_download.Cancelled:
                self.events.put(("log", "cancelled: nothing about your Discord changed"))

        self.start("Get Phoenix", action)

    def pump(self):
        while True:
            try:
                kind, value = self.events.get_nowait()
            except queue.Empty:
                break
            self.handle(kind, value)
        self.root.after(100, self.pump)

    def handle(self, kind, value):
        from tkinter import messagebox

        if kind == "log":
            self.write(value)
        elif kind == "step":
            self.rows["Discord"]["text"] = value
        elif kind == "looked up":
            self.refresh()
        elif kind == "downloaded":
            self.getting = False
            self.refresh()
        elif kind == "still open":
            if messagebox.askyesno(
                "Get Phoenix", "Discord didn't close. Force it to close?", icon="warning", parent=self.root
            ):
                self.root.after(200, lambda: self.get_phoenix(force=True))
        else:
            self.busy = self.getting = False
            self.refresh()


# Programs we start are PyInstaller programs too. With this one's settings, a child that outlives us would
# look for our deleted folder ("Failed to load Python DLL").
os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"


if __name__ == "__main__":
    use_system_certificates()
    use_system_libraries()
    if len(sys.argv) > 1 and sys.argv[1] in ("install", "repair", "uninstall", "status"):
        b = Backend()
        if sys.argv[2:3] == ["--folder"] and len(sys.argv) == 4 and not (WINDOWS or MAC):
            b.choose(sys.argv[3])
        if sys.argv[1] == "status":
            print(b.state())
        else:
            getattr(b, sys.argv[1])()
    else:
        run_app()
