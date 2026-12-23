# SPDX-License-Identifier: GPL-3.0-or-later
"""The Windows uninstaller (windows/installer.nsi) removes the logs and the proxy's private key, asks
before it deletes settings, and leaves what the user made. Read, not run: tests/windows/setup.ps1 runs it."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
script = (ROOT / "windows" / "installer.nsi").read_text(encoding="utf-8")
section = script[script.index('Section "Uninstall"') :]
stopped = section.index('oncord.exe" stop')
question = section.index("MessageBox")
kept = section.index("settings_kept:")


def deletes(text):
    return re.findall(r'^ *(?:RMDir /r|Delete) "([^"]+)"', text, re.M)


always = deletes(section[:question]) + deletes(section[kept:])
asked = deletes(section[question:kept])
LOCAL, HOME = "$LOCALAPPDATA\\oncord\\", "$PROFILE\\.local\\share\\oncord\\"
for path in (
    LOCAL + "mitmproxy",
    LOCAL + "*.log",
    LOCAL + "*.log.1",
    LOCAL + "update",
    HOME + "*.log",
    HOME + "*.log.1",
):
    assert path in always, path
    assert section.index(path) > stopped, f"{path}: the proxy still has it open"

# settings: only after the question, whose silent answer (the installer app's) is No
assert "/SD IDNO IDNO settings_kept" in section[question:kept]
folders = dict(re.findall(r"UserFolder (\$R\d) XDG_(\w+)_HOME", section))
assert folders == {"$R1": "CONFIG", "$R2": "DATA", "$R3": "CACHE"}
assert "$R1" in asked and "$R2\\*.json" in asked
assert not [p for p in always if p.startswith(("$R1", "$R2"))]
# never a whole folder that can hold petpet's GIFs or a kept shortcut
for path in always + asked:
    assert path not in (LOCAL[:-1], HOME[:-1], "$R2") and "petpet" not in path and "launcher-backup" not in path, path
print("windows uninstall ok")
