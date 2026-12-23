# SPDX-License-Identifier: GPL-3.0-or-later
"""Gives each person's name a colour of its own. The colour is
hsl(xxh64(id + seed) % 360, saturation%, lightness%).

A chat header only knows its message, so native-irc-colors.txt has a colour per message (docs/native-plugins.md,
"Chat rows"). The member list knows the person: native.c works the same colour out itself.
"""

import colorsys

import chat_rows
from oncord_api import define_settings

NAME = "IrcColors"
DESCRIPTION = "Gives everyone a name colour of their own, in chat and the member list"
CATEGORY = "Appearance"
NATIVE = True
RESTART_NEEDED = False

EVENTS = chat_rows.EVENTS
FILE = chat_rows.ChatFile("irc-colors")


def _changed(_value):
    redo()


SETTINGS = define_settings(
    NAME,
    {
        "lightness": {
            "type": "number",
            "label": "Lightness",
            "description": "How bright the colours are, from 0 to 100",
            "default": 70,
            "min": 0,
            "max": 100,
            "on_change": _changed,
        },
        "saturation": {
            "type": "number",
            "label": "Saturation",
            "description": "How strong the colours are, from 0 to 100",
            "default": 100,
            "min": 0,
            "max": 100,
            "on_change": _changed,
        },
        "seed": {
            "type": "string",
            "label": "Seed",
            "description": "Any text here gives everyone a different colour",
            "default": "",
            "on_change": _changed,
        },
        "memberListColors": {
            "type": "bool",
            "label": "Member list",
            "description": "Colours names in the member list too",
            "default": True,
        },
        "applyColorOnlyToUsersWithoutColor": {
            "type": "bool",
            "label": "Keep role colours",
            "description": "Leaves names alone that already have a colour from a role",
            "default": False,
            "on_change": _changed,
        },
        "applyColorOnlyInDms": {
            "type": "bool",
            "label": "Only in DMs",
            "description": "Colours names in DMs and group chats but not in servers",
            "default": False,
            "on_change": _changed,
        },
    },
)

# xxHash64 with seed 0, as in the @intrnl/xxhash64 that Vencord uses
M64 = (1 << 64) - 1
P1, P2, P3, P4, P5 = (
    0x9E3779B185EBCA87,
    0xC2B2AE3D27D4EB4F,
    0x165667B19E3779F9,
    0x85EBCA77C2B2AE63,
    0x27D4EB2F165667C5,
)


def _rotl(x, r):
    return ((x << r) | (x >> (64 - r))) & M64


def _round(acc, lane):
    return (_rotl((acc + lane * P2) & M64, 31) * P1) & M64


def _merge(acc, v):
    return ((acc ^ _round(0, v)) * P1 + P4) & M64


def xxh64(data, seed=0):
    n, i = len(data), 0
    if n >= 32:
        v = [(seed + P1 + P2) & M64, (seed + P2) & M64, seed & M64, (seed - P1) & M64]
        while i + 32 <= n:
            for k in range(4):
                v[k] = _round(v[k], int.from_bytes(data[i + 8 * k : i + 8 * k + 8], "little"))
            i += 32
        h = (_rotl(v[0], 1) + _rotl(v[1], 7) + _rotl(v[2], 12) + _rotl(v[3], 18)) & M64
        for k in range(4):
            h = _merge(h, v[k])
    else:
        h = (seed + P5) & M64
    h = (h + n) & M64
    while i + 8 <= n:
        h = ((_rotl(h ^ _round(0, int.from_bytes(data[i : i + 8], "little")), 27) * P1) + P4) & M64
        i += 8
    if i + 4 <= n:
        h = ((_rotl(h ^ (int.from_bytes(data[i : i + 4], "little") * P1 & M64), 23) * P2) + P3) & M64
        i += 4
    while i < n:
        h = (_rotl(h ^ (data[i] * P5 & M64), 11) * P1) & M64
        i += 1
    h = ((h ^ (h >> 33)) * P2) & M64
    h = ((h ^ (h >> 29)) * P3) & M64
    return h ^ (h >> 32)


def color(user_id):
    """The user's colour as "RRGGBB"."""
    s = SETTINGS.store
    hue = xxh64(f"{user_id}{s.seed}".encode()) % 360

    def clamp(v):
        return max(0.0, min(100.0, float(v))) / 100.0

    r, g, b = colorsys.hls_to_rgb(hue / 360.0, clamp(s.lightness), clamp(s.saturation))
    return f"{round(r * 255):02x}{round(g * 255):02x}{round(b * 255):02x}"


def color_of(m):
    """The colour for a message's author, or None to leave it."""
    if not m.author:
        return None
    if SETTINGS.store.applyColorOnlyInDms and m.guild:
        return None
    return color(m.author)


def options():
    FILE.option("only_uncoloured", 1 if SETTINGS.store.applyColorOnlyToUsersWithoutColor else 0)


def redo():
    """The settings changed: every known message again (rows drawn from now on)."""
    with chat_rows.lock:
        FILE.clear()
        options()
        for m in list(chat_rows.MODEL.messages.values()):
            FILE.set(m.id, color_of(m))
        FILE.write()


def _store(msgs):
    changed = False
    for m in msgs:
        changed |= FILE.set(m.id, color_of(m))
    if changed:
        options()
        FILE.write()


def on_response(req, data):
    _store(chat_rows.MODEL.on_response(req, data))
    return False


def on_dispatch(event, data):
    m = chat_rows.MODEL.on_dispatch(event, data)
    if m:
        _store([m])
    elif event == "READY":
        redo()
    return False
