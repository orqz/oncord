# SPDX-License-Identifier: GPL-3.0-or-later
"""The Python that a Linux or Mac release brings (tools/ci/bundle_python.py), and installing with it. The real one is
tried by tests/own_python.sh."""

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools" / "ci"))
import bundle_python

if os.name == "nt":
    print("skip: Windows has its own bundle")
    sys.exit(0)

CPUS = {"linux-x86_64": "x86_64-unknown-linux", "linux-arm64": "aarch64-unknown-linux"}
CPUS |= {"macos-arm64": "aarch64-apple", "macos-x86_64": "x86_64-apple"}
assert CPUS.keys() == bundle_python.PACKAGES.keys()
for system, cpu in CPUS.items():
    url, sha256 = bundle_python.pinned(system)
    assert f"cpython-{bundle_python.VERSION}." in url and cpu in url and re.fullmatch("[0-9a-f]{64}", sha256), url
    assert (ROOT / "tools/ci" / bundle_python.PACKAGES[system][0]).exists()

tmp = Path(tempfile.mkdtemp(prefix="oncord-own-python-"))
release, tools, home = tmp / "oncord", tmp / "tools", tmp / "home"
for folder in (tools, home):
    folder.mkdir()
# in place of the Python: says what it was asked to do
SAYS = f'#!/bin/sh\necho "$SSL_CERT_FILE|$*" >>"{tmp}/asked"\ncase "$*" in *mitmproxy*) exit ${{BROKEN:-0}} ;; esac\n'


def files(folder, *names):
    for name in names:
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text("")


def get_python(_system, folder):
    files(folder / "python", "bin/pip3", "bin/python3.14", "include/Python.h", "lib/libpython3.14.so.1.0")
    files(folder / "python/lib/python3.14", "os.py", "test/a.py", "site-packages/pip/a.py", "__pycache__/os.pyc")
    files(folder / "python/lib/python3.14/lib-dynload", "_ssl.so", "_dbm.cpython-314.so", "_tkinter.cpython-314.so")
    (folder / "python/bin/python3.14").write_text(SAYS)
    (folder / "python/bin/python3.14").chmod(0o755)
    (folder / "python/bin/python").symlink_to("python3.14")


release.mkdir()
for name in ("install.sh", "launchers", "core", "requirements.txt", "oncord", "assets"):
    (shutil.copytree if (ROOT / name).is_dir() else shutil.copy)(ROOT / name, release / name)
files(release, "preload/oncord_preload.so", "preload/Makefile", "preload/core/find.c")
files(release, "plugins/a/plugin.py", "plugins/a/native.h", "macos/oncord", "macos/Makefile", "macos/native_mac.c")
bundle_python.get_python = get_python
bundle_python.add_packages = lambda _system, python: files(python, "lib/python3.14/site-packages/mitmproxy/a.py")
bundle_python.main("linux-x86_64", release)
there = {str(p.relative_to(release)) for p in release.rglob("*") if p.is_file()}
assert {p for p in there if p.startswith("python/")} == {
    "python/LICENCES.txt",
    "python/bin/mitmdump",
    "python/bin/python",
    "python/bin/python3.14",
    "python/lib/python3.14/os.py",
    "python/lib/python3.14/lib-dynload/_ssl.so",
    "python/lib/python3.14/site-packages/mitmproxy/a.py",
}
assert {p for p in there if p.startswith(("preload/", "plugins/", "macos/"))} == {
    "preload/oncord_preload.so",
    "plugins/a/plugin.py",
    "macos/oncord",
}


if sys.platform.startswith("linux"):
    for tool in ("bash", "cat", "dirname", "ln", "mkdir", "mv", "readlink", "rm", "touch", "uname"):
        (tools / tool).symlink_to(shutil.which(tool, path="/usr/bin:/bin"))

    def install(*args, **env):
        env = {"PATH": str(tools), "HOME": str(home), **env}
        command = ["bash", str(release / "install.sh"), *args]
        return subprocess.run(command, env=env, capture_output=True, text=True)

    done = install("--prepare", str(tmp / "nowhere"))
    assert done.returncode == 0 and not (release / ".venv").exists(), done.stderr
    assert "compileall" in (tmp / "asked").read_text(encoding="utf-8")
    done = install("--prepared", "--no-inject")
    assert done.returncode == 0 and (home / ".local/bin/oncord").resolve() == release / "oncord", done.stderr
    done = install("--prepare", str(tmp / "nowhere"), BROKEN="1")
    assert done.returncode and "doesn't work on this PC" in done.stderr, done.stderr
    assert (release / "python/bin/python").exists()


ask = (
    f'ONCORD_DIR="{release}"; . "$ONCORD_DIR/launchers/common.sh"; echo "$PYTHON_BIN"; run_python x.py y; certificates'
)
certificates = tmp / "certificates.pem"
certificates.write_text("")
env = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "HOME": str(home), "SSL_CERT_FILE": str(certificates)}
said = subprocess.run(["bash", "-euc", ask], env=env, capture_output=True, text=True, check=True).stdout.splitlines()
assert said == [f"{release}/python/bin", str(certificates)], said
assert (tmp / "asked").read_text(encoding="utf-8").splitlines()[-1] == f"{certificates}|-s x.py y"

again = tmp / "again"
get_python("", again)
(again / "python/bin/python3.14").write_text("@executable_path/../lib/libpython3.14.so.1.0")
bundle_python.leave_out(again / "python")
assert (again / "python/lib/libpython3.14.so.1.0").exists()

shutil.rmtree(tmp)
print("own python ok")
