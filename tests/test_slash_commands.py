# SPDX-License-Identifier: GPL-3.0-or-later
"""The "/" commands of plugins: in Phoenix's list, answered on this PC, never named to Discord."""

import base64
import json
import time

from parity_common import P, answer, send, sent, turn_on

import host
import plugin_loader
import slash_commands
from oncord_api import SlashCommand

INDEX = "/api/v9/users/@me/application-command-index"
EMPTY = {"applications": [], "application_commands": [], "version": "7"}
posted = []


def fake_api(method, path, body=None, timeout=10):
    posted.append((method, path, body))
    return (200, {}) if path != "/channels/13/messages" else (403, {"message": "Missing Access"})


slash_commands.api = fake_api


def use(name, channel="12", **values):
    """Returns the messages Phoenix got, once it's done."""
    cid = next(i for i, (_, c) in slash_commands.commands().items() if c.name == name)
    sent.clear()
    options = [{"type": 3, "name": k, "value": v} for k, v in values.items()]
    body = {
        "type": 2,
        "application_id": host.ONCORD_USER_ID,
        "channel_id": channel,
        "nonce": "99",
        "data": {"id": cid, "name": name, "type": 1, "options": options},
    }
    flow, _ = send("POST", "/api/v9/interactions", body)
    assert flow.response.status_code == 204, "Discord never gets it"
    for _ in range(200):
        got = [e for e in list(sent) if e[0].startswith("MESSAGE_")]  # not the list's own update, which may come now
        if got and (got[0][1]["content"] or len(got) > 1):
            break
        time.sleep(0.01)
    return got


turn_on("ViewRaw")
assert answer(INDEX, dict(EMPTY)) == EMPTY

turn_on("CustomCommands", "FriendInvites")
P["CustomCommands"].save(
    {
        "Greet": {"name": "Greet", "message": "Hi {{who}}, {{mood=happy}} day"},
        "bye": {"name": "bye", "message": "See you"},
        "b d": {"name": "b d", "message": ""},
    }
)
got = answer(INDEX, json.loads(json.dumps(EMPTY)))
named = {c["name"]: c for c in got["application_commands"]}
assert set(named) == {"greet", "bye", "create friend invite", "view friend invites", "revoke friend invites"}
assert [(o["name"], o["required"]) for o in named["greet"]["options"]] == [
    ("who", True),
    ("mood", False),
    ("ephemeral", False),
]
assert got["applications"][0]["id"] == host.ONCORD_USER_ID and got["version"] == "7"
assert all(c["id"] in host.ONCORD_COMMAND_IDS for c in named.values()) and len({c["id"] for c in named.values()}) == 5
greet = named["greet"]["id"]

events = use("greet", who="Sam")
assert posted[-1][:2] == ("POST", "/channels/12/messages") and posted[-1][2]["content"] == "Hi Sam, happy day"
assert [e for e, _ in events] == ["MESSAGE_CREATE", "MESSAGE_DELETE"] and events[0][1]["nonce"] == "99"
assert events[0][1]["id"] == events[1][1]["id"]
n = len(posted)
events = use("greet", who="Sam", ephemeral=True)
assert len(posted) == n and events[0][1]["content"] == "Hi Sam, happy day" and events[0][1]["flags"] == 64
assert use("bye", channel="13")[0][1]["content"] == "Your message wasn't sent: Missing Access\nSee you"

flow, body = send("POST", "/api/v9/interactions", {"type": 2, "application_id": "5", "data": {"id": "6"}})
assert flow.response is None and body["application_id"] == "5"
# how often you used one is in the synced settings
entry = lambda i: b"\x0a" + bytes([len(i) + 2]) + b"\x0a" + bytes([len(i)]) + i.encode()  # noqa: E731
used = entry(greet) + entry("555555555555555555")
flow, body = send("PATCH", "/api/v9/users/@me/settings-proto/2", {"settings": base64.b64encode(used).decode()})
assert greet.encode() not in base64.b64decode(body["settings"])
assert b"555555555555555555" in base64.b64decode(body["settings"])

sent.clear()
slash_commands.changed()
assert not sent
P["CustomCommands"].change("bye", "")
slash_commands.changed()
slash_commands.changed()
assert [e for e, _ in sent] == ["USER_APPLICATION_UPDATE"]


class Broken:
    NAME = "Broken"

    @staticmethod
    def slash_commands():
        def run(_channel, _values):
            raise ValueError("no")

        return [SlashCommand("broken", "x" * 200, run), SlashCommand("Bad/Name", "", run)]


turn_on("ViewRaw")
plugin_loader.PLUGINS.append(Broken)
Broken.ENABLED_BY_DEFAULT = True
assert len(slash_commands.commands()) == 1
assert "didn't work" in use("broken")[0][1]["content"]
plugin_loader.PLUGINS.remove(Broken)
print("slash commands ok")
