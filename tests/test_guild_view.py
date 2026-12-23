# SPDX-License-Identifier: GPL-3.0-or-later
"""core/oncord_guilds.py, the shared server view, in Phoenix's partial shape too. No network:
oncord_api._send is faked."""

import json
import os
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
os.environ["ONCORD_NO_NATIVE_BRIDGE"] = "1"
import oncord

oncord.CONFIG = Path(tempfile.mkdtemp()) / "settings.json"
from mitmproxy import websocket
from mitmproxy.test import tflow
from wsproto.frame_protocol import Opcode

import oncord_api
import oncord_guilds as G


def test_guild_view():
    ME = "42"

    def gateway(event, d):
        """One event through the proxy's real websocket hook (no plugin on)."""
        f = tflow.twebsocketflow()
        f.metadata["oncord_gw"] = oncord.GatewayStream(None)
        f.websocket.messages.append(
            websocket.WebSocketMessage(Opcode.TEXT, False, json.dumps({"op": 0, "t": event, "s": 1, "d": d}).encode())
        )
        oncord.websocket_message(f)
        oncord.GATEWAYS.discard(f)

    oncord.CONFIG.write_text(json.dumps({"plugins": {}}))

    # Phoenix's partial READY, as recorded: no channels, roles or properties, only changes
    gateway(
        "READY",
        {
            "user": {"id": ME, "username": "me"},
            "users": [{"id": "7", "username": "bea", "global_name": "Bea"}],
            "private_channels": [
                {"id": "100", "type": 1, "recipient_ids": ["7"], "last_message_id": "1"},
                {"id": "101", "type": 3, "name": "squad", "recipient_ids": ["7"]},
            ],
            "guilds": [
                {
                    "id": "1",
                    "data_mode": "partial",
                    "lazy": True,
                    "version": 1,
                    "threads": [{"id": "15", "type": 11, "parent_id": "11", "name": "a thread", "member": {}}],
                    "partial_updates": {
                        "channels": [{"id": "12", "type": 0, "name": "renamed", "parent_id": "10"}],
                        "deleted_channel_ids": ["13"],
                        "roles": [{"id": "1", "name": "@everyone", "color": 0}],
                        "deleted_role_ids": [],
                    },
                    "channel_updates": [{"id": "11", "last_message_id": "500", "last_pin_timestamp": None}],
                },
                {"id": "2", "data_mode": "partial", "partial_updates": {}, "channel_updates": []},
                {
                    "id": "3",
                    "properties": {"name": "Full One", "default_message_notifications": 0},
                    "channels": [{"id": "30", "type": 0, "name": "general"}, {"id": "31", "type": 2, "name": "voice"}],
                    "roles": [{"id": "33", "name": "mods", "color": 255}],
                    "voice_states": [{"user_id": "7", "channel_id": "31"}],
                },
            ],
            "merged_members": [[{"user_id": ME, "roles": ["1"]}], [], [{"user_id": ME, "roles": ["33"]}]],
        },
    )
    assert sorted(G.guild_ids()) == ["1", "2", "3"]
    g1 = G.guild("1")
    assert g1["name"] is None and not g1["channels_known"] and not g1["roles_known"], g1
    assert G.roles("1") == {
        "1": {
            "id": "1",
            "name": "@everyone",
            "color": 0,
            "position": None,
            "permissions": None,
            "icon": None,
            "unicode_emoji": None,
            "colors": None,
        }
    }
    assert G.channel("11")["last_message_id"] == "500" and G.channel("11")["guild_id"] == "1"
    assert G.channel("12")["name"] == "renamed" and G.channel("12")["parent_id"] == "10"
    assert G.channel("13") is None
    assert G.channel("15")["type"] == 11 and G.channel("15")["parent_id"] == "11"
    assert G.member_roles("1") == {"1"} and G.member_roles("3") == {"33"} and G.member_roles("2") == set()
    g3 = G.guild("3")
    assert g3["name"] == "Full One" and g3["default_notifications"] == 0 and g3["channels_known"] and g3["roles_known"]
    assert {c["id"] for c in G.channels_in("3")} == {"30", "31"}
    assert G.voice_of("7") == ("3", "31")
    dm = G.channel("100")
    assert dm["guild_id"] is None and dm["recipients"] == [{"id": "7", "username": "bea", "global_name": "Bea"}]
    assert {c["id"] for c in G.private_channels()} == {"100", "101"}
    # copies: changing what you got changes nothing inside
    G.guild("3")["roles"]["33"]["name"] = "x"
    G.channel("100")["recipients"].clear()
    assert G.roles("3")["33"]["name"] == "mods" and G.channel("100")["recipients"]
    print("partial READY ok")

    # the pieces that follow
    gateway(
        "READY_SUPPLEMENTAL",
        {
            "guilds": [
                {"id": "1", "voice_states": [{"user_id": "8", "channel_id": "11"}]},
                {"id": "3", "voice_states": []},
            ],
            "merged_members": [[{"user_id": ME, "roles": ["1", "5"]}], []],
        },
    )
    assert G.voice_of("8") == ("1", "11") and G.voice_of("7") is None, "a server's list replaces the old one"
    assert G.member_roles("1") == {"1", "5"}
    gateway(
        "GUILD_CREATE",
        {
            "id": "2",
            "properties": {"name": "Joined Late", "default_message_notifications": 1},
            "channels": [{"id": "20", "type": 0, "name": "lobby"}],
            "roles": [],
            "threads": [],
        },
    )
    assert (
        G.guild("2")["name"] == "Joined Late" and G.channel("20")["guild_id"] == "2" and G.guild("2")["channels_known"]
    )
    gateway("GUILD_UPDATE", {"id": "2", "name": "Renamed Server"})
    assert G.guild_name("2") == "Renamed Server" and G.guild("2")["channels_known"], "an update keeps the channels"
    gateway("CHANNEL_CREATE", {"id": "21", "type": 0, "guild_id": "2", "name": "new"})
    gateway("CHANNEL_UPDATE", {"id": "21", "type": 0, "guild_id": "2", "name": "newer"})
    assert G.channel_name("21") == "newer"
    gateway("CHANNEL_DELETE", {"id": "21", "guild_id": "2"})
    assert G.channel("21") is None
    gateway("THREAD_UPDATE", {"id": "15", "type": 11, "guild_id": "1", "thread_metadata": {"archived": True}})
    assert G.channel("15")["archived"] is True and G.channel("15")["name"] == "a thread"
    gateway("THREAD_LIST_SYNC", {"guild_id": "1", "threads": [{"id": "16", "type": 11, "parent_id": "11"}]})
    assert G.channel("16")["guild_id"] == "1"
    gateway("GUILD_ROLE_CREATE", {"guild_id": "1", "role": {"id": "6", "name": "new role", "color": 5}})
    assert G.roles("1")["6"]["name"] == "new role"
    gateway("GUILD_ROLE_DELETE", {"guild_id": "1", "role_id": "6"})
    assert "6" not in G.roles("1")
    gateway("GUILD_MEMBER_UPDATE", {"guild_id": "1", "user": {"id": ME}, "roles": ["9"]})
    gateway("GUILD_MEMBER_UPDATE", {"guild_id": "1", "user": {"id": "7"}, "roles": ["8"]})
    assert G.member_roles("1") == {"9"}
    gateway(
        "CHANNEL_UNREAD_UPDATE", {"guild_id": "1", "channel_unread_updates": [{"id": "12", "last_message_id": "600"}]}
    )
    assert G.channel("12")["last_message_id"] == "600" and G.channel("12")["name"] == "renamed"
    gateway(
        "PASSIVE_UPDATE_V1",
        {
            "guild_id": "1",
            "channels": [{"id": "11", "last_message_id": "700"}],
            "voice_states": [{"user_id": "9", "channel_id": "11"}],
        },
    )
    assert G.channel("11")["last_message_id"] == "700" and G.voice_of("9") == ("1", "11") and G.voice_of("8") is None
    gateway(
        "PASSIVE_UPDATE_V2",
        {
            "guild_id": "1",
            "updated_channels": [{"id": "12", "last_message_id": "800"}],
            "updated_voice_states": [{"user_id": "8", "channel_id": "12"}],
            "removed_voice_states": ["9"],
        },
    )
    assert G.channel("12")["last_message_id"] == "800" and G.voice_of("8") == ("1", "12") and G.voice_of("9") is None
    gateway("VOICE_STATE_UPDATE", {"guild_id": "1", "user_id": "8", "channel_id": None})
    assert G.voice_of("8") is None
    gateway("CALL_CREATE", {"channel_id": "100", "voice_states": [{"user_id": "7", "channel_id": "100"}]})
    assert G.voice_of("7") == (None, "100")
    gateway("CALL_DELETE", {"channel_id": "100"})
    assert G.voice_of("7") is None
    gateway("MESSAGE_CREATE", {"id": "900", "channel_id": "30", "guild_id": "3", "author": {"id": "7"}})
    assert G.channel("30")["last_message_id"] == "900" and G.channel("30")["name"] == "general"
    # an outage keeps the server; losing it forgets it and late events for it
    gateway("GUILD_DELETE", {"id": "3", "unavailable": True})
    assert G.guild("3")["unavailable"] and G.channel("30")
    gateway("GUILD_DELETE", {"id": "3"})
    assert G.guild("3") is None and G.channel("30") is None and G.member_roles("3") == set()
    gateway("MESSAGE_CREATE", {"id": "901", "channel_id": "30", "guild_id": "3", "author": {"id": "7"}})
    assert G.channel("30") is None
    # a new READY drops servers that aren't in it any more
    gateway("READY", {"user": {"id": ME}, "guilds": [{"id": "1", "data_mode": "partial"}], "private_channels": []})
    assert G.guild_ids() == ["1"] and G.channel("20") is None and G.channel("11")["last_message_id"] == "700"
    # odd data never breaks the proxy
    for event, d in [
        ("READY", {"guilds": [None, 5, {"id": None}, {"id": "1", "data_mode": "partial"}]}),
        ("GUILD_CREATE", []),
        ("CHANNEL_UPDATE", {"id": 4}),
        ("PASSIVE_UPDATE_V2", {"guild_id": "1", "removed_voice_states": [{"user_id": "1"}]}),
        ("READY_SUPPLEMENTAL", {"guilds": "x"}),
    ]:
        gateway(event, d)
    assert G.channel("4")["id"] == "4"
    print("gateway pieces ok")

    # asking Discord (ask=True only)
    answers = {
        "/api/v9/guilds/1": (
            200,
            {
                "id": "1",
                "name": "Asked",
                "default_message_notifications": 1,
                "roles": [{"id": "1", "name": "@everyone", "color": 0}],
            },
        ),
        "/api/v9/guilds/1/channels": (
            200,
            [
                {"id": "11", "type": 0, "name": "chat", "guild_id": "1"},
                {"id": "17", "type": 0, "name": "quiet", "guild_id": "1"},
            ],
        ),
        "/api/v9/channels/12": (200, {"id": "12", "type": 0, "name": "renamed", "guild_id": "1"}),
        "/api/v9/users/@me/guilds": (200, [{"id": "1", "name": "From List"}]),
    }
    sent = []

    def fake_send(method, url_path, data, headers, timeout):
        sent.append((method, url_path))
        status, body = answers.get(url_path, (404, {"message": "Unknown"}))
        return status, {"content-type": "application/json"}, json.dumps(body).encode()

    oncord_api._send = fake_send
    oncord_api._limiter.sleep = lambda s: None
    oncord_api.API_HEADERS["authorization"] = "test-token"

    # nothing is ever asked without ask=True
    assert G.guild_name("1") is None and G.channel_name("17") is None and G.guild("1")["name"] is None
    assert [c["id"] for c in G.channels_in("1") if c["id"] == "17"] == []
    assert sent == []

    # from a plugin that is off: refused (core never asks for a plugin that is off)
    mod = types.ModuleType("oncord_plugin_fake")
    mod.NAME = "XSOverlay"
    exec("import oncord_guilds\ndef go(f, *a, **k):\n    return f(*a, **k)\n", mod.__dict__)
    assert mod.go(G.guild, "1", ask=True)["name"] is None and sent == [], sent
    G._asked.clear()
    # switched on: one request each, then known (and not asked again)
    oncord.CONFIG.write_text(json.dumps({"plugins": {"XSOverlay": True}}))
    t = oncord.time.time_ns() + 10**9
    os.utime(oncord.CONFIG, ns=(t, t))
    assert mod.go(G.guild_name, "1", ask=True) == "From List"
    assert mod.go(G.guild, "1", ask=True)["default_notifications"] == 1
    assert mod.go(G.guild, "1", ask=True)["roles_known"]
    assert {c["id"] for c in mod.go(G.channels_in, "1", ask=True)} >= {"11", "17"}
    assert G.channel_name("11") == "chat" and G.guild("1")["channels_known"]
    assert mod.go(G.channel_name, "17", ask=True) == "quiet"  # known now: no request
    assert mod.go(G.channel, "99", ask=True) is None  # 404
    assert mod.go(G.channel, "99", ask=True) is None  # not asked again within a minute
    assert sent == [
        ("GET", "/api/v9/users/@me/guilds"),
        ("GET", "/api/v9/guilds/1"),
        ("GET", "/api/v9/guilds/1/channels"),
        ("GET", "/api/v9/channels/99"),
    ], sent
    print("asking ok")

    G.reset()
    assert G.guild_ids() == [] and G.voice_of("7") is None
    print("ALL GUILD VIEW TESTS PASSED")


if __name__ == "__main__":
    test_guild_view()
