# SPDX-License-Identifier: GPL-3.0-or-later
"""Puts a Python with oncord's packages into a release, so people don't need their own.

    python tools/ci/bundle_python.py SYSTEM FOLDER             FOLDER is a release: adds python/, takes the sources out
    python tools/ci/bundle_python.py --plain SYSTEM FOLDER     only that Python, as it is, in FOLDER/python

SYSTEM is one of python-standalone.txt's (linux-x86_64, macos-arm64...); any computer can do it for each of them.
The Python runs from any folder.
"""

import hashlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path

CI = Path(__file__).resolve().parent
RELEASES = "https://github.com/astral-sh/python-build-standalone/releases/download"
VERSION = "3.14"
# the oldest systems it has to run on: glibc 2.28 (Phoenix needs 2.35) and macOS 13, as in macos/Makefile
GLIBC, MACOS = 28, 13
PACKAGES = {
    "linux-x86_64": ("bundle-linux.txt", [f"manylinux_2_{n}_x86_64" for n in range(GLIBC, 4, -1)]),
    "linux-arm64": ("bundle-linux.txt", [f"manylinux_2_{n}_aarch64" for n in range(GLIBC, 16, -1)]),
    "macos-arm64": ("bundle-macos-arm64.txt", [f"macosx_{MACOS}_0_arm64"]),
    "macos-x86_64": ("bundle-macos-x86_64.txt", [f"macosx_{MACOS}_0_x86_64"]),
}
# no use to the proxy or to a plugin: building, windows, tests. _dbm and _tkinter also bring licences of their own.
LEFT_OUT = (
    "include",
    "share",
    "lib/*.a",
    "lib/*.so*",
    "lib/*.dylib",
    "lib/pkgconfig",
    "lib/tcl*",
    "lib/tk*",
    "lib/itcl*",
    "lib/thread*",
    "lib/python3*/config-*",
    "lib/python3*/ensurepip",
    "lib/python3*/idlelib",
    "lib/python3*/lib-dynload/_dbm.*",
    "lib/python3*/lib-dynload/_test*",
    "lib/python3*/lib-dynload/_tkinter.*",
    "lib/python3*/site-packages/*",
    "lib/python3*/test",
    "lib/python3*/tkinter",
    "lib/python3*/turtle*",
)
# with these there, install.sh and the launchers would want a compiler
SOURCES = ("preload/*", "plugins/*/native.*", "macos/*.c", "macos/*.h", "macos/Makefile")
# pip's own would name the folder it was made in; this one is started by its full path
MITMDUMP = """\
#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
exec "${0%/*}/python" -s -c 'from mitmproxy.tools.main import mitmdump; mitmdump()' "$@"
"""


def pinned(system):
    """(address, SHA-256)"""
    lines = [line.split() for line in (CI / "python-standalone.txt").read_text(encoding="utf-8").splitlines()]
    release = next(line[1] for line in lines if line[0] == "release")
    sha256, name = next(line[1:] for line in lines if line[0] == system)
    return f"{RELEASES}/{release}/{urllib.parse.quote(name)}", sha256


def get_python(system, folder):
    url, sha256 = pinned(system)
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "python.tar.gz"
        with urllib.request.urlopen(url, timeout=120) as r, open(archive, "wb") as f:
            shutil.copyfileobj(r, f)
        if hashlib.sha256(archive.read_bytes()).hexdigest() != sha256:
            raise SystemExit(f"{url} isn't the file in python-standalone.txt")
        with tarfile.open(archive) as t:
            t.extractall(folder, filter="tar")


def remove(folder, patterns, keep=()):
    for pattern in patterns:
        for path in list(folder.glob(pattern)):
            if path.suffix not in keep and path.name not in keep:
                shutil.rmtree(path) if path.is_dir() and not path.is_symlink() else path.unlink()


def leave_out(python):
    for cache in list(python.rglob("__pycache__")):
        shutil.rmtree(cache)
    program = (python / "bin" / f"python{VERSION}").read_bytes()
    needed = [p.name for p in (python / "lib").glob("libpython*") if p.name.encode() in program]
    remove(python, LEFT_OUT, keep=needed)
    for path in (python / "bin").iterdir():
        if path.name not in ("python", "python3", f"python{VERSION}"):
            path.unlink()


def add_packages(system, python):
    names, platforms = PACKAGES[system]
    packages = python / "lib" / f"python{VERSION}" / "site-packages"
    where = [part for name in platforms for part in ("--platform", name)]
    abis = [part for name in (f"cp{VERSION.replace('.', '')}", "abi3", "none") for part in ("--abi", name)]
    # --no-deps: the list is complete, and pip would choose for the computer it runs on
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "--no-compile"]
        + ["--require-hashes", "--no-deps", "--only-binary=:all:", "--implementation=cp"]
        + [f"--python-version={VERSION}", *where, *abis, "--target", str(packages), "-r", str(CI / names)],
        check=True,
    )
    shutil.rmtree(packages / "bin", ignore_errors=True)  # programs that name this computer's Python


def finish(python):
    mitmdump = python / "bin" / "mitmdump"
    mitmdump.write_text(MITMDUMP, encoding="utf-8")
    mitmdump.chmod(0o755)
    shutil.copy(CI / "python-standalone-licences.txt", python / "LICENCES.txt")


def main(system, folder, plain=False):
    if (folder / "python").exists():
        raise SystemExit(f"{folder / 'python'} is there already")
    folder.mkdir(parents=True, exist_ok=True)
    get_python(system, folder)
    if not plain:
        leave_out(folder / "python")
        add_packages(system, folder / "python")
        finish(folder / "python")
        remove(folder, SOURCES, keep=(".so",))


if __name__ == "__main__":
    options = [a for a in sys.argv[1:] if a != "--plain"]
    if len(options) != 2 or options[0] not in PACKAGES:
        sys.exit(__doc__)
    main(options[0], Path(options[1]), "--plain" in sys.argv)
