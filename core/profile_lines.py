# SPDX-License-Identifier: GPL-3.0-or-later
"""What the profile plugins add to a person's profile: the native-profile-<name>.txt files that
preload/native/profile.h draws. Write a section when Discord answers with the profile, from that answer and
what the proxy has seen: Phoenix asks for it by itself, so a section costs no request.
"""

import collections
import re
import threading
from urllib.parse import parse_qs, urlsplit

import host
import paths
from files import write_atomic

KEEP = 60  # people per file, the last ones whose profile was opened
PROFILE = re.compile(r"^/users/(\d+)/profile$")
CONTROL = re.compile(r"[\x00-\x1f\x7f]+")

BUTTONS = "b"  # small buttons, each with a picture before it
LABELS = "p"  # small labels, each with a coloured dot
ROWS = "r"  # rows: a picture, a name, a second line


def opened(req, data):
    """(person's id, server id or None) if this is the answer to an opened profile, else None."""
    m = PROFILE.match(req.oncord_path)
    if not m or req.method != "GET" or not isinstance(data, dict):
        return None
    server = parse_qs(urlsplit(getattr(req, "path", "")).query).get("guild_id", [""])[0]
    return m.group(1), server if server.isdigit() else None


def item(text, picture="", command="", second="", colour=None):
    """One thing in a section. command: given to the plugin's on_command when it's clicked."""
    colour = f"{colour:06x}" if colour else ""
    return "\x1f".join(CONTROL.sub(" ", str(x or "")) for x in (text, picture, command, second, colour))


class Sections:
    """One plugin's native-profile-<name>.txt."""

    def __init__(self, name):
        self.path = paths.config_dir() / f"native-profile-{name}.txt"
        self.lines = collections.OrderedDict()  # (person, server or "0") -> the rest of the line
        self.lock = threading.RLock()

    def people(self):
        with self.lock:
            return list(self.lines)

    def set(self, uid, gid, look, heading, items, first=0):
        """Set the section for a person, in one server or (None) everywhere. No items: remove it.
        first: how many show before a click on "+3 more", 0 for all."""
        key = (str(uid), str(gid or 0))
        line = "\t".join([look, str(first), CONTROL.sub(" ", heading), *items]) if items else None
        with self.lock:
            old = self.lines.pop(key, None)
            if line:
                self.lines[key] = line
                while len(self.lines) > KEEP:
                    self.lines.popitem(last=False)
            if old != line:
                self._write()

    def clear(self):
        with self.lock:
            self.lines.clear()
            self._write()

    def _write(self):
        try:
            write_atomic(self.path, "".join(f"{u}\t{g}\t{rest}\n" for (u, g), rest in self.lines.items()))
        except OSError as e:
            host.log_line(f"couldn't write {self.path.name}: {e}")
