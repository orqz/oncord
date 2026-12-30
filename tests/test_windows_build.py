# SPDX-License-Identifier: GPL-3.0-or-later
"""The Windows parts that can be checked anywhere: oncord-inject.exe's command line (windows/inject.c), and that the
hooks for a second, test Phoenix are only in oncord-test.dll."""

import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "core")]
from native_c import defines, function, run

INJECT = (ROOT / "windows" / "inject.c").read_text(encoding="utf-8")
CODE = (
    r"""
#include <string.h>
#include <wchar.h>
#define SetLastError(e) ((void)0)
static void fail(const wchar_t *what) { printf("fail: %ls\n", what); exit(0); }
"""
    + defines(INJECT, "CMD_MAX")
    + "\n"
    + function(INJECT, "put")
    + "\n"
    + function(INJECT, "append_arg")
    + r"""
int main(int argc, char **argv) {
    static wchar_t cmd[CMD_MAX + 1], arg[CMD_MAX + 1];
    cmd[CMD_MAX] = 0x7777;
    int len = 0;
    if (argc == 3 && !strcmp(argv[1], "long")) {
        for (int i = atoi(argv[2]); i-- > 0;) arg[i] = L'\\';
        append_arg(cmd, &len, arg);
        printf("%d %d\n", len, cmd[CMD_MAX] == 0x7777 && !cmd[len]);
        return 0;
    }
    for (int i = 1; i < argc; i++) {
        mbstowcs(arg, argv[i], CMD_MAX);
        append_arg(cmd, &len, arg);
    }
    printf("%ls\n", cmd);
    return 0;
}
"""
)


def test_command_line():
    out = run(CODE, "Discord.exe", "a b", 'say "hi"', "C:\\dir\\", 'x\\"y', "")
    if out is None:
        print("no C compiler, the command line wasn't checked")
        return
    assert out.strip() == r'"Discord.exe" "a b" "say \"hi\"" "C:\dir\\" "x\\\"y" ""', out
    # an argument's last backslashes are doubled: 16382 are the most that fit with their quotes
    assert run(CODE, "long", 16382).split() == ["32766", "1"]
    assert run(CODE, "long", 16383).startswith("fail: the command line is too long")


def test_what_the_launcher_loads_by_name():
    """PyInstaller only packs what it is told about these, so oncord.exe wouldn't start without the rest."""
    used = set(re.findall(r'core_module\("(\w+)"\)', (ROOT / "windows/oncord.py").read_text(encoding="utf-8")))
    build = (ROOT / "windows/oncord.spec").read_text(encoding="utf-8")
    listed = re.search(r'hiddenimports=(\[\s*"launcher".*?\])', build, re.S)[1]
    assert used and used <= set(re.findall(r"\w+", listed)), used
    names = ", ".join(sorted(used))
    code = f"import sys; sys.path.insert(0, sys.argv[1]); import {names}; assert 'logs' not in sys.modules"
    subprocess.run([sys.executable, "-c", code, str(ROOT / "core")], check=True)


def test_no_test_hooks_in_the_release():
    if shutil.which("make"):
        for arch, cc in (("x86_64", "x86_64-w64-mingw32-gcc"), ("aarch64", "aarch64-w64-mingw32-clang")):
            make = ["make", "-n", "-B", "-C", str(ROOT / "windows"), f"ARCH={arch}", f"CC={cc}"]
            assert "TEST_HOOKS" not in subprocess.run(make, capture_output=True, text=True, check=True).stdout
            plan = subprocess.run([*make, "TEST_HOOKS=1"], capture_output=True, text=True, check=True).stdout
            assert "-DONCORD_TEST_HOOKS" in plan and "-o oncord-test" in plan
    for dll in (ROOT / "windows").glob("oncord*.dll"):
        built = dll.read_bytes()
        hooks = "ONCORD_TEST_".encode("utf-16-le") in built or b"ONCORD_TEST_" in built
        assert hooks == dll.name.startswith("oncord-test"), dll


def test_every_build_is_started():
    """tests/windows/package.ps1 starts both programs, so one that can't start never gets into a release."""
    build = (ROOT / "windows/build.ps1").read_text(encoding="utf-8")
    assert re.search(r"tests\\windows\\package\.ps1 dist\nif \(\$LASTEXITCODE\) \{ exit \$LASTEXITCODE \}\s*$", build)
    workflows = [f.read_text(encoding="utf-8") for f in (ROOT / ".github/workflows").glob("*.yml")]
    assert sum(text.count("windows\\build.ps1") for text in workflows) == 4 and not any(
        "oncord.spec" in t for t in workflows
    )
    package = (ROOT / "tests/windows/package.ps1").read_text(encoding="utf-8")
    assert 'Start-It "oncord.exe"' in package and 'Start-It "oncord-proxy.exe"' in package


def test_programs_say_what_they_are():
    """Properties > Details. tests/windows/package.ps1 reads it back from the built programs."""
    sys.path.insert(0, str(ROOT / "windows"))
    import version_info

    assert version_info.numbers("0.2.9-beta.1") == (0, 2, 9, 0) and version_info.numbers("1.2") == (1, 2, 0, 0)
    for program in version_info.PROGRAMS:
        text = version_info.text(program, "0.2.9-beta.1")
        compile(text, program, "eval")
        for said in (program, "orqz", "https://github.com/orqz/oncord", "0.2.9-beta.1"):
            assert repr(said) in text, (program, said)
    setup = (ROOT / "windows/installer.nsi").read_text(encoding="utf-8")
    release = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
    assert "VIProductVersion" in setup and setup.count("VIAddVersionKey") == 7
    assert release.count('"/DVERSION=$version" "/DNUMBERS=') == release.count("makensis.exe") == 2
    around = (ROOT / "windows/installer-app.nsi").read_text(encoding="utf-8")
    assert "RequestExecutionLevel user" in around and '"OriginalFilename" "oncord-installer.exe"' in around
    assert f'"FileDescription" "{version_info.PROGRAMS["oncord-installer.exe"]}"' in around
    assert 'level="asInvoker"' in (ROOT / "windows/inject.manifest").read_text(encoding="utf-8")
    for hook in [*(ROOT / "windows").glob("oncord*.dll"), *(ROOT / "windows").glob("oncord-inject*.exe")]:
        assert hook.suffix == ".dll" or b'level="asInvoker"' in hook.read_bytes(), hook
        assert "https://github.com/orqz/oncord".encode("utf-16-le") in hook.read_bytes(), hook


def test_installer_is_a_plain_folder():
    """The window's program isn't one that unpacks itself: installer-app.nsi puts it into a folder and cleans up."""
    release, check = (
        (ROOT / ".github/workflows" / name).read_text(encoding="utf-8")
        for name in ("release.yml", "installer-check.yml")
    )
    for text in (release, check):
        assert "windows\\build_installer.ps1" in text and text.index("nsis.ps1") < text.index("build_installer.ps1")
    windows = release[release.index("- name: Build (Windows)") :]
    assert "--onefile" not in windows and "--onefile" not in check
    build = (ROOT / "windows/build_installer.ps1").read_text(encoding="utf-8")
    assert re.search(r"installer_app\.ps1 dist\nif \(\$LASTEXITCODE\) \{ exit \$LASTEXITCODE \}\s*$", build)
    spec = (ROOT / "windows/installer-app.spec").read_text(encoding="utf-8")
    assert "exclude_binaries=True" in spec and "COLLECT(" in spec
    script = (ROOT / "windows/installer-app.nsi").read_text(encoding="utf-8")
    start = script.index("ExecWait")
    # neither the window nor what it opens may start in the folder that is removed after it
    assert script.index('SetOutPath "$LOCALAPPDATA"') < start < script.rindex('RMDir /r "${APP}"')


def test_nothing_unused_in_the_package():
    """WinDivert is a network driver, and only modes of mitmproxy that oncord never uses need it."""
    spec = (ROOT / "windows/oncord.spec").read_text(encoding="utf-8")
    assert "excludes=" not in spec and "upx=True" not in spec  # the packages stay, or the proxy doesn't start
    names = {}
    part = spec[spec.index("def needed") : spec.index("def program")]
    exec(compile(part, "oncord.spec", "exec"), {"Path": Path}, names)
    for path, kept in (
        ("pydivert\\windivert_dll\\WinDivert64.dll", False),
        ("pydivert/windivert_dll/WinDivert64.sys", False),
        ("mitmproxy_windows/windows-redirector.exe", False),
        ("mitmproxy_rs/mitmproxy_rs.pyd", True),
        ("plugins/no_track/test.py", False),
        ("plugins/no_track/plugin.py", True),
        ("python314.dll", True),
    ):
        assert names["needed"]((path, "", "DATA")) == kept, path
    from proxy_args import mitmdump_args

    assert "reverse:https://discord.com@1" in mitmdump_args("c", 1)


if __name__ == "__main__":
    test_command_line()
    test_what_the_launcher_loads_by_name()
    test_no_test_hooks_in_the_release()
    test_every_build_is_started()
    test_programs_say_what_they_are()
    test_installer_is_a_plain_folder()
    test_nothing_unused_in_the_package()
    print("windows build ok")
