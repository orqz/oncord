# SPDX-License-Identifier: GPL-3.0-or-later
"""oncord's launcher for Windows, like the `oncord` shell script on Linux. Only Phoenix trusts the certificate bundle
it builds; system roots are not touched.

oncord.exe [stop | inject | uninject | status] is core/launcher.py; `oncord.exe uninstall [quiet]` (installer.nsi)
closes Discord and the proxy, exit status 2: not now
"""

import contextlib
import errno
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

# Discord hands its environment on to what it opens, maybe to us again. A port that we picked isn't one the user set.
if os.environ.pop("ONCORD_PORT_AUTO", None):
    os.environ.pop("ONCORD_PORT", None)
PORT = int(os.environ.get("ONCORD_PORT", "47443"))
HERE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else HERE.parent
DATA = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "oncord"
CONFDIR = DATA / "mitmproxy"


def show(msg, kind):
    """Started from a shortcut, our console closes as we exit. Returns the button pressed, or None without a box."""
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
    """Phoenix's process name. If there is no Phoenix, that of the Discord we used before."""
    installs = core_module("discord_installs")
    before = installs.recorded(DATA / "launcher.json") or installs.STABLE
    return (installs.of_program(phoenix) if phoenix else before).program + ".exe"


class Broken(Exception):
    """oncord can't start. The text is for the user."""


def open_without_oncord(phoenix, name):
    """This may be the only Discord shortcut there is: opens the Discord it was made for, else its Phoenix as it
    is."""
    if not proxy_runs() and discord_with_oncord(name):  # open, but cut off without the proxy
        discord_closes(name)
    installs = core_module("discord_installs")
    discord = installs.of_program(phoenix)
    update = installs.folder(discord) / "Update.exe"
    for cmd in ([str(update), "--processStart", f"{discord.program}.exe"], [str(phoenix), *sys.argv[1:]]):
        with contextlib.suppress(OSError):
            subprocess.Popen(cmd)
            return


def open_normally():
    """We may have been started from Discord's own shortcut."""
    installs = core_module("discord_installs")
    before = installs.recorded(DATA / "launcher.json") or installs.STABLE
    for discord in dict.fromkeys((before, installs.STABLE)):
        update = installs.folder(discord) / "Update.exe"
        if update.exists():
            subprocess.Popen([str(update), "--processStart", f"{discord.program}.exe"])
            return True
    return False


def programs():
    return core_module("windows_programs")


def running(name):
    return programs().running(name) or set()


def discord_with_oncord(name):
    """Process IDs, also of one whose DLL an update has renamed."""
    return {pid for pid in running(name) if programs().loads(pid, OUR_DLLS)}


def discord_without_oncord(name):
    """Phoenix and the normal Discord open only once: a new one hands over to the running one and quits."""
    return any(not programs().loads(pid, OUR_DLLS) for pid in running(name))


def open_with_oncord():
    """One is the rule; after a move from Canary to the normal Discord it can be two."""
    names = [d.program + ".exe" for d in core_module("discord_installs").ALL]
    return [name for name in names if discord_with_oncord(name)]


# The hook pair for each kind of Phoenix. DLL and injector must match its CPU type: the x64 Phoenix emulated
# on an ARM64 PC still gets the x64 pair. The native Settings page is x86-64 only.
MACHINE_X64, MACHINE_ARM64 = 0x8664, 0xAA64
HOOKS = {
    MACHINE_X64: ("oncord-inject.exe", "oncord.dll"),
    MACHINE_ARM64: ("oncord-inject-arm64.exe", "oncord-arm64.dll"),
}
OUR_DLLS = {dll for _inject, dll in HOOKS.values()}


def pe_machine(path):
    """IMAGE_FILE_HEADER.Machine, or None."""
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
    """(oncord-inject, oncord.dll)"""
    machine = pe_machine(phoenix)
    inject, dll = HOOKS.get(machine, HOOKS[MACHINE_X64])
    return root / inject, root / dll


def port_open():
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", PORT)) == 0


def proxy_cmd():
    exe = ROOT / "oncord-proxy.exe"
    if exe.exists() or getattr(sys, "frozen", False):
        return [str(exe)]
    venv = ROOT / ".venv" / "Scripts" / "python.exe"
    python = str(venv) if venv.exists() else "python"
    return [python, str(ROOT / "core" / "proxy_run.py"), "-s", str(ROOT / "core" / "oncord.py")]


MISSING = (
    "oncord: {} is missing, your antivirus may have removed it. A newer version of oncord may fix this: "
    "look on oncord.dev, or ask in #help on our Discord server."
)


BLOCKED = (
    "oncord: Windows didn't let {} start. An antivirus may be checking or blocking it. Open oncord again in a minute. "
    "If this comes back, look in your antivirus or in Windows Security, Protection history, and tell us what it says."
)
# access denied, "contains a virus", blocked by an application control policy (4556: "malicious binary reputation")
REFUSED = (5, 225, 4551, *range(4556, 4560), *range(4580, 4583))


def start(cmd, **more):
    """An antivirus that is still checking a new file refuses it for a moment."""
    try:
        return core_module("files").retry(lambda: subprocess.Popen(cmd, **more), 5.0)
    except FileNotFoundError as e:
        raise Broken(MISSING.format(cmd[0])) from e
    except OSError as e:
        if getattr(e, "winerror", None) in REFUSED:
            raise Broken(BLOCKED.format(Path(cmd[0]).name)) from e
        raise


def someone_opened_discord():
    """For core/updater.py, which then looks for a new version, and proxy_main.py, which doesn't end just now."""
    with contextlib.suppress(OSError):
        (DATA / "update").mkdir(parents=True, exist_ok=True)
        (DATA / "update" / "opened").touch()


def proxy_ports():
    """Where your oncord's proxy listens, also one that isn't ready yet. None if Windows doesn't say."""
    image_name = Path(proxy_cmd()[0]).with_suffix(".exe").name
    pids = programs().running(image_name)
    if not pids:
        return pids
    if image_name != "oncord-proxy.exe":  # from the source: other Python programs have the same name
        try:
            pids &= {int((core_module("paths").config_dir() / "native-ready").read_text(encoding="utf-8"))}
        except (OSError, ValueError):
            return None
    return programs().listening_ports(pids)


def proxy_runs():
    """Sets PORT to the one it uses."""
    global PORT
    ports = proxy_ports()
    if ports and "ONCORD_PORT" not in os.environ and PORT not in ports:
        PORT = min(ports)
    return port_open() if ports is None else PORT in ports and port_open()


def proxy_answers(seconds=15):
    """A listening port isn't enough: a proxy that hangs still has it. One that is starting gets time. The proxy answers
    this itself, Discord never hears of it."""
    ask = b"GET /oncord/ready HTTP/1.1\r\nHost: cdn.discordapp.com\r\nConnection: close\r\n\r\n"
    end = time.monotonic() + seconds
    while (left := end - time.monotonic()) > 0:
        try:
            with socket.create_connection(("127.0.0.1", PORT), left) as s:
                s.sendall(ask)
                return s.recv(5) == b"HTTP/"
        except TimeoutError:
            return False
        except OSError:
            time.sleep(0.2)
    return False


LEFT_OPEN = " If Discord doesn't open now, end it in Task Manager and open it again."


def available_port(port):
    # Windows can reject bind even when there is no listener to connect to.
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", port))
        except OSError as e:
            if e.errno not in (errno.EADDRINUSE, errno.EACCES):  # EACCES: Windows keeps the port for itself
                raise
            if "ONCORD_PORT" in os.environ:
                raise Broken(f"oncord: port {port} can't be used, another program or Windows has it.") from e
            sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@contextlib.contextmanager
def one_at_a_time():
    """oncord was opened twice: the second one waits until the first one's proxy runs, then finds it. Windows frees the
    mutex of one that crashed."""
    if sys.platform != "win32":
        yield
        return
    import ctypes
    from ctypes import wintypes

    k = ctypes.WinDLL("kernel32")
    k.CreateMutexW.restype = wintypes.HANDLE
    k.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k.ReleaseMutex.argtypes = k.CloseHandle.argtypes = [wintypes.HANDLE]
    mutex = k.CreateMutexW(None, False, "Local\\oncord-start")
    ours = bool(mutex) and k.WaitForSingleObject(mutex, 25000) in (0, 0x80)  # ours, or left by a crash
    try:
        yield
    finally:
        if ours:
            k.ReleaseMutex(mutex)
        if mutex:
            k.CloseHandle(mutex)


PROXY_FAILED = "oncord: the proxy didn't start. See {}"


def start_proxy():
    someone_opened_discord()
    with one_at_a_time():
        _start_proxy()


def _start_proxy():
    global PORT
    if proxy_runs():
        # only oncord-proxy.exe can be ended, and not under a Discord that is open
        if proxy_answers() or open_with_oncord() or Path(proxy_cmd()[0]).name != "oncord-proxy.exe":
            return
        stop_proxy()
        for _ in range(25):
            if not port_open():
                break
            time.sleep(0.2)
    ready = core_module("paths").config_dir() / "native-ready"
    DATA.mkdir(parents=True, exist_ok=True)
    PORT = available_port(PORT)
    ready.unlink(missing_ok=True)
    for name in ("proxy.log", "launcher.log"):
        core_module("files").trim_log(DATA / name)
    if launch_proxy(ready) or proxy_runs():  # oncord was opened twice, and the other one was faster
        return
    if "ONCORD_PORT" not in os.environ:
        # Another process took the port between our probe and mitmproxy's bind.
        PORT = available_port(0)
        if launch_proxy(ready):
            return
    raise Broken(PROXY_FAILED.format(DATA / "proxy.log"))


def launch_proxy(ready):
    cmd = proxy_cmd() + core_module("proxy_args").mitmdump_args(CONFDIR, PORT)
    with open(DATA / "proxy.log", "ab") as log:
        offset = log.tell()
        child = start(cmd, stdout=log, stderr=log, stdin=subprocess.DEVNULL, creationflags=subprocess.DETACHED_PROCESS)
    for _ in range(100):  # at most 10 s, then Discord starts anyway with the previous state
        if child.poll() is not None:
            with open(DATA / "proxy.log", "rb") as log:
                log.seek(offset)
                said = log.read()
            if b"WinError 10048" in said or b"WinError 10013" in said:
                return False
            break
        if ready.exists() and port_open():
            return True
        time.sleep(0.1)
    else:
        if port_open():
            return True
    raise Broken(PROXY_FAILED.format(DATA / "proxy.log"))


def ca_bundle():
    ca = CONFDIR / "mitmproxy-ca-cert.pem"
    for _ in range(50):
        if ca.exists():
            break
        time.sleep(0.1)
    return ca


def inside(path, folder):
    """path: of a program, "" if Windows doesn't say."""
    try:
        return bool(path) and Path(path).resolve().is_relative_to(Path(folder).resolve())
    except OSError:
        return False


def stop_proxy():
    """Only the one in this oncord's folder. From the source it's a Python, which ends by itself without Discord."""
    for pid in running("oncord-proxy.exe"):
        programs().end(pid, lambda path: inside(path, ROOT))


def drop_replaced(name="Discord.exe"):
    """Files that the setup moved out of its way. True if an oncord.dll among them is still loaded: that Discord is
    open since before the update."""
    for old in [*ROOT.glob("oncord*.old"), *ROOT.glob("VERSION.*.old")]:
        with contextlib.suppress(OSError):
            old.unlink()
    for old in ROOT.glob("proxy.*.old"):
        shutil.rmtree(old, ignore_errors=True)
    return any(ROOT.glob("oncord*.dll.*.old")) and bool(running(name))


UPDATED = (
    "oncord was updated, but Discord is still running with the old version. Restart Discord now?\n\n"
    "If you're in a call, you leave it. To do it later, right-click Discord's tray icon, choose Quit Discord, "
    "then open oncord."
)


def discord_closes(name):
    """Discord and only that, not every program of this name. False if it's still there after 10 s."""
    installs = core_module("discord_installs")
    discord = installs.of_program(name)
    override = os.environ.get("ONCORD_PHOENIX")
    folders = [installs.folder(discord), *(folder for folder, _ in installs.phoenixes(discord))]
    folders += [Path(override).parent] if override else []

    def is_discord(pid, path):
        return programs().loads(pid, OUR_DLLS) or any(inside(path, folder) for folder in folders)

    def left():
        return [pid for pid in running(name) if is_discord(pid, programs().path(pid))]

    for pid in left():
        programs().end(pid, lambda path, pid=pid: is_discord(pid, path))
    for _ in range(50):
        if not left():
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
    """Discord has our DLL loaded and no connection without the proxy. False if the user would rather not."""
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
    """hooks.sha256, from build.ps1. A checkout has no list."""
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
    """The setup runs once more if it's still here, else says what to do."""
    updater = core_module("updater")
    if files_fit(files):
        with contextlib.suppress(OSError):
            updater.REPAIRED.unlink(missing_ok=True)
        return
    if updater.start_repair(["/S", "/RELAUNCH", f"/D={ROOT}"]):
        sys.exit(0)
    if all(f.exists() for f in files):
        show(MIXED, 0x30)  # MB_ICONWARNING


NO_PHOENIX = "Discord Phoenix isn't installed (looked in %LOCALAPPDATA%\\Discord\\phoenix-*)."


def run_pending_update():
    """The setup stops the old proxy, replaces our files and starts oncord again; we exit so it can replace this
    .exe."""
    if not getattr(sys, "frozen", False):
        return
    try:
        started = core_module("updater").start_pending(["/S", "/RELAUNCH", f"/D={ROOT}"])
    except Exception:
        return
    if started:
        sys.exit(0)


def core_module(name):
    """Bundled in a release, beside windows/ in a checkout."""
    core = str(HERE / "core" if getattr(sys, "frozen", False) else ROOT / "core")
    if core not in sys.path:
        sys.path.insert(0, core)
    return importlib.import_module(name)


def launcher_module():
    return core_module("launcher")


# Programs we start are PyInstaller programs too, and the setup of an older oncord starts one that unpacks itself: with
# this one's settings it would look for its files in our folder.
os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"


def leave_dll_folder():
    """PyInstaller has Windows look for DLLs in our folder too, and every program we start inherits that: Discord would
    load our copies, and an update couldn't replace them."""
    if sys.platform == "win32" and getattr(sys, "frozen", False):
        import ctypes

        ctypes.windll.kernel32.SetDllDirectoryW(None)


def main():
    leave_dll_folder()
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
        # Apply Update. Another Discord that is open without oncord stays open.
        for name in dict.fromkeys((*open_with_oncord(), image(newest_phoenix()))):
            close_discord(name)
        stop_proxy()
        for _ in range(50):
            ports = proxy_ports()
            if not (port_open() if ports is None else ports):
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
            launcher_module().refresh()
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
    for f in (inject, dll):  # before the repair, which would put back what an antivirus took and say nothing
        if not f.exists():
            raise Broken(MISSING.format(f))
    repair((inject, dll))
    start_proxy()
    if drop_replaced(name):
        if show(UPDATED, 0x124) == 6:  # yes/no, question mark; No is the default, for someone who is typing
            close_discord(name)
        start_proxy()  # the proxy ends without Discord, maybe while the box was open
    env = dict(os.environ, ONCORD_PORT=str(PORT), ONCORD_CA=str(ca_bundle()))
    if "ONCORD_PORT" not in os.environ:
        env["ONCORD_PORT_AUTO"] = "1"
    started = start([str(inject), str(dll), str(phoenix)] + sys.argv[1:], env=env)
    # Discord's updater can put its own shortcuts back. After Discord is starting, so this never slows it down.
    try:
        launcher_module().refresh()
    except Exception:
        pass
    code = started.wait()
    if code == 1 and inject.exists():  # it said why (windows/inject.c)
        open_without_oncord(phoenix, name)
    elif code and not discord_with_oncord(name):  # an antivirus ended it
        sure = programs().end_child(started, name)  # the Discord it had started but not let run yet
        raise Broken(BLOCKED.format(inject.name) + ("" if sure else LEFT_OPEN))


if __name__ == "__main__":
    # a windowless build has no stdout/stderr, and the first print would crash
    for _name in ("stdout", "stderr"):
        if getattr(sys, _name) is None:
            setattr(sys, _name, open(os.devnull, "w"))
    try:
        main()
    except Exception as e:
        fail(f"oncord couldn't start: {type(e).__name__}: {e}")
