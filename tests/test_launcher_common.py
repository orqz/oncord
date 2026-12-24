# SPDX-License-Identifier: GPL-3.0-or-later
"""launchers/common.sh and the mitmdump command line (core/proxy_args.py). The macOS branches run here with
a fake `uname` and a BSD-style `stat`."""

import contextlib
import importlib.util
import io
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from own_processes import only_ours

only_ours()

REPO = Path(__file__).resolve().parent.parent
COMMON = REPO / "launchers" / "common.sh"

if not sys.platform.startswith("linux") or not shutil.which("bash"):
    print("skip: launcher shell tests run on Linux")
    sys.exit(0)

for script in (REPO / "oncord", REPO / "macos" / "oncord", COMMON):
    r = subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True)
    assert r.returncode == 0, (script, r.stderr)

tmp = Path(tempfile.mkdtemp(prefix="oncord-common-"))
home = tmp / "home"
home.mkdir()
root = tmp / "oncord"
(root / "core").mkdir(parents=True)
(root / "plugins").mkdir()
(root / "VERSION").write_text("9.8.7\n")
(root / "core" / "a.py").write_text("")
(root / "plugins" / "b.py").write_text("")
(root / "plugins" / "notes.txt").write_text("")  # not a .py: ignored
os.utime(root / "core" / "a.py", (1700000000, 1700000000))
os.utime(root / "plugins" / "b.py", (1700000500.25, 1700000500.25))
os.utime(root / "plugins" / "notes.txt", (1800000000, 1800000000))

# a macOS look-alike: uname says Darwin, stat takes BSD's `-f %m`
mac_bin = tmp / "macbin"
mac_bin.mkdir()
(mac_bin / "uname").write_text("#!/bin/sh\necho Darwin\n")
(mac_bin / "stat").write_text(
    '#!/bin/sh\n[ "$1" = -f ] && [ "$2" = %m ] || exit 2\nshift 2\nexec /usr/bin/stat -c %Y "$@"\n'
)
for f in mac_bin.iterdir():
    f.chmod(0o755)


def sh(body, mac=False, **env):
    """Run body after sourcing common.sh the way the launchers do."""
    e = {
        "PATH": (f"{mac_bin}:" if mac else "") + "/usr/bin:/bin",
        "HOME": str(home),
        "USER": os.environ.get("USER", "me"),
        "ONCORD_DIR": str(root),
    }
    e.update(env)
    r = subprocess.run(
        ["bash", "-c", f'set -euo pipefail; . "{COMMON}"; {body}'], env=e, capture_output=True, text=True, timeout=60
    )
    assert r.returncode == 0, (body, r.returncode, r.stderr)
    return r.stdout


# folders and port; an empty XDG_DATA_HOME counts as unset
assert sh('echo "$DATA $PORT $ONCORD_MAC"') == f"{home}/.local/share/oncord 47443 0\n"
assert sh('echo "$DATA"', XDG_DATA_HOME="") == f"{home}/.local/share/oncord\n"
assert sh('echo "$DATA $PORT"', XDG_DATA_HOME=str(tmp / "xdg"), ONCORD_PORT="4") == f"{tmp}/xdg/oncord 4\n"
assert (tmp / "xdg" / "oncord").is_dir()
assert sh('echo "$ONCORD_MAC"', mac=True) == "1\n"

# the code stamp: VERSION plus the newest .py time (find -printf on Linux, stat -f on macOS)
assert sh("code_stamp") == "9.8.7-1700000500.2500000000\n", sh("code_stamp")
assert sh("code_stamp", mac=True) == "9.8.7-1700000500\n", sh("code_stamp", mac=True)
# no VERSION, no plugins folder: still a stamp, and `set -e` doesn't stop the launcher
shutil.copytree(root, tmp / "bare")
(tmp / "bare" / "VERSION").unlink()
shutil.rmtree(tmp / "bare" / "plugins")
assert sh("code_stamp; echo still here", ONCORD_DIR=str(tmp / "bare")) == "-1700000000.0000000000\nstill here\n"

# big logs are cut to their end, also while the proxy runs; the program writing one goes on in it
logs = home / ".local/share/oncord"
(logs / "small.log").write_text("kept\n")
with open(logs / "phoenix.log", "a") as writer:
    writer.write("old\n" * 2_000_000 + "last\n")
    writer.flush()
    assert sh("echo ok") == "ok\n"
    assert (logs / "phoenix.log").stat().st_size == 0
    writer.write("new\n")
assert (logs / "phoenix.log").read_text(encoding="utf-8") == "new\n"
kept = (logs / "phoenix.log.1").read_text(encoding="utf-8")
assert len(kept) == 5_000_000 and kept.endswith("old\nlast\n")
assert (logs / "small.log").read_text(encoding="utf-8") == "kept\n" and not (logs / "small.log.1").exists()
(logs / "phoenix.log").write_text("x" * 6_000_000)
sh("trim_logs; echo ok", mac=True)
assert (logs / "phoenix.log").stat().st_size == 0
assert "trim_logs" in COMMON.read_text(encoding="utf-8").split("run_proxy_daemon()")[1].split("\n}")[0]

# the wait helpers never fail (`set -e`), and stop as soon as they can
t = time.time()
assert sh("wait_until true; wait_while false; echo ok") == "ok\n" and time.time() - t < 5

# restart_stale_proxy: a stand-in "daemon" (a shell with a listening child), and proxy-stamp saying which code
# it runs
with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
listen = (
    f"import socket,time; s=socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); "
    f"s.bind(('127.0.0.1',{port})); s.listen(); time.sleep(120)"
)
data = home / ".local/share/oncord"


def fake_daemon(stamp):
    d = subprocess.Popen(["bash", "-c", f'{sys.executable} -c "{listen}" & wait'])
    data.mkdir(parents=True, exist_ok=True)
    (data / "proxy-stamp").write_text(f"{d.pid} {stamp}\n")
    for _ in range(100):
        with socket.socket() as c:
            if c.connect_ex(("127.0.0.1", port)) == 0:
                return d
        time.sleep(0.05)
    raise AssertionError("the fake proxy didn't listen")


no_phoenix = "phoenix_running() { return 1; }; "
current = sh("code_stamp").strip()
# same code: kept
d = fake_daemon(current)
assert sh(no_phoenix + "restart_stale_proxy; port_open && echo open", ONCORD_PORT=str(port)) == "open\n"
assert d.poll() is None
# a Phoenix still uses it: kept, even on older code
(data / "proxy-stamp").write_text(f"{d.pid} 0.0.1-1\n")
assert (
    sh("phoenix_running() { return 0; }; restart_stale_proxy; port_open && echo open", ONCORD_PORT=str(port))
    == "open\n"
)
# older code and no Phoenix: stopped, port free
out = sh(no_phoenix + "restart_stale_proxy; port_open || echo closed", ONCORD_PORT=str(port))
assert out == "oncord: the proxy runs older code, restarting it\nclosed\n", out
assert d.wait(timeout=10) is not None
# no proxy-stamp: whose proxy it is isn't known, so it is left alone, and none is searched for by name
d = fake_daemon(current)
(data / "proxy-stamp").unlink()
assert sh(no_phoenix + "restart_stale_proxy; port_open && echo open", ONCORD_PORT=str(port)) == "open\n"
assert d.poll() is None and "pgrep" not in COMMON.read_text(encoding="utf-8")
subprocess.run(["pkill", "-P", str(d.pid)], check=True)
d.wait(timeout=10)
# nothing listening: nothing to do
assert sh(no_phoenix + "restart_stale_proxy; echo done", ONCORD_PORT=str(port)) == "done\n"

# core/proxy_args.py run as a program becomes mitmdump (here a stand-in that prints its arguments)
sys.path.insert(0, str(REPO / "core"))
import proxy_args

fake_mitm = tmp / "mitmdump"
fake_mitm.write_text('#!/bin/sh\necho "pid $$"\nfor a; do echo "$a"; done\n')
fake_mitm.chmod(0o755)
expected = [
    str(fake_mitm),
    "-q",
    "--listen-host",
    "127.0.0.1",
    "--set",
    "confdir=/d a/mitmproxy",
    "--mode",
    "reverse:https://discord.com@47630",
    "--set",
    "keep_host_header=true",
    "-s",
    "/o/core/oncord.py",
]
assert proxy_args.command(fake_mitm, "/d a/mitmproxy", 47630, "/o/core/oncord.py") == expected
p = subprocess.Popen(
    [sys.executable, str(REPO / "core/proxy_args.py"), str(fake_mitm), "/d a/mitmproxy", "47630", "/o/core/oncord.py"],
    stdout=subprocess.PIPE,
    text=True,
)
lines = p.communicate(timeout=30)[0].splitlines()
assert lines[0] == f"pid {p.pid}", (lines[0], p.pid)  # exec: the same process
assert lines[1:] == expected[1:], lines
assert subprocess.run([sys.executable, str(REPO / "core/proxy_args.py")], capture_output=True).returncode != 0

# the shell launchers' daemon goes through it too
venv_bin = root / ".venv" / "bin"
venv_bin.mkdir(parents=True)
(venv_bin / "python").symlink_to(sys.executable)
shutil.copy(fake_mitm, venv_bin / "mitmdump")
(root / "core" / "proxy_args.py").symlink_to(REPO / "core" / "proxy_args.py")
r = subprocess.run(
    [
        "bash",
        "-c",
        f'set -euo pipefail; . "{COMMON}"; sleep() {{ command sleep 0.5; }}; phoenix_running() {{ return 1; }}; '
        "run_proxy_daemon",
    ],
    capture_output=True,
    text=True,
    timeout=60,
    env={
        "PATH": "/usr/bin:/bin",
        "HOME": str(home),
        "ONCORD_DIR": str(root),
        "ONCORD_PORT": "47630",
        "SSLKEYLOGFILE": "/k",
        "USER": "me",
    },
)
out = r.stdout.splitlines()
assert out[1:] == [  # exit status not checked: the EXIT trap kills a mitmdump that is gone
    "-q",
    "--listen-host",
    "127.0.0.1",
    "--set",
    f"confdir={data}/mitmproxy",
    "--mode",
    "reverse:https://discord.com@47630",
    "--set",
    "keep_host_header=true",
    "-s",
    f"{root}/core/oncord.py",
], r
assert (data / "proxy-stamp").read_text(encoding="utf-8").split()[1] == sh("code_stamp").strip()

# a proxy that crashes is started again on the same port, 3 times in 5 minutes; one that was asked to stop, or
# quits, isn't
mitm_runs = tmp / "mitm-runs"
(venv_bin / "mitmdump").write_text(f'#!/bin/bash\necho "$$ $*" >>"{mitm_runs}"\nkill -"$DIES" $$\nexit 1\n')


def daemon_runs(dies, before=""):
    mitm_runs.write_text("")
    r = subprocess.run(
        [
            "bash",
            "-c",
            f'set -euo pipefail; . "{COMMON}"; sleep() {{ command sleep 0.2; }}; phoenix_running() {{ return 0; }}; '
            f"{before} run_proxy_daemon",
        ],
        capture_output=True,
        text=True,
        timeout=60,
        env={"PATH": "/usr/bin:/bin", "HOME": str(home), "ONCORD_DIR": str(root), "ONCORD_PORT": "47630", "DIES": dies},
    )
    runs = mitm_runs.read_text(encoding="utf-8").splitlines()
    assert all("https://discord.com@47630" in line for line in runs), runs
    return len(runs), r.stdout


for how in ("SEGV", "ABRT", "KILL"):
    runs, out = daemon_runs(how)
    assert runs == 4 and out.count("starting it again") == 4 and out.count("not starting it again") == 1, (how, out)
for how in ("TERM", "INT", "HUP", "0"):  # 0 sends nothing: it exits with status 1
    assert daemon_runs(how) == (1, ""), how
# crashes from more than 5 minutes ago don't count
runs, out = daemon_runs("SEGV", before="CRASHES=3; SECONDS=300;")
assert runs == 4, out

# windows/proxy_main.py does the same for oncord-proxy.exe
spec = importlib.util.spec_from_file_location("oncord_proxy_main", REPO / "windows/proxy_main.py")
proxy_main = importlib.util.module_from_spec(spec)
spec.loader.exec_module(proxy_main)
CRASH = 0xC0000005
assert proxy_main.crashed(CRASH) and proxy_main.crashed(CRASH - 2**32) and proxy_main.crashed(0xC0000409)
assert not any(map(proxy_main.crashed, (0, 1, 0xC000013A)))  # quit, taskkill, sign out


def windows_runs(codes, seconds_apart=1):
    left, clock = list(codes), iter(range(0, 10**6, seconds_apart))
    with contextlib.redirect_stdout(io.StringIO()):
        proxy_main.watch(lambda: left.pop(0), lambda: next(clock))
    return len(codes) - len(left)


assert windows_runs([CRASH] * 9) == 4
assert windows_runs([CRASH, 1, 0]) == 2 and windows_runs([1, 0]) == 1
assert windows_runs([CRASH] * 8 + [0], seconds_apart=200) == 9

# windows/oncord.py starts its proxy with the same options
spec = importlib.util.spec_from_file_location("oncord_win_launcher_c", REPO / "windows/oncord.py")
win = importlib.util.module_from_spec(spec)
spec.loader.exec_module(win)
started = []
win.subprocess = type(
    "FakeSubprocess",
    (),
    {
        "CREATE_NO_WINDOW": 0,
        "DETACHED_PROCESS": 0,
        "DEVNULL": None,
        "Popen": staticmethod(lambda cmd, **kw: started.append(cmd)),
    },
)
win.DATA, win.CONFDIR, win.PORT = tmp / "win", tmp / "win" / "mitmproxy", port
win.ROOT = tmp / "winroot"
(win.ROOT / "proxy").mkdir(parents=True)
(win.ROOT / "proxy" / "oncord-proxy.exe").write_text("")
# it waits for native-ready: the port opens before the addon has written native-state.txt
os.environ["XDG_CONFIG_HOME"] = str(tmp / "wincfg")
ready = tmp / "wincfg" / "oncord" / "native-ready"
ready.parent.mkdir(parents=True)
ready.write_text("1\n")  # an older proxy's: deleted before starting
polls = []


def win_port():
    polls.append(ready.exists())
    if len(polls) == 4:
        ready.write_text("2\n")  # this proxy loaded its addon
    return len(polls) > 1


win.DATA.mkdir()
(win.DATA / "proxy.log").write_bytes(b"x" * 6_000_000)
win.port_open = win_port
win.time = type("T", (), {"sleep": staticmethod(lambda s: None)})
win.start_proxy()
assert started == [[str(win.ROOT / "proxy" / "oncord-proxy.exe"), *proxy_args.mitmdump_args(win.CONFDIR, port)]]
assert started[0][1:] == [
    "-q",
    "--listen-host",
    "127.0.0.1",
    "--set",
    f"confdir={win.CONFDIR}",
    "--mode",
    f"reverse:https://discord.com@{port}",
    "--set",
    "keep_host_header=true",
]
assert (win.DATA / "proxy.log").stat().st_size == 0 and (win.DATA / "proxy.log.1").exists()
assert polls[:4] == [True, False, False, False] and 4 <= len(polls) <= 6, polls
# already running: nothing to wait for, nothing started or deleted
started.clear()
win.port_open = lambda: True
win.start_proxy()
assert started == [] and ready.exists()
# no native-ready ever (an addon that broke): Discord still starts, after the limit
ready.unlink()
n = []
win.port_open = lambda: n.append(1) or len(n) > 1
win.fail = lambda text: (_ for _ in ()).throw(AssertionError(text))
win.start_proxy()
assert len(started) == 1 and 100 <= len(n) <= 102, len(n)

# common.sh's start_proxy waits the same way (a stand-in that writes native-ready a little later)
cfg = home / ".config" / "oncord"
cfg.mkdir(parents=True, exist_ok=True)
(cfg / "native-ready").write_text("old\n")
fake_self = tmp / "fake-oncord"
fake_self.write_text(
    f'#!/bin/bash\n{sys.executable} -c "{listen}" &\nsleep 0.6\necho $$ > "{cfg}/native-ready"\nwait\n'
)
fake_self.chmod(0o755)
t = time.time()
pid = sh(f'start_proxy "{fake_self}"; cat "$READY"', ONCORD_PORT=str(port)).strip()
took = time.time() - t
assert pid.isdigit(), pid  # this proxy's, not the old file
assert 0.5 < took < 5, took
assert sh(f'start_proxy "{fake_self}"', ONCORD_PORT=str(port)) == f"oncord: proxy already running on :{port}\n"
import signal

os.killpg(int(pid), signal.SIGTERM)  # setsid made the stand-in its group's leader

shutil.rmtree(tmp, ignore_errors=True)
print("launcher common tests passed")
