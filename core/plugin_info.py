# SPDX-License-Identifier: GPL-3.0-or-later
"""A plugin's label, category and description, and the rules for them (docs/writing-plugins.md, "Names and
descriptions"). NAME is the key in settings.json and on the native side, so it never changes; people see
the label."""

import re
import sys

CATEGORIES = ("Chat", "Appearance", "Privacy", "Voice", "Servers & Members", "Profiles", "Utility", "Developer")

# always spelled like this in a label
_CAPITALS = {
    w.lower(): w for w in ("API", "CSS", "DM", "DMs", "DND", "GIF", "IRC", "NSFW", "RPC", "URL", "URLs", "USRBG")
}
_SMALL = {"to"}
_WORD = re.compile(r"[A-Z]{2,}s(?![a-z])|[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+")

DESCRIPTION_MAX = 80
SETTING_MAX = 90


def split_name(name):
    """ "AutoDndWhilePlaying" -> "Auto DND While Playing"."""
    words = [_CAPITALS.get(w.lower(), w) for w in _WORD.findall(name)]
    return " ".join(w.lower() if i and w.lower() in _SMALL else w[0].upper() + w[1:] for i, w in enumerate(words))


def label(plugin):
    """The plugin's LABEL, or its NAME split into words."""
    return getattr(plugin, "LABEL", None) or split_name(plugin.NAME)


def category(plugin):
    """One of CATEGORIES; Utility when the plugin doesn't say."""
    own = getattr(plugin, "CATEGORY", None)
    return own if own in CATEGORIES else "Utility"


# what a plugin can name in SYSTEMS
SYSTEM_NAMES = ("linux", "windows", "mac")
THIS_SYSTEM = {"win32": "windows", "darwin": "mac"}.get(sys.platform, "linux")


def works_here(plugin, system=None):
    """SYSTEMS = ("linux",) limits a plugin to those. Others aren't loaded or listed, but a saved "on"
    stays."""
    return (system or THIS_SYSTEM) in getattr(plugin, "SYSTEMS", SYSTEM_NAMES)


def page_description(plugin):
    """The description on the oncord page, with where to find what it adds (HOW) and what it needs first
    (SETUP)."""
    text = getattr(plugin, "DESCRIPTION", "")
    if getattr(plugin, "HOW", None):
        text += f". {plugin.HOW}"
    if getattr(plugin, "SETUP", None):
        text += f". To start, {plugin.SETUP}"
    return text


def problems(text, longest=DESCRIPTION_MAX, verb=True):
    """What's wrong with a description, as a list. verb: it has to start with a verb ("Shows ...")."""
    text = text or ""
    found = []
    if not text.strip():
        return ["is empty"]
    if len(text) > longest:
        found.append(f"has {len(text)} characters, at most {longest}")
    if text != " ".join(text.split()) or not text[0].isupper():
        found.append("doesn't start with a capital, or has stray spaces")
    if text[-1] in ".!:;,":
        found.append("ends with punctuation")
    if re.search(r"[()\[\]*`;]|\. ", text):
        found.append("isn't one plain sentence (no brackets, no formatting)")
    if verb and not re.match(r"[A-Z][a-z]+s,? ", text):
        found.append('doesn\'t start with what it does ("Shows ...", "Hides ...")')
    return found
