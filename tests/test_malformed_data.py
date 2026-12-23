# SPDX-License-Identifier: GPL-3.0-or-later
"""Data of the wrong type: every plugin ignores it with one log line and still works on the next good
event."""

import copy
import logging
import random
import socket
import types

from parity_common import *  # noqa: F401,F403

import data_shapes
import oncord
import oncord_api
import plugin_loader

asked = []


def no_network(*args, **kwargs):
    asked.append(args)
    raise OSError("no network in this test")


socket.create_connection = socket.getaddrinfo = no_network
oncord_api.api = lambda *a, **k: (0, None)
turn_on(*P)

ME, THEM, CHANNEL, SERVER = "100000000000000042", "200000000000000001", "400000000000000001", "300000000000000001"
USER = {"id": THEM, "username": "ann", "global_name": "Ann", "avatar": None, "bot": False}
MESSAGE = {
    "id": "500000000000000001",
    "channel_id": CHANNEL,
    "guild_id": SERVER,
    "type": 0,
    "flags": 0,
    "content": "hi <:wave:600000000000000001> https://discord.com/channels/1/2/3",
    "author": USER,
    "member": {"nick": "Annie", "roles": ["7"]},
    "mentions": [USER],
    "attachments": [{"id": "8", "filename": "a.png", "url": "https://cdn.discordapp.com/a.png"}],
    "embeds": [{"type": "rich", "url": "https://x.example/", "author": {"name": "a"}}],
    "reactions": [{"emoji": {"id": None, "name": "👍"}, "count": 1}],
    "timestamp": "2026-01-01T00:00:00+00:00",
}
RELATIONSHIP = {"id": THEM, "type": 1, "nickname": "A", "user": USER}
PRESENCE = {
    "user": USER,
    "guild_id": SERVER,
    "status": "online",
    "client_status": {"desktop": "online"},
    "activities": [{"type": 0, "name": "Chess", "timestamps": {"start": 1}}],
}
CHANNEL_DATA = {"id": CHANNEL, "type": 1, "name": "c", "recipients": [USER], "last_message_id": "9"}
GUILD = {
    "id": SERVER,
    "name": "s",
    "properties": {"id": SERVER, "name": "s", "features": []},
    "features": [],
    "channels": [CHANNEL_DATA],
    "threads": [],
    "members": [{"user": USER, "roles": ["7"]}],
    "roles": [{"id": "7", "name": "r", "permissions": "8"}],
    "presences": [PRESENCE],
    "voice_states": [],
}
EVENTS = {
    "READY": {
        "user": dict(USER, id=ME),
        "guilds": [GUILD],
        "private_channels": [CHANNEL_DATA],
        "users": [USER],
        "relationships": [RELATIONSHIP],
        "session_id": "s",
        "sessions": [],
    },
    "MESSAGE_CREATE": MESSAGE,
    "MESSAGE_UPDATE": MESSAGE,
    "MESSAGE_DELETE": {"id": MESSAGE["id"], "channel_id": CHANNEL},
    "MESSAGE_DELETE_BULK": {"ids": [MESSAGE["id"]], "channel_id": CHANNEL},
    "MESSAGE_ACK": {"channel_id": CHANNEL, "message_id": "9"},
    "MESSAGE_REACTION_ADD": {
        "user_id": THEM,
        "channel_id": CHANNEL,
        "message_id": "9",
        "emoji": {"id": None, "name": "👍"},
    },
    "RELATIONSHIP_ADD": RELATIONSHIP,
    "RELATIONSHIP_UPDATE": RELATIONSHIP,
    "RELATIONSHIP_REMOVE": RELATIONSHIP,
    "PRESENCE_UPDATE": PRESENCE,
    "GUILD_CREATE": GUILD,
    "GUILD_UPDATE": GUILD,
    "GUILD_DELETE": {"id": SERVER},
    "CHANNEL_CREATE": CHANNEL_DATA,
    "CHANNEL_DELETE": CHANNEL_DATA,
    "THREAD_CREATE": CHANNEL_DATA,
    "THREAD_LIST_SYNC": {"guild_id": SERVER, "threads": [CHANNEL_DATA], "members": [{"id": "1", "user_id": ME}]},
    "GUILD_MEMBERS_CHUNK": {"guild_id": SERVER, "members": [{"user": USER, "roles": ["7"]}]},
    "CHANNEL_RECIPIENT_ADD": {"channel_id": CHANNEL, "user": USER},
    "TYPING_START": {"channel_id": CHANNEL, "guild_id": SERVER, "user_id": THEM, "member": {"user": USER}},
}
ANSWERS = {
    f"/channels/{CHANNEL}/messages": [MESSAGE],
    f"/users/{THEM}/profile": {"user": USER, "user_profile": {"bio": "b", "pronouns": "she/her"}, "mutual_guilds": []},
}
WRONG = (5, True, "x", ["a"], [[1]], {"a": 1}, [None])


def places(node):
    """Every (container, key) in node."""
    for key in list(node) if isinstance(node, dict) else range(len(node)):
        yield node, key
        if isinstance(node[key], (dict, list)):
            yield from places(node[key])


class Lines(logging.Handler):
    def __init__(self):
        super().__init__()
        self.crashed, self.ignored = [], []

    def emit(self, record):
        if "crashed in" in record.msg:
            self.crashed.append(record.getMessage() + f": {record.exc_info[1]!r}")
        elif " ignored " in record.msg:
            self.ignored.append(record.getMessage())


lines = Lines()
log = logging.getLogger("oncord")
log.handlers[:] = [lines]
log.setLevel(logging.INFO)


def feed(source, data):
    for plugin in oncord.PLUGINS:
        if isinstance(source, str) and not source.startswith("/"):
            plugin_loader.call(plugin, "on_dispatch", source, copy.deepcopy(data))
        else:
            req = types.SimpleNamespace(
                method="GET",
                oncord_path=source,
                path="/api/v9" + source,
                query={},
                headers={},
                host="discord.com",
                pretty_host="discord.com",
                content=b"",
            )
            plugin_loader.call(plugin, "on_response", req, copy.deepcopy(data))


good = {**EVENTS, **ANSWERS}
for source, data in good.items():
    assert data_shapes.misfit(data) is None, (source, data_shapes.misfit(data))
    feed(source, data)
assert not lines.crashed and not lines.ignored, (lines.crashed, lines.ignored)

pick = random.Random(7)
for source, data in good.items():
    for spot in range(len(list(places(data)))):
        broken = copy.deepcopy(data)
        node, key = list(places(broken))[spot]
        node[key] = copy.deepcopy(pick.choice([w for w in WRONG if type(w) is not type(node[key])]))
        feed(source, broken)
assert lines.ignored and not lines.crashed, lines.crashed[:5]

lines.ignored.clear()
for source, data in good.items():  # nothing bad was kept
    feed(source, data)
assert not lines.crashed and not lines.ignored, (lines.crashed[:5], lines.ignored[:5])

# a plugin's own bug keeps its traceback
broken_plugin = types.SimpleNamespace(NAME="Broken", on_dispatch=lambda event, data: data["missing"])
assert plugin_loader.call(broken_plugin, "on_dispatch", "MESSAGE_CREATE", MESSAGE) is None
assert lines.crashed == ["plugin Broken crashed in on_dispatch: KeyError('missing')"], lines.crashed
plugin_loader.call(broken_plugin, "on_dispatch", "MESSAGE_CREATE", dict(MESSAGE, id=["1"]))
assert lines.ignored == ["plugin Broken ignored MESSAGE_CREATE: id is a list (KeyError)"], lines.ignored

assert data_shapes.fits({"id": "1", "content": None}, "id", "content", "author")
assert not data_shapes.fits({"author": "ann"}, "author")
print("malformed data ok, connections tried:", len(asked))
