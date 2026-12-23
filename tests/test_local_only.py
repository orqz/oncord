# SPDX-License-Identifier: GPL-3.0-or-later
"""Nothing oncord made up reaches Discord: requests with its ids in the path, query or body are answered on
this PC."""

import base64
import itertools
import json
import struct

from mitmproxy.test import tflow, tutils

from parity_common import *  # noqa: F401,F403

import discord_api
import gateway
import host
import injector
import local_only
import oncord
import oncord_api
import plugin_switch
import settings_proto

USER, CHANNEL, REAL = host.ONCORD_USER_ID, host.OLD_CHAT_ID, "400000000000000001"
MESSAGE = oncord_api.local_message(REAL, "hello")["id"]
LOCAL = "1300000000000000007"
injector._send_event("MESSAGE_CREATE", {"id": LOCAL, "channel_id": REAL})  # a plugin's message in a real channel
IDS = (USER, CHANNEL, MESSAGE, LOCAL)


def ask(method, path, body=None, host="discord.com", headers=()):
    """(what Phoenix got, or None if it went on to Discord; the request as it would go out)."""
    flow = tflow.tflow()
    content = body if isinstance(body, bytes) else b"" if body is None else json.dumps(body).encode()
    flow.request = tutils.treq(method=method.encode(), path=path.encode(), host=host, port=443, content=content)
    flow.request.headers["host"] = host
    for name, value in dict(headers).items():
        flow.request.headers[name] = value
    oncord.request(flow)
    return flow.response, flow.request


def clean(req):
    text = req.path + req.get_text() + str(dict(req.headers))
    return not any(i in text for i in IDS)


# What Phoenix 2.0.101989 can ask for about a person, a channel or a message ({} is the id), plus some that no
# version asks for.
PATHS = """
/users/{} /users/{}/profile /users/{}/relationships /users/{}/mutual-friends /users/{}/unknown/thing
/users/@me/relationships/{} /users/@me/notes/{} /users/@me/game-relationships/{} /users/@me/dms/{} /users/@me/mentions/{}
/users/@me/saved-messages/{} /users/@me/scheduled-messages/{} /users/@me/guilds/{}/settings
/channels/{} /channels/{}/messages /channels/{}/messages/1 /channels/1/messages/{} /channels/{}/messages/1/ack
/channels/1/messages/{}/ack /channels/{}/typing /channels/{}/call /channels/{}/call/ring /channels/{}/call/stop-ringing
/channels/{}/pins /channels/{}/pins/1 /channels/{}/messages/pins /channels/{}/messages/pins/1 /channels/{}/recipients/1
/channels/1/recipients/{} /channels/recipients/@me/batch-reject/{} /channels/{}/recipients/@me /channels/{}/attachments
/channels/{}/messages/search /channels/{}/messages/1/reactions/x/@me /channels/{}/polls/1/answers/@me /channels/{}/invites
/channels/{}/messages/1/crosspost /channels/{}/messages/1/threads /channels/{}/threads /channels/{}/application-command-index
/channels/{}/safety-warnings /channels/{}/safety-warnings/ack /channels/{}/safety-warning/report-false-positive
/channels/{}/greet /channels/{}/voice-status /guilds/1/members/{} /guilds/1/bans/{} /reporting/message/{} /friend-suggestions/{}
/interactions/{}/x /applications/{} /applications/{}/public /entirely/new/{}/route /{}
""".split()
PLAIN = """
/reporting/message /reporting/user /reporting/first_dm /reporting/unauthenticated/message /reporting/review /reporting/new
/users/@me/channels /users/@me/relationships /users/@me/relationships/bulk /channels/1/messages /channels/1/messages/2
/channels/1/typing /channels/1/call/ring /interactions /read-states/ack-bulk /science /metrics /metrics/v2
/channels/preload-messages /users/@me/guilds/settings /users/@me/guilds/@me/settings /users/@me/guilds/1/settings
/users/@me/messages/search/tabs /users/@me/message-requests/supplemental-data /users/@me/settings-proto/1
/users/@me/settings-proto/2 /users/@me/settings /users/@me/channels/bulk-leave /report /feedback-reports /something/else
""".split()
METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")


def bodies(i):
    yield {"id": i}
    yield {"channel_id": "1", "message_id": i, "name": "message", "variant": "3", "breadcrumbs": [1, 2]}
    yield {"user_id": int(i)}
    yield {"recipients": [i]}
    yield {"recipients": ["7", i], "x": 1}
    yield {"a": {"b": [{"c": {"d": i}}]}}
    yield {"message_reference": {"channel_id": REAL, "message_id": i}, "content": "hi"}
    yield {"content": f"look: <@{i}> https://discord.com/channels/@me/{i}"}
    yield [i]
    yield i.encode()
    yield b"--boundary\r\nform\r\n" + i.encode() + b"\r\n"


count = 0
turn_on(*P)
api_v9 = "/api/v9"
for method, i in itertools.product(METHODS, IDS):
    for path in PATHS:
        res, _req = ask(method, api_v9 + path.format(i), None if method == "GET" else {"x": 1})
        assert res is not None, (method, path, i)
        count += 1
    for path in PLAIN:
        for query in ("?user_id={}", "?a=1&ids=5&ids={}", "?x=%7B%22a%22%3A%22{}%22%7D"):
            res, req = ask(method, api_v9 + path + query.format(i))
            assert res is not None or clean(req), (method, path, query)
            batch = local_only.BATCHES.fullmatch(path)
            assert res is not None or batch or (method == "GET" and path == "/channels/1/messages"), (
                method,
                path,
                query,
            )
            count += 1
        for body in bodies(i):
            res, req = ask(method, api_v9 + path, body)
            assert res is not None or (clean(req) and local_only.BATCHES.fullmatch(path)), (method, path, body)
            count += 1
for host_name, path in itertools.product(
    ("cdn.discordapp.com", "media.discordapp.net", "ptb.discord.com", "discord.com"),
    ("/avatars/{}/x.png", "/attachments/{}/1/a.png", "/api/webhooks/{}/t", "/x?y={}"),
):
    for i in IDS:
        res, _req = ask("GET", path.format(i), host=host_name)
        assert res is not None, (host_name, path)
        count += 1

# the report form: what it sends gets a normal answer, and nothing goes out
turn_on()
# NoTrack is on by default and would answer /science itself
plugin_switch.set_plugin("NoTrack", False)
for i in (USER, CHANNEL, MESSAGE):
    res, _req = ask(
        "POST",
        "/api/v9/reporting/first_dm",
        {"version": "1.0", "variant": "2", "name": "first_dm", "channel_id": CHANNEL, "message_id": i},
    )
    assert res.status_code == 200 and res.json()["report_id"], res
for method, path in (
    ("PUT", f"/users/@me/relationships/{USER}"),
    ("PUT", f"/users/@me/notes/{USER}"),
    ("POST", f"/channels/{CHANNEL}/typing"),
    ("POST", f"/channels/{CHANNEL}/call/ring"),
):
    assert ask(method, api_v9 + path, {"type": 2})[0].status_code == 204
assert ask("POST", f"/api/v9/channels/{CHANNEL}/messages/{MESSAGE}/ack", {})[0].json() == {"token": None}
# replying to a message only you have fails, instead of looking sent
assert (
    ask("POST", f"/api/v9/channels/{REAL}/messages", {"content": "hi", "message_reference": {"message_id": LOCAL}})[
        0
    ].status_code
    == 404
)

# requests about many things go on without ours
mixed = [
    (
        "/science",
        {"token": "t", "events": [{"type": "a", "properties": {"channel_id": CHANNEL}}, {"type": "b"}]},
        {"token": "t", "events": [{"type": "b"}]},
    ),
    (
        "/read-states/ack-bulk",
        {"read_states": [{"channel_id": CHANNEL, "message_id": "5"}, {"channel_id": "7"}]},
        {"read_states": [{"channel_id": "7"}]},
    ),
    (
        "/users/@me/guilds/settings",
        {
            "guilds": {
                "@me": {"channel_overrides": {CHANNEL: {"muted": True}, "8": {"muted": True}}},
                "9": {"muted": True},
            }
        },
        {"guilds": {"@me": {"channel_overrides": {"8": {"muted": True}}}, "9": {"muted": True}}},
    ),
    (
        "/channels/preload-messages",
        {"channels": [{"channel_id": CHANNEL}, {"channel_id": "7"}]},
        {"channels": [{"channel_id": "7"}]},
    ),
]
for path, body, left in mixed:
    res, req = ask("POST", api_v9 + path, body)
    assert res is None and req.json() == left, (path, req.get_text())
only_ours = {"token": "t", "events": [{"properties": {"channel_id": CHANNEL}}]}
assert ask("POST", "/api/v9/science", only_ours)[0].status_code == 204
res, req = ask("GET", f"/api/v9/users/@me/message-requests/supplemental-data?channel_ids={CHANNEL}&channel_ids=7")
assert res is None and req.path.endswith("supplemental-data?channel_ids=7"), req.path
# scrolling a real channel from a message only you have still loads the real ones
res, req = ask("GET", f"/api/v9/channels/{REAL}/messages?limit=50&before={LOCAL}")
assert res is None and req.path.endswith(f"?limit=50&before={int(LOCAL) + 1}"), req.path
# where you were is not told either
context = base64.b64encode(json.dumps({"location_channel_id": CHANNEL}).encode()).decode()
res, req = ask(
    "GET",
    "/api/v9/users/7",
    headers={"referer": f"https://discord.com/channels/@me/{CHANNEL}", "x-context-properties": context},
)
assert res is None and "referer" not in req.headers and "x-context-properties" not in req.headers


# synced settings: how often you open each channel, by id
def field(number, kind, value):
    head = settings_proto._varint(number << 3 | kind)
    return head + (settings_proto._varint(len(value)) + value if kind == 2 else value)


def entry(channel):
    return field(1, 2, field(1, 1, struct.pack("<Q", int(channel))) + field(2, 2, field(1, 0, b"\x05")))


def settings(*parts):
    return {"settings": base64.b64encode(b"".join(parts)).decode(), "required_data_version": 4}


gifs = field(2, 2, field(1, 2, b"https://tenor.example/cat"))
for number in (1, 2, 3):
    path = f"/api/v9/users/@me/settings-proto/{number}"
    res, req = ask("PATCH", path, settings(gifs, field(5, 2, entry("7") + entry(CHANNEL) + entry("8"))))
    assert res is None and req.json() == settings(gifs, field(5, 2, entry("7") + entry("8"))), req.get_text()
    ids = [int(i) for i in (REAL, CHANNEL, LOCAL)]
    res, req = ask("PATCH", path, settings(gifs, field(6, 2, struct.pack("<3Q", *ids))))
    assert res is None and req.json() == settings(gifs, field(6, 2, struct.pack("<Q", ids[0]))), req.get_text()
    assert ask("PATCH", path, settings(field(5, 2, entry(CHANNEL))))[0].status_code == 204
    for own in (settings_proto._varint(int(USER)),):
        assert ask("PATCH", path, settings(field(5, 2, field(1, 0, own))))[0] is not None

# everything else is sent exactly as Phoenix made it
for method, path, body in (
    ("POST", f"/channels/{REAL}/messages", {"content": "hi 1234567890123456789", "nonce": "1"}),
    ("GET", f"/channels/{REAL}/messages?limit=50&before=1300000000000000001", None),
    ("POST", "/reporting/message", {"channel_id": REAL, "message_id": "5"}),
    ("PATCH", "/users/@me/settings-proto/2", settings(gifs, field(5, 2, entry("7")))),
    ("POST", "/science", {"token": "t", "events": []}),
):
    raw = None if body is None else json.dumps(body, indent=1).encode()
    res, req = ask(method, api_v9 + path, raw)
    assert res is None and req.path == api_v9 + path and req.content == (raw or b""), (method, path)


# the gateway
class Message:
    def __init__(self, payload):
        self.content = json.dumps(payload).encode()


def tell(payload):
    message = Message(payload)
    return None if gateway.on_client_message(message) is oncord_api.DROP else json.loads(message.content)


for i in IDS:
    for op, data in (
        (4, {"guild_id": None, "channel_id": i}),
        (13, {"channel_id": i}),
        (8, {"guild_id": "1", "user_ids": [i]}),
        (18, {"type": "call", "channel_id": i}),
        (20, {"stream_key": f"call:{i}:7"}),
        (99, {"new": {"x": i}}),
        (99, i),
        (99, [i]),
    ):
        assert tell({"op": op, "d": data}) is None, (op, data)
assert tell({"op": 8, "d": {"guild_id": "1", "user_ids": [USER, "7"]}})["d"] == {"guild_id": "1", "user_ids": ["7"]}
subscriptions = {"op": 37, "d": {"subscriptions": {"1": {"typing": True, "members": [USER]}}}}
assert tell(subscriptions)["d"] == {"subscriptions": {"1": {"typing": True, "members": []}}}, (
    "the server stays subscribed"
)
login = {"op": 2, "d": {"token": "t", "client_state": {"highest_last_message_id": MESSAGE, "guild_versions": {}}}}
sent = tell(login)
assert sent["d"]["token"] == "t" and int(sent["d"]["client_state"]["highest_last_message_id"]) < int(MESSAGE)
assert tell({"op": 1, "d": 251}) == {"op": 1, "d": 251} and tell({"op": 13, "d": {"channel_id": REAL}})

# plugins' own requests
discord_api.API_HEADERS["authorization"] = "test"
discord_api._send = lambda *a: (_ for _ in ()).throw(AssertionError("sent to Discord"))
with discord_api.user_context():
    for i in IDS:
        assert discord_api.api("GET", f"/users/{i}/profile") == (0, None)
        assert discord_api.api("POST", "/read-states/ack-bulk", {"read_states": [{"channel_id": i}]}) == (0, None)

print(f"local only ok, {count} requests")
