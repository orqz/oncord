# SPDX-License-Identifier: GPL-3.0-or-later
"""The messages the proxy has seen (MODEL), and the native-<name>.txt files of the chat-row plugins.

Phoenix draws a chat row once and keeps it until the message changes, so write the text while handling the
event or answer that brings the message. File format: docs/native-plugins.md, "Chat rows".
"""

import collections
import re
import threading
import time

import host
import paths
from discord_data import created_ms  # noqa: F401
from files import LineFile

DIR = paths.config_dir()
KEEP = 5000  # messages remembered, and lines per file
MESSAGES = ("MESSAGE_CREATE", "MESSAGE_UPDATE")
CHANNELS = ("CHANNEL_CREATE", "CHANNEL_UPDATE", "THREAD_CREATE", "THREAD_UPDATE")
EVENTS = ("READY", "GUILD_CREATE") + CHANNELS + MESSAGES  # what Model.on_dispatch reads
HISTORY = re.compile(r"^/channels/(\d+)/messages$")

lock = threading.RLock()


class Message:
    __slots__ = ("id", "channel", "guild", "author", "ref")

    def __init__(self, mid, channel, guild, author, ref):
        self.id, self.channel, self.guild, self.author, self.ref = mid, channel, guild, author, ref


class Model:
    """The messages seen, the server of each channel, and the channels whose history Phoenix has loaded."""

    def __init__(self):
        self.messages = collections.OrderedDict()
        self.guild_of = {}
        self.opened = set()

    def note_guild(self, g):
        if isinstance(g, dict) and g.get("id"):
            for c in (g.get("channels") or []) + (g.get("threads") or []):
                if isinstance(c, dict) and c.get("id"):
                    self.guild_of[str(c["id"])] = str(g["id"])

    def note(self, msg):
        """Remember a message and the one it replies to. Returns the Message, or None if msg isn't one."""
        if not isinstance(msg, dict) or not msg.get("id"):
            return None
        mid = str(msg["id"])
        with lock:
            old = self.messages.pop(mid, None)
            channel = str(msg.get("channel_id") or (old.channel if old else "") or "")
            guild = str(msg.get("guild_id") or self.guild_of.get(channel) or (old.guild if old else "") or "")
            if guild and channel:
                self.guild_of.setdefault(channel, guild)
            author = msg.get("author") if isinstance(msg.get("author"), dict) else None
            author = str(author["id"]) if author and author.get("id") else (old.author if old else "")
            ref = old.ref if old else None
            if "referenced_message" in msg:  # null: deleted (or never loaded)
                r = msg.get("referenced_message")
                ref = self.note(r) if isinstance(r, dict) else None
                ref = ref.id if ref else None
            m = Message(mid, channel, guild, author, ref)
            self.messages[mid] = m
            while len(self.messages) > KEEP:
                self.messages.popitem(last=False)
            return m

    def get(self, mid):
        with lock:
            return self.messages.get(str(mid))

    def on_response(self, req, data):
        """The messages of a history page, newest first; [] for any other answer."""
        m = HISTORY.match(req.oncord_path)
        if not (m and req.method == "GET" and isinstance(data, list)):
            return []
        with lock:
            self.opened.add(m.group(1))
            return [x for x in (self.note(msg) for msg in data) if x]

    def on_dispatch(self, event, data):
        """The Message of a MESSAGE_CREATE / MESSAGE_UPDATE that may be on screen, else None."""
        if not isinstance(data, dict):
            return None
        if event == "READY":
            for g in data.get("guilds") or []:
                self.note_guild(g)
        elif event == "GUILD_CREATE":
            self.note_guild(data)
        elif event in CHANNELS and data.get("guild_id"):
            self.guild_of[str(data.get("id"))] = str(data["guild_id"])
        elif event in MESSAGES:
            channel = str(data.get("channel_id") or "")
            if channel in self.opened or not data.get("guild_id") or str(data.get("id")) in self.messages:
                return self.note(data)
        return None


class ChatFile:
    """One native-<name>.txt: message id -> text, the newest KEEP of them."""

    def __init__(self, name):
        self.path = DIR / f"native-{name}.txt"
        self.lines = collections.OrderedDict()
        self.options = {}
        self._file = LineFile()
        self._new = set()  # the lines set since the last write
        self._whole = True  # a line or option changed that can't just be added at the end

    def set(self, mid, text):
        """Set a message's text (None removes it). True if it changed."""
        mid = str(mid)
        with lock:
            old = self.lines.pop(mid, None)
            if text is not None:
                self.lines[mid] = str(text).replace("\t", " ").replace("\n", " ")
                while len(self.lines) > KEEP:
                    self.lines.popitem(last=False)
            changed = old != self.lines.get(mid)
            if changed:
                self._new.add(mid)
                self._whole |= text is None
            return changed

    def option(self, key, value):
        with lock:
            changed = self.options.get(key) != str(value)
            self.options[key] = str(value)
            self._whole |= changed
            return changed

    def clear(self):
        with lock:
            self.lines.clear()
            self._whole = True

    def write(self):
        with lock:
            new = [f"{k}\t{self.lines[k]}\n" for k in self._new if k in self.lines]
            if self._whole or not new or not self._file.add(self.path, new):
                every = [f"@{k}\t{v}\n" for k, v in self.options.items()]
                every += [f"{k}\t{v}\n" for k, v in self.lines.items()]
                try:
                    self._file.write(self.path, every)
                except OSError:
                    self._whole = True
                    return
            self._whole = False
            self._new.clear()

    def write_when_ready(self, write):
        """Call write() now, and again once the settings are wired up: plugins are imported before that."""
        stub = host.api_hooks["settings"]
        write()

        def wait():
            for _ in range(400):  # up to 20 s
                if host.api_hooks["settings"] is not stub:
                    write()
                    return
                time.sleep(0.05)

        threading.Thread(target=wait, daemon=True, name="oncord-" + self.path.stem).start()


MODEL = Model()
