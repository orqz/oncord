# SPDX-License-Identifier: GPL-3.0-or-later
"""The Themes and Backup & Restore pages' lines in native-state.txt, and what their buttons do."""

import os
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["XDG_CONFIG_HOME"] = os.environ["ONCORD_DATA_DIR"] = tmp.name
os.environ["ONCORD_NO_NATIVE_BRIDGE"] = "1"
sys.path.insert(0, str(ROOT / "core"))
import oncord  # noqa: F401
import oncord_native
import plugin_loader
import settings_page
import settings_store
import themes

assert str(oncord_native.DIR).startswith(tmp.name)
(themes.folder() / "night.theme.css").write_text(
    "/**\n * @name Night\n * @description Darker\n */\n:root { --background-primary: #000; }", encoding="utf-8"
)


def lines():
    oncord_native.write_state()
    return oncord_native.STATE.read_text(encoding="utf-8").splitlines()


def theme():
    return next(line for line in lines() if line.startswith("%~themes\t")).split("\t")


assert theme()[:6] == ["%~themes", "night.theme.css", "bool", "0", "Night", "Darker"], theme()
oncord_native.REQUESTS.write_text("%~themes\tnight.theme.css\t1\n", encoding="utf-8")
assert oncord_native.apply_requests() is True
assert settings_store.settings()["themes"] == ["night.theme.css"] and theme()[3] == "1"

# a number no computer can use is refused, and an error in one line doesn't lose the ones after it
sizes = next(p for p in plugin_loader.PLUGINS if p.NAME == "MessageLatency").SETTINGS
key = next(k for k, d in sizes.defs.items() if d["type"] == "number")
for bad in ("inf", "-1e400", "nan"):
    before = sizes.get(key)
    oncord_native.REQUESTS.write_text(f"%MessageLatency\t{key}\t{bad}\nMessageLatency\t1\n", encoding="utf-8")
    assert oncord_native.apply_requests() is True and sizes.get(key) == before
    assert settings_store.settings()["plugins"].pop("MessageLatency") is True, bad
real, oncord_native.hooks["set_plugin_setting"] = oncord_native.hooks["set_plugin_setting"], lambda *a: 1 / 0
oncord_native.REQUESTS.write_text("%A\tb\t1\nMessageLatency\t0\n", encoding="utf-8")
assert oncord_native.apply_requests() is True
assert settings_store.settings()["plugins"]["MessageLatency"] is False
oncord_native.hooks["set_plugin_setting"] = real

# the backup page: what's left out, and how the last one went
settings_page.backup.pick_file = lambda: pathlib.Path("x.json")
settings_page.backup.import_settings = lambda path: (False, "That isn't an oncord backup")
told = []
settings_page.notices.show_notice = lambda title, body: told.append(body)
settings_page.restore_backup()
assert told == ["That isn't an oncord backup"], told
assert "%~backup\tstatus\ttext\tThat isn't an oncord backup" in "\n".join(lines())


def broken():
    raise ValueError("settings.json is broken")


settings_page.backup.export_settings = broken
settings_page.save_backup()
assert told[-1] == "Couldn't save the backup", told
assert any(line.startswith("%~backup\tleft_out\ttext\tLeaves out") for line in lines()), lines()
# none of it looks like a plugin
assert not any(line.startswith("~") for line in lines())
print("page parts ok")
