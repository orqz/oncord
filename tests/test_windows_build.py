# SPDX-License-Identifier: GPL-3.0-or-later
"""The Windows parts that can be checked anywhere: oncord-inject.exe's command line (windows/inject.c), and that the
hooks for a second, test Phoenix are only in oncord-test.dll."""

import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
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


if __name__ == "__main__":
    test_command_line()
    test_no_test_hooks_in_the_release()
    print("windows build ok")
