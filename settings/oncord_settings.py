#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later

import ast
import json
import os
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
sys.path.insert(0, str(ROOT / "core"))
import plugin_files  # noqa: E402

CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "oncord" / "settings.json"
LOGO_SIZE = 44

CSS = b"""
window { background: #1e1f22; }
.title { color: #f2f3f5; font-size: 20px; font-weight: 800; }
.subtitle { color: #949ba4; font-size: 12px; }
.section { color: #b5bac1; font-size: 11px; font-weight: 700; letter-spacing: 1px; }
.name { color: #f2f3f5; font-size: 14px; font-weight: 600; }
.desc { color: #949ba4; font-size: 12px; }
.row { padding: 10px 0; border-bottom: 1px solid #2b2d31; }
.footer { color: #6d6f78; font-size: 11px; }
switch:checked { background: #5865f2; border-color: #5865f2; }
"""


def load_settings():
    try:
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except Exception as e:
        print(f"oncord: settings.json is broken ({e}); starting from defaults", file=sys.stderr)
        return {}


def save_settings(data):
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    tmp.replace(CONFIG)


def find_plugins():
    out = []
    for name, path in plugin_files.find_plugins(ROOT / "plugins")[0]:
        info = {"NAME": name, "DESCRIPTION": "", "ENABLED_BY_DEFAULT": True}
        try:
            for node in ast.parse(path.read_text(encoding="utf-8")).body:
                if isinstance(node, ast.Assign) and len(node.targets) == 1:
                    t = node.targets[0]
                    if isinstance(t, ast.Name) and t.id in info and isinstance(node.value, ast.Constant):
                        info[t.id] = node.value.value
        except SyntaxError:
            info["DESCRIPTION"] = "(this plugin file has a syntax error)"
        out.append((info["NAME"], info["DESCRIPTION"], info["ENABLED_BY_DEFAULT"]))
    return out


class SettingsWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="oncord")
        self.settings = load_settings()
        self.set_default_size(460, 520)
        self.set_icon_from_file(str(ASSETS / "plug-256.png"))

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0, margin=22)
        self.add(root)

        # header: logo top-left, then the name
        header = Gtk.Box(spacing=14)
        self.logo = Gtk.Image()
        header.pack_start(self.logo, False, False, 0)
        titles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        titles.pack_start(self._label("oncord", "title"), False, False, 0)
        titles.pack_start(self._label("plugins for Discord Phoenix", "subtitle"), False, False, 0)
        header.pack_start(titles, False, False, 0)
        root.pack_start(header, False, False, 0)
        self.update_logo()

        scroller = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        scroller.add(body)
        root.pack_start(scroller, True, True, 18)

        body.pack_start(self._label("PLUGINS", "section"), False, False, 4)
        plugin_state = self.settings.get("plugins", {})
        for name, desc, default in find_plugins():
            on = bool(plugin_state.get(name, default))
            body.pack_start(self._row(name, desc, on, self.on_plugin, name), False, False, 0)

        body.pack_start(self._label("APPEARANCE", "section"), False, False, 18)
        animated = bool(self.settings.get("ui", {}).get("animated_logo", True))
        body.pack_start(
            self._row("Animated logo", "Play the oncord logo animation in this window", animated, self.on_animated),
            False,
            False,
            0,
        )

        root.pack_end(self._label("Changes apply right away, even while Discord is open.", "footer"), False, False, 0)

    # -- helpers
    def _label(self, text, css_class):
        label = Gtk.Label(label=text, xalign=0)
        label.set_line_wrap(True)
        label.get_style_context().add_class(css_class)
        return label

    def _row(self, name, desc, on, callback, *args):
        row = Gtk.Box(spacing=12)
        row.get_style_context().add_class("row")
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        text.pack_start(self._label(name, "name"), False, False, 0)
        if desc:
            text.pack_start(self._label(desc, "desc"), False, False, 0)
        row.pack_start(text, True, True, 0)
        switch = Gtk.Switch(active=on, valign=Gtk.Align.CENTER)
        switch.connect("notify::active", lambda s, _p: callback(s.get_active(), *args))
        row.pack_end(switch, False, False, 0)
        return row

    def update_logo(self):
        if self.settings.get("ui", {}).get("animated_logo", True):
            anim = GdkPixbuf.PixbufAnimation.new_from_file(str(ASSETS / "plug-loop-44.gif"))
            self.logo.set_from_animation(anim)
        else:
            pix = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(ASSETS / "plug-256.png"), LOGO_SIZE, LOGO_SIZE, True)
            self.logo.set_from_pixbuf(pix)

    # -- switches
    def on_plugin(self, on, name):
        self.settings.setdefault("plugins", {})[name] = on
        save_settings(self.settings)

    def on_animated(self, on):
        self.settings.setdefault("ui", {})["animated_logo"] = on
        save_settings(self.settings)
        self.update_logo()


def main():
    GLib.set_prgname("oncord")  # Wayland app id / window class, for Hyprland rules
    provider = Gtk.CssProvider()
    provider.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )
    Gtk.Settings.get_default().set_property("gtk-application-prefer-dark-theme", True)
    win = SettingsWindow()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
