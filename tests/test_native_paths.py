# SPDX-License-Identifier: GPL-3.0-or-later
"""preload/core/paths.c: oncord's folder from XDG_CONFIG_HOME (empty counts as unset) or HOME, the same one
the proxy writes to."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from native_c import run

PATHS = (ROOT / "preload" / "core" / "paths.c").read_text(encoding="utf-8")


def test_paths():
    code = (
        "#include <stdio.h>\n#include <stdlib.h>\n"
        + PATHS
        + r"""
int main(int argc, char **argv) {
    if (argv[1][0] == 'u') unsetenv("XDG_CONFIG_HOME");
    else setenv("XDG_CONFIG_HOME", argv[1] + 1, 1);
    setenv("HOME", "/home/someone", 1);
    setenv("USERPROFILE", "C:\\Users\\someone", 1);   // Windows' home
    paths_init();
    char p[512];
    path_of(p, sizeof p, "native-state.txt");
    puts(p);
    return 0;
}
"""
    )
    out = {mode: run(code, mode) for mode in ("u", "=", "=/x/cfg")}
    if out["u"] is None:
        return  # no C compiler here
    if out["u"].startswith("C:"):  # built for Windows: USERPROFILE, backslashes
        assert out["u"] == "C:\\Users\\someone\\.config\\oncord\\native-state.txt\n", out
        assert out["=/x/cfg"] == "/x/cfg\\oncord\\native-state.txt\n", out
    else:
        assert out["u"] == "/home/someone/.config/oncord/native-state.txt\n", out
        assert out["=/x/cfg"] == "/x/cfg/oncord/native-state.txt\n", out
    assert out["="] == out["u"], "an empty XDG_CONFIG_HOME is unset"


if __name__ == "__main__":
    test_paths()
