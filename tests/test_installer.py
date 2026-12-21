import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "installer"))
for k in ("DISPLAY", "WAYLAND_DISPLAY"):   # nothing started here may open a window
    os.environ.pop(k, None)

home = Path(tempfile.mkdtemp(prefix="oncord-it-"))
os.environ.update(HOME=str(home), XDG_DATA_HOME=str(home / ".local/share"),
                  XDG_BIN_HOME=str(home / ".local/bin"), XDG_DATA_DIRS=str(home / "usr/share"))
import oncord_installer as oi  # noqa: E402  (reads HOME when a Backend is made)

release = home / "release"
src = release / "oncord"
(src / "core").mkdir(parents=True)
shutil.copy(REPO / "core/launcher.py", src / "core/launcher.py")
shutil.copy(REPO / "oncord", src / "oncord")
(src / "VERSION").write_text("9.9.9\n")
(src / "install.sh").write_text("""#!/usr/bin/env bash
set -e
ROOT=$(cd "$(dirname "$0")" && pwd)
echo "stub install.sh $*" >> "$ROOT/../install-runs"
mkdir -p "$XDG_BIN_HOME" "$XDG_DATA_HOME/applications"
ln -sf "$ROOT/oncord" "$XDG_BIN_HOME/oncord"
printf '[Desktop Entry]\\nType=Application\\nName=oncord\\nExec=%s/oncord\\n' "$ROOT" > "$XDG_DATA_HOME/applications/oncord.desktop"
""")
with tarfile.open(release / "oncord-update-linux.tar.gz", "w:gz") as t:
    t.add(src, arcname="oncord")
os.environ["ONCORD_INSTALLER_SOURCE"] = str(release)

# Phoenix "installed", and the user's own discord.desktop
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
assert s["phoenix"][0] == "2.0.10", s          # by version, not by name
assert s["root"] is None and not s["injected"]

b.install()
s = b.state()
assert s["root"] == home / ".local/share/oncord/app" and s["version"] == "9.9.9" and s["injected"], s
assert (home / ".local/share/oncord/install-runs").read_text() == "stub install.sh --update\n"
assert "X-oncord-launcher=true" in (apps / "discord.desktop").read_text()
assert "--discord" in (home / ".local/bin/discord").read_text()
assert any("done" in line for line in lines)

# Repair: fresh files, user's settings folder and the venv kept, launchers redone
(b.dest / ".venv").mkdir()
(b.dest / "stale-file").write_text("x")
(apps / "discord.desktop").unlink()
b.repair()
assert not (b.dest / "stale-file").exists() and (b.dest / ".venv").exists()
assert "X-oncord-launcher=true" in (apps / "discord.desktop").read_text()
shutil.rmtree(b.dest / ".venv")    # (a real one has bin/python; the stub doesn't)

# Uninstall: everything back, oncord's files gone, settings kept
(home / ".config/oncord").mkdir(parents=True)
(home / ".config/oncord/settings.json").write_text("{}")
b.uninstall()
assert (apps / "discord.desktop").read_text() == mine
assert not (home / ".local/bin/discord").exists() and not (home / ".local/bin/oncord").exists()
assert not (apps / "oncord.desktop").exists() and not b.data.exists()
assert (home / ".config/oncord/settings.json").exists()
s = b.state()
assert s["root"] is None and not s["injected"]

# a developer's git checkout: Install only injects, Uninstall never deletes it
checkout = home / "src/oncord"
shutil.copytree(src, checkout)
(checkout / ".git").mkdir()
(home / ".local/bin").mkdir(parents=True, exist_ok=True)
(home / ".local/bin/oncord").symlink_to(checkout / "oncord")
b.install()
assert b.state()["source"] and b.injected() and not b.dest.exists()
b.uninstall()
assert checkout.exists() and (home / ".local/bin/oncord").is_symlink() and not b.injected()
assert (apps / "discord.desktop").read_text() == mine

# the command-line form works too (what CI smoke-tests on each OS)
out = subprocess.run([sys.executable, str(REPO / "installer/oncord_installer.py"), "status"],
                     capture_output=True, text=True, check=True).stdout
assert "'phoenix'" in out

shutil.rmtree(home)
print("installer tests passed")
