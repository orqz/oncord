# SPDX-License-Identifier: GPL-3.0-or-later
"""The Windows uninstaller (windows/installer.nsi) removes the logs and the proxy's private key, asks before it
deletes settings, and leaves what the user made. Read, not run."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
script = (ROOT / "windows" / "installer.nsi").read_text(encoding="utf-8")
section = script[script.index('Section "Uninstall"') :]
stopped = section.index('oncord.exe" uninstall')
assert stopped < section.index("Abort") < section.index("uninject") < section.index("Delete"), "Cancel changes nothing"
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

# the installer app's silent answer is No
assert "/SD IDNO IDNO settings_kept" in section[question:kept]
folders = dict(re.findall(r"UserFolder (\$R\d) XDG_(\w+)_HOME", section))
assert folders == {"$R1": "CONFIG", "$R2": "DATA", "$R3": "CACHE"}
assert "$R1" in asked and "$R2\\*.json" in asked
assert not [p for p in always if p.startswith(("$R1", "$R2"))]
aside, back = section.index(r'Rename "$R1\plugins" "$R1-plugins"'), section.index(r'Rename "$R1-plugins" "$R1\plugins"')
assert (
    aside < section.index(r'${IfNot} ${FileExists} "$R1\plugins\*.*"') < section.index('RMDir /r "$R1"') < back < kept
)
# it can hold petpet's GIFs or a kept shortcut
for path in always + asked:
    assert path not in (LOCAL[:-1], HOME[:-1], "$R2") and "petpet" not in path and "launcher-backup" not in path, path

again = section[section.index("${Do}") : section.index("${LoopUntil}")]
assert {"$INSTDIR\\oncord.dll", "$INSTDIR\\oncord-arm64.dll", "$INSTDIR\\oncord*.old", "$INSTDIR\\proxy"} <= set(
    deletes(again)
), again

main = script[script.index('Section "oncord" SecMain') : script.index("SectionEnd")]
written = re.findall(r'^ +File (?:/r )?"([^"]+)"', main, re.M)
moved = re.findall(r'insertmacro \$\{STEP\} "([^"]+)"', script) + ["proxy"]
assert sorted(written) == sorted([*moved, "app.ico"]), (written, moved)
assert main.index("EachFile MoveAway") < main.index('MoveAway "proxy"') < main.index('File /r "proxy"')
assert main.index('File "VERSION"') < main.index("EachFile PutBack") < main.index("Abort") < main.index("DropOld")
# an update that can't replace a file: it tries for 20 s, puts all back, opens oncord, says so, and always ends
failed = main[main.index("EachFile PutBack") : main.index("    Abort")]
assert "$R9 < 20000" in failed and failed.index("Goto try_again") < failed.index("MessageBox MB_RETRYCANCEL")
asks = failed.index("${AndIfNot} ${Silent}")
assert asks < failed.index("MB_RETRYCANCEL") < failed.index("Call Relaunch") < failed.index("MessageBoxTimeoutW")
assert "MB_TOPMOST|MB_SETFOREGROUND" in failed and "i 60000)" in failed
assert failed.index("CreateWindowExW(i 8,") < failed.index("MessageBoxTimeoutW(p R7"), "or it is behind Discord"
move = script[script.index("!macro MoveAway") : script.index("!macro PutBack")]
assert '${OrIfNot} ${FileExists} "$INSTDIR\\${ITEM}"' in move, "a file that is gone isn't waited for"
assert "SetOverwrite try" in main and "WriteRegStr" not in main[: main.index("Abort")]
print("windows uninstall ok")
