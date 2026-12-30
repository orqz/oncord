# SPDX-License-Identifier: GPL-3.0-or-later
"""oncord.exe and oncord-proxy.exe for PyInstaller, run by windows/build.ps1. They share one Python and one set of
libraries in proxy\\, so nothing is unpacked at a start:

    dist\\oncord\\oncord.exe
    dist\\oncord\\oncord-proxy.exe
    dist\\oncord\\proxy\\...

The folder is called proxy because the setups up to v0.2.9 have one with that name: they replace it as a whole when
someone goes back to an older version, and leave nothing behind.
"""

import subprocess
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH).parent
CORE = ROOT / "core"
sys.path.insert(0, SPECPATH)
import version_info

# core\ and plugins\ are loaded from files at run time, so PyInstaller can't see what they import
files = [(str(ROOT / name), name) for name in ("core", "plugins", "assets")] + [(str(ROOT / "VERSION"), ".")]
hooks = ROOT / "build" / "hooks.sha256"
if hooks.exists():
    files.append((str(hooks), "."))
plugins = subprocess.run(
    [sys.executable, str(ROOT / "windows" / "plugin_imports.py")], stdout=subprocess.PIPE, text=True, check=True
).stdout.split()
mitm_files, mitm_programs, mitm_modules = collect_all("mitmproxy")

proxy = Analysis(
    [str(ROOT / "windows" / "proxy_main.py")],
    pathex=[str(CORE)],
    datas=files + mitm_files,
    binaries=mitm_programs,
    hiddenimports=[f.stem for f in CORE.glob("*.py")] + plugins + mitm_modules,
)
launcher = Analysis(
    [str(ROOT / "windows" / "oncord.py")],
    pathex=[str(CORE)],
    # windows\oncord.py loads these by name (core_module). The rest of core\ would pull in mitmproxy.
    hiddenimports=[
        "launcher",
        "discord_installs",
        "updater",
        "proxy_args",
        "discord_window",
        "windows_programs",
        "paths",
        "files",
    ],
)


def needed(entry):
    """Not the plugins' tests, and not WinDivert, a network driver, or the program that uses it. mitmproxy imports both
    packages on Windows, but opens their files only in its transparent and local modes, and oncord runs the reverse
    one."""
    path = Path(entry[0].replace("\\", "/"))
    if path.parts[0] == "plugins" and path.name.startswith("test") and path.suffix == ".py":
        return False
    return path.parts[0] not in ("pydivert", "mitmproxy_windows")


def program(analysis, name):
    return EXE(
        PYZ(analysis.pure),
        analysis.scripts,
        exclude_binaries=True,
        name=name,
        console=False,  # a console program opens a Terminal window
        upx=False,
        icon=str(ROOT / "windows" / "app.ico"),
        version=version_info.write(name + ".exe", ROOT / "build" / f"{name}.version.txt"),
        contents_directory="proxy",
    )


COLLECT(
    program(launcher, "oncord"),
    program(proxy, "oncord-proxy"),
    [entry for a in (proxy, launcher) for entry in a.binaries + a.datas if needed(entry)],
    upx=False,
    name="oncord",
)
