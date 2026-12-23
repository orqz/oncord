# SPDX-License-Identifier: GPL-3.0-or-later
"""ARM64 support: launchers pick the hooks for Phoenix's CPU, updater and installer the right Windows
setup, and the native parts build to a stub where they have no port. No network."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
sys.path.insert(0, str(ROOT / "installer"))
import importlib.util

import oncord_installer
from own_processes import only_ours

import updater

# windows/oncord.py by path: core/oncord.py has the same name


def test_arm():
    _spec = importlib.util.spec_from_file_location("oncord_win_launcher", ROOT / "windows/oncord.py")
    win_launcher = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(win_launcher)

    tmp = Path(tempfile.mkdtemp(prefix="oncord-arm-test-"))

    def fake_pe(path, machine, pe_offset=0x80):
        head = bytearray(0x200)
        head[0:2] = b"MZ"
        head[0x3C:0x40] = pe_offset.to_bytes(4, "little")
        head[pe_offset : pe_offset + 4] = b"PE\0\0"
        head[pe_offset + 4 : pe_offset + 6] = machine.to_bytes(2, "little")
        path.write_bytes(bytes(head))
        return path

    def fake_elf(path, machine):
        head = bytearray(64)
        head[0:4] = b"\x7fELF"
        head[4], head[5] = 2, 1  # 64-bit, little-endian
        head[18:20] = machine.to_bytes(2, "little")  # e_machine
        path.write_bytes(bytes(head))
        path.chmod(0o755)
        return path

    # Windows: the PE machine of Discord.exe picks the hook pair
    x64 = fake_pe(tmp / "x64.exe", 0x8664)
    arm = fake_pe(tmp / "arm.exe", 0xAA64)
    assert win_launcher.pe_machine(x64) == 0x8664
    assert win_launcher.pe_machine(arm) == 0xAA64
    assert win_launcher.pe_machine(tmp / "missing.exe") is None
    (tmp / "junk.exe").write_bytes(b"not a program")
    assert win_launcher.pe_machine(tmp / "junk.exe") is None
    assert win_launcher.hooks_for(x64, tmp) == (tmp / "oncord-inject.exe", tmp / "oncord.dll")
    assert win_launcher.hooks_for(arm, tmp) == (tmp / "oncord-inject-arm64.exe", tmp / "oncord-arm64.dll")
    # unreadable: the x64 pair
    assert win_launcher.hooks_for(tmp / "missing.exe", tmp) == (tmp / "oncord-inject.exe", tmp / "oncord.dll")
    # the downloaded ARM64 Phoenix, when a developer has it (ONCORD_TEST_PHOENIX_ARM64=path\to\Discord.exe)
    real = os.environ.get("ONCORD_TEST_PHOENIX_ARM64")
    if real:
        assert win_launcher.pe_machine(real) == 0xAA64, hex(win_launcher.pe_machine(real) or 0)

    # Windows: tasklist answers in the console's code page. Its 0x81 is a German ü, and nothing in cp1252
    run = subprocess.run
    for answer, ids in ((b"INFORMATION: ausgef\x81hrt.", set()), (b'"Discord.exe","12","Console","1","9 K"', {"12"})):
        prints = [sys.executable, "-c", f"import sys; sys.stdout.buffer.write({answer!r})"]
        fake = lambda _cmd, prints=prints, **kw: run(prints, **{**kw, "encoding": "cp1252"})  # noqa: E731
        with (
            mock.patch.object(subprocess, "run", fake),
            mock.patch.object(subprocess, "CREATE_NO_WINDOW", 0, create=True),
        ):
            assert win_launcher.tasklist() == ids, answer

    # Windows: the setup the updater and the installer download
    updater.windows_arm64 = lambda: True
    assert updater.asset_names("windows")[0] == "oncord-update-windows-arm64.exe"
    assert "oncord-update-windows.exe" in updater.asset_names("windows")  # older releases have no ARM64 one
    assert updater.asset_names("linux") == updater.ASSETS["linux"]  # one tarball for both CPUs
    updater.windows_arm64 = lambda: False
    assert updater.asset_names("windows") == updater.ASSETS["windows"]
    oncord_installer.windows_arm64 = lambda: True
    assert oncord_installer.windows_setup_names() == (
        "oncord-update-windows-arm64.exe",
        "oncord-update-windows.exe",
        "oncord-setup.exe",
    )
    oncord_installer.windows_arm64 = lambda: False
    assert oncord_installer.windows_setup_names() == ("oncord-update-windows.exe", "oncord-setup.exe")
    # the NSIS setup carries both pairs
    nsi = (ROOT / "windows/installer.nsi").read_text(encoding="utf-8")
    for f in ("oncord.dll", "oncord-inject.exe", "oncord-arm64.dll", "oncord-inject-arm64.exe"):
        assert f'File "{f}"' in nsi and f'Delete "$INSTDIR\\{f}"' in nsi, f

    # the native parts build to a stub on anything but x86-64 (macOS arm64 has its own port)
    native = (ROOT / "preload/oncord_native.c").read_text(encoding="utf-8")
    assert "#if !defined(__x86_64__) && !(defined(__APPLE__) && defined(__aarch64__))" in native
    assert native.rstrip().endswith("#endif  // x86-64")

    # the Makefiles name each CPU's files
    if shutil.which("make"):

        def planned(*args):
            return subprocess.run(["make", "-n", "-B", *args], capture_output=True, text=True, check=True).stdout

        assert "-o oncord_preload.aarch64.so.tmp" in planned("-C", str(ROOT / "preload"), "ARCH=aarch64")
        assert "-o oncord_preload.so.tmp" in planned("-C", str(ROOT / "preload"), "ARCH=x86_64")
        w = planned("-C", str(ROOT / "windows"), "ARCH=aarch64", "CC=aarch64-w64-mingw32-clang")
        assert "-o oncord-arm64.dll" in w and "-o oncord-inject-arm64.exe" in w
        w = planned("-C", str(ROOT / "windows"), "CC=x86_64-w64-mingw32-gcc")
        assert "-o oncord.dll" in w and "-o oncord-inject.exe" in w

    # Linux launcher: Phoenix's ELF machine picks the library, and the development channel's
    # bin/DiscordDevelopment is found. It's the other CPU's library, which isn't built here, so the launcher
    # stops before starting anything.
    if sys.platform.startswith("linux") and shutil.which("make") and shutil.which("cc"):
        host_arm = os.uname().machine in ("aarch64", "arm64")
        other_lib = ROOT / "preload" / ("oncord_preload.so" if host_arm else "oncord_preload.aarch64.so")
        if other_lib.exists():
            print("skip: the launcher test needs", other_lib.name, "not to exist")
        else:
            home = tmp / "home"
            phx = home / ".config/discorddevelopment/phoenix-2.0.2"
            (phx / "bin").mkdir(parents=True)
            bin_ = fake_elf(phx / "bin/DiscordDevelopment", 62 if host_arm else 183)
            env = dict(os.environ, HOME=str(home), ONCORD_PORT="1", XDG_DATA_HOME=str(home / "data"))
            env.pop("ONCORD_PHOENIX", None)
            r = subprocess.run(["bash", str(ROOT / "oncord")], env=env, capture_output=True, text=True, timeout=300)
            assert r.returncode == 1 and f"{other_lib.name} is missing" in r.stderr, (r.returncode, r.stderr)
            fake_elf(bin_, 40)  # 32-bit ARM: not supported
            r = subprocess.run(["bash", str(ROOT / "oncord")], env=env, capture_output=True, text=True, timeout=300)
            assert r.returncode == 1 and "doesn't support" in r.stderr, r.stderr

    shutil.rmtree(tmp, ignore_errors=True)
    print("ALL ARM TESTS PASSED")


if __name__ == "__main__":
    only_ours()
    test_arm()
