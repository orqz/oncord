# SPDX-License-Identifier: GPL-3.0-or-later
"""OnePingPerDM, ViewRaw, ServerInfo, PauseInvitesForever and Dearrow, no network."""

import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parity_common import ME, P, dispatch, send, sent, set_setting, turn_on

import oncord
import oncord_api

# OnePingPerDM


def test_parity_batch2():
    assert "OnePingPerDM" in P
    turn_on("OnePingPerDM")
    dispatch(
        "READY",
        {
            "user": {"id": ME},
            "private_channels": [
                {"id": "d1", "type": 1, "last_message_id": "10"},
                {"id": "g1", "type": 3, "last_message_id": "10"},
                {"id": "d2", "type": 1, "last_message_id": "10"},
            ],
            "read_state": {"entries": [{"id": "d1", "last_message_id": "10"}, {"id": "g1", "last_message_id": "10"}]},
        },
    )
    SILENT = 1 << 12

    def msg(i, c, author="77", **kw):
        return dict(
            {
                "id": str(i),
                "channel_id": c,
                "author": {"id": author},
                "content": "hi",
                "flags": 0,
                "channel_type": 1 if c[0] == "d" else 3,
            },
            **kw,
        )

    first, second, third = msg(11, "d1"), msg(12, "d1"), msg(13, "d1")
    for m in (first, second, third):
        dispatch("MESSAGE_CREATE", m)
    assert first["flags"] == 0 and second["flags"] == SILENT and third["flags"] == SILENT
    n = len(sent)
    send("POST", "/api/v9/channels/d1/messages/13/ack", {"token": None})  # you read it
    ups = [d for e, d in sent[n:] if e == "MESSAGE_UPDATE"]
    assert [u["id"] for u in ups] == ["12", "13"] and all(u["flags"] == 0 for u in ups), ups
    m = msg(14, "d1")
    dispatch("MESSAGE_CREATE", m)
    assert m["flags"] == 0  # pings again
    m = msg(15, "d1")
    dispatch("MESSAGE_CREATE", m)
    assert m["flags"] == SILENT
    dispatch("MESSAGE_CREATE", msg(16, "d1", author=ME))  # you wrote: read
    m = msg(17, "d1")
    dispatch("MESSAGE_CREATE", m)
    assert m["flags"] == 0
    # mentions, group DMs, a DM with no read state
    set_setting("OnePingPerDM", "allowMentions", True)
    m = msg(18, "d1", mentions=[{"id": ME}])
    dispatch("MESSAGE_CREATE", m)
    assert m["flags"] == 0
    set_setting("OnePingPerDM", "channelToAffect", "user_dm")
    dispatch("MESSAGE_CREATE", msg(11, "g1"))
    m = msg(12, "g1")
    dispatch("MESSAGE_CREATE", m)
    assert m["flags"] == 0
    m = msg(11, "d2")
    dispatch("MESSAGE_CREATE", m)
    assert m["flags"] == 0
    m = msg(30, "d9")
    dispatch("MESSAGE_CREATE", m)
    assert m["flags"] == 0  # a new DM's first message
    m = msg(31, "d9")
    dispatch("MESSAGE_CREATE", m)
    assert m["flags"] == SILENT
    m = msg(40, "c1", guild_id="g")
    dispatch("MESSAGE_CREATE", m)
    assert m["flags"] == 0
    print("OnePingPerDM ok")

    vr = P["ViewRaw"]
    turn_on("ViewRaw")
    asked = []

    def fake(m, path, body=None, timeout=10):
        asked.append((m, path, body))
        if "/messages?" in path:
            return 200, [{"id": "22", "content": "hello", "author": {"id": "1", "email": "x@y"}}]
        if path.startswith("/guilds/5/roles"):
            return 200, [{"id": "7", "name": "mod"}]
        return 200, {"id": "5", "name": "srv", "phone": "123"}

    oncord_api.api = vr.api = fake
    out = oncord.plugin_command("ViewRaw", "https://discord.com/channels/5/11/22")
    assert (
        asked[-1][1] == "/channels/11/messages?limit=1&around=22"
        and "hello" in out
        and "x@y" not in out
        and out.count("```") == 4
    ), out
    out = oncord.plugin_command("ViewRaw", "guild 5")
    assert '"srv"' in out and "123" not in out
    out = oncord.plugin_command("ViewRaw", "role 5 7")
    assert '"mod"' in out
    print("ViewRaw ok")

    for name in ("ServerInfo", "PauseInvitesForever"):
        turn_on(name)
        dispatch(
            "READY",
            {
                "user": {"id": ME},
                "guilds": [{"id": "5", "properties": {"name": "No Matter What"}}, {"id": "6", "name": "Other"}],
            },
        )
    si = P["ServerInfo"]
    turn_on("ServerInfo")
    si.api = lambda m, path, body=None, timeout=10: (
        200,
        {
            "id": "5",
            "name": "No Matter What",
            "owner_id": "1",
            "approximate_member_count": 9,
            "approximate_presence_count": 3,
            "verification_level": 1,
            "features": ["COMMUNITY"],
            "roles": [{}, {}],
        },
    )
    out = oncord.plugin_command("ServerInfo", "no matter")
    assert (
        "**No Matter What**" in out
        and "<@1>" in out
        and "9 (3 online)" in out
        and "email needed" in out
        and "Community" in out
    ), out
    pi = P["PauseInvitesForever"]
    turn_on("PauseInvitesForever")
    state = {"features": ["COMMUNITY"]}
    patches = []

    def gp(m, path, body=None, timeout=10):
        if m == "PATCH":
            patches.append(body)
            state["features"] = body["features"]
            return 200, {}
        return 200, {"id": "5", "name": "No Matter What", "features": list(state["features"])}

    pi.api = gp
    assert "open" in oncord.plugin_command("PauseInvitesForever", "No Matter What status")
    assert "paused" in oncord.plugin_command("PauseInvitesForever", "5")
    assert patches[-1] == {"features": ["COMMUNITY", "INVITES_DISABLED"]}
    assert "already" in oncord.plugin_command("PauseInvitesForever", "5 pause")
    assert "open again" in oncord.plugin_command("PauseInvitesForever", "no matter resume") and state["features"] == [
        "COMMUNITY"
    ]
    assert "No server" in oncord.plugin_command("PauseInvitesForever", "nope")
    print("ServerInfo, PauseInvitesForever ok")

    # Dearrow
    da = P["Dearrow"]
    turn_on("Dearrow")
    da.lookup = lambda vid: ("Calm title", da.THUMB.format(vid, 12.5))

    def yt():
        return {
            "provider": {"name": "YouTube"},
            "title": "YOU WON'T BELIEVE",
            "video": {"url": "https://www.youtube.com/embed/abcdefghijk"},
            "thumbnail": {"url": "https://i.ytimg.com/x.jpg", "proxy_url": "https://images-ext/x.jpg"},
        }

    m = {"id": "70", "channel_id": "9", "content": "look", "embeds": [yt()]}
    n = len(sent)
    dispatch("MESSAGE_CREATE", m)
    assert m["embeds"][0]["title"] == "YOU WON'T BELIEVE"  # not known yet: as it was
    for _ in range(50):
        if any(e == "MESSAGE_UPDATE" for e, _ in sent[n:]):
            break
        time.sleep(0.05)
    up = next(d for e, d in sent[n:] if e == "MESSAGE_UPDATE")
    assert up["id"] == "70" and up["content"] == "look" and up["embeds"][0]["title"] == "Calm title"
    assert "dearrow-thumb" in up["embeds"][0]["thumbnail"]["proxy_url"]
    m2 = {"id": "71", "channel_id": "9", "embeds": [yt()]}
    dispatch("MESSAGE_CREATE", m2)
    assert m2["embeds"][0]["title"] == "Calm title"  # known: at once
    set_setting("Dearrow", "replaceElements", "1")
    m3 = {"id": "72", "channel_id": "9", "embeds": [yt()]}
    dispatch("MESSAGE_CREATE", m3)
    assert m3["embeds"][0]["title"] == "Calm title" and m3["embeds"][0]["thumbnail"]["url"].startswith(
        "https://i.ytimg"
    )
    assert da.tidy(">Calm >title here") == "Calm title here"
    print("Dearrow ok")


if __name__ == "__main__":
    test_parity_batch2()
