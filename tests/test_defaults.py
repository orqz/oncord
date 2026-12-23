# SPDX-License-Identifier: GPL-3.0-or-later
"""Switching a plugin on is enough: its default settings do what its description says, or SETUP says what
it needs first (docs/writing-plugins.md). And every setting on the page is used."""

import re
from pathlib import Path
from types import SimpleNamespace

from parity_common import P

import plugin_commands
import plugin_info

# choices that leave Discord as it is
NOTHING = ("", "off", "none", "client", "default", None, False)

# every setting is off or empty, but the switch alone does the job
WORKS_ANYWAY = {
    "AccountPanelServerProfile": "a right click works; the setting swaps the two clicks",
    "AlwaysAnimate": "plays emojis, GIFs and stickers; the settings add avatars, server icons and banners",
    "BlurNSFW": "blurs everywhere; the setting is a list of exceptions",
    "EditUsers": "its menu entry opens a window; the setting is a second way",
    "ImageFilename": "its menu entry shows the names; the setting adds the links",
    "PermissionsViewer": "its menu entry copies the permissions; the setting only orders them",
    "ReadAllNotifications": "its menu entry reads the servers; the setting adds the DMs",
    "SecretRingToneEnabler": "rings with it; the setting picks a variant",
}

# settings whose name is built at run time: the code that does it, and which ones
BUILT_NAMES = {
    "VcNarrator": ("Message", r"(join|leave|move|(un)?mute|(un)?deafen)Message"),
}


def shown(plugin):
    """{key: definition} of the settings on the page."""
    s = plugin_commands.plugin_settings(plugin)
    # a text or a button is nothing to switch on
    return {} if s is None else {key: d for key, d, _value in s.items() if d["type"] not in ("info", "button")}


def all_off(defs):
    """Is every setting off, empty or "as Discord does it"? A number counts as something."""
    return bool(defs) and all(d["type"] != "number" and d.get("default") in NOTHING for d in defs.values())


def says_so(plugin):
    return bool(getattr(plugin, "SETUP", None))


def test_the_check_itself():
    off = {"type": "bool", "default": False}
    assert all_off({"closeOthers": off})
    assert all_off({"a": off, "b": {"type": "select", "default": "client"}, "c": {"type": "string", "default": ""}})
    assert not all_off({"a": off, "b": {"type": "bool", "default": True}})
    assert not all_off({}) and not all_off({"a": {"type": "number", "default": 0}})


def test_what_starts_on():
    on = {name for name, p in P.items() if getattr(p, "ENABLED_BY_DEFAULT", False)}
    assert on == {"NoTrack", "OncordBadges", "InAppNotices", "ContextMenuAPI", "MessageMenuAPI", "MessageButtonsAPI"}, (
        on
    )


def test_on_does_something():
    silent = {name for name, p in P.items() if all_off(shown(p)) and not says_so(p)}
    assert silent == set(WORKS_ANYWAY), (
        f"on, but with every setting off: {sorted(silent - set(WORKS_ANYWAY))}. Give one a default that works, or say "
        f"what it needs with SETUP. No longer so: {sorted(set(WORKS_ANYWAY) - silent)}"
    )


def test_setup_texts():
    for name, p in P.items():
        text = getattr(p, "SETUP", None)
        if text is None:
            continue
        assert re.fullmatch(r"[a-z][^\n()\[\]*`;:]{5,68}[a-zA-Z]", text), f"{name}: SETUP {text!r}"
        assert plugin_info.page_description(p).endswith(f". To start, {text}"), name
        assert "its settings" not in text or shown(p), f"{name} has no settings to go to"
    two = SimpleNamespace(NAME="Two", DESCRIPTION="Shows two", SETUP="pick one")
    assert plugin_info.page_description(two) == "Shows two. To start, pick one"


def test_every_setting_is_used():
    unused = []
    for name, p in P.items():
        folder = Path(p.__file__).parent
        code = "\n".join(
            f.read_text(encoding="utf-8") for f in (folder / "plugin.py", folder / "native.c") if f.exists()
        )
        code = re.sub(r'^""".*?"""', "", code.split("\n", 1)[1], flags=re.S)  # the docstring only talks about them
        ending, built = BUILT_NAMES.get(name, ("", None))
        assert built is None or re.search(rf"""\+ ["']{ending}["']""", code), (
            f"{name}: {ending} settings aren't read any more"
        )
        for key in shown(p):
            if built and re.fullmatch(built, key):
                continue
            uses = [
                line
                for line in code.splitlines()
                if re.search(rf"\b{re.escape(key)}\b", line) and not re.search(rf'"{re.escape(key)}": *[{{_]', line)
            ]
            if not uses:
                unused.append(f"{name}.{key}")
    assert not unused, unused


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
    print("defaults ok")
