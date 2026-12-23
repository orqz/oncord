# SPDX-License-Identifier: GPL-3.0-or-later
"""Every plugin and its settings have a readable name, a group and a description by the rules of
core/plugin_info.py, and the native page gets them."""

import re
import tempfile
from pathlib import Path

from parity_common import ROOT, P

import oncord  # noqa: F401
import oncord_native
import plugin_commands
import plugin_files
import plugin_info
import plugin_loader


def test_names():
    split = plugin_info.split_name
    assert split("AutoDndWhilePlaying") == "Auto DND While Playing"
    assert split("ClearURLs") == "Clear URLs" and split("CopyUserURLs") == "Copy User URLs"
    assert split("BlurNSFW") == "Blur NSFW" and split("OnePingPerDM") == "One Ping Per DM"
    assert split("ILoveSpam") == "I Love Spam" and split("JumpToTop") == "Jump to Top"
    assert split("USRBG") == "USRBG" and split("petpet") == "Petpet" and split("BetterGifPicker") == "Better GIF Picker"
    seen = {}
    for name, plugin in P.items():
        label = plugin_info.label(plugin)
        assert label == label.strip() and 2 < len(label) <= 32, (name, label)
        assert seen.setdefault(label.lower(), name) == name, f"{name} and {seen[label.lower()]} are both called {label}"
        # LABEL is the name shown: the words of NAME, or a rename listed in RENAMED (so a constant called
        # LABEL for something else doesn't become the name)
        if hasattr(plugin, "LABEL"):
            same = re.sub(r"[^a-z0-9]", "", label.lower()) == re.sub(r"[^a-z0-9]", "", name.lower())
            assert same or RENAMED.get(name) == label, (
                f"{name}: LABEL {label!r} isn't its name; list it in RENAMED if it really is the name to show"
            )


# shown under another name than their NAME on purpose (plugin_info.label)
RENAMED = {
    "ContextMenuAPI": "Context Menus",
    "CopyEmojiMarkdown": "Copy Emoji Codes",
    "CopyUserURLs": "Copy Profile Links",
    "CustomRPC": "Custom Activity",
    "MessageButtonsAPI": "Message Buttons",
    "MessageMenuAPI": "Message Menus",
    "MusicRichPresence": "Music Activity",
    "NewGuildSettings": "New Server Settings",
    "NoMaskedUrlPaste": "No Masked Link Paste",
    "NoReplyMention": "No Reply Ping",
    "OverrideForumDefaults": "Forum Defaults",
    "SecretRingToneEnabler": "Secret Ringtone",
    "SpotifyShareCommands": "Spotify Sharing",
    "UserMessagesPronouns": "Pronouns in Chat",
    "VcNarrator": "Voice Narrator",
    "ViewRaw": "Copy Raw Data",
}


def test_every_plugin():
    wrong = []
    for name, plugin in P.items():
        if getattr(plugin, "CATEGORY", None) not in plugin_info.CATEGORIES:
            wrong.append(f"{name}: CATEGORY has to be one of {', '.join(plugin_info.CATEGORIES)}")
        wrong += [f"{name}: DESCRIPTION {p}" for p in plugin_info.problems(getattr(plugin, "DESCRIPTION", ""))]
    assert not wrong, "\n" + "\n".join(wrong)


def test_where_to_find_it():
    """A plugin that is only in a menu, a key or a text to type says so with HOW."""
    wrong = []
    menu = re.compile(r"^(?:ask|user|server|role|group|message)_menu\(", re.M)
    for name, plugin in P.items():
        how = getattr(plugin, "HOW", "")
        if how and (not re.fullmatch(r"[A-Z][^\n.()\[\]*;]{10,60}[a-z]", how) or how in plugin.DESCRIPTION):
            wrong.append(f"{name}: HOW {how!r} has to be one short sentence without a dot")
        if how:
            assert plugin_info.page_description(plugin).startswith(f"{plugin.DESCRIPTION}. {how}"), name
        source = Path(plugin.__file__).read_text(encoding="utf-8")
        if how == "" and not hasattr(plugin, "SETUP") and menu.search(source):
            wrong.append(f"{name}: has menu entries, so HOW says where, or is None if it also shows by itself")
    assert not wrong, "\n" + "\n".join(wrong)


def test_every_setting():
    wrong = []
    for name, plugin in P.items():
        s = plugin_commands.plugin_settings(plugin)
        for key, d, _value in s.items() if s else []:
            where, text = f"{name}.{key}", d.get("description", "")
            wrong += [
                f"{where}: description {p}"
                for p in plugin_info.problems(text, plugin_info.SETTING_MAX, verb=d["type"] == "bool")
            ]
            if not d.get("label", " ")[0].isupper() or d["label"].lower() == text.lower():
                wrong.append(f"{where}: needs a label, which isn't the description again")
    assert not wrong, "\n" + "\n".join(wrong)


def test_the_rules():
    assert not plugin_info.problems("Shows who is typing")
    for text in (
        "",
        "shows who is typing",
        "Shows who is typing.",
        "Show who is typing",
        "Shows it (sometimes)",
        "Shows it. Hides it",
        "Shows " + "x" * 90,
    ):
        assert plugin_info.problems(text), text


def test_native_page_gets_them():
    """As a "%" line, which older native sides pass over; the plugin's own line stays as it was."""
    folder = Path(tempfile.mkdtemp())
    kept = oncord_native.DIR, oncord_native.STATE
    oncord_native.DIR, oncord_native.STATE = folder, folder / "native-state.txt"
    try:
        oncord_native.write_state()
        lines = oncord_native.STATE.read_text(encoding="utf-8").splitlines()
    finally:
        oncord_native.DIR, oncord_native.STATE = kept
    description = P["AutoDndWhilePlaying"].DESCRIPTION
    assert f"AutoDndWhilePlaying\t0\t{description}" in lines
    assert "%AutoDndWhilePlaying\t*\tplugin\tAuto DND While Playing\tUtility\t0" in lines
    assert "%MessageLogger\t*\tplugin\tMessage Logger\tChat\t1\t1" in lines
    assert "%MemberCount\t*\tplugin\tMember Count\tServers & Members\t0\t1" in lines, [
        x for x in lines if "MemberCount" in x
    ]
    assert sum("\t*\tplugin\t" in line and line[1] != "@" for line in lines) == len(plugin_loader.PLUGINS)
    assert not any(key == "*" for p in P.values() if plugin_commands.plugin_settings(p) for key in p.SETTINGS.defs)


def test_no_text_names_the_old_chat():
    """There's no place to type a command, so no plugin may send you to one."""
    wrong = []
    for _name, path in plugin_files.find_plugins(ROOT / "plugins")[0]:
        texts = [path, *path.parent.glob("README.md"), *path.parent.glob("native.*")]
        wrong += [
            f"{t.parent.name}/{t.name}"
            for t in texts
            if re.search(r"oncord (?:DM|chat)|oncord_dm|NEEDS_CHAT", t.read_text(encoding="utf-8"))
        ]
    assert not wrong, "\n" + "\n".join(wrong)


if __name__ == "__main__":
    test_names()
    test_every_plugin()
    test_where_to_find_it()
    test_every_setting()
    test_the_rules()
    test_native_page_gets_them()
    test_no_text_names_the_old_chat()
    print("plugin texts ok")
