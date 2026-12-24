# SPDX-License-Identifier: GPL-3.0-or-later
"""Texts that plugins show under a message (MessageButtonsAPI draws them, preload/native/message_bar.h).

Only Phoenix on this PC shows them, and only until oncord restarts. File: native-message-notes.txt, docs/native-ipc.md."""

import threading

import chat_rows
import oncord_native
from host import api_hooks
from plugin_tools import Recent

DRAWS = "MessageButtonsAPI"
LONGEST_NAME = 200
LONGEST = 4000  # characters; a message has at most as many
LINE, FOOT, NEXT = "\v", "\f", "\x1e"  # as in message_bar.h

_file = chat_rows.ChatFile("message-notes")
_names = chat_rows.ChatFile("button-names")
_notes = Recent(chat_rows.KEEP)  # message id -> {plugin: its note as the file has it}
_lock = threading.Lock()


def can_show():
    """Is a Phoenix running that draws them?"""
    known = oncord_native.fit()
    return bool(known) and DRAWS not in known.off and api_hooks["plugin_enabled"](DRAWS)


def message_note(plugin, message_ids, text, foot=""):
    """Show text under a message, in Discord's grey italics, and foot small below it. None takes the note away. A plugin
    has one note per message: a new one replaces it. message_ids: one id or a list. False if this Phoenix can't show it, so say it another way."""
    if text is not None and not can_show():
        return False
    changed = False
    with _lock:
        for mid in map(str, message_ids if isinstance(message_ids, (list, tuple, set)) else [message_ids]):
            notes = dict(_notes.get(mid, {}))
            if text is None:
                if notes.pop(plugin, None) is None:
                    continue
            else:
                notes[plugin] = _one(text, foot)
            if notes:
                _notes[mid] = notes
            else:
                _notes.pop(mid, None)
            changed |= _file.set(mid, NEXT.join(notes[p] for p in sorted(notes)) or None)
    if changed:
        _file.write()
    return True


def remove_plugin(plugin):
    """Take all notes of a plugin away."""
    with _lock:
        ids = [mid for mid, notes in _notes.items() if plugin in notes]
    message_note(plugin, ids, None)


def button_name(message_id, text):
    """The tooltip of a message's button that was added with own_label; None or "" for no button."""
    if _names.set(message_id, str(text)[:LONGEST_NAME] if text else None):
        _names.write()


def _one(text, foot):
    text = "".join(c for c in str(text).strip()[:LONGEST] if c not in (LINE, FOOT, NEXT))
    body = LINE.join(line.rstrip() for line in text.splitlines())
    return body + FOOT + " ".join(str(foot).split()) if foot else body


def start():
    """At oncord's start: the notes of the last time are gone."""
    _file.write()
    _names.write()
