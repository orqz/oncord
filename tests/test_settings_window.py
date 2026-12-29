# SPDX-License-Identifier: GPL-3.0-or-later
"""The Linux settings window changes one value and leaves the rest of settings.json alone."""

import json
import sys
import types
from pathlib import Path

from parity_common import P

import plugin_loader
import settings_store

ROOT = Path(__file__).resolve().parent.parent
gtk = types.ModuleType("gi.repository")
gtk.Gtk = types.SimpleNamespace(Window=object)
gtk.Gdk = gtk.GdkPixbuf = gtk.GLib = None
gi = types.ModuleType("gi")
gi.require_version = lambda *a: None
sys.modules.update({"gi": gi, "gi.repository": gtk})
sys.path.insert(0, str(ROOT / "settings"))
import oncord_settings

CONFIG = settings_store.CONFIG
window = oncord_settings.SettingsWindow.__new__(oncord_settings.SettingsWindow)
window.settings = {}  # what an older one kept from when it opened
window.update_logo = lambda: None


def saved():
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def test_keeps_changes_made_in_discord():
    CONFIG.write_text(json.dumps({"plugins": {"A": True}, "config": {"A": {"key": "new"}}}))
    window.on_plugin(True, "B")
    assert saved() == {"plugins": {"A": True, "B": True}, "config": {"A": {"key": "new"}}}
    window.on_animated(False)
    assert saved()["ui"] == {"animated_logo": False} and saved()["config"] == {"A": {"key": "new"}}


def test_keeps_a_broken_file():
    CONFIG.write_text(json.dumps({"plugins": {"Mine": True}}))
    settings_store.load_settings()  # as the window does when it opens
    CONFIG.write_text('{"plugins": {"Mine": true')
    window.on_plugin(True, "B")
    assert saved() == {"plugins": {"Mine": True, "B": True}}
    assert "Mine" in CONFIG.with_name("settings.broken.json").read_text(encoding="utf-8")


def test_same_defaults_as_the_loader():
    shown = {name: default for name, _desc, default, _risk in oncord_settings.find_plugins()}
    for name, plugin in P.items():
        assert shown[name] == plugin_loader.is_enabled(plugin, {}), name


def test_asks_about_a_risk():
    CONFIG.write_text(json.dumps({"plugins": {}}))
    asked = []
    window.ask = lambda name, risk: asked.append(name)
    assert window.on_plugin(True, "B", "Does a risky thing") is False
    assert saved() == {"plugins": {}}
    window.ask = lambda name, risk: asked.append(name) or True
    for on in (True, False, True):
        assert window.on_plugin(on, "B", "Does a risky thing")
    assert saved() == {"plugins": {"B": True}, "risks_agreed": ["B"]} and asked == ["B", "B"]


if __name__ == "__main__":
    test_keeps_changes_made_in_discord()
    test_keeps_a_broken_file()
    test_same_defaults_as_the_loader()
    test_asks_about_a_risk()
    print("settings window ok")
