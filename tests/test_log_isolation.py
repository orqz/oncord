# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests never write to the real oncord.log: a script under tests/ gets a temp data folder, ONCORD_DATA_DIR
picks one, and the proxy itself uses the usual place."""

import os
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REAL = Path.home() / ".local/share/oncord/oncord.log"
MARK = f"a line from test_log_isolation {uuid.uuid4().hex}"  # a running proxy may write REAL meanwhile

os.environ.pop("ONCORD_DATA_DIR", None)  # no help from parity_common: the fallback alone
os.environ["ONCORD_NO_NATIVE_BRIDGE"] = "1"
sys.path.insert(0, str(ROOT / "core"))
import oncord


def test_log_isolation():
    assert oncord.LOG_FILE != REAL and Path.home() / ".local/share/oncord" not in oncord.LOG_FILE.parents, (
        oncord.LOG_FILE
    )
    assert Path(tempfile.gettempdir()) in oncord.LOG_FILE.parents, oncord.LOG_FILE
    oncord.log.info(MARK)
    for h in oncord.log.handlers:
        h.flush()
    assert MARK in oncord.LOG_FILE.read_text("utf-8")
    assert not REAL.exists() or MARK not in REAL.read_text("utf-8", errors="replace"), (
        "the test wrote into the real oncord.log"
    )

    # settings, the native files and plugin files: temp folders too, never ~/.config/oncord
    import oncord_native
    import updater

    TMP = Path(tempfile.gettempdir()).resolve()
    plugin = {p.NAME: p for p in oncord.PLUGINS}
    for path in (
        oncord.CONFIG,
        oncord_native.DIR,
        updater.DATA,
        plugin["PlatformIndicators"].FILE,
        plugin["QuickCSS"].DIR,
        plugin["petpet"].DATA,
        plugin["OncordBadges"].DATA,
        plugin["Decor"].CACHE,
        plugin["USRBG"].CACHE,
    ):
        path = Path(path).resolve()
        assert TMP in path.parents, path
        assert (
            Path.home() / ".config/oncord" not in path.parents
            and Path.home() / ".local/share/oncord" not in path.parents
        ), path

    # outside tests/: ONCORD_DATA_DIR if set, else the usual place under HOME
    code = "import sys; sys.argv[0] = 'proxy'; sys.path.insert(0, sys.argv[1]); import oncord; print(oncord.LOG_FILE)"
    home = Path(tempfile.mkdtemp())
    env = dict(os.environ, HOME=str(home), USERPROFILE=str(home), ONCORD_NO_NATIVE_BRIDGE="1")
    env.pop("ONCORD_DATA_DIR", None)
    out = subprocess.run(
        [sys.executable, "-c", code, str(ROOT / "core")],
        env=env,
        cwd=str(home),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert out.returncode == 0, out.stderr
    assert Path(out.stdout.strip().splitlines()[-1]) == home / ".local/share/oncord/oncord.log", out.stdout
    mine = Path(tempfile.mkdtemp())
    env["ONCORD_DATA_DIR"] = str(mine)
    out = subprocess.run(
        [sys.executable, "-c", code, str(ROOT / "core")],
        env=env,
        cwd=str(home),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert out.returncode == 0, out.stderr
    assert Path(out.stdout.strip().splitlines()[-1]) == mine / "oncord.log", out.stdout
    print("log isolation ok")


if __name__ == "__main__":
    test_log_isolation()
