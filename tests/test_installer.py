# SPDX-License-Identifier: GPL-3.0-or-later
"""The installer app's Backend on Linux, in a temporary HOME with a stub release."""

import json
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

# On Windows and macOS the Backend uses %LOCALAPPDATA% / ~/Applications, which a temporary HOME doesn't cover: it
# would change the real install.


def test_installer():
    if not sys.platform.startswith("linux"):
        print(f"SKIPPED: the installer test covers the Linux side only (this is {sys.platform})")
        return

    REPO = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(REPO / "installer"))
    from helpers import temp_home

    # nothing started here may open a window
    for k in ("DISPLAY", "WAYLAND_DISPLAY"):
        os.environ.pop(k, None)

    home = temp_home("oncord-it-")
    os.environ["XDG_CONFIG_HOME"] = str(home / ".config")
    import oncord_installer as oi  # reads HOME when a Backend is made

    release = home / "release"
    src = release / "oncord"
    (src / "core").mkdir(parents=True)
    for module in ("launcher.py", "discord_installs.py"):
        shutil.copy(REPO / "core" / module, src / "core" / module)
    shutil.copy(REPO / "oncord", src / "oncord")
    (src / "VERSION").write_text("9.9.9\n")
    (src / "install.sh").write_text("""#!/usr/bin/env bash
set -e
ROOT=$(cd "$(dirname "$0")" && pwd)
echo "stub install.sh $*" >> "$XDG_DATA_HOME/oncord/install-runs"
if [ "$1" = --prepare ]; then [ ! -d "$2/.venv" ] || cp -a "$2/.venv" "$ROOT/.venv"; exit 0; fi
mkdir -p "$XDG_BIN_HOME" "$XDG_DATA_HOME/applications"
ln -sf "$ROOT/oncord" "$XDG_BIN_HOME/oncord"
printf '[Desktop Entry]\\nType=Application\\nName=oncord\\nExec=%s/oncord\\n' "$ROOT" > "$XDG_DATA_HOME/applications/oncord.desktop"
""")
    with tarfile.open(release / "oncord-update-linux.tar.gz", "w:gz") as t:
        t.add(src, arcname="oncord")
    os.environ["ONCORD_INSTALLER_SOURCE"] = str(release)

    phx = home / ".config/discord/phoenix-2.0.9/bin"
    phx.mkdir(parents=True)
    (phx / "discord-phoenix").write_text("#!/bin/sh\n")
    (home / ".config/discord/phoenix-2.0.10/bin").mkdir(parents=True)
    (home / ".config/discord/phoenix-2.0.10/bin/discord-phoenix").write_text("#!/bin/sh\n")
    apps = home / ".local/share/applications"
    apps.mkdir(parents=True)
    mine = "[Desktop Entry]\nName=Discord\nExec=/usr/bin/discord --url -- %u\nType=Application\n"
    (apps / "discord.desktop").write_text(mine)

    lines = []
    # never close the real Discord on the machine running the tests
    oi.Backend.close_discord = lambda self: False
    b = oi.Backend(log=lines.append)
    s = b.state()
    assert s["phoenix"][0] == "2.0.10", s
    assert s["root"] is None and not s["injected"]

    b.run, real_run = lambda cmd, **kw: 1 / 0, b.run
    try:
        b.install()
        raise SystemExit("a failed setup counted as installed")
    except ZeroDivisionError:
        assert b.root() is None and [p.name for p in b.data.iterdir()] == ["update.lock"]
    b.run = real_run

    b.install()
    s = b.state()
    assert s["root"] == home / ".local/share/oncord/app" and s["version"] == "9.9.9" and s["injected"], s
    assert (b.data / "install-runs").read_text(encoding="utf-8").splitlines() == [
        f"stub install.sh --prepare {b.dest}",
        "stub install.sh --update --prepared",
    ]
    assert "X-oncord-launcher=true" in (apps / "discord.desktop").read_text(encoding="utf-8")
    assert "--discord" in (home / ".local/bin/discord").read_text(encoding="utf-8")
    assert any("done" in line for line in lines)

    (b.dest / ".venv").mkdir()
    (b.dest / "stale-file").write_text("x")
    (apps / "discord.desktop").unlink()
    b.repair()
    assert not (b.dest / "stale-file").exists() and (b.dest / ".venv").exists()
    assert "X-oncord-launcher=true" in (apps / "discord.desktop").read_text(encoding="utf-8")

    settings = home / ".config/oncord/settings.json"
    settings.parent.mkdir(parents=True)
    pending = b.data / "update/pending.json"  # Windows: a beta waiting to be installed
    pending.parent.mkdir()
    pending.write_text("{}")
    settings.write_text('{"plugins": {"é": true}, "test_versions": true}', encoding="utf-8")
    b.repair()
    assert json.loads(settings.read_bytes()) == {"plugins": {"é": True}, "test_versions": False}
    assert not pending.exists() and [p.name for p in settings.parent.iterdir()] == ["settings.json"]
    settings.write_text("{broken")
    b.repair()
    assert settings.read_text(encoding="utf-8") == "{broken"
    shutil.rmtree(settings.parent)

    def release_with(version, script):
        (src / "VERSION").write_text(version + "\n")
        (src / "install.sh").write_text(script)
        with tarfile.open(release / "oncord-update-linux.tar.gz", "w:gz") as t:
            t.add(src, arcname="oncord")

    works = (src / "install.sh").read_text(encoding="utf-8")
    (b.dest / ".venv/mark").write_text("x")
    release_with("10.0.0", "echo no compiler; exit 1\n")
    try:
        b.repair()
        raise SystemExit("a failed setup counted as installed")
    except RuntimeError as e:
        assert "bash" in str(e)
    assert b.version(b.dest) == "9.9.9" and (b.dest / ".venv/mark").exists()
    assert [p.name for p in b.data.iterdir() if p.name.startswith("app")] == ["app"]

    release_with("10.0.0", 'case "$*" in *--prepared*) exit 1 ;; esac\n' + works)
    try:
        b.repair()
        raise SystemExit("a failed setup counted as installed")
    except RuntimeError:
        assert b.version(b.dest) == "9.9.9" and (b.dest / ".venv/mark").exists()

    release_with("10.0.1", works)

    class Cut(BaseException):
        pass

    def cut_off():
        raise Cut

    rmtree = shutil.rmtree
    real = {"run": b.run, "swap": oi.updater.swap, "fetch": b.fetch}
    seen = set()
    for name, owner in (("fetch", b), ("run", b), ("swap", oi.updater)):
        for after in (False, True):

            def step(*args, name=name, after=after, **kw):
                shutil.rmtree = lambda *_a, **_kw: None  # nobody left to clean up
                return (real[name](*args, **kw), cut_off()) if after else cut_off()

            setattr(owner, name, step)
            try:
                b.repair()
                raise SystemExit(f"{name} wasn't cut off")
            except Cut:
                pass
            setattr(owner, name, real[name])
            shutil.rmtree = rmtree
            seen.add(b.version(b.dest))
            assert (b.dest / "oncord").exists() and b.root() == b.dest, (name, after)
            release_with("9.9.9", works)
            b.repair()
            assert b.version(b.dest) == "9.9.9" and [p.name for p in b.data.glob("app*")] == ["app"], (name, after)
            release_with("10.0.1", works)
    assert seen == {"9.9.9", "10.0.1"}, seen

    b.dest.rename(b.data / "app.old")
    (b.dest / "half").mkdir(parents=True)
    (b.data / "app.new").mkdir()
    b.repair()
    assert b.version(b.dest) == "10.0.1" and (b.dest / ".venv/mark").exists()
    assert [p.name for p in b.data.iterdir() if p.name.startswith("app")] == ["app"]
    release_with("9.9.9", works)
    b.repair()
    shutil.rmtree(b.dest / ".venv")  # (a real one has bin/python; the stub doesn't)

    (home / ".config/oncord").mkdir(parents=True)
    (home / ".config/oncord/settings.json").write_text("{}")
    gif = b.data / "petpet/me.gif"
    gif.parent.mkdir()
    gif.write_text("GIF89a")
    old = b.data / "launcher-backup/2-discord.desktop"  # uninject couldn't put this one back
    old.parent.mkdir(exist_ok=True)
    old.write_text("the user's")
    b.uninstall()
    assert sorted(p.name for p in b.data.iterdir()) == ["launcher-backup", "petpet"] and gif.exists() and old.exists()
    shutil.rmtree(old.parent)
    assert str(gif.parent) in oi.Api()._uninstalled()
    shutil.rmtree(gif.parent)
    assert "GIFs" not in oi.Api()._uninstalled()
    b._remove_data()
    assert (apps / "discord.desktop").read_text(encoding="utf-8") == mine
    assert not (home / ".local/bin/discord").exists() and not (home / ".local/bin/oncord").exists()
    assert not (apps / "oncord.desktop").exists() and not b.data.exists()
    assert (home / ".config/oncord/settings.json").exists()
    s = b.state()
    assert s["root"] is None and not s["injected"]

    # a developer's git checkout: Uninstall never deletes it
    checkout = home / "src/oncord"
    shutil.copytree(src, checkout)
    (checkout / ".git").mkdir()
    (home / ".local/bin").mkdir(parents=True, exist_ok=True)
    (home / ".local/bin/oncord").symlink_to(checkout / "oncord")
    b.install()
    assert b.state()["source"] and b.injected() and not b.dest.exists()
    b.uninstall()
    assert checkout.exists() and (home / ".local/bin/oncord").is_symlink() and not b.injected()
    assert (apps / "discord.desktop").read_text(encoding="utf-8") == mine

    out = subprocess.run(
        [sys.executable, str(REPO / "installer/oncord_installer.py"), "status"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert "'phoenix'" in out

    shutil.rmtree(home)
    print("installer tests passed")


if __name__ == "__main__":
    test_installer()
