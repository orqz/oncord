# SPDX-License-Identifier: GPL-3.0-or-later
"""A dialog in Discord's window, drawn by preload/native/dialog.h from native-dialog.txt. Only the plugins
whose native.c calls dl_add() can show one."""

import re
import time

import host
import oncord_native
import paths
from files import write_atomic

FILE = "native-dialog.txt"
CONTROL = re.compile(r"[\x00-\x1f\x7f]+")
MAX_FIELDS, MAX_BUTTONS, MAX_ROWS, ROW_CHARS = 24, 4, 25, 1000  # as in dialog.h


def _line(*parts):
    return "\t".join(CONTROL.sub(" ", str(p or "")) for p in parts) + "\n"


def show(plugin, title, text="", icon="", picture="", height=100, fields=(), buttons=(), rows=(), place="", once=False):
    """Open a dialog. False if no running Phoenix can: then answer in another way.
    icon, picture: addresses of a small picture beside the title and of a big one below it.
    height: the big one's, in % of its width.
    fields: (label, value), two to a line. buttons: (label, command) for the plugin's on_command.
    rows: (picture, name, second text, text, command, label of its button), a list that scrolls if it has to;
    nothing after the text for no button. Instead of picture and fields. place: the list stays where it's
    scrolled to when the next dialog has the same one.
    once: a question, so any button closes it. One without a command does nothing else."""
    if not oncord_native.plugin_active("dialog"):
        return False
    lines = [_line("dialog", time.time_ns(), plugin), _line("title", title, text)]
    lines += [_line("once", 1)] if once else []
    lines += [_line("icon", icon)] if icon else []
    lines += [_line("picture", picture, height)] if picture else []
    lines += [_line("field", *f) for f in list(fields)[:MAX_FIELDS]]
    lines += [_line("button", *b) for b in list(buttons)[:MAX_BUTTONS]]
    if rows:
        lines += [_line("place", f"{plugin} {place}")] + [_line("row", *r) for r in list(rows)[:MAX_ROWS]]
    try:
        write_atomic(paths.config_dir() / FILE, "".join(lines))
    except OSError as e:
        host.log_line(f"couldn't write {FILE}: {e}")
        return False
    return True
