# SPDX-License-Identifier: GPL-3.0-or-later
"""Every native plugin compiles with no address table, as on an Intel Mac. A name
defined only beside one system's addresses breaks that build and no other."""

import pathlib
import platform
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from native_c import CC, ROOT

if CC is None or sys.platform != "linux" or platform.machine() != "x86_64":
    print("skipped: the native sources only compile here on 64-bit Linux")
    sys.exit(0)

r = subprocess.run(
    [CC, "-fsyntax-only", "-w", "-DONCORD_NO_TABLES", "-I.", "oncord_native.c"],
    cwd=ROOT / "preload",
    capture_output=True,
    text=True,
)
errors = [line for line in r.stderr.splitlines() if "error:" in line]
print("\n".join(errors[:20]))
assert r.returncode == 0, "a plugin needs something only one system's table defines"
print("the native plugins compile without any address table")
