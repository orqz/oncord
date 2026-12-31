# SPDX-License-Identifier: GPL-3.0-or-later
"""A plugin's label, category and description, and the rules for them (docs/writing-plugins.md). NAME is the key in
settings.json and on the native side, so it never changes; people see the label."""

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
RISK_MAX = 90


def split_name(name):
    """ "AutoDndWhilePlaying" -> "Auto DND While Playing"."""
    words = [_CAPITALS.get(w.lower(), w) for w in _WORD.findall(name)]
    return " ".join(w.lower() if i and w.lower() in _SMALL else w[0].upper() + w[1:] for i, w in enumerate(words))


def label(plugin):
    return getattr(plugin, "LABEL", None) or split_name(plugin.NAME)


def category(plugin):
    own = getattr(plugin, "CATEGORY", None)
    return own if own in CATEGORIES else "Utility"


SYSTEM_NAMES = ("linux", "windows", "mac")
THIS_SYSTEM = {"win32": "windows", "darwin": "mac"}.get(sys.platform, "linux")


def works_here(plugin, system=None):
    """Others aren't loaded or listed, but a saved "on" stays."""
    return (system or THIS_SYSTEM) in getattr(plugin, "SYSTEMS", SYSTEM_NAMES)


def page_description(plugin):
    """With where to find what it adds (HOW), what it needs first (SETUP) and who made it (AUTHOR)."""
    text = getattr(plugin, "DESCRIPTION", "")
    if getattr(plugin, "HOW", None):
        text += f". {plugin.HOW}"
    if getattr(plugin, "AUTHOR", None):
        text += f". Made by {plugin.AUTHOR}"
    if getattr(plugin, "SETUP", None):
        text += f". To start, {plugin.SETUP}"
    return text


def risk(plugin):
    """What people should know before they switch it on, or ""."""
    text = getattr(plugin, "RISK", None)
    return " ".join(text.split())[:200] if isinstance(text, str) else ""


def marked(risk, text):
    """For places that only have text; oncord's page has a red box."""
    return f"\u26a0 RISKY: {risk}. {text}" if risk else text


AGREED = "risks_agreed"  # in settings.json: the risky plugins somebody said yes to


def agreed(data):
    known = data.get(AGREED)
    return [name for name in known if isinstance(name, str)] if isinstance(known, list) else []


def agree(data, name):
    data[AGREED] = sorted({*agreed(data), name})


def problems(text, longest=DESCRIPTION_MAX, verb=True):
    """As a list. verb: it has to start with one ("Shows ...")."""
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
