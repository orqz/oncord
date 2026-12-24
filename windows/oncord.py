# SPDX-License-Identifier: GPL-3.0-or-later
"""oncord's launcher for Windows, like the `oncord` shell script on Linux: starts the proxy, builds the
certificate bundle only Phoenix trusts (system roots are not touched), and starts Phoenix with oncord.dll
injected.

    oncord.exe [stop | inject | uninject | status]     (core/launcher.py)
    oncord.exe uninstall [quiet]     (installer.nsi) closes Discord and the proxy; exit status 2: not now
"""

import contextlib
import hashlib
import importlib
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

PORT = int(os.environ.get("ONCORD_PORT", "47443"))
HERE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else HERE.parent
DATA = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "oncord"
CONFDIR = DATA / "mitmproxy"


def show(msg, kind):
    """Notes msg in launcher.log and shows it in a message box: started from a shortcut, our console closes as
    we exit. Returns the button pressed, or None without a box."""
    try:
        DATA.mkdir(parents=True, exist_ok=True)
        with open(DATA / "launcher.log", "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except OSError:
        pass
    print(msg, file=sys.stderr)
    if sys.platform != "win32" or os.environ.get("ONCORD_NO_DIALOG"):
        return None
    return box(msg, kind | 0x50000)  # in front of other windows, if Windows lets us


def box(msg, kind):
    """A message box that belongs to Phoenix's window if that is open, so it can't end up behind it. Windows switches
    the window off until the box is answered."""
    window, done, no_typing = None, threading.Event(), contextlib.nullcontext()
    try:
        discord_window = core_module("discord_window")
        u = discord_window.user32()
        no_typing = discord_window.no_typing(u)
        window = discord_window.find(u, image(newest_phoenix()))
    except Exception:
        import ctypes

        u = ctypes.windll.user32
    if window:
        threading.Thread(target=discord_window.wake, args=(u, window, done), daemon=True).start()
    try:
        with no_typing:
            return u.MessageBoxW(window, msg, "oncord", kind)
    finally:
        done.set()
        if window:
            u.EnableWindow(window, True)


def fail(msg):
    show(msg, 0x10)  # MB_ICONERROR
    sys.exit(1)


def newest_phoenix():
    override = os.environ.get("ONCORD_PHOENIX")
    if override:
        return Path(override)
    installs = core_module("discord_installs")
    discord = installs.used(installs.recorded(DATA / "launcher.json"))
    return installs.phoenixes(discord)[0][1] if discord else None


def image(phoenix):
    """Its process name, or without one that of the Discord we used before. Discord PTB and Canary have their own,
    and may stay open beside the one we use."""
    installs = core_module("discord_installs")
    before = installs.recorded(DATA / "launcher.json") or installs.STABLE
    return (installs.of_program(phoenix) if phoenix else before).program + ".exe"


class Broken(Exception):
    """oncord can't start. The text is for the user."""


def open_without_oncord(phoenix, name):
    """Something of ours is broken, and this may be the only Discord shortcut there is: open the Discord it was made
    for, else its Phoenix as it is."""
    if not port_open() and discord_with_oncord(name):  # open, but cut off without the proxy
        discord_closes(name)
    installs = core_module("discord_installs")
    discord = installs.of_program(phoenix)
    update = installs.folder(discord) / "Update.exe"
    for cmd in ([str(update), "--processStart", f"{discord.program}.exe"], [str(phoenix), *sys.argv[1:]]):
        with contextlib.suppress(OSError):
            subprocess.Popen(cmd)
            return


def open_normally():
    """Without Phoenix, opens Discord's own launcher: we may have been started from its shortcut."""
    installs = core_module("discord_installs")
    before = installs.recorded(DATA / "launcher.json") or installs.STABLE
    for discord in dict.fromkeys((before, installs.STABLE)):
        update = installs.folder(discord) / "Update.exe"
        if update.exists():
            subprocess.Popen([str(update), "--processStart", f"{discord.program}.exe"])
            return True
    return False


def tasklist(*args):
    """Process IDs tasklist reports for these filters (empty if it can't run)."""
    try:
        out = subprocess.run(
            ["tasklist", "/fo", "csv", "/nh", *args],
            capture_output=True,
            text=True,
            errors="replace",  # its messages are in Windows' language and the console's code page
            creationflags=subprocess.CREATE_NO_WINDOW,
            timeout=10,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return set()
    return {line.split('","')[1] for line in out.splitlines() if line.count('","') >= 1}


def discord_with_oncord(name):
    """The process IDs of this Discord that have our DLL loaded, also one that an update has renamed."""
    ours = set()
    for _inject, dll in HOOKS.values():
        ours |= tasklist("/m", dll, "/fi", f"imagename eq {name}")
    return ours


def discord_without_oncord(name):
    """Phoenix and the normal Discord open only once: a new one hands over to the running one and quits, so
    oncord would seem to do nothing."""
    return bool(tasklist("/FI", f"IMAGENAME eq {name}") - discord_with_oncord(name))


def open_with_oncord():
    """The program names of every Discord that is open with oncord. One is the rule; after a move from Canary to the
    normal Discord it can be two."""
    names = [d.program + ".exe" for d in core_module("discord_installs").ALL]
    return [name for name in names if tasklist("/FI", f"IMAGENAME eq {name}") and discord_with_oncord(name)]


# The hook pair for each kind of Phoenix. DLL and injector must match its CPU type: the x64 Phoenix emulated
# on an ARM64 PC still gets the x64 pair. The native Settings page is x86-64 only.
MACHINE_X64, MACHINE_ARM64 = 0x8664, 0xAA64
HOOKS = {
    MACHINE_X64: ("oncord-inject.exe", "oncord.dll"),
    MACHINE_ARM64: ("oncord-inject-arm64.exe", "oncord-arm64.dll"),
}


def pe_machine(path):
    """The CPU a Windows program is for (IMAGE_FILE_HEADER.Machine), or None."""
    try:
        with open(path, "rb") as f:
            head = f.read(4096)
    except OSError:
        return None
    if head[:2] != b"MZ" or len(head) < 0x40:
        return None
    pe = int.from_bytes(head[0x3C:0x40], "little")
    if pe + 6 > len(head) or head[pe : pe + 4] != b"PE\0\0":
        return None
    return int.from_bytes(head[pe + 4 : pe + 6], "little")


def hooks_for(phoenix, root):
    """(oncord-inject, oncord.dll) for this Phoenix, from folder root."""
    machine = pe_machine(phoenix)
    inject, dll = HOOKS.get(machine, HOOKS[MACHINE_X64])
    return root / inject, root / dll


def port_open():
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", PORT)) == 0


def proxy_cmd():
    # beside us before v0.1.6
    for exe in (ROOT / "proxy" / "oncord-proxy.exe", ROOT / "oncord-proxy.exe"):
        if exe.exists():
            return [str(exe)]
    if getattr(sys, "frozen", False):
        return [str(ROOT / "proxy" / "oncord-proxy.exe")]  # missing
    venv = ROOT / ".venv" / "Scripts" / "mitmdump.exe"
    mitm = str(venv) if venv.exists() else "mitmdump"
    return [mitm, "-s", str(ROOT / "core" / "oncord.py")]


MISSING = "oncord: {} is missing. Reinstall oncord (your antivirus may have removed it)."


def someone_opened_discord():
    """For core/updater.py, which then looks for a new version, and proxy_main.py, which doesn't end just now."""
    with contextlib.suppress(OSError):
        (DATA / "update").mkdir(parents=True, exist_ok=True)
        (DATA / "update" / "opened").touch()


def start_proxy():
    someone_opened_discord()
    if port_open():
        return
    DATA.mkdir(parents=True, exist_ok=True)
    # The proxy writes this once native-state.txt is its own. The port isn't enough: mitmproxy opens it before
    # the addon has loaded.
    ready = core_module("paths").config_dir() / "native-ready"
    ready.unlink(missing_ok=True)
    for name in ("proxy.log", "launcher.log"):
        core_module("files").trim_log(DATA / name)
    cmd = proxy_cmd() + core_module("proxy_args").mitmdump_args(CONFDIR, PORT)
    flags = subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS
    with open(DATA / "proxy.log", "ab") as log:
        try:
            subprocess.Popen(cmd, stdout=log, stderr=log, stdin=subprocess.DEVNULL, creationflags=flags)
        except FileNotFoundError as e:
            raise Broken(MISSING.format(cmd[0])) from e
    for _ in range(100):  # at most 10 s, then Discord starts anyway with the previous state
        if port_open() and ready.exists():
            return
        time.sleep(0.1)
    if not port_open():
        raise Broken("oncord: the proxy didn't start. See " + str(DATA / "proxy.log"))


def ca_bundle():
    ca = CONFDIR / "mitmproxy-ca-cert.pem"
    for _ in range(50):
        if ca.exists():
            break
        time.sleep(0.1)
    return ca


def stop_proxy():
    subprocess.run(["taskkill", "/F", "/IM", "oncord-proxy.exe"], creationflags=subprocess.CREATE_NO_WINDOW)


def drop_replaced(name="Discord.exe"):
    """Deletes the old files that the setup moved out of its way. True if an oncord.dll among them is still
    loaded: that Discord is open since before the update."""
    for old in [*ROOT.glob("oncord*.old"), *ROOT.glob("VERSION.*.old")]:
        with contextlib.suppress(OSError):
            old.unlink()
    for old in ROOT.glob("proxy.*.old"):
        shutil.rmtree(old, ignore_errors=True)
    return any(ROOT.glob("oncord*.dll.*.old")) and bool(tasklist("/FI", f"IMAGENAME eq {name}"))


UPDATED = (
    "oncord was updated, but Discord is still running with the old version. Restart Discord now?\n\n"
    "If you're in a call, you leave it. To do it later, right-click Discord's tray icon, choose Quit Discord, "
    "then open oncord."
)


def discord_closes(name):
    """Ends this Discord and no other. False if it's still there after 10 s."""
    subprocess.run(
        ["taskkill", "/F", "/T", "/IM", name],
        capture_output=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    for _ in range(50):
        if not tasklist("/FI", f"IMAGENAME eq {name}"):
            return True
        time.sleep(0.2)
    return False


def close_discord(name):
    if not discord_closes(name):
        fail("oncord: Discord didn't close. End Discord in Task Manager, then open oncord.")


UNINSTALL = (
    "Discord is open with oncord and has to close first. Close it and uninstall oncord?\n\n"
    "If you're in a call, you leave it. After that, open Discord as usual."
)


def ready_to_uninstall(quiet):
    """Closes Discord, which has our DLL loaded and no connection without the proxy, and the proxy. False if the
    user would rather not."""
    names = open_with_oncord()
    if names:
        if not quiet and show(UNINSTALL, 0x121) == 2:  # OK/Cancel, question mark; 2: Cancel, the default
            return False
        if not all([discord_closes(name) for name in names]) and not quiet:
            show("Discord didn't close. End Discord in Task Manager, then uninstall oncord again.", 0x10)
            return False
    stop_proxy()
    drop_replaced()
    return True


MIXED = (
    "Some of oncord's files are from another version, maybe because an update was cut short. "
    "Its pages in Discord can be missing.\n\n"
    "To repair it, get the oncord installer from oncord.dev and run it. Your settings stay."
)


def files_fit(files):
    """Are these the files this oncord.exe was released with (hooks.sha256, from build.ps1)? A checkout has no list."""
    try:
        lines = (HERE / "hooks.sha256").read_text(encoding="utf-8").splitlines()
    except OSError:
        return True
    listed = {name: digest for digest, _, name in (line.partition("  ") for line in lines)}
    for file in files:
        try:
            if file.name in listed and hashlib.sha256(file.read_bytes()).hexdigest() != listed[file.name]:
                return False
        except FileNotFoundError:
            return False
        except OSError:  # an antivirus has it open: nothing is known
            pass
    return True


def repair(files):
    """If the setup of this version is still here, it runs once more and opens oncord again. Else say what to do."""
    updater = core_module("updater")
    if files_fit(files):
        with contextlib.suppress(OSError):
            updater.REPAIRED.unlink(missing_ok=True)
        return
    if updater.start_repair(["/S", "/RELAUNCH", f"/D={ROOT}"]):
        sys.exit(0)
    if all(f.exists() for f in files):  # open_phoenix() has its own words for a missing one
        show(MIXED, 0x30)  # MB_ICONWARNING


NO_PHOENIX = "Discord Phoenix isn't installed (looked in %LOCALAPPDATA%\\Discord\\phoenix-*)."


def run_pending_update():
    """Installs a new version the proxy downloaded, before Discord opens. The installer stops the old
    proxy, replaces our files and starts oncord again; we exit so it can replace this .exe."""
    if not getattr(sys, "frozen", False):
        return
    sys.path.insert(0, str(HERE / "core"))
    try:
        import updater

        started = updater.start_pending(["/S", "/RELAUNCH", f"/D={ROOT}"])
    except Exception:
        return
    if started:
        sys.exit(0)


def core_module(name):
    """A module from core/ (bundled in a release, beside windows/ in a checkout)."""
    core = str(HERE / "core" if getattr(sys, "frozen", False) else ROOT / "core")
    if core not in sys.path:
        sys.path.insert(0, core)
    return importlib.import_module(name)


def launcher_module():
    return core_module("launcher")


# Programs we start are PyInstaller programs too. With this one's settings, a child that outlives us would
# look for our deleted temp folder ("Failed to load Python DLL").
os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "stop":
        stop_proxy()
        drop_replaced()
        return
    if len(sys.argv) > 1 and sys.argv[1] == "uninstall":
        sys.exit(0 if ready_to_uninstall("quiet" in sys.argv[2:]) else 2)
    if len(sys.argv) > 1 and sys.argv[1] in ("inject", "uninject", "repair", "status"):
        sys.exit(launcher_module().main(sys.argv))
    restarting = len(sys.argv) > 1 and sys.argv[1] == "restart"
    if restarting:
        # Apply Update: close Discord and the old proxy, then start as usual, which installs the waiting
        # update. Another Discord that is open without oncord stays open.
        for name in dict.fromkeys((*open_with_oncord(), image(newest_phoenix()))):
            close_discord(name)
        stop_proxy()
        for _ in range(50):
            if not port_open():
                break
            time.sleep(0.2)
        del sys.argv[1:]
    run_pending_update()
    phoenix = newest_phoenix()
    if not phoenix:
        installs = core_module("discord_installs")
        before = installs.recorded(DATA / "launcher.json")
        was_canary = before is not None and before not in installs.allowed()
        opened = (was_canary or not restarting) and open_normally()
        if was_canary:
            launcher_module().refresh()  # its shortcuts are its own again
        elif opened:
            return
        why = installs.NO_CANARY if installs.only_canary(before) else "oncord: " + NO_PHOENIX
        fail(why + (" Discord was closed to restart it." if restarting and not opened else ""))
    name = image(phoenix)
    if discord_without_oncord(name):
        fail(
            "oncord: Discord is already running without oncord. Quit it first "
            "(right-click its tray icon, Quit Discord), then open oncord again."
        )
    try:
        open_phoenix(phoenix, name)
    except Exception as e:
        problem = str(e) if isinstance(e, Broken) else f"oncord couldn't start: {type(e).__name__}: {e}"
        show(problem + "\n\nDiscord opens without oncord for now.", 0x10)  # MB_ICONERROR
        open_without_oncord(phoenix, name)
        sys.exit(1)


def open_phoenix(phoenix, name):
    if pe_machine(phoenix) not in (*HOOKS, None):  # None: unreadable, try x64 as before
        raise Broken(f"oncord: {phoenix} is for a CPU oncord doesn't support (x64 and ARM64 only).")
    inject, dll = hooks_for(phoenix, ROOT)
    repair((inject, dll))
    for f in (inject, dll):
        if not f.exists():
            raise Broken(MISSING.format(f))
    start_proxy()
    if drop_replaced(name):
        if show(UPDATED, 0x124) == 6:  # yes/no, question mark; No is the default, for someone who is typing
            close_discord(name)
        start_proxy()  # the proxy ends without Discord, maybe while the box was open
    env = dict(os.environ, ONCORD_PORT=str(PORT), ONCORD_CA=str(ca_bundle()))
    started = subprocess.Popen(
        [str(inject), str(dll), str(phoenix)] + sys.argv[1:], env=env, creationflags=subprocess.CREATE_NO_WINDOW
    )
    # Discord's updater can put its own shortcuts back. After Discord is starting, so this never slows it
    # down.
    try:
        launcher_module().refresh()
    except Exception:
        pass
    if started.wait() == 1:  # it said why (windows/inject.c), and that this comes next
        open_without_oncord(phoenix, name)


if __name__ == "__main__":
    # a windowless build has no stdout/stderr, and the first print would crash
    for _name in ("stdout", "stderr"):
        if getattr(sys, _name) is None:
            setattr(sys, _name, open(os.devnull, "w"))
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:  # anything unexpected: say so instead of closing silently
        fail(f"oncord couldn't start: {type(e).__name__}: {e}")
