# SPDX-License-Identifier: GPL-3.0-or-later
"""Get Phoenix in the installer (installer/phoenix_download.py), with a made-up Discord in a
temporary HOME whose updater_bootstrap plays every ending. No window, no network."""

import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from helpers import temp_home

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "installer"))
import oncord_installer as oi

import phoenix_download as pd

# what Discord's real tool prints and leaves (1.0.174 on Linux), for each word in $FAKE
TOOL = """#!/bin/sh
echo "$@" >>"$HOME/asked"
echo "Checking for updates..."
root=$4 new=.phoenix-2.0.5.installing
half() { mkdir -p "$root/$new/bin"; echo x >"$root/$new/bin/discord-phoenix"; }
case $(cat "$HOME/fake") in
ok) echo "Downloading update 1 of 1... - downloaded 40%, installed 0%"; half
    echo "Installing update 1 of 1... - downloaded 100%, installed 70%"
    mv "$root/$new" "$root/phoenix-2.0.5"; echo "Starting..."; echo phoenix-2.0.5 ;;
offline) echo 'Installation failed: Other(Reqwest(reqwest::Error { source: ConnectError("dns error") }))'; exit 1 ;;
old) echo "error: Found argument '--distribution' which wasn't expected, or isn't valid in this context"; exit 1 ;;
full) half; echo "Installation failed: No space left on device (os error 28)"; exit 1 ;;
half) half; echo "Downloading update 1 of 1... - downloaded 40%, installed 0%"; exit 0 ;;
app) echo "Starting..."; echo app-1.0.174 ;;
slow) half; echo "Downloading update 1 of 1... - downloaded 3%, installed 0%"; exec sleep 60 ;;
esac
"""


def setup(say="ok"):
    home = temp_home("oncord-get-")
    program = home / "discord-package"
    program.mkdir()
    (home / "path").mkdir()
    for name, text in (("discord", "#!/bin/sh\n"), ("updater_bootstrap", TOOL)):
        (program / name).write_text(text)
        (program / name).chmod(0o755)
    (home / "path/discord").symlink_to(program / "discord")
    root = home / ".config/discord"
    (root / "app-1.0.174").mkdir(parents=True)
    (root / "launcher_settings.toml").write_text('distribution = "app"\n')
    (home / "fake").write_text(say)
    os.environ["PATH"] = f"{home / 'path'}:/usr/bin:/bin"
    return home, root


def attempt(cancelled=None):
    """download()'s answer, or the error's text, and the steps shown."""
    steps = []
    try:
        got = pd.download(
            lambda line: None, lambda text, pct=None: steps.append((text, pct)), cancelled or threading.Event()
        )
    except (RuntimeError, pd.Cancelled) as e:
        got = e
    return got, steps


def test_success():
    home, root = setup()
    assert pd.why_not() is None and pd.tool() == home / "discord-package/updater_bootstrap"
    got, steps = attempt()
    assert got == "phoenix-2.0.5" and (home / "asked").read_text(encoding="utf-8").split() == [
        "--no-gui", "--distribution", "phoenix", str(root), "stable",
    ]  # fmt: skip
    assert [p for _t, p in steps] == [None, 40, 70] and "installing" in steps[-1][0]


def test_failures():
    for say, word in (
        ("offline", "internet connection"),
        ("old", "updates itself"),
        ("full", "disk is full"),
        ("half", "downloaded 40%"),
        ("app", "app-1.0.174"),
    ):
        _home, root = setup(say)
        got, _steps = attempt()
        assert isinstance(got, RuntimeError) and word in str(got), (say, got)
        # a half-written Phoenix doesn't count, and what the launcher opens is as it was
        assert oi.Backend().phoenix() is None
        assert (root / "launcher_settings.toml").read_text(encoding="utf-8") == 'distribution = "app"\n'

    home, _root = setup()
    usage, pd.shutil.disk_usage = shutil.disk_usage, lambda path: shutil._ntuple_diskusage(9, 8, 1)
    try:
        assert "free space" in str(attempt()[0]) and not (home / "asked").exists()
    finally:
        pd.shutil.disk_usage = usage

    setup("slow")
    limit, pd.SILENCE = pd.SILENCE, 1
    assert "stopped answering" in str(attempt()[0])
    pd.SILENCE = limit


def test_cancel():
    setup("slow")
    cancelled = threading.Event()
    threading.Timer(0.5, cancelled.set).start()
    started = time.monotonic()
    got, _steps = attempt(cancelled)
    assert isinstance(got, pd.Cancelled) and time.monotonic() - started < 10


def test_which_discord():
    """No button, and the reason, where Discord's tool isn't."""
    home, root = setup()
    (home / "discord-package/updater_bootstrap").unlink()
    os.environ["PATH"] = str(home / "path")
    known, pd._program_folders = pd._program_folders, list  # this machine's own Discord
    try:
        assert pd.why_not() == pd.LINUX_PACKAGE
        (home / ".local/share/flatpak/app/com.discordapp.Discord").mkdir(parents=True)
        assert "Flatpak" in pd.why_not()
        shutil.rmtree(home / ".local/share/flatpak")
        shutil.rmtree(root)
        (home / "path/discord").unlink()
        (home / "path/discord").write_text("#!/bin/sh\n# oncord-launcher: opens Discord with oncord.\n")
        (home / "path/discord").chmod(0o755)
        if not Path("/var/lib/flatpak/app/com.discordapp.Discord").exists() and not Path("/snap/discord").exists():
            assert pd.why_not() == pd.NO_DISCORD  # only our own script is called discord
        assert "Discord" in str(attempt()[0])
    finally:
        pd._program_folders = known


def _open_discord(root, stubborn=False):
    """A process running from Discord's folder, as the normal Discord does."""
    program = root / "app-1.0.174/Discord"
    program.unlink(missing_ok=True)  # one that is just ending can still have it open
    shutil.copy(sys.executable, program)
    code = (
        "import signal,time;"
        + ("signal.signal(15, signal.SIG_IGN);" if stubborn else "")
        + "print(1,flush=True);time.sleep(60)"
    )
    env = {**os.environ, "PYTHONHOME": sys.base_prefix}
    p = subprocess.Popen([program, "-c", code], stdout=subprocess.PIPE, env=env)
    assert p.stdout.readline(), "the made-up Discord didn't start"
    threading.Thread(target=p.wait, daemon=True).start()  # so it doesn't stay a zombie
    return p


def test_closing_discord():
    _home, root = setup()
    assert pd.running() == []
    p = _open_discord(root)
    assert pd.running() == [p.pid]
    pd.close()
    assert pd.running() == []

    p = _open_discord(root, stubborn=True)
    wait, pd.CLOSING = pd.CLOSING, 1
    try:
        pd.close()
        raise AssertionError("it ignored us")
    except pd.StillOpen:
        assert pd.running() == [p.pid], "never ended without asking"
    finally:
        pd.CLOSING = wait
    pd.close(force=True)
    assert pd.running() == []


class Now:
    """A thread that runs its work right away."""

    def __init__(self, target, daemon=None):
        self.start = target


def test_window():
    """What the page is told, and that oncord is installed before anyone can open Phoenix."""
    _home, _root = setup()
    api, told = oi.Api(), []
    api._js = lambda fn, *a: told.append((fn, *a)) if fn not in ("log", "step") else None
    api._backend.install = lambda: told.append(("install", api._backend.phoenix()[0]))
    threads, running, close = oi.threading.Thread, pd.running, pd.close

    def press(answer=""):
        told.clear()
        oi.threading.Thread = Now
        try:
            api.get_phoenix(answer)
        finally:
            oi.threading.Thread = threads
        return [t[0] for t in told]

    try:
        pd.running = lambda: [1]
        assert press() == ["discord_open"] and told == [("discord_open", False)]  # asks first
        asked = []
        pd.close = lambda force=False: asked.append(force)
        assert press("close") == ["getting", "downloaded", "install", "done"] and told[2][1] == "2.0.5" and told[3][1]
        assert press("force") and asked == [False, False, True, False]

        def stays(force=False):
            raise pd.StillOpen

        pd.close = stays
        assert press("close") == ["getting", "discord_open"] and told[-1][1] is True
    finally:
        pd.running, pd.close = running, close

    def broken():
        raise RuntimeError("no connection")

    api._backend.install = broken
    assert press() == ["getting", "downloaded", "done"] and "opens as it did before" in told[-1][2]

    page = (ROOT / "installer/ui.html").read_text(encoding="utf-8")
    for name in ("discord_open", "getting", "downloaded", "cancelled"):
        assert f"  {name}(" in page, name


if __name__ == "__main__":
    if sys.platform.startswith("linux"):
        test_success()
        test_failures()
        test_cancel()
        test_which_discord()
        test_closing_discord()
        test_window()
        print("phoenix download ok")
    else:
        print(f"SKIPPED: the made-up Discord is a Linux one (this is {sys.platform})")
