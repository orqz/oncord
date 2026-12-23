# SPDX-License-Identifier: GPL-3.0-or-later
"""For tests that run oncord's launcher, which looks for Phoenix and the proxy among your processes and may stop them."""

import os
import shutil
import subprocess
import sys


def only_ours():
    """Run this test again where it sees no process but its own. Where that can't be done it is skipped, except on
    CI, which has no oncord of anyone's."""
    if not sys.platform.startswith("linux") or os.environ.pop("ONCORD_TEST_ALONE", None) == str(os.getppid()):
        return
    alone = ["unshare", "--user", "--map-current-user", "--pid", "--fork", "--kill-child", "--mount-proc"]
    if shutil.which("unshare") and subprocess.run([*alone, "true"], capture_output=True).returncode == 0:
        env = dict(os.environ, ONCORD_TEST_ALONE="0", XDG_RUNTIME_DIR="/nonexistent")
        env.pop("DBUS_SESSION_BUS_ADDRESS", None)  # no notifications on your desktop
        sys.exit(subprocess.run([*alone, sys.executable, *sys.argv], env=env).returncode)
    if not os.environ.get("CI"):
        print("skip: needs its own pid namespace (unshare)")
        sys.exit(0)
