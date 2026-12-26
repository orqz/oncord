# SPDX-License-Identifier: GPL-3.0-or-later
"""Which channel is open in Phoenix. It doesn't say, but what it asks Discord does: a channel's history, typing,
marking as read, and op 37. A thread opened beside its channel leaves both open."""

import json
import re

from discord_data import MESSAGE_LISTS, OpenedChannel, id_number, is_message, top_messages  # noqa: F401
from host import api_hooks
from plugin_tools import Lookups, Recent

ACK = re.compile(r"^/channels/(\d+)/messages/\d+/ack$")
KEEP = 500  # messages waiting, per plugin

SEEN = 10000  # messages

_opened = OpenedChannel(typing=True)
_channel_of = Recent(SEEN)  # message id -> its channel's id
_state = {"beside": None}  # the channel next to an open thread
_loaded = set()
_copies = []
_lookups = []


def reset():
    _opened.id = _state["beside"] = None
    _loaded.clear()


def _guilds():
    import oncord_guilds  # circular

    return oncord_guilds


def current():
    return _opened.id


def is_open(channel_id):
    return channel_id is not None and str(channel_id) in (_opened.id, _state["beside"])


def server():
    """None: a DM, or not known."""
    return (_guilds().channel(_opened.id) or {}).get("guild_id")


def _open(cid):
    before = _opened.id
    _loaded.add(cid)
    if cid == before:
        return
    _opened.id = cid
    parent = (_guilds().channel(cid) or {}).get("parent_id")
    _state["beside"] = parent if parent and parent in (before, _state["beside"]) else None
    for lookups in _lookups:
        lookups.wake()


def on_request(req):
    path = req.oncord_path
    m = _opened.HISTORY_OR_TYPING.match(path)
    if m and req.method == ("POST" if path.endswith("/typing") else "GET"):  # POST messages may be a forward
        _open(m.group(1))
        return
    m = ACK.match(path)
    # a channel can also be marked as read from its menu, so only one that was open before counts
    if m and m.group(1) in _loaded:
        _open(m.group(1))


def _saw(msg):
    if msg.get("id") and msg.get("channel_id"):
        _channel_of[str(msg["id"])] = str(msg["channel_id"])


def on_answer(data):
    for msg in top_messages(data):
        _saw(msg)


def channel_of(message_id):
    """None if the message wasn't seen."""
    return _channel_of.get(str(message_id))


def on_send(op, d):
    """Several channels at once don't say which one is open."""
    servers = d.get("subscriptions") if op == 37 else None
    if not isinstance(servers, dict):
        return
    named = [
        cid
        for what in servers.values()
        if isinstance(what, dict) and isinstance(what.get("channels"), dict)
        for cid, rows in what["channels"].items()
        if rows
    ]
    if len(named) == 1:
        _open(str(named[0]))


def on_dispatch(event, d):
    if event == "MESSAGE_CREATE" and isinstance(d, dict):
        _saw(d)
    if event in ("READY", "MESSAGE_UPDATE", "MESSAGE_DELETE") and isinstance(d, dict):
        for copies in _copies:
            copies.follow(event, d)


class MessageCopies(Recent):
    """Message id -> a copy to send to Phoenix again later. A message that comes whole again is dropped, other changes
    go into the copy, so an old text never comes back. lock: the plugin's own, held when using it."""

    def __init__(self, lock, keep=KEEP):
        super().__init__(keep)
        self.lock = lock
        _copies.append(self)

    def put(self, msg):
        self[str(msg["id"])] = {k: v for k, v in json.loads(json.dumps(msg)).items() if k != "reactions"}

    def follow(self, event, d):
        with self.lock:
            if event == "READY":
                self.clear()  # what changed while the connection was gone isn't known
            elif event == "MESSAGE_DELETE" or is_message(d):
                self.pop(str(d.get("id")), None)
            elif str(d.get("id")) in self:
                self[str(d["id"])].update({k: v for k, v in d.items() if k != "reactions"})


class OpenLookups(Lookups):
    """Lookups made only while a message with the key is in the open channel, newest first. In the plugin's thread:
    next() waits for one, done(key) gives the copies to change and send again, again(key) asks once more. All but
    next() with the lock held."""

    def __init__(self, plugin, lock):
        super().__init__(lock)
        self._plugin = plugin
        self._copies = MessageCopies(lock)
        self._messages = {}  # key -> ids of the messages waiting for it
        _lookups.append(self)

    def wake(self):
        self._some.set()

    def add(self, key, msg):
        if key not in self._messages:
            self._keys.append(key)
        self._messages.setdefault(key, set()).add(str(msg["id"]))
        self._copies.put(msg)
        self.wake()

    def again(self, key):
        if key in self._messages and key not in self._keys:
            self._keys.append(key)
            self.wake()

    def done(self, key):
        ids = self._messages.pop(key, set())
        if key in self._keys:
            self._keys.remove(key)
        out = [self._copies[i] for i in ids if i in self._copies]
        for i in ids - set().union(*self._messages.values()):
            self._copies.pop(i, None)
        return out

    def _take(self):
        if not api_hooks["plugin_enabled"](self._plugin):  # nothing is asked for once it's off
            self._keys.clear()
            self._messages.clear()
            self._copies.clear()
            return None
        best, newest = None, -1
        for key in list(self._keys):
            ids = [i for i in self._messages[key] if i in self._copies]
            if not ids:  # deleted, edited or too old
                self._keys.remove(key)
                del self._messages[key]
                continue
            age = max((id_number(i) for i in ids if is_open(self._copies[i].get("channel_id"))), default=-1)
            if age > newest:
                best, newest = key, age
        if best is not None:
            self._keys.remove(best)
        return best
