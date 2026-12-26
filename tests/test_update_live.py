# SPDX-License-Identifier: GPL-3.0-or-later
"""The files of the real v0.2.3 are swapped for this version's while its proxy runs, as the updater does on Linux and
macOS."""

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
OLD = "v0.2.3"
sys.path.insert(0, str(REPO / "core"))
import proxy_args

MITMDUMP = Path(sys.executable).with_name("mitmdump")


def wait(what, check, proxy, log, seconds=60):
    end = time.time() + seconds
    while not check():
        assert proxy.poll() is None, f"the proxy ended: {log.read_text(encoding='utf-8')[-2000:]}"
        assert time.time() < end, f"{what}: {log.read_text(encoding='utf-8')[-2000:]}"
        time.sleep(0.2)


def update_while_it_runs(small):
    tmp = Path(tempfile.mkdtemp(prefix="oncord-live-"))
    here, new, home = tmp / "oncord", tmp / "new", tmp / "home"
    for d in (here, new, home):
        d.mkdir()
    archive = subprocess.run(["git", "-C", str(REPO), "archive", OLD], capture_output=True)
    if archive.returncode or not MITMDUMP.exists():
        print(f"skip: needs {OLD} in git, and mitmdump beside this Python")
        return
    subprocess.run(["tar", "x", "-C", str(here)], input=archive.stdout, check=True)
    for part in ("core", "plugins", "assets"):
        shutil.copytree(REPO / part, new / part, ignore=shutil.ignore_patterns("__pycache__"))
    (new / "VERSION").write_text("9.9.9\n")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    nowhere = "http://127.0.0.1:9"  # what plugins and the updater would load
    env = {"PATH": os.environ["PATH"], "HOME": str(home), "HTTPS_PROXY": nowhere, "HTTP_PROXY": nowhere}
    config, out = home / ".config/oncord", tmp / "proxy.log"
    log = home / ".local/share/oncord/oncord.log"
    ready, state = config / "native-ready", config / "native-state.txt"

    def logged(text):
        return log.exists() and text in log.read_text(encoding="utf-8")

    def is_on(name):
        return f"\n{name}\t1\t" in "\n" + state.read_text(encoding="utf-8")

    confdir, addon = home / "mitmproxy", here / "core" / "oncord.py"
    command = proxy_args.command(confdir, port, addon)
    if not small:  # as up to v0.2.5
        command = [str(MITMDUMP), *proxy_args.mitmdump_args(confdir, port), "-s", str(addon)]
    with open(out, "wb") as f:
        proxy = subprocess.Popen(command, env=env, stdout=f, stderr=f)
    try:
        wait("v0.2.3 starts", lambda: ready.exists() and logged("oncord v0.2.3 ("), proxy, out)
        time.sleep(1.5)  # mitmproxy looks at the file's time every second
        os.utime(new / "core" / "oncord.py")
        here.rename(tmp / "old")
        new.rename(here)
        wait("the new version takes over", lambda: logged("oncord v9.9.9 ("), proxy, out)
        assert "Traceback" not in out.read_text(encoding="utf-8"), out.read_text(encoding="utf-8")[-2000:]
        before = is_on("Oneko")
        (config / "native-requests.txt").write_text(f"Oneko\t{0 if before else 1}\n")
        wait("a click on the page", lambda: is_on("Oneko") != before, proxy, out)
        with socket.socket() as s:
            assert s.connect_ex(("127.0.0.1", port)) == 0, "still on the same port"
    finally:
        proxy.kill()
        proxy.wait()
        shutil.rmtree(tmp, ignore_errors=True)


def test_update_while_it_runs():
    update_while_it_runs(small=False)
    update_while_it_runs(small=True)
    print("update while it runs ok")


if __name__ == "__main__":
    test_update_while_it_runs()
