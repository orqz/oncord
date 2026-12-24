# SPDX-License-Identifier: GPL-3.0-or-later
"""oncord-proxy.exe: runs mitmdump with `-s core/oncord.py` and the launcher's arguments. core/oncord.py is
an addon, not a program: bundled on its own, the .exe would exit at once."""

import os
import subprocess
import sys
import threading
import time
from pathlib import Path


def use_system_certificates():
    """Checks HTTPS with Windows' own certificate store. The bundled Python has no CA list, and a fresh
    Windows only fetches a root certificate when Windows itself verifies: plain urllib fails with
    CERTIFICATE_VERIFY_FAILED."""
    try:
        import truststore

        truststore.inject_into_ssl()
    except Exception:
        pass


def crashed(code):
    """Windows ends a crashed program with an error status like 0xC0000005. taskkill's is 1, and 0xC000013A
    is Ctrl+C or signing out."""
    return code & 0xFFFFFFFF >= 0xC0000000 and code & 0xFFFFFFFF != 0xC000013A


def watch(run, clock=time.monotonic):
    """Call run(), which runs the proxy and returns its exit status, again after a crash: at most 3 times in 5
    minutes."""
    count, since = 0, clock()
    while crashed(code := run()):
        if clock() - since >= 300:
            count, since = 0, clock()
        count += 1
        again = count <= 3
        what = "starting it again" if again else "not starting it again"
        print(time.strftime("%Y-%m-%d %H:%M:%S"), f"oncord: the proxy crashed ({code & 0xFFFFFFFF:#x}), {what}")
        if not again:
            break
    return code


def run_child():
    # PYINSTALLER_RESET_ENVIRONMENT: the same .exe again, as a program of its own
    env = dict(os.environ, ONCORD_PROXY_CHILD="1", PYINSTALLER_RESET_ENVIRONMENT="1")
    return subprocess.call([sys.executable, *sys.argv[1:]], env=env, creationflags=subprocess.CREATE_NO_WINDOW)


# the normal one, PTB and Canary (core/discord_installs.py, which this program can't load)
DISCORDS = ("discord.exe", "discordptb.exe", "discordcanary.exe")


def discord_runs():
    """Is any Discord running? Also True if Windows doesn't say."""
    import ctypes
    from ctypes import wintypes

    class Process(ctypes.Structure):  # PROCESSENTRY32W
        _fields_ = [
            ("size", wintypes.DWORD),
            ("usage", wintypes.DWORD),
            ("pid", wintypes.DWORD),
            ("heap", ctypes.c_size_t),
            ("module", wintypes.DWORD),
            ("threads", wintypes.DWORD),
            ("parent", wintypes.DWORD),
            ("priority", wintypes.LONG),
            ("flags", wintypes.DWORD),
            ("exe", wintypes.WCHAR * 260),
        ]

    try:
        k = ctypes.WinDLL("kernel32")
        k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        k.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        for name in ("Process32FirstW", "Process32NextW"):
            getattr(k, name).argtypes = [wintypes.HANDLE, ctypes.POINTER(Process)]
        k.CloseHandle.argtypes = [wintypes.HANDLE]
        found = k.CreateToolhelp32Snapshot(2, 0)  # TH32CS_SNAPPROCESS
        if found in (None, ctypes.c_void_p(-1).value):
            return True
        try:
            p = Process(size=ctypes.sizeof(Process))
            more = k.Process32FirstW(found, ctypes.byref(p))
            if not more:
                return True
            while more:
                if p.exe.lower() in DISCORDS:
                    return True
                more = k.Process32NextW(found, ctypes.byref(p))
            return False
        finally:
            k.CloseHandle(found)
    except (AttributeError, OSError):
        return True


def in_use():
    """Is Discord open or about to open, or a new version of oncord on its way?"""
    updater = sys.modules.get("updater")
    if updater and updater.status["state"] == "updating":
        return True
    try:  # windows/oncord.py touches it before it starts Discord
        opened = (Path(os.environ.get("LOCALAPPDATA", Path.home())) / "oncord" / "update" / "opened").stat().st_mtime
    except OSError:
        opened = 0
    return 0 <= time.time() - opened < 60 or discord_runs()


def wait_until_unused(used=in_use, sleep=time.sleep):
    """Until Discord has been closed for 30 seconds, as on Linux (launchers/common.sh), or never came in 90. Phoenix
    restarts itself by starting the new one first, so that is no gap."""
    idle = -60
    while idle < 30:
        sleep(5)
        idle = 0 if used() else idle + 5


def end_with_discord():
    wait_until_unused()
    print(time.strftime("%Y-%m-%d %H:%M:%S"), "oncord: Discord is closed, the proxy ends", flush=True)
    os._exit(0)  # no crash, so watch() ends too


def main():
    here = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    # A windowless build may have no stdout/stderr, and mitmproxy's first print would kill the proxy. A
    # console build would open a Terminal window on every Discord start.
    if sys.stdout is None or sys.stderr is None:
        log_dir = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "oncord"
        try:
            log_dir.mkdir(parents=True, exist_ok=True)
            log = open(log_dir / "proxy.log", "a", encoding="utf-8", buffering=1)
        except OSError:
            log = open(os.devnull, "w")
        if sys.stdout is None:
            sys.stdout = log
        if sys.stderr is None:
            sys.stderr = log
    if getattr(sys, "frozen", False):
        if not os.environ.pop("ONCORD_PROXY_CHILD", None):
            return watch(run_child)
        threading.Thread(target=end_with_discord, daemon=True, name="oncord-end").start()
    use_system_certificates()  # the updater, badges and plugins download with urllib
    # SSLKEYLOGFILE (set system-wide by some apps): mitmproxy would write every TLS key there, a leak, and if
    # the file can't be opened every connection fails. It is read on import, so drop it first.
    os.environ.pop("SSLKEYLOGFILE", None)
    os.environ.pop("MITMPROXY_SSLKEYLOGFILE", None)
    from mitmproxy.tools.main import mitmdump

    return mitmdump(["-s", str(here / "core" / "oncord.py")] + sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
