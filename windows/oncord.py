import os
import socket
import subprocess
import sys
import time
from pathlib import Path

PORT = int(os.environ.get("ONCORD_PORT", "47443"))
HERE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else HERE.parent
DATA = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "oncord"
CONFDIR = DATA / "mitmproxy"
LOCAL = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Discord"


def newest_phoenix():
    override = os.environ.get("ONCORD_PHOENIX")
    if override:
        return Path(override)
    builds = sorted(LOCAL.glob("phoenix-*"), key=lambda p: p.name)
    for b in reversed(builds):
        exe = b / "Discord.exe"
        if exe.exists():
            return exe
    return None


def port_open():
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", PORT)) == 0


def proxy_cmd():
    exe = ROOT / "oncord-proxy.exe"
    if exe.exists():
        return [str(exe)]
    venv = ROOT / ".venv" / "Scripts" / "mitmdump.exe"
    mitm = str(venv) if venv.exists() else "mitmdump"
    return [mitm, "-s", str(ROOT / "core" / "oncord.py")]


def start_proxy():
    if port_open():
        return
    DATA.mkdir(parents=True, exist_ok=True)
    cmd = proxy_cmd() + ["-q", "--listen-host", "127.0.0.1",
                         "--set", f"confdir={CONFDIR}",
                         "--mode", f"reverse:https://discord.com@{PORT}",
                         "--set", "keep_host_header=true"]
    flags = subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS
    with open(DATA / "proxy.log", "ab") as log:
        subprocess.Popen(cmd, stdout=log, stderr=log, stdin=subprocess.DEVNULL, creationflags=flags)
    for _ in range(100):
        if port_open():
            return
        time.sleep(0.1)
    sys.exit("oncord: the proxy didn't start; see " + str(DATA / "proxy.log"))


def ca_bundle():
    ca = CONFDIR / "mitmproxy-ca-cert.pem"
    for _ in range(50):
        if ca.exists():
            break
        time.sleep(0.1)
    return ca


def stop_proxy():
    subprocess.run(["taskkill", "/F", "/IM", "oncord-proxy.exe"],
                   creationflags=subprocess.CREATE_NO_WINDOW)


def run_pending_update():
    if not getattr(sys, "frozen", False):
        return
    sys.path.insert(0, str(HERE / "core"))
    try:
        import updater
        exe = updater.pending_windows_update()
    except Exception:
        return
    if exe:
        updater.PENDING.unlink(missing_ok=True)   # one try: a failed install won't loop
        subprocess.Popen([str(exe), "/S", "/RELAUNCH", f"/D={ROOT}"],
                         creationflags=subprocess.DETACHED_PROCESS)
        sys.exit(0)


def launcher_module():
    sys.path.insert(0, str(HERE / "core" if getattr(sys, "frozen", False) else ROOT / "core"))
    import launcher
    return launcher


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "stop":
        stop_proxy()
        return
    if len(sys.argv) > 1 and sys.argv[1] in ("inject", "uninject", "repair", "status"):
        sys.exit(launcher_module().main(sys.argv))
    run_pending_update()
    phoenix = newest_phoenix()
    if not phoenix:
        # opened from Discord's own (taken over) shortcut: open the normal Discord
        update = LOCAL / "Update.exe"
        if update.exists():
            subprocess.Popen([str(update), "--processStart", "Discord.exe"])
            return
        sys.exit("oncord: no Discord Phoenix found under %LOCALAPPDATA%\\Discord")
    start_proxy()
    env = dict(os.environ, ONCORD_PORT=str(PORT), ONCORD_CA=str(ca_bundle()))
    inject = ROOT / "oncord-inject.exe"
    dll = ROOT / "oncord.dll"
    subprocess.Popen([str(inject), str(dll), str(phoenix)] + sys.argv[1:], env=env)
    try:
        launcher_module().refresh()
    except Exception:
        pass


if __name__ == "__main__":
    main()
